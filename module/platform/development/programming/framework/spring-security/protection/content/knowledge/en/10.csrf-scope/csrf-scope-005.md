# Bearer-Token APIs Coexisting with Session-Cookie Areas

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection in Spring Security across both Servlet and Reactive stacks.  
> **Focus:** CSRF boundaries when an application serves both header-based bearer-token APIs and session-cookie web interfaces, especially when both live under `/api/**`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish credentials **automatically sent by the browser** from credentials **explicitly placed in the request by the client**, and tie that directly to CSRF risk.
2. Explain why a bearer token in `Authorization` may not need a CSRF token on a bearer-only API, whereas a JWT stored in a cookie still carries CSRF risk.
3. Spot APIs mixing sessions and bearer tokens, authentication fallback paths, overly broad matchers, and misordered security chains.
4. Configure split `SecurityFilterChain` beans in Spring MVC/Servlet and `SecurityWebFilterChain` beans in Spring WebFlux/Reactive.
5. Verify the boundary with tests sending valid session cookies without a bearer token, invalid bearer tokens with a valid cookie, and browser requests with missing/invalid/valid CSRF tokens.
6. Diagnose 401/403/302 responses when CSRF, CORS, sessions, scopes, security headers, and the HTTP firewall all affect requests.

This lesson focuses on **authentication paths and CSRF protection scope**. Spring Security's default rule when CSRF is enabled is to require a token for HTTP methods other than `GET`, `HEAD`, `OPTIONS`, and `TRACE`. That is an HTTP-method rule; it does not automatically detect whether a JWT lives in a cookie or a header.

## 2. Threat Model: How Do Bearer Headers and Cookies Differ?

**CSRF (Cross-Site Request Forgery)** occurs when an attacker-controlled website causes a victim's browser to send a request carrying credentials automatically attached by the browser to the target application, thereby triggering an action the user did not intentionally request.

A request carrying `JSESSIONID` or a JWT cookie can be automatically attached by the browser under current cookie rules. The attacker does not need to know the cookie value and usually does not need to read the response. Consequently, any state-changing endpoint that **accepts cookies for authentication** must have appropriate CSRF defenses.

For a bearer-only API, an access token is typically **explicitly attached** by a mobile/CLI client or legitimate application JavaScript in the `Authorization: Bearer ...` header. A standard cross-site HTML form cannot fabricate a user's valid access token in that header. Thus, an API may not need a CSRF token **when the server accepts only the bearer header and has no ambient authentication branch**.

| Model | Actual Credentials | Who Attaches Credentials? | CSRF for State-Changing Requests |
|---|---|---|---|
| HTML form + Spring session | `JSESSIONID` or equivalent session cookie | Browser auto-sends | **Requires CSRF** |
| SPA/BFF with session cookie | `SESSION`/`JSESSIONID` | Browser auto-sends | **Requires CSRF** |
| Sessionless API with JWT in a cookie | Cookie containing JWT | Browser auto-sends | **Still has CSRF risk** |
| SPA where JS explicitly sets access token header | `Authorization: Bearer` | Application JS explicitly sets header | May not need CSRF if endpoint is truly bearer-only |
| Native mobile or CLI | `Authorization: Bearer` | Client explicitly sets header | Browser-style CSRF generally does not apply |
| HTTP Basic cached and resent by browser | `Authorization: Basic` | Browser may auto-send | Has CSRF risk |
| Server-to-server webhook | Body signature, mTLS, or machine credentials | Partner server | Can be exempted under dedicated auth contract |

Avoid two flawed conclusions:

- **JWT does not automatically mean CSRF-exempt.** Where the JWT is stored and how it is sent are what matter. `HttpOnly` prevents JS from reading a cookie directly, but does not stop the browser from attaching the cookie automatically.
- **No CSRF risk does not mean safe in all respects.** Bearer tokens can still be stolen via XSS, insecure storage, logs, CORS misconfigurations, or lax issuer/audience/scope checks. Those threats must be addressed separately.

### 2.1. Two Requests Creating the Same Order Under Different Contracts

Browser logged in with a session:

```http
POST /api/web/orders HTTP/1.1
Host: shop.example
Cookie: JSESSIONID=<session-value>
Content-Type: application/json
X-CSRF-TOKEN: <csrf-value>

{"productId":42,"quantity":1}
```

Mobile app calling with a bearer token:

```http
POST /api/m2m/orders HTTP/1.1
Host: shop.example
Authorization: Bearer <access-token>
Content-Type: application/json

{"productId":42,"quantity":1}
```

Both may invoke the same `OrderService` behind their controllers. However, the first HTTP path requires a CSRF token because the browser sends the cookie automatically; the second requires a valid JWT and exact scope with no cookie fallback.

## 3. Risks When Two Auth Styles Share a URL Space

Suppose an application exposes:

| Method and Route | Client | Auth Accepted by Server |
|---|---|---|
| `POST /api/orders` | Browser SPA | Session cookie |
| `PATCH /api/account/email` | Browser SPA | JWT in cookie |
| `POST /api/mobile/orders` | Android/iOS | Bearer header |
| `GET /api/catalog` | Any client | Public/read-only |
| `POST /api/token/refresh` | Browser | Refresh token in cookie |

Because the native mobile app does not use CSRF tokens, a developer might write:

```java
// Dangerous: /api/** still contains browser cookie-authenticated endpoints.
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/api/**"));
```

Now both `POST /api/orders` and `PATCH /api/account/email` lose CSRF protection even though the browser still attaches cookies automatically. Sharing the `/api` prefix, returning JSON, or using HTTPS is not sufficient grounds to waive protection.

Another equally inappropriate shortcut is disabling CSRF across the entire mixed chain:

```java
// Do not use on a chain still authenticating via cookies/browser sessions.
http.csrf(csrf -> csrf.disable());
```

**Practical takeaway:** The unit of inventory must be **method + route + business effect + client + every way the server can authenticate the request**, not the folder prefix.

### 3.1. A Single Endpoint Accepting Both Bearer and Session

A harder case is when `POST /api/orders` accepts:

- a browser session cookie; or
- a mobile bearer token in the header.

Exempting all of `POST /api/orders` from CSRF to support mobile also strips protection from the cookie path. Checking merely that the `Authorization` header "is present" is also insufficient:

```java
// ANTI-PATTERN: header presence does not prove a valid JWT
// or exclude the session-cookie authentication path.
RequestMatcher hasAuthorization = request ->
    request.getHeader("Authorization") != null;

http.csrf(csrf -> csrf
    .ignoringRequestMatchers(hasAuthorization));
```

A client can send an arbitrary header value. If a custom auth filter tries bearer auth, fails, and falls back to the session cookie, a request with a bogus header still executes via the session **without CSRF validation**. Split endpoints/chains by authentication contract, or build stricter verification backed by thorough negative tests.

## 4. Choosing an Architecture: Separating Bearer-Only and Browser-Session Paths

An architecture with clear boundaries:

| Branch | Example Routes | Protection Approach |
|---|---|---|
| Session-based web | `/api/web/**` | Session cookie, CSRF for state-changing operations |
| Bearer-based native/M2M | `/api/m2m/**` | Bearer token in header, resource server, scopes/roles, no cookie fallback |
| Machine-to-machine callbacks | `POST /integrations/payments` | Valid signature/mTLS, anti-replay, very narrow CSRF exemption |
| Public/read-only | `GET /api/public/**` | Read-only; restrict access if sensitive data is present |

```mermaid
flowchart TB
    B["Browser / SPA"] --> W["/api/web/**"]
    W --> S["Session cookie + CSRF token + authorization"]
    M["Mobile / CLI"] --> R["/api/m2m/**"]
    R --> J["Bearer JWT + scope + authorization"]
    S --> F["Shared business service"]
    J --> F
    X["Malicious page"] --> C{"Can it auto-send valid credentials?"}
    C -->|"Cookie if browser allows"| S
    C -->|"Cannot forge valid bearer"| J
```

As illustrated: browser cookies can be attached automatically under cookie policies, whereas a legitimate client's bearer header requires a token the attacker does not inherently possess. SameSite and CORS settings influence behavior, yet they do not remove the need to evaluate CSRF on the browser branch.

Separating URLs simplifies chain selection and code review. You can also split hosts/domains if desired, though **different hostnames alone do not guarantee bearer-only behavior** if the backend still accepts cookies or cookie-stored tokens.

### 4.1. Bearer-Only Design Rules

Before exempting CSRF, verify these conditions:

1. This route/chain authenticates **only** via bearer headers or independent machine-to-machine credentials.
2. Form login, sessions, remember-me, browser Basic credentials, and resolvers reading JWTs from cookies are disabled in this chain.
3. Missing or invalid bearer tokens are **rejected even when a valid browser cookie is present**.
4. JWTs are validated for signature, issuer, audience, expiration, and scopes/authorities per application requirements.
5. Authentication/authorization is independent of CSRF; disabling CSRF does not mean `permitAll`.
6. Route/chain policy is tested with lookalike URLs, other HTTP methods, and paths behind proxies/context paths.

### 4.2. If URLs Cannot Be Separated

If you must keep a single route accepting both session cookies and bearer tokens, the lower-risk option is to **keep CSRF enabled for all state-changing requests on that route**, and adjust the client contract or redesign the API. In special architectures, you can implement conditional exemptions only once **authenticated strictly as bearer-only** with guaranteed zero cookie fallback; this requires deep mastery of filter/matcher ordering and rigorous testing.

Never base CSRF exemptions on:

- Unverified presence of the string `Bearer` in a header.
- A self-declared `X-Client-Type: mobile` header.
- Path names like `/api`, `/rest`, `/v1`.
- `SessionCreationPolicy.STATELESS` **alone**.
- The fact that the server returns JSON or enables CORS.

## 5. Servlet: Two Scoped `SecurityFilterChain` Beans

In Spring MVC/Servlet, a `SecurityFilterChain` is selected by `securityMatcher` and chain order. `requestMatchers` inside `authorizeHttpRequests` determines only **authorization** within the already-selected chain.

The example below uses the Spring Security 6.x DSL with two chains:

- Priority chain `/api/m2m/**`: JWT bearer, stateless security context, and CSRF disabled **only on that chain**.
- Remaining chain: form login/session, **retaining default CSRF**.

### 5.1. Sample Servlet Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/m2m/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.POST, "/api/m2m/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults());

        // Do not disable CSRF: browser chain keeps defaults.
        return http.build();
    }
}
```

**How to read this configuration:**

- `securityMatcher("/api/m2m/**")` selects the mobile/M2M chain before the broader browser chain is evaluated.
- `SessionCreationPolicy.STATELESS` stops Spring Security from creating/using a session for `SecurityContext` in that chain; it **does not guarantee** other custom filters won't read cookies. Audit every authentication path.
- `oauth2ResourceServer(...jwt...)` requires real JWT decoder/trust configuration, such as matching issuer/JWK settings.
- `hasAuthority("SCOPE_orders.write")` demonstrates authorization based on JWT-mapped scopes; the app must validate appropriate scopes, issuer, and audience.
- `anyRequest().denyAll()` prevents accidentally exposing new methods/routes in the M2M branch.
- `csrf(AbstractHttpConfigurer::disable)` applies **only** to the bearer chain.
- The form-login/browser chain still validates CSRF tokens on POST/PATCH/PUT/DELETE by default, including `/api/web/orders`.
- This snippet omits full business rules and production cookie management settings.

### 5.2. Which Chain Handles Each Request?

| Request | Selected Chain | CSRF | Authentication & Authorization |
|---|---|---|---|
| `POST /api/m2m/orders`, valid bearer with scope | Bearer | No token required | Valid JWT + scope, proceeds |
| Same route, no bearer but valid session cookie | Bearer | No token required | **Must be rejected** because chain accepts bearer only |
| Same route, bad bearer + valid session cookie | Bearer | No token required | **Must be rejected**, no fallback |
| `POST /api/web/orders`, valid session, missing CSRF token | Browser | **Blocked** | Business logic not reached |
| Same route, valid session and valid CSRF token | Browser | Passes CSRF check | Proceeds to authorization and business logic |
| `GET /api/web/orders` | Browser | Not required by method | Still authenticated if resource requires it |
| `PUT /api/m2m/orders` | Bearer | No token required | `denyAll` per example |
| `POST /api/m2m-orders` | Browser | Requires CSRF | Does not match bearer chain path |

Although `PUT /api/m2m/orders` needs no CSRF token in the bearer-only chain, the request still receives 403 due to `denyAll`. **Disabling CSRF does not grant access.**

### 5.3. Checkpoints When Using Multiple Chains

If a bearer API receives a redirect to the login page or a 403 "Invalid CSRF token," inspect which chain actually matched. A catch-all chain with a higher-priority `@Order` can prevent the bearer chain from ever being chosen. Conversely, if browser APIs are handled as bearer-only, an overly broad matcher or gateway rewrite may be the culprit.

Also inspect custom `OncePerRequestFilter`, `AuthenticationProvider`, `rememberMe`, filters reading JWTs from cookies, and gateway identity-forwarding filters. Having a bearer token present does not automatically stop other filters from reading cookies.

## 6. Reactive: Two `SecurityWebFilterChain` Beans in WebFlux

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, `CsrfWebFilter`, and `ServerWebExchangeMatcher`. Boundary principles match Servlet, though the DSL and security context repository follow the Reactive model.

### 6.1. Sample WebFlux Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
class ReactiveSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
        return http
            .securityMatcher(new PathPatternParserServerWebExchangeMatcher(
                "/api/m2m/**"))
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.POST, "/api/m2m/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().denyAll())
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
        // Browser chain retains default CSRF protection.
    }
}
```

`NoOpServerSecurityContextRepository` neither reads nor saves authentication from the web session for the bearer chain. Yet if a custom `WebFilter` or reverse proxy trusts cookies/headers outside the contract, fallback risk persists. Verify real requests traverse the intended chain, matcher, and authentication mechanism.

In the WebFlux browser chain, SPAs using `WebSession` cookies still need CSRF tokens for state-changing actions. Token issuance and header submission depend on `ServerCsrfTokenRepository` configuration and how the app renders or exposes tokens. Never disable `CsrfWebFilter` on the browser chain just because an SPA fails to send tokens.

## 7. API Contracts and Authentication Boundaries

Bearer-only contracts should be explicitly documented in endpoint specs, not just inferred from security config:

| Condition | Example Contract for `POST /api/m2m/orders` |
|---|---|
| Client | Authorized Mobile/CLI or M2M client |
| Credentials | `Authorization: Bearer <access-token>` |
| Disallowed | Session/JWT cookies as authentication, remember-me, Basic fallback |
| Token validation | Signature, issuer, audience, expiry, scope |
| Permissions | `orders.write` and appropriate resource ownership |
| CSRF | Not required because no browser-auto-sent credentials exist |
| Missing bearer | Reject authentication even if cookie is present |
| Invalid bearer | Reject; never fall back to cookie |
| Method and route | Exact route POST; other methods governed by separate authorization |
| Audit | Log client/subject ID and outcome without logging raw tokens |

The browser-session contract for `POST /api/web/orders` must specify session cookies, CSRF tokens, action authorization, and timeout/cookie policies. Both contracts may call the same service, yet they must not share a blanket "exempt `/api` prefix from CSRF" rule.

**Do not infer statelessness solely from the name `Resource Server` or `SessionCreationPolicy.STATELESS`.** In applications with custom filters, servlet container sessions, OAuth2 Login, or a BFF, verify the actual behavior in integration tests.

## 8. CORS, SameSite, CSP, and Related Defense Layers

Defense layers in `SPRING_SECURITY_HTTP_PROTECTION` complement each other; they do not replace distinguishing cookies from bearer tokens.

| Mechanism | Primary Protection | Key Limitation |
|---|---|---|
| CSRF token | Stops state-changing requests abusing auto-sent browser credentials | Does not replace authentication or authorization |
| CORS | Governs cross-origin script response reading and preflighted requests | Does not stop all cross-site forms; does not validate bearer tokens |
| `SameSite` cookie | Reduces cookie transmission on some cross-site requests | Does not cover all cases, especially same-site cross-origin |
| `HttpOnly` cookie | Prevents JavaScript from reading the cookie directly | Browser can still auto-send the cookie |
| `Secure` cookie & HSTS | Enforces HTTPS transport security | Does not prove action intent or user role |
| CSP | Restricts script/content sources, reducing some XSS risks | Does not replace CSRF tokens |
| HTTP firewall | Rejects malformed URLs/methods/encodings | Does not determine whether credentials are ambient |
| JWT validation | Verifies signature, expiry, issuer, audience, and claims | Does not make a JWT inside a cookie immune to CSRF |
| Authorization | Verifies permissions on the target resource | Does not stop CSRF when the browser auto-sends session credentials |

### 8.1. Cross-Site Forms and CORS

A malicious page can embed:

```html
<form action="https://shop.example/api/web/orders" method="POST">
  <input name="productId" value="42">
  <input name="quantity" value="999">
</form>
<script>document.forms[0].submit();</script>
```

The browser can send the request; whether cookies attach depends on SameSite, domain, and context. CORS is not a general filter blocking all HTML forms. When the backend accepts session cookies and POST actions, a CSRF token protects the app from requests lacking proof of legitimate origin in the app flow.

The form above cannot fabricate a victim's valid access token in `Authorization: Bearer ...`. Therefore, a bearer-only API must reject it for **missing bearer**, even if the request carries a cookie. If the request still succeeds via the cookie, the API is no longer bearer-only.

### 8.2. Preflight for SPAs

An SPA calling a cross-origin API with `Authorization` or `X-CSRF-TOKEN` headers normally triggers a browser CORS preflight `OPTIONS` request. By default, `OPTIONS` requires no CSRF token. Configure CORS with only the origins, methods, headers, and credentials truly needed; never use permissive wildcards with credentials just to silence errors.

If a browser SPA uses session cookies with `fetch`, the `credentials` option and cookie policies govern cookie sending from **legitimate app code**. They do not prove requests initiated by malicious pages will always omit cookies. CSRF must be evaluated server-side.

### 8.3. Refresh Tokens in Cookies

A hybrid architecture may keep access tokens in JavaScript memory and refresh tokens in an `HttpOnly` cookie. Business APIs accepting only access tokens in headers can be bearer-only, while `POST /auth/refresh`, `POST /logout`, or session-modifying endpoints remain **cookie-based**.

Analyze CSRF separately for those endpoints, evaluating SameSite, Origin/Referer or Fetch Metadata where appropriate, CSRF tokens, and response characteristics. Never exempt all of `/auth/**` just because data APIs use bearer headers.

## 9. Test Matrix for Cookie–Bearer Boundaries

Testing only that a valid bearer token succeeds **does not prove** the API lacks a session fallback. Test scenarios that violate the contract.

| Scenario | Expected Outcome |
|---|---|
| Browser `POST /api/web/orders`, **valid session**, no CSRF token | Rejected by CSRF, typically 403 |
| Same request, invalid CSRF token | Rejected by CSRF |
| Same request, valid CSRF token and permissions | Proceeds to business logic |
| Bearer `POST /api/m2m/orders`, valid JWT, right scope, no CSRF token | Proceeds to business logic |
| Bearer JWT expired, bad signature, or wrong issuer/audience | Rejected by authentication, typically 401 |
| Bearer JWT valid but missing scope | Rejected by authorization, typically 403 |
| M2M API, **valid session cookie only**, no bearer | Rejected; no session fallback |
| M2M API, invalid bearer **and** valid session cookie | Rejected; no fallback |
| Browser API, valid session and fake Authorization header, no CSRF token | Still blocked if endpoint accepts sessions |
| `PUT /api/m2m/orders`, valid bearer | Blocked by `denyAll` per example config |
| `POST /api/m2m-orders`, valid session, missing CSRF token | Misses bearer chain; subject to CSRF in browser chain |
| Read GET with browser session, no CSRF token | Not rejected solely for missing CSRF token |
| CORS preflight OPTIONS | Handled by CORS, not mistaken for a POST needing CSRF |
| URL through gateway/context path/servlet mapping | Selects right security chain and post-rewrite route |

**Always use a cookie from a real logged-in browser session** in cookie-fallback negative tests. A random fake cookie will be rejected both with and without fallback, proving nothing.

### 9.1. MockMvc: Verifying Browser Still Requires CSRF

Example using `spring-security-test` with Servlet, assuming `POST /api/web/orders` accepts JSON and user `alice` has order-creation authority.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void browserPostWithoutCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/api/web/orders")
            .with(user("alice"))
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void browserPostWithCsrfCanProceed() throws Exception {
    mockMvc.perform(post("/api/web/orders")
            .with(user("alice"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":1}"))
        .andExpect(status().isCreated());
}

@Test
void browserPostWithInvalidCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/api/web/orders")
            .with(user("alice"))
            .with(csrf().useInvalidToken())
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":1}"))
        .andExpect(status().isForbidden());
}
```

HTTP 201 in the positive test is a **fixture assumption**; if your real handler returns 200/204, adjust the assertion accordingly. Checking only 403 does not prove CSRF caused it, since missing authorities can also return 403. Compare the same user and permissions with missing, invalid, and valid tokens.

### 9.2. MockMvc: Verifying Bearer-Only Requires No CSRF

You can use a mock JWT to test the CSRF and authorization path:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

@Test
void m2mPostWithMockJwtDoesNotNeedCsrf() throws Exception {
    mockMvc.perform(post("/api/m2m/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write")))
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

`jwt()` in `spring-security-test` **mocks authentication**; it does not test JWT signature decoding, issuer, audience, or expiration. Add integration tests with genuinely signed JWTs from a test issuer or controlled test decoder.

To prove no cookie fallback exists:

1. Establish a valid logged-in browser session via test login or a `MockHttpSession` carrying a valid security context.
2. Confirm that same session can access an authenticated browser endpoint.
3. Send `POST /api/m2m/orders` using that same session/cookie **without a bearer token**; it must be rejected.
4. Repeat with an invalid bearer token and the valid session cookie; it must still be rejected.
5. With a valid bearer token and matching scope, the request succeeds; an invalid token or missing scope is rejected for the proper reason.

**Do not use `with(user("alice"))` to simulate cookie fallback**: that post-processor injects authentication directly for the test and can bypass the authentication mechanism under test. Cookies/sessions must traverse the real security chain.

### 9.3. WebTestClient: Testing Reactive

Example applying the same principles to WebFlux, assuming tests integrate `SecurityWebFilterChain` and order creation returns 201:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveBrowserPostWithoutCsrfIsForbidden() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"productId\":42,\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveBearerPostWithMockJwtDoesNotNeedCsrf() {
    webTestClient.mutateWith(
            mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write")))
        .post().uri("/api/m2m/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"productId\":42,\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

In WebFlux, run real tests sending a valid `WebSession` with no bearer token to the M2M route to prove `NoOpServerSecurityContextRepository` and custom filters introduce no cookie fallback. Also test real signed access tokens to verify decoder, issuer, audience, and scope configuration.

## 10. Diagnosing Deployment Conflicts

### 10.1. Mobile POST Receives 403 "Invalid CSRF token"

Most likely the request missed the bearer-only chain or entered a mixed chain still requiring CSRF. Check:

- `securityMatcher`, `@Order`, and the actual routed path (context path or gateway rewrite?).
- Whether the API sits outside `/api/m2m/**`, e.g., missing a leading `/` or differing internal URL.
- Whether a broader higher-priority chain matched first.
- Whether 403 came from `CsrfFilter`/`CsrfWebFilter` or from authorization due to missing scope.

Once confirmed the endpoint is truly bearer-only, fix the matcher or chain order accordingly. Never disable CSRF on the browser chain to fix a mobile failure.

### 10.2. SPA POST Without CSRF Token Gets 403

If the SPA uses session cookies, this is expected defensive behavior. Check where the token is issued, whether the SPA sends the right header/input name, and whether the token matches the active session. Depending on your Spring Security version, SPA token handling and masked/BREACH tokens depend on `CsrfTokenRepository` and request handler configuration.

Never exempt all of `/api/**` to hide an integration bug.

### 10.3. Mobile Gets Redirected to Login Page (302)

Bearer APIs typically return 401 when tokens are missing or invalid. A redirect to form login indicates the request hit the browser chain or the wrong authentication entry point was chosen. Inspect chain selection, post-proxy paths, and OAuth2 Resource Server config.

### 10.4. Invalid Bearer Succeeds When a Cookie Is Present

This is a critical warning sign: a custom authentication filter has session fallback, a resolver reads JWTs from cookies, a gateway injects identity, or the wrong chain matched. On a bearer-only endpoint, an invalid bearer must fail even when accompanied by a valid browser session cookie.

### 10.5. CORS Preflight Fails

Standard `OPTIONS` requests carry neither bearer nor session credentials and require no CSRF token by default. CORS must be processed before credential-requiring authentication layers, permitting the needed origins, methods, and headers. Do not confuse a preflight 403 with a CSRF failure on the main POST.

### 10.6. 403 From HTTP Firewall or Authorization

`StrictHttpFirewall` can block malformed paths/encodings before the CSRF filter runs. Missing scopes can also yield 403 even with a validly signed bearer token. Use logs and control tests to identify which filter produced the response rather than guessing from the status code.

### 10.7. OAuth2 Login and Resource Server in the Same Application

OAuth2 Login typically serves browser flows using sessions; OAuth2 Resource Server validates access tokens on APIs. Sharing the name "OAuth2" does not make the two security paths identical. Separate login callbacks, refresh/logout, and Bearer APIs, keeping CSRF enabled for cookie-based browser actions.

## 11. Scenario Exercise: Web, Mobile, and Legacy API

An e-commerce application has these endpoints:

| Endpoint | Client | Authentication |
|---|---|---|
| `POST /api/v1/orders` | Browser SPA | Session cookie |
| `PATCH /api/v1/profile` | Browser SPA | JWT in HttpOnly cookie |
| `POST /api/v1/mobile/orders` | Native app | Bearer header |
| `POST /api/v1/token/refresh` | Browser | Refresh token in cookie |
| `POST /api/v1/legacy/orders` | Browser and native app | Session cookie **or** bearer |
| `POST /integrations/payment-events` | Payment provider | HMAC over raw body |

The team proposes:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/api/v1/**"));
```

**Task:** Determine which endpoints can be exempted from CSRF and which tests are mandatory.

**Answer Analysis:**

1. `POST /api/v1/orders` requires a CSRF token because the browser auto-attaches the session cookie; order creation permissions must still be checked.
2. `PATCH /api/v1/profile` requires a CSRF token because the JWT sits in a cookie. `HttpOnly` does not change auto-sending behavior.
3. `POST /api/v1/mobile/orders` can go into a dedicated bearer-only chain and be exempted from CSRF once verified to have no cookie fallback; protect via JWT validation, scopes, and authorization.
4. `POST /api/v1/token/refresh` must be treated as a sensitive endpoint using ambient credentials, protected with CSRF or mechanisms aligned with token/Origin/SameSite design. Do not blanket-exempt by `/api` naming.
5. `POST /api/v1/legacy/orders` supports both cookies and bearer tokens, so it cannot be blanket-exempted. Split browser and mobile routes or keep CSRF for cookie-authenticated paths until a new contract is proven.
6. `POST /integrations/payment-events` can be exempted for exact method/path, but must verify HMAC, timestamps, anti-replay, and idempotency; never accept session cookies as fallback auth.

Recommended design: `/api/web/**` for browsers, `/api/m2m/**` for bearer-only clients, and `/integrations/**` for independently verified callbacks. Run the test matrix from section 9, especially bad bearer + valid session cookie and tokenless browser requests.

## 12. Code Review Checklist

- [ ] Method, route, state-changing behavior, and **all** authentication paths for each client are documented.
- [ ] Neither `/api/**` naming nor JSON formatting is used as justification to drop CSRF.
- [ ] Explicitly attached bearer headers are distinguished from JWTs/sessions/refresh tokens in cookies.
- [ ] Browser-session endpoints retain CSRF tokens for POST/PUT/PATCH/DELETE as appropriate.
- [ ] Bearer-only endpoints have zero cookie/session/Basic/remember-me authentication fallback.
- [ ] JWT validation verifies signature, issuer, audience, expiry, scope, and resource authorization.
- [ ] All `SecurityFilterChain` or `SecurityWebFilterChain` matchers and priority orders are tested.
- [ ] Servlet uses appropriate `SessionCreationPolicy.STATELESS`, Reactive uses appropriate security context repositories, and custom filters are audited.
- [ ] Presence of an `Authorization` header is never used as the sole proof to waive CSRF.
- [ ] Login, logout, refresh, and callbacks that may use cookies are evaluated individually.
- [ ] Tests verify cookie-only with a **valid session** against bearer-only routes, bad bearer + valid cookie, and missing-scope tokens.
- [ ] Tests verify browser POSTs with missing/invalid/valid CSRF tokens through the real security chain.
- [ ] CORS preflight, SameSite, CSP, HSTS, HTTP firewall, gateway rewrites, and context paths are checked where applicable.
- [ ] Logs/tracing distinguish 401 authentication, 403 CSRF/authorization, and 302 login redirects without exposing tokens.
- [ ] Whenever clients or credential storage change, CSRF exemption scope is re-evaluated.

**Remember:** An API using header bearer tokens is **only justified in skipping CSRF when the server treats it strictly as an independent authentication path and accepts no browser-auto-sent credentials**. If the same application still uses session cookies or JWT cookies, keep CSRF for that branch; splitting security chains and testing cookie fallback ensures accurate protection across both Servlet and Reactive stacks.
