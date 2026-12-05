# What Is Spring Security Protection and Which Threat Categories Must Be Handled?

> **Chapter:** Protection Map  
> **Scope:** SPRING_SECURITY_HTTP_PROTECTION — HTTP and browser protection with Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management; applicable to both Servlet and Reactive (WebFlux).

## 1. Why Can an Authenticated Application Still Be Attacked?

A system that already authenticates users and enforces API authorization can still be vulnerable at other boundaries: the browser automatically attaches cookies to a forged request; JavaScript on an untrusted website attempts to read API data; page content is embedded in an `iframe` to trick users into clicking buttons; a proxy and the application interpret a URL in two different ways; or an attacker hijacks an already authenticated session.

**Spring Security Protection** is a set of mechanisms that mitigate those risks during HTTP request handling. It complements *authentication* and *authorization*, while working alongside controls enforced by the browser, web server, reverse proxy, TLS, and application code.

After this lesson, learners should be able to:

- Classify threats by **point of exploitation** and choose the appropriate layer of defense.
- Accurately distinguish CSRF from CORS, CSP from XSS prevention, HSTS from HTTPS, and HTTP firewall from URL authorization.
- Identify equivalent mechanisms in Servlet and WebFlux; verify security behavior using HTTP requests and testing tools.
- Diagnose `400`, `401`, `403` errors, rejected preflights, CSP violations, or invalidated sessions without hastily disabling protections.

### Running Scenario

Suppose `https://app.example.com` is the account management UI, `https://api.example.com` serves the API, and users sign in using a session cookie. The system supports viewing a profile, changing an email address, transferring money, and administration. The questions that must be answered include:

1. Can a malicious site make the user's browser **send** an email-change request?
2. Can JavaScript on an untrusted origin **read** API responses?
3. When untrusted HTML/JavaScript slips into a page, what is the browser allowed to execute?
4. Is the `/admin` URL through a proxy interpreted the same way by Spring Security and the controller?
5. Do the session and cookie remain secure across login, logout, network changes, or transitions over HTTPS?

No single configuration solves all five questions.

## 2. Defense Layer Map Along the HTTP Flow

```mermaid
flowchart LR
    A["Browser / HTTP client"] --> B["TLS and reverse proxy"]
    B --> C["HTTP firewall and CORS handling"]
    C --> D["Spring Security filter chain"]
    D --> E["Controller / Handler and business logic"]
    E --> F["HTTP response: headers, cookies, content"]
    F --> A
    A -. "Enforces CORS, CSP, HSTS, SameSite" .-> A
```

The diagram illustrates responsibility boundaries, **not the fixed order of every filter**. The actual order depends on the Servlet/WebFlux stack, configuration, and infrastructure. In particular, **CORS preflight must be handled before authentication steps that could reject requests without cookies**.

| Boundary | Primary Responsibility | Example |
| --- | --- | --- |
| Browser | Enforces same-origin policy, CORS, CSP, HSTS, cookie attributes | Blocks scripts on an untrusted origin from reading responses lacking `Access-Control-Allow-Origin` |
| Edge/proxy/TLS | Encrypts transport, normalizes forwarding, selects valid host | HTTPS, request size limits, `Forwarded` header configuration |
| Spring Security | Authentication, authorization, CSRF verification, firewall, writing security headers, session management | Rejects a POST missing a CSRF token |
| Application | Input validation, output escaping, object-level authorization, ensuring methods have no side effects | User A cannot read User B's orders |

**Principle:** a header or filter cannot replace checks at the business layer. For example, a firewall blocks certain malformed URLs, but it does not prove that a user is authorized to access `/admin/reports`.

### Threat → Defense Map

| Threat Category | Representative Scenario | Core Defense | How to Detect / Test |
| --- | --- | --- | --- |
| **CSRF** | External site causes an authenticated browser to send a POST to change email | CSRF token, proper HTTP methods, supplementary SameSite cookie | POST with cookie but missing/invalid token is rejected |
| **Cross-origin data exposure** | Script from an untrusted origin reads personal response data | CORS allowlist, API authentication and authorization | Preflight/response does not grant read access to untrusted origins |
| **XSS and active content** | Untrusted data executes as script | Output encoding/sanitization in the application; CSP limits impact | Disallowed scripts are blocked, CSP reports are generated |
| **Clickjacking** | Another site embeds a transaction screen inside an iframe | `frame-ancestors` and/or `X-Frame-Options` | Attempt embedding from a disallowed origin |
| **Downgrade/MITM** | Redirect from HTTP is intercepted in transit | HTTPS/TLS, HSTS after valid HTTPS | HTTPS response includes HSTS; transport does not downgrade to HTTP |
| **MIME sniffing and sensitive caching** | Browser misguesses content type; cache retains private pages | `X-Content-Type-Options`, `Cache-Control` | Inspect actual headers on the response |
| **Path/method ambiguity** | Encoded URLs or unusual HTTP methods bypass matchers | `StrictHttpFirewall` / `StrictServerWebExchangeFirewall`, deny-by-default rules | Anomalous requests are rejected before the handler |
| **Session fixation/hijacking** | Session ID is known in advance or cookie is exposed | Rotate session ID, `Secure`/`HttpOnly`/`SameSite` cookies, logout/invalidation | Observe ID before/after login, cookies, and logout |
| **Multi-layer misconfiguration** | Proxy, CORS, Spring chain, and application enforce conflicting policies | Single clear source of truth, request–response inspection, integration tests | Pinpoint which exact layer returns the error |

## 3. Three Foundational Concepts: Origin, Site, and Ambient Credentials

An **Origin** is defined by the tuple **scheme + host + port**. Therefore, `https://app.example.com` and `https://api.example.com` are *cross-origin*, even though they are usually *same-site*. `https://app.example.com` and `http://app.example.com` are also different origins.

**Site** governs policies such as `SameSite` cookies; in modern browsers, determining same-site also depends on scheme and registrable domain. The terms *same-origin* and *same-site* should not be used interchangeably.

**Ambient credentials** are credentials that a browser can automatically attach according to its rules, typically a session cookie. This is a key prerequisite for CSRF. In contrast, JavaScript explicitly adding a bearer token to the `Authorization` header is a different model; however, if the application still accepts authentication cookies or another automatically sent credential mechanism, CSRF risk must still be evaluated.

Three useful checks:

- **Can the request be sent?** CORS is not a general mechanism that stops the browser from sending all cross-origin requests.
- **Can the script read the response?** This is what CORS controls in the browser.
- **Is the server allowed to perform the operation?** This is the responsibility of authentication, authorization, CSRF, and business rules.

## 4. CSRF: Protecting Operations That Rely on Session Cookies

### 4.1. Attack Mechanism

A user is signed in to `https://api.example.com`. When they visit another site, that site can cause the browser to issue a request to the API. If the browser attaches the authentication cookie and the endpoint accepts the action, the server may mistake it for the user's intent.

Illustrative example (hypothetical endpoint):

```html
<!-- A site outside the application can still create a form to submit a request -->
<form action="https://api.example.com/profile/email" method="post">
  <input name="email" value="attacker@example.net">
  <button type="submit">Submit</button>
</form>
```

A simple HTML form does not need to read the response to cause a state change. Therefore, **CORS does not replace CSRF protection**.

### 4.2. Token-Based Defense

With the *synchronizer token* pattern, the server issues a token bound to the user context; legitimate forms or scripts send the token in a hidden input or header. An attacker on another origin typically cannot read the valid token to include it.

```mermaid
sequenceDiagram
    participant B as Legitimate Browser
    participant S as Spring Security
    participant X as External Site
    B->>S: GET form / UI
    S-->>B: CSRF token via application mechanism
    B->>S: POST + session cookie + CSRF token
    S-->>B: Passes CSRF verification
    X->>S: POST + auto-sent cookie, missing token
    S-->>X: 403 (when request reaches the CSRF filter)
```

Key points to remember:

- By default, Spring Security protects **unsafe** methods (typically POST, PUT, PATCH, DELETE); **GET/HEAD/OPTIONS/TRACE must not cause business state changes**. An endpoint like `GET /transfer?amount=...` is inherently dangerous by design.
- In Servlet applications, tokens are commonly stored via `HttpSessionCsrfTokenRepository`; `CookieCsrfTokenRepository` may be used for certain JavaScript applications. In WebFlux, `WebSessionServerCsrfTokenRepository` is used by default.
- In modern Spring Security versions, Servlet tokens use **deferred loading** and **BREACH protection**. SPAs reading the token from a cookie need appropriate handling; tokens may need to be reissued after login/logout. Do not simply swap the repository and assume the frontend works correctly.
- `SameSite=Lax/Strict` helps mitigate certain cookie-based CSRF attacks, but it does not cover all environments or same-site cross-origin cases; CSRF tokens remain valuable for cookie-based systems.
- If an API **truly** uses neither cookies nor ambient credentials, accepts only bearer tokens via headers, and every authentication path has been verified, exempting CSRF on a narrow scope can be considered. Calling an app "REST" or setting `STATELESS` is **not sufficient** to conclude CSRF protection is unnecessary.
- After using `csrf().ignoringRequestMatchers(...)` or disabling CSRF, document the authentication model and test the corresponding endpoints.

**Diagnostic note:** a POST returning `403` even when the account is logged in can be caused by a **missing/expired CSRF token** or by **authorization**. Inspect the relevant logs, token, HTTP method, cookies, and security chain before making changes.

## 5. CORS: Policy for Cross-Origin JavaScript Access

CORS (*Cross-Origin Resource Sharing*) is the mechanism by which a server tells the browser which origins are allowed to read cross-origin responses and under what conditions. CORS **is not an authentication system**, **does not protect an API from curl or server-to-server clients**, and **is not a CSRF defense**.

A JavaScript request may trigger a **preflight**:

```http
OPTIONS /api/account HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
```

The server may respond with:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Vary: Origin
```

Preflight requests typically **do not carry session cookies**. If authentication runs before CORS handles this request, the application may return `401/403` for `OPTIONS`, and the browser will report a CORS error even though the API works fine with other clients.

### Configuration Principles

1. Declare **specific trusted origins**, such as `https://app.example.com`; do not arbitrarily reflect the `Origin` header.
2. When enabling `allowCredentials(true)`, **do not use `allowedOrigins("*")`**; allow only the required origins. If patterns are necessary, evaluate the matching domains strictly.
3. Restrict methods, request headers, and exposed response headers to what is needed; with multiple origins, check how caches handle `Vary: Origin`.
4. Correct CORS configuration alone **is not enough**: JavaScript sending cookies cross-origin also depends on fetch/XHR `credentials`, cookie attributes, and browser rules.
5. In Spring Security, enable CORS integration so CORS is processed before authentication rules that might reject preflights.

If the frontend and API share the **same origin**, the browser does not require CORS for that flow. Only configure CORS when genuine cross-origin requests exist.

## 6. Security Headers: Instructing the Browser to Handle Responses Safely

Security headers are sent by the server in the **HTTP response**, though most of their enforcement happens in the **browser**. Defaults can vary across versions and configurations; inspect actual responses.

| Header / Mechanism | Purpose | Notes |
| --- | --- | --- |
| `Cache-Control: no-cache, no-store...` | Restricts caching of responses containing sensitive data | Customize separately for static assets that should be cached |
| `X-Content-Type-Options: nosniff` | Prevents browsers from guessing MIME types | You must still return the correct `Content-Type` |
| `X-Frame-Options: DENY` or `SAMEORIGIN` | Mitigates clickjacking in supporting browsers | CSP `frame-ancestors` is more flexible |
| `Content-Security-Policy` | Restricts allowed sources for scripts, styles, frames, and resources | **Not added automatically by default**; must be tailored to the application |
| `Strict-Transport-Security` | Remembers the HTTPS-only access policy | Browsers only accept it over trusted HTTPS |
| `Referrer-Policy` | Controls how much URL information is sent in `Referer` | Choose policy based on privacy/functional needs |
| Cookie `Secure`, `HttpOnly`, `SameSite` | Restricts cookie transport, JavaScript access, and cross-site sending | These are cookie attributes, **not** standalone security response headers |

In standard setups, Spring Security automatically adds several headers such as cache control, `nosniff`, frame options, and HSTS on HTTPS responses. **CSP must be explicitly configured**; do not rely on the legacy `X-XSS-Protection` header as your primary XSS defense.

### 6.1. CSP and Limiting XSS Impact

**XSS** occurs when untrusted data becomes executable HTML/JavaScript. The root defense is **context-aware output escaping**, avoiding arbitrary HTML concatenation, and sanitizing content where HTML is permitted. **CSP** is an additional layer of defense when the application has a bug or a third-party source is compromised.

Example starter policy for an application that controls all of its own assets:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```

Explanation of several directives:

- `default-src 'self'`: fallback default rule for resource types that fall back to it.
- `script-src 'self'`: accepts scripts only from the same origin under this policy; avoid loosening it with `'unsafe-inline'`.
- `object-src 'none'`: disallows loading object/embed plugins.
- `base-uri 'self'`: restricts the document's base URL.
- `frame-ancestors 'none'`: forbids other origins from embedding the page in a frame; use an allowlist if legitimate embedding is required.
- `form-action 'self'`: restricts where forms can submit data.

Applications with inline/dynamic scripts may need **nonces or hashes**; do not add `'unsafe-inline'` just to silence console errors. CSP must also account for CDNs, fonts, WebSockets, violation reporting, and template engines. You can roll out **`Content-Security-Policy-Report-Only`** first, collect legitimate violations, and then switch to enforcement mode. Report-only **does not block** scripts from running.

### 6.2. HSTS and HTTPS Configuration

HTTPS/TLS encrypts and authenticates the current connection; HSTS instructs the browser to **prefer HTTPS on subsequent visits** to the remembered host. An example:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

- HSTS is recorded by the browser from an **HTTPS response with a valid certificate**; sending the header over HTTP does not achieve the intended effect.
- `includeSubDomains` affects all subdomains, including hosts not yet ready for HTTPS. Enable it only after auditing the entire scope.
- `preload` is a separate operational commitment; do not add it casually. HSTS does not replace proper TLS, redirect, certificate, and proxy configuration.
- When terminating TLS at a reverse proxy, ensure the application and infrastructure handle scheme/forwarded headers in a controlled way to avoid missing HSTS headers or broken redirects.

### 6.3. Clickjacking and MIME Sniffing

A screen with a "Confirm" button embedded inside an iframe on a malicious site can be overlaid to trick users into acting. `X-Frame-Options` and CSP `frame-ancestors` restrict framing capabilities. Choose a policy matching real requirements (e.g., whether partner iframes are used).

`X-Content-Type-Options: nosniff` reduces the chance of browsers sniffing content contrary to `Content-Type`. It does not fix unchecked file uploads; the application must still validate file types, access permissions, and how files are served.

## 7. HTTP Firewall: Keeping Request Interpretation Consistent

URL-based authorization rules are only meaningful if the reverse proxy, container, firewall, matcher, and handler **interpret paths the same way**. Variants such as unusual dots, `//`, semicolons, backslashes `\`, or encoded slashes `%2F` can cause components to parse paths differently. One layer might match `/public/**`, while another resolves it to a protected path.

Spring Security provides:

- **Servlet:** `HttpFirewall`, typically defaulting to `StrictHttpFirewall` in `FilterChainProxy`.
- **WebFlux:** `ServerWebExchangeFirewall`, defaulting to `StrictServerWebExchangeFirewall` in `WebFilterChainProxy`.

Strict firewalls reject many unnormalized URLs, disallowed HTTP methods, and dangerous characters in certain request parts. A request blocked by the firewall typically surfaces as **`400 Bad Request`** (or the status returned by a configured handler/gateway), **distinct from a `403` caused by authorization denial**.

If a legitimate API requires matrix variables with `;` or a special URL format:

1. Verify the requirement against a real endpoint and check the entire proxy → application path.
2. Identify the exact rule blocking the request.
3. Loosen only the specific rule needed, backed by a regression test; avoid replacing all checks with an overly permissive firewall.
4. Keep URL authorization rules simple with a deny fallback; enforce authorization at the service/domain layer to avoid relying solely on URL representations.

Servlet example when there is **a clear business justification and test coverage**:

```java
@Bean
StrictHttpFirewall httpFirewall() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();
    firewall.setAllowSemicolon(true); // Only use if the application genuinely requires it
    return firewall;
}
```

WebFlux has the corresponding `StrictServerWebExchangeFirewall` class and its own configuration methods. Do not mix Servlet APIs into WebFlux or vice versa.

## 8. Session Protection: From Login to Logout

A session cookie represents the user's access rights, so managing the session lifecycle is just as important as verifying passwords.

### 8.1. Session Fixation and Session Hijacking

**Session fixation** occurs when an attacker tricks a victim into using a known session ID and then logging in. Spring Security on Servlet supports rotating the ID upon successful authentication; with modern Servlet containers, the `changeSessionId` strategy is the common default. If you build custom login flows or integrate SSO, verify that this protection remains active.

**Session hijacking** is when someone else uses an exposed session cookie/token. Risk-reduction layers include HTTPS, properly scoped cookie attributes, reasonable lifetimes, invalidating sessions on logout, mitigating XSS, and monitoring anomalous activity. `HttpOnly` prevents scripts from reading the cookie, but **does not stop all XSS**: a script executing within a legitimate origin can still issue requests carrying the cookie.

### 8.2. Cookies and Practical Limits

```http
Set-Cookie: JSESSIONID=random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is a **structural example**, not a guarantee that an application sets these attributes automatically.

| Attribute | Meaning |
| --- | --- |
| `Secure` | Sends the cookie only over HTTPS connections where applicable |
| `HttpOnly` | Prevents JavaScript from directly reading the cookie |
| `SameSite=Lax/Strict/None` | Controls cookie sending in cross-site contexts; `None` must be paired with `Secure` in modern browsers |
| `Path`, `Domain` | Scopes where the cookie is sent; avoid broadening `Domain` unnecessarily |
| `Max-Age`/`Expires` | Defines cookie lifetime; must align with server-side session timeout |

In Spring Boot Servlet, session cookies may be managed by the servlet container or Spring Session; in WebFlux, `WebSession` and cookie resolvers have different APIs. Configure attributes at the **exact component creating the cookie**, and inspect the actual `Set-Cookie` header after login and the response on logout.

### 8.3. Stateful vs. Stateless

- **Stateful:** the server stores session state, and the browser typically carries `JSESSIONID`. Requires CSRF protection for cookie-based actions, session timeout, session fixation protection, and logout handling.
- **Stateless bearer API:** the client sends a token in `Authorization` on each request; usually no HTTP session is needed. However, you must evaluate token storage, XSS, refresh tokens, revocation, and fallback authentication paths.
- `SessionCreationPolicy.STATELESS` is a session policy in Servlet security; it does not guarantee that nothing else in the system uses cookies, nor does it render XSS/CSRF harmless.

Limiting concurrent sessions can be useful for sensitive accounts, though behavior varies by session storage architecture, clustering, authentication type, and framework version. Do not apply Servlet examples verbatim to WebFlux.

## 9. Skeleton Configurations for Servlet and WebFlux

The two examples below illustrate **where protection layers connect** using Spring Security's Java lambda DSL. They assume an application using form/cookie login and serving its own HTML pages. In real deployments, add imports, endpoints, CORS settings for your specific topology, and a CSP tailored to your assets.

### 9.1. Servlet: `SecurityFilterChain` with `HttpSecurity`

```java
@Configuration
@EnableWebSecurity
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; script-src 'self'; " +
                        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
                    )
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/login", "/error").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Explanation:

- `csrf(withDefaults())` keeps CSRF protection enabled for unsafe requests; forms must submit a valid token.
- `cors(withDefaults())` enables CORS integration but **does not define an allowlist by itself**. If the app has a cross-origin frontend, you must declare a CORS configuration source.
- `headers(...contentSecurityPolicy(...))` adds a custom CSP; other default headers should still be verified on the response.
- `anyRequest().authenticated()` only enforces authentication; specific resource access still requires `hasRole`, `hasAuthority`, or service-layer checks.
- The `script-src 'self'` policy will block inline scripts without a nonce/hash; adjust the frontend accordingly.

Example **Servlet CORS source** for a cookie-based API allowing only a single frontend origin:

```java
@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
    ));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

Import `org.springframework.web.cors.UrlBasedCorsConfigurationSource` (Servlet). In a cross-origin SPA setup, this is **not yet a complete CSRF configuration**: you must design token issuance/rotation, compatible SameSite cookies, and how the frontend sends the token.

### 9.2. WebFlux: `SecurityWebFilterChain` with `ServerHttpSecurity`

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; script-src 'self'; " +
                        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
                    )
                )
            )
            .authorizeExchange(auth -> auth
                .pathMatchers("/assets/**", "/login", "/error").permitAll()
                .anyExchange().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

WebFlux uses `ServerWebExchange`/`WebFilter` and `WebSession` instead of `HttpServletRequest`/`Filter` and `HttpSession`. When implementing a CORS source in WebFlux, import `org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource` or configure an appropriate `CorsWebFilter`. The two classes named `UrlBasedCorsConfigurationSource` in Servlet and Reactive **are not in the same package**.

| Configuration Point | Servlet (Spring MVC) | Reactive (WebFlux) |
| --- | --- | --- |
| Security chain | `SecurityFilterChain` / `HttpSecurity` | `SecurityWebFilterChain` / `ServerHttpSecurity` |
| Access matcher | `authorizeHttpRequests` / `requestMatchers` | `authorizeExchange` / `pathMatchers` |
| Default CSRF token | HTTP session via `HttpSessionCsrfTokenRepository` | WebSession via `WebSessionServerCsrfTokenRepository` |
| CORS integration | `CorsFilter`, `CorsConfigurationSource` | `CorsWebFilter`, reactive `CorsConfigurationSource` |
| Default HTTP firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| HTTP testing tool | `MockMvc` + spring-security-test | `WebTestClient` + spring-security-test |
| Session and cookies | Servlet container, optionally with Spring Session | `WebSession` and reactive session infrastructure |

**Example scope warning:** do not copy both configurations into the same application and assume both stacks process a single request. Choose the stack your application actually runs on, and review your Spring Security version, filter ordering, and declared `SecurityFilterChain`/`SecurityWebFilterChain` beans.

## 10. Testing: Measure Actual Behavior, Not Just Configuration

### 10.1. Minimum Test Matrix

| Scenario | Request to Construct | Expectation When Configured Correctly |
| --- | --- | --- |
| Missing CSRF | Logged-in user, state-changing POST, no token | `403` from CSRF protection when passing through the relevant chain |
| Invalid CSRF | POST with forged/expired token | Rejected; no state change occurs |
| Valid CSRF | POST with matching session and token | Passes CSRF; final outcome still depends on authz/validation |
| CORS for allowed origin | OPTIONS with `Origin` and `Access-Control-Request-Method` | Response contains appropriate `Access-Control-Allow-*` headers |
| CORS for disallowed origin | Same preflight but different `Origin` | Browser is denied read access; server may return an error or omit CORS headers |
| CSP | HTML attempts to load script from a disallowed source | Browser blocks it and logs a CSP violation in the console |
| HSTS | HTTPS GET from the right host | HSTS header meets policy; HTTP is not a trusted source of HSTS |
| Clickjacking | Untrusted origin attempts to embed sensitive page in an iframe | Browser blocks embedding via `frame-ancestors`/`X-Frame-Options` |
| Firewall | Unusual path like encoded slash or `//` | Rejected at firewall/proxy according to policy |
| Session fixation | Record session ID before and after login | Session ID rotates per the configured protection |
| Logout | Replay old cookie after logout | Cannot access authenticated content |
| Resource-level authorization | User A requests a resource belonging only to User B | Denied at API/service even though the URL is valid |

Do not hardcode every test to a single status code: proxies, firewalls, error handlers, and business logic may return different codes. The primary criterion is that **unauthorized users or actors cannot cause side effects and cannot read protected data**.

### 10.2. Testing CSRF with Servlet `MockMvc`

Example with `spring-security-test` (assuming `/profile/confirm` succeeds when the payload is valid):

```java
// Missing token: request fails CSRF validation.
mvc.perform(post("/profile/confirm").with(user("alice")))
   .andExpect(status().isForbidden());

// Valid token: request passes CSRF;
// it may still be rejected by authz/validation or endpoint logic.
mvc.perform(post("/profile/confirm")
        .with(user("alice"))
        .with(csrf()));
```

Use `csrf().asHeader()` to test tokens sent via headers, or `csrf().useInvalidToken()` to simulate an invalid token. When testing real responses, configure `springSecurity()`/security filter integration on `MockMvc`.

### 10.3. Testing CSRF with Reactive `WebTestClient`

```java
webTestClient.mutateWith(csrf())
    .post()
    .uri("/profile/confirm")
    .exchange();
```

Use the `spring-security-test` helpers for WebFlux combined with appropriate mock authentication and expectations. Test **both requests with a token and requests without a token** to catch accidental filter bypasses.

### 10.4. Inspecting CORS and Headers Directly

```bash
# Check preflight from an allowed origin
curl -i -X OPTIONS https://api.example.com/api/account \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

# Check headers over HTTPS
curl -I https://app.example.com/
```

Run the same check with `Origin: https://untrusted.example.net` and compare. **curl does not enforce CORS like a browser**: curl shows headers and responses, while definitive evidence of CORS/CSP behavior requires browser testing. Do not record real session IDs, bearer tokens, or CSRF tokens in shared logs.

## 11. Diagnosing Security Conflicts in Production

When errors arise, start from the actual request and response:

1. **Frame the situation:** request URL, method, origin, scheme, whether cookies were sent, request headers, response headers/status, timing before/after login or logout, Servlet or WebFlux stack. Mask secret values when saving traces.
2. **Look at the first signal:** `400` usually points to an HTTP parser/firewall/proxy; `401` means missing/invalid authentication; `403` may be CSRF or authorization; `302` may be a login redirect; CSP errors appear in the browser console; CORS errors mean the browser was not granted permission to read the response.
3. **Identify which security chain handled the request:** multiple chains have their own matchers and precedence order. An endpoint hitting an unexpected chain will receive different CSRF/CORS/header policies.
4. **Compare browser vs. non-browser clients:** if curl returns 200 while the browser fails, inspect origin, preflight, CSP, and cookie policies. If both are rejected, check server/gateway policies first.
5. **Inspect edge/proxy:** TLS termination, forwarded headers, HTTP→HTTPS redirects, host/path rewrites, stripped/overwritten headers, and caching.
6. **Fix the root cause and re-run the regression matrix:** avoid disabling CSRF, CORS, CSP, or the firewall globally just for one endpoint.

| Symptom | Diagnostic Question | Resolution Path |
| --- | --- | --- |
| `OPTIONS` returns `401/403` | Did preflight hit authentication before CORS? | Declare CORS integration for the right stack and routes |
| Form POST after login gets `403` | Was the token cleared on login/logout, or did the form/SPA refresh it? | Fix the token issuance flow rather than disabling CSRF app-wide |
| API works via curl but frontend reports CORS | Do allow-origin/credentials headers match the request? | Restrict origins and keep preflight/actual responses consistent |
| Inline JavaScript is blocked | Does CSP disallow inline scripts? | Move scripts to external files or use controlled nonces/hashes |
| Partner page cannot embed iframe | Is `frame-ancestors` or `X-Frame-Options` blocking it? | Decide which partners may embed and update the policy |
| `400` on URLs containing `%2F` or `;` | Did the parser, gateway, or HTTP firewall reject it? | Keep URLs consistent; relax only the specific rule needed |
| Cookie lost after cross-site redirect | Are `SameSite`, `Secure`, scheme, and credentials compatible? | Adjust cookie/redirect design to match the actual flow |
| HSTS missing after deployment | Is TLS terminated at a proxy, and is the browser-facing response truly HTTPS? | Configure HTTPS and trusted forwarded headers |

## 12. Building an Operable Defense Layer

For a new application or a security review, proceed in the following sequence:

1. **Map the real topology:** frontend origins, backend origins, proxied hosts, protocols, authentication mechanisms, and where sessions/cookies are created.
2. **Classify endpoints:** read-only, state-changing, public, authenticated, role/object-level restricted. Set tight authorization rules and verify at the service layer.
3. **Choose a CSRF strategy:** keep tokens for cookie-based flows; clearly prove the exemption scope for pure bearer APIs.
4. **Enable CORS only if needed:** allowlist valid frontends, test cookie-less preflights and credentialed requests.
5. **Verify headers in the browser:** keep useful defaults, design CSP around actual assets, plan HSTS across the full domain and proxy setup.
6. **Verify HTTP firewall and sessions:** unusual URLs, cookie attributes, session ID rotation, logout, timeouts; review the matching Servlet/WebFlux configuration.
7. **Automate regression tests:** cover both rejected and valid cases; re-verify after changes to proxies, CDNs, Spring Security, and the frontend.

### Misconceptions to Avoid

- **"Enabling CORS eliminates CSRF."** False: CORS primarily governs whether scripts can read responses; form requests can still trigger side effects.
- **"Enabling CSP eliminates XSS."** False: you still need output encoding/sanitization at the source; CSP is an extra defense layer.
- **"With HTTPS, HSTS doesn't matter."** HTTPS protects the current connection; HSTS reduces downgrade opportunities on future visits.
- **"An HTTP firewall is enough for authorization."** The firewall handles malformed request structures, not permissions on business data.
- **"STATELESS automatically eliminates CSRF."** You must check whether the browser still sends ambient credentials to the endpoint.
- **"Servlet configuration works verbatim in WebFlux."** The two stacks have distinct filters, sessions, firewalls, CORS types, and test utilities.
- **"Status 403 means wrong role."** It could be CSRF, authorization, or another application policy; identify the rejecting layer.

## 13. Official Reference Documentation

The links below point to official Spring Security/Spring Framework documentation; check them against the version your application uses, as APIs and defaults may change.

- [Spring Security — CSRF in Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — CSRF in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — CORS in Servlet](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — CORS in WebFlux](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — Security HTTP response headers in Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Security HTTP response headers in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — HTTP firewall in Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — HTTP firewall in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet session management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security Test — MockMvc CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html)
- [Spring Security Test — WebTestClient CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)

**Expected outcome:** given an HTTP request, learners can clearly state the *threat*, the *boundary to protect*, the *corresponding Spring Security mechanism*, the *enforcement performed by the browser*, and the *test evidence* proving that the control works.
