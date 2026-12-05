# Designing Policies Per User Journey Instead of Copying a Single Global Configuration

## Objectives and Context

When a single Spring Security application simultaneously serves session-authenticated web pages, Bearer-token APIs, identity provider callbacks, and partner webhooks, applying the exact same HTTP configuration across every URL tends to trigger two opposite failures: valid journeys break, and sensitive journeys become overly permissive.

For instance, **CSRF protection must remain enabled** for state-changing operations authenticated with browser session cookies; yet an API accepting **only** Bearer tokens via the `Authorization` header without cookie authentication typically does not need the same CSRF mechanism as a session-based app. Similarly, CORS may be required for an API called by a cross-origin frontend, without opening CORS for admin screens, internal endpoints, or webhooks. CSP for end-user UIs and `frame-ancestors` for partner-embedded content also carry distinct requirements.

This lesson belongs to the **Application Integration** topic of `SPRING_SECURITY_HTTP_PROTECTION`: designing HTTP and browser defense layers (CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions) per business journey, implementing them in Spring Security Servlet and Reactive, and testing security boundaries rather than copying one `SecurityFilterChain` or `SecurityWebFilterChain` across every path.

After completing this lesson, readers will be able to:

- Map user journeys by **caller, authentication mechanism, browser-auto-attached credentials, state-changing operations, and origin**.
- Make reasoned decisions on where CSRF, CORS, session policies, and browser headers belong, while identifying exceptions needing dedicated controls.
- Structure ordered filter chains with narrow URL scopes and deny-by-default rules.
- Test both permitted flows and denied boundary cases on Servlet/`MockMvc` and Reactive/`WebTestClient`.

## 1. A User Journey Is the Unit of Policy Design

A *journey* is the end-to-end request sequence completing a task—for example: open login page -> submit form -> receive session cookie -> update shipping address -> log out. A single URL does not capture risk unless you know whether the browser automatically attaches credentials, who is authorized to call it, and which sensitive data is touched.

Consider a commerce application with the following access groups:

| Journey & Example URL | Primary Trust Mechanism | CSRF | CORS & Browser Rules | Additional Defenses |
|---|---|---|---|---|
| Web login & checkout `/app/**` | Session cookie, form login | Enabled for `POST`/`PUT`/`PATCH`/`DELETE` and state-changing methods | Typically same-origin; no external CORS needed | Secure cookies, fixation protection, CSP, clickjacking defense, proper caching |
| SPA frontend calling BFF `/bff/**` | BFF-issued session cookie | Enabled; SPA must send token via chosen mechanism | Allow verified frontend origin only if cross-origin | `SameSite`, `Secure`, credential scoping, never leak CSRF tokens to arbitrary origins |
| Resource API `/api/**` | Bearer token in `Authorization` header only | May disable **in the API chain** after confirming cookies/sessions are not accepted | Allow specific origin if browser frontend calls it | JWT validation, scope-based authz, stateless handling, endpoint scoping |
| Payment webhooks `/webhooks/payments/**` | HMAC/digital signature from partner | Not applicable when browser-auto-sent credentials are unused | Generally no CORS needed | Verify signature over raw body, timestamp, anti-replay, idempotency |
| OAuth2/OIDC login callback `/login/oauth2/code/**` | Login flow with `state` and, where applicable, `nonce` | Evaluate per protocol; never drop `state` to fix CSRF errors | Do not treat CORS as callback protection | Exact redirect URI, compatible cookies/session, no missed matchers |
| Partner-embedded content `/embed/**` | Dedicated token or capability for embedded views | Still required if cookie-authenticated and state-changing | Depends on how embedded view calls APIs | Partner-scoped CSP `frame-ancestors`; evaluate `X-Frame-Options` |
| Operations `/actuator/**` | Internal network, dedicated roles | Depends on authentication method and HTTP methods | Never open broadly | Minimize exposed endpoints/roles, firewall/gateway, security monitoring |

This table is a **decision matrix**, not a list of default permitted URLs. Path names are illustrative; every application must map its real endpoints. If the same endpoint accepts **both** cookies and Bearer tokens, you cannot conclude "this is an API so disable CSRF." Determine which credential paths are genuinely accepted before selecting the policy.

### Five Questions Before Configuring

1. **Who issues the request?** Browser top-level navigation, frontend JavaScript, mobile client, partner backend, or operations tooling?
2. **Where do credentials come from?** Browser-auto-attached cookies, HTTP Basic, client-supplied Bearer tokens, or an independent cryptographic signature? Could any fallback path accidentally accept cookies?
3. **What effect does the request have?** Read data, change password, capture payment, mutate session state, or trigger sensitive actions? `GET` must remain free of state-mutating side effects.
4. **What are the browser boundaries?** Which origins call via JS, may documents be framed in an iframe, what assets does CSP permit, and does the frontend run cross-site?
5. **What is the rejection behavior?** How are unmapped routes, foreign origins, missing tokens, bad CSRF tokens, and abnormally encoded/normalized URLs handled?

Record the answers as a **per-journey security contract**: paths and methods, accepted credential types, CSRF/CORS rules, authorization, session behavior, headers, and test cases. This contract helps reviewers immediately catch changes that accidentally widen privileges across journeys.

## 2. Why Copying a Single Global Configuration Usually Fails

### 2.1. Copying `csrf().disable()` from APIs to Cookie-Backed Web Routes

`/app/orders` uses a session cookie. A logged-in user can be lured to a malicious site that auto-submits a `POST` to the application. The browser may attach cookies depending on `SameSite`, context, and browser policy. If the server checks only the session without verifying a CSRF token, the action can execute under the user's authority.

**Rule:** always keep CSRF enabled for state-changing operations authenticated by browser-auto-sent credentials. `SameSite` is defense-in-depth, not a universal substitute for CSRF tokens. A Bearer API can safely disable CSRF only when the server **genuinely refuses** browser-attached cookies, sessions, or Basic credentials on that API.

### 2.2. Copying Wildcard CORS `*` Everywhere

CORS controls **which origin's JavaScript may read a response** inside the browser; it never replaces authentication, authorization, CSRF, webhook signatures, or server-to-server protection. Disallowed origins may be blocked from reading responses in the browser, yet certain requests can still reach the backend—so sensitive actions always require server-side enforcement.

Combining `allowedOrigins("*")` with credentials is invalid under the CORS specification. Cross-origin cookie flows require explicit allowed origins, `allowCredentials(true)` only when needed, and full CSRF protection. Never use CORS to "fix" API `401`/`403` errors by opening access to all origins.

### 2.3. Copying Strict CSP and Anti-Framing Rules Onto Embedded Content

`frame-ancestors 'none'` fits admin screens and checkout flows that must never be framed. Yet if a widget belongs inside a partner portal, only `/embed/**` needs `frame-ancestors https://partner.example` for the approved origin. In that route, `X-Frame-Options: DENY` or `SAMEORIGIN` may conflict across browsers/handlers; verify the actual emitted headers against target browsers rather than loosening protection app-wide.

### 2.4. Copying `STATELESS` Session Policy Everywhere

`SessionCreationPolicy.STATELESS` instructs Spring Security not to create or consult an `HttpSession` for `SecurityContext` storage in that chain. It **neither makes a cookie-accepting endpoint CSRF-safe** nor clears cookies issued elsewhere. Conversely, forcing form-login routes into `STATELESS` breaks session-backed login context unless replaced by another design.

## 3. Designing Servlet Policies Around Real Traffic Paths

Spring Security Servlet routes requests through `FilterChainProxy` across ordered `SecurityFilterChain` beans. Given multiple chains, **the first chain whose `securityMatcher` matches the request wins**. `requestMatchers` inside `authorizeHttpRequests` only perform authorization **after the chain is selected**—they never jump a request to a different chain.

The example below separates web `/app/**`, API `/api/**`, and a catch-all fallback for unmapped URLs. It illustrates Spring Security Servlet with OAuth2 Resource Server; real applications supply a `JwtDecoder` or valid `issuer-uri` configuration for JWT verification.

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
class JourneySecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .cors(Customizer.withDefaults())
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain app(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/app/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/app/login", "/app/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(form -> form
                .loginPage("/app/login")
                .loginProcessingUrl("/app/login")
                .permitAll())
            .logout(logout -> logout
                .logoutUrl("/app/logout")
                .logoutSuccessUrl("/app/login?logout"))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "style-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")));
        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth.anyRequest().denyAll());
        return http.build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://portal.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(false);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

**Design rationale:**

- The API chain matches only `/api/**`, authenticates with Bearer JWTs, and stays stateless. Disabling CSRF is **valid only under the invariant** that `/api/**` has zero cookie/session auth paths; revise it immediately if session auth is ever added.
- `cors(Customizer.withDefaults())` reads the `CorsConfigurationSource` registered for `/api/**`. Preflight `OPTIONS` requests must pass through `CorsFilter` before authentication; merely calling `permitAll()` on `OPTIONS` without valid CORS headers still causes browser blocks.
- The web chain retains CSRF. Login paths align cleanly at `/app/login` (`GET` and `POST`), with logout at `/app/logout`, assuming the app serves a view for `GET /app/login`. Overriding default `/login` is vital here because `/login` falls **outside** the `/app/**`-scoped chain.
- Web CSP permits scripts and styles only from `'self'` without `unsafe-inline`. If real templates require inline code, adopt nonces/hashes or refactor asset delivery and test before enforcing.
- The fallback chain denies unmapped paths. Any legitimate `/actuator/health`, `/error`, OAuth callbacks, or static paths outside `/app/**` must get explicit intentional chains/rules—never remove the fallback just to make a new endpoint "work."

Note: this example covers only those three route groups. Cookie-backed BFFs, signed webhooks, and OAuth callbacks need dedicated chains or rules matching **each journey's contract**. Whenever adding a chain, verify `@Order` values and matcher specificity: an early `/**` matcher swallows every chain behind it.

### 3.1. Forms, CSRF Tokens, and Web Sessions

HTML forms posting to `/app/login`, `/app/orders`, or `/app/logout` must include the server-rendered CSRF token—for example, a hidden field populated from the request's `CsrfToken`. Never hardcode tokens in templates. With Thymeleaf + Spring Security integration, reference `_csrf.parameterName` and `_csrf.token` or rely on supported automatic form integration.

```html
<form method="post" action="/app/orders">
  <!-- name and value rendered dynamically from the request CsrfToken -->
  <input type="hidden" name="_csrf" value="SERVER_RENDERED_TOKEN">
  <button type="submit">Confirm order</button>
</form>
```

After login or logout, CSRF tokens may rotate or clear depending on your Spring Security session/CSRF configuration. SPAs and BFFs need a workflow to **re-fetch the fresh token** across auth transitions rather than caching an old token in memory indefinitely. JavaScript clients can obtain tokens from an appropriately protected same-origin endpoint or via Spring Security's token repository/handler and attach them as headers on state-changing calls.

Session cookies require `Secure` over HTTPS, `HttpOnly` for session identifiers, flow-appropriate `SameSite`, and controlled lifetimes. Keep session fixation protection active on authentication and configure trusted proxy forwarding so Spring observes HTTPS accurately. `SameSite=None` generally requires `Secure` and remains subject to browser third-party cookie restrictions—test real login and embed flows rather than assuming cookies always travel.

### 3.2. The SPA + BFF Pattern

When an SPA calls a cookie-authenticated BFF at `/bff/orders`, requests look like a REST API on the surface, yet the browser attaches authentication cookies automatically. Therefore **CSRF must remain active** even for JSON responses. If the SPA and BFF occupy distinct origins, configure narrow CORS origin allowlists, set `allowCredentials(true)` if cross-origin cookies are needed, and send the CSRF token in a backend-verified header. CORS and CSRF address two separate layers.

By contrast, the JWT API above reads `Authorization: Bearer ...`; browsers do not auto-attach Bearer headers on cross-site malicious submissions. While that separates CSRF policy, the API must still enforce authorization, scope limits, issuer/audience validation, and frontend XSS defenses so tokens are never stolen.

## 4. Applying the Same Principles to Spring Security Reactive

WebFlux uses `SecurityWebFilterChain` and `ServerHttpSecurity`; chain selection still follows matchers and order, yet configuration DSLs, filters, and test utilities **differ from Servlet**. Never copy Servlet `HttpSecurity` or Servlet `CorsConfigurationSource` classes into Reactive configs.

The snippet below configures a JWT-only WebFlux API service. If the same service also serves cookie-backed web pages or a BFF, add dedicated journey chains with CSRF and login routes ordered ahead of the fallback.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
@EnableWebFluxSecurity
class ReactiveJourneySecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain api(ServerHttpSecurity http) {
        return http
            .securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth -> auth.anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(99)
    SecurityWebFilterChain fallback(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth.anyExchange().denyAll())
            .build();
    }
}
```

For cross-origin frontends, configure WebFlux CORS using classes from `org.springframework.web.cors.reactive` with exact origins, methods, and headers, and test preflights. Never accidentally import Servlet's `org.springframework.web.cors.UrlBasedCorsConfigurationSource` in a Reactive application. If an API uses auth cookies or `WebSession`, restore matching CSRF protection.

For React/Angular/Vue frontends paired with a WebFlux BFF, a `/bff/**` chain should retain `csrf(Customizer.withDefaults())`; clients retrieve tokens via the appropriate deferred CSRF mechanism and include them on state-changing requests. Keep login/logout handlers, token endpoints, and callbacks within the proper matchers.

## 5. Headers and HTTP Firewall: Global Baseline with Controlled Exceptions

Not every property needs duplicating across every chain. Certain baselines belong across **every entry point**, while per-journey differences must be explicitly justified.

| Mechanism | Deployment Principle | When Exceptions Are Needed |
|---|---|---|
| HTTPS and HSTS | Enforce HTTPS at ingress/gateway; emit `Strict-Transport-Security` over HTTPS | Enable `includeSubDomains` only after confirming every subdomain supports HTTPS; browsers ignore HSTS over HTTP |
| CSP | Restrict `default-src`, `script-src`, `object-src`, `base-uri` on HTML | Login pages, embedded widgets, or CDN-backed SPAs need route-specific policies—not blanket wildcards |
| Clickjacking defense | Protect sensitive pages with `frame-ancestors` and matching headers | Allow partner origins strictly on intended embed routes; resolve `X-Frame-Options` conflicts |
| `Cache-Control` | Prevent shared caching of logins, token responses, and sensitive data | Fingerprinted assets can cache long-term; public APIs need explicit cache contracts |
| Session/cookie | Fixation protection, timeouts, `Secure`, `HttpOnly`, `SameSite` | Bearer APIs remain sessionless; BFF cookies need CSRF and cross-site testing |
| HTTP firewall | Reject malformed URLs, unused HTTP methods, and ambiguous paths | `StrictHttpFirewall` and path normalization act globally at filter/proxy level—never carve casual per-chain bypasses without impact analysis |
| Reverse proxy | Trust forwarded headers only from managed internal proxies/ingress | Multi-hop TLS termination requires verifying true origin and scheme |

Watch out especially for **path normalization mismatches**: chain-selection matchers, authorization matchers, and ingress routers may canonicalize paths differently. Test extra slashes, semicolons, encoded segments, and unexpected methods at both gateway and app—never weaken `StrictHttpFirewall` merely to dodge a routing issue.

Every exception must record an owner, rationale, exact URI/method/origin scope, negative test coverage, and review date. For example, "partner may embed `/embed/receipt/**` only" is concrete and safe, whereas "disable frame protection because a partner wants an iframe" is dangerous.

## 6. Testing with a Journey Matrix

Verifying `200` on happy paths is not enough—you must prove **boundary-crossing requests fail closed**. Use Spring Security Test with `MockMvc` for Servlet and `WebTestClient` with `spring-security-test` for WebFlux. Always wire real controllers/routes in integration tests so security blocks stay distinct from missing-handler `404`s.

| Test Case | Expected Result |
|---|---|
| `POST /app/orders` with valid session but missing/wrong CSRF token | `403`; business logic never runs |
| `POST /app/orders` with valid session and valid CSRF token | Passes CSRF layer, then enters authorization/handler |
| `POST /api/orders` with valid JWT and no CSRF token | Passes CSRF layer; scope/role still checked |
| `POST /api/orders` carrying only `/app/**` session cookie (no Bearer token) | Never treated as API-authenticated |
| `OPTIONS` preflight from allowed origin to `/api/**` | CORS returns approved origin/method/header ahead of Bearer auth |
| Preflight from disallowed origin | Denied CORS headers |
| `GET /app/login` and `POST /app/login` | Login page reachable; `POST` handled by login filter and CSRF-checked |
| Request matching no defined journey chain | Denied by fallback chain |
| HTTPS response on sensitive page | Emits HSTS, CSP/framing defense, and cache policy per contract |
| Logout/login or session refresh | CSRF tokens and sessions rotate/clear as designed; clients re-fetch |
| Webhook with invalid signature or replay | Rejected prior to business execution |

Illustrative Servlet test snippet (assuming handlers exist for `/app/orders` and `/api/orders`; adjust final `status()` assertions to match controller return codes):

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Missing CSRF token: cookie-backed web route must reject.
mockMvc.perform(post("/app/orders").with(user("alice")))
       .andExpect(status().isForbidden());

// Valid CSRF token: clears CSRF layer; proceeds to authz/controller.
mockMvc.perform(post("/app/orders").with(user("alice")).with(csrf()));

// JWT API does not use CSRF tokens. Verify handler outcome next.
mockMvc.perform(post("/api/orders").with(jwt()));
```

In WebFlux, use `WebTestClient` with `SecurityMockServerConfigurers.mockJwt()` for Bearer auth and `SecurityMockServerConfigurers.csrf()` for CSRF-protected journeys rather than blindly porting `MockMvc` post-processors. For CORS, send `Origin` and `Access-Control-Request-Method` on `OPTIONS`; for HSTS, issue HTTPS-schemed requests to verify emission.

### Common Implementation Mistakes and Diagnostics

| Symptom | Where to Inspect First |
|---|---|
| Login page renders, but login `POST` hits 404/405 | Do `loginProcessingUrl` and `securityMatcher` align across GET controller and POST filter? |
| SPA gets `403` immediately after login | Did the SPA refresh its CSRF token after auth transition, with matching header name and valid session cookie? |
| CORS preflight returns 401/403 | Does the matching chain apply CORS ahead of auth, and are origin/method/header allowlisted? |
| "JWT-only" API accepts cookie login | Did an earlier chain match, or is session/form/Basic/custom auth active on the API chain? |
| Embedded page blocked by browser | Check CSP `frame-ancestors`, `X-Frame-Options`, redirect responses, and parent origin |
| HSTS absent over HTTP | Check HTTPS request scheme, TLS termination, and forwarded headers; HSTS applies to HTTPS only |
| New endpoint returns `403` | Did the route miss all matchers and hit fallback `denyAll`? Design its journey before widening rules |

## 7. Policy Change Workflow When Integrating New Features

Suppose the product team wants a partner portal to embed a checkout widget in an iframe and call APIs. Follow this sequence:

1. **Map the request flow:** partner page -> `/embed/checkout/**` iframe -> BFF/API -> redirect/callback. Document parent origin, iframe origin, credentials, cookies, and mutating methods.
2. **Select auth and CSRF:** if the iframe submits cookie-authenticated POSTs, retain CSRF and test real browser cross-site cookie rules; if using scoped tokens, define storage, TTL, audience, and replay prevention.
3. **Scope framing and CORS independently:** allow only approved partner origins in `frame-ancestors` on the iframe page; open API CORS strictly to origins calling via JS. Those origin sets need not match.
4. **Configure a dedicated chain:** narrow matchers and tailored auth/CSRF/session/headers that leave `/app/**` and `/api/**` defaults untouched.
5. **Test both allow and deny cases:** approved vs. unknown origins, valid vs. expired tokens, missing sessions, preflights, tampered `state` callbacks, and clickjacking on out-of-scope URLs.
6. **Monitor during rollout:** log authn/authz decisions, CSRF/CORS failures, and CSP violation reports while redacting tokens, cookies, signatures, and sensitive payloads.

When upgrading Spring Security versions, re-verify DSL behavior, deferred/async CSRF token handling, CORS integration, matchers, and header defaults on the target version. Never assume protection works simply because the application boots—boundary tests prove permitted and forbidden journeys remain cleanly separated.

## Conclusion

Sound HTTP protection starts from the **user journey and credential model**, then selects matching Spring Security configuration. Each chain deserves explicit boundaries, defenses tailored to how browsers or clients call those endpoints, documented exceptions, and negative tests. Done this way, adding APIs, SPA/BFF flows, webhooks, callbacks, or embedded widgets never quietly erodes CSRF, CORS, CSP, HSTS, firewall, or session protections on existing journeys.
