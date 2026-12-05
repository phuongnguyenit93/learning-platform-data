# CSRF, HTTP Headers, HTTPS, and Request Firewall Layers

> **Chapter:** Protection Map  
> **Scope:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, including CSRF, CORS, HTTP security headers, CSP, HSTS, request firewall, and session protection. This lesson illustrates how these layers work together in **Servlet (Spring MVC)** and **Reactive (WebFlux)**, how to test web-attack scenarios, and how to diagnose conflicts in deployment.

## 1. Why Are Multiple Defense Layers Needed for a Single Request?

Suppose an account management application has its UI at `https://app.example.com`, its API at `https://api.example.com`, and logs users in via a session cookie. A user opens the email-change form and submits a request:

```http
POST /api/profile/email HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: JSESSIONID=<session-id>
Content-Type: application/x-www-form-urlencoded
X-CSRF-TOKEN: <csrf-token>

email=alice%40example.com
```

Such a request raises distinct security concerns:

- **Account and permissions:** does the cookie point to an authenticated session, and is the user permitted to edit this profile?
- **CSRF:** was the state-changing request initiated by a legitimate flow, and does it carry a valid CSRF token?
- **Security headers:** does the response instruct the browser against framing, unintended script execution, MIME sniffing, and sensitive caching?
- **HTTPS/HSTS:** is the external transport protected by TLS, and will the browser remember to require HTTPS?
- **Request firewall:** are the URL, HTTP method, and special characters interpreted consistently by network components and Spring Security?
- **CORS and session:** is the cross-origin frontend allowed to read the response, and is the browser allowed to send the cookie under its rules?

**No single layer replaces all the others.** A valid CSRF token does not grant resource permissions; HSTS does not stop XSS; an HTTP firewall does not decide business permissions; CORS is not an authentication mechanism and does not block every request from an external origin from reaching the server.

### Learning Objectives

After this lesson, learners will be able to:

1. Accurately describe the **threat**, **enforcement point**, and **limits** of CSRF, security headers, HTTPS/HSTS, and the HTTP firewall.
2. Explain the difference between **server-side request checks** and **browser-enforced response policies**.
3. Configure defense layers in Spring Security for Servlet and Reactive, especially when using cookies/sessions.
4. Design supplementary configuration for cross-origin frontends, reverse proxies, or TLS termination.
5. Write tests covering both valid and blocked requests: missing/invalid CSRF tokens, anomalous paths, missing permissions, headers, and HTTPS.
6. Diagnose `400`, `401`, `403`, browser CSP/CORS errors, redirect loops, and missing HSTS.

## 2. Position Map: Which Layer Handles the Request, Which Handles the Response?

```mermaid
flowchart LR
    C["Browser"] -->|"HTTPS request + cookie"| P["TLS proxy / gateway"]
    P --> F["HTTP parser and request firewall"]
    F --> S["Security filter chain"]
    S --> A["Controller / handler"]
    A --> D[("Business logic and data")]
    D --> A
    A --> S
    S -->|"Response + security headers"| P
    P --> C
    C -. "CORS, CSP, HSTS, frame policy, cookie policy" .-> C
    S -. "CSRF, authentication, authorization" .-> S
```

This diagram shows **logical responsibilities**, not a fixed order of every filter. Processing order depends on stack, security chains, and Spring Security version; **CORS preflight** typically needs to run before authentication steps that could reject cookie-less requests.

| Layer | Primary Enforcer | Inputs | What It Protects | Cannot Replace |
| --- | --- | --- | --- | --- |
| **CSRF** | Server (Spring Security) | Method, session, CSRF token | Side-effecting requests when browsers auto-send credentials | Authentication, object permissions, XSS prevention |
| **CORS** | Browser, guided by server responses | `Origin`, preflight, CORS headers | Cross-origin script permission to read responses | CSRF, authentication, authorization |
| **Security headers** | Mostly enforced by browser | Response headers | Rules for scripts, frames, MIME, caching, referrer | Input validation, HTML encoding, authorization |
| **HTTPS/TLS** | Client + TLS endpoint; possibly proxy | Certificates, TLS handshake | Confidentiality/integrity per connection | CSRF, IDOR, XSS |
| **HSTS** | Browser, after receiving policy over valid HTTPS | `Strict-Transport-Security` | Automatic HTTPS preference for the host on later visits | TLS deployment and proxy controls |
| **HTTP firewall** | Server-side, in the request pipeline | Path, method, anomalous headers/URLs | Rejects dangerously or inconsistently represented requests | Business data permissions |
| **Session protection** | Server/session store + browser | Session ID, cookie attributes | Reduces session fixation/hijacking risks | Password security, full CSRF defense |

When debugging, always separate:

- **Did the server allow processing?** Check chain logs, status codes, and whether data changed.
- **Did the browser let JavaScript read/render the result?** Check Network, Console, Cookies, and CSP violations.
- **Did a proxy alter method/path/scheme/headers or generate its own response?** Inspect the real deployment path.

## 3. Build a Threat Model Before Configuring

An HTTP protection design must first define **how users authenticate**, **which origins serve the frontend**, **which endpoints mutate data**, and **which layer terminates TLS**.

### 3.1. Cookies, Bearer Tokens, and Ambient Credentials

A session cookie can be **auto-sent** by the browser whenever Domain, Path, SameSite, Secure, and request type permit. This is the key *ambient credential* behind CSRF. Conversely, a bearer token explicitly placed in the `Authorization` header by a client application cannot be guessed and attached automatically by an HTML form on an external origin.

| Architecture | How Auth Is Sent | CSRF Assessment |
| --- | --- | --- |
| Web form + session cookie | Browser sends cookie per policy | **Keep CSRF** on state-changing requests |
| SPA + API using cookies | Browser sends cookie; `fetch` needs matching credentials | **Keep CSRF**, design frontend token retrieval/submission |
| API accepting only bearer in `Authorization` | Client explicitly sets header | Can exempt CSRF **once verified all auth paths** exclude auto-sent browser credentials |
| Hybrid cookie + bearer API | Some requests still accept cookies | Never disable CSRF globally merely because JWTs exist |
| Proxy authenticates and injects identity header | Credentials handled at edge | Evaluate what browser/edge actually sends; ensure header comes only from trusted proxies |

`SessionCreationPolicy.STATELESS` does not prove by itself that cookies or HTTP Basic auth are no longer accepted elsewhere in the system.

### 3.2. Distinguishing Origin and Site

**Origin** = scheme + host + port. `https://app.example.com` and `https://api.example.com` are **cross-origin**; they may be **same-site**. Cookie `SameSite` is not synonymous with same-origin/CORS policies.

CORS governs **cross-origin response reading by JavaScript**, whereas CSRF concerns whether **side-effecting requests** can be triggered from an untrusted context. An external site can submit an HTML form to an API even without permission to read the response.

### 3.3. Identifying Safe and Unsafe HTTP Methods

GET, HEAD, OPTIONS, and TRACE are treated as **safe methods** under HTTP semantics and are normally skipped by default CSRF token checks. Accordingly:

- `GET /orders/42`: read-only.
- `POST /orders/42/approve`: approval.
- `PUT /profile/email`: email change.
- `DELETE /sessions/current`: state mutation.

If a `GET` transfers money or deletes data, that is a design bug: Spring Security may treat it as a safe request and skip CSRF token verification. "Idempotent" differs from "safe": `DELETE` may be idempotent yet is not a safe method.

## 4. CSRF: How Does the Attack Happen?

A user signs in to an application with a session cookie. While the session remains active, they open another website; that page injects a form submitting to the email-change endpoint.

```html
<!-- Simulated scenario for security testing on a system you own -->
<form action="https://api.example.com/api/profile/email"
      method="post">
  <input type="hidden" name="email" value="attacker@example.net">
  <button type="submit">Continue</button>
</form>
```

Depending on `SameSite` settings and browser context, the cookie may accompany the request. The server receives the user's valid credentials, even though the request does not reflect their true intent.

```mermaid
sequenceDiagram
    participant B as Authenticated Browser
    participant X as Untrusted Site
    participant S as Spring Security
    participant A as Business Logic
    B->>S: Log in, receive session cookie
    X-->>B: Trigger email-change POST
    B->>S: POST + cookie (if cookie policy permits), missing token
    S-->>B: 403 when CSRF protection blocks it
    B->>S: Valid POST + cookie + CSRF token
    S->>A: Passes CSRF; continue permission and data checks
    A-->>B: Updates only if business rules allow
```

**Core point:** authentication can succeed because the cookie is valid; authorization can succeed because the user is allowed to change their own email; yet **CSRF checks an extra condition to prevent forged requests**.

CSRF **does not stop** XSS scripts running inside the legitimate origin: those scripts can fetch or use CSRF tokens through the app's own flow. Hence output encoding/sanitization and CSP remain essential.

## 5. How Does Spring Security Verify CSRF Tokens?

The common default uses a **CSRF token repository** binding a token to the user's context. On protected requests, the token is sent in a form parameter or request header and checked against the expected value.

### 5.1. With Servlet

In Spring Security Servlet:

- `CsrfFilter` enforces verification on matching requests.
- `CsrfTokenRepository` manages token persistence and retrieval; `HttpSessionCsrfTokenRepository` is the common default.
- `CookieCsrfTokenRepository` can support JavaScript frontends, yet **simply swapping the repository does not make an SPA work securely on its own**.
- Modern versions use **deferred token loading** and **BREACH protection** via masked/XOR tokens; an SPA reading the token from a cookie and sending it in a header needs proper reading/handling and token refresh logic.

In server-rendered forms, the token can be embedded as a hidden input:

```html
<!-- Illustration with a Thymeleaf template -->
<form th:action="@{/orders/42/approve}" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Approve</button>
</form>
```

This illustrates binding the token in a template; in Thymeleaf/Spring Security integrations, tokens can also be injected automatically by form processors. Avoid emitting **two duplicate hidden CSRF inputs** if the framework already injects one.

### 5.2. With Reactive WebFlux

In WebFlux:

- `CsrfWebFilter` is the Reactive equivalent for CSRF checking.
- The common default token repository is `WebSessionServerCsrfTokenRepository`.
- `ServerCsrfTokenRepository` is used instead of Servlet's `CsrfTokenRepository`.
- Forms/SPAs must obtain and submit the token per the application contract; cookie-authenticated requests still require CSRF protection.

Even though the two stacks have different API names, **the threat model does not change**: the browser can auto-send cookies, and the server must protect state-changing operations against forged requests.

### 5.3. Invalid Token Scenarios

| Scenario | Possible Causes | Resolution Path |
| --- | --- | --- |
| POST missing token | Form/SPA didn't send token, or proxy stripped header | Integrate token into form/header |
| POST carries stale token after login/logout | Session/token rotated | Reissue token, update frontend flow |
| Token sent in cookie yet server rejects it | Cookie token differs from expected/masked token; wrong request handler | Inspect repository, request handler, and token lifecycle |
| Valid token yet still `403` | Authorization or resource permissions denied it | Check authorities, owner/tenant, and chain |
| Preflight `OPTIONS` lacks token | Preflight is a safe method | Handle CORS before auth; never treat preflight as state-changing |
| Bearer-only API demands CSRF | Another chain uses cookie policy or config isn't separated | Re-evaluate credentials and per-endpoint matchers |

**Never fix this by disabling CSRF globally** without first verifying the authentication model and attack surface.

## 6. CORS Is Not CSRF: Coordinating Cross-Origin Frontends

A request from `https://app.example.com` to `https://api.example.com` is cross-origin. For certain methods/headers, the browser sends a **preflight**:

```http
OPTIONS /api/profile/email HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

The response may be:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: content-type,x-csrf-token
Vary: Origin
```

CORS preflights usually **do not carry session cookies**. If authentication blocks `OPTIONS` before CORS runs, the frontend gets a CORS error even when credentials for the actual request are completely valid.

Principles:

- Server specifies **trusted origins**; when allowing credentials, never use wildcard `*` in `Access-Control-Allow-Origin`.
- `fetch(credentials: "include")` does not override cookie `SameSite`, `Secure`, or third-party cookie restrictions.
- CORS does not decide whether the caller can modify a resource; authentication and authorization are required.
- Cross-origin forms can **send** requests without reading responses; therefore CORS cannot replace CSRF tokens.
- If frontend and API share the same origin, do not enable CORS just to "add security".

## 7. Security Headers: Policies Sent in HTTP Responses

Spring Security helps emit **security response headers**. Some headers may be added by default depending on version and response type; others—notably **CSP**—must be designed by the application.

| Header / Attribute | Primary Purpose | Implementation Notes |
| --- | --- | --- |
| `Cache-Control`, `Pragma`, `Expires` | Restrict caching of sensitive data | Static assets often need different rules |
| `X-Content-Type-Options: nosniff` | Prevent browsers from guessing MIME types | Must still return accurate `Content-Type` |
| `X-Frame-Options: DENY` or `SAMEORIGIN` | Mitigate clickjacking | Consider alongside CSP `frame-ancestors` |
| `Content-Security-Policy` | Control scripts, styles, frames, resources | **Not auto-generated as an app-specific policy** |
| `Strict-Transport-Security` | Browser prefers HTTPS after receiving valid HSTS | Typically emitted only on responses recognized as HTTPS |
| `Referrer-Policy` | Limit URL data leaked via `Referer` | Choose policy matching functional needs |
| `Permissions-Policy` | Restrict certain browser features | Depends on browser support and product needs |
| `Set-Cookie: ...; Secure; HttpOnly; SameSite=...` | Protect cookie lifecycle | **Cookie attributes**, not standalone response headers configured the same way |

### 7.1. Defaults Do Not Equal "Complete Protection"

When using Spring Security with Servlet or WebFlux, common headers like cache control, `nosniff`, frame options, and HSTS may be enabled by default; **the exact headers emitted and their values depend on version, stack, configuration, and HTTPS scheme**.

CSP must be tailored to frontend assets. Seeing `X-XSS-Protection` in older docs does not make it a reliable XSS defense in modern browsers.

**The proper way to verify** is inspecting HTTP responses **in the browser**, including success responses, redirects, errors, and reverse-proxy responses.

### 7.2. Headers on JSON APIs vs. Headers on HTML Pages

An SPA may have its HTML served from `https://app.example.com` while its JSON API sits at `https://api.example.com`. **The SPA's CSP must be on the HTML response delivering that document**; putting CSP on the JSON API does not govern scripts inside the HTML page loaded from the frontend.

Where a CDN serves the frontend, CSP may need to be configured at the CDN/hosting layer. Spring Security APIs only control responses that actually pass through their application security chain.

## 8. CSP: Protecting the Browser Against Untrusted Active Content

**Cross-Site Scripting (XSS)** allows untrusted data to execute as HTML or JavaScript. Fix it at the root with context-aware output encoding, sanitization where HTML is permitted, safe DOM APIs, and avoiding string-to-code rendering.

**Content Security Policy** is a complementary defense layer: the server supplies an allowlist or nonces/hashes, and the browser enforces the policy when loading/executing resources.

Example baseline CSP for a page without inline scripts:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```

| Directive | Meaning |
| --- | --- |
| `default-src 'self'` | Default fallback for resource directives |
| `script-src 'self'` | Allows same-origin scripts; blocks many inline scripts under this policy |
| `object-src 'none'` | Blocks object/embed plugins |
| `base-uri 'self'` | Restricts changes to the document base URL |
| `frame-ancestors 'none'` | Prevents this page from being framed |
| `form-action 'self'` | Restricts form submission targets |

Points to evaluate:

1. Which CDNs, fonts, analytics, workers, WebSockets, or iframes does the frontend use? The policy must match legitimate flows.
2. If using inline scripts, use **nonces/hashes**; avoid adding `'unsafe-inline'` just to silence console errors.
3. You can test with `Content-Security-Policy-Report-Only` first. **Report-only does not block scripts**.
4. CSP does not make input data safe by itself: legitimate JavaScript inside the origin can still send requests using the session cookie.
5. If partner embedding is required, use a tight `frame-ancestors` allowlist rather than opening to every origin.

### 8.1. Clickjacking and `X-Frame-Options`

Clickjacking embeds a sensitive screen in an iframe on a malicious site and manipulates click targets. Two tools:

- `X-Frame-Options: DENY` or `SAMEORIGIN`: traditional header to block framing.
- CSP `frame-ancestors`: more flexible policy allowing specific framing sources as needed.

**`frame-ancestors`** decides **who may embed this page**, whereas **`frame-src`** decides **which sources this page may embed**. Configuring conflicting values in `X-Frame-Options` and CSP can yield browser-dependent behavior; test on target browsers.

### 8.2. MIME Types, Caching, and Confidential Data

`X-Content-Type-Options: nosniff` reduces browsers guessing content types contrary to declared headers, especially for scripts/styles. It does not replace upload validation or returning accurate `Content-Type`/`Content-Disposition` headers.

`Cache-Control: no-store` suits many responses containing highly sensitive data; fingerprinted JS/CSS files can safely use long-term caching. CDNs and proxies must apply per-user cache rules; if a shared cache serves Alice's profile to Bob, backend permission checks alone cannot prevent the leak.

## 9. HTTPS/TLS: Securing Transport Before Talking About HSTS

**HTTPS = HTTP over TLS**. TLS provides confidentiality and integrity between two TLS peers and authenticates the endpoint via certificates. HTTPS prevents eavesdropping or tampering along that transport leg.

However, HTTPS **does not** determine whether a user can access `/admin`, does not stop CSRF, and does not prevent an XSS script from executing in the browser.

### 9.1. Two Common Deployment Models

```mermaid
flowchart TB
    A["Browser"] -->|"HTTPS"| P["Reverse proxy / TLS terminator"]
    P -->|"Internal HTTP or HTTPS"| S["Spring Boot"]
    S -->|"HTTP response"| P
    P -->|"HTTPS response"| A
```

- **TLS to the application:** Spring Boot receives HTTPS directly and recognizes the request as secure.
- **TLS terminated at the proxy:** the browser uses HTTPS to the edge, while the backend may receive HTTP from the proxy. Ensure the internal hop has appropriate protection and the app reliably detects the **external scheme/host**.

If the backend thinks requests arrived over HTTP, consequences include redirect loops, wrong absolute URLs, missing HSTS, missing `Secure` cookies, or broken-scheme OAuth callbacks.

### 9.2. Trusted Forwarded Headers

Proxies commonly pass metadata:

```http
Forwarded: for=198.51.100.17;proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
```

These headers **are untrustworthy if clients can send them directly to the backend**. Safe deployment steps:

1. Block direct Internet access to the backend bypassing the proxy.
2. Have the proxy **strip or overwrite** client-sent forwarded headers, then generate true values from the trusted connection.
3. Configure the application to accept forwarding metadata only from trusted hops.
4. Test redirect URLs, cookies, HSTS, and request URLs end-to-end through the edge.

Example Spring Boot configuration in a **controlled proxy** environment:

```yaml
# application.yml - use only after designing a clear trusted-proxy boundary
server:
  forward-headers-strategy: framework
```

`framework` enables Spring Framework's forwarded-header handling via Spring Boot. In some environments, the container/proxy `native` strategy fits better. The choice depends on your actual architecture; never trust Internet-supplied headers.

## 10. HSTS: Browser Remembers HTTPS for Future Requests

**HSTS (HTTP Strict Transport Security)** makes the browser remember that a host must be accessed over HTTPS. The server or edge sends the response header over **valid HTTPS**:

```http
Strict-Transport-Security: max-age=31536000
```

The browser caches the policy for `max-age` seconds and automatically upgrades future visits to that host to HTTPS. In supporting browsers, once recorded, HTTP URLs are upgraded before hitting the network.

### 10.1. HSTS Is Not a Redirect

| Mechanism | Who Enforces It? | Timing | Limitations |
| --- | --- | --- | --- |
| HTTP → HTTPS redirect | Server/proxy | After the HTTP request reaches the server | Initial HTTP request still occurs before the redirect |
| Remembered HSTS | Browser | Before subsequent requests to the host | Requires previously receiving the policy over valid HTTPS, unless preloaded |
| HSTS preload | Browser ships policy ahead of time | Can apply on first visit in supporting browsers | High operational criteria/cost; needs careful registration and removal planning |

HSTS **does not make HTTPS valid if the certificate is broken**, nor does it replace TLS, cipher, certificate, redirect, or proxy configuration.

### 10.2. `includeSubDomains` and `preload` Have Long-Term Impact

Example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Enabling `includeSubDomains` on `example.com` forces covered subdomains to support HTTPS—including legacy or staging services. `preload` adds browser preload-list commitments and criteria. Enable these only when your organization controls the entire domain and has a rollback plan.

HSTS sent over plain HTTP is not trusted by browsers to establish the policy; inspect the final response over HTTPS.

### 10.3. HSTS and Spring Security Behind a Proxy

In typical Spring Security setups, HSTS is written only when the request is recognized as **secure**. When the edge terminates TLS and forwards HTTP to the backend, the header may disappear.

Solutions include:

- Let the **edge** emit HSTS on HTTPS responses to the browser.
- Or configure scheme detection via trusted forwarded headers so the **application** emits HSTS.

Never let two layers emit conflicting policies, or emit HSTS only on some routes while unintentionally omitting it on errors/redirects.

## 11. Request Firewall: Preventing Inconsistent URL/Method Interpretation

URL-based authorization assumes gateways, containers, matchers, and handlers interpret the same request path identically. If one layer sees `/public/...` while another decodes/normalizes it into a sensitive path, pre-defined rules can be bypassed.

Representations to inspect include:

- Encoded slashes `%2F` and double slashes `//`.
- Semicolons `;` and matrix parameters.
- Backslashes, dot segments, control characters, or unusual encodings.
- Disallowed HTTP methods or parser discrepancies in method handling.
- Host/port/forwarded metadata altered improperly across hops.

An **HTTP firewall** rejects many anomalous requests before they are matched against authorization rules like normal requests.

### 11.1. Servlet: `StrictHttpFirewall`

In Servlet, `HttpFirewall` is used by `FilterChainProxy`. `StrictHttpFirewall` is the common strict default; it blocks many non-canonical paths and disallowed HTTP methods.

Example solely to illustrate relaxing **one** rule when the app has a verified need and end-to-end tests:

```java
@Bean
StrictHttpFirewall httpFirewall() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();

    // Enable only when matrix parameters are a genuine requirement
    // and you have verified how the proxy, container, and matchers handle ';'.
    firewall.setAllowSemicolon(true);

    return firewall;
}
```

Do not treat the snippet above as a "recommended default security config." Allowing semicolons can change how matchers interpret URLs; keep the firewall strict unless genuinely required.

### 11.2. Reactive: `StrictServerWebExchangeFirewall`

WebFlux uses `ServerWebExchangeFirewall` and its strict counterpart `StrictServerWebExchangeFirewall`. This is a Reactive-specific type; do not pass Servlet `HttpFirewall` directly into `SecurityWebFilterChain`.

When running both Servlet and WebFlux across different services, check firewall, route matching, and request parsing **separately per service**. Never copy Servlet config to WebFlux assuming identical methods and chains.

### 11.3. The Firewall Does Not Grant Business Permissions

A request `GET /api/orders/42` with a completely valid path still needs:

- Authentication: who is the caller?
- Authorization: do they hold `ORDER_READ`?
- Object-level authorization: which owner/tenant does order #42 belong to?
- Validation: is the ID valid, and does resource state permit access?

The firewall only enforces safer request representations. It **does not** verify owner/tenant and never fixes IDOR/BOLA.

## 12. Coordinating CSRF, Firewall, and Permissions on One Request

Consider `POST /api/orders/42/approve` using a session cookie. Proper conditions may include:

1. Gateway and HTTP parser accept a request with valid method/path.
2. HTTP firewall does not reject the URL representation.
3. If cross-origin and preflighted, CORS policy is handled appropriately.
4. CSRF token is valid if the request falls under CSRF protection.
5. Authentication confirms the session is active.
6. Authorization permits the order-approval action.
7. The service confirms order #42 is within the user's scope, in an approvable state, and meets business rules.
8. Response is emitted with appropriate headers; the browser enforces its policies.

```mermaid
flowchart TD
    A["POST /api/orders/42/approve"] --> B{"Valid URL and method?"}
    B -- No --> X["Rejected at proxy / firewall"]
    B -- Yes --> C{"Valid CSRF token if required?"}
    C -- No --> Y["403 from CSRF"]
    C -- Yes --> D{"Authenticated session?"}
    D -- No --> Z["401 or login redirect"]
    D -- Yes --> E{"Has ORDER_APPROVE authority?"}
    E -- No --> W["403 from authorization"]
    E -- Yes --> F{"Authorized for order 42 and valid state?"}
    F -- No --> W
    F -- Yes --> G["Execute business logic"]
    G --> H["Response + security headers"]
```

This is a **condition-checking diagram**, not an exact ordering of every Spring Security filter. Error handling, CORS, and request matching can interleave differently; tests must verify actual deployed behavior.

## 13. Servlet Configuration: Cookie Session, CSRF, and Response Headers

The example below uses Spring MVC with form login/session cookies and illustrative routes:

- `GET /health` is public.
- `GET /api/orders/{id}` requires authentication.
- `POST /api/orders/{id}/approve` requires authority `ORDER_APPROVE`.
- App-served HTML pages carry a CSP policy.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class ServletProtectionConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'; " +
                    "form-action 'self'"
                ))
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/health").permitAll()
                .requestMatchers("/login", "/assets/**", "/error")
                    .permitAll()
                .requestMatchers(HttpMethod.POST, "/api/orders/*/approve")
                    .hasAuthority("ORDER_APPROVE")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }
}
```

This is an **illustrative skeleton**: add imports, user store, controllers, form token handling, and service-layer authorization. Verify wildcard patterns and endpoints against your real router and Spring Security version.

Key notes:

- `csrf(withDefaults())` preserves token protection for state-changing actions.
- `headers(...contentSecurityPolicy(...))` adds an intentional CSP; it does not make the app auto-encode/sanitize output.
- `formLogin` and `logout` use session cookies; verify session expiration, cookie attributes, and session fixation protection.
- `authorizeHttpRequests` checks route authorities; service methods must still check permission **on the specific order ID**.
- `anyRequest().denyAll()` ensures unclassified routes are denied deliberately.
- Other headers like HSTS, frame options, and cache control must be verified on real responses; exact defaults depend on version and HTTPS context.

### 13.1. When the Frontend Is Cross-Origin

If SPA `https://app.example.com` calls API `https://api.example.com`, Spring Security needs CORS integration and an allowlist configuration source:

```java
@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.com"));
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    config.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
    ));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

Also enable `.cors(Customizer.withDefaults())` in the security chain when configuring integrated CORS. Servlet's `UrlBasedCorsConfigurationSource` lives in `org.springframework.web.cors`.

This configuration **does not build the SPA CSRF token flow**, cookie attributes, or cross-origin login endpoints on its own; design those explicitly. Never return CORS credentials for arbitrary origins.

### 13.2. Example Controlled HSTS Customization

When the application directly owns HSTS (and accurately recognizes HTTPS), you can define a tailored policy:

```java
.headers(headers -> headers
    .httpStrictTransportSecurity(hsts -> hsts
        .includeSubDomains(false)
        .maxAgeInSeconds(31536000)
    )
)
```

This is an **illustrative DSL snippet inside `HttpSecurity` configuration**, not advice to insert `.headers(...)` anywhere without inspecting your active chain. If the edge owns HSTS, avoid two conflicting policy sources. Always inspect the HTTPS response reaching the browser.

## 14. Reactive WebFlux Configuration: CSRF and Security Headers

In WebFlux, concepts match while APIs differ: `ServerHttpSecurity`, `SecurityWebFilterChain`, `authorizeExchange`, `ServerCsrfTokenRepository`, and `WebSession`.

Illustrative snippet for **WebFlux form login/session cookies**, which should **keep CSRF**:

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ReactiveProtectionConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            )
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/health").permitAll()
                .pathMatchers("/login", "/assets/**", "/error")
                    .permitAll()
                .pathMatchers(HttpMethod.POST, "/api/orders/*/approve")
                    .hasAuthority("ORDER_APPROVE")
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .authenticated()
                .anyExchange().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Important differences:

- `WebSessionServerCsrfTokenRepository` is the Reactive repository type; never use `HttpSessionCsrfTokenRepository` in WebFlux.
- `SecurityWebFilterChain` uses `WebFilter`s; never treat Servlet `FilterChainProxy` as the same class.
- `ReactiveSecurityContextHolder` propagates context in Reactor; never read the security context via thread-locals arbitrarily.
- `StrictServerWebExchangeFirewall` is the matching firewall; never substitute Servlet's `StrictHttpFirewall` bean.
- Reactive CORS config resides in `org.springframework.web.cors.reactive`; for cross-origin frontends, declare stack-appropriate policies.
- If the app is genuinely a **bearer-only API**, CSRF may be exempted for the scope proven free of cookie/ambient credentials; **never copy `csrf.disable()` into a WebFlux form-login config**.

### 14.1. Quick Stack Comparison Table

| Component | Servlet | WebFlux |
| --- | --- | --- |
| Security config | `HttpSecurity` | `ServerHttpSecurity` |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Token repository | `CsrfTokenRepository` / `HttpSessionCsrfTokenRepository` | `ServerCsrfTokenRepository` / `WebSessionServerCsrfTokenRepository` |
| Route auth | `authorizeHttpRequests` | `authorizeExchange` |
| Session | `HttpSession` | `WebSession` |
| HTTP firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Security context | `SecurityContextHolder` | `ReactiveSecurityContextHolder` |
| Test framework | `MockMvc` + `spring-security-test` | `WebTestClient` + `spring-security-test` |

## 15. Commonly Overlooked Risks Behind a Reverse Proxy

A configuration may pass on localhost yet fail in production:

### 15.1. Missing HSTS

- The backend sees HTTP after TLS termination and does not recognize external HTTPS.
- The proxy strips headers or adds them only on `200`, omitting error responses.
- Frontend HTML is hosted separately from the backend; you inspected the wrong response.
- Some security chains omit the matching header writer.

**Solution:** define HSTS ownership, configure trusted forwarding, and inspect final HTTPS responses per host.

### 15.2. "Disappearing" CSRF Tokens

- The proxy strips the custom `X-CSRF-TOKEN` header.
- The frontend fails to fetch a fresh token after login/logout.
- Different routes hit different security chains/repositories.
- The browser omits cookies due to SameSite/Secure or fetch credentials; the server sees a different session.

**Solution:** log token **presence/absence** without logging real values, verify which session and chain handle the request, and inspect the token handler.

### 15.3. Request Firewall Errors From Path Rewriting

- The edge decodes `%2F` while Spring Security still sees a different path.
- Certain routes use `;` for matrix variables.
- The gateway allows an HTTP method missing from the firewall's allowlist.
- The firewall rejects the request while the UI shows only a generic error.

**Solution:** inspect path/method at every hop; relax a rule only when justified and covered by tests.

### 15.4. Header Conflicts Between Edge and Application

- Edge injects `Access-Control-Allow-Origin` and Spring Security adds another.
- CDN serves a different CSP or omits CSP on HTML pages.
- Edge caches private responses; browsers receive another user's data.
- Edge sets HSTS `includeSubDomains` when the application has no plan to support HTTPS on those subdomains.

**Solution:** assign clear policy ownership per host/route, inspect final responses after CDN/proxy, and test errors and redirects as well.

## 16. Testing: Proving Every Layer Actually Works

Having a bean in configuration does not prove security. You need both **negative tests** (bad requests blocked) and **positive tests** (valid requests still succeed).

### 16.1. Minimum Test Matrix

| Scenario | Request / Action | Expected Outcome |
| --- | --- | --- |
| Missing CSRF token | POST with valid session/permissions but no token | `403` from CSRF layer; **business state unchanged** |
| Invalid CSRF token | POST with forged token | Rejected, data unchanged |
| Valid CSRF | POST + valid session + valid token | Passes CSRF; outcome still depends on authorization and validation |
| Unauthenticated | GET resource requiring login | `401` or login redirect, no data returned |
| Missing permission | POST with valid token but missing authority | `403` or appropriate denial |
| Allowed cross-origin | Browser sends `OPTIONS` preflight with right origin/method/headers | Valid preflight and actual response carry matching CORS headers |
| Disallowed origin | Preflight from external site | Browser is not granted read permission |
| CSP | HTML page attempts to load disallowed inline/third-party script | Browser blocks or reports violation per policy |
| Clickjacking | Untrusted site frames sensitive page | Browser blocks per frame policy |
| HTTPS/HSTS | HTTPS GET through proxy | Browser receives HSTS for right host, no redirect loops |
| HTTP firewall | Path with `%2F`, `;`, or unusual form | Rejected or handled safely per policy, no matcher bypass |
| Session fixation | Compare session ID after login vs. before login | ID rotates per configured protection |
| Logout | Replay cookie from invalidated session | Cannot access authenticated data |
| Caching | Two users sequentially hit the same sensitive URL via CDN | Never receive each other's private response |

Note: HTTP statuses from firewalls, containers, or proxies can vary by handler. More important than the exact code is that **malicious requests produce no side effects and leak no data**.

### 16.2. Servlet: Testing CSRF with `MockMvc`

With `spring-security-test` and `MockMvc` integrated with the Spring Security filter chain:

```java
// User has authority, but is missing CSRF.
mvc.perform(post("/api/orders/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("ORDER_APPROVE"))))
   .andExpect(status().isForbidden());

// Valid CSRF token: final outcome still depends on business logic.
mvc.perform(post("/api/orders/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("ORDER_APPROVE")))
        .with(csrf()));

// Valid CSRF but missing authority: blocked.
mvc.perform(post("/api/orders/42/approve")
        .with(user("bob"))
        .with(csrf()))
   .andExpect(status().isForbidden());
```

`with(user(...))` mocks a principal and `with(csrf())` injects a matching test token; these helpers do not replace tests for real login/session flows, object-level authorization, or proxy behavior.

You can also assert response headers:

```java
mvc.perform(get("/login").secure(true))
   .andExpect(header().string(
       "X-Content-Type-Options", "nosniff"));
```

For HSTS, mark the request as HTTPS using `secure(true)` and verify the header if this chain owns HSTS emission. Never assert HSTS on a simulated plain-HTTP request and mistakenly conclude the configuration is broken.

### 16.3. Reactive: Testing CSRF with `WebTestClient`

Assuming a WebFlux app using sessions/form login with a handler at `POST /api/orders/42/approve`:

```java
// Missing CSRF token.
webTestClient.mutateWith(mockUser("alice")
        .authorities(new SimpleGrantedAuthority("ORDER_APPROVE")))
    .post()
    .uri("/api/orders/42/approve")
    .exchange()
    .expectStatus().isForbidden();

// Valid CSRF token; outcome still depends on object permissions and handler.
webTestClient.mutateWith(mockUser("alice")
        .authorities(new SimpleGrantedAuthority("ORDER_APPROVE")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/42/approve")
    .exchange();
```

These helpers come from `spring-security-test` for WebFlux. Ensure `WebTestClient` is wired with Spring Security. Independently test login flows, data permissions, cookie lifecycles, and real HTTPS behavior.

### 16.4. External HTTP Inspection

Use `curl` to **inspect responses**, never mistaking it for browser policy enforcement:

```bash
# Check preflight for a valid frontend.
curl -i -X OPTIONS https://api.example.com/api/profile/email \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

# Check the same preflight with a disallowed origin.
curl -i -X OPTIONS https://api.example.com/api/profile/email \
  -H 'Origin: https://untrusted.example.net' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

# Inspect security headers over HTTPS.
curl -I https://app.example.com/
```

In browser DevTools, inspect **Network**, **Console**, **Cookies**, and CORS/CSP policies separately. `curl` can fetch content even when a browser denies scripts from reading the response via CORS or blocks script execution via CSP.

## 17. Diagnosis: Using Symptoms to Find the Right Layer

| Symptom | Likely Cause | Next Action |
| --- | --- | --- |
| Cookie-based POST returns `403` | Missing/invalid CSRF token or authorization | Inspect token, session, chain, and authorities |
| POST has valid CSRF token yet still `403` | Missing route/object permission | Check `hasAuthority`/`hasRole` and service policy |
| Private resource GET returns `302` login | Missing or invalid session auth | Check whether cookie was sent and session is valid |
| `OPTIONS` returns `401`/`403` | Preflight blocked by auth before CORS | Check CORS integration ordering |
| Browser reports CORS, curl returns `200` | Same-origin policy or CORS response | Inspect `Origin`, allow headers/methods, credentials, proxy |
| Inline script blocked | CSP `script-src` disallows inline | Fix templates or use nonces/hashes |
| iframe fails to embed | XFO or `frame-ancestors` | Configure framing policy for legitimate partners |
| HSTS missing over HTTPS | Backend thinks HTTP or proxy strips header | Check TLS termination and trusted forwarding |
| HTTPS redirect loop | Backend/proxy disagree on external scheme | Check `X-Forwarded-Proto` and redirect owner |
| Path with `%2F` returns `400` | Parser, firewall, or WAF rejected it | Identify rejecting hop, evaluate valid URL shape |
| Security headers present on backend but lost behind CDN | Edge generates/overwrites response | Inspect edge response received by browser |
| Session still usable after logout | Session not invalidated or extra session/token exists | Check server lifecycle, sticky sessions, token revocation |
| CORS passes yet cookie not sent | SameSite, Secure, Domain, credentials, browser policy | Read browser cookie diagnostics |
| HSTS breaks staging HTTPS | `includeSubDomains`/`preload` applied too broadly | Audit domain scope and operational plan |

### 17.1. Investigation Workflow from Request to Response

1. **Isolate a reproducible request:** method, URL, origin, scheme, header names, status, login/logout timing. Never record real cookie or token values.
2. **Trace the full path:** browser → CDN/proxy/WAF → container → firewall → security chain → handler.
3. **Separate server rejections from browser response blocks:** a browser CORS/CSP error does not always correspond to a backend `403`.
4. **Confirm which security chain caught the request:** are there multiple `SecurityFilterChain`/`SecurityWebFilterChain` beans, and what are their matchers and order?
5. **Check CSRF, authentication, and permissions independently:** valid token, authenticated session, authority, and data-level access.
6. **Inspect headers on the final response:** CSP on the right host's HTML, HSTS on HTTPS, cookie attributes, cache/frame policies.
7. **Check the proxy:** TLS termination, trusted forwarding, path/method rewrites, response header rewrites.
8. **Apply the smallest root-cause fix and re-run both positive and negative tests** so other policies are not weakened.

## 18. Secure Design in Real-World Scenarios

### 18.1. Admin Pages Need Both Clickjacking and CSRF Protection

An `/admin/roles` page lets admins assign privileges. Essential layers:

- Strong authentication and server-side admin authorization.
- CSRF tokens on role-changing POSTs when using cookies/sessions.
- CSP with `frame-ancestors 'none'` or a strict allowlist, plus matching frame policies.
- Proper TLS, HSTS, and cookie attributes.
- Audit logs for privilege changes and business confirmation for high-risk actions.

Skipping CSRF because "the admin is already logged in" is a mistake: CSRF exploits **that very active login session**.

### 18.2. Cross-Origin SPA Using Session Cookies

An SPA at `app.example.com` and API at `api.example.com`:

- CORS must allow the SPA origin, required methods/headers, and credentials as needed.
- CSRF tokens must be issued via an SPA-compatible mechanism and returned on state-changing requests.
- Cookies need proper Domain/Path, `Secure`, `HttpOnly` where appropriate, and `SameSite` matching reality.
- CSP must be attached to the HTML served by the frontend host.
- HTTPS/HSTS must be verified on each host and proxy.
- Authentication and resource permissions are always enforced by the API.

**Same-site does not mean same-origin**: `app.example.com` and `api.example.com` may share `SameSite` cookie scope yet still need CORS for JavaScript to read cross-origin responses.

### 18.3. APIs for Server or Mobile Clients

An API accepting only bearer tokens explicitly sent by clients can use a CSRF policy tailored to having no ambient credentials. Still, it requires:

- TLS and token validation.
- Route, method, and object-level permissions.
- HTTP firewall, URL validation, and input validation.
- Rate limiting at appropriate infrastructure layers.
- Cookies/CORS/CSP only where browser clients or HTML pages are involved.

Having no browser **does not mean** you can skip the HTTP firewall or TLS.

### 18.4. Multi-Gateway Systems

A request may traverse a CDN, WAF, API gateway, ingress, and service mesh. Across multiple hops, document:

- Which hop terminates TLS, and which re-encrypts TLS?
- Which layer creates `Forwarded`, and which is allowed to trust it?
- Which layer normalizes URLs and selects routes?
- Which layer emits HSTS, CORS, CSP, and cache headers?
- Do error responses from the WAF and API gateway include needed headers?
- Do trace IDs and audits avoid leaking credentials?

When multiple components "own" the same header, bugs often surface only post-deployment when responses collide or get rewritten.

## 19. Synthesis Exercise: Analyzing a Multi-Bug Email Change Flow

### Description

Application setup:

- SPA: `https://app.example.com` (HTML/CSS/JS served by CDN).
- API: `https://api.example.com` (Spring MVC behind a reverse proxy).
- Form login / cookie session.
- `POST /api/profile/email` updates email.
- Edge terminates TLS and forwards internal HTTP to the backend.

After deployment, the team runs into these issues:

1. Browser reports CORS errors on `OPTIONS`.
2. After fixing CORS, POST returns `403`.
3. Disabling CSRF makes POST work.
4. HSTS appears on HTTPS localhost but is missing in production.
5. CSP was added to the JSON API, yet malicious scripts still run inside the SPA page.
6. Certain URLs containing `;` return `400`.
7. Direct API calls return `200`, yet the CDN occasionally serves one user's profile to another.

### Layer-by-Layer Analysis

| Case | Layer to Inspect | Principled Fix |
| --- | --- | --- |
| 1 | CORS/preflight, chain, proxy | Run CORS before auth that blocks OPTIONS; configure origin/method/header allowlists |
| 2 | CSRF, authn/authz, cookie | Verify token, session, permissions, and source of the 403 |
| 3 | CSRF | Design token issuance/submission; keep protection on cookie-based POSTs |
| 4 | HTTPS/HSTS/trusted proxy | Verify external scheme recognition and HSTS ownership at edge/app |
| 5 | CSP/HTML frontend | Place CSP on the SPA's HTML response at CDN/frontend, and fix root XSS |
| 6 | HTTP parser/firewall/proxy | Verify whether `;` is truly needed and test normalization before relaxing firewall |
| 7 | CDN cache | Disallow shared caching of private data or configure reliable cache partitioning |

### Expected Test Results

- POST missing a token **does not change the email**; POST with a valid token and authorized user **updates the right profile**.
- Valid preflights succeed; disallowed origins are denied read access by the browser.
- SPA HTML carries the right CSP, and violating scripts are blocked in the browser.
- HTTPS responses reaching the browser include proper HSTS behind the proxy.
- Anomalous paths do not bypass route authorization.
- Two different user sessions never share private responses through the CDN.

## 20. Protection Layer Implementation & Testing Checklist

- [ ] Identify each endpoint's auth mechanism; distinguish cookie/ambient credentials from bearer-only.
- [ ] Ensure safe HTTP methods never mutate business state.
- [ ] For browser cookie sessions, issue, transmit, and validate CSRF tokens on protected requests.
- [ ] Handle token refresh after login/logout or session rotation properly for both forms and SPAs.
- [ ] Configure CORS whenever genuine cross-origin frontends exist; ensure preflights aren't wrongly blocked by auth.
- [ ] Serve HTML responses with CSP matching actual scripts/assets; use encoding/sanitization to prevent XSS.
- [ ] Select frame policy, MIME, cache, and `Referrer-Policy` headers based on data sensitivity.
- [ ] Ensure browsers receive valid HTTPS/TLS; scope HSTS accurately across hosts and subdomains.
- [ ] Verify TLS termination, trusted forwarding, and redirects through the real proxy.
- [ ] Keep the firewall strict; justify and test path encoding for any relaxed rule.
- [ ] Never rely solely on the firewall for route or object-level authorization.
- [ ] Configure session cookies with appropriate `Secure`/`HttpOnly`/`SameSite` and lifecycle; invalidate sessions on logout.
- [ ] Eliminate conflicts across CSP, CORS, HSTS, and cache headers between backend, gateway, and CDN.
- [ ] Write positive and negative tests for CSRF, permissions, CORS, anomalous paths, HTTPS/HSTS, and browser policies.
- [ ] Inspect edge-generated responses, `4xx/5xx` errors, and redirects for required headers.
- [ ] Never log passwords, session IDs, bearer tokens, CSRF tokens, or unnecessary sensitive data.

## 21. Self-Check Questions

**1. Does a cookie-based POST with a valid CSRF token automatically have permission to change an email?**  
No. It still requires authentication, authorization for the specific user/resource, and validation.

**2. Does CORS protect the backend from all POSTs originating on malicious websites?**  
No. CORS primarily governs whether cross-origin JavaScript in the browser can read responses. CSRF defends against forged state-changing requests when credentials are auto-sent.

**3. Does HSTS automatically turn an HTTP server into HTTPS?**  
No. TLS and certificates must still be deployed; HSTS is enforced by the browser after receiving a valid policy over HTTPS or via preload.

**4. With CSP enabled, do you still need to escape user-supplied content?**  
Yes. XSS must be prevented at the source through safe output rendering; CSP is a supplementary containment layer.

**5. Does `StrictHttpFirewall` replace tenant-level permission checks?**  
No. The firewall filters malformed request structures; data permissions belong in authorization and business logic.

**6. Why does HSTS sometimes disappear when Spring Boot sits behind a load balancer?**  
Because TLS may terminate at the load balancer, leaving the backend seeing plain HTTP or an edge rewriting headers. Check trusted forwarding and the final HTTPS response.

**7. Why can't Servlet configuration be copied verbatim to WebFlux?**  
Because classes such as `HttpSecurity`, `SecurityFilterChain`, `HttpSessionCsrfTokenRepository`, and `StrictHttpFirewall` differ from their Reactive counterparts. The threat model is shared, yet the execution stack differs.

**8. Does a `400` on an unusual URL mean the application lacked access permissions?**  
Not necessarily. An HTTP parser, proxy, or firewall may have rejected it before authorization. Identify the rejecting hop instead of blindly relaxing the firewall.

## 22. Reference Documentation

Cross-check documentation against your deployed dependency version, as DSL APIs and defaults evolve across versions:

- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — Servlet HTTP Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive HTTP Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html)
- [Spring Security — Reactive WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Framework — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy)
- [MDN — Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)

**Key takeaway:** designing Spring Security Protection is more than toggling checkboxes. You must trace **threat → server request checks → browser policy enforcement → proxy effects → verification tests**. When the layers align, legitimate requests flow smoothly while forged requests, malformed URLs, unauthorized actions, and unsafe browser content are stopped at the right boundary.
