# Customizing ServerWebExchangeMatcher for Protected Requests

> **Chapter:** Reactive CSRF  
> **Focus:** Customizing **which requests must carry a CSRF token** in Spring Security WebFlux via `ServerWebExchangeMatcher` and `ServerHttpSecurity.CsrfSpec.requireCsrfProtectionMatcher(...)`; preserving the default policy, keeping exceptions tightly scoped, and testing sensitive requests.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. The module covers both Servlet and Reactive, along with attack tests and deployment conflict diagnosis. This article focuses on **Spring WebFlux**: when an application has both cookie-backed forms/SPAs and an external-system webhook endpoint, how do you select the exact requests requiring CSRF verification **without accidentally dropping protection on login, logout, and session-backed APIs**?

## 1. The Problem Matchers Solve

An authenticated browser can automatically send cookies when making requests to the matching website. A malicious page can abuse this behavior to trigger state-changing requests. For such requests, `CsrfWebFilter` normally requires a CSRF token explicitly sent by the client in a header or form, rather than relying on cookies alone.

Not every HTTP request needs CSRF verification. For example:

- `GET /products` only reads data: normally requires no token.
- `POST /account/profile` uses a login session: **must require** a token.
- `POST /login` and `POST /logout`: still carry request forgery risks; **never exclude casually**.
- `POST /integrations/partner/events` receives server-to-server webhooks signed by a partner without browser session cookies: can consider a **dedicated exception** if the server verifies signatures and prevents replays properly.

`ServerWebExchangeMatcher` is the contract deciding **whether a request matches a condition**. For CSRF, a **match** means **the request must undergo CSRF verification**; **not match** means **no token is required at the CSRF step**. This is **not** an authorization decision or proof that the request is safe.

```mermaid
flowchart TD
    A["HTTP request enters SecurityWebFilterChain"] --> B["CsrfWebFilter queries requireCsrfProtectionMatcher"]
    B --> C{"MatchResult.isMatch()?"}
    C -- "false" --> D["Skip CSRF token check"]
    C -- "true" --> E["Load expected token from repository"]
    E --> F["Resolve actual token from header/form via request handler"]
    F --> G{"Is token valid?"}
    G -- "false" --> H["403 Forbidden (CSRF)"]
    G -- "true" --> I["Proceed to security filters/controller"]
    D --> I
```

**Crucial rule:** A CSRF exception **does not automatically grant access to the request**. Authentication, authorization, webhook signature verification, rate limiting, and validation must still run.

## 2. Default Matcher: Checks Only Unsafe HTTP Methods

Spring Security WebFlux **enables CSRF by default**. The default matcher is exposed via `CsrfWebFilter.DEFAULT_CSRF_MATCHER`, following the rule: **do not require a CSRF token for `GET`, `HEAD`, `TRACE`, `OPTIONS`; verify all other methods**. Common unsafe HTTP methods include `POST`, `PUT`, `PATCH`, and `DELETE`.

| Method | Default Matcher Requires CSRF? | Explanation |
| --- | --- | --- |
| `GET` | No | Safe method; endpoint must be read-only. |
| `HEAD` | No | Not used to mutate state. |
| `OPTIONS` | No | Essential for CORS preflight. |
| `TRACE` | No | Exempt from CSRF by default; can disable TRACE at the HTTP layer if unneeded. |
| `POST` | **Yes** | Form submissions, login, logout, creating data. |
| `PUT` | **Yes** | Replacing or updating resources. |
| `PATCH` | **Yes** | Partially updating resources. |
| `DELETE` | **Yes** | Deleting resources. |
| Custom methods | Generally yes | If not in the default safe-method list. |

The `ServerHttpSecurity.CsrfSpec` Javadoc briefly summarizes the defaults as PUT/POST/DELETE; when writing real policies, remember **PATCH is also unsafe**. The lowest-risk approach is **reusing `CsrfWebFilter.DEFAULT_CSRF_MATCHER`** rather than manually listing only three methods.

Never use GET to mutate state, such as `GET /account/delete`. The default matcher skips CSRF on GET because it assumes proper REST semantics; if an application performs side effects in GET, fix the API design rather than treating GET exclusion as a Spring Security bug.

## 3. Reactive API: `Mono<MatchResult>`, Not Boolean

The right interface for WebFlux:

```java
package org.springframework.security.web.server.util.matcher;

public interface ServerWebExchangeMatcher {
    Mono<MatchResult> matches(ServerWebExchange exchange);
}
```

Where:

- `matches(exchange)` takes a `ServerWebExchange` and returns a `Mono<ServerWebExchangeMatcher.MatchResult>` publisher.
- `MatchResult.isMatch()` indicates whether it matched.
- `MatchResult.match()` and `MatchResult.notMatch()` are **factories that already return `Mono<MatchResult>`**; do not wrap them in `Mono.just(...)`.
- `MatchResult` also has `getVariables()` to return path variables if supported by the matcher.

Simple custom matcher example (for learning the contract, without exceptions yet):

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;

ServerWebExchangeMatcher onlyPost = exchange ->
    HttpMethod.POST.equals(exchange.getRequest().getMethod())
        ? ServerWebExchangeMatcher.MatchResult.match()
        : ServerWebExchangeMatcher.MatchResult.notMatch();
```

If you pass **`onlyPost`** into `requireCsrfProtectionMatcher(...)`, only POST requests require CSRF; **PUT/PATCH/DELETE are no longer protected**. The snippet above is for learning the API, **not a recommended matcher for production**.

### Built-in Matchers

| Component | Semantics |
| --- | --- |
| `ServerWebExchangeMatchers.pathMatchers("/account/**")` | Matches the given path across all methods. |
| `ServerWebExchangeMatchers.pathMatchers(HttpMethod.POST, "/x")` | Matches **both method POST and path /x**. |
| `new AndServerWebExchangeMatcher(a, b)` | Matches when **both a and b** match. |
| `new OrServerWebExchangeMatcher(a, b)` | Matches when **at least one** matcher matches. |
| `new NegatedServerWebExchangeMatcher(a)` | Negates the result of a. |
| `CsrfWebFilter.DEFAULT_CSRF_MATCHER` | Matches the default HTTP methods requiring CSRF verification. |

`ServerWebExchangeMatchers.matchers(a, b)` also creates an **OR matcher**, not AND. Confusing OR and AND in CSRF policies can introduce vulnerabilities: an overly narrow matcher silently skips unsafe requests you did not intend to exempt.

## 4. Configuration: `requireCsrfProtectionMatcher(...)`

In Spring Security WebFlux, call this method on **`ServerHttpSecurity.CsrfSpec`**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CsrfWebFilter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {
    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/login", "/public/**").permitAll()
                .anyExchange().authenticated())
            .csrf(csrf -> csrf
                .requireCsrfProtectionMatcher(CsrfWebFilter.DEFAULT_CSRF_MATCHER))
            .build();
    }
}
```

This example **does not change default behavior**; it just shows where to configure it. You do not need a custom matcher when your app only has standard forms/SPAs.

**Do not confuse `permitAll()` with disabling CSRF.** `authorizeExchange().pathMatchers("/login").permitAll()` only allows unauthenticated callers to reach matching endpoints. If `POST /login` matches the CSRF matcher, the request must still carry a valid token; that is a separate defense layer from authentication.

## 5. Primary Example: Excluding Only a Separately Verified Webhook POST

Suppose the application has these endpoints:

- `POST /account/profile`: request from an authenticated browser, requires CSRF.
- `POST /login` and `POST /logout`: require CSRF.
- `POST /integrations/partner/events`: **server-to-server** webhook where the partner signs the payload with HMAC; the backend verifies the signature, timestamp, and replay protection before processing.

We want to **keep the entire default policy**, while **excluding only the POST method at the exact webhook path**. Use the formula:

```text
REQUIRE_CSRF = DEFAULT_UNSAFE_METHODS AND NOT(SIGNED_WEBHOOK_POST_PATH)
```

The name `SIGNED_WEBHOOK_POST_PATH` here merely denotes **the dedicated route for the signed webhook flow**; it does not mean the matcher verifies signatures itself. **Signature verification must be implemented separately** in webhook handling.

### Complete Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CsrfWebFilter;
import org.springframework.security.web.server.util.matcher.AndServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.NegatedServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Configuration
@EnableWebFluxSecurity
public class PartnerWebhookSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        // Exception covers only one exact method + path, never "/api/**".
        ServerWebExchangeMatcher partnerWebhookPost =
            ServerWebExchangeMatchers.pathMatchers(
                HttpMethod.POST, "/integrations/partner/events");

        ServerWebExchangeMatcher requireCsrf =
            new AndServerWebExchangeMatcher(
                CsrfWebFilter.DEFAULT_CSRF_MATCHER,
                new NegatedServerWebExchangeMatcher(partnerWebhookPost));

        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.POST,
                    "/integrations/partner/events").permitAll()
                .pathMatchers("/login", "/public/**").permitAll()
                .anyExchange().authenticated())
            .csrf(csrf -> csrf
                .requireCsrfProtectionMatcher(requireCsrf))
            .build();
    }
}
```

**Layer-by-layer explanation:**

1. `pathMatchers(HttpMethod.POST, "/integrations/partner/events")` matches only POST on the exact webhook path.
2. `NegatedServerWebExchangeMatcher` flips the result: any request **other than** that webhook POST satisfies the NOT condition.
3. `AndServerWebExchangeMatcher` requires the request to **both** be a default unsafe method **and** not be the webhook POST. This preserves CSRF for `POST /account/profile`, `POST /login`, `POST /logout`, `PUT`, `PATCH`, and `DELETE`.
4. `permitAll()` on the webhook only removes the **session login** requirement for that endpoint. It does **not** verify HMAC; webhook verification must still run before any side effects.

This configuration **is a complete matcher example, not a complete webhook system**: implement partner-compliant webhook verification before accepting production traffic. If a webhook lacks a trustworthy alternative verification mechanism, **do not add a CSRF exception**.

### Application Matrix for the Matcher Above

| HTTP Request | `DEFAULT_CSRF_MATCHER` | Is Webhook POST? | Result: CSRF Required? |
| --- | --- | --- | --- |
| `GET /account/profile` | No | No | No |
| `HEAD /account/profile` | No | No | No |
| `OPTIONS /integrations/partner/events` | No | No | No |
| `POST /account/profile` | Yes | No | **Yes** |
| `POST /login` | Yes | No | **Yes** |
| `POST /logout` | Yes | No | **Yes** |
| `PUT /account/profile` | Yes | No | **Yes** |
| `PATCH /account/profile` | Yes | No | **Yes** |
| `DELETE /account/profile` | Yes | No | **Yes** |
| `POST /integrations/partner/events` | Yes | Yes | **No — narrow exception** |
| `PUT /integrations/partner/events` | Yes | No | **Yes** |
| `POST /integrations/partner/events/extra` | Yes | No | **Yes** |
| `POST /integrations/other/events` | Yes | No | **Yes** |

Notice that `PUT /integrations/partner/events` **still requires CSRF** even though the path matches the webhook: the exception binds **both method and path**. An endpoint that does not support PUT may return 405 at routing, yet the matcher still maintains a safe policy if new routes are added later.

## 6. Multiple Webhooks: Combine with OR, Then Negate

Suppose there are **two** POST endpoints receiving callbacks from two independent providers, both with dedicated signature verification. You can group an **explicit allowlist of exceptions** using OR:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.csrf.CsrfWebFilter;
import org.springframework.security.web.server.util.matcher.AndServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.NegatedServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.OrServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

ServerWebExchangeMatcher allowedCallbacks =
    new OrServerWebExchangeMatcher(
        ServerWebExchangeMatchers.pathMatchers(
            HttpMethod.POST, "/integrations/partner/events"),
        ServerWebExchangeMatchers.pathMatchers(
            HttpMethod.POST, "/integrations/billing/events"));

ServerWebExchangeMatcher requireCsrf =
    new AndServerWebExchangeMatcher(
        CsrfWebFilter.DEFAULT_CSRF_MATCHER,
        new NegatedServerWebExchangeMatcher(allowedCallbacks));

// Pass requireCsrf into .csrf(csrf -> csrf.requireCsrfProtectionMatcher(...)).
```

Because `allowedCallbacks` is `A OR B`, both webhook POSTs are excluded. If you mistakenly wrote `AndServerWebExchangeMatcher(A, B)`, no request could match both paths simultaneously; the result would be **neither webhook is excluded**. An error in the opposite direction is even more dangerous: an overly broad `NOT /api/**` matcher strips CSRF from numerous cookie-backed endpoints.

Manage exceptions as a **reviewed allowlist**, where each endpoint has an owner, an independent authentication mechanism, tests, and risk review when paths change. Never use `/integrations/**` as a blanket exception when only one webhook needs exemption.

## 7. Writing a Custom Matcher: Reactive and Non-Blocking

When policy needs exceed `AND`/`OR`/`NOT` compositions, you can write a custom `ServerWebExchangeMatcher`. Still, prefer built-in matchers because they are easier to read, easier to test, and less prone to path-handling bugs.

The example below mirrors the formula in Section 5 **without replacing the default method matcher**:

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.csrf.CsrfWebFilter;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class RequireCsrfExceptPartnerWebhook
        implements ServerWebExchangeMatcher {

    @Override
    public Mono<MatchResult> matches(ServerWebExchange exchange) {
        return CsrfWebFilter.DEFAULT_CSRF_MATCHER.matches(exchange)
            .flatMap(defaultResult -> {
                if (!defaultResult.isMatch()) {
                    return MatchResult.notMatch();
                }

                boolean webhookPost =
                    HttpMethod.POST.equals(exchange.getRequest().getMethod())
                    && "/integrations/partner/events".equals(
                        exchange.getRequest().getPath().pathWithinApplication().value());

                return webhookPost
                    ? MatchResult.notMatch()
                    : MatchResult.match();
            });
    }
}
```

When configuring, pass `new RequireCsrfExceptPartnerWebhook()` into `.requireCsrfProtectionMatcher(...)`. This example is for understanding `Mono<MatchResult>`; in practice, **the built-in matcher composition in Section 5 is preferred** because literal string path checks easily break with trailing slashes, context paths, gateway rewrites, or alternate route definitions.

**Rules when writing a Reactive matcher:**

- Return `MatchResult.match()` / `notMatch()` as publishers; never return `Mono<Boolean>`.
- Never call `block()` on the event loop or manually `subscribe()` inside a matcher.
- Never rely on `X-Requested-With`, `Content-Type`, `Origin`, or client-supplied headers as the **sole condition to bypass CSRF**. They do not authenticate the sender.
- Avoid reading the request body in a matcher. Reactive bodies can often only be consumed once; reading ahead of the controller can break streams or create a DoS surface.
- Treat matcher errors as configuration/security-chain failures; **never turn arbitrary errors into `notMatch()`**, which could silently drop protection during system failures.

## 8. Why Certain Configuration Patterns Are Dangerous

### 8.1. Matching Only Path and Forgetting Method

A common misconfiguration:

```java
// NOT RECOMMENDED for applications with browser sessions/cookies.
.csrf(csrf -> csrf.requireCsrfProtectionMatcher(
    ServerWebExchangeMatchers.pathMatchers("/account/**")))
```

This **completely replaces the default matcher**: CSRF is only checked on `/account/**` including **GET**, while `POST /login`, `POST /logout`, `POST /orders`, or other APIs **require no token** even though they mutate state. Additionally, `GET /account/**` may unexpectedly require a token.

Do not treat `requireCsrfProtectionMatcher(...)` as "adding a matcher" onto the defaults; it **replaces the matcher deciding CSRF enforcement**. To exclude a narrow route, use:

```text
DEFAULT_CSRF_MATCHER AND NOT(EXACT_EXCEPTION)
```

### 8.2. Skipping All of `/api/**` Assuming JSON APIs Are Safe

JSON APIs **are not automatically immune to CSRF**. If the browser frontend authenticates via cookies/sessions, certain cross-site requests can still trigger unintended actions (especially as middleware, CORS, content types, or endpoints evolve). Never drop CSRF solely because routes share an `/api` prefix, use `Content-Type: application/json`, or are called with `fetch`.

An API that only accepts bearer tokens explicitly placed in `Authorization` by the client and **never uses browser cookies/sessions** may have a different risk model. In that case, consider a separate security chain and verify the credential source; do not disable CSRF system-wide if browser endpoints still exist.

### 8.3. Confusing `authorizeExchange`, `securityMatcher`, and the CSRF Matcher

| Configuration | What It Decides |
| --- | --- |
| `ServerHttpSecurity.securityMatcher(...)` | **Which `SecurityWebFilterChain` applies** to the request. |
| `authorizeExchange(...).pathMatchers(...).permitAll()` | Whether the caller needs authentication/permissions to access it. |
| `csrf(...).requireCsrfProtectionMatcher(...)` | Whether the request **must supply a CSRF token**. |

If the selected security chain **does not include the CSRF filter**, another chain's CSRF matcher **will not run**. Therefore, before modifying matchers, inspect `SecurityWebFilterChain` ordering, `securityMatcher`, and actual routes. Never use `permitAll()` as a "way to bypass CSRF"; it has no such effect.

**Note on Servlet differences:** Examples using `ignoringRequestMatchers(...)` in `CsrfConfigurer` for `HttpSecurity` (Servlet) **are not how `ServerHttpSecurity.CsrfSpec` is configured in WebFlux**. In WebFlux, use `requireCsrfProtectionMatcher(ServerWebExchangeMatcher)` as shown above, or design separate chains deliberately.

## 9. Conditions for Safely Exempting a Webhook from CSRF

CSRF protects requests where browsers can attach credentials automatically. A server-to-server webhook that does not use session cookies typically **does not fit** form-based CSRF tokens, yet that **does not mean accepting anonymous requests without authentication**.

If excluding `POST /integrations/partner/events`, at minimum enforce:

1. **Webhook origin verification:** Verify HMAC/signatures over **payload bytes** and canonical data per provider specs using securely stored secrets; or strong mTLS/credentials where appropriate.
2. **Replay protection:** Validate timestamps within an allowed window and track processed event IDs/nonces; persist anti-replay state appropriately across nodes.
3. **Safe comparison:** Use constant-time comparison against expected signatures and treat missing/invalid signatures as **unauthenticated** requests.
4. **Input hardening:** Enforce request size limits, idempotency, rate limits, allowed event types, and business-rule checks.
5. **No browser session binding:** Never rely on user login cookies to accept webhooks; avoid reusing the same route for both HTML requests and webhooks.

A matcher **only classifies requests**; it does not verify signatures. Never do "if header `X-Webhook-Signature` is present, skip CSRF" and forget to verify the signature inside the webhook handler; an attacker can send a header with that name themselves.

If a webhook receives `403` after CSRF exclusion, check **signature verification, authentication, authorization, or other policies** rather than assuming the CSRF exception failed.

## 10. Testing the Matcher with Reactor StepVerifier

Because a matcher is a Reactive publisher, you can **unit test the matcher logic itself** without booting the application. The following test uses `spring-test`, `spring-security-web`, `reactor-test`, and JUnit 5.

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfWebFilter;
import org.springframework.security.web.server.util.matcher.AndServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.NegatedServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CsrfRequestMatcherTest {

    private final ServerWebExchangeMatcher matcher =
        new AndServerWebExchangeMatcher(
            CsrfWebFilter.DEFAULT_CSRF_MATCHER,
            new NegatedServerWebExchangeMatcher(
                ServerWebExchangeMatchers.pathMatchers(
                    HttpMethod.POST, "/integrations/partner/events")));

    private void assertMatch(HttpMethod method, String path, boolean required) {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.method(method, path));
        StepVerifier.create(matcher.matches(exchange))
            .assertNext(result -> assertEquals(
                required, result.isMatch(), method + " " + path))
            .verifyComplete();
    }

    @Test
    void safeMethodsDoNotRequireToken() {
        assertMatch(HttpMethod.GET, "/account/profile", false);
        assertMatch(HttpMethod.HEAD, "/account/profile", false);
        assertMatch(HttpMethod.OPTIONS, "/integrations/partner/events", false);
    }

    @Test
    void browserMutationsRemainProtected() {
        assertMatch(HttpMethod.POST, "/account/profile", true);
        assertMatch(HttpMethod.PUT, "/account/profile", true);
        assertMatch(HttpMethod.PATCH, "/account/profile", true);
        assertMatch(HttpMethod.DELETE, "/account/profile", true);
        assertMatch(HttpMethod.POST, "/login", true);
        assertMatch(HttpMethod.POST, "/logout", true);
    }

    @Test
    void onlyExactWebhookPostIsExcluded() {
        assertMatch(HttpMethod.POST, "/integrations/partner/events", false);
        assertMatch(HttpMethod.PUT, "/integrations/partner/events", true);
        assertMatch(HttpMethod.POST, "/integrations/other/events", true);
        assertMatch(HttpMethod.POST,
            "/integrations/partner/events/extra", true);
    }
}
```

**Limitation of unit tests:** `result.isMatch() == true` only proves the request **must go through the CSRF step**. It does not prove the filter actually returns `403` for missing tokens or that the webhook verifies HMAC. Add integration tests for the security chain, sessions/cookies, and webhook verification.

### Integration Test Matrix

| Request | Has CSRF Token? | Expectation |
| --- | --- | --- |
| `GET /account/profile` | No | Not blocked **for CSRF**; still subject to authentication/authorization. |
| `POST /account/profile`, valid cookie | Missing | **`403` due to CSRF** if chain/handler are properly configured. |
| `POST /account/profile`, valid cookie | Valid token | Passes CSRF step; controller/permissions decide final result. |
| `POST /login` or `POST /logout` | Missing | Still requires CSRF; not excluded by the webhook matcher. |
| `POST /integrations/partner/events` | Missing | Not blocked **solely for CSRF**; missing/fake webhook signatures must be rejected by another mechanism. |
| `POST /integrations/partner/events` | No | Succeeds only if webhook signature and business rules are valid. |
| `POST /integrations/other/events` | Missing | **Still requires CSRF** if the request hits this chain. |
| `PUT /integrations/partner/events` | Missing | **Still requires CSRF**, or may be rejected by routing as unsupported method. |

With `WebTestClient` and `spring-security-test`, you can test CSRF enforcement on browser endpoints:

```java
// Test bodies; client is bound to the application context
// with .apply(springSecurity()); POST /account/profile returns 2xx when valid.
// Static imports: SecurityMockServerConfigurers.mockUser(), csrf().

client.mutateWith(mockUser())
    .post().uri("/account/profile")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/account/profile")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`csrf()` is a **testing** utility and does not reproduce the full flow of a real client fetching tokens and retaining cookies. For end-to-end HTTP tests, call `GET /csrf` or a form page to fetch the token, preserve cookies/session, and send the exact token in POST. For webhooks specifically, add **tests for fake signatures, valid signatures, stale timestamps, and replays**; never treat "matcher returns notMatch" as proof the webhook is secure.

## 11. Troubleshooting When a Matcher Causes Errors

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `POST /account/profile` without token still goes through | Matcher only matched `/webhooks/**` or path/method was too narrow | Start from `CsrfWebFilter.DEFAULT_CSRF_MATCHER` and negate only the narrow exception. |
| `POST /login` or `POST /logout` does not require CSRF | Matcher scope only protected `/account/**` | Audit all unsafe endpoints, especially login/logout; avoid path-only matchers. |
| `GET /account/profile` requires a token | Passed `pathMatchers("/account/**")` directly as require matcher | Include the default unsafe matcher in an AND expression; GET must behave as a safe method. |
| Webhook `POST` still returns `403` | Matcher did not match path/method; or signature/access control blocked it | Test `matcher.matches(exchange)` first, then trace `403` origin across other filters. |
| Webhook exception applies to too many routes | Used `/integrations/**` or `/api/**` | Replace with exact path and method; test negative cases. |
| `PUT`/`PATCH` skipped CSRF | Custom matcher listed only `POST` | Use `DEFAULT_CSRF_MATCHER` to keep all unsafe methods protected. |
| One chain protects, another does not | Different `securityMatcher(...)`/chain ordering | Verify which `SecurityWebFilterChain` is selected before evaluating the CSRF matcher. |
| CORS preflight `OPTIONS` fails | CORS policy, not CSRF token | Check allowed origins, credentials, and request headers; never disable CSRF. |
| Token present yet POST still returns `403` | Session/cookie mismatch, or raw/masked token incompatible with handler | Check repository, `CsrfToken`, cookies, and XOR handler separately. |
| Webhook without signature still mutates data | Excluded from CSRF without independent webhook verification | Block business execution until signature, timestamp, and replay checks pass. |

**Effective investigation order:** actual HTTP method/path → selected security chain → does matcher match? → if yes, expected/actual token → if no, webhook verification/authorization mechanism → CORS, cookies, and proxies. Never log CSRF token values, session cookies, or webhook secrets; record only classification results, error codes, and safely managed request IDs.

## 12. Hands-on Practice and Takeaways

**Exercise:** Build a WebFlux app with `GET /products`, `POST /account/profile`, `POST /login`, `POST /logout`, and `POST /integrations/partner/events`. Combine `DEFAULT_CSRF_MATCHER` with `AND NOT` to exclude **only** the webhook POST. Write unit tests for every case in Section 5's table, explicitly including `PATCH` and `PUT`. Then use `WebTestClient` to prove:

1. Browser POST without a CSRF token is blocked; POST with valid token and valid cookie passes CSRF.
2. Login/logout POSTs remain protected by CSRF even though those endpoints may permit unauthenticated access.
3. Webhook POST is not blocked **because of CSRF**, yet payloads with missing/invalid HMAC, expired timestamps, or replays are still rejected by webhook verification.
4. Extending routes such as `/integrations/partner/events/extra` does not automatically receive exemption; policy changes require review and test updates.

**Key takeaways:**

- `ServerWebExchangeMatcher.matches(...)` returns **`Mono<MatchResult>`**, not `boolean` or `Mono<Boolean>`.
- `requireCsrfProtectionMatcher(...)` **replaces the chain's CSRF condition**, rather than "appending" a rule.
- The safe way to carve out a narrow exception is **`CsrfWebFilter.DEFAULT_CSRF_MATCHER AND NOT(exact exception)`**.
- Never conflate **security chain selection**, **authorization**, and **CSRF requirement**.
- Only exempt a route from CSRF when there is a clear risk basis and an alternative defense mechanism; especially never drop CSRF across all browser-cookie APIs.

## Official Documentation

- [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security API — ServerHttpSecurity.CsrfSpec](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.CsrfSpec.html)
- [Spring Security API — CsrfWebFilter and DEFAULT_CSRF_MATCHER](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [Spring Security API — ServerWebExchangeMatcher](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/util/matcher/ServerWebExchangeMatcher.html)
- [Spring Security API — ServerWebExchangeMatchers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/util/matcher/ServerWebExchangeMatchers.html)
- [Spring Security API — AndServerWebExchangeMatcher](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/util/matcher/AndServerWebExchangeMatcher.html)
- [Spring Security API — NegatedServerWebExchangeMatcher](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/util/matcher/NegatedServerWebExchangeMatcher.html)
- [Spring Security API — MatchResult](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/util/matcher/ServerWebExchangeMatcher.MatchResult.html)
- [Spring Security — Reactive CSRF testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
