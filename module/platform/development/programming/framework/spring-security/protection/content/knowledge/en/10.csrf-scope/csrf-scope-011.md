# Documenting Assumptions and Writing Regression Tests for Every Exemption

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to the HTTP firewall and session protection across both Servlet and Reactive stacks.  
> **Focus:** Every CSRF exemption must carry **verifiable safety assumptions**, **exact scope**, **positive and negative regression tests**, and **an owner responsible for re-evaluation**. Never treat an exemption as permanently valid simply because requests currently succeed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write a **CSRF exception record** documenting endpoint, method, client, credentials, browser assumptions, compensating defenses, and allowed scope.
2. Distinguish **CSRF exemptions**, **authorization decisions**, and **bypassing the entire security chain**; avoid misusing `permitAll` or `web.ignoring()` as flawed justifications.
3. Design **negative/positive** tests proving exemptions match exact URLs and methods without stripping protection from session/cookie endpoints.
4. Verify that bearer-only APIs allow no cookie fallback, webhooks enforce signature/anti-replay checks, and browser forms still require CSRF tokens.
5. Author equivalent Servlet/MockMvc and Reactive/WebTestClient examples while distinguishing security matchers from CSRF matchers.
6. Integrate regression tests into CI and specify clear triggers to re-evaluate exemptions: adding endpoints, changing token storage, adding browser clients, or changing proxies or security chains.
7. Diagnose false positives when testing 401/403/404/405, CORS, CSP/security headers, and sessions rather than claiming "CSRF is tested" from a single status code.

**Core message:** A CSRF exemption is **a conditional decision**, not a static snippet of configuration. When conditions change while the exemption stays intact, vulnerabilities can emerge even if nobody touches `csrf(...)`.

## 2. Starting from Default Protection Principles

CSRF (Cross-Site Request Forgery) is the risk that an untrusted origin causes a **victim's browser** to send a state-changing request to the server carrying credentials **automatically attached** by the browser. Session cookies, JWTs in cookies, and certain browser-cached credential mechanisms all require evaluation.

In Spring Security with CSRF enabled, the default matcher does not require tokens for `GET`, `HEAD`, `OPTIONS`, and `TRACE`; unsafe methods such as `POST`, `PUT`, `PATCH`, and `DELETE` require a valid token unless exempted. Consequently, an exemption must answer **why this specific request does not need browser intent proof**, rather than merely stating "the client got a 403 error."

### 2.1. The Client Model Determines CSRF Needs

| Request Type | Credentials Actually Accepted by Server | CSRF Assessment |
|---|---|---|
| Browser form/SPA/BFF | Session cookie | **Keep CSRF** for state-changing methods |
| SPA using JWT in cookie | Cookie containing JWT | **Still carries CSRF risk** |
| Native app/CLI | `Authorization: Bearer` explicitly attached by client, no cookie fallback | Can exempt/disable CSRF on a verified bearer-only chain |
| Machine-to-machine webhook | Independent HMAC/signature or mTLS, no session/cookie fallback | Can exempt exact method/path; must verify source and replay |
| Public form `POST /register` | Anonymous, yet submitted from browser | Normally **keep CSRF**, even though authorization is `permitAll` |
| Endpoint using both session and bearer | Server accepts **either** cookie **or** bearer | Do not exempt CSRF across the whole route merely for having a bearer branch |
| Truly read-only GET | No state change | No CSRF needed under default matcher, yet still needs proper authorization |

**Two non-equivalents:** JWT is a token format, not proof a request is free from CSRF; `SessionCreationPolicy.STATELESS` does not guarantee the backend won't read JWTs from cookies via a custom resolver.

### 2.2. Which Configurations Count as Exemptions?

In Servlet, a request can be exempted from tokens via `csrf.ignoringRequestMatchers(...)`. In WebFlux, you can define `requireCsrfProtectionMatcher(...)` to preserve default rules while excluding exact requests with independent contracts. A dedicated bearer-only security chain can disable CSRF **within that chain**.

Conversely:

- `permitAll` is an **authorization** decision and does not turn off CSRF.
- `authenticated`/`hasAuthority` does not replace CSRF, because valid user cookies can be sent automatically by browsers.
- `csrf.disable()` on a mixed chain strips protection far more broadly than a targeted exemption.
- `web.ignoring()` in Servlet skips the chain's Spring Security filters for matching requests—not just CSRF—potentially dropping authentication, authorization, and Spring Security headers.

A request can enter the right chain and be CSRF-exempt, or receive `permitAll` and still require CSRF. **Test both dimensions.**

## 3. Exception Record: Minimum Documentation Required

Maintain a reviewed record alongside configuration code or in an architecture/ADR document linked to tests. No extra YAML needs to be created in this lesson module; the table below is a **content template to document**, not a request to generate new files.

| Field | What to Record |
|---|---|
| Exception ID | Stable identifier, e.g., `CSRF-EX-014` |
| Owner | Team, reviewer, contact channel on changes |
| Purpose | Business reason the endpoint must accept requests without a CSRF token |
| Method + route | E.g., **only** `POST /integrations/payment-events`, never broad `/integrations/**` |
| Security chain | First matching chain, `@Order`, chain-selection matcher, fallback |
| Client | Third-party webhook, native app, backend service, etc. |
| Accepted credentials | HMAC signature; bearer header; mTLS; presence/absence of cookies/sessions |
| Browser assumption | Browser has no auto-sent credential accepted by the server on this endpoint |
| Compensating controls | HMAC over raw body; JWT signature/issuer/audience/scope; anti-replay/idempotency |
| Permission boundaries | Tenant, subject, resource, event type, ownership |
| Dependent inputs | Secret rotation, provider protocol, reverse proxy routes, token storage |
| Positive tests | Valid request without CSRF token reaches business logic exactly once |
| Negative tests | Bad signature; missing bearer; cookie-only; lookalike method/path; browser POST missing CSRF |
| Evidence | Links to test suite, review/ADR, controlled trace/logs, and verification date |
| Approval & review date | Decision timestamp, scheduled date or triggers for re-review |
| Revocation conditions | Adding cookie auth, switching clients, altering chains, changing callbacks, missing tests |
| Exemption status | Proposed / Approved / Deprecated; never assumed valid indefinitely |

Records must never contain secrets, bearer tokens, raw session cookies, personal data, or sensitive payloads. **An exception ID does not replace tests.** It helps reviewers see **what must stay true** for tests and configs to remain meaningful.

### 3.1. Concrete Record Template: Payment Webhook

```yaml
# Documentation illustration, NOT a lesson metadata file.
exceptionId: CSRF-EX-PAY-001
owner: payment-platform
scope:
  methods: [POST]
  path: /integrations/payment-events
  chain: browser-fallback
client: payment-provider-server
acceptedCredential: "HMAC header; no cookie/session fallback"
assumptions:
  - "Requests are never authenticated via browser session/cookies"
  - "Signature covers raw body strictly per provider protocol"
  - "Timestamp and event ID are checked against replay"
  - "POST route is unique; PUT and subpaths are not exempt"
compensatingControls:
  - "Reject invalid or missing signatures before any side effects"
  - "Verify tenant/order/amount and idempotency"
tests:
  positive: "signed request, no CSRF token -> processed exactly once"
  negative: "bad signature, expired timestamp, duplicate event, PUT, adjacent path"
reviewTriggers:
  - "Webhook provider, signing contract, or secret rotation changes"
  - "Adding /integrations/** routes or introducing cookie auth to the chain"
  - "Proxy rewrite or session mechanism changes"
```

**Runtime-verifiable assumption:** Never merely write "webhook does not use cookies"; include a test sending a request **with a valid session cookie and missing/bad signature** proving the handler still rejects it. If a future refactor allows sessions in place of signatures, the old exemption loses its basis.

### 3.2. Concrete Record Template: Bearer-Only API

```yaml
exceptionId: CSRF-EX-M2M-002
owner: api-security
scope:
  methods: [POST, PUT, PATCH, DELETE]
  pathPrefix: /api/m2m/
  chain: bearer-only
client: mobile-cli-service
acceptedCredential: "Authorization: Bearer access token only"
assumptions:
  - "No session cookie, JWT cookie, Basic, or remember-me fallback"
  - "JWT signature, issuer, audience, expiry, and scopes are validated"
  - "Bearer-only chain is selected ahead of browser fallback"
compensatingControls:
  - "Per-method/route scope and resource authorization"
  - "Business-appropriate rate limits and idempotency"
tests:
  positive: "JWT with valid scope, no CSRF token -> allowed"
  negative: "valid session cookie without bearer -> rejected"
  negative2: "bad bearer + valid session -> rejected"
  negative3: "JWT missing scope -> rejected"
reviewTriggers:
  - "Adding browser clients, BFF, or storing tokens in cookies"
  - "Modifying securityMatcher, JWT resolver, or session filters"
```

The second record covers a **bearer-only chain**, unlike a narrow method/path webhook exemption. If `/api/m2m/**` later adds an endpoint for cookie-using browsers, the "bearer only" assumption breaks and route/chain structure must be adjusted before enabling it.

## 4. Turning Assumptions into Testable Invariants

Reject vague statements like "this is an internal API," "webhooks are safe," "it's stateless," "REST returns JSON," or "CORS is enabled." Convert them into assertions **falsifiable by concrete requests**.

| Assumption | Falsifying Test | What Must Be Proven |
|---|---|---|
| Only webhook POST is exempt | Send PUT to same path, POST to subpath, POST to lookalike path | Does not inherit CSRF exemption |
| Webhook trusts only signatures | Send modified body or forged signature | Rejected before altering data |
| Cookies cannot bypass webhook | Send valid session cookie with bad signature | Does not bypass verifier |
| No webhook replay | Resend valid event ID/signature | No repeated side effects |
| M2M accepts only bearer | Send valid session cookie without bearer | Rejected by authentication |
| No fallback on bad bearer | Send bad bearer with valid session cookie | Rejected without falling back to cookie |
| Scopes are enforced | Send valid JWT lacking `orders.write` | Rejected by authorization |
| Browser POST needs CSRF | Valid session, POST with missing or wrong token | Rejected by CSRF |
| Valid browser POST succeeds | Valid session, right token, authorized | Clears CSRF to business logic |
| Exemption does not leak into `/api/**` | Web POST in `/api/web/**` without CSRF | Still blocked |
| Every route has a chain | Add new route outside specialized matchers | Governed by fallback chain |
| Proxy does not skew matchers | Send URL through proxy with real path rewrite | Policy still matches accurately |
| Headers are not accidentally dropped | Check configured headers on public/ignored routes | Security headers appear as designed |

**One negative test is not enough.** If `POST /register` returns 403 without a token yet also returns 403 with a valid token due to `denyAll`, you have not proven CSRF enforcement. Pair **negative and positive tests with the same user/permissions and payload**, varying only the token.

### 4.1. Minimum Request Matrix per Exemption

Suppose a new route `POST /integrations/payment-events` is added:

| Request | CSRF per Design | Correct Response / Side Effect |
|---|---|---|
| Webhook POST, valid signature & timestamp, **no CSRF token** | Exempt | Verifier passes; processed validly once |
| Webhook POST, bad signature, **no CSRF token** | Exempt | Rejected by verifier; no processing |
| Webhook POST, valid signature, expired timestamp | Exempt | Rejected by anti-replay/freshness check |
| Webhook POST, duplicate event ID | Exempt | Idempotent; no duplicate side effect |
| Webhook POST, valid session cookie only | CSRF-exempt, yet **not session-authenticated** | Rejected for missing signature |
| PUT on webhook path, no token | **Not exempt** | CSRF demands token before other steps |
| POST to `/integrations/payment-events/test`, no token | **Not exempt** | Does not hit CSRF exemption |
| POST `/web/orders`, valid session, no token | **Not exempt** | Rejected by CSRF |
| POST `/web/orders`, valid session, valid token | **Not exempt** | Proceeds to authorization and business logic |

Method/path negative tests are meaningful only when **that path is actually governed by the chain under test**. A 404 or 405 response does not prove CSRF enforcement on its own; security filters may block before routing. Verify the rejecting source in tests or use appropriate route fixtures.

## 5. How to Express Exemptions in Spring Security Servlet

In Servlet, express webhook exemptions using a **method AND path** matcher rather than exempting all of `/integrations/**` or `/api/**`.

### 5.1. Servlet Config with Dedicated Bearer Chain and CSRF Fallback

The example below illustrates two groups:

- `/api/m2m/**` accepts only bearer headers, verified to have zero cookie fallback.
- Browser fallback requires CSRF on unsafe methods, **exempting only the exact webhook POST**.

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
SecurityFilterChain bearerApi(HttpSecurity http) throws Exception {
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
SecurityFilterChain browserAndWebhook(HttpSecurity http) throws Exception {
    // Contract CSRF-EX-PAY-001:
    // POST /integrations/payment-events only, independent HMAC,
    // no cookie/session fallback; regression tests mandatory.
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
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults());

    return http.build();
}
```

**Reading this two-tier configuration:**

1. `securityMatcher("/api/m2m/**")` on the higher-priority chain selects the M2M zone; `csrf.disable()` applies **only within that chain**, never to the browser fallback.
2. The browser fallback defines no separate `securityMatcher`, so it handles remaining requests including the webhook.
3. `ignoringRequestMatchers(paymentWebhookPost)` excludes only **exact-route POST** from CSRF token checks, leaving `PUT` and subpaths protected.
4. `requestMatchers(paymentWebhookPost).permitAll()` only permits the webhook to reach the signature-verifying controller/filter. **Without a valid signature, no data may be modified.**
5. `POST /register` is `permitAll` for authorization yet still requires a CSRF token under the default matcher.
6. `getServletPath()` follows servlet mappings. If your app uses a context path or reverse proxy rewrite, test the internal path actually observed by the matcher.
7. `JwtDecoder`/issuer beans and form-login auth providers are omitted here and must be configured in a real app.

**Note on CSRF token repositories:** If the browser client is an SPA using session cookies, provide a token issuance/submission flow matching `CsrfTokenRepository`/`CsrfTokenRequestHandler`, including Spring Security's deferred and masked/XOR tokens where applicable. Never disable CSRF just because an SPA doesn't send the right header yet.

### 5.2. Concise Note Beside Matcher, Full Record Where Reviewable

A comment like "`// ignore csrf for webhook`" lacks **essential context**. Good comments point to the exception ID, credential contract, and tests; the full record holds the owner, assumptions, and rationale.

Example:

```java
// CSRF-EX-PAY-001: HMAC over raw body + timestamp/event ID;
// no cookie auth accepted; tests: PaymentWebhookSecurityIT.
// Re-audit if adding callbacks or changing gateway paths.
csrf.ignoringRequestMatchers(paymentWebhookPost);
```

This snippet illustrates **how to write the comment**, not advice to paste an isolated DSL line where no `csrf` variable exists. In real code, place the comment inside the appropriate lambda configuration.

## 6. Expressing Exemptions in Reactive WebFlux

WebFlux uses `SecurityWebFilterChain`, `ServerWebExchangeMatcher`, and `CsrfWebFilter`. Never transplant Servlet `RequestMatcher` directly onto `ServerHttpSecurity`.

WebFlux example maintaining the same bearer-only and browser fallback zones as Servlet:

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
SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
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
SecurityWebFilterChain browserAndWebhook(ServerHttpSecurity http) {
    ServerWebExchangeMatcher requireCsrf = exchange -> {
        HttpMethod method = exchange.getRequest().getMethod();
        String path = exchange.getRequest()
            .getPath().pathWithinApplication().value();

        boolean safeMethod =
            method == HttpMethod.GET
                || method == HttpMethod.HEAD
                || method == HttpMethod.OPTIONS
                || method == HttpMethod.TRACE;

        // CSRF-EX-PAY-001: exact callback POST only.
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
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

Calling `requireCsrfProtectionMatcher(...)` **replaces the CSRF requirement matcher**, so it must accurately preserve the intended set of safe methods. If a boolean mistake accidentally returns `notMatch()` for all `POST` requests, the exemption leaks everywhere; regression tests must catch that.

`NoOpServerSecurityContextRepository` stops the bearer chain from loading/saving security contexts via `WebSession`, yet **does not automatically neutralize custom WebFilters that read cookies**. Cookie-only tests with a valid `WebSession` remain mandatory.

## 7. Testing Servlet with MockMvc: Negative/Positive & Exemption Bounds

For every exemption, tests must traverse **the real Spring Security filter chain**. Unit tests calling controllers directly do not verify CSRF matchers.

The code snippets below are **test structure templates**, assuming a `MockMvc` bean wired with Spring Security plus matching test fixture controllers and services. Positive status codes depend on handler contracts; adjust 201/204 expectations to match your real app.

### 7.1. Browser Forms: Proving Exemptions Do Not Leak

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void browserOrderWithoutCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/web/orders")
            .with(user("alice").roles("USER"))
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void browserOrderWithWrongCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/web/orders")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken())
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void browserOrderWithValidCsrfCanProceed() throws Exception {
    mockMvc.perform(post("/web/orders")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

The positive test proves a request clears CSRF and reaches business logic when the principal is authorized. If all three requests return 403, never claim tests prove CSRF: `denyAll` or the controller might be returning 403.

### 7.2. Webhooks: Tokenless Requests Reach Verifier, Forgeries Never Hit Business Logic

Positive tests must generate a valid HMAC signature **matching the contract fixture** using a controllable clock and fresh event. Negative tests must intentionally break **a single condition** to isolate causes.

```java
// Fixture assumes signHook(body, timestamp, testSecret)
// and current time using a fixed Clock in the verifier.
@Test
void signedWebhookDoesNotRequireCsrfToken() throws Exception {
    byte[] rawBody =
        "{\"id\":\"evt_101\",\"type\":\"payment.completed\"}"
            .getBytes(java.nio.charset.StandardCharsets.UTF_8);

    mockMvc.perform(post("/integrations/payment-events")
            .contentType("application/json")
            .content(rawBody)
            .header("X-Hook-Timestamp", testTimestamp)
            .header("X-Hook-Signature",
                signHook(rawBody, testTimestamp, testSecret)))
        .andExpect(status().isNoContent());

    // Beyond status: assert event recorded and side effect occurred once.
}

@Test
void forgedWebhookIsRejectedWithoutSideEffect() throws Exception {
    byte[] rawBody = "{}".getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

    mockMvc.perform(post("/integrations/payment-events")
            .contentType("application/json")
            .content(rawBody)
            .header("X-Hook-Timestamp", testTimestamp)
            .header("X-Hook-Signature", "invalid"))
        .andExpect(status().isUnauthorized());

    // Assert service did not apply the unverified event.
}
```

`testTimestamp`, `testSecret`, `signHook`, and the handler are hypothetical test fixtures not built into the framework. For real providers, sign **raw bytes** strictly per their specification. Never parse and re-serialize JSON before signing if the contract requires raw bodies.

Beyond these two tests, also verify:

- POST with the same body but a signature generated for a different body; must be rejected.
- Expired or unreasonably future timestamp; must be rejected.
- Re-sending an already processed event ID; must not repeat side effects.
- Valid session cookie with missing or invalid signature; must be rejected.
- PUT to same path and POST to lookalike path `/integrations/payment-events/test`: must not be exempt.
- Browser POST with cookie but no CSRF token: must continue to be blocked by CSRF.

**Often overlooked detail:** A 401 on an invalid signature does not prove the CSRF exemption matched if `CsrfFilter` could fail with 403 first; you need the valid-signature, tokenless positive test reaching the handler.

### 7.3. Bearer API: Valid JWT and Cookie Fallback

Mock JWT tests can verify CSRF/authorization:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

@Test
void bearerOnlyOrderWithJwtDoesNotNeedCsrfToken() throws Exception {
    mockMvc.perform(post("/api/m2m/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write")))
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

`jwt()` mocks authentication; it **does not prove** `JwtDecoder` verifies signatures, issuer, audience, and expiry. Add integration tests using real signed tokens and the complete auth filter chain.

To prove zero cookie fallback:

1. Log in through a real browser session flow in tests to obtain a **valid session/cookie**.
2. Verify that session accesses a protected browser endpoint.
3. Call `POST /api/m2m/orders` using that same cookie/session with no bearer token; assert rejection.
4. Call again with an invalid bearer token + valid cookie; assert rejection.
5. With a valid real JWT and required scope, the request succeeds; an insufficient-scope JWT is rejected.

**Never use `with(user("alice"))` to test cookie fallback**: it injects authentication directly and can mask cookie-reading auth paths on the server. Likewise, never use random bogus cookies; an invalid cookie failing proves nothing about **valid cookies**.

### 7.4. Method and Path Tests: Do Not Rely on 404

If a route has no PUT handler, a tokenless `PUT /integrations/payment-events` may be blocked by the CSRF filter ahead of routing or return 405 if CSRF were off. Observing 405 alone is not enough to prove whether a matcher matched.

To verify the boundary properly, register test-only handlers for lookalike methods/paths in integration tests, ensure the full filter chain executes, and assert 403 when missing a token vs. proceeding with a valid token and authentication. Testing nonexistent routes only tests routing, not CSRF boundaries.

## 8. Testing Reactive with WebTestClient

For `WebTestClient`, bind the application's `SecurityWebFilterChain`. Testing with `mockUser` or `mockJwt` is handy for isolating CSRF/authorization, yet real token/cookie and auth-resolver tests are still required.

### 8.1. Browser POSTs Still Require Tokens

```java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveBrowserPostWithoutCsrfIsForbidden() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveBrowserPostWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

Any new browser POST added under `/api/web/**` must have the same test pair, especially when transitioning from a bearer-only system.

### 8.2. Reactive Bearer-Only: No CSRF Required, JWT Required

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void reactiveBearerOnlyPostDoesNotNeedCsrf() {
    webTestClient.mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.write")))
        .post().uri("/api/m2m/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

`mockJwt()` does not replace real JWT decoder tests. Testing with a **genuinely authenticated `WebSession`** without a bearer token and bad bearer + valid cookie verifies that `NoOpServerSecurityContextRepository` and custom WebFilters allow no session fallback.

### 8.3. Reactive Webhooks: From CSRF Matcher to Verifier

For `POST /integrations/payment-events`, write `WebTestClient` tests proving a valid signature without a CSRF token reaches the verifier, bad signatures are rejected, and duplicate events do not repeat effects. Crucially, never write a verifying WebFlux filter that consumes the reactive body stream without caching/propagating it properly so the controller can still read it—and the verifier must inspect **the exact bytes required by contract**.

## 9. From Individual Tests to a CI Regression Matrix

An exception record is trustworthy only when its tests run **whenever a change could invalidate its assumptions**.

### 9.1. Layered Testing Strategy

| Layer | Purpose | Risk If Missing |
|---|---|---|
| Matcher unit tests | Verify exact boolean method/path logic | Wildcard bugs accidentally covering other POSTs |
| Security integration tests | Traverse real Spring Security filters | Misses wrong chains, disabled CSRF, or auth fallback |
| Controller/handler tests | Ensure rejection before side effects | Exemption works, yet verifier is missing or bypassed |
| Token/crypto integration tests | Real JWT decoder, HMAC over raw body, timestamps, replay | Mock auth masks real verification bugs |
| E2E browser tests | SameSite, CORS, cookies/sessions, CSRF header/token lifecycle | Server tests pass while real browsers break or weaken security |
| Deployment smoke tests | Reverse proxies, context paths, forwarded headers, TLS | Internal paths differ, causing matcher mismatches |

Not every exemption needs identical test counts across models, yet **no safety assumption may lack verifying tests**.

### 9.2. Defining a CI Gate

A practical CI gate requires for every matcher or route change:

- An exemption record with ID and owner exists.
- Method/path/chain in the record matches actual configuration and runtime requests.
- A **positive test** proves permitted clients succeed without a CSRF token when validly exempted.
- **Negative tests** prove forged credentials, lookalike routes, and other methods fail.
- Tests protect **neighboring browser endpoints** from losing CSRF.
- No new route falls outside fallback security chains or into `web.ignoring()`.
- No code switches bearer-only endpoints to cookie auth without re-evaluating the record.
- Tests run on Servlet/WebFlux matching each module's stack; run both if the app uses both.
- Gateway/cookie/origin changes include appropriate E2E or smoke tests.

"Green test suite" means nothing if tests fail to exercise the exemption's assumptions. Verify the **mapping between exception IDs and test cases** during review.

### 9.3. Traceable Test Naming Example

```text
CSRF-EX-PAY-001
  signedWebhookWithoutCsrfIsAccepted
  webhookWithInvalidSignatureIsRejected
  webhookReplayedEventIsIdempotent
  webhookWithBrowserSessionButNoSignatureIsRejected
  putOnWebhookPathStillRequiresCsrf
  adjacentWebhookPathStillRequiresCsrf
  browserOrderStillRequiresCsrf

CSRF-EX-M2M-002
  bearerWithRequiredScopeDoesNotNeedCsrf
  bearerWithInvalidJwtIsRejected
  bearerWithMissingScopeIsRejected
  validBrowserSessionWithoutBearerIsRejected
  invalidBearerWithValidSessionIsRejected
  webRouteStillRequiresCsrf
```

Test names should state **the expected reason**, not just `returns403`. Link tests in the exception record and treat deleting or renaming those tests as a review trigger.

## 10. Changes That Force Re-Evaluating an Exemption

An exemption valid when written can become unsafe as the product grows. Key triggers:

| Change | Assumption at Risk | Required Action |
|---|---|---|
| Adding an SPA or BFF calling M2M endpoints | "No browser credentials" | Check for cookie auth; split browser routes/chains |
| Moving JWTs from headers to cookies | "Bearer-only" | Enable CSRF on cookie paths; test cookie-only and tokens |
| Adding refresh tokens in `HttpOnly` cookies | "All APIs are bearer" | Evaluate `POST /auth/refresh` separately; never blanket-exempt |
| Adding endpoints under `/integrations/**` | "All routes are signed webhooks" | Verify whether new paths/methods are exempted; narrow matchers |
| Changing webhook provider or signing protocol | "HMAC signs raw body with old secret" | Update verifier and test timestamps/replay |
| Changing `@Order` or security matchers | "Requests hit the intended chain" | Test first-match, fallback, and cookie/bearer routes |
| Adding custom auth resolvers/filters | "Zero cookie fallback" | Test invalid bearer + valid session |
| Adding form login, logout, or OAuth2 Login | "Chain uses no sessions" | Audit login/logout routes and CSRF token lifecycle |
| Changing reverse proxy, context path, servlet mapping | "Matchers see old paths" | Test public and internal URLs post-rewrite |
| Adding GraphQL/RPC/multipart endpoints | "All unsafe routes inventoried" | Evaluate POST mutations/uploads and session cookies |
| Changing CORS origins or cookie `SameSite` | "Browsers don't send unexpected credentials" | Browser tests, preflights, and CSRF tokens |
| Upgrading Spring Security versions | "DSL, matchers, token repositories act identically" | Review CSRF handlers, deferred tokens, integration tests |
| Changing CSP/HSTS/security headers | "Browser defenses still apply" | Test headers and XSS/CORS flows; never replace CSRF |
| Deleting/refactoring tests | "Assumptions remain verified" | Block merge or supply replacement tests |

Include periodic scheduled reviews per org policy, yet **event-driven reviews** matter more: credential or chain changes cannot wait until the next quarterly audit.

### 10.1. Conditions to Revoke an Exemption

An exemption must be revised or revoked when:

- The endpoint no longer serves strictly webhooks or bearer-only clients per the record.
- The server accepts session cookies or JWT cookies for authentication on the CSRF-exempt route.
- Proper HMAC/JWT verification or replay protection can no longer be demonstrated.
- Path/method changes make the matcher overly broad or inaccurate.
- The owner or regression tests no longer exist, leaving safety unverified.

When revoking an exemption, do not simply delete the rule and break clients. Design proper CSRF token issuance/submission for browsers or re-isolate routes/chains for server-to-server traffic, rolling out in a controlled manner.

## 11. Common False Positives When Testing CSRF

### 11.1. "POST Returned 403, So CSRF Works"

Not necessarily. `denyAll`, missing scopes, missing sessions, or business exceptions can also return 403. **Test with a valid token, matching user/permissions, and valid payload** to prove requests reach the handler once CSRF passes.

### 11.2. "Webhook PUT Returned 404, So the Exemption Is Bounded"

Insufficient. 404 may simply mean no route exists. `CsrfFilter` might have blocked prior to routing, or never been invoked. Use filter tracing or controlled route fixtures to verify the matcher accurately.

### 11.3. "With `permitAll`, the Webhook Needs No CSRF Exemption"

False. `permitAll` does not disable `CsrfFilter`/`CsrfWebFilter`. Adding authorization alone without exempting the webhook POST can trigger 403 for missing tokens before the verifier runs. Conversely, a CSRF exemption does not authenticate signatures.

### 11.4. "Stateless APIs Need No CSRF"

False when JWTs come from cookies: browsers still attach cookies automatically even if the backend uses no `HttpSession`. CSRF depends on **credential transport and server acceptance**, not REST/stateless labels.

### 11.5. "CORS Blocks Cross-Origin Calls, So No CSRF Is Needed"

CORS does not block all cross-site form POSTs and does not authenticate webhook senders. If the server authenticates via cookies, CSRF tokens or equivalent protections remain required. `OPTIONS` CORS preflights carry no credentials and need no CSRF by default; failed preflights do not prove broken CSRF.

### 11.6. "Seeing `X-Content-Type-Options` Proves the Right Security Chain Ran"

Headers can be added by a gateway or another chain. One header alone proves neither CSRF nor authorization ran. Verify chain selection, missing/invalid/valid tokens, and auth flows.

### 11.7. "`web.ignoring` Is a Lightweight CSRF Exemption"

False. It skips Spring Security filters for matching requests, including CSRF, authentication, authorization, and chain headers. For public endpoints, prefer `permitAll`. To exempt a webhook from CSRF, use a narrow matcher while retaining other layers.

### 11.8. "`mockJwt` and `mockUser` Are Enough to Test Cookie Fallback"

Those test helpers inject authentication directly. You must write integration tests sending **genuinely valid cookies/sessions** through the application's filter chain, not just synthetic security contexts.

### 11.9. "The Endpoint Has a CSRF Token, So No Business Checks Are Needed"

CSRF does not replace input validation, rate limits, authentication, authorization, or resource ownership checks. For webhooks, valid signatures still require tenant/order checks, state machines, idempotency, and replay prevention. Passing CSRF never substitutes for those controls.

## 12. Scenario Exercise: An Exemption Expands After a Refactor

Initially, a development team wrote:

```java
http.csrf(csrf -> csrf.ignoringRequestMatchers(
    "/integrations/**", "/api/**"));
```

At that time, `/integrations/**` held only HMAC webhooks and `/api/**` held only backend clients sending bearer headers.

Three months later, another team added:

- `POST /integrations/admin/replay`: admin UI using session cookies.
- `POST /api/web/profile`: SPA using a JWT in an `HttpOnly` cookie.
- `POST /api/m2m/orders`: native app still using bearer headers.
- `POST /auth/refresh`: browser using a refresh token in a cookie.
- `POST /integrations/payment-events`: real signed webhook.
- `GET /orders/42/cancel`: new GET route that cancels an order.

**Task:** Draft exception records/re-review conditions, flag unfounded exemptions, and build a minimum test matrix.

**Answer Analysis:**

1. `POST /integrations/admin/replay` is exempted by `/integrations/**` despite using session cookies. Move it out of the webhook-exempt zone, enforce CSRF and admin permissions.
2. `POST /api/web/profile` is exempted by `/api/**` despite storing JWTs in cookies. Route it through the browser chain with CSRF tokens and user authorization.
3. `POST /api/m2m/orders` can live in a separate CSRF-off bearer-only chain if zero cookie fallback exists; JWT, scope, and authorization checks remain mandatory.
4. `POST /auth/refresh` does not get a free exemption just because "the API uses JWTs"; it uses ambient credentials and requires CSRF and token-rotation/lifecycle review.
5. `POST /integrations/payment-events` is exempted for exact method/path **once** HMAC, timestamp, replay, idempotency, and event permissions are proven.
6. `GET /orders/42/cancel` is an HTTP design bug: move order cancellation to an appropriate unsafe method and protect with CSRF if session-based.
7. Update exception records for the webhook and bearer-only chain: include owners, routes/chains, cookie assumptions, signature tests, cookie-only tests, and review triggers on client/auth changes.
8. Add tests for browser POSTs with missing/invalid/valid tokens, signed/forged/replayed webhooks, valid/bad/missing-scope bearer JWTs plus session-only calls, and lookalike methods/paths; assert side effects to prevent false positives.

**Proposed design:** `/integrations/payment-events` gets an exact exemption; `/api/m2m/**` gets an isolated bearer-only chain; `/api/web/**` and browser forms route through the fallback chain with CSRF. Eliminate the wildcards above as blanket excuses to skip CSRF.

## 13. Pre-Merge Exemption Review Checklist

- [ ] Every exemption has an **ID, owner, reviewer, and documented record**.
- [ ] Business rationale, client, method, path, chain, and server-accepted credentials are clearly stated.
- [ ] The "no cookie/session fallback" assumption is tested with a **valid browser session**, not just fake cookies.
- [ ] Webhook exemptions verify signatures over raw bodies per contract, timestamps, replay protection, and idempotency.
- [ ] Bearer-only exemptions verify JWT signatures, issuer, audience, expiry, scopes, and resource permissions.
- [ ] Exemptions bind exact methods/paths; wildcards are used only with matching contracts and broad tests.
- [ ] Zero browser endpoints using session/JWT cookies enter CSRF-off chains.
- [ ] CSRF stays enabled for browser forms/login/logout, GraphQL mutations, and unsafe methods with ambient credentials.
- [ ] `permitAll`, `csrf.disable()`, `ignoringRequestMatchers`, `requireCsrfProtectionMatcher`, and `web.ignoring` are never confused.
- [ ] First-matching chain, `@Order` precedence, and fallback behavior are verified.
- [ ] **Positive tokenless tests** prove exempted clients succeed with valid authentication/signatures.
- [ ] Negative tests cover invalid/missing credentials, timestamps/replays, lookalike methods/paths, and cookie fallback.
- [ ] **Negative + positive tests** cover browser POSTs with missing/invalid/valid tokens.
- [ ] Tests run through Spring Security filters rather than calling controllers directly.
- [ ] Side effects are verified: forged requests alter no data, valid requests process exactly once.
- [ ] Isolated 403/404/405 statuses are never treated as sole proof; traces/fixtures distinguish rejection sources.
- [ ] URLs behind reverse proxies/context paths and CORS preflights are tested where needed.
- [ ] Security headers, CSP, HSTS, HTTP firewall, and sessions are evaluated in their respective roles.
- [ ] Tests carry the exception ID, run in CI, and have owners maintaining them across refactors.
- [ ] Records specify revocation/re-review triggers for token storage changes, added browsers, auth filter changes, or route changes.
- [ ] A replacement plan exists if the old contract breaks; 403s are never fixed by disabling CSRF broadly.
- [ ] Secrets, raw bearer tokens, session cookies, and sensitive payloads are never recorded in exception docs or test logs.

**Remember:** **A CSRF exemption is safe only while its assumptions hold true and regression tests continuously prove it.** Document method, path, client, credentials, chain, compensating defenses, owner, and review triggers; pair positive/negative tests for the exemption itself with protective tests for neighboring browser endpoints. This turns a configuration snippet into an auditable, maintainable security commitment across both Servlet and Reactive stacks.
