# Handling Multiple Chains with Different CSRF Policies

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — implementing HTTP and browser protection in Spring Security, covering CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions across both Servlet and Reactive stacks.  
> **Core Scenario:** A single system simultaneously serves a cookie-authenticated web UI, a bearer-only REST API, and signature-verified webhooks. Because each group faces a different threat model, you must select the right **security chain** before applying CSRF policy.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the **first-matching security chain** selection mechanism and distinguish chain-selection matchers from CSRF requirement or exemption matchers.
2. Build a three-zone architecture: **web sessions requiring CSRF**, **bearer-only APIs eligible to skip CSRF**, and **webhooks with independent verification**.
3. Configure multiple `SecurityFilterChain` beans in Spring MVC/Servlet and multiple `SecurityWebFilterChain` beans in Spring WebFlux/Reactive.
4. Audit `@Order` precedence, overlapping matchers, fallback chains, and the consequences when a request matches no chain at all.
5. Diagnose requests failing with a 403 CSRF error in an unintended chain, or conversely bypassing CSRF by landing in the wrong chain.
6. Build a test matrix proving browsers cannot bypass CSRF via bearer/webhook APIs while ensuring CORS, security headers, and sessions function within their intended scope.

**Principle:** CSRF policy must never be inferred solely from URL names like `/api/**`. First establish **which clients and credentials the server actually accepts**, then organize routes and security chains around that contract.

## 2. Why Does an Application Need Multiple Security Chains?

An e-commerce service may handle three kinds of requests:

| Group | Examples | Credentials Accepted by Server | Appropriate CSRF Policy |
|---|---|---|---|
| Web browser | `POST /web/orders`, `POST /logout` | Session cookie or JWT in cookie | **Require CSRF token** for unsafe methods |
| Mobile/CLI/M2M | `POST /api/m2m/orders` | `Authorization: Bearer ...` explicitly set by client | Can disable CSRF on a **verified bearer-only chain** |
| Partner webhook | `POST /integrations/payment-events` | HMAC/mTLS signature, no session cookies | Can exempt CSRF on **exact method/route**; still verify source and prevent replay |

If everything flows through one chain and you add `csrf.disable()` so mobile/webhooks work, web operations using session cookies lose protection. Conversely, keeping CSRF mandatory across the whole chain causes 403 errors for machine-to-machine clients lacking browser sessions or CSRF tokens.

Multiple chains let you separate authentication boundaries. However, **each chain is only effective when requests enter the right chain** and no side auth paths exist—such as falling back from a bad bearer token to a session cookie.

### 2.1. Three Completely Different Matchers

| Matcher / Rule | Question Answered | Effect |
|---|---|---|
| Servlet `http.securityMatcher(...)` | Does this request belong to this `SecurityFilterChain`? | **Selects the chain** |
| WebFlux `http.securityMatcher(...)` | Does this `ServerWebExchange` belong to this reactive chain? | **Selects the chain** |
| `authorizeHttpRequests().requestMatchers(...)` or `authorizeExchange().pathMatchers(...)` | Is the principal allowed access **after the chain is chosen**? | Authorization |
| `csrf().requireCsrfProtectionMatcher(...)` | Must requests in this chain carry a CSRF token? | Mandatory CSRF rule |
| Servlet `csrf().ignoringRequestMatchers(...)` | Which requests in this chain skip the CSRF token check? | CSRF exemption; **does not alter permissions** |

**Never confuse** `securityMatcher` with `requestMatchers` inside the authorization DSL. A `permitAll` rule for webhooks in the third chain will **never be evaluated** if the first chain already matched and handled that webhook.

### 2.2. How Spring Security Selects a Chain

In Servlet, `FilterChainProxy` iterates through the ordered list of `SecurityFilterChain` beans and picks the **first chain** whose request matcher matches. In WebFlux, `WebFilterChainProxy` selects the matching `SecurityWebFilterChain` in order. A request does not "cascade sequentially through every chain."

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Matches Chain 1 (high priority)?"}
    B -- "Yes" --> C["Apply filters + CSRF + authorization of Chain 1"]
    B -- "No" --> D{"Matches Chain 2?"}
    D -- "Yes" --> E["Apply filters + CSRF + authorization of Chain 2"]
    D -- "No" --> F{"Matches Fallback chain?"}
    F -- "Yes" --> G["Apply filters + CSRF + authorization of fallback"]
    F -- "No" --> H["No Spring Security filters from any chain match"]
    C --> I["Proceed to handler if checks pass"]
    E --> I
    G --> I
    H --> J["Check for protection scope gap"]
```

Lessons from the diagram:

- `@Order(1)` is evaluated before `@Order(2)`; declaration order in a Java file does not replace `@Order`.
- A chain with a broad matcher like `/**` placed ahead of specialized chains will "swallow" every request.
- Without a fallback chain, requests matching no chain can reach the application **without those Spring Security filters**.
- Never expect two chains matching the same request to "combine" CSRF from chain A with authorization from chain B.

## 3. Designing Boundaries Before Writing Code

Proposed route partitioning:

| Scope | Method/Route | CSRF | Other Protections |
|---|---|---|---|
| Browser | `POST /web/orders` | Enabled, token required | Session login, order-creation authority |
| Browser | `POST /logout` | Enabled, token required | Session/logout management |
| Browser | `GET /register` | Not required by method | `permitAll`, security headers |
| Browser | `POST /register` | Enabled, token required | `permitAll` authz, abuse controls |
| Bearer API | `POST /api/m2m/orders` | Disabled in bearer-only chain | JWT validation, `SCOPE_orders.write` |
| Bearer API | `GET /api/m2m/orders` | Disabled in bearer-only chain | Dedicated read scope/permission |
| Webhook | `POST /integrations/payment-events` | Disabled or exempted for exact endpoint | HMAC/PKI, timestamp, replay, idempotency |
| Other routes | Unmatched by specialized routes | Fallback web chain policy | Requires authentication by default |

For web endpoints, CSRF is warranted because the browser auto-attaches session or JWT cookies. For bearer-only APIs, tokens are explicitly placed in headers by clients with **no cookie/session fallback**. For webhooks, signatures authenticate machine-to-machine requests and prevent replay.

**Crucial point:** Disabling CSRF in a chain does not automatically authenticate or authorize requests. Bearer APIs must still validate JWTs and scopes. Webhooks must still verify signatures **before** updating data.

### 3.1. Each Request Must Have One Consistent Auth Contract

This table exposes ambiguous zones:

| Request | Can Accept Session Cookie? | Can Accept Bearer Header? | Design |
|---|---|---|---|
| `POST /web/orders` | Yes | No, per contract | Browser chain with CSRF enabled |
| `POST /api/m2m/orders` | **No** | Yes | Bearer-only chain with CSRF disabled |
| `POST /integrations/payment-events` | **No** | No, uses own signature | Webhook chain verifying signatures |
| `POST /api/legacy/orders` | Yes | Yes | **Do not** exempt whole route; split into two entry paths |

Calling an API "stateless" does not eliminate CSRF if the backend reads JWTs from cookies. Conversely, splitting out a bearer-only chain achieves nothing if a global custom authentication filter still authenticates that chain's requests using session cookies.

## 4. Servlet: Three `SecurityFilterChain` Beans with Three Policies

The examples below target Spring Security 6.x and assume `DispatcherServlet` is mapped at `/`. Illustrated routes:

- `POST /integrations/payment-events`: signed webhook, no user session.
- `/api/m2m/**`: JWT bearer-only, no session fallback.
- All other requests: web form login/session, CSRF enabled.

### 4.1. Chain 1: Exact Method-and-Path Webhook

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Bean
@Order(1)
SecurityFilterChain signedWebhook(HttpSecurity http) throws Exception {
    RequestMatcher paymentPost = request ->
        "POST".equals(request.getMethod())
            && "/integrations/payment-events".equals(
                request.getServletPath());

    http
        .securityMatcher(paymentPost)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(auth -> auth
            .anyRequest().permitAll());

    // A dedicated handler/filter MUST verify the signature before altering data.
    return http.build();
}
```

Explanation:

- This chain is selected only when **both POST and the exact path** match.
- `csrf.disable()` disables CSRF **only inside the webhook chain**.
- `permitAll` only lets the request reach the signature verifier; it **does not authenticate** the webhook.
- Requests with missing/bad signatures, expired timestamps, or replays must be rejected in the webhook verification filter/controller/service.
- `getServletPath()` depends on servlet mappings. With context paths or reverse proxies, test the actual path observed by the matcher; substitute a stack-appropriate path matcher if needed.

If you prefer not to create a separate chain, keep a single web chain and use `csrf.ignoringRequestMatchers(exactWebhookMatcher)`. Choose one approach consistently without accumulating broad exemptions.

### 4.2. Chain 2: Bearer-Only API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(2)
SecurityFilterChain bearerOnlyApi(HttpSecurity http) throws Exception {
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
            .requestMatchers(
                HttpMethod.GET, "/api/m2m/orders")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll());

    return http.build();
}
```

Here:

1. Chain 2 evaluates only requests not matched by Chain 1 that fall under `/api/m2m/**`.
2. Access tokens must arrive in the bearer header and be validated via JWT decoder/trust configuration (proper issuer/JWK, audience, expiry, and scopes).
3. `SessionCreationPolicy.STATELESS` does not automatically audit or disable custom cookie-reading filters. **You must prove valid session cookies cannot authenticate on the bearer chain.**
4. Undeclared methods/routes hit `denyAll`; disabling CSRF does not grant access.
5. Missing or invalid `Authorization: Bearer` headers must be rejected even if the request also carries a valid session cookie.

### 4.3. Chain 3: Browser/Session Fallback

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(3)
SecurityFilterChain browserFallback(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/register").permitAll()
            .requestMatchers(HttpMethod.POST, "/register").permitAll()
            .requestMatchers(HttpMethod.GET, "/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults());

    return http.build();
}
```

**Omit `securityMatcher(...)` here** so this chain keeps the broad default scope and acts as the fallback for requests unclaimed by earlier chains. CSRF is enabled; `POST /register`, though `permitAll` for authorization, still requires a CSRF token just like login forms and other browser actions.

These three snippets represent **three concurrent chain beans** in one application config, each producing one filter chain. Combine imports into a single class in practice. Real apps also supply JWT decoder beans, user authentication, and webhook handlers tailored to their infrastructure.

### 4.4. Servlet Chain Selection Matrix

| Request | First Matching Chain | Chain CSRF Policy | Other Mandatory Checks |
|---|---|---|---|
| `POST /integrations/payment-events`, valid signature | 1: webhook | No token required | Signature, timestamp, replay, business rules |
| Same route, invalid or missing signature | 1: webhook | No token required | **Rejected by verifier** |
| `PUT /integrations/payment-events` | 3: fallback | Required because PUT | Authentication/authorization |
| `POST /integrations/payment-events/extra` | 3: fallback | Required | Authentication/authorization |
| `POST /api/m2m/orders`, valid JWT + scope | 2: bearer | No token required | JWT + scope |
| Same route, valid session cookie only | 2: bearer | No token required | **Rejected for missing bearer** |
| Same route, invalid bearer + valid cookie | 2: bearer | No token required | **Rejected, no fallback** |
| `PATCH /api/m2m/orders` | 2: bearer | No token required | `denyAll` per example |
| `POST /web/orders`, valid session, missing token | 3: fallback | **Blocked by CSRF** | Business logic not reached |
| `POST /web/orders`, valid session, valid token | 3: fallback | Passes CSRF | Authorization and business logic |
| `POST /register`, anonymous, no token | 3: fallback | **Blocked by CSRF** | `permitAll` does not replace CSRF |
| `GET /register`, anonymous | 3: fallback | Not needed by method | `permitAll` |
| `OPTIONS /api/m2m/orders` | 2: bearer | No token required | CORS/preflight needs dedicated handling |

Note the final row: a CORS preflight can match `/api/m2m/**`, yet `OPTIONS` preflights typically carry no bearer credentials. Configure CORS to handle preflights ahead of authentication/authorization with appropriate origins/methods/headers. `permitAll` on OPTIONS alone does not emit a complete CORS response.

## 5. Reactive: Multiple `SecurityWebFilterChain` Beans with Distinct CSRF Policies

In WebFlux, the filter is `CsrfWebFilter` inside `SecurityWebFilterChain`, and chain-selection matchers operate on `ServerWebExchange`. Never copy Servlet `RequestMatcher` types and APIs directly into Reactive configs.

### 5.1. WebFlux Chain 1: Exact Method + Path Webhook

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain reactiveWebhook(ServerHttpSecurity http) {
    ServerWebExchangeMatcher paymentPost = exchange -> {
        boolean matches =
            exchange.getRequest().getMethod() == HttpMethod.POST
                && "/integrations/payment-events".equals(
                    exchange.getRequest()
                        .getPath().pathWithinApplication().value());

        return matches
            ? ServerWebExchangeMatcher.MatchResult.match()
            : ServerWebExchangeMatcher.MatchResult.notMatch();
    };

    return http
        .securityMatcher(paymentPost)
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .authorizeExchange(auth -> auth
            .anyExchange().permitAll())
        .build();
}
```

This chain matches only the webhook POST. A dedicated handler/`WebFilter` must verify the raw-body signature, timestamp, and replay rules **before updating data**. A webhook without a CSRF token but with an invalid signature must still be rejected.

### 5.2. WebFlux Chain 2: Bearer-Only

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(2)
SecurityWebFilterChain reactiveBearerApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/m2m/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.POST, "/api/m2m/orders")
                .hasAuthority("SCOPE_orders.write")
            .pathMatchers(HttpMethod.GET, "/api/m2m/orders")
                .hasAuthority("SCOPE_orders.read")
            .anyExchange().denyAll())
        .build();
}
```

`NoOpServerSecurityContextRepository` neither loads nor stores security contexts from `WebSession` for the bearer chain. However, this **does not rule out** custom WebFilters or gateways injecting authentication from out-of-contract cookies/headers. Still test requests carrying only a valid web session or a bad bearer plus cookie.

### 5.3. WebFlux Chain 3: Browser Fallback

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
@Order(3)
SecurityWebFilterChain reactiveBrowserFallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/register").permitAll()
            .pathMatchers(HttpMethod.POST, "/register").permitAll()
            .pathMatchers(HttpMethod.GET, "/assets/**").permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
```

With multiple WebFlux chains, `@Order` prioritizes specialized chains; the last chain omits `securityMatcher` to catch remaining requests. SPAs using `WebSession` and cookies still need to obtain/send CSRF tokens on POST/PATCH/DELETE.

### 5.4. Specific Notes on Reactive and Streaming

WebFlux does not eliminate CSRF risk: browsers can still send session cookies. For WebSocket/SockJS, the default HTTP method-based CSRF matcher does not cover actions occurring **after the GET handshake**; authenticate connections and enforce Origin checks, tokens, or protocol-appropriate defenses, especially when session cookies are present. Flag streaming/WebSocket endpoints separately during inventorying; never toss them into a bearer-only chain merely because they are Reactive APIs.

## 6. Common Mistakes with Matcher Ordering and Scope

### 6.1. Broad Chain Placed Before Specialized Chain

```java
// ANTI-PATTERN: this chain matches every request before the bearer API chain.
@Bean
@Order(1)
SecurityFilterChain broadWebChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain intendedBearerChain(HttpSecurity http)
        throws Exception {
    http.securityMatcher("/api/m2m/**");
    // ...
    return http.build();
}
```

Here, `POST /api/m2m/orders` enters the first chain and may fail for missing CSRF tokens or redirect to form login. Chain 2 is never selected. Always place specialized chains **ahead of** broad/fallback chains.

### 6.2. Two Chains Matching the Same Route, Expecting Combined Protection

If both Chain A and Chain B match `/api/**`, only one chain runs according to order. CSRF from A does not combine with JWT scopes from B. Fix matchers so each path has one clear contract, or merge rules into one chain when they truly share the same authentication model.

### 6.3. Missing Fallback Chain

If you only define `securityMatcher("/api/m2m/**")` and `securityMatcher("/admin/**")`, with no chain matching `/web/orders`, web requests may run unprotected by Spring Security. Do not assume the framework always auto-generates a fallback once custom chains are declared. Define a final catch-all chain or explicit policy covering every request.

### 6.4. Using Authorization `requestMatchers` Instead of `securityMatcher`

```java
// This config DOES NOT restrict the chain to /api/m2m/**.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/m2m/**").authenticated()
    .anyRequest().permitAll());
```

If placed in a chain with `csrf.disable()`, restricting authorization rules by URL does nothing to re-enable CSRF for `/web/**`. `securityMatcher` selects the chain; `requestMatchers` only governs authorization within that chain.

### 6.5. Using Self-Reported Client Headers to Select a Chain

A `securityMatcher` checking whether `Authorization` is present or `X-Client-Type: mobile` is easily spoofed. If a bad bearer token triggers session fallback, a request with a fake header enters the CSRF-off chain and authenticates via cookie. Prevent this with bearer-only paths and fail-closed authentication with zero fallback.

### 6.6. Exemption Wildcards Exceeding the Contract

`csrf.ignoringRequestMatchers("/api/**")` in a browser chain strips protection from session-based web POSTs. Similarly, exempting all of `/integrations/**` can cover admin routes added later. Exemptions must be bound by exact method + path or placed in truly isolated chains.

### 6.7. `permitAll` Does Not Remove CSRF

A public `POST /register` still needs a token in the browser chain. A webhook with `permitAll` but no CSRF exemption can still be blocked by `CsrfFilter` before the verifier checks its signature. Authorization and CSRF are independent decisions.

## 7. CORS, Security Headers, HTTP Firewall, and Sessions Across Multiple Chains

Multiple chains allow differing CSRF policies, yet all other protection layers must be verified as well.

| Protection Layer | Impact with Multiple Chains |
|---|---|
| CSRF | Each chain has its own matcher, repository, and toggle; requests obey only the selected chain's policy |
| Authentication | Bearer chain handles JWT, browser chain handles sessions/login; principals are not merged across chains |
| Authorization | Rules are scoped to each chain; `permitAll` in an unselected chain has no effect |
| Security headers | Each chain has its own headers config; disabling CSRF does not disable headers |
| CSP | Must be explicitly enabled on chains/paths serving HTML; never assume CSP is enabled by default |
| HSTS | Emitted by Spring Security on HTTPS per config; proxies may also emit it independently |
| CORS | OPTIONS preflights need CORS processing ahead of credential checks; CORS never replaces CSRF |
| HTTP firewall | Servlet `FilterChainProxy` applies firewall/normalization before selecting filters; verify real routed paths |
| Sessions | `STATELESS`/NoOp repositories aid bearer-only chains, yet custom filters might still read cookies; browser chains need proper session/CSRF tokens |

**Never use `web.ignoring()` to "exempt CSRF" on a branch:** skipping the whole chain can also drop Spring Security authentication, authorization, and security headers. Use a properly scoped chain with `csrf.disable()` only when the contract genuinely permits it.

### 7.1. CORS Preflights May Hit the Bearer Chain

`OPTIONS /api/m2m/orders` matches `/api/m2m/**`, yet preflights usually lack `Authorization`. If the bearer chain requires authentication on all requests and CORS isn't configured, browsers see failed preflights ahead of the actual POST.

In Servlet, you can enable CORS integration on the API chain:

```java
http
    .cors(Customizer.withDefaults())
    .securityMatcher("/api/m2m/**");
```

This helps only when a `CorsConfigurationSource` or Spring Security-recognized CORS config is provided with valid origins/methods/headers. Never pair `*` wildly with credentials. In WebFlux, configure matching CORS (`CorsWebFilter`/Spring Security integration) for cross-origin routes. The fact that `OPTIONS` needs no CSRF token does not mean preflights succeed without a valid CORS policy.

### 7.2. CSRF Tokens Across Chains

Browser chains typically use `HttpSessionCsrfTokenRepository` (Servlet) or `WebSessionServerCsrfTokenRepository` (Reactive). Tokens may be issued when rendering forms or via an SPA mechanism, bound to the protected session/context.

Do not expect bearer-only or webhook chains to issue or validate CSRF tokens when CSRF is disabled on them. A browser moving from a web GET to a web POST must submit a valid token from the browser chain; a token from another session will fail. When altering login/logout/session flows, review token lifecycles, deferred tokens, and version-appropriate request handlers.

### 7.3. Reverse Proxies, Context Paths, and the HTTP Firewall

If a gateway rewrites public `/payments/events` to internal `/integrations/payment-events`, Spring Security matchers evaluate the path received by the app **after** routing/rewrites. Matchers reading `getServletPath()` can differ from external paths due to context paths or servlet mappings. WebFlux uses `pathWithinApplication()` analogously.

Test under production-like proxy and forwarded-header setups. Never trust arbitrary client-sent `X-Forwarded-*` headers to select security chains unless a trusted proxy sanitizes them. `StrictHttpFirewall` may reject unusual paths/methods/encodings before CSRF matchers even run.

## 8. Testing: Prove Both Chain Selection and CSRF Enforcement

A single 403 test does not prove CSRF ran, since missing-scope authorization also yields 403. A passing mock-JWT test does not prove your decoder verifies real signatures. Your test plan must isolate three questions:

1. **Which chain is selected** for a given method + path?
2. **Is CSRF enforced** according to that chain's policy?
3. **Are credentials/authorization** and business rules validated properly?

### 8.1. Essential Test Matrix

| Scenario | Expected Chain | Outcome |
|---|---|---|
| `POST /web/orders`, valid session, no CSRF token | Browser fallback | Rejected by CSRF |
| Same request, invalid token | Browser fallback | Rejected by CSRF |
| Same request, valid token | Browser fallback | Proceeds to authorization/business logic |
| `POST /register`, anonymous, no token | Browser fallback | Rejected by CSRF despite `permitAll` |
| `POST /register`, anonymous, valid token | Browser fallback | Proceeds to registration |
| `POST /api/m2m/orders`, valid JWT + scope, no CSRF | Bearer-only | Processed per business logic |
| Same route, missing JWT | Bearer-only | Rejected by authentication |
| Same route, bad JWT, plus **valid session cookie** | Bearer-only | **No fallback** to session |
| Same route, valid session cookie only | Bearer-only | **Not authenticated** by cookie |
| Same route, valid JWT missing scope | Bearer-only | Rejected by authorization |
| `PATCH /api/m2m/orders`, valid JWT | Bearer-only | Blocked by `denyAll` per example |
| `POST /integrations/payment-events`, valid signature | Webhook | No CSRF required; passes verifier |
| Same route, bad/missing signature | Webhook | Rejected by verifier before business logic |
| `PUT /integrations/payment-events`, no CSRF | Browser fallback | Rejected by CSRF |
| `POST /integrations/payment-events/other`, no token | Browser fallback | Rejected by CSRF |
| `GET /register` anonymous | Browser fallback | Allowed by `permitAll` |
| `OPTIONS /api/m2m/orders` CORS preflight | Bearer-only/CORS | Handled by CORS policy; no CSRF error |
| Other routes outside the two specialized chains | Fallback | Still covered by Spring Security protection |

**Crucially:** cookie-only tests must use a **genuinely valid web session**. Fake cookies always fail and cannot prove your system lacks a fallback path.

### 8.2. Servlet with MockMvc: Verifying Browser-Chain CSRF

Assume tests wire Spring Security filters, `POST /web/orders` returns 201 for valid payloads, and user `alice` has required authorities.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void webOrderWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/web/orders")
            .with(user("alice"))
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void webOrderWithCsrfCanProceed() throws Exception {
    mockMvc.perform(post("/web/orders")
            .with(user("alice"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":1}"))
        .andExpect(status().isCreated());
}

@Test
void webOrderWithInvalidCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/web/orders")
            .with(user("alice"))
            .with(csrf().useInvalidToken())
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":1}"))
        .andExpect(status().isForbidden());
}
```

Expecting 201 holds only if your handler/test fixture returns 201. `with(user(...))` works for testing web-chain CSRF/authorization, yet **must not be used to disprove cookie fallback** because it injects mocked authentication directly into the test security context.

### 8.3. Servlet: Testing Bearer Chain and Webhooks

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

@Test
void bearerPostWithMockJwtDoesNotNeedCsrf() throws Exception {
    mockMvc.perform(post("/api/m2m/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write")))
            .contentType("application/json")
            .content("{\"productId\":42,\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

`jwt()` is only a test helper mocking authentication; integration tests using real signed JWTs, issuers, audiences, and scopes are needed to fully validate the JWT decoder. For webhooks, construct a valid body and signature per provider contract, call `POST /integrations/payment-events` without a CSRF token, and assert single execution. Calling the same route with an invalid signature or replayed event must be rejected/skip side effects.

Add tests for `PUT /integrations/payment-events` without a token and `POST /integrations/payment-events/other` without a token to prove those requests **do not** enter the webhook chain.

**No-fallback test:** Create a session via real test login, prove that session accesses the web chain, then reuse that exact session to call the bearer endpoint **without** a bearer token and with an invalid bearer token. Both must be rejected; never use `with(user())` or `with(jwt())` for this negative test.

### 8.4. Reactive with WebTestClient

Assume `WebTestClient` traverses the real `SecurityWebFilterChain` and handlers return 201 for valid payloads:

```java
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void reactiveWebPostWithoutCsrfIsForbidden() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"productId\":42,\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveWebPostWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"productId\":42,\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}

@Test
void reactiveBearerPostDoesNotNeedCsrf() {
    webTestClient.mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.write")))
        .post().uri("/api/m2m/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"productId\":42,\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

Add a test sending a **genuinely authenticated `WebSession`** into the bearer chain without a bearer token; it must fail. For WebFlux webhooks, test valid/invalid signatures, replayed requests, and lookalike paths/methods to verify the chain matcher.

### 8.5. How to Confirm Which Chain Actually Ran

- Enable appropriate Spring Security diagnostic logging in test environments to trace matcher selection and rejecting filters.
- Send requests to the same endpoint with missing, invalid, and valid CSRF tokens to distinguish CSRF errors from authorization errors.
- On JWT chains, verify 401 on missing/bad bearer, 403 on missing scope, and success when token/scope match.
- On webhooks, verify side effects occur only when signature and event checks pass, not solely by checking 2xx statuses.
- Check expected security headers per chain; note that proxy-injected headers alone cannot prove which chain ran.
- Never draw conclusions from an isolated 403/302; correlate authentication entry points, `CsrfFilter`/`CsrfWebFilter`, authorization, and application exceptions.

## 9. Diagnosing Common Deployment Bugs

### 9.1. Mobile Receives 403 Due to CSRF

Most likely mobile requests entered the browser chain, or the bearer chain did not actually disable CSRF. Check `@Order`, `securityMatcher`, post-proxy paths, actual HTTP methods, and whether another chain matched earlier.

### 9.2. Browser POST Without Token Still Succeeds

A browser route may be caught by a broad CSRF-off chain, CSRF may be disabled on the fallback chain, or `web.ignoring()` may be skipping the filter chain. Audit cookie auth paths, chain selection, and active exemptions. Fix this before deployment.

### 9.3. Tokenless Bearer Request Redirects (302) to Login

Normally a bearer API returns 401 via its resource-server entry point when missing a bearer token. A login redirect suggests the request hit the browser chain or the wrong entry point is active. Fix `@Order` and matchers; never slap on `permitAll` to hide the redirect.

### 9.4. CSRF-Exempt Webhook Still Returns 403

Check two distinct causes: (1) the webhook hit the wrong chain or missed the CSRF matcher, or (2) authorization or the signature verifier legitimately rejected it. Valid webhook tests must use valid signatures; invalid-signature requests must still be rejected even without CSRF tokens.

### 9.5. CORS Preflight Fails Even Though Bearer API POST Works in curl

`curl` is not bound by browser CORS. `OPTIONS` preflights typically omit bearer tokens and require no CSRF, yet the bearer chain can reject them without proper CORS integration. Configure CORS with required origins/methods/headers and test from a browser. Never combine wildcard origins with credentials arbitrarily.

### 9.6. New Route Is Unprotected by Any Chain

If every chain uses narrow matchers, a new route like `POST /reports/export` can fall outside all Spring Security filters. Test fallback coverage or configure a final catch-all chain enforcing default security policy.

### 9.7. Session Cookie Authenticates a Bearer API

If a request carrying only a valid session cookie succeeds on the bearer API, an authentication filter/custom resolver broke the bearer-only contract or the request entered another chain. Eliminate the fallback before relying on disabled CSRF.

### 9.8. Confusingly Different Security Headers

Each chain has its own header writer config; one chain might set CSP while another does not. Audit policies intended for HTML and HTTPS responses. HSTS is normally tied to HTTPS; CSP requires explicit configuration. Disabling CSRF on a chain **does not automatically** disable all headers on that chain.

## 10. Scenario Exercise

A project has these beans (abbreviated):

```java
@Bean
@Order(1)
SecurityFilterChain first(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain mobile(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/m2m/**")
        .csrf(csrf -> csrf.disable())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt());
    return http.build();
}
```

Both web and mobile clients use this app. Mobile sends `POST /api/m2m/orders` with a valid bearer JWT yet receives 403 for missing CSRF. The development team considers adding `csrf.disable()` to the `first` bean.

**Questions:**

1. Why do mobile requests fail to enter the `mobile` bean?
2. If CSRF is disabled in `first`, what consequences do cookie-authenticated web forms face?
3. How should the configuration be fixed so mobile uses the right chain while web retains CSRF?
4. How do you verify there is no bearer→cookie fallback?
5. If adding a dedicated webhook, how should its chain and matcher be placed?

**Answer Analysis:**

1. `first` has no `securityMatcher`, so it matches every request, and it carries `@Order(1)`. It intercepts mobile requests before `mobile` is ever evaluated.
2. Disabling CSRF in `first` strips protection from browser-session POST/PUT/PATCH/DELETE requests, exposing CSRF vulnerabilities.
3. Give the bearer chain `securityMatcher("/api/m2m/**")` with `@Order(1)`, and give the browser fallback `@Order(2)` without a restrictive matcher and with CSRF enabled. Add proper scope authorization for the bearer API.
4. Establish a valid browser session and use it to call the bearer API with no bearer token and with an invalid bearer token. Both must be rejected. Never simulate this using test post-processors that inject authentication directly.
5. Add a high-priority webhook chain matching **POST + exact path**, disable CSRF **only in that chain**, and enforce signature/replay verification ahead of business logic; or use a narrow CSRF exemption inside an appropriate chain.

Never disable CSRF on the web chain to "fix" a **chain-selection bug**.

## 11. Design and Review Checklist

- [ ] Endpoints are inventoried by method, path, client, credentials, and state-changing behavior.
- [ ] Chains define clear `securityMatcher` scopes, with specialized chains prioritized before the fallback.
- [ ] A fallback chain or policy covers all requests not matched by specialized chains.
- [ ] `securityMatcher` is never confused with authorization `requestMatchers`/`pathMatchers`.
- [ ] The browser/session chain enables CSRF and distributes tokens properly to forms/SPAs.
- [ ] The bearer-only chain accepts only bearer headers, validates JWTs, and has zero cookie/Basic/session fallback.
- [ ] The webhook chain matches only exact method/path and enforces signature and anti-replay verification.
- [ ] `permitAll` is never assumed to waive CSRF or bypass the security chain.
- [ ] `web.ignoring()` or broad `/api/**` exemptions are never used to dodge CSRF checks.
- [ ] Tests cover overlapping paths, differing methods, lookalike URLs, and post-proxy/context-path routing.
- [ ] Tests cover browser POSTs with missing/invalid/valid tokens, and bearer APIs with missing/bad JWTs or missing scopes.
- [ ] Tests cover bearer APIs receiving **valid session cookies only** and bad bearer + valid cookies.
- [ ] Tests cover webhooks with valid/invalid signatures, timestamps/replays, and idempotency.
- [ ] OPTIONS preflights are handled by CORS without confusing CORS errors for CSRF errors.
- [ ] Security headers, CSP, HSTS, HTTP firewall, and sessions are evaluated per chain.
- [ ] Logs/tracing identify the chain, filter, and root cause of 401/403/302 responses without exposing tokens.

**Remember:** With multiple Spring Security chains, **a request is routed into a chain before that chain's CSRF policy takes effect**. Design matchers and chain ordering around explicit credential contracts: web sessions require CSRF, bearer-only chains can disable CSRF once cookie fallback is eliminated, and independently signed webhooks receive narrow exemptions. A tested fallback chain prevents requests from accidentally slipping outside protection on both Servlet and Reactive stacks.
