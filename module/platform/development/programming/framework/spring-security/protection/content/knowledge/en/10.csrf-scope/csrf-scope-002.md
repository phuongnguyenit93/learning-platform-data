# CSRF Protection Matchers and Exemption Matchers

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection layers in Spring Security.  
> **Focus:** Determining when Spring Security must validate a CSRF token, when it can be skipped, and how to configure it safely for both Servlet (`HttpSecurity`) and Reactive (`ServerHttpSecurity`) stacks.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the default HTTP-method-based CSRF rule and the role of request matchers.
2. Distinguish between a matcher that **requires a request to carry a CSRF token** and a matcher that **intentionally exempts** a request from validation.
3. Configure narrow exemptions for webhooks or independently authenticated APIs without accidentally disabling CSRF for forms, SPAs, or session-based APIs.
4. Create custom matchers for Spring MVC/Servlet and Spring WebFlux/Reactive, understanding the differences between the two APIs.
5. Test the method × path × credential matrix, diagnose 403 responses, and verify interactions with security filter chains, CORS, the HTTP firewall, and sessions.

This lesson focuses on **where CSRF applies**. Providing the CSRF token, choosing a `CsrfTokenRepository`, handling tokens in SPAs, and rendering them in forms are related steps that do not change the nature of matcher decisions.

## 2. Why Are Request Matchers Needed?

Spring Security cannot know the full business semantics of every endpoint. The CSRF filter needs a deterministic rule to decide whether a **specific request** must present a token. In Spring Security, that rule is expressed through a request matcher.

Examples:

| Request | Meaning | Checked for CSRF by Default? |
|---|---|---|
| `GET /products/10` | Read product details | No |
| `HEAD /products/10` | Read metadata | No |
| `OPTIONS /orders` | Method discovery / CORS preflight | No |
| `POST /orders` | Create an order | Yes |
| `PATCH /account/email` | Update email address | Yes |
| `DELETE /orders/10` | Delete/cancel an order | Yes |
| `POST /webhooks/payment` | Third-party signed callback | Yes, unless exempted |
| `POST /api/mobile/orders` | Native app sending bearer token | Yes, unless configured otherwise |
| `GET /orders/10/cancel` | Cancels an order despite using GET | No — **HTTP design flaw that must be fixed** |

The default rule protects HTTP methods **not in** the set `GET`, `HEAD`, `TRACE`, `OPTIONS`.

```text
unsafeMethod(request) =
    method(request) ∉ { GET, HEAD, TRACE, OPTIONS }
```

Do not interpret "safe method" as having zero security risk. HTTP GET must be designed as read-only; if GET deletes an account or changes a password, the right fix is to refactor the API to an appropriate state-changing method and apply CSRF. `PUT` and `DELETE`, even though idempotent under HTTP semantics, are still state-changing operations and require protection in flows using credentials automatically sent by the browser.

### 2.1. What Do Matchers Inspect?

A matcher can inspect:

- HTTP method: POST, PUT, PATCH, DELETE, etc.
- Path relative to the servlet mapping or application path.
- Security zone configuration (`SecurityFilterChain` or `SecurityWebFilterChain`).
- Verified or normalized request attributes when strictly necessary.

A matcher **must not** infer safety from a `/api` folder prefix, JSON responses, a claimed "stateless" label, or an arbitrary client-supplied header. What matters is whether the server accepts session cookies, JWTs in cookies, browser-cached HTTP Basic auth, or strictly credentials that the client explicitly attaches to headers.

### 2.2. Decision Model

Within a selected security chain, the conceptual decision is:

```text
requireCsrf(request) =
    matchesRequiredMatcher(request)
    AND NOT matchesExemptionMatcher(request)
```

If you keep the default matcher, this can be expressed as:

```text
requireCsrf(request) =
    unsafeMethod(request)
    AND NOT explicitExemption(request)
```

**Note:** This expression governs only **CSRF token validation**; it does not determine whether the request is authenticated, authorized, or allowed to perform the business action. A CSRF-exempt request must still pass all remaining security layers.

## 3. Two Matcher Types to Distinguish

### 3.1. CSRF Requirement Matcher (`requireCsrfProtectionMatcher`)

This is the primary rule answering: "Must this request carry a valid CSRF token?"

- In **Servlet**, the configuration API is `csrf(csrf -> csrf.requireCsrfProtectionMatcher(...))`, taking a `RequestMatcher`.
- In **Reactive**, the configuration API is `csrf(csrf -> csrf.requireCsrfProtectionMatcher(...))`, taking a `ServerWebExchangeMatcher`.

**When you pass a custom matcher, you replace the default requirement rule.** If the new matcher only matches `/admin/**`, POST requests to `/orders` may no longer be checked. If the new matcher checks only the URL and forgets the HTTP method, it may demand tokens even on GET, breaking safe reads.

Only replace the requirement matcher when you have a clear requirement and have inventoried all requests thoroughly. For most web applications, keeping the default rule and adding narrow exemptions is easier to reason about and maintain.

### 3.2. Exemption Matcher (`ignoringRequestMatchers`)

In **Servlet**, `ignoringRequestMatchers(...)` specifies requests that **bypass CSRF token validation** even if the requirement matcher would otherwise select them:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers(paymentWebhookMatcher)
);
```

An exemption must have a sound technical justification: for example, a webhook authenticated strictly by signature that does not use user cookies/sessions. Avoid exempting all of `/api/**` if browser views call that API with session cookies.

In **Reactive**, the standard approach uses `requireCsrfProtectionMatcher(ServerWebExchangeMatcher)` to express "unsafe method AND not exempted." Do not copy Servlet's `ignoringRequestMatchers` API assuming WebFlux provides the same method; the two DSLs differ in matcher types and available methods.

### 3.3. Comparing Configuration Approaches

| Configuration | Effect | When Appropriate |
|---|---|---|
| Leave CSRF defaults unchanged | Validates unsafe methods within the selected chain | Forms, MVC, SPAs/BFFs using session cookies |
| Servlet `ignoringRequestMatchers(specificMatcher)` | Excludes a known subset of requests from CSRF checks | Signed webhooks, bearer-only endpoints with narrow scope |
| `requireCsrfProtectionMatcher(customMatcher)` | **Replaces** the requirement rule with custom logic | Special requirements backed by a comprehensive test matrix |
| `csrf.disable()` | Completely disables CSRF in that security chain | Only for isolated chains proven to accept no auto-sent browser credentials |
| Chain-level `securityMatcher(...)` / `securityMatcher` | Determines **which chain** handles a request | Separating web-session and machine-to-machine APIs by auth architecture |

A common mistake is confusing the **security chain** matcher with the **CSRF** matcher. A request routed to the wrong chain will not be protected by the intended chain's CSRF filter, even if the matcher inside that chain is written accurately.

## 4. Designing Exemptions Before Writing Code

Suppose an e-commerce system has the following endpoints:

| Endpoint | Client and Credentials | Strategy |
|---|---|---|
| `POST /orders` | Browser + session cookie | Require CSRF token |
| `PATCH /profile` | SPA + JWT in cookie | Require CSRF token |
| `POST /login` | Browser + form login | Keep CSRF protection; evaluate login CSRF |
| `POST /logout` | Browser + session cookie | Keep CSRF protection |
| `POST /webhooks/payment` | Payment provider + signed request, no session | Can exempt **POST on the exact route** |
| `POST /api/mobile/orders` | Mobile + bearer header **only** | Can place in a dedicated bearer-only chain |
| `GET /orders` | Browser + session cookie | Does not require CSRF by default |
| `OPTIONS /orders` | Browser sending CORS preflight | Does not require CSRF by default |

Before exempting an endpoint, verify:

1. Can the server authenticate this request via **cookies or auto-sent HTTP authentication**? If yes, keep CSRF or separate the authentication paths.
2. Is the exempted path shared by both browsers and machine clients? If yes, avoid a shared exemption.
3. Can it be constrained by **exact method and route**? For example, `POST /webhooks/payment`, not `/webhooks/**`.
4. Is there a sound alternative defense? For webhooks: signature, secret key, timestamp, replay protection, event allowlisting, and idempotency.
5. Have you tested both valid and invalid credentials across every relevant security chain?

A good exemption is **narrow, justifiable, and testable**.

## 5. Servlet: Configuring Exemption Matchers

In Spring MVC/Servlet, Spring Security uses `CsrfFilter` to enforce request matcher evaluation and CSRF token validation.

### 5.1. Keeping Defaults and Exempting a POST Webhook

The example below assumes the application maps `DispatcherServlet` at `/` with no special path rules. The webhook is called by a payment partner, and the server verifies the signature in a separate layer.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    RequestMatcher paymentWebhook = request ->
        "POST".equals(request.getMethod())
            && "/webhooks/payment".equals(request.getServletPath());

    http.csrf(csrf -> csrf
        .ignoringRequestMatchers(paymentWebhook)
    );

    // Authentication, authorization, and webhook signature verification
    // are configured separately according to the application architecture.
    return http.build();
}
```

Result:

| Request | CSRF Token Required? |
|---|---|
| `POST /webhooks/payment` | No, matches the exemption |
| `PUT /webhooks/payment` | Yes, method differs from POST |
| `POST /webhooks/payment/123` | Yes, path differs |
| `POST /orders` | Yes, outside the exemption |
| `GET /orders` | No, per default |
| `POST /admin/users` | Yes, if handled by the same chain |

This example does **one** thing: relaxes the CSRF check for the webhook POST. It **does not** let the webhook succeed if the signature is missing, authorization fails, or another filter rejects it. Webhooks without login/session typically still need appropriate request access rules and signature verification before business processing.

When an application has a context path, multiple servlet mappings, URL rewriting, or a reverse proxy, `getServletPath()` may not match the public URL structure. Verify the actual runtime path values or use a matcher suited to your stack and Spring Security version; do not blindly copy this path comparison into every deployment topology.

### 5.2. Intentionally Customizing the CSRF Requirement Matcher

If you must replace the default matcher, you must **preserve the full set of unsafe methods** before excluding exemptions. Example:

```java
import java.util.Set;
import org.springframework.security.web.util.matcher.RequestMatcher;

private static final Set<String> SAFE_METHODS =
    Set.of("GET", "HEAD", "TRACE", "OPTIONS");

@Bean
SecurityFilterChain customCsrfChain(HttpSecurity http) throws Exception {
    RequestMatcher paymentWebhook = request ->
        "POST".equals(request.getMethod())
            && "/webhooks/payment".equals(request.getServletPath());

    RequestMatcher requireCsrf = request ->
        !SAFE_METHODS.contains(request.getMethod())
            && !paymentWebhook.matches(request);

    http.csrf(csrf -> csrf
        .requireCsrfProtectionMatcher(requireCsrf)
    );

    return http.build();
}
```

This is an **alternative** to the `ignoringRequestMatchers` setup in the previous section, not a second chain bean to register concurrently for the same scope. In typical applications, the snippet in 5.1 is shorter and reduces the chance of misimplementing the default rule.

**Common anti-pattern:**

```java
// Unintended behavior when other routes also use session cookies:
http.csrf(csrf -> csrf.requireCsrfProtectionMatcher(
    request -> request.getServletPath().startsWith("/admin/")
));
```

This matcher both catches **GET /admin/...** even though GET is safe, and skips **POST /orders** or **PATCH /profile**. When customizing, always specify the boolean condition clearly for **both method and path**.

### 5.3. Why Not Exempt `/api/**` with a Broad Matcher?

Avoid patterns like this:

```java
// Dangerous if /api/** still uses session cookies or JWT cookies:
http.csrf(csrf -> csrf.ignoringRequestMatchers("/api/**"));
```

If `POST /api/account/password` or `DELETE /api/orders/10` is called by a browser with cookies, this exemption creates a vulnerability. Origin-restricted CORS, JSON payloads, and storing JWTs in cookies are all insufficient to make such an exemption safe.

In multi-chain applications, a `/api/mobile/**` chain is sometimes separated to use **only** `Authorization: Bearer ...` with form login and session authentication disabled, configuring CSRF for that chain accordingly. You must verify chain ordering and ensure browser requests carrying cookies cannot authenticate as a user inside the bearer-only chain.

## 6. Reactive: Expressing Requirements and Exemptions with `ServerWebExchangeMatcher`

Spring WebFlux enforces CSRF via `CsrfWebFilter` inside `SecurityWebFilterChain`. Method rules and security principles match Servlet, though the API differs.

Example using an async matcher: require CSRF for unsafe methods, except the POST webhook:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;

@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    ServerWebExchangeMatcher requireCsrf = exchange -> {
        HttpMethod method = exchange.getRequest().getMethod();
        String path = exchange.getRequest()
            .getPath().pathWithinApplication().value();

        boolean safeMethod =
            method == HttpMethod.GET
                || method == HttpMethod.HEAD
                || method == HttpMethod.TRACE
                || method == HttpMethod.OPTIONS;

        boolean paymentWebhook =
            method == HttpMethod.POST
                && "/webhooks/payment".equals(path);

        return !safeMethod && !paymentWebhook
            ? ServerWebExchangeMatcher.MatchResult.match()
            : ServerWebExchangeMatcher.MatchResult.notMatch();
    };

    http.csrf(csrf -> csrf
        .requireCsrfProtectionMatcher(requireCsrf)
    );

    return http.build();
}
```

`ServerWebExchangeMatcher.MatchResult.match()` and `notMatch()` return reactive results per the matcher contract. Matching `pathWithinApplication()` makes it explicit that we are evaluating the application-relative path rather than the raw URL string including query parameters.

As with Servlet, replacing `requireCsrfProtectionMatcher` with a single-route condition can accidentally drop CSRF from other POST endpoints. If multiple exemptions are needed, group them into a clear predicate or compose built-in WebFlux matchers, without losing the default method-check branch.

In WebFlux, multiple `SecurityWebFilterChain` beans can be selected by scope and order. An accurate matcher inside the **wrong chain** fails to protect the intended endpoints. Verify which chain actually handles each route.

## 7. Analyzing Matcher Evaluation Order

To understand why a request is or is not protected, inspect the conceptual decision flow:

```mermaid
flowchart TD
    A["Request enters application"] --> B{"Does a security chain match?"}
    B -->|Yes| C{"Is CSRF enabled in that chain?"}
    B -->|No| X["No CSRF from expected chain; check chain config"]
    C -->|No| Y["No CSRF check in this chain"]
    C -->|Yes| D{"Does CSRF requirement matcher match?"}
    D -->|No| E["Proceed without requiring CSRF token"]
    D -->|Yes| F{"Does exemption matcher match?"}
    F -->|Yes| E
    F -->|No| G{"Is CSRF token valid?"}
    G -->|No| H["Reject CSRF, typically HTTP 403"]
    G -->|Yes| I["Proceed through remaining filters and business logic"]
    E --> I
```

This diagram illustrates logical semantics rather than discrete filter calls in every version. In WebFlux, the "exemption matcher" is typically folded directly into the CSRF requirement matcher condition.

Beyond the CSRF matcher, the following components can affect the outcome:

- **HTTP firewall:** `StrictHttpFirewall` can block malformed requests before CSRF runs, such as paths violating firewall rules.
- **CORS:** CORS preflight requests are usually OPTIONS and carry no application credentials; CORS must be processed properly ahead of credential-checking security logic. CORS does not replace CSRF.
- **Authentication/authorization:** A valid CSRF token does not mean the user is logged in or authorized.
- **Session/token lifecycle:** CSRF tokens may depend on the session and rotate on login/logout or according to repository policy.
- **Reverse proxy/servlet mapping:** The path observed by the matcher may differ from the external path seen at the gateway.

For instance, a POST returning 403 could stem from a missing CSRF token, missing roles, an invalid webhook signature, or another defense layer. To diagnose accurately, determine which chain handled the request, what the CSRF matcher decided, and which filter actually produced the error.

## 8. Reviewing a Matcher Matrix Before Implementation

Consider these assumptions:

- The application serves forms/SPAs using session cookies.
- All unsafe methods require CSRF except `POST /webhooks/payment`.
- The webhook is authenticated solely by signature and uses no browser session.
- `POST /api/mobile/orders` still resides in the same chain and has not been verified as an isolated bearer-only path.

| Request | Unsafe Method? | Matches Exemption? | CSRF Outcome |
|---|---:|---:|---|
| `GET /orders` | No | No | Not required |
| `HEAD /orders` | No | No | Not required |
| `OPTIONS /orders` | No | No | Not required |
| `POST /orders` | Yes | No | Required |
| `PATCH /profile` | Yes | No | Required |
| `DELETE /orders/10` | Yes | No | Required |
| `POST /webhooks/payment` | Yes | Yes | Exempt |
| `PUT /webhooks/payment` | Yes | No | Required |
| `POST /webhooks/payment/test` | Yes | No | Required |
| `POST /api/mobile/orders` | Yes | No | Required until chain is split/verified |
| `GET /orders/10/cancel` | No | No | Not required, but endpoint has flawed semantics and must be fixed |

Key reminder when reading the table: **matchers do not inspect the request body** to infer business intent. Specifically for `POST /graphql`, both queries and mutations share a single route. Exempting all GraphQL POSTs because some operations are read-only leaves mutations unprotected. If the frontend uses method overrides like `_method=DELETE`, check the method actually observed by the security filter in your configuration; never write exemptions based on guesswork.

## 9. Testing Matchers at the HTTP Layer

Your test suite should cover **both token-required and exempted cases**. Two complementary test styles help:

1. Unit-testing matcher logic (method + path) to verify the predicate.
2. Integration-testing requests through the real Spring Security filter chain to avoid configurations that look right on paper but route through the wrong chain.

### 9.1. Servlet with MockMvc

The example below assumes Spring Security test integration, a `POST /orders` handler returning 204 when valid, and a test user with sufficient business permissions.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void orderPostWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/orders")
            .with(user("alice")))
        .andExpect(status().isForbidden());
}

@Test
void orderPostWithInvalidCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/orders")
            .with(user("alice"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}

@Test
void orderPostWithValidCsrfPasses() throws Exception {
    mockMvc.perform(post("/orders")
            .with(user("alice"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

If the handler enforces body validation, headers, or business rules, supply realistic test payloads. A single 403 test does not prove CSRF caused it; pair it with a valid-token test using the same user and permissions for comparison.

For the webhook exemption:

- Send a POST **without** a CSRF token but with a valid signature and verify it reaches webhook business logic.
- Send a POST without a token and with an invalid signature and verify it is rejected by the **signature check**.
- Send a PUT to the same path without a token and verify it is still blocked by CSRF.
- Send a POST to a subpath outside the exemption and verify it is still blocked by CSRF.

**Do not** treat "webhook got 403 despite CSRF exemption" as a matcher bug if the signature filter or authorization layer is legitimately rejecting it. Inspect the exact reason for the response.

### 9.2. Reactive with WebTestClient

Example testing a state-changing endpoint through `SecurityWebFilterChain` using `spring-security-test` helpers:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveOrderPostWithoutCsrfIsRejected() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveOrderPostWithCsrfPasses() {
    webTestClient.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isNoContent();
}
```

Test conditions mirror Servlet: a fixture handler returning 204, an authorized user, and requests passing through the actual security filters. To test the WebFlux exemption, send a webhook with a valid contract signature, plus other POSTs or PUTs on the same path to catch overly broad matchers.

### 9.3. Mandatory Boundary Test Suite

| Test Group | What to Verify |
|---|---|
| Safe methods | GET/HEAD/OPTIONS are not rejected by CSRF for lacking a token |
| Unsafe methods | POST/PUT/PATCH/DELETE fall under protection |
| Exact exemption | Only the valid method + route is exempted |
| Similar paths | `/webhooks/payment/extra` or `/webhooks/payment-test` do not slip into the exemption |
| Browser cookies | POST with a session still requires CSRF in the web chain |
| Bearer-only | No fallback cookie authentication exists on exempted routes |
| Multiple chains | The right chain is selected on overlapping routes |
| Webhook signature | Invalid signatures or replayed requests are rejected even when CSRF is exempted |
| Proxy/context path | Matchers resolve paths accurately in deployed environments |
| Path preprocessing | Unusual requests or encodings do not widen the exemption scope |

If tests show regular POSTs succeeding without a token, check whether `requireCsrfProtectionMatcher` was overridden, `ignoringRequestMatchers` is too broad, CSRF was disabled via `disable()`, or requests are hitting a different chain.

## 10. Hands-on Scenario: Fixing a Dangerous Configuration

A development team has the following snippet:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/api/**", "/callbacks/**")
);
```

The application handles these requests:

- `POST /api/account/email`: browser using a session cookie.
- `POST /api/mobile/notify`: mobile app sending only a bearer token.
- `POST /callbacks/payments`: payment gateway sending a signature.
- `POST /callbacks/identity`: login callback from an identity provider.

**Task:** Identify the risky parts and propose a safe solution.

**Analysis:**

1. `/api/**` is overly broad because it covers the email-update endpoint authenticated via session cookies. That endpoint must enforce CSRF tokens and proper authorization.
2. `/api/mobile/notify` can only be exempted if the server truly accepts **only** the bearer header, with no cookie/session fallback. If eligible, split into a bearer-only chain or define a very narrow method/route exemption and test independently.
3. `/callbacks/payments` can be exempted for the exact method/route after verifying the signature, timestamp, replay protection, and idempotency.
4. `/callbacks/identity` must be analyzed **according to its specific SSO protocol**. OAuth2/OIDC typically rely on `state` (and `nonce` where applicable), while SAML relies on protocol element and signature validation. Do not assume all callbacks are safe just because they live under `/callbacks/**`.
5. Add tests ensuring the email-update POST is blocked without a token and valid webhook POSTs operate normally.

Replace the broad matcher with a narrow exemption for the payment webhook, and address the bearer-only path and identity callback through designs tailored to each authentication mechanism. Avoid lumping all callbacks into a single shared exemption group.

## 11. Implementation Pitfalls and Fixes

**Pitfall 1 — Path-only matcher:** `request.getServletPath().startsWith("/admin/")` is used directly as `requireCsrfProtectionMatcher`. Result: GET requests may demand tokens while POSTs outside `/admin/**` skip validation. **Fix:** Include the unsafe-method condition or keep the default matcher.

**Pitfall 2 — Exempting by API naming:** `/api/**` is exempted as a "stateless REST API." **Fix:** Audit actual credentials, especially sessions and JWTs stored in cookies; split chains or exempt only verified individual endpoints.

**Pitfall 3 — Confusing authorization with CSRF:** A tokenless request gets 403 due to authorization, and the team concludes the matcher works. **Fix:** Use the same user/permissions, compare missing/invalid/valid tokens, and trace which filter generated the response.

**Pitfall 4 — Wrong security chain order:** A broad `/api/**` bearer-only chain intercepts browser-session routes; the web chain defined later is never selected. **Fix:** Audit `securityMatcher` definitions and chain precedence, and test real routing.

**Pitfall 5 — Matcher mismatch behind proxy/context mapping:** Webhook exemptions rely on raw URLs or wrong servlet path comparisons. **Fix:** Use framework-normalized paths and matchers aligned with servlet mappings; test in production-like topologies.

**Pitfall 6 — Assuming CORS replaces CSRF:** CORS controls whether cross-origin scripts can read responses and triggers preflight for certain requests, but cross-site forms can still fire requests without reading responses. **Fix:** Never disable CSRF on browser-session endpoints because of CORS.

**Pitfall 7 — Disabling CSRF to "fix" SPA POST failures:** An SPA gets 403 because it fails to send the expected token/header or has mismatched token repository/request handler config. **Fix:** Verify token issuance, transmission, and session binding; do not widen exemptions to mask integration bugs.

**Pitfall 8 — Overlooking login/logout:** Login CSRF and GET-based logout can affect a victim's account or session. **Fix:** Use POST and keep appropriate protections enabled across both default filters and custom endpoints.

**Pitfall 9 — Treating every unexpected failure as CSRF:** The HTTP firewall or CORS may block a request before CSRF runs. **Fix:** Inspect logs for `FilterChainProxy`, `CsrfFilter` or `CsrfWebFilter`, firewall, chain selection, and security exceptions. Conclude only after identifying the rejecting component.

## 12. Code Review Checklist

- [ ] State-changing endpoints and each client's credential type are accurately documented.
- [ ] Default protection for unsafe methods is preserved unless a clear adjustment is justified.
- [ ] Custom matchers evaluate both method and path without accidentally omitting other POST/PUT/PATCH/DELETE routes.
- [ ] Exemptions have exact scope, clear security rationale, and alternative authentication controls.
- [ ] Webhooks verify signatures and prevent replay; CSRF exemption is not treated as business-level `permitAll`.
- [ ] Browser cookies and Basic auth are verified as rejected on endpoints intended to be bearer-only.
- [ ] Servlet and WebFlux configurations use the proper matcher types and APIs for each stack.
- [ ] Security chains do not overlap in ways that misroute requests; paths behind proxies/servlet mappings are verified.
- [ ] Tests cover missing tokens, invalid tokens, valid tokens, and narrow exemption boundaries.
- [ ] 403 responses are diagnosed from the actual filter, accounting for CORS, HTTP firewall, sessions, and authorization.

**Remember:** A request matcher is the boundary deciding which HTTP operations must prove a valid CSRF token. **The narrower the exemption, the easier it is to prove safety.** Start with the default matcher, exempt only requests whose client model, credentials, and alternative defenses are thoroughly understood, and apply the same discipline across Servlet and Reactive stacks.
