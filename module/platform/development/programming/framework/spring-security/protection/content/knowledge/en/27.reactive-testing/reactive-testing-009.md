# Testing StrictServerWebExchangeFirewall When Supported

## 1. Context: HTTP Firewall Testing in Reactive Applications

In a Spring WebFlux API, untrusted requests can carry unnormalized paths, ambiguous encoded characters, semicolons in paths, unexpected HTTP methods, or malformed headers. Such inputs can cause gateways, routers, Spring Security, and application handlers to **interpret the URL differently**. When authorization matches one path interpretation while the backend routes another, requests can slip past security boundaries.

This lesson belongs to the **Reactive Testing** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module, where learners apply Spring Security's HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewalls, and session protection. Its focus is **testing `StrictServerWebExchangeFirewall` when supported by your Spring Security version** in a WebFlux context, while separating firewall scope from authentication, authorization, and other security controls.

After this lesson, you will be able to:

- Identify which versions support the Reactive HTTP firewall, and distinguish `StrictServerWebExchangeFirewall` from Servlet `StrictHttpFirewall`.
- Explain where the firewall runs in `WebFilterChainProxy` and why rejected requests often receive **400** rather than **401/403**.
- Write unit tests using `MockServerWebExchange` and `StepVerifier`, plus integration tests using `WebTestClient`.
- Build a positive/negative test matrix covering methods, paths, encodings, headers, and parameters.
- Diagnose when mock tests fabricate inputs differently from live traffic, when gateways normalize URLs, or when overly strict firewall rules break legitimate flows.

## 2. Support Prerequisite: Verify Version Before Writing Tests

`org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall`, the `ServerWebExchangeFirewall` interface, and corresponding support in Reactive `WebFilterChainProxy` were introduced in **Spring Security 6.4**. Lines 6.4+, 6.5, and 7.x support this API; always consult the Javadoc of your exact resolved artifact for available customization methods.

For applications on **Spring Security prior to 6.4**, do not write tests importing `StrictServerWebExchangeFirewall` assuming they will compile. Instead:

1. Pin test requirements to the version your application actually runs.
2. Maintain WebFlux tests for URL routing, authorization, and path-handling behavior at your existing gateway/HTTP server.
3. Consider upgrading to a line that includes the Reactive firewall if that defense layer is required.
4. Never substitute Servlet `StrictHttpFirewall` for the Reactive firewall: they target completely different request models and filter chains.

| Aspect | Servlet | Reactive WebFlux, Spring Security 6.4+ |
|---|---|---|
| Concrete firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Interface | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Filter proxy | `FilterChainProxy` | `WebFilterChainProxy` |
| Request | `HttpServletRequest` | `ServerWebExchange` |
| Rejection outcome | `RequestRejectedException` via its handler | `ServerExchangeRejectedException` via `ServerExchangeRejectedHandler` |
| Test library | `MockMvc` | `WebTestClient`; `StepVerifier` for reactive APIs |

### Processing Flow to Verify

```mermaid
flowchart TD
  A["HTTP request from client"] --> B["Gateway / HTTP server / WebFlux"]
  B --> C["WebFilterChainProxy"]
  C --> D["ServerWebExchangeFirewall"]
  D -->|"Suspicious request"| E["ServerExchangeRejectedHandler"]
  E --> F["Default HTTP 400"]
  D -->|"Valid request"| G["Select SecurityWebFilterChain"]
  G --> H["CSRF, CORS, auth, authz, headers..."]
  H -->|"Allowed"| I["Router / Controller / Handler"]
  H -->|"Denied"| J["401 / 403 or matching security outcome"]
```

`StrictServerWebExchangeFirewall` is provided by default in supported versions and inspects requests at Reactive `WebFilterChainProxy`. Validation covers allowed HTTP methods, ambiguous/unnormalized URLs, dangerous path characters, selected header and parameter inputs, plus hostnames if configured. The firewall filters suspiciously shaped requests **before** ordinary URL matching and access control.

**Do not conflate concepts:**

- **Firewall rejection** because the request violates input rules → normally **HTTP 400 Bad Request**.
- **Authentication failure** because credentials are missing or invalid → typically **401** on HTTP auth APIs.
- **Authorization or CSRF denial** → typically **403**.
- **Unmapped route** → typically **404** if earlier layers passed; a catch-all chain with `denyAll` can also return 403.

When writing assertions, know which layer stopped the request. A status code alone never proves every cause.

## 3. Default Policy and Priority Scenarios to Test

In supported versions, `StrictServerWebExchangeFirewall` enforces a default list of allowed HTTP methods: `DELETE`, `GET`, `HEAD`, `OPTIONS`, `PATCH`, `POST`, and `PUT`. Uncommon methods such as `TRACE` or `TRACK` are rejected by default to mitigate HTTP verb tampering and Cross-Site Tracing (XST).

The firewall also restricts URLs and metadata. Before concluding an input was blocked by the firewall, verify the request **actually reached** the firewall with the expected raw path, method, and headers. An HTTP server, test client, or proxy may reject, decode, or normalize the request earlier.

| Test Group | Example Request Sent to Firewall | Expected Behavior Under Default Strict Config |
|---|---|---|
| Valid | `GET /api/orders/42` | Passes firewall; downstream decides 200/401/403/404 |
| Unusual method | `TRACE /api/orders` | Rejected |
| Semicolon in URL | `GET /api/orders;role=admin` | Rejected when `allowSemicolon=false` |
| Encoded slash | Raw path `/api/a%2Fb` | Rejected when encoded slashes are disallowed |
| Encoded percent | Raw path `/api/a%25b` | Rejected when encoded percents are disallowed |
| Backslash | Raw path with `\` or `%5C` | Rejected under backslash rules |
| Null byte | Raw path with `%00` | Rejected if it reaches the firewall |
| Unnormalized path | `/api/../admin`, `/api//orders` | Rejected if raw sequences reach the firewall |
| Unusual header/param | Name or value containing control characters | Rejected when accepted past the HTTP server parser |
| Normal header/param | `X-Request-ID: abc-123`, query `?page=2` | Passes firewall; subject to downstream layers |

**Include valid positive cases too** so an overly restrictive config does not block everything and make every negative test "pass" vacuously. For instance, `OPTIONS` is typically required for CORS preflight; if your app uses CORS while the firewall allows only GET/POST, preflight breaks right at the firewall.

Do not confuse the firewall's *decoded/encoded URL blocklists* with hand-rolled regular expressions. Setters like `setAllowSemicolon(boolean)` and `setAllowUrlEncodedSlash(boolean)` exist to allow intentional exceptions, at the cost of widening the attack surface. Notably, unnormalized URLs may still be strictly rejected even after permitting an individual character.

## 4. Minimal WebFlux Configuration with Firewall for Testing

The example below targets **Spring Security 6.4+** and WebFlux. The firewall is registered as a Spring bean to wire into `WebFilterChainProxy`. It allows `GET`, `POST`, and `OPTIONS`; all other methods, including `TRACE`, are rejected. Default strict restrictions on semicolons, encoded slashes, and other dangerous inputs remain intact.

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
@EnableWebFluxSecurity
class ReactiveFirewallSecurityConfiguration {

    @Bean
    StrictServerWebExchangeFirewall strictServerWebExchangeFirewall() {
        StrictServerWebExchangeFirewall firewall =
                new StrictServerWebExchangeFirewall();

        // Keep only methods the application actually uses.
        // OPTIONS is needed for CORS preflight flows.
        firewall.setAllowedHttpMethods(
                List.of(HttpMethod.GET, HttpMethod.POST, HttpMethod.OPTIONS));

        return firewall;
    }

    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchange -> exchange
                        .pathMatchers("/health").permitAll()
                        .pathMatchers("/api/**").authenticated()
                        .anyExchange().denyAll())
                .httpBasic(spec -> {})
                .build();
    }
}
```

With this setup, a normal GET to `/health` passes the firewall and hits the route if a handler is defined; `GET /health;v=1` is blocked before reaching the handler. Unauthorized requests still receive 401/403 from downstream layers.

**Sample scope note:** this configuration illustrates firewall testing. In real applications, ensure authentication, CSRF for cookie-backed flows, CORS origins, and security headers are configured properly. Never disable CSRF just to make a firewall test return an easier status code. On cookie-backed POST endpoints, missing CSRF tokens are typically rejected at CSRF after passing the firewall.

You can customize the rejection handler, though **HTTP 400 is the default** and no extra bean is required:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.HttpStatusExchangeRejectedHandler;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;

// Optional: explicitly configure the same HTTP 400 default behavior.
@Bean
ServerExchangeRejectedHandler rejectedHandler() {
    return new HttpStatusExchangeRejectedHandler(HttpStatus.BAD_REQUEST);
}
```

If your project intentionally returns **404** instead of 400 at the firewall layer, update integration assertions to match that contract. Never treat "400 default" as an immutable rule across all environments.

## 5. Direct Unit Testing with MockServerWebExchange and StepVerifier

Testing `getFirewalledExchange(ServerWebExchange)` directly is ideal when verifying whether the firewall rejects an input without involving controllers, OAuth/JWT, CORS, CSRF, or authorization. `getFirewalledExchange` returns `Mono<ServerWebExchange>`; when a rule is violated, the publisher emits `ServerExchangeRejectedException`.

Common dependencies for this example: `spring-security-web` and WebFlux on runtime classpath, plus `spring-test` (typically via `spring-boot-starter-test`), `reactor-test`, and JUnit Jupiter in test scope. Confirm your Spring Security artifact includes the Reactive firewall API before compiling.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

class StrictReactiveFirewallTest {

    private StrictServerWebExchangeFirewall firewall;

    @BeforeEach
    void setUp() {
        firewall = new StrictServerWebExchangeFirewall();
        firewall.setAllowedHttpMethods(
                List.of(HttpMethod.GET, HttpMethod.POST, HttpMethod.OPTIONS));
    }

    @Test
    void normalGetPassesFirewall() {
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/orders/42"));

        StepVerifier.create(
                Mono.defer(() -> firewall.getFirewalledExchange(exchange)))
                .assertNext(allowed -> assertThat(
                        allowed.getRequest().getPath().value())
                        .isEqualTo("/api/orders/42"))
                .verifyComplete();
    }

    @Test
    void traceIsRejected() {
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.method(
                        HttpMethod.TRACE, "/api/orders"));

        StepVerifier.create(
                Mono.defer(() -> firewall.getFirewalledExchange(exchange)))
                .expectError(ServerExchangeRejectedException.class)
                .verify();
    }

    @Test
    void semicolonInPathIsRejected() {
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/api/orders;role=admin"));

        StepVerifier.create(
                Mono.defer(() -> firewall.getFirewalledExchange(exchange)))
                .expectError(ServerExchangeRejectedException.class)
                .verify();
    }

    @Test
    void postIsAcceptedByFirewallEvenWhenApplicationMayRejectIt() {
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.post("/api/orders"));

        StepVerifier.create(
                Mono.defer(() -> firewall.getFirewalledExchange(exchange)))
                .expectNextCount(1)
                .verifyComplete();
    }
}
```

**Why wrap in `Mono.defer(...)`?** It defers invoking the firewall until subscription, allowing `StepVerifier` to catch errors even if an implementation throws synchronously during the method call. Assert only the public contract: the `Mono` emits a firewalled exchange or signals an error, without coupling to internal details.

**Expected results:** normal GET and allowed POST pass the **firewall** (not necessarily authorized by the endpoint). TRACE and semicolon paths emit `ServerExchangeRejectedException` in direct tests.

### Be Careful When Testing Raw URLs and Encoded Payloads

When testing `%2F`, `%25`, `%00`, `..`, or `//`, preserving the exact raw URL depends on how the test client builds URIs. URI template builders may double-encode; containers may normalize or reject paths before Spring Security runs. Before claiming a test exercises encoded slashes, verify the raw path at the entry point is truly `/api/a%2Fb`.

For cases requiring exact bytes on the wire, use live HTTP tests with a client that controls raw request targets, paired with safe logging at both gateway and app. If a client turned `%2F` into `%252F`, you are testing **double encoding**, not the original encoded slash. Never disable security controls just to help a test client send a payload.

In unit tests, you can add an assertion like:

```java
String rawPath = exchange.getRequest().getURI().getRawPath();
assertThat(rawPath).isEqualTo("/api/orders;role=admin");
```

For percent-encoded strings, inspect `getRawPath()` **before** using them to claim the firewall blocked the intended variant.

## 6. Integration Testing via WebTestClient

Unit tests verify the firewall object itself, yet cannot prove the firewall bean is wired into the real Spring Security WebFlux filter chain. Integration tests verify routing, error handling, and outer HTTP status codes.

Example with a Spring Boot WebFlux app using Section 4's config and a `GET /health` handler:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class HealthController {
    @GetMapping("/health")
    Mono<String> health() {
        return Mono.just("ok");
    }
}
```

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveFirewallIntegrationTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void allowsOrdinaryGet() {
        webTestClient.get()
                .uri("/health")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("ok");
    }

    @Test
    void rejectsSemicolonPathWithBadRequest() {
        webTestClient.get()
                .uri("/health;v=1")
                .exchange()
                .expectStatus().isBadRequest();
    }
}
```

Prerequisites for this test to be valid:

1. The context runs **WebFlux** with `@EnableWebFluxSecurity` or Boot WebFlux Security auto-configuration, and the firewall bean is active.
2. The test does not bind directly to a bare controller bypassing `WebFilterChainProxy`. `WebTestClient.bindToController(...)` does not represent the full Spring Security filter chain.
3. `GET /health` exists and returns 200 normally, confirming negative tests do not fail merely with 404 due to a missing route.
4. If your environment customizes `ServerExchangeRejectedHandler` to return 404, update rejection assertions and verify the root cause separately.
5. Whenever raw requests must survive **real HTTP servers, proxies, and ingress**, add live network-port tests, since `@AutoConfigureWebTestClient` typically tests inside the application context.

Adding unmapped URLs and unauthenticated callers ensures firewall and authorization checks are not conflated:

| Request | Typical Status in Example | Cause |
|---|---|---|
| `GET /health` | 200 | Valid, `permitAll`, handler exists |
| `GET /health;v=1` | 400 | Strict firewall rejects semicolon |
| `GET /api/orders` unauthenticated | 401 or configured entry point | Passed firewall, lacks credentials |
| `GET /unknown` | 403 under `denyAll` | Passed firewall, rejected by fallback matcher |
| `POST /health` without CSRF token | Potentially 403 | CSRF enforced after passing firewall |
| `TRACE /health` | 400 if raw method reaches firewall | Method rejected against allowlist |

Actual results depend on your security chains, handlers, and declared endpoints. For real systems, assert your agreed contract and investigate any unexpected status code.

## 7. Test Matrix: Proving Both Safety and Compatibility

A thorough test suite distinguishes *dangerous inputs*, *valid inputs*, and *well-formed inputs forbidden by business/security rules*.

| Goal | Positive Test | Negative Test | What to Cross-Check |
|---|---|---|---|
| Method allowlist | Permitted GET/POST/OPTIONS | TRACE/TRACK, unknown methods | Must not break preflights or legitimate endpoints |
| Path normalization | `/api/orders/42` | `/api/../admin`, `/api//orders` | Raw path at client, server, and gateway |
| Semicolon | Normal routes | `/api/orders;v=1` | Never relax app-wide for one matrix-variable endpoint |
| Encoded slash/percent | `/api/file/42` | `/api/a%2Fb`, `/api/a%25b` | Whether encoding stays intact or is altered |
| Header/parameter | Standard headers and queries | Control characters in names/values | HTTP servers may reject earlier |
| Host | Approved host (if predicate set) | Unapproved host | Proxies, forwarded hosts, and trust boundaries |
| Authorization | User with valid scope/role | User lacking authority | Firewall never replaces authorization |
| CSRF | Cookie POST with valid token | Cookie POST missing token | Firewall never replaces CSRF |
| CORS | Preflight from allowed origin | Preflight from untrusted origin | OPTIONS not blocked prematurely by firewall |
| Security headers | Valid HTTPS responses | Missing CSP/HSTS on protected pages | Firewall does not check CSP/HSTS |

When testing headers or parameters containing control characters, mock HTTP request builders or HTTP servers may throw errors **while building the request**. That indicates the parser rejected the input, **not** that `StrictServerWebExchangeFirewall` ran. To test the firewall predicate itself, unit-test the predicate directly or build a valid test exchange per your version's API; for system-wide testing, document which layer rejected it.

### Testing Deliberate Configuration Changes

Suppose a legacy integration requires matrix variables. Spring Security allows:

```java
@Bean
StrictServerWebExchangeFirewall firewall() {
    StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();
    firewall.setAllowSemicolon(true); // Enable ONLY after risk assessment.
    return firewall;
}
```

Enabling this requires testing both legitimate matrix-variable URLs and verifying sensitive routes cannot be bypassed. Semicolons are a frequent source of URL-matching discrepancies, so enable them only with clear justification and test across gateway, router, and authorization layers. Prefer redesigning the URL or using query parameters when possible.

Likewise, `setAllowUrlEncodedSlash(true)` can allow requests interpreted differently by gateways and applications. Never set `setUnsafeAllowAnyHttpMethod(true)` just to "fix" a TRACE test—that disables HTTP method protection. Hostname, header, and parameter predicates can also be customized, yet overly permissive predicates like `value -> true` nullify input filtering. Every exception needs negative regression tests to catch bypasses after upgrades.

## 8. Diagnosing Test Failures

| Symptom | Likely Cause | Next Steps |
|---|---|---|
| `StrictServerWebExchangeFirewall` import missing | Spring Security version below 6.4 or wrong dependency | Check resolved dependencies; require 6.4+ and `org.springframework.security.web.server.firewall` |
| `WebTestClient` returns 404 on bad input | Test bypassed filter chain, route missing, or custom reject handler returns 404 | Verify context/filter chain and unit-test `getFirewalledExchange` |
| Bad input returns 200 | Firewall not wired, wrong context bean, proxy normalized URL, or relaxed rule | Compare unit vs integration tests; inspect actual raw path received |
| Expected 400 yet received 401/403 | Request passed firewall and hit auth/CSRF/authorization | Check HTTP method, URI builder, matchers, and Spring Security DEBUG logs |
| Most requests return 400 | Allowlist too narrow, client altered encoded path/headers, proxy sends unusual metadata | Run baseline GET/OPTIONS and inspect raw input ahead of firewall |
| OPTIONS/CORS preflight returns 400 | `OPTIONS` excluded from method allowlist | Add `OPTIONS` if using CORS preflight; test CORS separately |
| `%2F` test fails to reproduce rejection | URI builder double-encoded to `%252F` or server normalized early | Inspect `getRawPath()` and use a client controlling raw targets |
| Blocked at gateway but not in Spring tests | Gateway and Spring use different parsers/normalizers | Test at both layers and align URL contracts |
| CSRF/CORS/HSTS/CSP fail despite green firewall tests | Independent defense layers are unconfigured or untested | Run dedicated CSRF, CORS, header, and cookie/session suites |

**Production observability:** record method, route pattern, rejection category, and correlation ID safely; avoid logging full cookies, authorization headers, tokens, sensitive query strings, or malicious payloads. Monitor rejection counts and spikes after deployments.

## 9. Practice Lab: From Unit Tests to a Live Application

A WebFlux team deploys an ordering API `/api/orders` behind a reverse proxy. Requirements:

- Clients send only `GET`, `POST`, and `OPTIONS`; endpoints enforce permissions and POST uses an appropriate authentication mechanism.
- Malformed requests like `TRACE /api/orders`, `GET /api/orders;admin=true`, or encoded-slash raw paths must be blocked under strict policy.
- CORS preflights from the approved frontend must still succeed.
- Unauthenticated callers cannot access `/api/orders`, even with canonical URLs.

Workflow:

1. **Verify versions** of Spring Security, Reactive firewall API availability, `spring-security-test`, and `reactor-test`.
2. **Write unit tests** for normal GET, allowed POST, and at least two rejections (`TRACE`, semicolon), using `StepVerifier` to assert `ServerExchangeRejectedException`.
3. **Register the firewall bean**, keeping `OPTIONS` if CORS is needed, and configure a security chain with `denyAll` fallback for undefined routes.
4. **Run integration tests** with `WebTestClient` and an allowed baseline route, recording 200 vs 400 vs 401/403 per contract.
5. **Test through a real reverse proxy** for encoded paths and normalization, comparing raw URLs across gateway and backend.
6. **Run regression tests** after modifying security chains, upgrading Spring Security, or changing proxy rules—especially for URL encoding, CORS preflights, and any enabled firewall exceptions.

### Acceptance Criteria

The test suite is sufficient only when:

- Valid cases **pass the firewall** and hit the intended route.
- Malformed cases actually reach the firewall or show verified early rejection at the parser/gateway.
- Tests distinguish firewall 400s from authentication/authorization/CSRF 401/403s.
- Any `setAllow...` exception is covered by both positive and negative tests.
- End-to-end checks verify raw URLs prone to client or proxy normalization.
- CORS/CSRF, CSP, HSTS, and session protections remain independently tested within the HTTP protection suite.

## 10. Official References

- [Spring Security Reference — ServerWebExchangeFirewall (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): explains firewall role, strict defaults, customization, and rejected handlers.
- [Spring Security 6.5 Javadoc — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): `getFirewalledExchange`, setters, and API milestone.
- [Spring Security Javadoc — ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/ServerWebExchangeFirewall.html): Reactive interface and error-handling contract.
- [Spring Security Reference — HttpFirewall (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): for contrast, to avoid mixing Servlet APIs into WebFlux.

## Conclusion

`StrictServerWebExchangeFirewall` provides an HTTP input-screening layer for WebFlux applications starting in Spring Security 6.4. Reliable testing combines **`StepVerifier` to validate firewall rules**, **`WebTestClient` to verify the Spring Security filter chain**, and **live HTTP server/gateway tests** for raw URLs prone to normalization. Keeping clear boundaries among firewall, CSRF, CORS, authentication, and authorization makes bugs easy to pinpoint and keeps HTTP defense layers consistent in production.
