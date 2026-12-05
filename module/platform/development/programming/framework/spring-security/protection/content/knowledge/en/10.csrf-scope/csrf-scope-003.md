# Restricting Exemptions by Path, Method, and Authentication Contract

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection in Spring Security across both Servlet and Reactive stacks.  
> **Problem to Solve:** When a request genuinely does not require a CSRF token, how do you narrow the exemption enough that other requests remain protected, and prove that safety assumption through testing?

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define a **CSRF exemption contract** using concrete conditions: **HTTP method, route, client, authentication mechanism, credential transport, and alternative defenses**.
2. Distinguish between "request allowed to bypass CSRF" and "request permitted access."
3. Write exemptions constrained by **exact method and path** in Spring Security Servlet; apply the equivalent principle with `ServerWebExchangeMatcher` in WebFlux.
4. Spot unsafe exemptions: `/api/**` using session cookies, overly broad callback wildcards, tokens in cookies labeled stateless, and backends accepting session fallback.
5. Test both **properly exempted** and **properly protected** paths, including lookalike routes, different methods, cookie fallback, proxy/servlet mappings, and overlapping security chains.
6. Coordinate CSRF with webhook signature verification, bearer authentication, HTTP firewall, CORS, security headers, and sessions without confusing each layer's role.

This lesson focuses on **bounding an exemption already determined to be necessary**. Spring Security's default policy remains requiring a CSRF token for unsafe HTTP methods on requests passing through a CSRF-enabled security chain.

## 2. Why Can Broad Exemptions Create Vulnerabilities?

Suppose an application has two endpoints:

- `POST /api/account/change-email` called by a browser with a session cookie.
- `POST /api/mobile/submit` called by a mobile app with a bearer token in the `Authorization` header.

So that the mobile app does not have to carry a CSRF token, a developer writes:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/api/**")
);
```

This configuration also exempts the email-change operation, even though the browser automatically attaches the user's session cookie. A malicious website can cause the victim's browser to send a POST to this endpoint; **reading the response is not necessary** to cause the impact. CORS, JSON format, or the `/api` folder prefix do not prove that an endpoint is immune to CSRF.

The core fix is **not expanding the scope of a justified exemption to requests that do not satisfy that justification**. You must define the specific contract an exempted request must obey.

### 2.1. What Does an Exemption Contract Mean?

An "authentication contract" here refers to verifiable conditions that both server and client must satisfy before processing an operation. Example:

> Accept only **POST /integrations/payment-events** from the payment provider; the request carries an HMAC signature over the raw body and a valid timestamp with replay checks; the server **does not use session cookies** to authenticate callbacks; invalid signatures must be rejected before any business state change.

Under this contract, a CSRF exemption can be justified because requests originate from a partner server rather than relying on credentials automatically sent by a user's browser. If the endpoint is later also used by an admin dashboard via session cookies, the contract has changed: you must redesign the route/chain and exemption scope.

**Important:** Being exempted from CSRF checks **does not mean** the request is authenticated, authorized, or guaranteed to succeed.

## 3. Three Minimum Conditions: Method, Path, and Credentials

### 3.1. Restricting by HTTP Method

Suppose the payment callback only accepts POST:

| Request | Matches Exact POST Exemption? | Meaning |
|---|---|---|
| `POST /integrations/payment-events` | Yes | Bypasses CSRF validation per the callback contract |
| `PUT /integrations/payment-events` | No | Still subject to default CSRF checks if unsafe method |
| `DELETE /integrations/payment-events` | No | Still subject to default CSRF checks |
| `GET /integrations/payment-events` | No | Already excluded from CSRF by the safe-method rule |
| `POST /integrations/payment-events/42` | No | Not the exact callback route |

The fact that GET does not require a CSRF token by default **does not mean GET is a webhook exemption**. Those are two distinct reasons. The system must still ensure GET does not mutate state and enforces appropriate access control.

Never use a path-only matcher when only POST is permitted. If someone later adds PATCH under the same path with cookie authentication, a path-only matcher would accidentally exempt PATCH.

### 3.2. Restricting by Path

A narrow exemption is typically an **exact route**, such as `/integrations/payment-events`. Compare:

| Pattern / Match Style | Typical Scope | Risk |
|---|---|---|
| Exact path `/integrations/payment-events` | Single endpoint | Easy to review and test |
| Prefix `/integrations/**` | Multiple current and future endpoints | Easy to accidentally exempt other callbacks, admin commands, or new routes |
| Entire `/api/**` | Broad set of business operations | Can strip protection from browser-session APIs |
| Ad-hoc string match `startsWith("/integrations/pay")` | Can match unrelated routes | Vulnerable to lookalike paths or routing changes |

Determine **the path the matcher actually sees**. In Servlet, `request.getServletPath()` can differ from the public URL when the application uses servlet mappings, a context path, or a reverse proxy. In WebFlux, `exchange.getRequest().getPath().pathWithinApplication()` reflects the path within the application. Matchers are also affected by path normalization and the HTTP firewall.

Boundary cases to test on production-like setups:

- `/integrations/payment-events/` (trailing slash).
- `/integrations/payment-events/extra` (subpath).
- `/integrations/payment-events-test` (lookalike name).
- Paths with special encoding, `;` matrix characters, duplicate slashes, or alternate representations.
- Context paths like `/shop`, non-root servlet mappings, gateway rewrites, or trusted forwarded headers.
- Method overrides via filters or `_method=DELETE` parameters if enabled by the application.

Do not build a custom URL decoder/normalizer inside your matcher. Prefer matchers compatible with your stack and routing, keep the HTTP firewall in an appropriate protective mode, and test end-to-end behavior behind proxies. Do not trust arbitrary client-supplied `X-Forwarded-*` headers when no trusted proxy sits in front.

### 3.3. Restricting by Credential Contract

Even when method and path match, an exemption remains unsafe if the backend provides an authentication path relying on credentials automatically sent by browsers.

| Credential / Server Behavior | CSRF Exemption Eligibility |
|---|---|
| Session cookie for web forms, SPAs, or BFFs | **Keep CSRF** for state-changing operations |
| JWT stored in a cookie and used by the server to authenticate | **Keep CSRF**, even if no server-side session is stored |
| HTTP Basic/Digest automatically sent by browser | Must be treated as auto-sent browser credentials |
| Bearer token explicitly set by native app in `Authorization`, with no server cookie fallback | Can be exempted after isolating the route/chain and testing |
| Server-to-server mTLS | Can be exempted from CSRF; still requires certificate authentication and authorization |
| Webhook with body/timestamp signature and no user session | Can exempt the specific route; signature/replay checks are the primary defense |
| Single route accepting both bearer headers and session cookies | **Cannot blanket-exempt** just because bearer clients exist |

**Verification point:** "Does not use cookies" is a property of **what authentication mechanisms the server actually accepts**, not just a promise that a client won't send cookies. Test sending a valid cookie with no bearer token to any supposedly bearer-only endpoint.

## 4. Specifying an Exemption Before Configuration

An exemption review record should include at least these fields:

| Contract Field | Payment Webhook Example |
|---|---|
| Purpose and owner | Receive transaction status updates from payment provider |
| Single HTTP method | `POST` |
| Allowed route | `/integrations/payment-events`, no subpaths |
| Calling client | Payment provider's backend |
| Authentication mechanism | Signature over raw body using registered secret/key |
| Credentials **disallowed** | Browser session cookies, HTTP Basic fallback, or unrelated bearer tokens |
| Pre-action checks | Verify signature, timestamp, event identity, tenant, and replay protection |
| Abuse protection | Body size limit, rate limiting, schema validation, idempotency |
| Rejection conditions | Invalid signature, expired timestamp, invalid duplicate event, wrong tenant |
| Negative tests | PUT on same path, POST on lookalike path, cookie-only POST, bad signature |
| Positive tests | POST on exact route/method with valid signature and valid payload |
| Operational evidence | Controlled rejection logs, invalid-signature metrics, secret owner and rotation process |

For a bearer-only API, replace the authentication field with `Authorization: Bearer ...`; require JWT issuer, audience, expiry, and scope validation, with **no session fallback**. A CSRF exemption never replaces token validation or authorization.

### 4.1. Expressing the Principle Logically

Let `unsafeMethod` denote methods outside `GET`, `HEAD`, `TRACE`, `OPTIONS`, and `exemptExact` denote the scope-verified exemption:

```text
requireCsrf(request) =
    unsafeMethod(request) && !exemptExact(request)

exemptExact(request) =
    method == POST &&
    path == "/integrations/payment-events" &&
    securityContract == "signed webhook, no browser-session auth"
```

This is a **design expression**. The `securityContract` line is not necessarily something a request matcher can measure on its own; that contract must be enforced through authentication configuration, security chains, signature verification filters, and tests. **Never** use a self-declared header like `X-Client-Type: webhook` as sole proof to exempt CSRF, because an attack page can also initiate requests carrying attacker-influenced attributes under certain browser conditions.

## 5. Servlet: Exempting Exact Method and Path

In Spring MVC/Servlet, CSRF configuration lives on `HttpSecurity` and is enforced by `CsrfFilter`.

### 5.1. Keeping Defaults and Adding One Exact Exemption

The snippet below applies to an application mounting `DispatcherServlet` at `/`, where `getServletPath()` returns paths as shown. The matcher exempts only POST to the exact endpoint. Signature verification lives in a separate filter/service and must run before any data updates.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    RequestMatcher signedPaymentWebhook = request ->
        "POST".equals(request.getMethod())
            && "/integrations/payment-events"
                .equals(request.getServletPath());

    http.csrf(csrf -> csrf
        .ignoringRequestMatchers(signedPaymentWebhook)
    );

    // Appropriate authentication/authorization rules must be added;
    // webhook signature/timestamp/replay verification remains mandatory.
    return http.build();
}
```

This configuration **does not disable** CSRF for `POST /orders`, `PATCH /account`, or `PUT /integrations/payment-events`. In applications with different servlet or route mappings, substitute a matcher compatible with that environment and test real path variants.

**Do not use** any of the following shortcuts when browser cookies are in use:

```java
// Broader than the contract: exempts all methods and future callbacks.
http.csrf(csrf -> csrf.ignoringRequestMatchers("/integrations/**"));

// Broader than the contract: all APIs, including routes using session/JWT cookies.
http.csrf(csrf -> csrf.ignoringRequestMatchers("/api/**"));

// Disables CSRF across the entire browser chain regardless of method/route.
http.csrf(csrf -> csrf.disable());
```

The snippets above are **anti-patterns**, not configurations to deploy.

### 5.2. Why Should the CSRF Matcher Not Try to Verify Signatures?

A tempting idea is to exempt CSRF only when the request **has** an `X-Signature` header:

```java
// Not proof of a valid signature:
RequestMatcher unsafeExemption = request ->
    "POST".equals(request.getMethod())
        && "/integrations/payment-events".equals(request.getServletPath())
        && request.getHeader("X-Signature") != null;
```

Presence of a header does not mean a valid signature. More importantly, mixing signature checks into the CSRF request matcher obscures filter ordering and makes 403 causes harder to diagnose. A clean contract separates the two decisions:

1. The CSRF matcher recognizes **requests to the exact webhook method and route** to skip the browser token check.
2. The webhook verifier validates the signature over the **raw body**, timestamp, replay protection, and partner authorization **before** executing business side effects.

A webhook request without a CSRF token must still be **rejected** if its signature is invalid. Depending on system design, the response may be 400/401/403; tests must prove the rejection came from signature verification, not CSRF.

### 5.3. When Should You Split Security Chains?

If an application has endpoints accessed **only** via bearer tokens explicitly attached by clients, you can create a separate chain. For example, only a dedicated POST route is handled by the bearer-only chain while the browser chain retains default CSRF protection.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Bean
@Order(1)
SecurityFilterChain mobilePostChain(HttpSecurity http) throws Exception {
    RequestMatcher mobilePost = request ->
        "POST".equals(request.getMethod())
            && "/api/mobile/orders".equals(request.getServletPath());

    http.securityMatcher(mobilePost)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(csrf -> csrf.disable())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated());

    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults());
    // CSRF is not disabled in browserChain.
    return http.build();
}
```

This is an **alternative design** for a verified bearer-only case, not a snippet to stack onto the webhook example without adjusting rules. Before adopting it, confirm:

- `POST /api/mobile/orders` genuinely authenticates only via bearer tokens, with no custom filter falling back to cookies/sessions.
- The chain has the right priority order and is not shadowed by a broader preceding chain.
- Requests not matching the method/path, such as `PUT /api/mobile/orders`, fall through to the other chain and follow the expected policy.
- Proper JWT decoder/trust configuration and authorization checks—especially issuer, audience, and scope—are in place.
- `SessionCreationPolicy.STATELESS` restricts creating/using HTTP sessions for the security context, but **by itself does not prove the entire application cannot authenticate via cookies**.

If you want one chain for an entire bearer-only API, expand the matcher only after inventorying every route and proving the same authentication contract. The name `/api/mobile/**` does not guarantee safety on its own.

## 6. Reactive: Narrow Exemptions with `ServerWebExchangeMatcher`

Spring WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, `CsrfWebFilter`, and `ServerWebExchangeMatcher`. The method + route + authentication contract principles remain identical, though Servlet's `RequestMatcher` type is not used directly.

Example configuring **CSRF requirement** for all unsafe methods **except** POST to the exact payment callback path:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;

@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    ServerWebExchangeMatcher requireCsrf = exchange -> {
        HttpMethod method = exchange.getRequest().getMethod();
        String path = exchange.getRequest()
            .getPath().pathWithinApplication().value();

        boolean safeMethod =
            method == HttpMethod.GET
                || method == HttpMethod.HEAD
                || method == HttpMethod.TRACE
                || method == HttpMethod.OPTIONS;

        boolean signedPaymentWebhook =
            method == HttpMethod.POST
                && "/integrations/payment-events".equals(path);

        return !safeMethod && !signedPaymentWebhook
            ? ServerWebExchangeMatcher.MatchResult.match()
            : ServerWebExchangeMatcher.MatchResult.notMatch();
    };

    http.csrf(csrf -> csrf
        .requireCsrfProtectionMatcher(requireCsrf));

    // Authorization and webhook signature verification are configured separately.
    return http.build();
}
```

Here `requireCsrfProtectionMatcher` **replaces** the default CSRF requirement matcher. We explicitly reproduce the safe-method rule and exclude the narrow exemption so that other POST/PUT/PATCH/DELETE requests continue requiring a token. Do not switch to a path-only matcher that forgets the HTTP method.

You can use built-in matchers and combine them with matcher combinators where appropriate for your Spring Security version; the essential requirement is preserving logic equivalent to `unsafeMethod AND NOT exactException`. In multi-`SecurityWebFilterChain` environments, outer matchers select the chain; test actual chain routing rather than just the inner expression.

### 6.1. What If an Endpoint Uses a Web Session Cookie?

WebFlux does not make an application immune to CSRF. If an SPA calls routes using `WebSession`/cookies, the browser still attaches cookies automatically. State-changing requests must be protected accordingly. A partner-server callback may not need a token, while an API in the same module called by a browser with cookies still does.

## 7. Webhooks: The Alternative Contract Must Be Strong

When removing CSRF for a webhook, the system must ensure requests come from an authorized sender and are not replayed. A typical flow:

```mermaid
flowchart TD
    A["POST to exact webhook endpoint"] --> B{"Do method + route match CSRF exemption?"}
    B -- "No" --> C["Apply standard CSRF policy"]
    B -- "Yes" --> D{"Are body, size, and format valid?"}
    D -- "No" --> Z["Reject"]
    D -- "Yes" --> E{"Verify signature over raw body + timestamp"}
    E -- "No" --> Z
    E -- "Yes" --> F{"Within validity window and not replayed?"}
    F -- "No" --> Z
    F -- "Yes" --> G{"Are event, tenant, transaction, partner permissions valid?"}
    G -- "No" --> Z
    G -- "Yes" --> H["Idempotent processing + state update"]
```

Key implementation details:

- Use the signature algorithm/format defined in the provider's contract; for HMAC, compare signatures in constant time to prevent timing leaks and manage/rotate secrets securely.
- Compute the signature over the **exact payload signed by the provider** (typically the raw request body plus timestamp), avoiding parse-and-reserialize steps that alter bytes.
- Enforce a tight timestamp acceptance window; use event IDs/nonces or an equivalent mechanism to detect replays. A timestamp alone does not prevent replay within the validity window.
- Validate event ID, event type, tenant, invoice/order ID, and sender authority; idempotency ensures legitimate retried deliveries do not apply business side effects twice.
- Do not rely solely on IP addresses or self-reported hostnames; IP allowlisting can serve as an auxiliary layer if the provider publishes trusted ranges.
- Never log secrets, raw tokens, or sensitive payloads; log event IDs and controlled rejection reasons for diagnostics.

Allowing a webhook endpoint to accept requests without a Spring Security principal may require a suitable authorization rule, but `permitAll` on that route **does not replace** business-level signature verification. Verification must execute before any state changes.

## 8. Bearer-Only APIs: Authenticating the Right Client Type

Practical scenario: a mobile app calls an API using an access token. An exemption is sound only if **every authentication path accepted by the endpoint** is independent of browser-auto-sent credentials.

| Call Scenario | Expectation |
|---|---|
| `POST /api/mobile/orders`, valid bearer, no CSRF token | Authenticated and processed per permissions/business logic |
| Same route, invalid/expired bearer | Rejected by authentication, even without CSRF |
| Same route, browser session cookie only | **Not** authenticated via cookie fallback |
| Same route, both cookie and invalid bearer | Must not "fall back" to session cookie to bypass bearer authentication |
| `POST /orders`, browser with session cookie, no CSRF token | Blocked by CSRF in the browser chain |
| `PUT /api/mobile/orders`, outside dedicated POST exemption | Follows remaining chain policy; not automatically exempted |

**JWT cookie warning:** If the backend reads a JWT from a cookie and the browser attaches that cookie automatically, the endpoint has CSRF risk regardless of whether the server stores sessions. `SessionCreationPolicy.STATELESS` does not turn an auto-sent cookie into an explicitly attached bearer header.

**Never use the mere presence of an `Authorization` header as the sole condition to skip CSRF on a mixed route.** The header might be invalid; if authentication falls back to a session cookie, a browser can still execute unwanted requests. Split chains or disable fallback under an explicit contract, then test it.

## 9. SSO Callbacks, GraphQL, and Shared Endpoints

Path-based exemptions are frequently over-applied in the following areas.

### 9.1. Identity Provider Callbacks

Some OAuth2/OIDC/SAML callbacks carry protocol-specific defenses such as `state`, `nonce`, or signatures binding responses to the login session/flow. You cannot blindly copy an HMAC webhook pattern onto every SSO callback. If a callback endpoint requires a CSRF exemption for a specific flow, identify the exact method, route, protocol binding, and validation mechanism; never exempt all of `/login/**` or `/callbacks/**` based purely on directory naming.

### 9.2. GraphQL

`POST /graphql` often serves both queries and mutations. A method/path matcher **cannot know** whether the operation in the body mutates state. If the endpoint accepts session cookies, exempting POST across the whole route strips CSRF protection from mutations. Keep default protection, or redesign routes/credentials separately with solid justification.

### 9.3. RPC or Generic "Action" Routes

`POST /actions`, `POST /rpc`, and proxy endpoints handle diverse commands via payload. Exempting the entire route applies to every action, including ones added later. If machine callers only need specific actions, split dedicated routes or enforce strict contracts at the auth and router layers.

### 9.4. Method Overrides and Redirects

If a filter supports `X-HTTP-Method-Override` or `_method` parameters, verify the method **after actual processing layers**; misordered filters can cause checks to evaluate differently than expected. 307/308 redirects preserve method and body; evaluate redirect flows if clients may be redirected to another URL. Never use GET to perform state changes just to avoid CSRF.

## 10. Test Matrix: Proving the Exemption Is Narrow

Policy assumptions:

- Web browsers authenticate with session cookies and all unsafe methods require CSRF.
- Only `POST /integrations/payment-events` is CSRF-exempt under a signature contract.
- `POST /api/mobile/orders` is handled by a verified bearer-only chain with no session fallback.
- Other routes go through the browser chain with default CSRF enabled.

| Test Case | Protection Expectation |
|---|---|
| Browser `POST /orders`, valid session, missing token | Rejected by CSRF |
| Browser `POST /orders`, invalid token | Rejected by CSRF |
| Browser `POST /orders`, valid token and sufficient permissions | Proceeds to business logic |
| `POST /integrations/payment-events`, valid signature, no CSRF token | Passes CSRF and processed per webhook contract |
| Same webhook, invalid signature | Blocked by signature verification |
| Same webhook, replayed request | Blocked or deduplicated per contract; no duplicate side effect |
| `PUT /integrations/payment-events`, no token | Outside exemption; subject to default CSRF policy |
| `POST /integrations/payment-events/42`, no token | Outside exemption |
| `POST /integrations/payment-events-test`, no token | Outside exemption |
| `POST /api/mobile/orders`, valid bearer, no CSRF token | Proceeds via bearer-only chain |
| `POST /api/mobile/orders`, valid session cookie only | Not authenticated by cookie |
| `POST /api/mobile/orders`, invalid bearer with valid cookie | Does not fall back to session |
| `GET /orders`, no CSRF token | Not blocked solely for missing CSRF token |
| Path with context prefix/encoding or behind proxy rewrite | Matcher operates on real application path without creating new exempt zones |

Negative tests are just as important as positive tests. Proving that a valid webhook works without a CSRF token is **not enough**; you must also prove that near-match requests **do not** receive the exemption.

### 10.1. Servlet: Testing Method and Path Boundaries with MockMvc

Assume tests enable Spring Security filters and mock a user with business permissions. This tests **exemption boundaries**; webhook signature tests must use valid provider-specific fixtures.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void postOutsideWebhookStillRequiresCsrf() throws Exception {
    mockMvc.perform(post("/orders")
            .with(user("alice")))
        .andExpect(status().isForbidden());
}

@Test
void nearbyWebhookPathIsNotExempt() throws Exception {
    mockMvc.perform(post("/integrations/payment-events-test")
            .with(user("alice")))
        .andExpect(status().isForbidden());
}

@Test
void differentMethodOnWebhookPathIsNotExempt() throws Exception {
    mockMvc.perform(put("/integrations/payment-events")
            .with(user("alice")))
        .andExpect(status().isForbidden());
}
```

These tests prove missing tokens are rejected by CSRF only if the request is not blocked earlier by another filter. Pair them with a valid `csrf()` test for the same user and permissions to confirm the cause. For the exact webhook method/path, send a request **without** a CSRF token but with a valid signature to verify it reaches the handler, and send an invalid signature to verify webhook authentication rejects it.

If a controller returns `404 Not Found` because a lookalike path does not exist, the test alone does not prove CSRF protection is active: depending on filter order, CSRF normally blocks unsafe requests before routing, yet you should not treat every 403/404 as isolated proof. Verify using Spring Security test instrumentation/logs or controlled target route fixtures.

### 10.2. Reactive: Testing Boundaries with WebTestClient

Assume `WebTestClient` is configured to pass through `SecurityWebFilterChain`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactivePostOutsideWebhookNeedsCsrf() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveDifferentMethodIsNotExempt() {
    webTestClient.mutateWith(mockUser("alice"))
        .put().uri("/integrations/payment-events")
        .exchange()
        .expectStatus().isForbidden();
}
```

For positive cases, add `mutateWith(csrf())` on protected browser routes along with valid payload/permissions; on the exact webhook route, send a valid signature without a CSRF token. Verify that **only** the webhook route skips CSRF when the matcher sequence executes.

### 10.3. Real Browser Testing

Alongside integration tests, you can verify safely in a staging environment:

1. Log into the application as a test user in a browser using a session cookie.
2. Submit a state-changing POST from the legitimate UI with a token; verify success and authorization.
3. Create a test cross-site form sending the same POST without a token; verify the action is blocked with no data changes.
4. Send a POST to the exact webhook endpoint without a signature; verify the system **does not** execute business logic despite the CSRF exemption.
5. Test cookie-only and invalid-bearer calls to the mobile endpoint to confirm no session fallback exists.

`SameSite` and CORS may prevent some test requests from carrying cookies or completing; record those as **additional defense layers**, while still verifying the CSRF matcher independently in tests with appropriate sessions/credentials. CSP, HSTS, and security headers protect other browser/transport aspects; they do not replace the CSRF exemption contract.

## 11. Diagnosing 403s or Misbehaving Exemptions

### 11.1. "Valid Webhook Route Still Returns 403"

Do not immediately assume the CSRF matcher is wrong. Check in order:

1. Which security chain did the request enter? Did another chain match first?
2. Do the method and path seen by the matcher match the contract?
3. Did the 403 come from `CsrfFilter`/`CsrfWebFilter`, authorization, the HTTP firewall, or signature verification logic?
4. Was the signature computed over the exact raw body, or did middleware alter the body?
5. Are timestamp, clock skew, replay cache, tenant, and event scope valid?

Diagnose using controlled logs without printing tokens or signing keys.

### 11.2. "Browser POST Without Token Still Succeeds"

Treat this as a critical red flag on cookie-authenticated routes:

1. Is `csrf.disable()` present in the active chain?
2. Does `ignoringRequestMatchers` contain an overly broad wildcard?
3. Was `requireCsrfProtectionMatcher` replaced by one checking only a few routes/methods?
4. Was the request caught by a bearer-only chain ahead of the browser chain?
5. Does the test actually run the filter chain, or is it calling the controller directly?

### 11.3. "PUT on Webhook Path Also Skips CSRF"

Usually caused by a path-only matcher. Fix the exemption to **POST && exact path** and add a regression test. If the API also accepts PUT from legitimate machine clients, write a separate contract with equally strict authentication instead of widening a wildcard unexamined.

### 11.4. "Exemption Fails Behind a Reverse Proxy"

Check context path, servlet mapping, forwarded headers config, and route rewrites. Match against the path the application receives behind the proxy, and test both public URLs and internal paths. The HTTP firewall may reject unusually encoded paths ahead of CSRF; retain that defense and relax policies only with explicit justification and testing.

## 12. Hands-on Scenario: Narrowing a Broad Exemption

A development team has this configuration:

```java
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/api/**", "/hooks/**")
);
```

The system has five flows:

| Flow | Request | Authentication |
|---|---|---|
| A | `POST /api/profile/email` | SPA using session cookie |
| B | `POST /api/mobile/orders` | Mobile using bearer header only |
| C | `POST /hooks/payments` | Payment provider HMAC signature |
| D | `POST /hooks/admin/rebuild` | Admin dashboard using session cookie |
| E | `GET /hooks/payments` | Read-only health endpoint |

**Exercise:** Write the CSRF decision for each flow; propose narrow exemptions and required tests.

**Suggested Solution:**

- **A:** Keep CSRF because the browser automatically attaches cookies on POST.
- **B:** Can split into a bearer-only chain or exempt the exact route/method once proven the server has no session fallback. Still requires JWT validation and authorization.
- **C:** Exempt only `POST /hooks/payments`; protect via signature, timestamp, anti-replay, idempotency, and event-source authorization.
- **D:** Keep CSRF and enforce admin authorization; the current `/hooks/**` wildcard accidentally strips CSRF from an admin action.
- **E:** No CSRF token required because GET is a safe method by default; still ensure the health endpoint is read-only and apply authorization if it exposes sensitive data.

Safe starting configuration for the webhook portion in Servlet:

```java
RequestMatcher paymentsPost = request ->
    "POST".equals(request.getMethod())
        && "/hooks/payments".equals(request.getServletPath());

http.csrf(csrf -> csrf.ignoringRequestMatchers(paymentsPost));
```

Design the bearer-only portion separately after verifying its authentication contract; do not hastily add `/api/mobile/**` to the exemption before inspecting all clients and security chains. Your test matrix must prove A and D are blocked without tokens, C passes only with a valid signature, B rejects cookie fallback, and PUT to C is not exempted.

## 13. Checklist for Reviewing a CSRF Exemption

- [ ] A documented contract states **why** the endpoint needs no CSRF based on how credentials are actually sent and accepted by the server.
- [ ] The HTTP method is strictly bound; the exemption does not automatically extend to new PUT/PATCH/DELETE methods.
- [ ] The path is exact and compatible with the router/servlet mapping; subpaths and lookalike paths do not match.
- [ ] The exempted endpoint does not accept session cookies, JWT cookies, or browser Basic credentials as an unchecked auth path.
- [ ] Alternative defenses execute before business logic: webhook signatures, bearer-only auth, mTLS, or appropriate SSO protocol checks.
- [ ] Replay/timestamp/idempotency controls are in place for replay-prone callbacks.
- [ ] Selected security chain and chain ordering are verified; CSRF remains enabled on the browser-session chain.
- [ ] Positive and negative tests cover method, path, cookie fallback, bad signatures, and missing/invalid/valid tokens.
- [ ] Tested under context path/proxy or production-like environments when routing is non-trivial.
- [ ] CORS, HTTP firewall, CSP, HSTS, headers, sessions, and authorization remain properly scoped to their roles.
- [ ] An owner and re-evaluation rule exist in case clients, credentials, or endpoints change.

**Remember:** A safe CSRF exemption is a verifiable claim: **right method, right route, right authentication mechanism, and no overlooked auto-sent credential path.** Widen the scope only when the contract genuinely changes and tests prove the new boundary.
