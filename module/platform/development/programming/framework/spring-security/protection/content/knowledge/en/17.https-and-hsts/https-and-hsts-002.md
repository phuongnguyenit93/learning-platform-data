# Redirecting HTTP Requests to HTTPS

> **Chapter:** HTTPS and HSTS  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. This lesson dives into designing **HTTP → HTTPS redirects** on **Servlet** and **Reactive WebFlux**, coordinating with reverse proxies/TLS termination, browsers, and tests that prevent security regressions.

## 1. Problem Statement: What Should the Application Do When a User Visits HTTP?

Suppose an order management site is served at `https://shop.example.com`. A user enters:

```text
http://shop.example.com/orders/42
```

The organization wants the user directed to the corresponding HTTPS address and from then on only exchanging data over a valid TLS connection. A redirect response typically looks like this:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://shop.example.com/orders/42
Content-Length: 0
```

After receiving the response, the HTTP client can choose to send **a new request** to the address in `Location`. When connecting to `https://shop.example.com`, the client must verify the certificate and establish TLS before exchanging sensitive HTTP payloads.

Yet this is only part of the solution. Imagine a riskier scenario: a login form submits directly:

```http
POST /login HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

username=alice&password=<secret>
```

If this request already traveled **over unencrypted HTTP**, the password could have been exposed on the wire before the server had a chance to return `301`, `302`, `307`, or `308`. A redirect **does not retroactively turn the first HTTP request into HTTPS**.

Therefore, the goal of this lesson is not just calling a DSL method. We must design a **safe entry path**, **choose a single redirect owner**, **understand status code semantics**, **coordinate HSTS/cookies/sessions**, and **verify the final responses that real users receive**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain how HTTP→HTTPS redirects work at the HTTP layer and the security limitation of the **first request**.
2. Distinguish `301`, `302`, `303`, `307`, and `308` by permanence and rules for preserving or changing the HTTP method.
3. Choose where redirects live—reverse proxy/ingress, HTTP server, or Spring Security—while avoiding duplicate owners and redirect loops.
4. Write `HttpSecurity.redirectToHttps(...)` configurations for Servlet and `ServerHttpSecurity.redirectToHttps(...)` for WebFlux per version-appropriate APIs.
5. Handle trusted forwarded headers when TLS terminates at the edge without opening the door to header spoofing or open redirects.
6. Coordinate redirects with HSTS, `Secure` cookies, login/CSRF, CORS preflight, SPAs, WebSockets, and caching.
7. Design tests covering HTTP requests, HTTPS requests, different methods, wrong hostnames, paths/queries, reverse proxies, and real browsers.

## 2. Threat Model: Which Risks Does Redirecting Address?

An attacker controlling a Wi-Fi network or an intermediary device can read or modify plaintext HTTP traffic. If a user opens `http://shop.example.com`, an on-path attacker on the HTTP hop can try to tamper with the response **before** the client ever sees the redirect.

| Risk | How Does HTTP→HTTPS Redirect Help? | Limitations to Recognize |
| --- | --- | --- |
| User accidentally types `http://...` | Guides the client to switch to HTTPS | The initial HTTP request already hit the network |
| Old bookmarks/links still use HTTP | Redirects to the canonical HTTPS URL | Clients might not follow redirects or may cache old redirects |
| HTTP endpoint serves sensitive content | Avoids serving content over HTTP | Redirect does not erase data already sent in the HTTP request |
| On-path attacker alters initial HTTP response | Does not defend itself when the redirect response is unprotected | Cached/preloaded HSTS, HTTPS-first, direct HTTPS URLs |
| POST containing password sent over HTTP | Does not protect the already-transmitted body | Forms must submit directly to HTTPS; `Secure` cookies |
| API lacks object-level authorization | Does not solve this | Authentication, route/object authorization |
| Forged request using session cookie | Does not verify user intent | CSRF and cookie policy |
| XSS on an HTTPS page | Does not prevent script execution in the document | Output encoding/sanitization and CSP |
| Unusual URL bypasses matchers | Does not normalize request paths | HTTP firewall and proxy testing |
| Data mis-cached by CDN | Does not check ownership or cache keys | Cache-Control/CDN policies and A/B user tests |

**Invariant to achieve:** requests containing credentials or sensitive actions must be initiated directly over HTTPS (or upgraded by the browser **before sending**), rather than relying on a redirect after an HTTP transmission.

## 3. A Redirect Is a Two-Request Sequence, Not an In-Place Connection Upgrade

```mermaid
sequenceDiagram
    participant B as Browser / HTTP client
    participant E as HTTP endpoint (edge or server)
    participant T as HTTPS TLS endpoint
    participant A as Spring Security / Application
    B->>E: GET http://shop.example.com/orders/42
    E-->>B: 308 + Location: https://shop.example.com/orders/42
    Note over B: Client evaluates redirect policy
    B->>T: TLS handshake for shop.example.com:443
    Note over B,T: Verify certificate, hostname, trust chain
    B->>T: GET /orders/42 over TLS
    T->>A: HTTP request received by TLS endpoint
    A-->>B: Response (and security headers) over HTTPS
```

There are **two separate HTTP exchanges** here, which may differ in method, headers, or body depending on status codes and client behavior. You cannot simply assume every client will replay the exact same request.

Three key points:

- `Location` is a **target address**, not proof that the target holds a valid certificate.
- The client must support and **choose to follow redirects**; not every SDK or API client does so automatically.
- TLS begins only on the connection to the HTTPS target; the earlier request to the HTTP source has already taken place.

### 3.1. Role of the URL and HTTPS Origin

An origin is defined by scheme, hostname, and port. Moving from `http://shop.example.com` to `https://shop.example.com` **changes the origin**, even though the hostname is identical. Changing the scheme affects:

- `Secure` cookies and scheme-dependent SameSite rules.
- Browser same-origin policy/CORS if the page and API differ in scheme.
- Federated login redirect URIs (OAuth2/OIDC), absolute URLs, and callback allowlists.
- CSP `connect-src`, WebSocket `ws://` vs. `wss://`.
- Cache keys and canonical website URLs.

**Do not merely swap `http` for `https` while overlooking ports, hosts, paths, and actual origin policies.**

## 4. Five Redirect Status Codes to Distinguish

An HTTP redirect is not synonymous with a single fixed status code. Under HTTP semantics, common status codes include:

| Status | Permanence | Method Handling When Followed | Common Use Case |
| --- | --- | --- | --- |
| **301 Moved Permanently** | Permanent | Client **may** change POST to GET | Long-term canonical URL; consider caching |
| **302 Found** | Temporary | Client **may** change POST to GET | Temporary move, legacy browser flows |
| **303 See Other** | Temporary / points to another representation | Client uses GET/HEAD to the target per 303 semantics | Post/Redirect/Get **after** processing a POST |
| **307 Temporary Redirect** | Temporary | **Must preserve method** on automatic redirect | Preserving method/body during a temporary redirect |
| **308 Permanent Redirect** | Permanent | **Must preserve method** on automatic redirect | Long-term canonical HTTPS while preserving method |

With `301`/`302`, RFC 9110 permits user agents to rewrite POST to GET for historical compatibility; never rely on them to preserve a POST body. `307`/`308` forbid changing the method during automatic redirects, yet **that does not mean clients always follow them**; SDKs may require explicit configuration.

### 4.1. Does Keeping POST with 307/308 Make the First Request Safer?

No. Example:

```text
POST http://api.example.com/payments
    (sensitive body already traveled over HTTP)
       |
       v
HTTP 307 + Location: https://api.example.com/payments
       |
       v
POST https://api.example.com/payments
    (body may be re-sent over TLS)
```

Even though the second POST uses TLS, the first POST **was already transmitted in plaintext**. For methods with side effects, clients and proxies must also prevent business execution on the initial HTTP hit and watch out for duplicate submission risks.

**Rule of thumb:** legitimate clients must call HTTPS directly for sensitive transactions. If an HTTP POST hits a public endpoint, a safe policy may **reject it without processing** rather than encouraging retransmission of secrets.

### 4.2. 303 Is Not a General HTTP-to-HTTPS Upgrade Code

`303 See Other` is useful in **Post/Redirect/Get** after an application successfully processes a POST and wants the client to GET a result page. That is distinct from enforcing HTTPS on all HTTP requests. Do not confuse the two just because both use a `Location` header.

### 4.3. Caching and Rollback Effects of 301/308

Permanent redirects can be cached by clients, browsers, and caches, making subsequent host or port changes unpredictable. When testing a new hostname, pick an appropriate rollout strategy and avoid emitting permanent redirects with the wrong host or port.

Never assume deleting a rule on the server immediately clears redirects cached by clients or proxies. Test with both a clean browser profile and a previously visited profile.

### 4.4. Must You Always Use 308?

There is no single code right for every client. The choice depends on whether the redirect should be permanent or temporary, whether the method must be preserved, client support, cache semantics, and how unsafe HTTP methods are handled. For requests carrying passwords or tokens, the primary goal remains **never sending them over HTTP in the first place**.

## 5. How Do Redirects Differ from HSTS?

An HTTP redirect is sent by the **server/edge** after receiving an HTTP request. **HTTP Strict Transport Security (HSTS)** is a policy instructing the **browser** to remember that a hostname must use HTTPS on future visits.

```http
Strict-Transport-Security: max-age=31536000
```

- **Aspect** | **HTTP→HTTPS redirect** | **HSTS**
- Wait—let's keep the exact table format!

| Aspect | HTTP→HTTPS redirect | HSTS |
| --- | --- | --- |
| Who enforces it? | Server returns response; client decides to follow | Browser with known policy upgrades to HTTPS before requesting |
| Protects the first HTTP request? | **No** | Only when the browser already knows the policy or preload applies |
| Requires working TLS at target? | Yes | Yes; header is only learned from valid HTTPS |
| Applies to all HTTP clients? | Depends on whether client follows redirects | No; primarily HSTS-capable browsers/clients |
| Has subdomain scope? | Depends on per-host rules | `includeSubDomains` can apply |
| Has long-term impact? | Permanent redirects can be cached | Browser retains policy for `max-age` or via preload |

HSTS on an HTTP response **is not trusted by browsers** to establish a policy; it must come from a valid HTTPS response. Once HSTS is cached, a browser may **send no HTTP request onto the network at all** when a user types an HTTP URL, upgrading before sending. When testing server redirects, use an appropriate HTTP client and distinguish browser HSTS state.

### 5.1. The First Visit Still Needs a Plan

Standard HSTS has a first-visit gap before the browser learns the policy. Some browsers have HTTPS-first modes or HSTS preload lists, but do not assume these cover every host or client.

Risk-reduction measures include:

- Emit only HTTPS links, QR codes, email CTAs, and form actions.
- Use `Secure` session cookies and avoid secrets in query strings.
- Configure HTTP listeners only to redirect or reject, **never to serve private data**.
- Enable HSTS after HTTPS stabilizes; consider preload only for domains that truly meet requirements and have operational readiness.

## 6. Who Should Own Redirects: Edge, HTTP Server, or Spring Security?

There are three common options; do not turn them all on as uncoordinated independent rules.

```mermaid
flowchart TD
    B["Browser"] -->|"HTTP :80"| E{"Public reverse proxy / ingress?"}
    E -- Yes --> P["Edge receives HTTP\nredirects/rejects per policy"]
    E -- No --> L{"Does app have an HTTP listener?"}
    L -- Yes --> A["HTTP runtime / Spring Security\nredirects per config"]
    L -- No --> N["HTTP connection fails\nneed listener/edge to redirect"]
    P --> T["HTTPS :443 + valid certificate"]
    A --> T
    T --> S["Backend + Spring Security authn/authz"]
```

| Architecture | Appropriate Redirect Location | Reason |
| --- | --- | --- |
| Spring Boot behind public CDN/ingress | Usually at **edge/ingress** | Knows external scheme/host, owns HTTP and HTTPS listeners |
| Spring Boot directly serves both HTTP and HTTPS | HTTP server or **Spring Security** | Real HTTP requests reach the app to return redirects |
| Only HTTPS connector open on Spring Boot | Cannot redirect without an HTTP listener | HTTP clients get connection refused instead of 3xx |
| Multiple services sharing a domain | Shared gateway | Prevents inconsistent redirect hosts/ports per app |
| Machine-to-machine only API | Can **reject HTTP** instead of redirecting | Clients must use HTTPS from the start |

**Key principle:** designate a single **canonical URL and redirect owner** per hostname/path. If a backend receives only HTTP from the edge due to TLS termination, having the backend redirect every request it sees as HTTP easily creates a loop.

## 7. Model A — Redirect at Edge/Ingress

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Public reverse proxy
    participant A as Spring Boot HTTP backend
    C->>E: HTTP :80 GET /orders/42
    E-->>C: 308 Location: https://shop.example.com/orders/42
    C->>E: HTTPS :443 GET /orders/42
    E->>A: Internal HTTP GET /orders/42
    A-->>E: Response + Spring Security headers
    E-->>C: HTTPS response
```

The edge owns both HTTP and HTTPS public endpoints. The backend can listen only on an internal HTTP port with restricted network access. Users must not reach the backend directly.

### 7.1. Illustrative Nginx Example

```nginx
# Pattern example, not a production config to copy verbatim.
# Target hostname is pinned to avoid using client-supplied Host.
server {
    listen 80;
    server_name shop.example.com;

    return 308 https://shop.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /secure/path/fullchain.pem;
    ssl_certificate_key /secure/path/private-key.pem;

    # Only use includeSubDomains if the entire scope is ready.
    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        proxy_pass http://127.0.0.1:8080;

        # Assumes this edge directly receives public requests and
        # upstream trusts only headers overwritten by this edge.
        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Do not forward client-set Forwarded verbatim.
        proxy_set_header Forwarded "";
    }
}
```

Accompanying conditions:

1. Certificate paths in the example are **placeholders**; use proper secret/certificate management.
2. Using `$request_uri` preserves path/query, so assess sensitive data in URLs; never put tokens/passwords in query strings.
3. The rule pins `shop.example.com` rather than building `Location` from an unverified `Host` header. In multi-hostname setups, use explicit allowlists/host canonicalization.
4. Backend `127.0.0.1:8080` is a single-host illustration; on Kubernetes/service mesh, different routing and network policies apply.
5. `Forwarded` and `X-Forwarded-*` must be constructed at the trust boundary of **every hop**, never copied blindly from clients.
6. Here **the edge owns HSTS**; do not emit conflicting policies from the backend.
7. A 308 redirect does not undo the exposure of an **HTTP POST with credentials that already crossed the HTTP hop**. Frontends and API clients must send HTTPS directly.

### 7.2. Should Every HTTP Request Be Redirected?

For public websites, redirecting GET/HEAD is standard. For write APIs, depending on the threat model, you may reject unsafe HTTP methods at the edge and return an instruction to use HTTPS. If you choose to redirect, **never execute side effects on the HTTP request** and verify how clients handle method/body preservation.

Never generate a redirect to a user-controlled host or forward credentials to a different hostname. If a public host fronts multiple applications, path/host policies must be approved by the gateway/platform team.

## 8. Model B — Spring Boot Terminates TLS Directly

In a simpler architecture, Spring Boot exposes an HTTPS connector. Example server TLS config:

```yaml
# application.yml - test example, contains no real secrets.
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:tls/test-server.p12
    key-store-type: PKCS12
    key-store-password: "__INJECT_FROM_SECRET_MANAGER__"
```

**Important distinction:** the configuration above enables the HTTP runtime to accept HTTPS on port 8443 if the keystore/certificate is valid. It **does not automatically open an extra HTTP connector on :8080 or :80** to serve redirects.

If a browser typing `http://localhost:8080` should land on `https://localhost:8443`, you need:

- An HTTP listener at the edge/server to receive requests and return 3xx, **or**
- An additional HTTP connector properly managed by the runtime alongside a suitable redirect handler.

Do not expect `redirectToHttps()` to open extra HTTPS or HTTP ports. Spring Security only processes requests **that actually reach the security chain**.

### 8.1. When HTTPS Uses a Non-Standard Port

In production, HTTPS typically runs on port 443. Dev/test environments often use 8443. Do not assume redirects automatically know port 8443 unless port mappings/server metadata are configured:

```text
HTTP  localhost:8080
HTTPS localhost:8443
```

If a redirect returns `https://localhost:8080` or `https://localhost/` while the server only listens on 8443, the flow breaks. Behind a public edge on 443, the canonical `Location` should point to the **public 443 address**, not leak internal container ports.

## 9. Servlet: Configuring Redirects with HttpSecurity

Modern Spring Security Servlet provides the `redirectToHttps(...)` DSL. The example below illustrates requiring HTTP requests to redirect to HTTPS:

```java
@Configuration
@EnableWebSecurity
class ServletHttpsRedirectConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .redirectToHttps(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/health").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

**Reading the code accurately:**

- `HttpSecurity.redirectToHttps(...)` configures the **redirect mechanism for HTTP requests** received by Spring Security Servlet.
- It does not create a TLS listener, install certificates, or discover DNS/public ports unless infrastructure supplies proper metadata.
- `csrf(withDefaults())` preserves CSRF protection for state-changing requests using cookies/sessions; redirects cannot replace CSRF.
- `anyRequest().authenticated()` requires login, but does not verify whether a user has permission on **specific resources**.
- When placed behind a TLS proxy forwarding internal HTTP, you must configure reliable external HTTPS detection, or **avoid duplicating edge redirects**.
- Exact methods and status codes emitted by the security framework must be **verified against your version and configuration**; do not assume every example returns 308.

Recent Spring Security documentation uses `redirectToHttps`; some older projects/versions still use `requiresChannel(...requiresSecure())`. **Never copy DSLs across major versions without checking your actual dependency.**

### 9.1. Should Redirects Run Before Authorization?

Conceptually, requests should only reach business processing over a secure channel. However, exact HTTP filter ordering is governed by Spring Security's configuration chain and version. Do not assume every `401/403` is replaced by 3xx or that all requests pass through redirects identically.

Build tests for:

- Unauthenticated HTTP GET: does HTTPS redirect or authentication entry point trigger as designed?
- Unauthenticated HTTPS GET: does not re-redirect HTTP→HTTPS; proceeds to authentication/authorization.
- HTTPS POST missing CSRF: rejected without executing business logic.
- HTTP POST: no action executed; verify status and location per policy.

If the edge already redirects and the backend can never receive public HTTP requests, choosing **edge-only redirects** gives the system one clear owner.

## 10. WebFlux: redirectToHttps on ServerHttpSecurity

Reactive WebFlux has the counterpart configuration via `ServerHttpSecurity` and `SecurityWebFilterChain`:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveHttpsRedirectConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .redirectToHttps(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/health").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

In WebFlux:

- `ServerHttpSecurity` configures `WebFilter` instances, not Servlet `Filter` instances.
- Request scheme/URI is exposed via `ServerWebExchange` after the runtime applies any forwarding metadata handling.
- Reactor Netty or the upstream HTTP server remains responsible for the **TLS handshake**.
- `csrf(...)` in WebFlux uses `CsrfWebFilter` and a Reactive repository.
- Authentication/sessions use `WebSession` and Reactive components, not Servlet's `HttpSession`.
- HSTS is written onto **HTTPS responses** per policy so browsers enforce it.

### 10.1. Conditional Redirect Option in WebFlux

Some Spring Security WebFlux versions allow conditional redirects via `httpsRedirectWhen(...)`. Example:

```java
.redirectToHttps(redirect -> redirect
    .httpsRedirectWhen(exchange ->
        exchange.getRequest().getHeaders()
            .containsKey("X-Forwarded-Proto")
    )
)
```

**This is an API illustration, not a trust policy to copy verbatim.** Checking only for **the presence** of an `X-Forwarded-Proto` header—which a client can spoof—neither proves the request came through a trusted proxy nor reveals whether the actual external scheme is HTTP or HTTPS. Establish a trust boundary at the edge, sanitize headers, and evaluate rules against validated metadata.

Most applications behind a public ingress should favor a single redirect owner at the edge to eliminate ambiguity. If redirecting inside WebFlux, verify how the framework determines the scheme behind the proxy and write dedicated tests for both HTTP and HTTPS requests.

## 11. Comparing Servlet and WebFlux by Responsibility

| Need | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| Spring Security config | `HttpSecurity` | `ServerHttpSecurity` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Modern HTTPS redirect API | `redirectToHttps(...)` | `redirectToHttps(...)` |
| Legacy secure requirement | `requiresChannel(...)` in older versions | Corresponding Reactive redirect config |
| HTTP request abstraction | `HttpServletRequest` | `ServerWebExchange` |
| Reading external scheme behind proxy | Container/`ForwardedHeaderFilter` when trusted | `ForwardedHeaderTransformer`/runtime integration when trusted |
| HSTS writer | Servlet security headers | Reactive security headers |
| Session cookie | `HttpSession` or Spring Session | `WebSession`/cookie resolver |
| CSRF | `CsrfFilter` and Servlet repository | `CsrfWebFilter` and Reactive repository |
| HTTP firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Integration testing | `MockMvc` | `WebTestClient` |
| TLS server | Servlet container or proxy | Reactive server or proxy |

**Shared invariants:** sensitive requests must not travel over plaintext HTTP, the HTTPS destination must hold a valid certificate, redirects must neither loop nor target untrusted hosts, and authn/CSRF/authz must still operate after redirection.

## 12. TLS Termination: A Frequent Cause of Redirect Loops

Suppose the browser speaks HTTPS to the edge, while the backend receives internal HTTP:

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as TLS proxy
    participant S as Spring Boot / Security
    B->>P: GET https://shop.example.com/orders/42
    P->>S: GET http://app:8080/orders/42
    Note over S: Backend thinks this is public HTTP
    S-->>P: 302 Location: https://shop.example.com/orders/42
    P-->>B: 302 Location: https://shop.example.com/orders/42
    B->>P: GET https://shop.example.com/orders/42
    P->>S: GET http://app:8080/orders/42
    Note over B,S: Repeats until the client gives up
```

The proxy and backend disagree on the **external scheme**: the browser is already on HTTPS, yet the backend does not know it.

### 12.1. Recognizable Symptoms

- Browser displays `ERR_TOO_MANY_REDIRECTS`.
- `curl -L` fails exceeding maximum redirects.
- `Location` keeps pointing to the exact current HTTPS URL.
- Application logs show every request as HTTP even though the browser connects over HTTPS to the edge.
- HSTS may be missing from HTTPS responses because Spring Security treats the request as non-secure.
- Absolute URLs, OAuth2 redirect URIs, or cookie attributes may also be wrong.

### 12.2. Two Common Architectural Approaches

**Approach A — Edge owns redirects.** The edge upgrades public HTTP to HTTPS; the backend is reachable only from the edge. Spring Security on the backend does not repeat public redirect rules per service. The edge can also own HSTS on final HTTPS responses.

**Approach B — Application owns redirects.** The proxy supplies **trusted** external scheme/host/port metadata; Spring Framework/the container restores it before Spring Security decides whether to redirect. Full end-to-end traffic must be verified.

Avoid combining both approaches without explicit conditions, as rules serving the same purpose can trigger each other.

## 13. Forwarded and X-Forwarded-* Are Not Automatically Sources of Truth

A reverse proxy can pass along:

```http
Forwarded: for=198.51.100.25;proto=https;host=shop.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.com
X-Forwarded-Port: 443
```

Headers are **HTTP data**. If an attacker can reach the backend directly or the proxy fails to overwrite client-supplied headers, they can be spoofed.

### 13.1. Why Is Scheme/Host Spoofing Dangerous?

If an application builds redirects from unvalidated `Host`/`X-Forwarded-Host` headers, an attacker can attempt to induce:

```http
HTTP/1.1 302 Found
Location: https://attacker-controlled.example.net/login
```

This creates an **open redirect/phishing** vector and in some flows can corrupt OAuth2 callbacks or leak codes/tokens to an attacker's destination.

Requirements:

1. Restrict accepted HTTP `Host` values via allowlist/virtual hosts.
2. Have the proxy strip or overwrite client-supplied forwarded headers at the **trust boundary**.
3. Ensure the backend accepts traffic only from trusted proxies, never exposing internal ports publicly.
4. Use metadata only from **verified hops**, accounting for proxy chains and forwarded-header precedence.
5. For canonical redirects, prefer a statically configured hostname rather than echoing arbitrary client `Host` values.

### 13.2. Spring Boot Forwarded Strategy

In environments with trusted proxies, Spring Boot supports configurations such as:

```yaml
server:
  forward-headers-strategy: framework
```

`framework` vs. `native` suits different runtimes. This setting **does not authenticate proxies** and does not make headers arriving from the Internet trustworthy.

- Servlet can use `ForwardedHeaderFilter` or container-native forwarding support.
- WebFlux can use `ForwardedHeaderTransformer` or runtime equivalents.

Never "fix a loop" by adding `X-Forwarded-Proto: https` from frontend JavaScript. The frontend must not assert the external scheme trusted by the backend; the proxy must do that.

### 13.3. Inspecting Multi-Hop Paths

With CDN → load balancer → ingress → backend, not every hop should blindly trust `X-Forwarded-For` or `Forwarded` passed from upstream. Document clearly:

- Which hop faces the Internet?
- Which hop is authorized to set/overwrite the external scheme?
- Which hops terminate TLS and open new connections?
- How does the backend verify the connection source/trust chain?
- Which host and port generate the final `Location`?

## 14. Canonical URL Design: Avoid Redirecting to Unexpected Hosts

A proper HTTPS rule should not just "swap the scheme." Target URLs require explicit policies:

| URL Component | Decision to Clarify | Common Mistake |
| --- | --- | --- |
| Scheme | Always `https` for public hosts | Redirecting back to `http` |
| Host | Canonical host on allowlist | Host header poisoning / open redirect |
| Port | Public `443` or documented test port | Exposing `8080`, wrong `8443`, or no listener |
| Path | Preserve valid path per mapping | Proxy adds/strips prefixes, double slashes |
| Query | Preserve required parameters while avoiding secrets | Tokens leaked in URLs/logs/Referer |
| Fragment | Not sent in HTTP requests | Server cannot rely on `#fragment` to build `Location` |
| Userinfo | Never embed credentials in URLs | Phishing / abnormal credential handling |
| Internationalized hostname | Normalize and validate | Host mismatch / certificate mismatch |

**Note on fragments:** browsers do not send `#fragment` in HTTP requests, so servers never see it. Although browsers may preserve fragments across redirects per specification, never rely on fragments as input for redirect policies or to protect secrets.

### 14.1. Preventing Multi-Step Loops

Not every loop is a simple `https → https` cycle. Another loop looks like:

```text
http://shop.example.com
 -> https://shop.example.com
 -> https://www.shop.example.com
 -> http://shop.example.com
 -> ...
```

Causes include inconsistent canonical host rules, trailing slashes, reverse proxy rewrites, or auth/login redirects. When debugging, capture the **entire chain of status codes and `Location` headers**, not just the final response.

## 15. Never Transmit Sensitive Data Over HTTP Before Redirecting

This is the single most critical operational requirement.

### 15.1. Forms and Links

HTML pages should use direct HTTPS form actions or relative paths when the document itself is served over HTTPS:

```html
<form method="post" action="/api/orders/42/approve">
  <!-- Business fields and CSRF token -->
  <button type="submit">Approve</button>
</form>
```

When the document is on HTTPS, a same-origin relative action uses HTTPS. For cross-origin APIs, use an explicit `https://api.example.com/...` URL with appropriate CORS/CSRF design.

Never write:

```html
<!-- INSECURE example for sensitive data -->
<form method="post" action="http://api.example.com/login">
  <input type="password" name="password">
</form>
```

and expect an HTTP→HTTPS redirect to rescue the credentials.

### 15.2. API Clients, Webhooks, and Background Jobs

- Configure HTTPS base URLs directly in SDKs and workers.
- Do not automatically follow redirects when requests carry `Authorization` without verifying policies on forwarding credentials across hosts.
- Only retry/resend unsafe requests when the client understands idempotency and retry rules.
- For webhooks, callers must configure HTTPS callback URLs; receivers may reject HTTP rather than relying on redirects.
- Never log full URLs containing query secrets or `Authorization` headers when debugging redirects.

### 15.3. Secure Cookies

Session cookies should carry `Secure`:

```http
Set-Cookie: SESSION=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`Secure` instructs browsers to send the cookie only over qualifying HTTPS connections (with browser-specific localhost exceptions). Redirects and HSTS **do not replace setting `Secure`**. `HttpOnly` reduces direct script access to cookies, and `SameSite` helps control cookie transmission on cross-site requests; neither attribute is encryption.

Some browsers may auto-upgrade HTTP via HSTS/HTTPS-first; you must still design cookies/sessions securely and prevent secrets in initial HTTP requests.

## 16. Coordinating Redirects with CSRF When Using Form Login/Sessions

CSRF defends against forged requests sent by a browser carrying **ambient credentials** such as cookies. Switching from HTTP to HTTPS does not solve CSRF on its own.

For example, once logged in:

```http
POST /api/orders/42/approve HTTP/1.1
Host: shop.example.com
Cookie: SESSION=<opaque-id>
X-CSRF-TOKEN: <token-value>
```

Even when this request arrives over valid HTTPS, you must still verify:

- Is the CSRF token valid?
- Is the principal authenticated?
- Does the user hold the `ORDER_APPROVE` authority?
- Is the user allowed to approve order 42 specifically?
- Is the order in an approvable state?

### 16.1. Login and Logout Are Also State-Changing Actions

In form-login applications using session cookies, `POST /login` and `POST /logout` generally need CSRF integration per your Spring Security configuration.

- Never submit passwords over HTTP expecting a redirect.
- Never disable CSRF globally because a form returns `403` after a redirect.
- If the CSRF token or session rotates after login/logout, the frontend must refresh the token.
- If a session expires while a user fills out a form, handle the token/session error properly rather than allowing an HTTP fallback bypass.

### 16.2. Cookies May Not Be Sent Even After Redirecting to HTTPS

When scheme, host, or port changes, the browser re-evaluates cookie `Domain`, `Path`, `SameSite`, and `Secure`. A POST following a redirect may have a different cookie context or be restricted by browser policies.

**Do not equate redirect success with session success.** Test both login/logout and replay of old session IDs, not just 3xx status codes.

## 17. CORS Preflight and HTTPS Redirects: A Common SPA Pitfall

A SPA on `https://app.example.com` calls an API at `https://api.example.com`. If frontend code calls `http://api.example.com`:

- The browser may **block mixed active content** from the HTTPS page before the request ever reaches the HTTP endpoint.
- If a preflight is sent and receives a redirect, browsers/clients/redirect chains may reject or mishandle it.
- Origin host/scheme differences cause CORS evaluations to diverge from expectations.
- `Secure` cookies are omitted over HTTP.

### 17.1. Preflights Must Not Rely on Redirects

```http
OPTIONS /api/orders/42/approve HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflights normally **carry no cookies**. If redirected before returning the proper CORS headers, the browser throws a CORS error; if intercepted by authentication before CORS, it can return `401/403`.

**More reliable approach:**

1. Always configure the frontend with an **HTTPS API base URL**.
2. Handle CORS preflight **at the target HTTPS origin**, before authentication checks that could block preflights.
3. Allowlist only required origins, methods, headers, and credentials.
4. Keep CSRF tokens for cookie-backed unsafe requests.
5. Never set `Access-Control-Allow-Origin: *` on credentialed responses.

### 17.2. CORS Is Not a Redirect, and a Redirect Is Not CORS

CORS governs **JavaScript's permission to read cross-origin responses**. A redirect instructs an HTTP client to fetch another URL. Neither grants business permissions nor replaces authorization or CSRF.

## 18. HTTPS Redirects and Subresources: Mixed Content, CSP, WebSockets

An HTML page at `https://shop.example.com` may still reference HTTP resources:

```html
<!-- Examples to remove or replace with HTTPS. -->
<script src="http://cdn.example.net/app.js"></script>
<img src="http://images.example.net/photo.png" alt="Photo">
```

Modern browsers enforce mixed content rules that block or auto-upgrade resources depending on type. **Do not rely on a CDN redirecting an HTTP script to HTTPS** to make active content safe; browsers can block it before any redirect occurs.

Requirements:

- Use `https://` URLs for scripts, CSS, fonts, images, iframes, APIs, and downloads.
- Use `wss://` for WebSockets when HTTPS pages require secure connections.
- Verify `Content-Security-Policy` on HTML responses, especially `upgrade-insecure-requests` and `connect-src` where used.
- Audit service worker assets, manifests, OAuth callbacks, and third-party scripts.
- Do not think of CSP as "encryption": CSP is a browser content policy, whereas TLS protects transport.

Flows like WebSockets do not run per-message through the same HTTP request authorization pipeline after the handshake; evaluate message-level security separately.

## 19. HSTS and Redirects Across Multiple Subdomains

Suppose an organization operates:

```text
example.com
shop.example.com
api.example.com
legacy.example.com
staging.example.com
```

A redirect on `shop.example.com` only affects URLs hitting that endpoint per its rules. Meanwhile, HSTS emitted by `example.com` with `includeSubDomains` can force browsers onto HTTPS for all subdomains, including legacy and staging.

Therefore:

- Canonical host redirects and HSTS **have different scopes**.
- `Strict-Transport-Security: max-age=31536000; includeSubDomains` should not be enabled if HTTP-only subdomains still exist.
- HSTS preload has dedicated submission criteria; adding `preload` to the header **does not mean** the host is already on browser preload lists.
- Removing a host from preload or browser caches takes time; never experiment carelessly on an organizational domain.
- `max-age=0` on a child host does not clear HSTS enforced by a **parent domain**.

In staging, use dedicated domains, valid TLS, and carefully planned HSTS durations.

## 20. HTTP Firewall Protection Must Not Be Bypassed Across Redirects

A URL such as:

```text
http://shop.example.com/api/orders%2F42/approve
```

may be interpreted differently by proxies, parsers, and firewalls. Redirects typically preserve or rewrite paths/queries per edge rules; when the client follows up over HTTPS, the backend parses the URL again.

If an authorization matcher sees one path while a controller handles a different decoded path, access control bypasses can occur.

- Servlet uses `StrictHttpFirewall`.
- Reactive uses `StrictServerWebExchangeFirewall`.
- The edge must enforce URL normalization/path validation consistent with the backend.
- Redirects do not replace object authorization; user B still must not read user A's order after following an HTTPS redirect.
- Never relax firewall rules just to let an unusual path through a redirect; verify the end-to-end routing and resource semantics.

### 20.1. Signals to Include in Tests

- Normal URLs redirect to the right canonical HTTPS URL.
- URLs with encoded slashes, semicolons, or dot segments cannot reach unauthorized routes.
- Redirects neither duplicate nor drop context path prefixes during gateway rewrites.
- Requests with invalid `Host` headers are rejected or sent to the **server-chosen** canonical host, never an attacker's host.

## 21. Testing Servlet with MockMvc: Verifying Redirect Decisions

`MockMvc` tests Servlet filters in a test harness; it does not perform TLS handshakes. With the chain from Section 9, you can write a test simulating an HTTP request:

```java
@Test
void httpGetShouldRedirectToCanonicalHttps() throws Exception {
    mvc.perform(get("/health")
            .secure(false)
            .with(request -> {
                request.setServerName("shop.example.com");
                request.setServerPort(80);
                return request;
            }))
        .andExpect(status().is3xxRedirection())
        .andExpect(header().string(
            "Location", startsWith("https://shop.example.com/")));
}
```

This snippet uses Hamcrest's `startsWith` and requires the corresponding import. **The exact `Location` expectation** must reflect your configured host/port/redirect logic. If tests use port 8443, configure consistent port mapping/metadata.

### 21.1. HTTPS Requests Must Not Re-Redirect Due to Missing Scheme Detection

```java
@Test
void secureGetMustNotLoopToTheSameHttpsUrl() throws Exception {
    mvc.perform(get("/health")
            .secure(true)
            .with(request -> {
                request.setServerName("shop.example.com");
                request.setServerPort(443);
                return request;
            }))
        .andExpect(status().isOk());
}
```

Assumes a `GET /health` handler exists returning `200` and is permitted via `permitAll()` in the security chain. Adjust assertions if your endpoint contract differs. This test **does not** prove certificates or TLS servers are configured.

### 21.2. HTTP POST Must Never Execute Business Side Effects

```java
@Test
void httpPostMustNeverApproveOrder() throws Exception {
    mvc.perform(post("/api/orders/42/approve")
            .secure(false)
            .with(request -> {
                request.setServerName("shop.example.com");
                request.setServerPort(80);
                return request;
            }));

    assertThat(orderRepository.findById("42").orElseThrow()
            .getState())
        .isEqualTo(OrderState.PENDING);
}
```

This is only a **side-effect test skeleton**; for complete evidence, add status/`Location` assertions matching your redirect/reject policy, and verify user/permission fixtures so you do not mistake a CSRF or authorization denial for the HTTPS gate. If proving the HTTPS gate specifically blocked execution, ensure the request supplies valid credentials, CSRF token, and permissions that would otherwise pass.

Never test only `is3xxRedirection()` and assume the database stayed untouched.

### 21.3. If the Edge Owns Redirects, Do Not Force MockMvc to Prove Public Redirects

When Nginx/ingress performs redirects, the backend app may never return 3xx for internal HTTP. In that case, test public redirects against the **public edge HTTP listener**, while `MockMvc` covers authn/CSRF/authz and backend-owned headers.

## 22. Testing WebFlux with WebTestClient

`WebTestClient` is the proper tool for Spring WebFlux. With a `SecurityWebFilterChain` configured with security and `redirectToHttps(...)`, for example:

```java
@Test
void reactiveHttpGetShouldRedirectToHttps() {
    webTestClient.get()
        .uri("http://shop.example.com/health")
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectHeader().exists("Location");
}
```

To verify **host/path** rather than just `Location` presence, use `expectHeader().valueMatches(...)` aligned with the canonical URI produced by your policy:

```java
webTestClient.get()
    .uri("http://shop.example.com/health")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Location", "^https://shop\\.example\\.com(?:/|:443/).*"
    );
```

**Test setup limits:** when `WebTestClient` binds to the application, the scheme may be simulated metadata; when bound to a live server, an HTTPS URL must actually serve TLS. Ensure requests pass through the Reactive security chain and are recognized as insecure/secure as expected.

### 22.1. You Cannot Infer TLS from a Reactive Mock

A `WebTestClient` test returning `Location: https://...` does not prove:

- The server has an open HTTPS port.
- The certificate is trusted by browsers and matches the hostname.
- The reverse proxy avoids redirect loops.
- HSTS appears on public HTTPS responses.
- `Secure` and `SameSite` cookies are properly configured.
- CORS preflight works with the real SPA.

Add TLS/client/browser/E2E tests to cover those layers.

## 23. Testing Through the Edge with curl — Observe Before Following Redirects

Run the commands below only against systems you are authorized to test. Never pass real tokens or passwords in HTTP requests.

### 23.1. Inspect the Initial HTTP Response

```bash
curl -sS -D - -o /dev/null http://shop.example.com/health
```

Inspect **status, `Location`, and hostname/port**. Omit `-L` here because following automatically can hide intermediate redirects.

### 23.2. Trace Redirect Chains for Public GETs

```bash
curl -sS -L --max-redirs 10 \
  -D - -o /dev/null \
  https://shop.example.com/health
```

To test redirecting from HTTP, switch the initial URL to `http://shop.example.com/health` in an authorized environment without attaching cookies, sessions, passwords, or tokens. Verify no `Location` points back to HTTP or loops endlessly on the same HTTPS URL.

### 23.3. Inspect Certificate and HTTPS Response

```bash
curl -v -D - -o /dev/null https://shop.example.com/health
```

The client must verify the certificate and hostname; never pass `-k`/`--insecure` in tests meant to confirm valid TLS.

### 23.4. Test HTTP Methods Without Transmitting Sensitive Data

Use a side-effect-free test endpoint or mock backend:

```bash
curl -sS -i -X POST http://shop.example.com/_redirect-test \
  -H 'Content-Type: text/plain' \
  --data 'test-only-no-secret'
```

Inspect only status/`Location`; **do not follow redirects automatically** unless the endpoint is idempotent and you know how the client handles method/body. Never send this command to a real order-approval endpoint.

### 23.5. Browsers with Cached HSTS May Bypass HTTP Requests

Once a browser has received HSTS, it may upgrade `http://shop.example.com` to HTTPS before hitting the wire. Not seeing an HTTP 3xx in the browser's Network tab **does not mean the edge lacks a redirect**. Use a non-HSTS HTTP client or a fresh test profile to verify the edge rule, and test HSTS separately in the browser.

## 24. What Cases Should Redirect Tests Cover?

| Test ID | Scenario | Pass Condition |
| --- | --- | --- |
| RD-01 | HTTP GET valid host | Redirects or rejects per policy, returns no private data over HTTP |
| RD-02 | Target in `Location` | HTTPS scheme, right canonical host/port/path |
| RD-03 | HTTPS GET same URL | Does not redirect to itself, proceeds to authn/route logic |
| RD-04 | HTTP HEAD | Redirects/rejects appropriately, leaks no content |
| RD-05 | HTTP POST without secrets (test fixture) | Executes no side effect; status/method handling matches policy |
| RD-06 | HTTPS POST missing CSRF | Rejected by CSRF, state unchanged |
| RD-07 | HTTPS POST with CSRF and permission | Executes exactly once, valid audit trail |
| RD-08 | Invalid `Host` header | No open redirect to attacker host |
| RD-09 | Public HTTPS port 443, backend 8080 | Does not leak internal port in `Location` |
| RD-10 | Valid path/query | Context path neither lost nor duplicated, query holds no secrets |
| RD-11 | HTTPS through TLS proxy | No redirect loop, backend sees external scheme properly |
| RD-12 | Client-forged forwarded headers | Does not alter scheme/host to attacker values |
| RD-13 | HSTS on HTTPS response | Policy matches and comes from the designated owner |
| RD-14 | Browser with cached HSTS | Upgrades before network; not confused with server redirect |
| RD-15 | CORS preflight on HTTPS | Not wrongly blocked by redirect/auth; CORS allowlist accurate |
| RD-16 | Mixed content in SPA | Loads no secrets/scripts over HTTP, legitimate UI works |
| RD-17 | Login/logout cookies | `Secure`/`HttpOnly`/`SameSite` per policy; old session invalidated |
| RD-18 | Encoded/unusual URL path | Does not bypass HTTP firewall or object authorization |
| RD-19 | Edge-generated error response | Required policy headers remain present |
| RD-20 | Permanent redirect after rule change | No unexpected stale cache pointing to wrong host |

Every test record should capture the environment, frontend/backend versions, proxy config, and HTTP client/browser version. A `MockMvc`/`WebTestClient` test alone does not replace full edge testing.

## 25. Symptom-Based Diagnosis

| Symptom | Likely Cause | Check First |
| --- | --- | --- |
| Browser reports too many redirects | Backend sees HTTP behind TLS termination, or canonical host loop | Trace `Location` chain, inspect external scheme |
| `Location` points to `https://...:8080` | Backend uses internal port | Trusted forwarded host/port, canonical URL |
| `Location` redirects to unknown host | Unvalidated Host/Forwarded header | Proxy allowlist, header overwrite, direct backend access |
| HTTP returns `200` for login page | HTTP listener still serves content | Edge/server rules, chain matchers, test request |
| HTTP POST gets `302` and becomes GET | Client switches method per 301/302 | RFC semantics; never rely on redirects for sensitive POSTs |
| HTTP POST gets `307` yet API fails | Client keeps method, CSRF/cookies change, server rejects | Debug step by step, never send secrets over HTTP |
| HTTPS redirects to the same HTTPS URL | Backend thinks public request is HTTP | Trusted forwarding, redirect owner |
| HSTS missing on production HTTPS | Backend sees HTTP or edge does not emit it | Choose HSTS owner, inspect final response |
| Browser shows no HTTP 3xx | HSTS upgraded before hitting network | Check HSTS state or test with separate HTTP client |
| HTTPS shows certificate error | Wrong SAN/chain/expiry/host | TLS client verification, never use trust-all |
| Session cookie disappears after redirect | Wrong cookie `Secure`/SameSite/Domain/Path | Browser cookie diagnostics, scheme/host |
| SPA CORS fails after HTTPS migration | Wrong API URL/preflight/allowlist | Call HTTPS directly, inspect preflight over HTTPS |
| HTTP script fails to load despite redirect | Mixed content blocked by browser before redirect | Update asset URL to HTTPS |
| OAuth callback has HTTP scheme | App fails to detect external scheme | Trusted proxy, IdP redirect URI allowlist |
| Only some URLs fail to redirect | Multiple chains, matchers, or gateway rules | Map routes/chains per endpoint |
| Old HTTP 308 stays cached after rule change | Permanent redirect cached | Clean browser, cache control/rollout |
| Firewall returns 400 on encoded URL | Inconsistent path/normalization | Review edge/parser/firewall, do not relax blindly |
| Edge returns 502 without HSTS | Edge generates response, app unreached | Edge headers and `always` directive equivalent |

### 25.1. Redirect Loop Troubleshooting Workflow

1. Record the **initial request URL**, scheme, hostname, port, and path.
2. Use a non-redirect-following HTTP client to read the first status/`Location`.
3. Trace **hop by hop** up to a bounded redirect limit.
4. At the edge, verify where TLS actually terminates and whether upstream uses HTTP or HTTPS.
5. In the backend, confirm the request's external scheme/host/port after trusted forwarding.
6. Identify who emits each redirect: edge, Spring Security, controller, login flow, OIDC, or proxy canonicalization.
7. Retain only the intended rules, preventing an app from redirecting internal HTTP when the client is already on HTTPS.
8. Rerun GET/POST tests, cookie/CSRF tests, and browser HSTS tests; never conclude solely from a final `200`.

### 25.2. Separate Redirect Bugs from Login Redirects

A `302 Location: /login` over **HTTPS** may be an authentication entry point, **not an HTTP→HTTPS redirect**. When investigating a `302`, read `Location`:

- `https://shop.example.com/orders/42`: likely a scheme upgrade.
- `/login` or `https://shop.example.com/login`: likely an authentication prompt.
- `https://idp.example.net/authorize...`: likely an OAuth/OIDC redirect.
- `http://...`: likely a scheme bug or another intentional flow needing review.

Do not write tests asserting "every 302 must be an HTTPS upgrade." Match the redirect type to the user journey.

## 26. End-to-End Exercise: Checkout Behind a Reverse Proxy

### Context

An e-commerce application is deployed with:

- SPA `https://shop.example.com` on a CDN.
- API `https://api.example.com` behind an ingress.
- Browser authentication via session cookie.
- Checkout: `POST /api/orders/42/checkout`, protected by CSRF token.
- Edge TLS termination, Spring MVC or WebFlux backend on internal HTTP.
- Edge listens on HTTP port 80 to redirect to HTTPS 443.
- `api.example.com` and `shop.example.com` have separate HSTS policies.
- Some legacy URLs include queries and context path `/api/v1`.

After deployment, QA reports:

1. Users entering an HTTP URL in the browser sometimes see no 3xx redirect.
2. `curl` from the test network does see the redirect.
3. The SPA calls `http://api.example.com`, triggering browser mixed content/CORS errors.
4. Visiting the HTTPS API hits a redirect loop in the browser.
5. Checkout POST without a token returns `403`.
6. A test saw HTTP POST 308 preserve the method, and the team wants to count it as proof that passwords were protected.
7. OAuth login callbacks occasionally contain `http://api.example.com`.
8. A URL `/api/v1/orders%2F42` returns 400.
9. `Location` occasionally includes port 8080.
10. CDN 502 responses lack HSTS.

### 26.1. Layer-by-Layer Analysis

| Symptom | Related Layer | Remediation Direction |
| --- | --- | --- |
| Browser sees no 3xx while curl does | Browser HSTS/HTTPS-first | Browser may upgrade before sending HTTP; check HSTS state |
| SPA calls HTTP URL | Frontend/mixed content/CORS | Switch base URL to HTTPS, verify CORS on HTTPS |
| HTTPS redirect loop | Trusted forwarding/redirect owner | Edge and app must agree on external scheme |
| POST without CSRF returns 403 | Spring Security CSRF | Keep protection, wire token flow properly |
| 308 preserves method deemed "safe" | Redirect semantics | Does not protect initial HTTP request; make client HTTPS-first |
| HTTP OAuth callback | Absolute URL/trusted scheme | Fix IdP callback/host, have proxy overwrite metadata |
| Encoded slash returns 400 | Parser/firewall/gateway | Review path normalization, do not relax blindly |
| Port 8080 in Location | Canonical host/port | Fix proxy metadata or handle redirect at edge |
| 502 missing HSTS | Edge-generated response | Configure HSTS at edge per policy for edge responses |

### 26.2. Practice Tasks

1. Draw the browser → CDN → ingress → backend diagram and label TLS/HTTP hops.
2. Choose a single redirect owner for `shop.example.com` and `api.example.com`.
3. Write a rule redirecting `http://shop.example.com/catalog` to the canonical HTTPS URL without reading the target host from untrusted headers.
4. Decide whether unsafe HTTP methods are rejected or redirected per policy; **prove they cause no side effects**.
5. Configure Spring Security for Servlet or WebFlux and explain clearly when backend redirects are **unnecessary** behind an edge.
6. Write one test for HTTP 3xx/`Location` and one test confirming HTTPS does not loop.
7. Write browser tests for CORS preflight and `Secure`/SameSite cookies.
8. Write a CSRF test on HTTPS POST and assert the database stays unchanged when blocked.
9. Verify HSTS on the final HTTPS response, not on the HTTP redirect.
10. Write a report distinguishing real security bugs from redirect cache/HSTS cache behavior.

## 27. Sample Test Evidence Report Template

```text
Feature: HTTP to HTTPS redirect for shop.example.com
Environment: staging via public ingress
Build/Config: [record actual version and proxy config]
Test ID: RD-02
Input: GET http://shop.example.com/health (no token/cookie)
Expected: 3xx per policy; Location uses https + canonical host;
          no sensitive data returned over HTTP.
Observed: [fill in only after real execution]
Result: PASS / FAIL / BLOCKED
Limits: Does not yet prove HTTPS certificate, browser HSTS state,
        cookie attributes, or CSRF.
Owner: Platform/API
```

This is a **blank template**, not the output of an executed test. When recording evidence:

- Never attach real passwords, session cookies, bearer tokens, or CSRF tokens.
- Log the full redirect chain across multiple hops, not only the final status.
- Distinguish clients following 3xx from browsers pre-upgrading URLs via HSTS.
- When testing POST/side effects, record before-and-after database/audit state.
- Specify the redirect owner and real network path, since localhost and production can differ.

## 28. Pre-Release Configuration Checklist

- [ ] Legitimate clients and forms use HTTPS directly; credentials are never sent over HTTP expecting redirects.
- [ ] HTTPS endpoints present trusted certificates matching SAN/hostname with secure TLS settings.
- [ ] HTTP endpoints only redirect or reject per policy; no private data is returned.
- [ ] A clear redirect owner is designated across edge/server/Spring Security with no conflicting rules.
- [ ] Team understands `301/302` may turn POST into GET while `307/308` preserve method when followed.
- [ ] Permanent vs. temporary 3xx codes align with caching and rollout plans.
- [ ] `Location` carries accurate scheme, host, port, and path without credentials or query secrets.
- [ ] `Location` is never constructed from client-controlled `Host`/Forwarded headers.
- [ ] Proxies sanitize/overwrite forwarded metadata; the backend trusts only trusted proxies.
- [ ] TLS termination points and edge→backend hop protections are verified against the threat model.
- [ ] For Servlet, the version-appropriate `HttpSecurity` redirect API is tested.
- [ ] For WebFlux, `ServerHttpSecurity.redirectToHttps` is tested on the Reactive chain.
- [ ] No assumption that Spring Security creates HTTP/HTTPS listeners or certificates.
- [ ] Redirects are tested on public port 443 and non-standard test ports where applicable.
- [ ] Requests already using HTTPS do not enter redirect loops.
- [ ] HSTS is evaluated only on HTTPS responses; `includeSubDomains`/preload have an owner and rollout plan.
- [ ] Session cookies have appropriate `Secure`/`HttpOnly`/`SameSite`, and logout invalidates old sessions.
- [ ] CORS preflight is handled at the HTTPS API; frontend makes no HTTP calls from HTTPS pages.
- [ ] HTTPS POSTs without CSRF remain blocked; authorized valid POSTs succeed.
- [ ] CSP/asset URLs/mixed content and `wss://` are verified in a real browser.
- [ ] HTTP firewall/path normalization cannot be bypassed via URL redirects or rewrites.
- [ ] Edge-generated 4xx/5xx/redirect responses include required security headers per policy.
- [ ] Tests cover non-following HTTP clients, chain following, TLS clients, browser profiles, and staging proxies.
- [ ] No trust-all certificate verifier or `--insecure` flag is used to claim TLS PASS.
- [ ] Test evidence documents expected/observed behavior without leaking secrets.

## 29. Self-Check Questions

**1. Does an HTTP→HTTPS redirect encrypt an HTTP request that was already sent?**  
No. A redirect is an HTTP response telling the client to make a new request. The first request may already have crossed the wire in plaintext.

**2. How do 301 and 308 differ when redirecting a POST?**  
With 301, clients are permitted to change POST to GET; 308 requires preserving the method when automatically followed. Even so, credentials should never be sent via HTTP POST initially.

**3. Why is setting `server.ssl.enabled=true` insufficient for HTTP :80 to redirect automatically?**  
A TLS connector does not create an HTTP listener. Without an HTTP endpoint accepting requests, nothing exists to return a 3xx.

**4. Can Spring Security configure redirects in both Servlet and WebFlux?**  
Yes. Modern versions support `HttpSecurity.redirectToHttps(...)` and `ServerHttpSecurity.redirectToHttps(...)` respectively; always verify against your version and topology.

**5. Why can a browser still hit a redirect loop over HTTPS behind a proxy?**  
The backend may see only internal HTTP and repeatedly issue HTTPS redirects. Align the redirect owner or configure trusted forwarding.

**6. Can you trust `X-Forwarded-Proto: https` sent directly by a browser?**  
No. Trusted proxies must control forwarded headers and restrict direct backend access.

**7. Can HSTS cause browsers to skip HTTP 3xx redirects?**  
Yes. Once a browser caches HSTS, it upgrades HTTP URLs to HTTPS before sending any request. The edge still needs a policy for clients without HSTS.

**8. Should a CORS error when calling `http://api.example.com` from an HTTPS page be fixed with a redirect?**  
Do not rely on redirects. Fix the frontend to use an HTTPS URL, configure CORS on the HTTPS API, and check for mixed content.

**9. Is `302 Location: /login` an HTTPS upgrade?**  
Not necessarily. That can be an authentication redirect. Inspect `Location` to identify the redirect type.

**10. Does a `MockMvc` test returning 3xx prove the TLS certificate is valid?**  
No. It verifies the security chain and simulated response logic; certificates and TLS require testing against a real HTTPS endpoint.

## 30. References

Examples use modern Spring Security DSLs and standard HTTP semantics. Check against your **pinned Spring Security/Spring Boot versions** and real infrastructure configuration; do not assume every application or proxy emits identical status codes.

- [Spring Security — Servlet: Redirect to HTTPS](https://docs.spring.io/spring-security/reference/servlet/exploits/http.html)
- [Spring Security — Reactive: Redirect to HTTPS](https://docs.spring.io/spring-security/reference/reactive/exploits/http.html)
- [Spring Security — Servlet architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Reactive architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html)
- [Spring Security — Servlet security headers/HSTS](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive security headers/HSTS](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — Servlet HTTP firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Boot — SSL/TLS](https://docs.spring.io/spring-boot/reference/features/ssl.html)
- [Spring Framework — Servlet forwarded headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [Spring Framework — WebFlux forwarded headers](https://docs.spring.io/spring-framework/reference/web/webflux/filters.html#webflux-filters-forwarded-headers)
- [RFC 9110 — HTTP Semantics, Redirection 3xx](https://www.rfc-editor.org/rfc/rfc9110.html#name-redirection-3xx)
- [RFC 9205 — Building Protocols with HTTP, Redirection](https://www.rfc-editor.org/rfc/rfc9205.html#section-4.6.1)
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797)
- [MDN — HTTP redirects](https://developer.mozilla.org/en-US/docs/Web/HTTP/Redirections)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)
- [MDN — Mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)

**Conclusion:** An HTTPS redirect is **an HTTP routing decision to a new URL**, not a mechanism to re-encrypt an already-sent request. A sound implementation starts with **HTTPS-first clients**, then coordinates **a single redirect owner, valid TLS, canonical `Location`, trusted forwarded metadata, HSTS, and cookie/session/CSRF policies**. What must be proven is not merely "a 3xx occurred," but that **no sensitive data or unintended business side effects occur over HTTP, no redirect loop or open redirect exists, and legitimate journeys work properly across Servlet, WebFlux, and the browser–proxy–backend path**.
