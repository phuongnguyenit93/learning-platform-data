# Impact of Bypassing the Entire Security Chain

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection in Spring Security, covering CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions for both Servlet and Reactive stacks.  
> **Focus:** Understanding the consequences of letting a request **bypass the required security filters**, and distinguishing that choice from `permitAll` or targeted CSRF exemptions.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the differences between **bypassing the Spring Security filter chain**, **granting access with `permitAll`**, **exempting a single request from CSRF checks**, and **disabling CSRF inside a chain**.
2. Analyze the impact of chain bypassing on `CsrfFilter`, authentication, authorization, session/security context, logout, exception handling, Spring Security-integrated CORS, and security headers.
3. Understand the `DelegatingFilterProxy` → `FilterChainProxy` → `SecurityFilterChain` boundary in Servlet and `SecurityWebFilterChain` selection in WebFlux.
4. Identify what can **still** run outside a Spring Security chain—especially servlet/container filters, MVC CORS, proxy headers, application code, and firewalls applied before chain selection.
5. Safely configure public endpoints using `permitAll`, protect form POSTs with CSRF, and grant narrow exemptions only with an alternative authentication contract.
6. Write integration tests proving requests traverse the security chain and catching endpoints accidentally left unprotected.
7. Diagnose missing CSP/HSTS/security headers, tokenless POSTs succeeding, or unexpected security contexts.

## 2. How Does a Request Traverse Spring Security?

In a Servlet application using Spring Security, the servlet container invokes registered filters. `DelegatingFilterProxy` typically delegates to the `springSecurityFilterChain` bean, implemented by `FilterChainProxy`. `FilterChainProxy` selects **one** matching `SecurityFilterChain` for the request and executes that chain's list of security filters before forwarding to the rest of the application.

```mermaid
flowchart TD
    A["HTTP request"] --> B["Servlet container filters"]
    B --> C["DelegatingFilterProxy / FilterChainProxy"]
    C --> D["HttpFirewall and SecurityFilterChain selection"]
    D --> E{"Which path is chosen?"}
    E -- "Chain with filters" --> F["CSRF, authentication, authorization, headers, etc."]
    E -- "Empty chain or no matching chain" --> G["Security filters of the chain do not run"]
    F --> H["Other filters/controllers and response"]
    G --> H
```

Key points to remember:

- Each request is typically handled by the **first matching security filter chain**, rather than running all declared chains sequentially.
- `securityMatcher` is the condition that selects a chain. `requestMatchers` inside `authorizeHttpRequests` is an **authorization** check executed after the chain is selected.
- If a `web.ignoring()` configuration creates a path with an **empty security filter list**, Spring Security filters for CSRF, authorization, authentication, and headers do not run for that request.
- If no `SecurityFilterChain` matches at all, the request may proceed to the application **without any chain security filters**, even without calling `web.ignoring()`.
- "Bypassing the Spring Security chain" **does not mean bypassing the entire HTTP stack**. Independent container filters, reverse proxies, framework routing, or controller logic can still run.

### 2.1. Nuance Regarding the HTTP Firewall

Do not claim that `web.ignoring()` always disables `StrictHttpFirewall` completely. In Servlet, `HttpFirewall` is used by `FilterChainProxy` to inspect/wrap requests **before selecting the security filter chain**; a request marked as ignored can still go through this firewall check in typical setups.

What is definitely skipped are **the security filters inside the empty chain**. When diagnosing blocked path encodings, methods, or URLs, verify where the firewall is registered and check logs from the component raising the error. Conversely, security headers emitted by `HeaderWriterFilter` will not be added if that filter never runs.

## 3. Four Distinct Choices and Their Practical Effects

| Choice | Does Request Traverse Security Filters? | CSRF | Authorization | Spring Security Headers |
|---|---|---|---|---|
| `permitAll()` in a regular chain | **Yes** | Still governed by CSRF matcher | Allowed at authorization step | Still eligible to be written |
| `csrf.ignoringRequestMatchers(exactMatcher)` in Servlet | **Yes** | Skips token check only for exempted requests | Still enforced per rules | Still eligible to be written |
| `csrf.disable()` in a chain | **Yes**, except CSRF filter disabled | No CSRF in that chain | Still enforced per rules | Still eligible to be written |
| `web.ignoring()` in Servlet or route with no matching chain | **No security filters apply to that request** | CSRF filter does not run | Chain authorization filter does not run | No headers written by Spring Security filters |

This table describes layers **provided by the Spring Security filter chain**. If a web server, gateway, or standalone filter adds headers or CORS independently, those behaviors can persist.

### 3.1. `permitAll`: Public Access, Filters Retained

Example:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/assets/**", "/health").permitAll()
    .anyRequest().authenticated()
);
```

A `GET /assets/app.js` request still passes through the Spring Security filter chain. Authorization lets it proceed without login. Configured security headers still have the opportunity to be written, and CSRF can still check unsafe methods in that chain.

**`permitAll` is the standard choice for public endpoints that must keep the remaining protection layers.**

### 3.2. CSRF Exemption: Removing Only One Check

Example of a webhook receiving `POST /integrations/payments` with an independent signature:

```java
RequestMatcher signedWebhookPost = request ->
    "POST".equals(request.getMethod())
        && "/integrations/payments".equals(request.getServletPath());

http.csrf(csrf -> csrf
    .ignoringRequestMatchers(signedWebhookPost)
);
```

The request still passes through the filter chain and applies relevant authentication/authorization steps; only the CSRF token check is skipped for the exact **method + path**. The webhook handler/filter must still verify the signature, freshness, replay protection, idempotency, and business authorization.

### 3.3. Disabling CSRF on One Chain Is Not Bypassing the Chain

For example, a resource server accepting only header bearer tokens under `/api/m2m/**` can disable CSRF on **its dedicated chain** once proven free of cookie/session fallback. Remaining security filters such as JWT authentication, scope checks, and header writers still run.

By contrast, disabling CSRF on the **browser-session chain** because an SPA POST returned 403 strips CSRF defense from endpoints using browser-auto-sent credentials.

### 3.4. `web.ignoring()`: Dropping Security Filters for Matching Paths

In Servlet, a `WebSecurityCustomizer` bean can configure ignored requests:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;

@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring()
        .requestMatchers("/assets/**");
}
```

This is a **technical illustration**, not a recommended default. For requests matching `/assets/**`, Spring Security skips its standard protection filters. If a new route `POST /assets/admin/rebuild` accidentally appears under that prefix, it may also bypass authentication, authorization, and CSRF filters.

**Note:** Ignored request configurations usually take precedence by creating filterless chains. Verify behavior in your Spring Security version and real multi-chain setups; never assume an authorization rule in another chain will "rescue" a request matching an ignored chain.

## 4. Specific Consequences of Bypassing Security Filters

### 4.1. No `CsrfFilter` / `CsrfWebFilter` for That Request

A state-changing `POST` will not undergo Spring Security CSRF token validation if the request skips the CSRF filter. For example, if a browser holds a session cookie and sends `POST /public/profile/update`, and all of `/public/**` is ignored, the endpoint can accept tokenless requests.

The danger is that **the browser can still attach cookies automatically**, while Spring Security no longer validates request intent through the CSRF filter. If the controller uses a custom session mechanism or business logic trusts cookies, CSRF exposure remains.

For GET/HEAD/OPTIONS/TRACE, the default CSRF matcher already requires no token; never conclude GET is safe solely because no 403 occurs. If GET mutates state, refactor the API to an appropriate method.

### 4.2. No Chain-Level Web Authorization

Rules like `authenticated()`, `hasAuthority(...)`, `hasRole(...)`, and `denyAll()` in the security chain **no longer act as barriers** for ignored requests. A controller lacking its own authorization checks can be accessed without permission.

This **differs** from `permitAll`: `permitAll` still runs inside a chain and permits access only at that specific authorization rule.

**Never infer that a controller annotated with `@PreAuthorize` automatically makes every ignored request safe.** Method security is a separate mechanism that can still apply when enabled, yet it depends on a valid authentication context and does not replace all the bypassed HTTP defenses. In many setups, ignored requests lack the expected Spring Security principal altogether.

### 4.3. No Chain-Level Web Authentication or Security Context

Filters handling form login, HTTP Basic, bearer tokens, security context persistence, remember-me, session authentication, or auth error handling in the chain do not execute on ignored requests.

Visible consequences:

- `SecurityContextHolder` or `ReactiveSecurityContextHolder` does not hold the authentication expected by the application.
- Requests are not redirected to login or returned 401 by Spring Security's entry point because that entry point never runs.
- Custom controllers may unexpectedly receive anonymous requests or fail due to a missing principal.
- Login/logout endpoints handled **by Spring Security filters themselves** may stop working if bypassed; not every login/logout route has a backing controller.
- Session ID rotation, session concurrency control, or security context cleanup managed by security filters may not occur on that request.

**This does not mean the servlet container won't create an HTTP session.** Controllers, MVC frameworks, or components outside Spring Security can still use sessions independently.

### 4.4. No Security Headers Written by Spring Security

Spring Security can emit default or custom headers via `HeaderWriterFilter` (Servlet) or its WebFlux counterpart.

Examples include:

- `X-Content-Type-Options: nosniff` to mitigate MIME sniffing.
- `X-Frame-Options` when configured, aiding clickjacking protection.
- Cache-control headers configured by Spring Security for appropriate responses.
- `Strict-Transport-Security` (HSTS) on HTTPS responses when the corresponding policy applies.
- `Content-Security-Policy` (CSP) **when explicitly configured by the application**; CSP is not always enabled by default.

If a route is ignored, do not rely on Spring Security's header writer to protect that response. An HTML file or script served from `/assets/**` may receive different header policies than the rest of the site. CSP, HSTS, and headers from a **gateway/proxy** may still appear if configured outside Spring Security.

### 4.5. Interaction with CORS and the HTTP Firewall

- **CORS:** If CORS is handled inside the Spring Security chain, ignored paths may miss that configuration. If the app uses a standalone `CorsFilter`, MVC CORS mappings, or proxy CORS, layers outside the chain can still operate. Real behavior must be tested with preflight and cross-origin requests.
- **HTTP firewall:** `FilterChainProxy` can apply `StrictHttpFirewall` before selecting a chain, even an empty chain. Thus, never claim `web.ignoring()` necessarily disables the firewall. Inspect configuration code, filter registration, and responses when diagnosing.
- **HSTS/CSP and security headers:** Headers supplied by Spring Security filters are not guaranteed when filters are skipped. Proxy/container headers may still be present.
- **Sessions:** Container sessions and Spring Security session management are distinct scopes. Skipping security filters does not automatically clear existing session cookies in the browser.

### 4.6. Reduced Observability and Long-Term Behavior Drift

When requests are ignored, logging/tracing from security filters is not invoked. Operations teams may observe an endpoint that:

- Produces no expected 401/403/302.
- Lacks default security headers.
- Enforces no CSRF tokens.
- Never appears in authentication or authorization logs.

A broad pattern like `/assets/**`, `/public/**`, or `/**` also captures **future endpoints added later**. Creating a new route under that prefix can silently alter its protection level without the controller author realizing it.

## 5. Bad Example: Ignoring an Entire "Public" Group to Fix CSRF Errors

An application has:

- `GET /public/news`: read news without login.
- `GET /register`: show form.
- `POST /register`: create a new account.
- `POST /public/contact`: send contact email.
- `POST /orders`: logged-in user creates an order.

Proposed configuration:

```java
// ANTI-PATTERN: ignores an entire route group that may include state-changing POSTs.
@Bean
WebSecurityCustomizer insecureCustomizer() {
    return web -> web.ignoring()
        .requestMatchers("/public/**", "/register");
}
```

Potential outcomes:

| Request | When Ignored | Risk |
|---|---|---|
| `GET /public/news` | Skips Spring Security filters | Loses Spring Security headers; loses access control if route changes |
| `GET /register` | Skips Spring Security filters | Loses expected security headers/security context behavior |
| `POST /register` | Skips CSRF and auth filters | Drops CSRF validation on the registration form |
| `POST /public/contact` | Skips CSRF and auth filters | Vulnerable to cross-site/bulk submissions; no built-in rate limiting |
| `POST /orders` | Still hits another chain if present | May stay protected, yet does not "compensate" for ignored routes |

CSRF is not the only anti-spam/anti-bot layer, yet losing the CSRF filter is dangerous if endpoints operate under sessions/cookies. For public forms, unauthenticated visitors can still receive a CSRF token from the server and submit it via a hidden field or appropriate header.

## 6. Servlet: Granting Public Access via `permitAll`

In Spring MVC/Servlet apps, keep public endpoints inside the Spring Security chain and use authorization rules to grant access.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/news").permitAll()
                .requestMatchers(HttpMethod.GET, "/assets/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/register").permitAll()
                .requestMatchers(HttpMethod.POST, "/register").permitAll()
                .requestMatchers(HttpMethod.POST, "/public/contact").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults());

        // No web.ignoring() and no CSRF disable.
        return http.build();
    }
}
```

Analysis:

1. Anonymous `GET /public/news` and `GET /register` pass authorization; Spring Security filters stay active.
2. Anonymous `POST /register` and `POST /public/contact` are also **authorized**, yet still require a CSRF token under the default matcher.
3. `POST /orders` requires authentication and a CSRF token; additional business authorization must still be enforced.
4. Spring Security headers still have the chance to be written on public endpoints.
5. Static resources under `/assets/**` stay in the chain; HTTP methods other than GET follow configured authorization rules rather than being implicitly allowed.

For HTML views, Spring MVC exposes `CsrfToken` to forms and integrates with template engines to output hidden inputs. For SPAs, distribute and submit tokens via headers matching your `CsrfTokenRepository`/request handler. Never disable CSRF simply because token handling hasn't been wired up yet.

### 6.1. What If `web.ignoring()` Is Truly Required?

Very specialized systems may consider ignoring a **purely static, isolated resource group with zero authentication or session mechanisms**. Understand that ignored requests lose Spring Security's security filters.

If done, restrict the path narrowly to where the server strictly serves static files, separate it from business routing spaces, apply header policies at the gateway/container if needed, and add tests ensuring state-changing routes never fall under that prefix. In most modern apps, using `permitAll` for static assets is simpler because protection layers stay intact and easier to verify.

## 7. WebFlux: No Equivalent `WebSecurityCustomizer` DSL from Servlet

Spring WebFlux uses `SecurityWebFilterChain` with `ServerHttpSecurity`. Do not copy `WebSecurityCustomizer` or `web.ignoring()` from Servlet assuming identical APIs exist in WebFlux.

A Reactive request is evaluated against `SecurityWebFilterChain` matchers. If no chain matches the request (depending on chain configs and auto-configuration), Spring Security WebFilters will not process it. Thus, **missing a fallback chain** can also create unprotected gaps.

### 7.1. Safe Reactive Config for Public Endpoints

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain reactiveWebChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/assets/**").permitAll()
            .pathMatchers(HttpMethod.GET, "/public/news").permitAll()
            .pathMatchers(HttpMethod.GET, "/register").permitAll()
            .pathMatchers(HttpMethod.POST, "/register").permitAll()
            .anyExchange().authenticated())
        // Keep default CSRF in this chain.
        .build();
}
```

Result: public requests still traverse `CsrfWebFilter`, security context/authorization, and WebFlux HTTP headers. Anonymous `POST /register` requires a CSRF token unless exempted.

### 7.2. Mistake: Defining Only a Narrow Chain Without a Catch-All

Risk illustration:

```java
// ANTI-PATTERN: protects only /admin/**, with no other chain
// covering /api/** or /public/** in the real configuration.
@Bean
SecurityWebFilterChain adminOnly(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/admin/**"))
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .build();
}
```

If the system defines no other default chain, `POST /api/orders` is not handled by `adminOnly`. Neither `CsrfWebFilter` nor authorization rules from this chain protect that request.

When using multiple chains, configure matchers, `@Order`, and a **fallback chain** covering remaining paths, or use a single unified chain with `permitAll` and `authenticated` rules. Never assume Spring Boot automatically adds a fallback once custom security chains are defined; verify in real execution.

### 7.3. Example Fallback Chain in WebFlux

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
@Order(100)
SecurityWebFilterChain fallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers("/assets/**", "/public/**", "/register")
                .permitAll()
            .anyExchange().authenticated())
        .build();
}
```

This fallback example **replaces/completes** the multi-chain design from the previous section, rather than advising you to drop overlapping chains arbitrarily into an app. Whenever multiple `ServerHttpSecurity` beans exist, verify their actual interaction and integration-test every protected route.

## 8. Comparing No-Chain Paths vs. Chains with `permitAll`

```mermaid
flowchart LR
    A["GET /assets/site.js"] --> B{"Which SecurityFilterChain?"}
    B -- "Chain with permitAll" --> C["Runs security filters and writes headers"]
    B -- "Ignored / no matching chain" --> D["Skips chain filters"]
    C --> E["Serves public file"]
    D --> E
    F["POST /public/contact"] --> G{"Inside ignored zone?"}
    G -- "No: uses permitAll" --> H["CSRF can still require token"]
    G -- "Yes" --> I["No chain CsrfFilter"]
```

Even when the final HTTP status for a static asset is 200 in both cases, **the protection path before the response differs**. Checking only status 200 cannot prove a configuration is safe; inspect headers and evidence of security filter execution.

### 8.1. Security Headers: Avoid Wrong Assumptions About Defaults

Spring Security provides default writers for certain headers like `X-Content-Type-Options` and cache control, depending on version/configuration. Other policies like CSP must be explicitly configured; HSTS is normally emitted only on HTTPS responses. Therefore, verify **the headers you actually configured** in tests rather than assuming every response carries an identical set.

If a proxy already adds `X-Content-Type-Options`, an ignored request can still return that header. Seeing a header does not prove the Spring Security chain ran. Combine header checks with authentication/CSRF/authorization tests to verify the boundary.

## 9. Testing Servlet with MockMvc

Assume tests include `spring-security-test`, Spring Security filters are wired into `MockMvc`, and `POST /register` returns 201 on valid input. The tests below apply to the **`permitAll` setup in section 6**.

### 9.1. Public GET Is Accessible and Still Receives Spring Security Headers

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void publicPageIsAllowedAndStillGetsSecurityHeader() throws Exception {
    mockMvc.perform(get("/register"))
        .andExpect(status().isOk())
        .andExpect(header().string("X-Content-Type-Options", "nosniff"));
}
```

Expecting `nosniff` is appropriate when the app retains the default header writer/policy emitting it. If headers are customized, adjust expectations to match actual policy; the test should still verify meaningful evidence that security filters executed.

### 9.2. `permitAll` Does Not Remove CSRF From Public POSTs

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void anonymousRegistrationPostWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/register")
            .param("email", "student@example.test"))
        .andExpect(status().isForbidden());
}

@Test
void anonymousRegistrationPostWithValidCsrfCanProceed() throws Exception {
    mockMvc.perform(post("/register")
            .with(csrf())
            .param("email", "student@example.test"))
        .andExpect(status().isCreated());
}

@Test
void anonymousRegistrationPostWithInvalidCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/register")
            .with(csrf().useInvalidToken())
            .param("email", "student@example.test"))
        .andExpect(status().isForbidden());
}
```

These are all anonymous requests, yet only the one with a valid token is processed. If the form also enforces validation or CAPTCHAs, supply compliant test inputs so 201 genuinely proves the request cleared CSRF.

### 9.3. Detecting Unexpectedly Ignored Endpoints

Design a **security regression check** for public endpoints expected to reside inside the Spring Security chain:

- Assert the response includes configured security headers, such as `X-Content-Type-Options: nosniff`.
- Assert a public POST on that route without a token is still rejected by CSRF despite `permitAll` authorization.
- Compare against a valid-token request to separate CSRF 403s from authorization/controller 403s.
- Add negative tests for lookalike URLs under static prefixes—e.g., `POST /assets/admin/rebuild` **if such a route exists in the test fixture**; it must not escape protection due to path naming.

If an ignored-route test sees a missing header, verify whether a proxy or controller injects headers before drawing conclusions; likewise, a 403 could stem from another layer rather than proving Spring Security CSRF is active.

## 10. Testing WebFlux with WebTestClient

Assume tests wire `SecurityWebFilterChain` into `WebTestClient` and `POST /register` returns 201 on valid input.

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@Test
void reactivePublicPostWithoutCsrfIsRejected() {
    webTestClient.post().uri("/register")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .bodyValue("email=student%40example.test")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactivePublicPostWithCsrfCanProceed() {
    webTestClient.mutateWith(csrf())
        .post().uri("/register")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .bodyValue("email=student%40example.test")
        .exchange()
        .expectStatus().isCreated();
}
```

Add a public GET test verifying configured security headers. With multiple `SecurityWebFilterChain` beans, send requests across `/admin/**`, `/api/**`, and `/public/**` to verify no sensitive routes slip through due to a missing fallback chain.

### 10.1. What Tests Cannot Prove on Their Own

- A 200 status test on a static file **does not prove** security filters ran.
- A 403 test without a token **does not prove** CSRF caused the 403; authorization or a controller may have rejected it.
- If a test calls the controller directly instead of going through the filter chain, it **does not evaluate** Spring Security policy.
- A test checking header presence does not prove Spring Security added it if a gateway can inject headers.

Combine missing/invalid/valid CSRF token tests, header assertions, authentication/authorization tests, matcher verification, and logs/tracing.

## 11. Diagnosing Deployment Issues

### 11.1. "Public GET Works, but Security Headers Are Missing"

Check whether the route falls under `web.ignoring()` or a gap with no matching chain; check whether `HeaderWriterFilter`/header config runs and whether a proxy strips or rewrites headers. For CSP, verify CSP was explicitly configured, as `permitAll` does not enable CSP automatically.

### 11.2. "Tokenless Public POST Still Mutates Data"

Investigate immediately if the request can carry cookies/sessions:

1. Is the route ignored or failing to match any security chain?
2. Is CSRF disabled via `disable()` on the selected chain?
3. Does the CSRF matcher have an overly broad exemption (e.g., `/public/**`)?
4. Does the endpoint mutate state over GET?
5. Does the controller use a custom cookie/session authentication path outside Spring Security?

If the endpoint is a webhook or independent bearer-only API, omitting CSRF tokens may be justified, yet an appropriate auth contract is mandatory; `permitAll` or ignoring does not replace signatures/tokens.

### 11.3. "Endpoint Does Not Require Login Despite `authenticated()`"

Check whether the route matches an ignored matcher, falls outside all chains, or hits an earlier broader `permitAll` rule. Inspect chain selection logs and test with genuine anonymous requests, avoiding test helpers that inject principals and mask misconfigurations.

### 11.4. "CORS Preflight Succeeds on One Route but Fails on Another"

OPTIONS usually needs no CSRF token; preflight failures can happen when CORS is configured inside the Spring Security chain while an ignored route skips that CORS integration. Inspect standalone `CorsFilter`, MVC/WebFlux CORS config, origins/methods/headers, and proxies.

### 11.5. "Unusual URL Rejected by Firewall Despite `web.ignoring()`"

This can be expected behavior: `HttpFirewall` runs in `FilterChainProxy` prior to chain selection. Do not relax firewall rules or widen matchers to "fix" 400/403 responses before identifying which request was blocked and why.

### 11.6. "A New Endpoint Appears Under `/assets/**`"

If `/assets/**` is ignored, the new endpoint may lack authentication, authorization, and CSRF filters. Move business endpoints out of ignored zones, switch to `permitAll` for static assets or tighten matchers precisely, and add regression tests so sensitive routes cannot enter that scope.

## 12. Scenario Exercise

An application using Spring MVC and Spring Security declares:

```java
@Bean
WebSecurityCustomizer ignorePublic() {
    return web -> web.ignoring()
        .requestMatchers("/public/**", "/assets/**");
}
```

The system has:

| Endpoint | Behavior | Credentials |
|---|---|---|
| `GET /public/guide` | Read public content | None needed |
| `POST /public/contact` | Send email and save ticket | User may have a session cookie |
| `POST /public/subscribe` | Subscribe to notifications | May carry cookies |
| `GET /assets/logo.svg` | Serve static image | None needed |
| `POST /assets/rebuild` | Newly added admin task | Admin session cookie |
| `POST /orders` | Create an order | Session cookie |

**Question:** Which endpoints are affected? Propose configuration fixes and verification steps.

**Answer Analysis:**

1. `GET /public/guide` and `GET /assets/logo.svg` still serve content, yet lose guaranteed Spring Security headers. Switching to `permitAll` inside the chain is preferable.
2. `POST /public/contact` and `POST /public/subscribe` lose the CSRF filter if matched as ignored; even though public in authorization, they may still require CSRF under form/browser models. Move to `permitAll` inside the chain and keep CSRF; add rate limiting/abuse controls separately.
3. `POST /assets/rebuild` is critical: an admin action fell into the ignored zone, bypassing CSRF and authorization. Move the route out of `/assets/**`, require admin authority and CSRF, and add tests for anonymous/cookie requests missing tokens.
4. `POST /orders` may still be protected by another chain, yet its safety cannot be used to assume ignored routes are safe.
5. Audit HTTP firewall, CORS, and proxy headers; do not assume layers outside Spring Security are disabled merely because of an ignored matcher.
6. Test public GETs for configured headers, form POSTs with missing/invalid/valid tokens, admin POSTs without permissions or CSRF, and chain selection against actual URLs.

**Proposed fix:** Remove broad ignored matchers, use `authorizeHttpRequests` with `permitAll` for public/static GETs and public form POSTs, enforce `authenticated()/hasRole` for admin actions, and keep default CSRF. If a dedicated webhook exists, exempt CSRF only for its exact method/path after implementing signature and replay verification.

## 13. Code Review Checklist

- [ ] Request paths through `FilterChainProxy`/`SecurityWebFilterChain` are clearly mapped.
- [ ] `permitAll`, CSRF exemptions, `csrf.disable()`, and ignored/unmatched chains are properly distinguished.
- [ ] `web.ignoring()` is not used merely to let unauthenticated visitors read public content.
- [ ] Broad ignored wildcards like `/public/**` are not used where POST/PATCH/DELETE endpoints may exist.
- [ ] CSRF protection is verified for browser forms, login, logout, and session/cookie APIs.
- [ ] Spring Security headers remain applied where designed; CSP is expected only when explicitly configured.
- [ ] Impact on authentication, authorization, security context, session/logout, and exception handling is reviewed.
- [ ] It is not assumed that the HTTP firewall or external container/proxy filters are bypassed.
- [ ] CORS is tested on both chain-handled and ignored routes, especially OPTIONS preflights.
- [ ] For WebFlux, `securityMatcher` scope, `@Order`, and fallback chains are verified when multiple chains exist.
- [ ] Integration tests run through the real security filter chain, covering missing/invalid/valid tokens and auth/authz.
- [ ] Tests ensure new URLs or lookalike routes cannot slip into ignored zones.
- [ ] 401/403/302s, missing headers, and firewall errors are diagnosed from actual filters rather than guessed by status code.
- [ ] Every exemption is documented with rationale, owner, and re-evaluation triggers when routes change.

**Remember:** **`permitAll` grants access while keeping Spring Security filters active; bypassing the entire chain strips away the protections those filters provide.** When exposing public endpoints, prefer `permitAll`. When waiving CSRF for a webhook or bearer-only API, scope CSRF/chains narrowly to the verified authentication contract—never open a broad ignored zone over routes that can change state.
