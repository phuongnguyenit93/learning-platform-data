# Checking Whether New Endpoints Fall Outside Protection Scope

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions across Servlet and Reactive stacks.  
> **Problem:** A new endpoint may function properly in business terms yet accidentally enter the **wrong security chain**, match an **overly broad CSRF exemption**, or **bypass the Spring Security filter chain**. How should you verify this before merging and deploying?

## 1. Learning Objectives

After this lesson, you will be able to:

1. Map any new endpoint by **HTTP method, path, state-changing impact, client type, credentials, and authentication contract**.
2. Distinguish requests **requiring no CSRF under safe-method rules**, requests **intentionally exempted from CSRF**, requests **accidentally outside CSRF coverage**, and requests **hitting no security chain at all**.
3. Assess the impact of adding endpoints under `/api/**`, `/public/**`, `/hooks/**`, `/assets/**`, or introducing new chains with overlapping matchers.
4. Write Servlet and Reactive policies with explicit fallbacks, exempting CSRF only within verified boundaries.
5. Design **negative/positive** tests that catch new endpoints missing CSRF, selecting the wrong chain, accepting cookie fallback, or receiving overly broad permissions.
6. Diagnose 401/403/404/405 responses, CORS, HTTP firewall rules, and post-reverse-proxy paths without misattributing root causes.
7. Embed protection-scope checks into code review and CI workflows whenever routes, methods, or credential storage change.

**Guiding principle:** Every new route must have a **security owner** and a clear conclusion: "Which chain owns it? Does it need CSRF? Who is authenticated, and how? If it skips CSRF, what evidence proves that safe?"

## 2. How Can New Endpoints Slip Outside Protection?

Adding a feature isn't just adding a controller. A single `@PostMapping` annotation can change the attack surface and interact with existing matchers.

| Scenario | Example | Risk |
|---|---|---|
| Wildcard CSRF exemption | Adding `POST /api/account/change-password` under `/api/**` already exempted from CSRF | Cookie-using browsers can POST without a token |
| Overly narrow CSRF requirement matcher | Protecting only `/orders/**`, then adding `POST /profile` | New POST requires no token |
| Overly broad bearer-only chain matcher | `securityMatcher("/api/**")` while `/api/web/**` uses session cookies | Web requests enter a CSRF-disabled chain |
| Narrow chains without fallback | Protecting only `/admin/**` and `/api/m2m/**`, then adding `POST /reports` | Request may skip Spring Security filters |
| Broad `web.ignoring()` zone | Adding `POST /public/admin/rebuild` under `/public/**` | Bypasses chain CSRF, authentication, authorization, and header writers |
| Overly broad `permitAll` authorization | Adding `DELETE /public/files/42` after `/public/**.permitAll` | Grants unintended access; CSRF might still run |
| State-changing GET | `GET /orders/42/cancel` | GET requires no CSRF by default; HTTP semantics bug |
| Credential contract shift | Endpoint once bearer-only now reads JWTs from cookies | Previous CSRF exemption assumption becomes invalid |
| New route behind gateway | External `/external/reports` rewritten to `/reports` | Application matchers see a different path than expected |
| Non-annotation route exposure | GraphQL mutations, RPC, actuator, functional routes | Audits scanning only `@PostMapping` will miss them |

An endpoint **requiring no CSRF token** is not automatically a bug: read-only GETs, bearer-only APIs, and independently verified webhooks may omit CSRF. The real issue is **lacking a security rationale or misjudging the request's actual runtime path**.

### 2.1. Three Independent Questions per Endpoint

**1. Does it enter the right Spring Security chain?**  
Chain-level matchers decide whether a chain's filters run at all. If a request matches no chain, those chains' Spring Security filters never protect it. If an earlier chain matches first, the intended chain is never selected.

**2. Inside that chain, what does the CSRF matcher decide?**  
By default when CSRF is enabled, `GET`, `HEAD`, `OPTIONS`, and `TRACE` require no token; all other methods require a token unless exempted. `csrf.disable()` on a chain or a custom `requireCsrfProtectionMatcher(...)` alters this outcome.

**3. After CSRF, are authentication and authorization appropriate?**  
`permitAll` does not disable CSRF. `authenticated`/`hasAuthority` does not replace CSRF. A CSRF-exempt endpoint still needs its own authentication and authorization matched to its clients (e.g., JWT bearer, webhook signature).

A request can pass CSRF yet fail authorization, or hold valid permissions yet be blocked for lacking a CSRF token. Never infer all three outcomes from one HTTP status code.

## 3. Step One: Inventory the New Endpoint and Security Contract

Before touching `SecurityFilterChain`, record at least:

| Field to Record | Questions |
|---|---|
| Method + route | Which methods exist? Are there route aliases, trailing slashes, path variations, or method overrides? |
| Purpose | Read-only data, or creating/updating/deleting state, sending emails, launching jobs? |
| Client | Browser form, SPA/BFF, mobile, CLI, machine-to-machine, webhook, gateway? |
| Credentials **actually accepted** by server | Session cookie, JWT in cookie, bearer header, Basic, signature, mTLS, anonymous? |
| Selected security chain | Which matcher matches first, and what is the `@Order` precedence? |
| CSRF rule | Default, custom matcher, exact exemption, or disabled at chain level? |
| Permissions | Which anonymous/role/scope/ownership/tenant checks apply? |
| Alternative protection if CSRF-exempt | JWT verifier, HMAC, mTLS, replay protection, idempotency, etc. |
| Routing boundaries | Servlet mapping, context path, WebFlux base path, ingress, reverse proxy? |
| Testing | Which tests prove the request is blocked and allowed under the right conditions? |
| Owner | Who approves exemptions and monitors contract changes? |

Examples:

| New Endpoint | Client and Credentials | Initial CSRF Conclusion |
|---|---|---|
| `POST /web/reports/export` | Browser + session cookie | **Requires token**; creates export job even though response is a file |
| `PATCH /web/profile/avatar` | SPA + JWT in cookie | **Requires token** |
| `POST /api/m2m/batch` | CLI + bearer header only | May skip CSRF inside a bearer-only chain |
| `POST /integrations/orders` | Partner sending signed webhook | Exempt exact method/route only when verifier is active |
| `GET /web/orders` | Browser reading data | Not required by default; GET must remain strictly read-only |
| `POST /graphql` | SPA + session cookie; body has mutations | **Requires token** for POST; do not exempt entire route |
| `POST /auth/refresh` | Browser + refresh token in cookie | Evaluate as ambient-credential endpoint; do not auto-exempt |
| `PUT /api/mobile/orders/42` | Native app + bearer header only | Evaluate chain scope, permissions, and bearer-only contract |

**Key point:** CSRF depends on **how the server accepts credentials**, not on labels like "API," JSON, JWT, or controllers described as "stateless." A JWT in a cookie remains a browser-auto-sent credential.

## 4. Evaluation Flow for a New Endpoint

```mermaid
flowchart TD
    A["Register new endpoint"] --> B["Identify method + route + side effects + client"]
    B --> C{"Which security chain matches first?"}
    C -- "No chain" --> D["BLOCK: add appropriate fallback/chain"]
    C -- "Wrong chain" --> E["BLOCK: fix matcher/chain order"]
    C -- "Right chain" --> F{"Does server accept auto-sent browser credentials?"}
    F -- "Yes" --> G{"Does method mutate state?"}
    G -- "Yes" --> H["Require CSRF token + business permissions"]
    G -- "No" --> I["Verify safe GET, permissions, and headers"]
    F -- "No" --> J{"Clear independent bearer-only/webhook contract?"}
    J -- "No" --> K["Keep protection; do not exempt CSRF yet"]
    J -- "Yes" --> L["Scoped exemption/chain + appropriate auth/replay checks"]
    H --> M["Negative/positive & chain-selection tests"]
    I --> M
    K --> M
    L --> M
    M --> N["Review and CI regression checks"]
```

This flow represents a review process, not the runtime execution order of every Spring Security filter. Some requests may be rejected earlier by the HTTP firewall or CORS; always check logs and which filter generated the response.

### 4.1. Invariants to Maintain When Adding Routes

For reviews and tests, state invariants explicitly:

- Every **unsafe method** on a browser-session route is rejected when the CSRF token is missing or invalid.
- Every state-changing endpoint uses an appropriate HTTP method; **GET has zero business side effects**.
- Every new route belongs to **an intentional protective chain**; if multiple chains could match, it is clear which wins.
- No unintended new route falls under `web.ignoring()` or a wildcard exemption.
- Bearer-only routes reject cookie/session/Basic fallbacks.
- Webhooks execute only when signature and freshness checks pass; CSRF exemption **does not** equal business-level `permitAll`.
- Authorization binds to specific permissions and resources, never relying solely on being authenticated.

Good "endpoint coverage testing" is a suite of invariants **per method–route**, rather than a single smoke test checking that the homepage returns 200.

## 5. Selecting the Right Security Chain for New Routes

### 5.1. Servlet: First-Match Chain Selection

In Servlet, `FilterChainProxy` selects the first `SecurityFilterChain` matching the request. `securityMatcher(...)` selects the chain; `requestMatchers(...)` inside `authorizeHttpRequests` only evaluates authorization **after the chain is selected**.

Suppose we have:

- Chain 1: `/api/m2m/**`, bearer JWT, CSRF disabled, no cookie fallback.
- Chain 2: web fallback, session cookie, CSRF enabled.
- Webhook `POST /integrations/payment-events`: lives in web fallback, exempted from CSRF **on the exact route**, and verified by signature separately.

Servlet DSL example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Bean
@Order(1)
SecurityFilterChain machineApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/m2m/**")
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .oauth2ResourceServer(resource -> resource
            .jwt(Customizer.withDefaults()))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.POST, "/api/m2m/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain webFallback(HttpSecurity http) throws Exception {
    RequestMatcher paymentWebhookPost = request ->
        "POST".equals(request.getMethod())
            && "/integrations/payment-events".equals(
                request.getServletPath());

    http
        .csrf(csrf -> csrf
            .ignoringRequestMatchers(paymentWebhookPost))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(paymentWebhookPost).permitAll()
            .requestMatchers(HttpMethod.GET, "/register").permitAll()
            .requestMatchers(HttpMethod.POST, "/register").permitAll()
            .requestMatchers(HttpMethod.POST, "/web/orders")
                .hasAuthority("ROLE_USER")
            .requestMatchers(HttpMethod.POST, "/web/reports/export")
                .hasAuthority("ROLE_USER")
            .anyRequest().denyAll())
        .formLogin(Customizer.withDefaults());

    return http.build();
}
```

**Reading this configuration accurately:**

1. `@Order(1)` is evaluated first. CSRF is disabled **only** on the `/api/m2m/**` chain.
2. The bearer chain applies `denyAll` to undeclared routes/methods; a new API under `/api/m2m/**` is denied until an explicit authorization rule is added.
3. The web fallback **omits `securityMatcher`**, so it handles requests unclaimed by the machine-to-machine chain.
4. CSRF in the fallback keeps defaults and **exempts only the exact webhook POST**; `POST /web/reports/export` still requires CSRF.
5. `POST /register` is `permitAll` for authorization yet still requires a CSRF token by default.
6. `anyRequest().denyAll()` is a fail-closed authorization policy: new web endpoints must be explicitly permitted. This **does not mean** the endpoint passes CSRF; test both.
7. The webhook path must verify signature/timestamp/replay in its handler/filter before any side effects; `permitAll` merely lets requests reach the verifier.

These snippets illustrate configuration patterns, not a runnable full app: you still need a JWT decoder, authentication provider, controllers, CSRF token flows, and business authorization. When using a servlet mapping other than `/`, `getServletPath()` may differ from the public URL; verify real runtime paths or use an application-compatible matcher.

### 5.2. WebFlux: Equivalent Chain Matchers and Fallback

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`, with `ServerWebExchangeMatcher` as the matcher type. An equivalent two-chain setup uses a custom CSRF matcher in the web fallback to exempt only the exact webhook.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain machineApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/m2m/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .oauth2ResourceServer(resource -> resource
            .jwt(Customizer.withDefaults()))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.POST, "/api/m2m/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyExchange().denyAll())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain webFallback(ServerHttpSecurity http) {
    ServerWebExchangeMatcher requireCsrf = exchange -> {
        HttpMethod method = exchange.getRequest().getMethod();
        String path = exchange.getRequest()
            .getPath().pathWithinApplication().value();

        boolean safeMethod =
            method == HttpMethod.GET
                || method == HttpMethod.HEAD
                || method == HttpMethod.OPTIONS
                || method == HttpMethod.TRACE;
        boolean paymentWebhookPost =
            method == HttpMethod.POST
                && "/integrations/payment-events".equals(path);

        return !safeMethod && !paymentWebhookPost
            ? ServerWebExchangeMatcher.MatchResult.match()
            : ServerWebExchangeMatcher.MatchResult.notMatch();
    };

    return http
        .csrf(csrf -> csrf
            .requireCsrfProtectionMatcher(requireCsrf))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.POST, "/integrations/payment-events")
                .permitAll()
            .pathMatchers(HttpMethod.GET, "/register").permitAll()
            .pathMatchers(HttpMethod.POST, "/register").permitAll()
            .pathMatchers(HttpMethod.POST, "/web/reports/export")
                .hasAuthority("ROLE_USER")
            .anyExchange().denyAll())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

**Important WebFlux detail:** `requireCsrfProtectionMatcher(...)` **replaces** the default token requirement rule, so the example explicitly retains "unsafe method AND not webhook POST." Do not copy Servlet's `ignoringRequestMatchers` directly into WebFlux, as the two DSLs have different APIs.

When adding `POST /web/reports/export`, the fallback chain enforces CSRF. If you add `POST /web/new-action` and forget its authorization rule, `denyAll` rejects it for missing access, yet code review must still add both the authorization rule and CSRF tests before enabling the route.

### 5.3. When There Is No Fallback

An application defining only narrow chains for `/api/m2m/**` and `/admin/**` may have no chain matching `POST /web/new-action`. That request can reach application handlers without running expected security filters.

Do not assume Spring Boot auto-adds a fallback once custom chains are defined. **Verify** that a chain covers everything else with an appropriate policy. A catch-all chain ending in `anyRequest().denyAll()` provides fail-closed authorization, yet does not eliminate the need to verify CSRF on permitted endpoints.

## 6. Auditing Existing Exemptions and Matchers

A new route can be valid itself yet "accidentally match" a pre-existing exemption. Search reviewable project security configurations for patterns like these (this is a **methodology**; the current lesson does not modify external files):

| Configuration to Review | Question to Ask When Adding an Endpoint |
|---|---|
| Servlet `csrf.ignoringRequestMatchers("/api/**")` | Does the new endpoint use session cookies or JWT cookies? |
| `csrf.requireCsrfProtectionMatcher(custom)` | Does the custom matcher protect the new method and path? |
| `csrf.disable()` on a broad chain | Could the new web route enter this chain? |
| `http.securityMatcher("/api/**")` | Does it swallow both browser APIs and bearer APIs? |
| `web.ignoring().requestMatchers("/public/**")` | Will the new route bypass all security filters? |
| `authorizeHttpRequests(...permitAll())` | Is the route overly exposed even if CSRF still runs? |
| `requestMatchers(...).authenticated()` | Is authentication alone enough, or are scopes/roles/ownership needed? |
| No fallback chain | What happens to a new route matching none of the chains? |

**Avoid validating scope solely by raw string paths.** Apps may use `contextPath`, servlet mappings, WebFlux base paths, reverse proxy rewrites, or separate management ports. Inspect the resolved path after real routing and test externally exposed URLs.

### 6.1. The `web.ignoring()` Case

In Servlet, `web.ignoring()` skips **the Spring Security filters of the chain** for matching paths—not just CSRF, but authentication, authorization, and header writers as well. If `POST /public/admin/rebuild` is created under an ignored `/public/**` pattern, risk extends far beyond CSRF.

Distinguish this from `permitAll`: public endpoints with `permitAll` **still traverse the chain**, so CSRF continues enforcing tokens on POSTs. For public content and static assets, `permitAll` keeps HTTP protections intact.

In Servlet, the HTTP firewall can be applied by `FilterChainProxy` **before selecting a chain**, so do not assume an ignored request bypasses all firewall checks. Standalone container or proxy filters may also still run; verify the actual execution path.

### 6.2. New Endpoints Under Bearer-Only Scope

Adding `POST /api/m2m/reports` to a `csrf.disable()` chain is justified **only if** the new endpoint preserves the contract: the server accepts strictly bearer headers with no session cookie/Basic/JWT-cookie fallback, and validates JWT issuer, audience, expiry, scope, and resource permissions.

Crucially, include a test sending a **valid browser session cookie** to the M2M endpoint with no bearer token. That request must be rejected. Otherwise, disabling CSRF on the M2M chain is unfounded.

### 6.3. New Endpoints Under Webhook Scope

If `/integrations/**` is exempted, adding `POST /integrations/admin/retry` is dangerous if the new route uses session cookies yet silently inherits the CSRF exemption. Narrow exemptions to **exact POST** routes for each signed webhook with replay/idempotency verification.

An SSO callback endpoint is not automatically equivalent to an HMAC webhook. Verify `state`, `nonce`, signatures, or bindings specific to that login protocol. Never exempt all of `/callbacks/**` just because one callback needs an exemption.

## 7. Cases Where Listing Controllers Is Not Enough

### 7.1. GraphQL and RPC

A single `POST /graphql` route handles both queries and mutations; operations with vastly different effects share **the same HTTP route**. If browsers use session cookies, exempting all of `POST /graphql` because "queries are read-only" leaves mutations unprotected.

Similarly, `POST /rpc`, `POST /actions`, or generic JSON command endpoints execute many actions based on payload content. When adding a new action, review the CSRF contract of **the shared route**, not just one operation.

### 7.2. Functional Routes, Actuator, and Management Ports

Spring MVC/WebFlux can expose handlers via functional routing or libraries; an inventory scanning only `@RequestMapping`/`@PostMapping` will miss them. Management or actuator endpoints may use a **separate context path, port, or security chain** and must be reviewed according to how they are actually exposed.

Never assume every Spring Boot endpoint shares one `SecurityFilterChain` or CSRF matcher. Verify across environments, profiles, and deployment ports.

### 7.3. Multipart, Method Overrides, and Redirects

A file upload route `POST /files` can mutate state via browser forms/multipart payloads and still requires CSRF. If the app enables `HiddenHttpMethodFilter` or method overrides, verify which HTTP method the security filter actually sees and the relative filter ordering.

307/308 redirects can preserve HTTP method and body; audit full HTTP flows when clients are redirected between URLs. Never move state-changing actions onto GET just to dodge tokens.

### 7.4. WebSockets or Streaming

WebSocket handshakes normally use GET, so HTTP-method-based CSRF matchers do not cover actions occurring once the connection is open. If the handshake uses session cookies, enforce Origin checks and protocol-level authentication/authorization. STOMP/SockJS or brokered messaging may require dedicated connection/message protections. Never conclude "everything is protected" just because the GET handshake passed a chain.

## 8. Matrix-Testing New Endpoint Protection

Suppose the team just added `POST /web/reports/export` using browser sessions, with a handler returning 202 Accepted for valid export jobs.

| Test | Expected Chain | Expected Outcome |
|---|---|---|
| Export POST, valid user session, **missing CSRF** | Web fallback | Blocked by CSRF; no job created |
| Export POST, valid user session, **invalid token** | Web fallback | Blocked by CSRF |
| Export POST, valid user session, **valid token** | Web fallback | Passes CSRF, authorization, and validation |
| Export POST, anonymous with valid token | Web fallback | Rejected for insufficient auth/authz |
| Export GET (if no GET handler exists) | Web fallback | Must not create job; 404/405 or policy rejection |
| POST `/web/reports/export-extra`, missing token | Web fallback | Does not inherit other exemptions; requires fixture route |
| M2M POST, valid JWT + scope, no CSRF | Bearer chain | Proceeds |
| M2M POST, **valid session cookie only** | Bearer chain | Not authenticated via cookie |
| M2M POST, bad bearer + valid session cookie | Bearer chain | No fallback |
| Valid webhook POST, no CSRF, valid signature | Web fallback + exemption | Verifier allows processing |
| Webhook POST, no CSRF, invalid signature | Web fallback + exemption | Verifier rejects; no side effects |
| PUT on webhook path, no CSRF | Web fallback | Not exempt; blocked by CSRF |
| OPTIONS preflight | Path chain + CORS | Valid CORS; not mistaken for CSRF |
| New route behind reverse proxy | Post-rewrite chain | Matches design behavior at public URL |

**One 403 test cannot prove CSRF works.** A 403 can come from `denyAll` or missing authorities, while a nonexistent route might be blocked by CSRF before returning 404. Combine tests with valid tokens, valid payloads, real registered handlers, and side-effect assertions.

### 8.1. Servlet: Testing a New POST Endpoint with MockMvc

The examples below assume the Spring Security filter chain is wired into `MockMvc`, a `POST /web/reports/export` handler exists, user `alice` has `ROLE_USER`, and the controller returns 202 for valid input.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void newExportEndpointWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/web/reports/export")
            .with(user("alice").roles("USER"))
            .contentType("application/json")
            .content("{\"format\":\"csv\"}"))
        .andExpect(status().isForbidden());
}

@Test
void newExportEndpointWithInvalidCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/web/reports/export")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken())
            .contentType("application/json")
            .content("{\"format\":\"csv\"}"))
        .andExpect(status().isForbidden());
}

@Test
void newExportEndpointWithValidCsrfCanProceed() throws Exception {
    mockMvc.perform(post("/web/reports/export")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"format\":\"csv\"}"))
        .andExpect(status().isAccepted());
}
```

The positive test condition is critical: if `anyRequest().denyAll()` is present and you **forget the authorization rule for the new route**, the valid-token test will still return 403. That proves authorization wasn't granted yet, not that the endpoint operates safely. Register both the authorization rule and passing positive tests before accepting the endpoint.

**Never use `with(user())` to test cookie fallback on a bearer-only chain.** That post-processor injects mocked authentication into the test, bypassing session-loading behavior. For cookie-only tests, establish a real logged-in browser session, confirm the web chain accepts it, then send that exact session/cookie to the M2M route without a bearer token; it must be rejected.

### 8.2. Reactive: Same Invariants with WebTestClient

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void newReactiveExportWithoutCsrfIsRejected() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/web/reports/export")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"format\":\"csv\"}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void newReactiveExportWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/web/reports/export")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"format\":\"csv\"}")
        .exchange()
        .expectStatus().isAccepted();
}
```

As in Servlet, provide a real handler in the fixture, matching permissions, and an assumed 202 response. Add a negative test sending a valid `WebSession` without a bearer token to the M2M route to verify `NoOpServerSecurityContextRepository` and custom WebFilters block cookie fallback.

### 8.3. Testing "No Route Falls Outside Chains"

With multiple security chains, tests should verify:

- New web routes enter the web fallback and trigger its CSRF matcher.
- New M2M routes enter the bearer chain and **hit `denyAll` until a scope rule is approved**.
- Webhook routes with wrong methods/paths fall into the fallback rather than inheriting the exemption.
- Admin, diagnostic, Actuator, and functional routes enforce proper authentication/authorization.
- No cookie-using endpoint enters a CSRF-disabled chain.
- New routes do not match `web.ignoring` patterns.
- Responses expected to traverse Spring Security emit configured security headers, without treating a single header as sole proof.

For stronger assurance, generate a **canonical endpoint inventory** from Spring MVC/WebFlux application mappings and diff it against a PR-reviewed policy manifest. Endpoint discovery can run in tests/CI, without relying solely on annotations since functional routes and management endpoints exist outside annotation scans.

## 9. Diagnosing Failures Before Concluding an Endpoint Escaped Protection

### 9.1. New Endpoint Returns 403 Without a CSRF Token

This may be **correct behavior** for a cookie-based web route using an unsafe method—or it could be an authorization 403. Retry with the same user, payload, and a valid token: if it reaches the handler, the original failure was likely CSRF; if it stays 403, trace the exception source via logs.

### 9.2. New Endpoint Does Not Return 403 When Missing a Token

Inspect:

1. Is the method GET/HEAD/OPTIONS/TRACE? Does it have semantically wrong side effects?
2. Which chain did the request enter? Did it hit a `csrf.disable()` chain or miss all chains?
3. Did `requireCsrfProtectionMatcher(...)` omit the route/method?
4. Did `ignoringRequestMatchers(...)` or `web.ignoring()` match an overly broad wildcard?
5. Is the endpoint genuinely bearer-only, or does the server still accept session/JWT cookies?
6. Did the test inadvertently omit the Spring Security filter chain?

If the endpoint uses browser cookies and has side effects, do not merge until CSRF enforcement is proven.

### 9.3. 404/405 Responses Do Not Prove a Route Is Protected

A test POSTing to a path **without a registered handler** may return 404 or 405, which proves nothing about CSRF on the intended endpoint. Conversely, the CSRF filter may reject an unsafe request before the framework ever resolves 404/405.

Ensure the route is registered, the payload is valid, and a positive valid-token test actually reaches the handler. For lookalike paths, provide controlled fixture routes to test matcher boundaries rather than relying on missing-route responses.

### 9.4. Bearer Client Gets CSRF 403 or Login Redirect

Machine-client requests can fall into the browser chain due to wrong path matchers, wrong `@Order`, or reverse proxy rewrites. Check chain selection logs, verify the JWT decoder and entry point, and fix chain scoping rather than disabling CSRF in the browser fallback.

### 9.5. Browser POST Succeeds Without Token After Adding an M2M API

The bearer chain matcher may be broader than intended—e.g., `/api/**` swallowing browser APIs. If the bearer chain allows cookie fallback, browsers can authenticate without CSRF. Split routes, remove fallback, and add cookie-only and bad-bearer + valid-cookie tests.

### 9.6. CORS Preflight Fails While curl POST Works

CORS is enforced by browsers; `curl` ignores CORS. `OPTIONS` preflights typically carry no bearer/session and require no CSRF by default, yet authentication or missing CORS handlers can reject them. Configure allowed origins, methods, headers, and credentials properly without reckless wildcards.

### 9.7. Unusual Path Rejected Before Security Matchers

In Servlet, `StrictHttpFirewall` can reject unusual encodings or methods before CSRF matchers run. `X-Forwarded-*` headers or servlet mappings can also alter path shapes. Identify the exact rejecting component and server-received path before relaxing firewall rules just to let requests reach matchers.

## 10. Making This Check a PR and CI Habit

A practical workflow when adding or modifying endpoints:

### Step 1 — Flag HTTP Surface Changes

In PRs, explicitly note new routes, HTTP method changes, credential changes, enabling cookies on previously bearer-only APIs, adding wildcards, or adding security chains. Require security review if a route sits under an existing exempt/ignored prefix.

### Step 2 — Update the Policy Map

For each method–path, record the selected chain, authentication mechanism, authorization/scopes, and CSRF requirement. Document concrete reasons for every exemption, never citing "REST/stateless" as justification.

### Step 3 — Update Positive/Negative Tests

At minimum for browser POSTs: missing token, invalid token, valid token with an authorized principal, plus side-effect assertions. For bearer-only: valid/invalid/missing-scope JWTs, valid cookie-only, and bad bearer + cookie. For webhooks: valid/invalid signatures, replays, and lookalike paths/methods.

### Step 4 — Audit Non-Annotation Routes

Collect routes from MVC/WebFlux mappings, functional definitions, GraphQL operations, and management endpoints as supported by your test tooling. Flag routes lacking a reviewed policy, never auto-allowing paths just because they start with `/public`.

### Step 5 — Run Smoke Tests Behind Production-Like Proxy/Config

Verify context paths, servlet mappings, reverse proxy rewrites, forwarded headers, and security chain selection. Verify security headers/CORS on routes that need them. Never treat direct controller unit tests as proof that filter chains ran.

### Step 6 — Fail Closed When Unverified

If an endpoint lacks an approved authorization rule and CSRF assessment, keep it `denyAll` or out of production until verified. Never resolve 403 errors with global `csrf.disable()` or `/api/**` exemptions.

**Suggested CI gate:** A new state-changing route cannot merge without a documented policy entry and tests covering missing/invalid/valid CSRF or a verified independent authentication contract.

## 11. Scenario Exercise

An application currently defines:

```java
@Bean
@Order(1)
SecurityFilterChain api(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**")
        .csrf(csrf -> csrf.disable())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain web(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated());
    return http.build();
}
```

The team adds:

- `POST /api/web/profile`: SPA using session cookies; another filter in the system supports sessions for APIs.
- `POST /api/mobile/orders`: mobile using bearer JWTs.
- `POST /web/reports/export`: form-logged-in user creating an export job.
- `GET /web/jobs/42/stop`: GET that actually stops a job.
- `POST /integrations/payment-events`: payment provider sending signed webhooks.

**Question:** Which endpoints are at risk, and what tests should be added?

**Answer Analysis:**

1. `POST /api/web/profile` matches the `/api/**` chain with CSRF disabled. If the server accepts session cookies here, that is a latent vulnerability. Move `/api/web/**` into the CSRF-enabled browser chain or change the auth architecture; never blanket-exempt `/api/**`.
2. `POST /api/mobile/orders` can live in a bearer-only chain, yet requires explicit JWT scopes/authorities and tests for missing bearer and cookie fallback.
3. `POST /web/reports/export` enters the web fallback and requires a CSRF token by default; add tests for missing/invalid/valid tokens and export authorization roles.
4. `GET /web/jobs/42/stop` violates HTTP semantics by mutating state; move to an appropriate POST/DELETE requiring CSRF if session-authenticated.
5. `POST /integrations/payment-events` needs an exact exemption **only if** verified by signature/timestamp/replay checks, with authorization permitting access to the verifier. Do not add a broad `/integrations/**` exemption.
6. Add tests confirming chain selection, lookalike routes, different methods, and gateway paths if applicable.

**Key review takeaway:** A new controller working properly does not mean it is safely protected. Prove **right chain + right CSRF + right authentication/authorization + right business behavior**.

## 12. Lesson Completion Checklist

- [ ] Every new endpoint has its method, route, side effects, client, and credentials inventoried.
- [ ] The **first** chain matching each request is confirmed, including `@Order` precedence and fallback behavior.
- [ ] No new route falls outside every `SecurityFilterChain`/`SecurityWebFilterChain`.
- [ ] No cookie-authenticated endpoint matches a CSRF-disabled chain or ignored pattern.
- [ ] Mandatory CSRF matchers cover unsafe methods on browser-session routes.
- [ ] Every CSRF exemption is scoped by method + path with a verified independent authentication contract.
- [ ] `permitAll` is never treated as a CSRF exemption; `web.ignoring()` is never used to fix POST errors.
- [ ] GET/HEAD endpoints perform strictly safe actions per HTTP semantics.
- [ ] Bearer-only APIs allow no session/cookie/Basic auth fallback; tokens and scopes are validated.
- [ ] Webhooks enforce signatures, timestamps, anti-replay, idempotency, and event-level authorization.
- [ ] Tests cover browser POSTs with missing/invalid/valid tokens using real handlers and principals.
- [ ] Negative tests cover lookalike methods/paths, multiple security chains, and fallback policies.
- [ ] Coverage includes GraphQL/RPC, functional routes, actuators, and WebSockets where used.
- [ ] Tests traverse real Spring Security filters rather than calling controllers directly.
- [ ] Post-proxy/context-path routing, CORS, headers, and firewall behavior are verified where applicable.
- [ ] 401/403/404/405/302 responses are diagnosed from real filters/handlers, not guessed from status codes alone.
- [ ] CI/PR checks require policy records and regression tests whenever routes or credentials change.
- [ ] Exemptions have owners and must be re-reviewed when expanding endpoints or clients.

**Remember:** **A new endpoint changes your protection scope—it is not just a new URL.** Verify it enters the right security chain, uses the right CSRF matcher, inherits no unintended exemptions, and enforces authentication/authorization matching its real contract. Across both Servlet and Reactive stacks, positive/negative testing and fail-closed fallbacks catch unprotected endpoints before they ship as production vulnerabilities.
