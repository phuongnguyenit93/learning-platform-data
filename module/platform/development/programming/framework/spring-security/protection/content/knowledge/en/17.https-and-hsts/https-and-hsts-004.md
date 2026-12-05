# Selecting Requests to Redirect and Avoiding Redirect Loops

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — configuring HTTP and browser defense layers in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. This lesson focuses on **selecting the right set of requests that must traverse HTTPS**, **avoiding redirect loops** on Servlet and Reactive WebFlux, and proving behavior behind reverse proxies with tests.

## 1. Problem: Redirecting Too Little Is a Vulnerability; Redirecting Wrongly Is a Loop

Imagine an administration system with two addresses:

- `https://admin.example.com`: browsers load HTML, log in with session cookies, and modify data.
- `https://api.example.com`: API called by browsers and other services.

An engineer adds a rule: "every HTTP request must redirect to HTTPS." In localhost testing, the rule works. Once deployed behind a load balancer, browsers keep receiving:

```http
HTTP/1.1 302 Found
Location: https://admin.example.com/dashboard
```

Even though the browser **is already at** `https://admin.example.com/dashboard`. That is a loop: the load balancer terminates TLS and sends HTTP to the backend, while the backend thinks the user is on HTTP.

Another team hits the opposite failure. They only redirect `/login` to HTTPS, while `/api/accounts/**` remains callable over HTTP. Account data or sessions risk leaking through an unprotected path.

**Two invariants must be proven simultaneously:**

1. **No unintended path carries sensitive data or credentials over plaintext HTTP.**
2. **A request already arriving at the right HTTPS origin is never re-redirected in a loop, moved to a wrong host, or sent to a wrong port.**

Both belong to `SPRING_SECURITY_HTTP_PROTECTION`, yet neither can be solved by merely calling `redirectToHttps(...)`.

### Learning Objectives

After this lesson, learners will be able to:

- Classify URLs, HTTP methods, and client types to decide between **redirecting, rejecting, or handling directly over HTTPS**.
- Distinguish selecting the **security chain**, selecting the **HTTPS redirect matcher**, and selecting **authorization rules**.
- Use the right **Servlet** and **WebFlux** APIs by version: `requiresChannel` in older Servlet versions; `redirectToHttps` in Servlet 6.5+ and WebFlux.
- Explain why redirect loops arise from TLS termination, forwarded headers, host canonicalization, port mapping, path rewrites, login/OIDC, or browser HSTS.
- Write purposeful request-selection configs without leaving gaps by omitting a security chain.
- Build tests covering HTTP/HTTPS, GET/POST/OPTIONS, host/port/path, cookies/CSRF, and final responses.
- Read a `3xx` chain and pinpoint **which hop emitted each redirect**, without rushing to turn off HTTPS or CSRF.

## 2. A Redirect Is an HTTP Response, Not a TLS Handshake

Suppose a client tries a GET over HTTP:

```http
GET /dashboard HTTP/1.1
Host: admin.example.com
```

The server/edge can return:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://admin.example.com/dashboard
```

The client decides whether to follow the redirect, initiating **a new request** after establishing TLS to the target hostname. The HTTP response does not itself create an HTTPS listener or certificate.

```mermaid
sequenceDiagram
    participant B as Browser/HTTP client
    participant E as Edge or HTTP server
    participant T as HTTPS endpoint
    participant S as Spring Security
    B->>E: GET http://admin.example.com/dashboard
    E-->>B: 3xx Location: https://admin.example.com/dashboard
    B->>T: TLS handshake and certificate verification
    B->>T: GET /dashboard over HTTPS
    T->>S: HTTP request enters security chain
    S-->>B: 200, 401, 403, or login redirect (HTTPS)
```

**Critical security limit:** a POST carrying passwords, cookies, or tokens already sent over HTTP **cannot be retroactively encrypted** by a 3xx response. For sensitive requests, **clients must use HTTPS from the start**, or browsers must upgrade the URL before sending via cached HSTS or an appropriate HTTPS-first mechanism.

### 2.1. Redirecting and Rejecting Are Two Different Decisions

- **Redirect:** returns 3xx with `Location` so the client can resend the request.
- **Reject:** refuses the HTTP request, typically with a 4xx status or closing/blocking HTTP per policy, discouraging retransmission.
- **HTTPS listener only:** a client connecting to a closed HTTP port receives no HTTP response; nothing exists to issue a redirect.

For a multi-user website, redirecting GET/HEAD helps legacy links. For a service-to-service payment API, **rejecting HTTP** and requiring SDKs to configure HTTPS directly may be cleaner. Decide per threat model and client contract.

## 3. Who Actually Receives the First Request?

Before writing a matcher in Spring Security, you must know where public-hostname HTTP requests **arrive**:

| Topology | Public HTTP Goes To | Public HTTPS Goes To | Where to Consider Redirects |
| --- | --- | --- | --- |
| Spring Boot directly opens two listeners | App's HTTP connector | App's HTTPS connector | Edge/server or app's Spring Security |
| Spring Boot opens only HTTPS connector | No listener on app | App's HTTPS | Another HTTP listener is needed if 3xx is desired |
| Ingress TLS termination | Ingress HTTP listener | Ingress HTTPS listener | **Usually ingress** |
| CDN → LB → HTTP backend | CDN/LB per DNS | CDN/LB, then upstream HTTP | Public edge knowing real host/scheme |
| Gateway mTLS to backend | Public gateway | Gateway HTTPS, backend mTLS | Public gateway; backend enforces remaining policies |
| Private health endpoint on internal HTTP | Restricted internal network only | Possibly unused | Separate internal policy, never an unintended public exception |

**Preference:** whoever owns redirects must know the **public scheme/host/port** and be able to prevent HTTP requests carrying sensitive data from reaching business processing. Behind TLS termination, a backend may not know those values without trusted forwarded metadata.

## 4. Classify Requests Before Writing a Redirect Matcher

Not every request method should be treated identically. Group them by actor, asset, and side effects:

| Request Group | Examples | Decision to Consider on Public HTTP | Still Must Verify on HTTPS |
| --- | --- | --- | --- |
| Browser navigation GET/HEAD | `GET /dashboard`, `HEAD /docs` | Redirect to canonical HTTPS | Authn/authz, CSP, cache, HSTS |
| Public HTML / static assets | `GET /`, `/assets/app.js` | Redirect to HTTPS; ideally link HTTPS directly | MIME, CSP, cache integrity |
| Login POST | `POST /login` | **Never rely on redirects**; client submits HTTPS directly, reject HTTP per policy | Authentication, CSRF, session rotation |
| Business write | `POST /orders/42/approve`, PUT/PATCH/DELETE | Prefer direct HTTPS clients; consider rejecting HTTP unsafe methods | CSRF (if cookies), object permissions, transactions |
| CORS preflight | `OPTIONS /api/orders/42` | Browser SPA must call HTTPS API directly | CORS preflight before auth blocks missing cookies |
| Machine-to-machine JWT API | `GET /v1/reports`, `POST /v1/jobs` | SDK must use HTTPS; intentionally reject/redirect HTTP | JWT validation, scopes, object authorization |
| Webhook/callback | `POST /webhooks/provider` | Public callback URL must be HTTPS directly; do not expect senders to follow 3xx | Webhook signatures, anti-replay, idempotency |
| Public health probe | `GET /health` | Can redirect publicly; internal health is a separate policy | Do not leak secrets/config |
| ACME challenge / verification endpoint | `/.well-known/acme-challenge/...` | Follow specific certificate-issuance requirements | Open only the minimal required scope |
| gRPC/WebSocket handshake | HTTP/2/gRPC or WebSocket Upgrade | Do not assume all clients/protocols follow 3xx | TLS/h2 or WSS, separate message auth |

**Note:** HTTP "safe methods" include GET, HEAD, OPTIONS, and TRACE, which does not mean enabling TRACE or redirecting every safe method identically. GET must never mutate business state; OPTIONS preflight requires browser-context handling.

### 4.1. Select by Policy, Not Only by URL

Good decisions rely on a **request + environment + owner matrix**, not `if path.startsWith("/secure")` inside a controller.

Example system invariants:

- **P-01:** public `http://admin.example.com/**` never serves private data.
- **P-02:** public GET/HEAD upgrades to `https://admin.example.com`, preserving valid path/query and canonical hostname.
- **P-03:** sensitive HTTP POSTs never invoke business services and never forward credentials to another hostname.
- **P-04:** HTTPS GET on canonical host/port never loops.
- **P-05:** browser SPA always calls `https://api.example.com`; preflight and POST have proper authn/CSRF/CORS.
- **P-06:** any URL matching no security chain is still protected or denied by design.
- **P-07:** HSTS, cookies, CSP, and caching are right on the **final response** behind proxies.

## 5. How HTTP Methods and Status Codes Affect Redirect Following

Common 3xx codes are not interchangeable:

| Status | Permanence | Behavior When Client Auto-Follows |
| --- | --- | --- |
| `301 Moved Permanently` | Permanent | Client may change POST to GET for historical compatibility |
| `302 Found` | Temporary | Client may change POST to GET |
| `303 See Other` | Typically Post/Redirect/Get | Target accessed via GET/HEAD per 303 semantics |
| `307 Temporary Redirect` | Temporary | Must not change method during automatic follow |
| `308 Permanent Redirect` | Permanent | Must not change method during automatic follow |

Never assume every Spring Security version/config produces the **exact same status code**. Edges (Nginx/Ingress/CDN) may also return different codes.

**For HTTP POST:** `307`/`308` preserve the method if followed, yet **the first HTTP body already crossed an unencrypted wire**. It does not become safer simply because the second POST uses HTTPS.

### 5.1. Choosing Based on Client Needs

- Websites with legacy GET/HEAD links: redirecting to HTTPS gives sensible UX.
- APIs requiring integrity without unexpected POST replays: explicitly rejecting HTTP unsafe methods can be cleaner.
- When changing canonical hosts long-term: choose permanent redirects only after testing cache behavior and rollback.
- When testing new rules: temporary redirects avoid long-lived stale redirect caches.
- Never use `303` merely to "enforce HTTPS"; it fits Post/Redirect/Get after business processing.

## 6. Distinguish Three Matcher Layers in Spring Security

A common mistake: seeing multiple `requestMatchers` calls and failing to distinguish **their scopes**.

| Layer | Servlet Example | Effect |
| --- | --- | --- |
| **Security chain selection** | `http.securityMatcher("/api/**")` | Which requests this chain processes |
| **Redirect selection** | `http.redirectToHttps(r -> r.requestMatchers(myMatcher))` | Within this chain, which requests qualify for HTTPS redirect |
| **Authorization selection** | `http.authorizeHttpRequests(a -> a.requestMatchers("/api/admin/**").hasRole("ADMIN"))` | Once inside the chain, which authority the principal needs |

`permitAll()` in authorization **does not** bypass CSRF, redirects, headers, or HTTP firewall. Conversely, redirects in chain A **do not protect** requests that only match chain B.

```mermaid
flowchart TD
    R["HTTP request enters app"] --> C{"Matches highest-priority chain?"}
    C -- Browser chain --> B["Browser chain\nHTTPS selection + session + CSRF"]
    C -- API chain --> A["API chain\nHTTPS selection + bearer auth"]
    C -- No chain --> GAP["Gap if no fallback exists"]
    B --> F["Authorization + object policy"]
    A --> F
    GAP --> RISK["Needs fallback/edge protection"]
```

This ordering illustrates chain routing; actual filter ordering is defined by Spring Security per configuration and version.

### 6.1. A Redirect Matcher Applies Only Within Its Current Chain

Suppose `@Order(1)` chain matches only `/api/**`. If `redirectToHttps(...requestMatchers("/dashboard/**"))` is placed **inside the API chain**, the dashboard matcher never triggers because dashboard requests never enter that chain.

Verify two separate conditions:

1. Does the request enter the chain carrying the HTTPS redirect filter?
2. Within that chain, does the request match the redirect matcher?

A test proving `/api/a` redirects says nothing about `/dashboard`, `/download`, or error routes.

### 6.2. Fallback Chains and Edge Policies

If an app defines multiple security chains, include an **explicit fallback** or an edge rule blocking HTTP across the entire hostname before traffic reaches the backend. Still, a host-wide edge redirect **never replaces** route authentication/authorization: HTTPS protects transport, not who may read data.

## 7. Servlet Spring Security: API Evolution Across Versions

For Servlet:

- Releases prior to **6.5** commonly use `HttpSecurity.requiresChannel(...)` to require a secure channel.
- Starting in **6.5**, Spring Security adds `HttpSecurity.redirectToHttps(Customizer)` backed by `HttpsRedirectConfigurer`/`HttpsRedirectFilter`.
- In newer versions, `requiresChannel` is marked for replacement; do not assume every version deleted the old overload immediately.
- `PathPatternRequestMatcher` and matching updates in Spring Security 7 must be checked against your exact version.

**Regardless of API, Spring Security never creates HTTPS listeners or TLS certificates.** An HTTP request must actually reach the filter if the app issues redirects.

## 8. Servlet 6.5+: Redirect All Requests in a Chain

Baseline pattern when the application owns redirecting every HTTP request entering the security chain:

```java
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebSecurity
class AllHttpsServletSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .redirectToHttps(withDefaults())
            .csrf(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/health").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

**Preconditions:**

1. Servlet stack and a Spring Security version supporting the new `redirectToHttps`.
2. App has an HTTP listener receiving requests to redirect, or receives proxied requests with trusted external scheme/host metadata.
3. A real HTTPS listener/certificate works at the target address.
4. No conflicting edge rule or backend misreading public HTTPS as internal HTTP.
5. Chain coverage is broad enough or paired with configurations on all remaining chains.

`permitAll()` on GET `/health` **does not exempt it from HTTPS redirects**, because `permitAll()` governs **access control**, not channel enforcement.

## 9. Servlet 6.5+: Selecting a Subset of Paths with requestMatchers

Some environments require explicit redirect matchers. Example **for learning the API**: scoping redirects to `/browser/**`; this **does not recommend leaving other production paths on HTTP**.

```java
import org.springframework.security.web.servlet.util.matcher.PathPatternRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Bean
SecurityFilterChain scopedRedirect(HttpSecurity http) throws Exception {
    RequestMatcher browserPaths =
        PathPatternRequestMatcher.withDefaults()
            .matcher("/browser/**");

    return http
        .redirectToHttps(https -> https
            .requestMatchers(browserPaths)
        )
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/browser/**").authenticated()
            .anyRequest().denyAll()
        )
        .build();
}
```

Explanation:

- `browserPaths` determines which requests the redirect filter handles **inside this chain**.
- `.requestMatchers("/browser/**").authenticated()` in authorization is a **separate rule**.
- `anyRequest().denyAll()` prevents business execution on out-of-policy routes, yet **denyAll does not enable TLS** for routes outside the redirect matcher.
- If **the entire public app should always be HTTPS**, the clearest approach is usually redirecting the whole hostname at the edge or using `redirectToHttps(withDefaults())` on every required chain.
- If a service needs an internal health exception, lock that exception down via internal network policy/hostname, never by leaving public `/health` open over HTTP.

### 9.1. When Selecting Multiple Matchers

You can combine paths that genuinely need redirects:

```java
RequestMatcher html =
    PathPatternRequestMatcher.withDefaults().matcher("/ui/**");
RequestMatcher docs =
    PathPatternRequestMatcher.withDefaults().matcher("/docs/**");

return http
    .redirectToHttps(https ->
        https.requestMatchers(html, docs))
    .authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated())
    .build();
```

Precondition: Servlet version supports this API and matcher style. These snippets are **configuration fragments** needing imports, enclosing methods, and complete security chains in real code.

**Caution:** never pick an overly narrow matcher set just because login appears to work. Session cookies, CSRF tokens, files, error pages, and private APIs still need HTTPS protection.

### 9.2. PathPattern, Context Path, and Proxy Rewrites

Suppose the browser calls `https://app.example.com/store/ui/dashboard` while the proxy strips `/store` before forwarding `/ui/dashboard` to the backend. If your backend matcher says `/store/ui/**`, requests will miss it.

Verify:

- Actual servlet context path and servlet path.
- How the proxy rewrites, decodes, and normalizes URLs.
- That matchers evaluate the path the backend actually sees, not only the browser URL.
- Whether unusual paths get blocked by HTTP firewall before matchers run.
- After upgrading Spring Security, whether `PathPatternRequestMatcher` alters prior matching behavior.

Combine public ingress testing with direct backend testing **in an authorized environment**, rather than tuning matchers from only one vantage point.

## 10. Servlet ≤6.4: Selecting Requests with requiresChannel

In Spring Security Servlet 6.4 and earlier, the new `redirectToHttps(Customizer)` API does not exist. You can use:

```java
@Configuration
@EnableWebSecurity
class LegacyChannelSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .requiresChannel(channel -> channel
                .anyRequest().requiresSecure()
            )
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .build();
    }
}
```

If the project scopes by route, use the version-appropriate `ChannelSecurityConfigurer` request matchers, for example:

```java
.requiresChannel(channel -> channel
    .requestMatchers("/browser/**").requiresSecure()
)
```

Verify syntax and `RequestMatcher` types against your pinned dependency; do not assume all 5.x/6.x releases share identical DSL or path-matching behavior.

### 10.1. Do Not Mechanically Port "requiresInsecure" to New Configs

Some legacy configs forced parts of a site onto HTTP. Given modern browsers, session cookies, HSTS, and sensitive APIs, deliberately downgrading **HTTPS back to HTTP** should be re-evaluated—not blindly preserved during migration.

### 10.2. Pick the Right API Without Skipping Tests

After migrating `requiresChannel` to `redirectToHttps`, a different implementation may alter status codes, `Location` formatting, port mapping, or matchers. What must hold is the **security invariant**, not assuming every response byte matches the old release.

## 11. WebFlux: Selecting HTTPS Redirects with httpsRedirectWhen

Reactive WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`; its `redirectToHttps(...)` API predates the new Servlet API.

Default Reactive redirect pattern:

```java
import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableWebFluxSecurity
class ReactiveHttpsSecurity {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .redirectToHttps(withDefaults())
            .csrf(withDefaults())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/health").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(withDefaults())
            .build();
    }
}
```

`ServerHttpSecurity.HttpsRedirectSpec` exposes `httpsRedirectWhen(...)` taking a **Reactive exchange matcher** to customize conditions. Never confuse it with Servlet's `HttpsRedirectConfigurer.requestMatchers(...)`.

### 11.1. Avoid Matchers That Check Path While Forgetting Scheme

An overly broad custom matcher can return "match" even on HTTPS requests. If the redirect filter trusts it and keeps issuing HTTPS redirects, a loop occurs. In the example below, we **match only requests that actually use the HTTP scheme and fall inside the selected path**:

```java
@Bean
SecurityWebFilterChain scopedHttps(ServerHttpSecurity http) {
    ServerWebExchangeMatcher httpBrowserArea = exchange -> {
        String scheme = exchange.getRequest().getURI().getScheme();
        String path = exchange.getRequest()
            .getPath().pathWithinApplication().value();

        boolean isHttp = "http".equalsIgnoreCase(scheme);
        boolean isBrowserArea =
            path.equals("/browser") || path.startsWith("/browser/");

        return (isHttp && isBrowserArea)
            ? ServerWebExchangeMatcher.MatchResult.match()
            : ServerWebExchangeMatcher.MatchResult.notMatch();
    };

    return http
        .redirectToHttps(redirect ->
            redirect.httpsRedirectWhen(httpBrowserArea)
        )
        .authorizeExchange(auth -> auth
            .pathMatchers("/browser/**").authenticated()
            .anyExchange().denyAll()
        )
        .build();
}
```

**Conditions of this example:**

- This is a **matcher illustration**. Real apps should use official WebFlux route matchers for their version instead of raw prefix checks when path semantics are complex.
- `scheme` must reflect the **trusted external scheme** behind proxies, never raw client-supplied `X-Forwarded-Proto`.
- The rule does not secure routes outside `/browser/**` with HTTPS; `denyAll` is not encryption. Better yet, protect the entire public hostname at the edge.
- `ServerWebExchangeMatcher` and `MatchResult` are Reactive abstractions; never use Servlet `RequestMatcher`.
- Even when the matcher rejects HTTPS, test against real exchange URIs/schemes and the actual deployment topology.

### 11.2. Never Use containsKey(X-Forwarded-Proto) as a "Trust Check"

An easy mistake:

```java
// Only checks header presence; DOES NOT prove a trusted proxy.
.httpsRedirectWhen(exchange ->
    exchange.getRequest().getHeaders()
        .containsKey("X-Forwarded-Proto")
        ? ServerWebExchangeMatcher.MatchResult.match()
        : ServerWebExchangeMatcher.MatchResult.notMatch())
```

Clients can send that header whenever the edge fails to strip/overwrite it. Such a custom condition can misroute requests, trigger loops, or trust spoofed hostname info.

Process forwarding metadata **at the trust boundary** before Spring Security evaluates rules, or move redirects to the edge.

## 12. Do Not Inadvertently Scope HTTP Redirects by Login State

Some developers write:

- Anonymous → redirect HTTP to HTTPS.
- Authenticated → skip redirect because "they already have a session."
- Only `/login` → HTTPS.
- Post-login → HTTP content to save TLS overhead.

This mindset is unsuitable for any system holding sensitive data. TLS must protect **requests and responses at every stage**, including session cookies, CSRF tokens, HTML, JS, API payloads, and file downloads.

**The key question is not "has the user logged in?" but "which public requests are allowed over plaintext HTTP?"** In most modern browser apps, the answer is **no request carrying sensitive data**.

### 12.1. Public Assets Can Also Need HTTPS

A public JavaScript file may not be secret, yet if loaded over HTTP, an on-path attacker can alter its contents. That script executes inside the app's origin and can compromise session data. Never enforce HTTPS only on `authenticated()` endpoints.

### 12.2. Path-Based Redirects Do Not Replace CSP/SRI

HTTP→HTTPS protects transport, yet you still need:

- CSP on HTML from the right host.
- Subresource Integrity when appropriate for third-party assets.
- Output encoding/sanitization against XSS.
- Content-type/`nosniff` on downloads.
- `Cache-Control` preventing private data from leaking to other users.

## 13. HTTP Firewall and URL Normalization When Selecting Paths

Requests with non-standard paths may be decoded or normalized differently across the edge, container, and Spring Security:

```text
/browser/%2e%2e/api/private
/browser//dashboard
/browser;param=x/dashboard
/browser%2Fdashboard
```

The issue is not whether a redirect emits 3xx for a given string, but:

1. The edge might normalize URLs before matchers run.
2. Servlet `StrictHttpFirewall` or Reactive `StrictServerWebExchangeFirewall` may reject the request.
3. Authorization matchers might see a different path than the handler.
4. A re-encoded redirect path might resolve to a different route on the second HTTPS request.

**Never relax the firewall** merely because a URL "needing redirect" returns 400. Verify whether the request is legitimate and prove authorization invariants hold.

### 13.1. A Test You Must Include

With user Bob lacking permission to read Alice's data:

- Send canonical URL over HTTPS → rejected by object authorization.
- Send unusual URL representations over HTTP/HTTPS → never returns Alice's data.
- If the edge redirects paths, check that the post-redirect URL is handled consistently.
- Never accept "redirect succeeded" as proof that object permissions work.

## 14. PortMapper: Redirect URLs Can Be Wrong Even When Matchers Are Right

In Servlet, `PortMapper` maps HTTP ports to HTTPS ports when generating `Location`. Default configurations map 80→443 and 8080→8443.

Example test environment using HTTP 9090 and HTTPS 9443:

```java
@Bean
SecurityFilterChain testPorts(HttpSecurity http) throws Exception {
    return http
        .redirectToHttps(Customizer.withDefaults())
        .portMapper(ports -> ports
            .http(9090).mapsTo(9443)
        )
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .build();
}
```

**Note:**

- `PortMapper` does not open port 9443; the TLS listener must be configured separately on the server or edge.
- If public HTTPS is 443 while backend HTTP is 8080, `Location` must use the **public origin**, not infer port 8443 from the backend port.
- With multiple proxies, obtain external host/port from trusted metadata or delegate redirects entirely to the edge.

### 14.1. Testing Non-Standard Port Redirects

Tests must set the request server port seen by the redirect handler. Example:

```java
mvc.perform(get("/health")
        .secure(false)
        .with(req -> {
            req.setScheme("http");
            req.setServerName("localhost");
            req.setServerPort(9090);
            return req;
        }))
   .andExpect(status().is3xxRedirection());
```

To be thorough, assert `Location` is `https://localhost:9443/health` **if that matches your actual config contract**, and verify with a TLS client that port 9443 actually accepts HTTPS.

## 15. Loop Type A: TLS Terminates at Proxy, Backend Sees HTTP

This is the most frequent cause of "too many redirects" when deploying Spring Boot to production:

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as Reverse proxy (TLS :443)
    participant S as Spring Security backend (:8080 HTTP)
    B->>E: GET https://admin.example.com/dashboard
    E->>S: GET http://backend:8080/dashboard
    Note over S: Sees only HTTP unless external scheme is restored
    S-->>E: 3xx Location: https://admin.example.com/dashboard
    E-->>B: 3xx Location: https://admin.example.com/dashboard
    B->>E: GET https://admin.example.com/dashboard
    E->>S: GET http://backend:8080/dashboard
    Note over B,S: Loops endlessly
```

The backend believes it is redirecting an HTTP client. In reality, the browser **is already speaking HTTPS** with the edge and keeps coming back to the same URL.

### 15.1. Two Architectural Fixes, Not Two Hacks

**Option A — Edge owns redirects.**

- Edge accepts public HTTP:80 and redirects/rejects per policy.
- Edge terminates public TLS:443.
- Backend accepts requests only from the edge and makes no public HTTP→HTTPS redirect decisions.
- Edge can emit HSTS on HTTPS responses.
- Spring Security retains authn/authz/CSRF/headers as designed.

**Option B — App owns redirects using trusted external scheme.**

- Edge strips/overwrites client-supplied forwarded headers.
- Backend is callable only by trusted proxies.
- Container/framework resolves forwarded scheme/host/port before Spring Security.
- Public HTTPS reaching the app is recognized as secure → **no further redirect**.
- Public HTTP reaching the app (if forwarded by design) redirects to the right public URL.

Either option must be tested before and behind the proxy, not just on localhost.

### 15.2. Why Disabling CSRF Never Fixes an HTTPS Loop

CSRF runs on unsafe requests, not when an HTTPS GET repeatedly gets `Location` to the same URL. Disabling CSRF increases risk without supplying a trusted scheme. Similarly, relaxing HTTP firewall or opening CORS "allow all" never fixes a TLS termination loop.

## 16. Forwarded Headers: Fixing Scheme Without Opening Spoofing

A proxy can send:

```http
Forwarded: for=198.51.100.10;proto=https;host=admin.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: admin.example.com
X-Forwarded-Port: 443
```

`198.51.100.10` is an example address. These headers **are not inherently trustworthy**. If an attacker can send `X-Forwarded-Proto: https` from the Internet and the backend trusts it, a real HTTP request can be treated as HTTPS; if an attacker supplies an arbitrary `X-Forwarded-Host`, `Location` can point to a malicious hostname.

### 16.1. Required Boundaries

1. The Internet-facing edge must **strip/overwrite** `Forwarded` and `X-Forwarded-*` from untrusted sources.
2. The backend must accept connections only from trusted proxies; an internal network does not imply blindly trusting every caller.
3. Every hop in CDN → LB → ingress → backend needs clear rules on preserving vs. replacing metadata.
4. Public hostnames/ports are canonicalized against an allowlist rather than echoing raw client `Host`/`X-Forwarded-Host`.
5. If using mTLS between proxy and backend, it authenticates the workload/hop but **does not replace user authorization**.

### 16.2. Spring Boot Forwarded Strategy

In a trusted-proxy topology, Spring Boot can be configured with:

```yaml
server:
  forward-headers-strategy: framework
```

Depending on runtime, `native` may fit better. Servlet uses `ForwardedHeaderFilter` or container integration; WebFlux uses `ForwardedHeaderTransformer` or runtime equivalents.

**Do not treat a Boot property as a trust control.** It only interprets URLs/schemes from forwarded metadata. The proxy itself must guarantee the metadata is trustworthy.

### 16.3. Spoofing Tests Matter More Than "Clean" Configs

Test in an authorized environment:

- Normal HTTPS request through the edge → no loop.
- Public HTTP GET through the edge → redirects to the right public host.
- Client spoofs `X-Forwarded-Proto: https` on a public HTTP request → does not make the edge/backend skip HTTPS enforcement.
- Client spoofs `X-Forwarded-Host: attacker.example.net` → never produces a `Location` pointing to the attacker's host.
- Internal backend port is unreachable from untrusted networks.

## 17. Loop Type B: Canonical Host and Trailing Slash

A redirect loop does not always involve TLS. Consider:

```text
http://example.com/start
  -> https://example.com/start
  -> https://www.example.com/start
  -> http://example.com/start
  -> ...
```

At least three rules are fighting:

1. HTTP→HTTPS.
2. Apex→www.
3. www→apex or legacy canonical host logic.

Another pattern:

```text
https://app.example.com/dashboard
  -> https://app.example.com/dashboard/
  -> https://app.example.com/dashboard
  -> ...
```

This stems from proxies, routers, or controllers disagreeing on trailing slashes.

### 17.1. Design One Canonicalization Policy

Decide clearly:

- Public scheme is `https`.
- Canonical host is `app.example.com` **or** `www.app.example.com`, never both simultaneously.
- Public port is 443 (or a documented test port).
- Paths and queries are preserved/normalized per contract without altering resources or introducing open redirects.
- Trailing-slash policy belongs to one router so proxies and apps do not emit conflicting rules.
- Redirects complete in one or a bounded few steps rather than bouncing across rewrite layers.

**Never** construct `Location` from an unvalidated `Host` supplied by an attacker. Redirecting to an attacker-controlled domain is not only an availability bug—it creates phishing and open-redirect risk.

## 18. Loop Type C: Login, Logout, or OAuth/OIDC Redirects

A `302` is not always an HTTPS upgrade.

Example:

```http
HTTP/1.1 302 Found
Location: /login
```

This can be an **authentication entry point**. When the external URL is HTTPS, a client following `/login` stays on HTTPS.

Other flows:

- After login, the app redirects to `/dashboard`.
- Without a session, `/dashboard` redirects back to `/login`.
- OAuth2/OIDC sends the browser to the IdP's authorization endpoint.
- After callback, the app redirects back to the saved URL.

### 18.1. A Login Loop Is Not Necessarily Caused by redirectToHttps

Suppose the browser logs in, yet the session cookie is omitted on the next request due to wrong `SameSite`/`Secure`/`Domain`/`Path`. The app sees an anonymous user and keeps redirecting to `/login`, even though HTTPS redirects worked fine.

Check:

1. Does the post-login response include `Set-Cookie`?
2. Does the cookie carry `Secure` over HTTPS and appropriate attributes?
3. Does the browser send the cookie on the next request?
4. Is the session stored/restored across backend nodes?
5. Does the CSRF token rotate after login/session rotation?
6. Does redirecting back to the saved request preserve the right scheme/host behind the proxy?

### 18.2. OAuth2/OIDC Loops Require Checking Callback URIs

If the backend sees internal HTTP and generates `redirect_uri=http://...` in OAuth flows, the IdP may reject the callback or bounce to another URL, looping the flow.

Verify the **public HTTPS redirect URI** in the IdP allowlist, trusted forwarding, and browser cookie context. Never "fix" it by accepting arbitrary client-supplied `redirect_uri` values or loosening callback domain checks.

### 18.3. Read Location Before Concluding

| `Location` | Likely Redirect Type |
| --- | --- |
| `https://app.example.com/same-path` after HTTP request | HTTPS upgrade |
| `https://app.example.com/same-path` after HTTPS request | Possible redirect loop due to backend scheme |
| `/login` | Authentication entry point |
| `https://idp.example.net/authorize?...` | OAuth/OIDC login |
| `/dashboard` after login POST | Login success handler |
| `/receipt/42` after POST | Post/Redirect/Get |
| `https://www.example.com/same-path` | Canonical host redirect |
| `/path/` from `/path` | Trailing slash/path normalization |

Statuses 301/302/307/308 clarify semantics, yet **target URL and issuing actor** remain the decisive evidence.

## 19. Loop Type D: HSTS and Browser State Causing Misdiagnosis

HSTS is not a server redirect. Once a browser caches:

```http
Strict-Transport-Security: max-age=31536000
```

it can upgrade `http://app.example.com` to `https://app.example.com` **before issuing an HTTP request**. DevTools may show a browser-internal redirect/upgrade rather than a server `3xx`.

### 19.1. Distinguish HSTS Upgrades from Server Loops

- An HSTS upgrade does not loop over the network; it is a local scheme-upgrade policy.
- A server loop produces repeated HTTP 3xx network responses with `Location` headers.
- When a browser already knows HSTS, test the edge's HTTP redirect with an HTTP client that has no cached HSTS state.
- Standard `curl` does not enforce CORS/CSP like a browser; `curl` HSTS support depends on explicit flags, so never infer browser behavior straight from `curl`.

### 19.2. HSTS includeSubDomains Can Change Staging Tests

If a parent domain emits `includeSubDomains`, browsers can enforce HTTPS on `staging.example.com` even if staging does not emit HSTS itself. As a result, a clean browser profile and an existing profile may behave differently on HTTP redirect tests.

Record browser state, exact hostname, and parent-domain policies in test reports; avoid long-lived HSTS/preload on organizational domains without subdomain inventories and rollback plans.

## 20. Loop Type E: Wrong Port and Unaligned External Scheme

Example:

```text
Browser HTTPS https://app.example.com:443
Proxy HTTP http://backend:8080
Backend Location: https://app.example.com:8443/profile
```

Clients may not reach port 8443, or the edge may issue another redirect. When a backend applies default PortMapper 8080→8443 while public HTTPS is 443, the root bug is **confusing the internal port with the public port**.

### 20.1. What to Do

- Choose the public canonical URL based on DNS/scheme/port reachable by browsers.
- If the edge owns redirects, never let container ports leak into `Location`.
- If the backend owns redirects, rely on trusted external scheme/host/port.
- Test non-standard local mappings separately from public endpoints; never treat MockMvc on port 8080 as proof of production.
- TLS certificates must match the public hostname, and listeners must exist on the target port.

## 21. Finding Loops with a Bounded Trace Workflow

Do not start by randomly adding or removing filters. Follow a structured workflow:

1. **Record the starting URL**: scheme, host, port, path, query (redact secrets).
2. **Disable auto-follow** on the HTTP client for the first probe; record status and `Location`.
3. **Follow up to a fixed hop limit**, logging each source→target pair.
4. **Tag the redirect issuer**: browser HSTS, CDN, load balancer, Spring Security HTTPS, auth entry point, controller, or IdP.
5. **Verify the external scheme** the backend actually sees after trusted forwarding.
6. **Check the chain + matcher** handling the request, especially with multiple chains.
7. **Inspect cookies/sessions** if the loop passes through `/login`.
8. **Inspect canonical host/port/path** if the loop flips schemes or URLs.
9. **Fix the root cause at the owning layer**, never by disabling CSRF or authorization to hide symptoms.
10. **Add regression tests** for initial HTTP, valid HTTPS, and a valid business request.

```mermaid
flowchart TD
    S["Request redirected multiple times"] --> A{"Does Location repeat the same HTTPS URL?"}
    A -- Yes --> P["TLS termination + trusted forwarding + redirect owner"]
    A -- No --> B{"Do host/port/path bounce back and forth?"}
    B -- Yes --> C["Canonical host, port mapper, slash/path rewrites"]
    B -- No --> D{"Does Location return to /login or IdP?"}
    D -- Yes --> L["Session cookie, auth entry point, callback URI"]
    D -- No --> H{"Did browser upgrade http before request?"}
    H -- Yes --> T["HSTS/HTTPS-first: separate browser from server 3xx"]
    H -- No --> E["Inspect every edge/app hop, status, and chain matcher"]
    P --> V["Targeted fix + HTTP/HTTPS tests"]
    C --> V
    L --> V
    T --> V
    E --> V
```

### 21.1. Sample Sanitized Trace Log

```text
Request #1
  URL: http://admin.example.com/dashboard
  Status: 308
  Location: https://admin.example.com/dashboard
  Redirect owner: ingress HTTP :80

Request #2
  URL: https://admin.example.com/dashboard
  Status: 302
  Location: https://admin.example.com/dashboard
  Redirect owner: backend HTTPS redirect filter (suspected)

Request #3
  URL: https://admin.example.com/dashboard
  Status: 302
  Location: https://admin.example.com/dashboard
  Redirect owner: backend again
Conclusion to verify:
  Backend receives HTTP from ingress and lacks trusted external scheme.
```

This is an **illustrative trace**, not output from a live run. Never include cookie values, `Authorization` headers, session IDs, CSRF tokens, or OAuth codes in shared logs.

## 22. Curl: Inspect Step by Step Instead of Only the Final 200

Run only against authorized hostnames/systems and non-sensitive endpoints.

### 22.1. First Request Without Auto-Follow

```bash
curl -sS -D - -o /dev/null http://admin.example.com/health
```

Check status/`Location`. Never send cookies or passwords over HTTP to probe redirects.

### 22.2. Trace with a Hop Cap

```bash
curl -sS -L --max-redirs 8 \
  -D - -o /dev/null \
  http://admin.example.com/health
```

Use for **secret-free GETs**; it prints headers for each hop. If a loop exists, redirects hit the cap; inspect the `Location` sequence to classify it.

### 22.3. Check Real HTTPS

```bash
curl -v -D - -o /dev/null \
  https://admin.example.com/health
```

Never pass `-k`/`--insecure` in checks intended to confirm certificates/hostnames. If an internal test client uses a custom trust store, document the permitted trust root and rationale.

### 22.4. Test Unsafe Methods Safely

Use only a side-effect-free test endpoint and harmless payload:

```bash
curl -i -X POST \
  http://admin.example.com/_redirect-test \
  -H 'Content-Type: text/plain' \
  --data 'no-secret-test-only'
```

Never auto-follow POST redirects without an idempotent test endpoint and full understanding of how clients switch/preserve methods under 301/302/307/308.

## 23. MockMvc: Testing Servlet Matchers and In-App Loops

With `spring-security-test` and `MockMvc` wired to the Servlet security filter chain, include both HTTP and HTTPS cases.

### 23.1. HTTP GET Matching Redirect Matcher

```java
@Test
void insecureBrowserGetRedirectsToHttps() throws Exception {
    mvc.perform(get("/browser/dashboard")
            .secure(false)
            .with(request -> {
                request.setScheme("http");
                request.setServerName("admin.example.com");
                request.setServerPort(80);
                return request;
            }))
        .andExpect(status().is3xxRedirection())
        .andExpect(header().string(
            "Location", startsWith("https://admin.example.com/")));
}
```

This test requires importing Hamcrest's `startsWith`, a route/chain with `redirectToHttps` enabled, and the matching matcher.

### 23.2. HTTPS GET Must Not Redirect to the Same URL

```java
@Test
void secureBrowserGetDoesNotRedirectToSameUrl()
        throws Exception {
    mvc.perform(get("/browser/dashboard")
            .secure(true)
            .with(request -> {
                request.setScheme("https");
                request.setServerName("admin.example.com");
                request.setServerPort(443);
                return request;
            })
            .with(user("alice")))
        .andExpect(status().isOk());
}
```

Assumes `/browser/dashboard` exists, principal Alice has access, and the handler returns 200. Adjust status assertions to match your contract. **What must be proven** is the absence of an endless HTTPS upgrade loop.

### 23.3. Testing Routes Outside the Matcher

```java
@Test
void unrelatedRouteDoesNotAccidentallyBypassPolicy()
        throws Exception {
    mvc.perform(get("/internal/health")
            .secure(false))
        // Assertion must match your security design:
        // reject, redirect at edge, or restrict to internal network.
        .andExpect(status().is4xxClientError());
}
```

**Note:** this sample assertion fits a deliberate reject policy; it does not apply if the edge redirects publicly or an internal endpoint is intentionally permitted. Align tests with the real environment and chains. Every route must be classified so HTTP is never left open unintentionally.

### 23.4. HTTP POST Must Cause No Side Effects

```java
@Test
void insecureApprovalPostMustNotUpdateOrder() throws Exception {
    mvc.perform(post("/api/orders/42/approve")
            .secure(false)
            .with(request -> {
                request.setScheme("http");
                request.setServerName("admin.example.com");
                request.setServerPort(80);
                return request;
            }));

    assertThat(orderRepository.findById("42").orElseThrow()
            .getState())
        .isEqualTo(OrderState.PENDING);
}
```

This is a **test skeleton**; add status/`Location` assertions matching your policy and provide a fixture with valid permissions/CSRF if you want to prove **the HTTP gate specifically** blocked execution. If tokens and permissions are missing simultaneously, unchanged state might be due to CSRF/authorization rather than redirects.

### 23.5. Limits of MockMvc

`secure(true)` only simulates a secure request; `MockMvc` **does not verify TLS handshakes, certificates, public ingress, forwarding trust, or browser HSTS state**. If the edge owns redirects, do not force `MockMvc` to expect a backend 3xx that the design never emits.

## 24. WebTestClient: Testing Reactive Redirect Predicates

With `WebTestClient` integrated with Spring Security WebFlux, you can test URI/scheme metadata.

### 24.1. HTTP Within Redirect Scope

```java
@Test
void reactiveInsecureBrowserRequestRedirects() {
    webTestClient.get()
        .uri("http://admin.example.com/browser/dashboard")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader()
        .exists("Location");
}
```

To verify the target URL:

```java
webTestClient.get()
    .uri("http://admin.example.com/browser/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Location",
        "^https://admin\\.example\\.com(?::443)?/browser/dashboard$"
    );
```

### 24.2. HTTPS Does Not Loop

```java
@Test
void reactiveHttpsBrowserRequestProceeds() {
    webTestClient.mutateWith(mockUser("alice"))
        .get()
        .uri("https://admin.example.com/browser/dashboard")
        .exchange()
        .expectStatus().isOk();
}
```

Assumes appropriate handlers and mock principal. If a custom `httpsRedirectWhen` forgets to inspect the scheme, this test catches HTTPS requests still being redirected.

### 24.3. Important Notes on WebTestClient

- `bindToApplicationContext` or router-bound clients may only simulate URI/scheme.
- `bindToServer` may make real network calls requiring an HTTPS listener/certificate.
- Tests must verify which `SecurityWebFilterChain` handles the request and that `ServerWebExchange` receives the expected scheme.
- When proxies exist in production, add E2E tests outside `WebTestClient`.
- `mockUser` and `csrf` are test helpers; they do not prove real login/password/session lifecycles.

## 25. Request Selection in Multi-Hostname, Multi-Chain Topologies

Suppose an organization runs:

- `https://app.example.com`: browser/session.
- `https://api.example.com`: bearer API.
- `https://ops.example.com`: observability, VPN-only.
- `https://legacy.example.com`: legacy service.

### 25.1. Does One Policy Fit All?

**HTTPS everywhere is the right goal for Internet-facing surfaces**, yet **redirect behavior** can differ by host:

| Host | Public HTTP GET | Public HTTP POST | Channel / Owner |
| --- | --- | --- | --- |
| app.example.com | Redirect to canonical HTTPS | Reject / no sensitive payload | Edge; backend session/CSRF |
| api.example.com | Redirect or reject per API contract | Reject HTTP; direct HTTPS clients | Gateway/API owner |
| ops.example.com | Public HTTP unreachable | Unsupported | VPN/ingress access policy |
| legacy.example.com | Migration plan to HTTPS | Block sensitive HTTP transactions | Migration plan, avoid reckless HSTS |

Remember: **"do not redirect" does not mean "allow HTTP."** A host can expose no HTTP listener at all—a different policy from returning 3xx.

### 25.2. Never Let Path Matchers Replace Network Policies

If `/internal/health` has an HTTP exception on the backend, enforce entry restrictions via internal network/hostname controls. Never let public attackers reach `backend:8080` directly to bypass HTTPS policy.

### 25.3. When APIs Are Bearer-Only

Never turn off all CSRF or redirects just because JWTs are used. Verify:

- The API truly rejects cookies/ambient browser credentials in the bearer-only chain.
- Authentication validates signatures, issuers, audiences, and expirations.
- Authorization by scopes and owner/tenant still runs.
- Transport still requires HTTPS for tokens and payloads, even if CSRF threat models differ from browser sessions.

## 26. CORS Preflight: A Special Request in Redirect Decisions

A SPA from `https://portal.example.com` calling `https://api.example.com` with custom headers typically sends a preflight:

```http
OPTIONS /api/orders/42/approve HTTP/1.1
Host: api.example.com
Origin: https://portal.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflights normally **carry no cookie/session**. If a request mistakenly targets `http://api.example.com` and gets redirected, the browser may block mixed content from the HTTPS page or reject following preflight redirects.

**Recommended design:**

1. Configure the frontend with the HTTPS API base URL from the start.
2. Process the CORS allowlist on the **target HTTPS origin**.
3. Handle preflights before authentication can reject cookie-less requests.
4. Never use `Access-Control-Allow-Origin: *` on credentialed CORS responses.
5. Keep CSRF checks on real POSTs using session cookies, plus object-level permissions.

Never add an exception allowing "Internet-wide HTTP OPTIONS" just to silence a CORS error. Any HTTP OPTIONS traffic needs explicit transport and CORS policy.

## 27. Cookies, CSRF Tokens, and User Journeys After Redirection

One successful HTTPS request does not prove the login/session flow works. With browser cookie sessions:

```http
Set-Cookie: SESSION=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This illustrates attributes to verify, **not a guarantee that the framework adds them automatically on every runtime**.

### 27.1. Secure and SameSite Cookies

- `Secure` instructs browsers to send cookies only over qualifying HTTPS connections (with browser localhost exceptions; never rely on those for production).
- `HttpOnly` restricts direct JS reads of cookies, yet does not stop XSS from issuing same-origin requests.
- `SameSite` governs cookie transmission in site contexts; it is not the same as CORS/same-origin.
- `Domain/Path` must match the target hostname and routes; otherwise login redirects can loop because the cookie is never sent back.
- For cross-site cookies, `SameSite=None` typically requires `Secure`, and browsers enforce additional third-party cookie restrictions.

### 27.2. CSRF Tokens After Login/Logout

- CSRF remains necessary for unsafe requests relying on browser ambient credentials.
- Tokens/repositories can rotate after authentication/session rotation or logout.
- The SPA must fetch and refresh tokens rather than holding stale ones indefinitely.
- When tokens are missing, the backend rightly returns 403; never disable CSRF to "fix" a loop.
- Distinguish `403` CSRF failures from `302` login redirects and `3xx` HTTPS upgrades.

### 27.3. Session Replay Tests

After logout, try replaying the old session cookie in a test environment. If the client can still read private resources, that is a session invalidation, persistence, or cache bug—not an HTTP→HTTPS redirect bug.

## 28. HSTS and Loops: Choosing a Consistent Policy Owner

HSTS is `Strict-Transport-Security` on **valid HTTPS responses**:

```http
Strict-Transport-Security: max-age=31536000
```

Although Spring Security can write HSTS when requests are recognized as secure, if a backend only sees HTTP behind TLS termination, **the edge may be a better owner** for HSTS, especially for proxy-generated error pages.

Do not swap HSTS for redirects or vice versa:

- Redirects serve clients without cached HSTS policies (when clients follow redirects).
- HSTS prevents browsers with cached/preloaded policies from sending HTTP requests in the future.
- `includeSubDomains` can affect hosts unrelated to your app.
- `preload` requires explicit submission/eligibility; adding the directive does not add the domain to browser lists automatically.
- `max-age=0` does not clear parent-domain policies or published preloads.

**Testing:** check final HTTPS responses for right HSTS. Because HSTS-aware browsers may not send HTTP onto the wire, test HTTP server redirects with a client lacking HSTS state.

## 29. Observability and Logging Without Leaking Credentials

A redirect loop can generate thousands of requests. Full payload logging in production wastes resources and risks storing secrets.

Fields to log carefully:

- Trace/request ID (non-credential).
- Timestamp, method, scheme recognized at a **trusted** layer, normalized hostname.
- Route group/security chain identifier if appropriate observability hooks exist.
- Status and **redirect type**, without logging sensitive query strings.
- Hop that produced the response: CDN, ingress, app, or auth entry point.
- Hop count followed in probes and loop shape detected.

Never log:

- `Cookie`/`Set-Cookie` values, `Authorization` headers, access/refresh tokens.
- CSRF tokens or passwords.
- Full OAuth callback URLs carrying real `code`/`state`.
- PII in queries/paths unless permitted.

**Observability should aid debugging**, never turn request logs into a new credential-leakage vector.

## 30. Minimum Test Matrix for Request Selection and Loop Prevention

| Test ID | Scenario | Required Evidence | Test Level |
| --- | --- | --- | --- |
| R-01 | Valid public HTTP GET | 3xx/reject per policy; returns no private data | Edge or app |
| R-02 | Public HTTP HEAD | Appropriate status/Location | Edge/app |
| R-03 | Sensitive public HTTP POST | Executes no business body; leaves data unchanged | Edge + DB |
| R-04 | HTTPS GET right hostname | Does not redirect HTTPS back to itself | App + edge |
| R-05 | HTTPS POST missing CSRF | Blocked; state unchanged | MockMvc/WebTestClient |
| R-06 | Valid authorized HTTPS POST | Legitimate feature succeeds | Integration |
| R-07 | API vs. browser chains | Each request hits expected chain and HTTPS policy | Security integration |
| R-08 | Route outside redirect matcher | Not unintentionally left open on HTTP | Security + edge |
| R-09 | Port 9090→9443 in test | `Location` carries configured port | Servlet MockMvc + TLS |
| R-10 | Public 443, backend 8080 | `Location` never leaks internal port | Edge E2E |
| R-11 | HTTPS behind TLS termination | No loop from backend seeing HTTP | Edge E2E |
| R-12 | Client spoofs `X-Forwarded-Proto` | Cannot bypass HTTPS requirement | Edge security |
| R-13 | Client spoofs `X-Forwarded-Host` | Causes no open redirect | Edge security |
| R-14 | Canonical apex/www | Hosts do not ping-pong | HTTP trace |
| R-15 | Slash/path normalization | Paths do not ping-pong | Router/edge |
| R-16 | Anonymous hits private route | Distinguishes HTTPS redirect from login redirect | Security integration |
| R-17 | OAuth2 callback | Matches public scheme/host/allowlist, no loop | Browser/IdP integration |
| R-18 | Browser with cached HSTS | May upgrade pre-network without misdiagnosing edge | Browser |
| R-19 | SPA OPTIONS preflight | Valid HTTPS CORS, not wrongly blocked by redirect/auth | Browser |
| R-20 | Login/logout cookies | Valid attributes and session invalidation | Browser/integration |
| R-21 | CSP on HTML document | Right policy on serving host, HTTPS assets load | Browser |
| R-22 | HTTP firewall encoded paths | Cannot bypass matcher/authorization | Edge + stack |
| R-23 | CDN-generated 4xx/5xx | HSTS/headers per edge ownership | Edge E2E |
| R-24 | Permanent redirect caching | Legacy clients not unexpectedly stuck on wrong host/port | Browser/E2E |

**Not all tests need the same tool.** Certificates/TLS and browser HSTS state must be tested outside `MockMvc`/`WebTestClient`; business state must be verified via integration tests and DB assertions.

## 31. Comprehensive Exercise: Moving Redirects from Application to Edge

### 31.1. Context

An HR application:

- `https://hr.example.com` runs Servlet Spring Security 6.5.
- `https://api.hr.example.com` runs WebFlux.
- Browsers authenticate with cookies and send CSRF on POSTs.
- Ingress terminates public TLS 443 and forwards internal HTTP to both backends.
- Servlet has `HttpSecurity.redirectToHttps(withDefaults())`.
- Reactive has `ServerHttpSecurity.redirectToHttps(withDefaults())`.
- Ingress was just configured for HTTP:80 → HTTPS:443.

After deployment:

1. Browsers hitting `https://hr.example.com/login` redirect repeatedly to the same URL.
2. `https://api.hr.example.com/api/me` occasionally emits `Location` containing `:8443`.
3. SPA calls `http://api.hr.example.com`, triggering CORS/mixed-content errors.
4. Once redirects are fixed, form POSTs return 403.
5. A user from another tenant guesses a download URL and reads a file.
6. A client sending a forged `X-Forwarded-Host` can alter the `Location` host.
7. CDN 502 responses lack HSTS.
8. An older browser profile shows no HTTP→HTTPS 3xx even though `curl` sees 3xx.

### 31.2. Practice Tasks

1. Draw the data flow marking **public TLS** and **backend HTTP**.
2. Define policies for GET/HEAD/POST/OPTIONS per hostname.
3. Choose edge or app as redirect owner, justifying the choice and explaining how loops are prevented.
4. Show how trusted forwarded metadata is handled so clients cannot spoof it.
5. Write one Servlet test for HTTP GET redirect and HTTPS GET non-loop.
6. Write one Reactive test for custom matcher or default redirect and HTTPS non-loop.
7. Verify public ports and port mappings never leak `8080/8443` wrongly.
8. Fix the SPA using an HTTPS API base URL without overly permissive CORS.
9. Distinguish 403 CSRF from redirect loops; keep CSRF and tenant-permission tests.
10. Verify final responses carry HSTS/cookies/CSP properly, including error pages.
11. Write a trace capped at 8 hops with tokens/cookies/PII redacted.
12. Build a regression suite with both legitimate and unauthorized requests.

### 31.3. Sample Responsibility-Based Resolution

| Symptom | Layer to Inspect | Adjustment Direction |
| --- | --- | --- |
| HTTPS login loop | Backend misreads external scheme | Edge owns redirects or proper trusted forwarding |
| `:8443` in Location | PortMapper/internal port | Use canonical public 443 |
| SPA calls HTTP API | Frontend base URL/CORS/mixed content | Direct HTTPS origin, CORS allowlist |
| POST 403 | CSRF/session/authorization | Supply valid token, never disable CSRF |
| Cross-tenant download | Service object authorization | Enforce tenant/ACL across all file routes |
| `X-Forwarded-Host` spoof | Edge trust boundary | Strip/overwrite headers and enforce host allowlist |
| Edge 502 missing HSTS | Edge-generated responses | Header policy on edge owner |
| Browser shows no 3xx | Cached HSTS / HTTPS-first | Use separate HTTP client to test server redirects |

**Acceptance criteria:** loops are eliminated without shrinking HTTPS coverage or opening unauthorized routes/APIs, POST/CSRF/session flows still operate, and every conclusion has test evidence from the appropriate layer.

## 32. Pre-Production Checklist for Redirect Rules

- [ ] Clear policy per public hostname, method, and client type.
- [ ] Legitimate clients and forms use HTTPS directly for requests with secrets or side effects.
- [ ] HTTP listeners only redirect or reject per policy; no private data returned.
- [ ] Only one clear redirect owner exists, or owners have non-overlapping boundaries.
- [ ] Chain matchers, redirect matchers, and authorization matchers are clearly distinguished.
- [ ] Servlet ≤6.4 uses appropriate `requiresChannel`; 6.5+ uses `redirectToHttps`.
- [ ] WebFlux uses `ServerHttpSecurity.redirectToHttps` and Reactive exchange matchers.
- [ ] Custom matchers never continue redirecting already-secure HTTPS requests.
- [ ] No route outside a chain or matcher is unintentionally left open on HTTP.
- [ ] Path rewrites, context paths, encoded URLs, and HTTP firewall are tested.
- [ ] Port in `Location` is the right public port, never exposing internal ports.
- [ ] TLS listeners and valid certificates are tested separately.
- [ ] Proxies strip/overwrite forwarded headers from untrusted clients.
- [ ] Backend accepts only trusted proxy connections; internal ports are not directly exposed.
- [ ] No open redirect via attacker-controlled `Host`/`X-Forwarded-Host`.
- [ ] Public HTTPS requests never emit `Location` looping back to themselves.
- [ ] Canonical host, trailing slash, login, and OIDC redirects form no cycles.
- [ ] Browser HSTS upgrades are distinguished from server-generated 3xx responses.
- [ ] HSTS appears on final HTTPS responses, not only mocked app responses.
- [ ] `Secure`/`HttpOnly`/`SameSite` cookies and session lifecycles are verified.
- [ ] CORS preflights run on the HTTPS API; frontend never calls HTTP URLs from HTTPS HTML.
- [ ] CSRF remains enabled for unsafe cookie-session requests; 403 tests confirm no side effects.
- [ ] CSP is verified on HTML from the right host; no HTTP mixed active content.
- [ ] OAuth2 callbacks/redirect URIs match the public HTTPS allowlist.
- [ ] Positive/negative tests exist in `MockMvc`/`WebTestClient` and E2E behind the edge.
- [ ] Redirect logs redact cookies, tokens, passwords, and PII.
- [ ] Permanent redirect caching and HSTS rollback were assessed before rollout.

## 33. Self-Check Questions

**1. Why is redirecting only `/login` insufficient?**  
Because session cookies, HTML/JS, APIs, file downloads, and private data traverse other routes over HTTP. HTTPS must apply appropriately across the entire public surface, not just the login page.

**2. Does `permitAll()` disable a chain's HTTPS redirect?**  
No. `permitAll` is an access-control decision; redirects operate at a separate filter/condition layer.

**3. How do `securityMatcher("/api/**")` and `redirectToHttps.requestMatchers(...)` differ?**  
`securityMatcher` picks requests entering the chain; `redirectToHttps.requestMatchers` picks requests inside that chain to redirect.

**4. Can Servlet 6.4 use the new `HttpSecurity.redirectToHttps`?**  
No; the new Servlet API arrived in 6.5. On 6.4, use `requiresChannel` per that version's DSL.

**5. Why can a WebFlux matcher that checks only path cause a loop?**  
Because it can match HTTPS requests too. Custom redirect conditions must inspect the reliably resolved scheme or rely on framework defaults.

**6. Why does TLS termination cause loops?**  
The browser already uses HTTPS while the backend sees internal HTTP, causing the backend to repeatedly emit redirects back to the same HTTPS URL.

**7. Can `X-Forwarded-Proto` from a client be trusted to skip redirects?**  
No. Proxies must sanitize and generate metadata, and the backend must trust only verified proxies.

**8. Why is `Location: /login` not an HTTPS redirect?**  
It can be a valid authentication redirect on an HTTPS connection. Identify both the actor and URL rather than looking solely at status 302.

**9. Why does a browser show no HTTP 3xx while curl does?**  
A browser with cached HSTS or HTTPS-first behavior can upgrade the URL before sending an HTTP request.

**10. Do `307/308` protect passwords sent in an initial HTTP POST?**  
No. The status code only governs the subsequent request; the initial POST already traveled over HTTP.

**11. Why can `PortMapper` produce the wrong `Location` behind an ingress?**  
Because it may use the backend port or inferred mapping instead of the canonical public HTTPS port if the app lacks trusted metadata.

**12. What is the best test to confirm a loop is gone?**  
An HTTPS test **through the public ingress** confirming no 3xx repeats the same URL, combined with HTTP redirect tests and negative/positive tests for login, CSRF, and business endpoints.

## 34. References

Consult documentation for **your exact Spring Security version**; method names, overloads, configurers, path matching, and defaults can vary across releases.

- [Spring Security 6.5 — Servlet Redirect to HTTPS](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/http.html).
- [Spring Security 6.5 — HttpsRedirectConfigurer Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/config/annotation/web/configurers/HttpsRedirectConfigurer.html).
- [Spring Security 6.5 — HttpSecurity Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/config/annotation/web/builders/HttpSecurity.html).
- [Spring Security 6.5 — Reactive Redirect to HTTPS](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/http.html).
- [Spring Security — ServerHttpSecurity Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.html).
- [Spring Security — Current Servlet HTTPS redirect](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html).
- [Spring Security — Current Reactive HTTPS redirect](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html).
- [Spring Security — Security Filter Chain Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html).
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html).
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html).
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html).
- [Spring Security — Servlet Security Headers/HSTS](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html).
- [Spring Security — Reactive Security Headers/HSTS](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html).
- [Spring Framework — Servlet forwarded headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Spring Framework — WebFlux forwarded headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers).
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html).
- [RFC 9110 — HTTP Semantics: Redirection](https://www.rfc-editor.org/rfc/rfc9110.html#name-redirection-3xx).
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797).
- [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Redirections).
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security).
- [MDN — Mixed Content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content).

**Conclusion:** Selecting requests to redirect is a **policy problem across hostnames, paths, methods, clients, chains, and topology**, not just adding a single `redirectToHttps` call. Clients carrying secrets must use HTTPS **before sending**, secondary routes must stay protected, matchers and redirect owners must be verified accurately, and loops from **TLS termination, forwarded headers, canonical hosts, port mappings, login/OIDC, or browser HSTS** must be prevented. A configuration is sound only when **HTTP executes no unintended data exposure or side effects, HTTPS never redirects in a loop, and CSRF/CORS/CSP/session/authorization tests pass across Servlet, WebFlux, and the browser–proxy–backend path**.
