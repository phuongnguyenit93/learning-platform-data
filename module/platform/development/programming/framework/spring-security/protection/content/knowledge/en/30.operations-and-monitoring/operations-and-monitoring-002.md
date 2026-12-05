# Verifying Actual Response Headers After Every Deployment

## Objectives, Scope, and Learning Outcomes

In the **Operations and Monitoring** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, Spring Security's HTTP protection layers — **CSRF, CORS, security headers, Content Security Policy (CSP), HTTP Strict Transport Security (HSTS), HTTP firewall, and session protection** — only provide value when the intended configuration actually reaches the **target browser or client**.

A correct **SecurityFilterChain** bean does not guarantee the response received by the user is correct. Load balancers, API gateways, ingress controllers, CDNs, static web servers, caches, different pod versions, rewrite rules, and TLS termination mechanisms can all **add, strip, override, duplicate, or alter** HTTP headers. Therefore, after every deployment, operations teams must **reconcile expected policy against actual response headers** across critical routes, rather than merely confirming the application boots and returns 200.

This lesson provides a workflow ready for **CI/CD, synthetic monitoring, and runbooks**. Examples cover both **Servlet** and **Reactive/WebFlux**, along with HTTP checks from the origin, reverse proxy, public HTTPS edge, and browser DevTools.

After completing this lesson, you will be able to:

1. Build a **header contract** keyed by host, route, method, origin, authentication state, and HTTP status code.
2. Distinguish headers configured in Spring from headers **actually present on public responses**, and pinpoint the layer causing discrepancies.
3. Verify HSTS, CSP, MIME-sniffing protection, framing, Referrer-Policy, caching, and `Set-Cookie` attributes.
4. Validate CORS using both **OPTIONS preflight** and **actual requests**, rather than relying on a single successful curl GET.
5. Combine header checks with **CSRF filter** and authorization checks: having the right headers does not prove forged requests are blocked.
6. Write **MockMvc/WebTestClient** tests, shell smoke tests, and alerting synthetic probes that do not leak tokens or sessions.
7. Establish deployment gates, detect drift between pods and the edge, handle rollbacks, and investigate incidents.
8. Distinguish headers that are **required, conditional, not applicable, or forbidden** to reduce false positives.

## 1. The Problem: Code Configuration Differs from Production Responses

Consider a real-world system:

~~~mermaid
flowchart LR
    A["Browser at app.example.com"] -->|HTTPS| B["CDN / public edge"]
    B --> C["Ingress / API gateway"]
    C --> D["Spring Security app"]
    D --> E["SecurityFilterChain or SecurityWebFilterChain"]
    E --> D
    D --> C
    C --> B
    B -->|Final response headers| A
~~~

A request to **https://api.example.com/api/csrf** can pass through several hops:

- Spring Security attaches **Cache-Control: no-store**, `X-Content-Type-Options`, and configured security headers.
- The API gateway may reset CORS headers based on `Origin` or block `OPTIONS`.
- Ingress may mishandle `X-Forwarded-Proto`, causing the backend to mistake HTTPS for HTTP.
- The CDN may cache a JSON response containing a CSRF token if a cache-by-URL rule overrides policy.
- The browser may reject cookies due to `SameSite`/`Domain`/`Secure`, even though the response contains `Set-Cookie`.
- The SPA HTML page lives on **app.example.com**, so CSP from the API at **api.example.com** does not protect the document served from the frontend origin.
- A canary deployment may run a different Spring Security version or a different config revision from the remaining pods.

**There is no single header-check command that works for every case.** You need a matrix of requirements, measurement points, request conditions, and rules for interpreting results.

### 1.1. Three Questions for Every Header

1. **Is this header expected on this response type?** For example, HSTS must be checked over public HTTPS; CSP primarily matters on responses serving HTML documents, rather than expecting every JSON response to carry the exact HTML CSP.
2. **Must the value match verbatim or satisfy a predicate?** CSP generally must match an approved policy, whereas `Cache-Control` may carry multiple directives and only needs `no-store` verified; `Set-Cookie` must be inspected per cookie and attribute.
3. **Where is the header observed?** MockMvc at the application, curl at the public edge, or browser DevTools under a specific cookie/CORS context can yield different results.

### 1.2. Verification Is More Than Checking Header Presence

For example, both of these carry a **Content-Security-Policy** header:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'
~~~

and:

~~~http
Content-Security-Policy: default-src * 'unsafe-inline'; object-src *
~~~

both "have CSP", yet their protection level and risk differ drastically. Similarly:

- **Strict-Transport-Security: max-age=0** is not equivalent to an HSTS policy requiring a long `max-age`.
- **Access-Control-Allow-Origin: \*** is invalid for credentialed Fetch when the frontend sends `credentials: include`.
- **Set-Cookie** with `HttpOnly` but missing `Secure` violates a production policy requiring both.
- **Cache-Control: no-cache** is no substitute for **no-store** when an endpoint returns a per-session token.
- Two different `Access-Control-Allow-Origin` headers must never be treated as "safer"; browsers may reject the response as syntactically invalid.

## 2. Establishing the Source of Truth: A Versioned Header Contract

Operations teams need an **approved expected policy table**, rather than testing from memory or snapshotting an arbitrary response as the baseline.

### 2.1. Categorizing by Context and State

| Context | Headers/Policy to Verify | Critical Conditions |
| --- | --- | --- |
| **HTML document over HTTPS** | CSP, anti-framing, nosniff, Referrer-Policy, HSTS | Check at the origin **serving the HTML** |
| **GET /api/csrf** | Cache-Control no-store, Content-Type JSON, CORS if cross-origin | Per-session token/state, **no public caching** |
| **Successful POST /api/orders** | CORS for trusted SPA; appropriate cache policy; never echo tokens | Must carry valid CSRF header and authentication |
| **POST missing CSRF token** | HTTP 403 and valid CORS for trusted origin when needed | **No side effects**; never return tokens in errors |
| **401/403 from authn/authz** | Policy security headers, CORS when requested by trusted SPA | Do not turn 401/403 into ambiguous CORS errors |
| **Preflight OPTIONS** | Allow-Origin, Allow-Methods, Allow-Headers, Allow-Credentials when using cookies | OPTIONS normally **carries no session cookie** |
| **POST /login or /logout** | Cookie attributes, CORS, redirects, and CSRF lifecycle | Check actual URL paths, not only `/api/**` |
| **Hashed/versioned static JS/CSS** | Long-lived public Cache-Control if intended; nosniff | Do not blindly apply `no-store` to immutable assets |
| **Actuator/internal endpoints** | Not public unless permitted; `no-store` for sensitive info | Network/AuthN/AuthZ matter more than headers |
| **Redirect responses** | HTTPS `Location` to right host, HSTS in HTTPS context, cookies if any | Never redirect to HTTP or unintended hosts |

Not every header is mandatory in every context. For an SPA served from a CDN on a different origin from the API, **CSP headers must be checked on the CDN's HTML response**, while credentialed CORS must be checked on API responses.

### 2.2. Four Expectation Categories

- **REQUIRED**: must be present and meet the approved value, e.g., `no-store` on JSON CSRF bootstrap.
- **FORBIDDEN**: must not appear or must not take this value, e.g., wildcard `Allow-Origin` with credentials or session cookies missing `HttpOnly`.
- **CONDITIONAL**: checked only when conditions apply, e.g., HSTS on public HTTPS, `Set-Cookie` when actually issuing or rotating cookies.
- **NOT_APPLICABLE**: do not fail when the mechanism does not apply, e.g., do not require `Access-Control-Allow-Credentials` for a native Bearer-only API that does not serve credentialed browser requests.

Each rule needs an **owner, environment, host/route, method, expected value/predicate, severity, version, and effective date**. When changing CSP/CORS/HSTS, update both the contract and tests in the same pull request rather than silently editing expectations to match a broken state.

### 2.3. Example Contract Representation in Operations Docs

~~~yaml
policyRevision: "web-protection-v4"
environment: "prod"
checks:
  - id: public-html-csp
    target: "https://app.example.com/"
    method: GET
    expects:
      contentSecurityPolicy: "approved-policy-for-html"
      referrerPolicy: "strict-origin-when-cross-origin"
      frameAncestors: "'none'"
  - id: api-csrf-no-store
    target: "https://api.example.com/api/csrf"
    method: GET
    expects:
      cacheControlContains: "no-store"
      contentType: "application/json"
  - id: trusted-cors-preflight
    target: "https://api.example.com/api/orders"
    method: OPTIONS
    requestOrigin: "https://app.example.com"
    requestMethod: POST
    requestHeaders: ["content-type", "x-csrf-token"]
    expects:
      allowOrigin: "https://app.example.com"
      allowCredentials: "true"
~~~

This is an **illustrative contract for designing tests**, not a Spring Boot config file or an off-the-shelf tool. **Do not include real tokens, real cookies, or access credentials in the contract.** When translating into automated tests, specify explicitly which expected fields require exact matches, directive inclusion, or conditional checks.

### 2.4. Reconciling Policy Alongside the Release Manifest

The header contract should travel alongside:

~~~text
artifact digest       = sha256:<build-digest>
spring security set   = verified BOM/version
application config    = Git revision
ingress/CDN policy    = infrastructure revision
header contract       = approved policy revision
deployment target     = environment + hostname
~~~

These placeholders are not secrets, yet the manifest should reside in an operational system with appropriate access control. A canary rollback that leaves a new CDN policy in place can still serve headers different from the old release; verify **both code and infrastructure**.

## 3. Header Checklist: Semantics and Practical Limits

| Header | What to Check | Common Mistakes |
| --- | --- | --- |
| **Strict-Transport-Security** | Over public HTTPS, sufficient `max-age`, `includeSubDomains`/preload only per approved decision | Header has `max-age=0` yet check reports PASS |
| **Content-Security-Policy** | Directives actually restrict sources; no reckless wildcards/`unsafe-inline` | Checking existence only without checking values |
| **Content-Security-Policy-Report-Only** | Intended for observation prior to enforcement, appropriate report endpoint | Treating report-only as enforced by the browser |
| **X-Content-Type-Options** | Value `nosniff` | Accepting any non-empty string |
| **X-Frame-Options** | `DENY`/`SAMEORIGIN` where still needed for browser support | Using obsolete `ALLOW-FROM` or confusing with CSP `frame-ancestors` |
| **Referrer-Policy** | Value fitting URL sensitivity and app needs | `no-referrer` everywhere without considering analytics, or opening `unsafe-url` |
| **Cache-Control** | `no-store` on responses containing CSRF tokens/session data | Having only `no-cache`, `max-age=0`, or `Vary` and assuming nothing is stored |
| **Set-Cookie** | `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, expiry per cookie type | Seeing `Set-Cookie` exist without checking attributes |
| **Access-Control-Allow-Origin** | Exact trusted `Origin` on credentialed responses | Wildcards, arbitrary reflection, duplicate headers |
| **Access-Control-Allow-Credentials** | `true` when trusted browsers send credentials | Using `true` while `Allow-Origin` is still wildcard |
| **Access-Control-Allow-Headers** | Needed custom CSRF/Authorization/Content-Type headers | Forgetting `x-csrf-token`, causing preflight failures |
| **Access-Control-Allow-Methods** | Only supported/permitted methods in preflight | Mistaking it for authorization on POST |
| **Vary** | `Origin` or needed preflight headers when responses vary | Using `Vary` as a substitute for CSRF or `no-store` |
| **Location** | Redirects to trusted HTTPS host, leaking no secrets | Post-login redirect generating an HTTP URL |
| **Cross-Origin-Opener-Policy** | Applied only when the app requires tested isolation | Blindly setting `same-origin` and breaking OAuth/popups |
| **Cross-Origin-Embedder-Policy/CORP** | Only when isolation is required and resources are authorized | Enabling without checking CDNs/fonts/iframes |

**No single "all headers must exist" checklist fits every API and every frontend.** Verify the exact **header contract** per functionality and browser security model.

### 3.1. Nuances You Must Not Ignore

- HTTP header names are **case-insensitive**. HTTP/2 and HTTP/3 commonly display lowercase names; tests must match header names semantically rather than exact-case strings.
- Duplicate headers have distinct semantics. **Set-Cookie** can appear multiple times and must not be naively joined with commas; duplicate **Access-Control-Allow-Origin** headers can cause browser rejection; **multiple CSP policies** are normally applied as their intersection by browsers, not by picking the "most permissive" one.
- **HSTS is processed by browsers only from valid HTTPS responses.** Checking internal HTTP behind TLS termination does not replace checking public HTTPS.
- **X-Frame-Options** and **CSP `frame-ancestors`** are not identical; `frame-ancestors` must be delivered as an HTTP header on the response protected from embedding, not inside a `<meta>` tag.
- **CORS** is not an authentication system. Curl can receive a response even when a browser blocks JavaScript from reading it.
- **Cookie `SameSite` and `Secure`** govern whether the browser sends cookies, not CORS header values; credentialed Fetch requires both browser credentials mode and server/cookie policies.
- **Content-Type** and `nosniff` matter when APIs serve JSON/scripts/static assets; a response with the wrong MIME type can break behavior or increase risk.
- **`Cache-Control: no-store`** does not automatically configure custom CDN cache rules or turn off APM/body logging.

## 4. Designing the Request Matrix: Same URL, Different Status/Origin/Session

A single GET returning 200 with expected headers is only one data point. Vary **method, status, cookie, Origin, version, and path**.

### 4.1. Standard Matrix to Maintain

| Probe | Method and Path | Context | Must Prove |
| --- | --- | --- | --- |
| P1 | GET / HTML | Anonymous, public HTTPS | CSP/HSTS/nosniff/frame/referrer policy |
| P2 | GET /api/csrf | Anonymous, no session yet | `no-store`, issues token/session properly |
| P3 | GET /api/csrf | Authenticated | `no-store`, cookie/session never leaked into cache |
| P4 | OPTIONS /api/orders | Trusted Origin, no Cookie | CORS preflight succeeds before authentication |
| P5 | OPTIONS /api/orders | Untrusted Origin | Does not grant read access to credentialed responses |
| P6 | POST /api/orders | Cookie session, missing CSRF | 403, **no side effects** |
| P7 | POST /api/orders | Cookie session, valid CSRF | Authorization and business validation operate |
| P8 | GET /api/me | Expired session | 401/redirect matches contract; headers preserved |
| P9 | POST /logout | Valid session + CSRF | Cookie invalidation/session lifecycle and headers |
| P10 | GET /assets/app-hash.js | Unauthenticated | Content-Type/nosniff/static cache per policy |
| P11 | GET /api/does-not-exist | 404 | Error route leaks no secrets, headers follow policy |
| P12 | GET /health | Public/internal per design | Actuator/diagnostics not accidentally public |
| P13 | GET via HTTP→HTTPS redirect | No sensitive credentials | `Location` uses right host, no redirect loops |
| P14 | GET /api/csrf through CDN | Two sessions A/B | Does not serve shared cached token response |
| P15 | P1–P14 across pods/canary | Each artifact/config revision | No drift across instances |

**Never use real production tokens in probes or logs.** Create least-privilege test accounts/sessions, send synthetic payloads, and ensure state-mutating POST probes run in test environments or dedicated idempotent endpoints.

### 4.2. When Is an Absent Header Still Correct?

- **Set-Cookie** need not be re-emitted on every GET when a cookie is already present and the session has not changed.
- **Access-Control-Allow-Origin** may be absent on requests that send no `Origin`. To test CORS, actively send matching and non-matching `Origin` headers.
- **Access-Control-Allow-Headers/Methods** appear primarily on **OPTIONS preflight** responses, not on every regular GET.
- **HSTS** being absent on plain HTTP responses is normal in many setups, yet it must appear on public HTTPS per contract.
- **CSP** on a JSON API may not need the same policy as frontend HTML; evaluate the origin generating the document.
- **401/403** may originate from the gateway before reaching Spring; specify which layer owns security headers on those responses.
- **304 Not Modified** and `HEAD` have different semantics from GET response bodies; verify applicable headers per HTTP standard and actual cache policy instead of forcing verbatim parity with GET bodies.
- **Browser-managed redirects** can emit multiple responses; inspect every hop rather than only the final response.

## 5. Layer-by-Layer Verification Workflow: Origin, Gateway, Edge, Browser

~~~mermaid
flowchart TD
    A["Have header contract and release revision"] --> B["Probe Spring application directly"]
    B --> C["Probe internal gateway/ingress"]
    C --> D["Probe public HTTPS edge"]
    D --> E["Probe real browser"]
    E --> F{"Actual matches expected per context?"}
    F -->|Yes| G["Record PASS + revision + scrubbed evidence"]
    F -->|No| H["Identify layer altering header"]
    H --> I["Assess impact and halt/rollback rollout"]
    I --> J["Fix at true owner: app, proxy, CDN, or frontend"]
    J --> A
~~~

### 5.1. Direct Spring Application

Purpose: verify the `SecurityFilterChain`, `HeaderWriter`, CSRF endpoint, CORS source, and cache headers emitted by **the application itself**.

Use **MockMvc** (Servlet) or **WebTestClient** (WebFlux), or an HTTP client inside the test network hitting the app directly if permitted. Do not conclude the app emits HSTS on internal HTTP when SSL terminates at a proxy.

### 5.2. Internal Ingress/Gateway

Check whether headers are **overridden, stripped, appended, or duplicated**. Specifically inspect:

- Does the gateway append a second `Access-Control-Allow-Origin` header?
- Does the CDN replace CSP with a weaker or different policy than Spring?
- Does redirect `Location` generate the wrong scheme due to `X-Forwarded-Proto` or `Host`?
- Do proxies rewrite cookie flags?
- Do cache rules override `Cache-Control: no-store`?
- Do gateway-generated 401/403/404/502 responses lack policy headers?
- Does login/security middleware block `OPTIONS` preflight?

### 5.3. Public HTTPS Edge

This is the **actual outcome visible to browsers**. For HSTS, CSP, cookies, and browser CORS, checking this point is mandatory. Do not test only internal services and mark a release passed.

If a CDN serves SPA HTML from a frontend origin, check the **frontend CDN**, not only the API gateway. Auth cookies belong to API responses; document CSP belongs to the HTML origin; the two responsibilities may have different owners.

### 5.4. Browser DevTools

DevTools is essential to observe **behavior**, not just header text:

- Does the browser actually store and send `Secure`/`SameSite`/`Domain`/`Path` cookies?
- Does CORS preflight execute before custom-header POSTs?
- Does CSP block legitimate scripts, iframes, or `connect-src`?
- Does the browser apply HSTS from the right HTTPS host?
- Does any redirect chain drop headers or switch hosts?
- Are `Set-Cookie` headers blocked with browser warnings or third-party cookie policies?

**A header that looks right on the wire may still fail to take effect** if the browser rejects the cookie, the CSP source is wrong, or `Origin`/credentials are incompatible.

## 6. Collecting Headers with HTTP Clients Without Leaking Credentials

### 6.1. Checking Public HTTPS with curl

In a terminal authorized to reach the environment, use curl to **display only response headers** and discard the body. When an endpoint returns tokens, **never print the response body**, and never copy production `Set-Cookie`/`Authorization` headers into tickets.

~~~bash
# Real GET, do not convert to HEAD; -D - prints response headers,
# -o /dev/null discards body, do not follow redirects implicitly.
curl --silent --show-error --max-time 10 \
  --dump-header - --output /dev/null \
  https://app.example.com/

curl --silent --show-error --max-time 10 \
  --dump-header - --output /dev/null \
  https://api.example.com/api/csrf
~~~

**Caution:** `--dump-header` can still display **Set-Cookie** if the server emits cookies. Run only in test environments or strip sensitive data **before writing to logs/artifacts**. Never store raw header dumps from public production. For automated probes, extract only allowlisted headers and **reduce them to PASS/FAIL**.

Curl is normally configured to verify TLS certificates. Never add **`-k`/`--insecure`** as a permanent workaround; a probe that skips TLS validation misses an entire protection layer.

### 6.2. HEAD Is Not Fully Equivalent to GET

~~~bash
curl --head https://app.example.com/
~~~

`HEAD` can be handled differently from `GET` by servers/proxies: routes with GET-only handlers, cookies materialized only when a GET controller accesses a token, or different caching/redirect logic. Therefore:

- Use **real GET and discard the body** for critical probes.
- Use `HEAD` only as a supplementary check when routes explicitly support it.
- For `GET /api/csrf`, `HEAD` cannot prove a deferred token materializes identically to a real `GET`.
- Tests must state explicitly whether redirects are followed; **`--location`** can mask intermediate responses that drop cookies or headers.
- Never pass real credentials in URLs or store production cookie jars in CI artifacts.

### 6.3. Checking Redirects Hop by Hop

~~~bash
# Goal: inspect 301/302/307/308 responses and Location
# without following redirects to another host.
curl --silent --show-error --max-time 10 \
  --max-redirs 0 \
  --dump-header - --output /dev/null \
  http://app.example.com/
~~~

Here the HTTP response may carry only `Location` to upgrade to HTTPS, while **HSTS must be evaluated on the HTTPS response**. Do not equate an HTTP redirect lacking HSTS with an HTTPS document lacking HSTS.

**Never automatically forward `Cookie` or `Authorization` to another host when following redirects.** When investigating login flows, use a dedicated test account and control each hop explicitly.

### 6.4. A Probe That Outputs Only Filtered Metadata

Shell example using curl and awk to inspect security headers on **an unauthenticated HTTPS HTML page**. This script **never saves the body** and **never prints `Set-Cookie`**:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

target="https://app.example.com/"
headers="$(curl --silent --show-error --max-time 10 \
  --dump-header - --output /dev/null "$target")"

printf '%s\n' "$headers" |
  awk 'BEGIN { IGNORECASE=1 }
       {
         line=$0
         sub(/\r$/, "", line)
         lower=tolower(line)
         if (lower ~ /^strict-transport-security:/ ||
             lower ~ /^content-security-policy:/ ||
             lower ~ /^x-content-type-options:/ ||
             lower ~ /^referrer-policy:/ ||
             lower ~ /^x-frame-options:/ ||
             lower ~ /^cache-control:/) {
           print line
         }
       }'
~~~

**Note:** This script is for manual inspection and is **not yet a complete automated assertion**. In CI you need status codes, valid TLS checks, duplicate-header handling, redirect chains, and expected predicates. If CSP contains sensitive URLs or config details, emit only scrubbed outputs into artifacts.

On Windows PowerShell, you can use `curl.exe` (not the PowerShell 5.1 `curl` alias) and inspect response object fields. Never print raw response headers if real `Set-Cookie` values are present.

## 7. Spring Security Servlet: Configuring a Testable Contract

Examples use **Spring Boot 3, Spring Security 6.x, Java 17+** for Servlet. If frontend HTML is served from **app.example.com** and the API from **api.example.com**, apply HTML CSP on the frontend origin, not solely on the JSON API.

### 7.1. SecurityFilterChain with Security Headers and CSRF

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain browserSecurity(HttpSecurity http)
        throws Exception {

    return http
        .cors(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; object-src 'none'; " +
                "base-uri 'self'; frame-ancestors 'none'"))
            .httpStrictTransportSecurity(hsts -> hsts
                .maxAgeInSeconds(31536000)
                .includeSubDomains(true)))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/assets/**").permitAll()
            .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

This is a **reference template**, not a self-contained setup for CORS sources, authenticated users, or frontend resources. You need a **CorsConfigurationSource with exact `allowedOrigins`** if the SPA is on a different origin; enable HSTS `includeSubDomains` only after confirming all subdomains use HTTPS. CSP must be crafted from a real asset/source inventory rather than blindly applying the example policy to a frontend that needs scripts/fonts from other origins.

Headers emitted by Spring Security by default or through customization **can be altered by proxies/CDNs**. The snippet above only illustrates header generation at the Servlet filter chain; **public HTTPS probing** remains mandatory.

### 7.2. GET JSON CSRF Token Requires no-store

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfBootstrapServletController {

    record CsrfPayload(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfPayload> csrf(HttpServletRequest request) {
        CsrfToken csrf = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (csrf == null) {
            throw new IllegalStateException("CSRF filter is missing");
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(
                csrf.getHeaderName(),
                csrf.getToken()));
    }
}
~~~

The JSON token **may be an XOR-masked representation** in Spring Security 6.x. The frontend sends the exact token back in the right header with the **same cookie/session**; the server's request handler must decode that token. Do not infer POST CSRF protection from a GET 200; run a negative POST test.

This pattern logs no tokens and puts no tokens in paths or queries. For CDNs/proxies, bypass caching on `/api/csrf` and any HTML pages embedding tokens. **`Cache-Control: no-store` does not configure redaction for APM/access logs**, so observability still requires separate guardrails.

### 7.3. CSP and X-Frame-Options Must Be Checked on the Right Document

If Spring Security on the API origin does not serve the SPA HTML, a JSON response carrying CSP does not prove the frontend HTML is protected against XSS/clickjacking.

Verify:

1. `GET https://app.example.com/` returns CSP on the HTML document.
2. The **`frame-ancestors`** directive protects the actual HTML document at risk of framing.
3. `X-Frame-Options`, if used, aligns with `frame-ancestors` and browser compatibility requirements.
4. Distinguish CSP Enforce from CSP Report-Only; **Report-Only does not block execution**, it only reports where supported by browsers.
5. Required static assets/CDN origins are allowed in the approved CSP rather than lazily opening wildcards.
6. If the document is returned via a gateway HTML shell, verify CSP on that **final shell** rather than only on the backend API.

### 7.4. Servlet Filters, Exceptions, and Error Dispatches

Some error responses are generated at the **AuthenticationEntryPoint, AccessDeniedHandler, gateway, WAF, or container** layer. If a request never reaches a controller endpoint, controller-specific header code will not run.

For 401/403/404/500 responses, inspect actual headers and assign the responsible owner. Do not test only `GET /api/me` 200. If Spring Security filters do not apply to an error dispatch or the gateway generates an error page ahead of the app, add required headers at that layer.

**HTTP firewalls** can reject anomalous URLs before reaching controllers. Negative tests must verify **no security matcher bypass**; headers on a 400/`RequestRejected` response may be determined by the container/gateway and should be represented sensibly in the contract.

## 8. WebFlux: Same Header Requirements, Separate Testing API

Reactive apps use **ServerHttpSecurity**, **SecurityWebFilterChain**, **CsrfWebFilter**, **ServerWebExchange**, and **WebSession**. Never copy Servlet's `HttpServletRequest` or `SecurityFilterChain` into WebFlux.

### 8.1. SecurityWebFilterChain with CSP and CSRF

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain browserReactiveSecurity(
        ServerHttpSecurity http) {

    return http
        .csrf(Customizer.withDefaults())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; object-src 'none'; " +
                "base-uri 'self'; frame-ancestors 'none'")))
        .authorizeExchange(auth -> auth
            .pathMatchers("/", "/assets/**").permitAll()
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .build();
}
~~~

WebFlux CORS requires a **Reactive `CorsConfigurationSource`** and CORS integration via **`ServerHttpSecurity`**; do not import the Servlet source. HSTS and `WebSession` cookies have their own config/behavior and must be verified with HTTPS edge probes.

This snippet describes only the application protection layer and does **not** guarantee every header appears on every response without controllers, routers, or the public TLS edge.

### 8.2. Reactive GET CSRF Endpoint

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfBootstrapReactiveController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "Reactive CSRF filter is missing"));
        }

        return tokenMono.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken())));
    }
}
~~~

**Do not call `block()` in a Reactive controller.** The `Mono` is subscribed within the response pipeline. `WebSession`, `CookieServerCsrfTokenRepository`, or XOR request handlers must be configured and tested per your actual version.

### 8.3. Headers on Responses Generated by WebFilters/Gateways

In WebFlux, error responses from **authentication, authorization, route-not-found, or proxy gateways** can differ from controller responses. `WebTestClient` should check each status/route. With Netty/web gateways, verify header normalization, CORS, and forwarded schemes at the edge just as in Servlet.

## 9. CORS: Verifying Both Preflight and Actual Responses

An SPA at **https://app.example.com** sends a JSON POST to **https://api.example.com** using cookies. This request typically triggers an **OPTIONS preflight** due to the custom CSRF header.

### 9.1. Cookie-Free Preflight

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Expected response when the exact origin is approved:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT,PATCH,DELETE
Access-Control-Allow-Headers: content-type,x-csrf-token
Vary: Origin
~~~

**Preflight requests normally do not send `JSESSIONID`**, so CORS must run before authentication. Never fix an `OPTIONS` 401 by disabling CSRF globally or opening a CORS wildcard.

### 9.2. Probing Preflight Through the Edge

~~~bash
curl --silent --show-error --max-time 10 \
  --request OPTIONS \
  --header "Origin: https://app.example.com" \
  --header "Access-Control-Request-Method: POST" \
  --header "Access-Control-Request-Headers: content-type,x-csrf-token" \
  --dump-header - --output /dev/null \
  https://api.example.com/api/orders
~~~

Also test an `Origin` **outside the allowlist**. If an unknown origin receives a credentialed response, that is likely a policy vulnerability. If a legitimate frontend origin is rejected, that is likely a critical post-release regression.

### 9.3. Actual POST Still Requires CSRF and Authorization

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: JSESSIONID=...
X-CSRF-TOKEN: ...
Content-Type: application/json

{"sku":"P100","quantity":1}
~~~

Here `Cookie` and `X-CSRF-TOKEN` are **illustrative placeholders**, not real credentials. **A valid CORS response does not prove `CsrfFilter` is checking tokens.** Test separately: a valid session cookie missing the CSRF header must be blocked with no data changes; a valid token with insufficient user privileges must still be denied by authorization.

### 9.4. Common Discrepancies

| Actual Header | Meaning |
| --- | --- |
| Wildcard Allow-Origin with Allow-Credentials true | Invalid credentialed CORS policy; browser rejects it, security review needed |
| Two Allow-Origin values emitted by API + gateway | Can break browser parsing; consolidate under a single owner |
| Preflight 302 redirecting to login | CORS runs after authentication or gateway redirects OPTIONS |
| Allow-Headers missing `x-csrf-token` | Browser blocks JSON POST carrying custom CSRF header |
| Trusted origin gets Allow-Origin on 200, missing on 401/403 | Frontend sees opaque CORS error instead of auth/CSRF error |
| Unknown origin reflected with credentials | Risk of exposing session responses to untrusted sites |
| CORS responses cached by URL ignoring `Origin` | CDN can serve wrong `allow-origin` across clients |
| OPTIONS allowed but POST still returns 403 | Likely CSRF/authorization or cookies; do not lump everything under CORS |

**Do not try to read `Set-Cookie` directly from Fetch `response.headers` in JavaScript**: browsers handle that header specially and hide it from scripts. Use DevTools Network/Storage and cookie-aware tests to verify.

## 10. Set-Cookie, Session, and CSRF: Inspect Attributes, Never Capture Secrets

In a cookie-authenticated app, a `Set-Cookie` header is a **structured record of cookie name, value, and attributes**, not merely a string holding a session ID.

### 10.1. Attributes to Verify

~~~http
Set-Cookie: JSESSIONID=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Angle brackets are illustrative notation only. Never put real session IDs into logs, metrics, or public screenshots.

| Attribute | Typical Production HTTPS Contract | Additional Checks |
| --- | --- | --- |
| **Secure** | Present on session cookies | Real request at HTTPS edge, not just internal app HTTP |
| **HttpOnly** | Present on session cookies | JavaScript cannot read session ID |
| **SameSite** | `Lax`/`Strict`/`None` per architecture | Cross-origin same-site is not the same as cross-site |
| **Domain** | Host-only unless sharing is required | Do not broaden to the entire domain just so frontend reads XSRF |
| **Path** | Scoped to auth/API paths | Are login/logout/refresh within scope? |
| **Max-Age/Expires** | Per session/remember-me policy | Expiration, refresh, and logout behavior |
| **Cookie prefix** | `__Host-` or `__Secure-` when architecture permits | Prefixes impose Secure/Path/Domain constraints and browser support checks |
| **Multiple Set-Cookie headers** | Inspect each cookie individually | Never join multiple `Set-Cookie` headers into a single CSV string |

**Session cookies** should normally be `HttpOnly`. An **`XSRF-TOKEN` cookie** may need to be JavaScript-readable if a same-origin SPA uses the cookie-to-header pattern; that never justifies allowing JavaScript to read `JSESSIONID`.

### 10.2. XSRF Tokens and Sessions Have Different Lifecycles

A `GET /api/csrf` sometimes returns `Set-Cookie` when a token or session is newly created; however, **not every GET must emit `Set-Cookie`** if a cookie already exists. Scenarios to test:

1. Anonymous GET with no session → backend creates token/cookie if the repository requires it.
2. Browser already has a session → GET token need not re-set the cookie.
3. Successful login → session ID may rotate; expected CSRF token may be cleared.
4. Successful logout → cookie/session invalidation; the next GET token may create a fresh anonymous session.
5. Session timeout → stale tokens must be handled according to the active repository.
6. Multiple tabs → shared cookie, while in-memory cached tokens in another tab may become stale.
7. Multiple pods → session repository must synchronize or use routing/session affinity per architecture.

**Simply comparing token values to see if they differ is insufficient to assess security**, especially since XOR masking can produce a different representation on every response even when the underlying expected token is unchanged.

### 10.3. Do Not Assume a Cookie Shown in Response Headers Was Saved by the Browser

In a cross-origin or cross-site SPA/API setup, browsers also evaluate:

- Fetch request **`credentials: include`**.
- Matching CORS `Origin` and `Access-Control-Allow-Credentials`.
- Cookie `Secure`, `SameSite`, `Domain`, `Path`, and expiry.
- Third-party cookie restrictions and browser policies.
- HTTPS scheme and TLS status.
- Cookies overwritten or expired by login/logout responses.
- Host-only cookie scope when the SPA is on a different subdomain from the API.

**Only DevTools Application/Storage and Network blocked cookie reasons** reveal what the browser actually did. Seeing `Set-Cookie` in curl does not simulate browser cookie policies.

### 10.4. Probe Without Exposing Set-Cookie

For automated probes, never store raw `Set-Cookie` values. Process the header in memory and emit only:

~~~text
cookie_name=JSESSIONID
secure=true
httpOnly=true
sameSite=lax
domainScope=host-only
pathScope=/
status=PASS
~~~

Never use **`Set-Cookie`** as a metric label, and never push raw values into logs/CI artifacts. If a test finds `HttpOnly` or `Secure` missing, report **only the cookie name and missing attributes**.

## 11. Cache-Control, Content-Type, Redirects, and Error Headers

### 11.1. Never Cache Responses Carrying CSRF Tokens

A per-session token bootstrap GET might return:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
Vary: Origin

{"headerName":"X-CSRF-TOKEN","token":"<not-a-real-token>"}
~~~

**Never write response bodies containing real tokens into CI logs.** `no-store` does not replace APM redaction, yet it is the key directive telling HTTP caches not to store sensitive responses. Responses serving cookie sessions or per-session SSR forms need corresponding cache policies.

| Value | Sufficient for Token Responses? | Explanation |
| --- | --- | --- |
| **no-store** | Preferred | Restricts caches from storing the response |
| **no-cache** | Does not replace `no-store` | May be stored but must revalidate |
| **private** | Insufficient if non-storage is required | Private caches may still store it |
| **max-age=0** | No | Only expires freshness immediately |
| **Vary: Cookie** | Does not replace `no-store` | Not guaranteed across all custom CDN rules |
| **Set-Cookie present** | Not a guarantee of safe caching | Proxies/CDNs may override behavior |

If a CDN caches by URL without separating sessions, user A could receive user B's token. A mismatched token causes POSTs to be blocked, yet serving the wrong user's data remains an incident requiring resolution.

### 11.2. Static Assets Need a Different Policy

For content-hashed JS/CSS containing no per-session data, you may use:

~~~http
Cache-Control: public, max-age=31536000, immutable
X-Content-Type-Options: nosniff
Content-Type: text/javascript
~~~

Verify filename/content-addressing and purge strategies. Do not force `no-store` onto every static response; that degrades performance without addressing CSRF.

### 11.3. Error Responses and Redirects Must Not Be Overlooked

Check specifically:

- **401/403 from Spring Security**: headers match policy, trusted origins get valid CORS so the frontend sees the error; no tokens/sessions leaked in the body.
- **404/405**: no stack traces leaked; appropriate `nosniff`, cache policy, and CORS per owner.
- **429 from rate limiter**: no sensitive data in `Retry-After` or error payloads.
- **502/503 from gateway**: gateway-generated responses; security headers on HTML error pages may be managed by the gateway.
- **302/303 after login**: `Location` must use the right host/scheme, with no CSRF/JWT leaked in query strings.
- **304 Not Modified**: apply cache revalidation semantics instead of forcing identical GET body headers.
- **HEAD**: verify whether the route supports it and never treat `HEAD` as proof of `GET` token bootstrap.
- **Content-Type**: JSON should have the proper MIME type; `nosniff` helps prevent type confusion, though it does not replace validation/encoding.

If a response never reaches the Spring app, **changing `SecurityFilterChain` cannot fix headers on gateway error pages**. Identify the exact layer that owns the error response.

## 12. Servlet Testing with MockMvc: Expected Headers and Security Behavior

The illustrative tests below assume **Spring Boot 3 / Spring Security 6.x**, routes `/`, `/api/csrf`, `/api/orders`, and Spring Security filters registered in MockMvc. Success status codes apply only when actual controllers and business permissions allow them.

### 12.1. Checking Security Headers in an HTML HTTPS Context

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ServletHeaderContractTests {

    @Autowired MockMvc mvc;

    @Test
    void htmlOverHttpsCarriesApprovedHeaders() throws Exception {
        mvc.perform(get("/").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=31536000")))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }
}
~~~

With **`httpStrictTransportSecurity`** configured via the Servlet DSL, `secure(true)` simulates HTTPS on the request. That is **not real TLS edge verification**. Add a public HTTPS probe for HSTS and CSP on the actual HTML-serving origin.

### 12.2. GET Token Must Not Be Cached

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;

// Test body snippet, placed inside a class with a MockMvc mvc field.
@Test
void csrfBootstrapMustNotBeStored() throws Exception {
    mvc.perform(get("/api/csrf"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL,
            containsString("no-store")))
        .andExpect(jsonPath("$.headerName").isNotEmpty())
        .andExpect(jsonPath("$.token").isNotEmpty());
}
~~~

**Do not use `.andDo(print())` on responses containing tokens in public CI**; it can print sensitive bodies, Cookies, or headers.

### 12.3. Trusted Preflight Must Not Require Login

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;

// Test body snippet, requires a CorsConfigurationSource bean containing the exact origin.
@Test
void preflightIsHandledBeforeAuthentication() throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://app.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin",
            "https://app.example.com"))
        .andExpect(header().string(
            "Access-Control-Allow-Credentials",
            "true"));
}
~~~

This tests the **CORS processor and filter ordering**, not POST CSRF. Add a negative test with an Origin outside the allowlist: the browser must not be allowed to read credentialed responses.

### 12.4. Valid vs Invalid CSRF Must Measure Side Effects

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;

@Test
void unsafeBrowserRequestWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"P100\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void validCsrfCanPassButBusinessRulesStillApply() throws Exception {
    mvc.perform(post("/api/orders")
            .with(user("alice"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"P100\",\"quantity\":1}"))
        .andExpect(status().is2xxSuccessful());
}
~~~

**`user()`** and **`csrf()`** are test helpers and do not fully simulate real login/session cookies. Add tests for GET JSON token with the same session, auth transitions after login/logout, and **assert no order was created** when POST lacks CSRF.

A passing HSTS/CSP header test **does not prove `CsrfFilter` is working**. Both assertion groups must exist independently in the regression suite.

## 13. Reactive/WebFlux Testing with WebTestClient

### 13.1. Checking Headers Returned by the WebFilter Chain

~~~java
import org.springframework.http.HttpHeaders;

// Test body snippet in a WebFlux test context with WebTestClient.
webTestClient.get().uri("/")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        "Content-Security-Policy",
        ".*frame-ancestors 'none'.*")
    .expectHeader().valueEquals(
        "X-Content-Type-Options", "nosniff");

webTestClient.get().uri("/api/csrf")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        HttpHeaders.CACHE_CONTROL, ".*no-store.*");
~~~

In-memory `WebTestClient` typically **does not fully represent a public HTTPS TLS handshake**, so do not treat it as sole proof that browsers receive HSTS. Verify HSTS at the HTTPS edge.

### 13.2. Reactive Preflight and CSRF Filter

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import org.springframework.http.HttpHeaders;

// With a Reactive CORS source configured for the trusted Origin.
webTestClient.options().uri("/api/orders")
    .header(HttpHeaders.ORIGIN, "https://app.example.com")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
        "content-type,x-csrf-token")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://app.example.com");

// Requires java.util.Map and an actual POST /api/orders endpoint.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

This Reactive test suite verifies filter/WebFilter logic in the test context. To test **`WebSession` cookies and XOR/raw tokens**, test GET bootstrap with a cookie jar, POST with the real JSON token, login/logout, and session timeouts. Never use **`block()`** in a Reactive controller just to test tokens.

## 14. Integrating Header Checks into CI/CD and Synthetic Monitoring

A single manual check is insufficient, because drift can appear after deployments, ingress/CDN rule edits, certificate/TLS proxy changes, or partial rollouts. Run probes at **pull request, staging, canary, post-deploy, and scheduled intervals**.

### 14.1. Staging Checks Across Lifecycle Stages

| Stage | Where It Runs | Required Outcome |
| --- | --- | --- |
| Pull request | MockMvc/WebTestClient | CORS, CSRF, HeaderWriter, and route policies have regression tests |
| Build | Dependency/security check | Artifact/Spring versions align with the compatibility matrix |
| Staging | Production-like HTTPS gateway | Final headers/cookies/redirects are browser-compatible |
| Canary | Public HTTPS edge | Mandatory contracts PASS before widening rollout |
| Post-deploy | Browser + public API | Positive/negative tests and cookie behavior PASS |
| Periodic | Multi-region synthetic probes | No drift across origin, edge, and regions |
| Post-rollback | Same probes | Artifact, config, and gateway policy revert to known-good state |

### 14.2. Gate Script That Prints Only PASS/FAIL Without Dumping Cookies

Minimal shell example checking public HTML over HTTPS. It prints only policy status, **never prints full response headers**, and never saves the body.

~~~bash
#!/usr/bin/env bash
set -euo pipefail

target="https://app.example.com/"

# Keep headers in memory; never enable set -x.
raw="$(curl --silent --show-error --max-time 15 \
  --max-redirs 0 \
  --dump-header - --output /dev/null \
  --write-out '\n__STATUS__:%{http_code}\n' \
  "$target")"
clean="$(printf '%s\n' "$raw" | tr -d '\r')"

assert_header() {
  local header_name="$1"
  local expected_regex="$2"

  if ! printf '%s\n' "$clean" |
      grep -Eiq "^$header_name:[[:space:]]*$expected_regex"; then
    printf 'FAIL: %s contract\n' "$header_name"
    exit 1
  fi

  printf 'PASS: %s contract\n' "$header_name"
}

if ! printf '%s\n' "$clean" | grep -Fq "__STATUS__:200"; then
  printf 'FAIL: HTML endpoint status is not 200\n'
  exit 1
fi

assert_header "strict-transport-security" \
  "max-age=31536000([;[:space:]]|$)"
assert_header "x-content-type-options" "nosniff"
assert_header "content-security-policy" \
  ".*frame-ancestors[[:space:]]+'none'"
assert_header "referrer-policy" \
  "(no-referrer|strict-origin-when-cross-origin)"

printf 'PASS: public HTML header smoke gate\n'
~~~

**This is a demo checking part of a contract, not a full HTTP parser.** Production tooling should validate status codes, duplicate headers, effective CSP directives, HSTS policy, redirect chains, cookie attributes, and avoid confusing multiple HTTP header blocks. Substring regexes can produce false positives; critical policies need semantic parsers and assertions.

Never use **`--insecure`** to bypass TLS validation, never follow arbitrary redirects with credentials, and never run probes that create unintended production transactions. When evaluating responses containing real `Set-Cookie` headers, never print the `raw`/`clean` variables into logs or artifacts.

### 14.3. Separate Gates for CORS and CSRF

A pipeline needs both test groups:

- **CORS:** `OPTIONS` from an exact trusted `Origin` without cookies must be handled before auth; `Allow-Origin`, `Methods`/`Headers`, and `Credentials` match the contract. Origins outside the allowlist **must not** be granted read access to credentialed responses.
- **CSRF:** Browser POSTs with a session cookie but missing/wrong token must be blocked **before side effects**; POSTs with a valid token still require authorization; stale tokens after login/logout must be handled per the repository.

**A passing OPTIONS check does not mean CSRF is enabled**, and **a 403 is not always CSRF**. Inspect the exception category/route or an independent integration test, and never widen allowlists or disable `CsrfFilter` just to pass tests quickly.

### 14.4. Canary Gates and Rollback Triggers

~~~mermaid
flowchart LR
    A["Build + policy contract tests"] --> B["Staging through HTTPS gateway"]
    B --> C["Deploy canary"]
    C --> D["Public-edge header probes + browser flows"]
    D --> E{"Security gates PASS?"}
    E -->|Yes| F["Broad rollout"]
    E -->|No| G["Stop and triage"]
    G --> H["Rollback artifact + config + edge policy"]
    H --> D
    F --> I["Periodic drift monitor"]
~~~

Conditions that may require **halting rollout immediately**:

1. A browser cookie route loses `CsrfFilter` or an unsafe request without a token mutates data.
2. Credentialed CORS grants access to a wildcard/untrusted origin.
3. Session cookies lose `Secure`/`HttpOnly` on public HTTPS.
4. HTML documents lose CSP Enforce or CSP is weakened beyond approved policy.
5. Public HTTPS hosts lose HSTS required by the approved contract.
6. GET token/session-sensitive data is shared-cached or loses `no-store`.
7. One region/pod serves a weaker policy than the other instances.

**Rollbacks must cover artifact, config revision, and gateway/CDN policy together.** HSTS already cached by browsers does not disappear immediately upon server rollback; CORS preflight caches can also hold prior results.

### 14.5. Keep Synthetic Probes from Becoming Operational Incidents

Probes need timeouts, rate limits, synthetic payloads, least-privilege test users, and read-only requests whenever possible. For actual POST tests, use staging or endpoints designed to be idempotent/transactionally rolled back.

Never put cookies/JWTs/CSRF tokens into URLs, logs, tracing baggage, or metric labels; never automatically retry side-effecting operations when a prior request may have succeeded.

## 15. Detecting Drift Across Policy, Pods, Gateways, and Browsers

### 15.1. Three States to Compare

| Tier | Example Evidence Sources | Limitations |
| --- | --- | --- |
| **Desired** | Git policy and approved header contract revision | Approved does not mean deployed |
| **Resolved runtime** | Artifact digest, active profile, sanitized config fingerprint, filter chain | Never expose Environment/Actuator secrets publicly |
| **Observed** | Public HTTPS response headers, browser behavior, negative security tests | Can differ across regions and CDN cache states |

Example:

~~~text
Approved Policy v7:
  HTML CSP: frame-ancestors 'none'
  HSTS: max-age=31536000
  /api/csrf: no-store
  CORS credentials: https://app.example.com only

Spring pod A: full policy present
Spring pod B: env override adds debug origin
CDN region R1: HTML CSP and cache bypass correct
CDN region R2: stale CSP and caching token by URL
~~~

If you only read Git or test one pod, many discrepancies go unnoticed. Perform **per-instance sampling, deployment revision checks, and multi-region public-edge probes**.

### 15.2. Observability: Low-Cardinality Metrics

Example metrics **defined by the operations team** (not built-in Spring Security metric names):

~~~text
http_security_header_contract_checks_total{
  environment="prod",
  host_group="frontend",
  route_group="html",
  policy="hsts",
  outcome="pass",
  release="r42"
}

http_security_header_contract_checks_total{
  environment="prod",
  host_group="api",
  route_group="csrf-bootstrap",
  policy="cache-control",
  outcome="fail",
  release="r43"
}

security_config_revision_match{
  environment="prod",
  workload="api",
  expected_revision="policy-v7"
}
~~~

Use only bounded labels: `environment`, `release`, route template/group, host group, header category, and `outcome`. **Never use raw internet Origins, tokens, cookies, userIds, query strings, CSRF tokens, or JWTs as metric labels.**

### 15.3. Alert by Impact, Not by Raw 403 Existence

| Signal | Likely Issue to Investigate |
| --- | --- |
| CSP probe fails after frontend deploy | CDN/HTML policy or asset origin changed |
| HSTS disappears in only one region | Edge config drift |
| Trusted OPTIONS returns 401 | CORS filter ordering or gateway auth |
| CSRF 403s rise after Spring Security upgrade | Raw/XOR mismatch or token lifecycle |
| 403s rise from scanners/untrusted Origins | Policy may be blocking properly |
| `X-Cache: HIT` or rising `Age` on `GET /api/csrf` | Risk of caching by URL |
| Curl sees `Set-Cookie` but browser does not save | `SameSite`/`Secure`/`Domain`/third-party policy |
| Login loop after cookie `Domain` change | Session scope/redirect cookie mismatch |
| Only one pod has different headers | Runtime config/artifact mismatch |

Some conditions must trigger **Critical** alerts even with zero 5xx responses, such as wildcard credentialed CORS, session cookies missing `HttpOnly`, or bypassed CSRF protection. Never alert solely because 403s increase, as a blocked attack wave also increases 403s.

### 15.4. Reconciliation Procedure on Mismatch

1. Record **host, route group, method, status, Origin class, region, timestamp, and release/policy revision**; never record secrets.
2. Reproduce with a probe containing no production tokens.
3. Compare headers directly at the Spring app, through the gateway, at the public HTTPS edge, and in the browser.
4. Identify whether the response came from the **app, auth filter, WAF, ingress error page, or CDN cache**.
5. Reconcile the corresponding artifact, config revision, dependencies, and edge policy.
6. If protection is bypassed or data exposed, halt rollout/drain traffic and trigger incident response.
7. Fix at the true owner via a reviewed source of truth; avoid unrecorded manual hotfixes.
8. Re-test both positive and negative behaviors, not merely header presence.
9. Add regression tests and alerts so the same failure does not recur.

## 16. Runbook for Investigating Incorrect Headers After Deployment

A runbook must identify **measurement point, status/request context, response-generating layer, owner, and recovery action**. Do not patch Spring Security code when the fault actually lies in the CDN or gateway.

### 16.1. HSTS Configured Yet Missing on Public HTTPS

1. Reconcile the real HTTPS hostname against the backend/HTML origin. Frontend pages may be served by a CDN independently of the Spring API.
2. Check directly at the app, ingress, and public edge to pinpoint where the header disappears.
3. Verify the real request uses valid HTTPS; **browsers ignore HSTS on insecure HTTP responses**.
4. Check TLS termination, `X-Forwarded-Proto`/`Host`, and trusted proxies; proxies must sanitize forwarded headers from untrusted clients.
5. Confirm `max-age` is not `0` and `includeSubDomains` matches policy.
6. Repeat probes across all regions and canary pods.

**HSTS already cached by browsers does not disappear immediately after a server rollback**; therefore changes to `max-age` or `includeSubDomains` require an approved change process.

### 16.2. CSP Header Present Yet Untrusted Scripts Still Allowed

1. Measure the **HTML document origin**, not just JSON API responses.
2. Distinguish **Content-Security-Policy Enforce** from **Content-Security-Policy-Report-Only**.
3. Check actual values of `script-src`, `default-src`, `object-src`, `base-uri`, `frame-ancestors`, `connect-src`, and `form-action` against requirements.
4. Check whether the CDN overrides or duplicates CSP; multiple policies intersect rather than simply picking the "most permissive" policy.
5. Reconcile the policy against the asset inventory, nonces/hashes, and browser CSP violations.
6. Never open wildcards or blanket `unsafe-inline` just to silence frontend errors.
7. Re-test HTML across all served routes and frontend versions.

**A test checking only that CSP exists does not prove XSS/clickjacking protection.**

### 16.3. CORS OPTIONS Returns 401/403 After Release

1. Send `OPTIONS` with `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`, **without Cookies**.
2. Check whether `CorsFilter`/`CorsWebFilter` runs before authentication.
3. Verify the exact origin allowlist, exact path, and custom headers `X-CSRF-TOKEN`/`X-XSRF-TOKEN`.
4. Check whether both the gateway and Spring add `Access-Control-Allow-Origin`, creating duplicate headers.
5. Check whether 401/403 error responses carry appropriate CORS for trusted SPAs.
6. Run a negative test with an origin outside the allowlist, then a POST missing CSRF to ensure no bypass was opened.

**Never fix this with wildcard credentialed CORS or by disabling CSRF globally.**

### 16.4. Set-Cookie Appears Yet Users Are Repeatedly Logged Out

1. Use DevTools to see why the browser rejected the cookie.
2. Inspect `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and expiry over public HTTPS.
3. Distinguish **cross-origin** from **cross-site**; check whether Fetch uses `credentials: include`.
4. Check third-party cookie restrictions and real browsers.
5. Compare login/logout responses with session rotation; see whether the gateway rewrites `Set-Cookie`.
6. With multiple pods, check the session store, keys, and cookie configuration revisions.
7. For host-only cookies, do not widen `Domain` as an ad-hoc patch just so the SPA can read XSRF.

**Never set `HttpOnly=false` on a session cookie** to "fix" JavaScript being unable to read the session.

### 16.5. Token Endpoint Is Shared-Cached

1. `GET /api/csrf` directly from the app must have `no-store` per contract.
2. Measure through the gateway/CDN, inspecting `Age`/`X-Cache` and bypass rules.
3. Use two separate **test** sessions A and B; verify they never receive the same cached body.
4. XOR-masked tokens can change per response, so **do not compare raw token strings alone** to conclude caching is safe.
5. Fix app/edge config, purge cached objects, and re-verify.
6. If session/CSRF tokens or personal data may have been exposed, handle per incident response and retention policies.

### 16.6. Headers Missing Only on 401/403/404/502

1. Determine whether the response comes from a Spring Controller, `CsrfFilter`/`AuthenticationEntryPoint`, HTTP firewall, WAF, CDN, ingress, or container.
2. If an error occurs before reaching a controller, controller advice or `ResponseEntity` in controllers **may not apply**.
3. For gateway-generated responses, the gateway owner must fix gateway headers, not just add a Java filter.
4. Verify CORS on error responses for trusted SPAs without granting access to untrusted origins.
5. For HTML error pages, place CSP/framing policies on the right origin and route.
6. Compare both status/error type and actual headers at the public HTTPS edge.

### 16.7. Headers Differ Across Pods/Regions

1. Tag probe results with release/policy revision and region using non-sensitive metadata.
2. Check for partial rollouts, active profiles, environment overrides, config reloads, and runtime BOM.
3. Verify CDN cache propagation; stale headers may originate from the edge even after the app changed.
4. If an instance has weaker protection, halt canary or drain traffic per runbook.
5. Redeploy the reviewed artifact/config rather than making untracked manual edits.
6. Test individual instances and the public edge after remediation; add a drift alert.

### 16.8. Default Headers Disappear After Upgrading Spring Security

Analysis sequence:

~~~text
New dependency BOM and runtime classpath
→ Do SecurityFilterChain/ServerHttpSecurity matchers still match the route?
→ Are header writers or filters registered?
→ Does the Spring application response contain the headers?
→ Does the gateway/CDN alter the headers?
→ What policy does the public HTTPS browser receive?
→ Do negative security tests still block dangerous requests?
~~~

Do not automatically blame the framework just because an issue followed an upgrade; infrastructure and config may have changed in the same release. When code compiles yet headers differ, **version compatibility tests** must be HTTP behavioral tests, not merely compilation checks.

## 17. Hands-On Exercises

**Exercise A — Build a Header Contract:** Pick an HTML frontend and a session-cookie API. Define 12 probes covering HTML, `/api/csrf`, `OPTIONS`, POST missing CSRF, 401/403, login/logout, static assets, redirects, 404, and CDN. Classify each as REQUIRED/FORBIDDEN/CONDITIONAL/NOT_APPLICABLE.

**Exercise B — Measure Three Layers:** In an authorized staging environment, measure the same route directly on Spring, at ingress, and at the public HTTPS edge. Output only allowlisted headers and identify the owner of any overridden value.

**Exercise C — HSTS:** Enable HSTS on Servlet/WebFlux and check `max-age` on public HTTPS. Change `max-age` in staging and explain why browser caching affects rollbacks.

**Exercise D — CSP on the True HTML Origin:** Put CSP on the JSON API without putting it on the HTML CDN. Prove HTML is unprotected by the API's CSP, then deploy policy on the frontend origin and test in a browser.

**Exercise E — Two-Origin CORS:** Send preflights from a trusted origin and an untrusted origin. Check exact `Allow-Origin`/`Headers`/`Methods`, then run a POST missing CSRF and prove no side effects occur.

**Exercise F — Token Caching:** Misconfigure CDN URL caching on `GET /api/csrf` in staging, detect it using test sessions A/B, and fix it with `no-store` + edge bypass/purge.

**Exercise G — Cookie Attributes:** Misconfigure session cookie `SameSite`/`Path`/`Secure` in HTTPS staging, diagnose via DevTools, and fix while keeping `HttpOnly`.

**Exercise H — Error Responses:** Compare 200, 401, 403, 404, and 502 through the gateway and Spring, identifying each response generator and header owner.

**Exercise I — Servlet Regression:** Write MockMvc tests for HSTS/CSP/nosniff, `no-store` JSON CSRF, `OPTIONS`, and POST missing CSRF. Verify the database is unchanged when rejected.

**Exercise J — WebFlux Parity:** Write `WebTestClient` tests for CSP/nosniff, CORS, and `CsrfWebFilter`, plus a public HTTPS probe for HSTS.

**Exercise K — Canary CI:** Turn the contract into a release gate, intentionally drop CSP or HSTS in staging, and prove the pipeline halts before broad rollout.

**Exercise L — Drift Drill:** Two pods have different config revisions; use probes and the release manifest to locate the mismatched instance, then restore via the pipeline.

**Exercise M — Incident Tabletop:** The CDN accidentally caches the token response and one edge loses CSP. Establish the order of isolation, risk classification, purge, rollback, and post-incident regression tests.

## 18. Deployment Checklist and Principles to Remember

### 18.1. Checklist Before Marking a Deployment PASS

| Category | Criteria |
| --- | --- |
| **Header contract** | Expected policy defined per host/route/status, with owner and revision |
| **Public HTTPS** | HSTS has proper `max-age`/scope on the right hostname, valid TLS |
| **HTML document** | CSP Enforce/Report-Only matches goal; framing and `Referrer-Policy` fit |
| **MIME protection** | `X-Content-Type-Options: nosniff` and correct `Content-Type` |
| **Cookie/session** | Session cookie has `Secure`/`HttpOnly`, proper `SameSite`/`Domain`/`Path`, browser-accepted |
| **CORS** | Trusted Origin exact; untrusted Origins denied credentialed reads |
| **Preflight** | `OPTIONS` needs no session cookie; `Allow-Headers`/`Methods` accurate |
| **CSRF** | Unsafe requests missing/wrong token rejected with no side effects |
| **Cache** | Token/session-sensitive responses use `no-store` and CDN bypass |
| **Errors** | 401/403/404/502 carry contract headers and have clear response owners |
| **Redirects** | `Location` uses right HTTPS host, no secrets in URLs |
| **Static assets** | Proper MIME/`nosniff` and cache policy for versioned assets |
| **Servlet/Reactive** | Stack-specific and Spring Security version-specific tests exist |
| **Gateway/CDN** | No header stripping, duplication, or policy-violating overrides |
| **Canary/regions** | No artifact/config/edge policy drift |
| **Observability** | Metrics/logs never store session IDs/JWTs/CSRF tokens |
| **Rollback** | Known-good artifact/config/edge policy identified |
| **Post-deploy** | Synthetic probes, browser flows, and negative tests PASS |

### 18.2. Twelve Core Principles

1. **Headers written in code do not guarantee the browser receives them**; measure at the public HTTPS edge.
2. **Expectations depend on route, method, Origin, status, and auth state**; do not force one rigid header set onto every response.
3. **Compare effective values, not mere existence**: CSP Report-Only, HSTS `max-age=0`, and wildcard CORS have very different meanings.
4. **SPA CSP must be returned on the HTML origin**, not only on the JSON API.
5. **HSTS must be verified over HTTPS**, even when the backend receives HTTP from a trusted proxy.
6. **`OPTIONS` and `POST` must be tested separately**; working CORS does not prove `CsrfFilter` blocks forged requests.
7. **`Set-Cookie` requires checking attributes and browser behavior**, not only the header string.
8. **Token bootstrap needs `no-store` and CDN bypass**, tested with two independent sessions.
9. **Servlet and WebFlux have separate filters and APIs**; use stack-appropriate MockMvc/WebTestClient alongside browser/edge tests.
10. **Error responses, redirects, and regions can differ from 200 headers**; maintain a multi-scenario matrix.
11. **CI gates/drift metrics must avoid secrets**, using only route templates, policy outcomes, and revisions.
12. **Rollbacks involve artifacts, runtime config, CDNs, and browser caches**, not just code changes.

**Conclusion:** Verifying actual response headers after every deployment is a lifecycle of **approved policy → Spring Security runtime → proxy/CDN → browser → behavioral tests and alerts**. With a context-aware header contract, multi-layer probes, regression tests, and rollback runbooks, operations teams can catch regressions in CSP/HSTS, CORS, CSRF, caching, or cookies/sessions before they turn into incidents.

## Official References and Supplementary Practices

- [Spring Security 6.5 — HTTP Security Headers Servlet](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html)
- [Spring Security 6.5 — CSRF Servlet](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — CORS Servlet](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — HTTP Firewall Servlet](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/firewall.html)
- [Spring Security 6.5 — HTTP Security Headers Reactive](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html)
- [Spring Security 6.5 — CSRF Reactive](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — CORS Reactive](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control)
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
