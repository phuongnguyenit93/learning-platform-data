# Verifying a Firewall Exception with Valid and Rejected Cases

> **Chapter:** Integrated Practice  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Environment:** Spring Security on Servlet and Reactive (WebFlux), Java, JUnit 5; using Spring Test and Reactor Test in the respective examples.  
> **Practice Goal:** Open only a single business-justified exception in the HTTP firewall, prove the required request succeeds, and confirm that other dangerous requests remain rejected.

## 1. Problem: Needing One Exception While Keeping Default Guardrails

An e-commerce application exposes an API using **matrix variables** in the URL pattern:

```http
GET /products/42;color=red
```

The controller needs to read `id=42` and `color=red`. In Spring Security, `StrictHttpFirewall` rejects semicolons (`;`) in paths by default because semicolons have historically caused differing URL interpretations across containers, frameworks, and security matchers. An intentional configuration for this requirement is:

```java
firewall.setAllowSemicolon(true);
```

However, this change is acceptable only when **both conditions** hold:

1. The valid request `GET /products/42;color=red` passes the firewall and is handled by the controller per authorization rules.
2. Unrelated requests—such as `GET /products/42%2Fadmin` (encoded slash) or `TRACE /products/42;color=red`—**remain rejected by the firewall**.

Testing only the valid case does not prove you avoided weakening other guardrails. Testing only the rejected cases does not prove the exception actually fulfills the business requirement.

**Important note:** Allowing `;` through the firewall does not grant a user access to the resource. The firewall validates request format first; afterward Spring Security still executes authentication, authorization, CSRF, CORS, session policies, and remaining filters.

## 2. Firewall Execution Boundaries

### 2.1. Servlet

In Servlet, Spring Security's `FilterChainProxy` calls `HttpFirewall` to inspect the request, produce a normalized request wrapper for path matching, and optionally throw `RequestRejectedException`. The default implementation is `StrictHttpFirewall`.

```mermaid
flowchart TD
    A["HTTP request"] --> B["Container / reverse proxy"]
    B --> C["Spring Security FilterChainProxy"]
    C --> D{"StrictHttpFirewall"}
    D -->|"Malformed / rejected format"| E["RequestRejectedException"]
    E --> F["RequestRejectedHandler / error response"]
    D -->|"Accepted format"| G["Select SecurityFilterChain"]
    G --> H["Authentication / Authorization / CSRF"]
    H --> I{"Access requirements met?"}
    I -->|"Yes"| J["Controller"]
    I -->|"No"| K["401 / 403 or matching entry point"]
```

`RequestRejectedException` comes from the **firewall**. By contrast, `401` or `403` normally indicates rejection at the authentication or authorization layer. Do not lump all rejections together as "blocked by the firewall."

### 2.2. Reactive/WebFlux

WebFlux uses `ServerWebExchangeFirewall`, defaulting to `StrictServerWebExchangeFirewall`. It runs inside `WebFilterChainProxy`, returns a `Mono<ServerWebExchange>`, and emits `ServerExchangeRejectedException` on rejection.

The two mechanisms serve equivalent purposes but use **different APIs**:

| Servlet | Reactive/WebFlux |
|---|---|
| `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| `HttpFirewall#getFirewalledRequest` | `ServerWebExchangeFirewall#getFirewalledExchange` |
| `RequestRejectedException` | `ServerExchangeRejectedException` |
| `FilterChainProxy` | `WebFilterChainProxy` |
| `MockHttpServletRequest`, JUnit 5 | `MockServerWebExchange`, Reactor `StepVerifier` |
| `RequestRejectedHandler` | `ServerExchangeRejectedHandler` |

Do not use `MockMvc` to prove WebFlux firewall configuration, and do not treat `WebTestClient` as a drop-in substitute for direct `StrictHttpFirewall` tests on Servlet.

## 3. Scope the Exception Before Changing Configuration

For this task, the sole exception is **semicolons in URLs**. We do not allow encoded slashes, unnormalized paths, control characters, or unusual HTTP methods.

| Test Condition | Sample Request | Expected Result on Custom Firewall |
|---|---|---|
| Baseline before exception | `GET /products/42;color=red` | Rejected. |
| Valid case after exception | `GET /products/42;color=red` | Accepted; proceeds to authorization/routing. |
| Negative case: encoded slash | `GET /products/42%2Fadmin` | Rejected. |
| Negative case: disallowed HTTP method | `TRACE /products/42;color=red` | Rejected. |
| Negative case: unnormalized path | `GET /products//42` | Blocked by normalization rules; verify against your actual deployment stack. |
| Business protection case | Unauthenticated caller hits protected endpoint | Blocked at authorization layer, even after passing the firewall. |

Calling `setAllowSemicolon(true)` applies to **every URL traversing that firewall bean**, not just `/products/**`. That is a critical constraint. If the application only needs simple lookup parameters, switching to `GET /products/42?color=red` is usually easier to test and avoids URL-interpretation discrepancies.

### Why Pick `%2F` as a Key Negative Case?

`%2F` is the percent-encoded form of `/`. Proxies, containers, and applications may decode or handle it inconsistently. Permitting encoded slashes at the firewall layer can make the effective request path diverge from the path evaluated by security rules. `StrictHttpFirewall` rejects encoded slashes by default; enabling `allowSemicolon` **must not alter that rule**.

The `TRACE` case is an independent check: by default the firewall allows only common HTTP methods (`DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT`). Allowing semicolons does not justify enabling `setUnsafeAllowAnyHttpMethod(true)`.

## 4. Minimal Servlet Configuration

In a Spring Security Servlet app, declare a `StrictHttpFirewall` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class FirewallConfiguration {

    @Bean
    StrictHttpFirewall httpFirewall() {
        StrictHttpFirewall firewall = new StrictHttpFirewall();

        // Intentional exception for matrix variables.
        firewall.setAllowSemicolon(true);

        // Keep all remaining checks at their safe default values.
        return firewall;
    }
}
```

Spring Security picks up the published firewall bean in standard security configurations. Do not create a second `FilterChainProxy` if the app already has security filter chains. In multi-context or heavily customized setups, verify which firewall instance the active chain actually uses.

Authorization configuration remains independent of the firewall:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/products/**")
                .hasAuthority("catalog:read")
            .anyRequest().authenticated()
        );

        return http.build();
    }
}
```

These two configs work together: the firewall admits the URL syntax, while `catalog:read` decides whether the caller can read products. CSRF, session management, and security headers remain configured separately.

Controller example (Spring MVC supports matrix variables):

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.MatrixVariable;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProductController {

    @GetMapping("/products/{id}")
    String find(
            @PathVariable String id,
            @MatrixVariable(pathVar = "id", name = "color") String color) {

        // Demo: a real application also checks id, data, and access permissions.
        return id + ":" + color;
    }
}
```

When invoked with `GET /products/42;color=red`, the expected business output is `42:red`. In modern Spring MVC releases, `PathPatternParser` supports matrix variables; older setups using legacy path matching may require adjustments. Verify both security matcher selection and controller parameter binding.

## 5. Direct Servlet Tests: Baseline, Valid Case, and Rejected Cases

Unit-testing the firewall directly avoids noise from login flows, controllers, URL mappings, reverse proxies, and exception handlers. The example below uses **JUnit Jupiter** and `spring-test` (`MockHttpServletRequest`).

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class FirewallExceptionTest {

    private static MockHttpServletRequest request(
            String method, String rawUri) {
        // rawUri preserves the raw test input before container processing.
        return new MockHttpServletRequest(method, rawUri);
    }

    private static StrictHttpFirewall firewallWithMatrixVariables() {
        StrictHttpFirewall firewall = new StrictHttpFirewall();
        firewall.setAllowSemicolon(true);
        return firewall;
    }

    @Test
    void defaultFirewallRejectsSemicolon() {
        StrictHttpFirewall defaultFirewall = new StrictHttpFirewall();

        assertThrows(
            RequestRejectedException.class,
            () -> defaultFirewall.getFirewalledRequest(
                request("GET", "/products/42;color=red")
            )
        );
    }

    @Test
    void allowsRequiredMatrixVariableAfterException() {
        StrictHttpFirewall firewall = firewallWithMatrixVariables();

        assertDoesNotThrow(() -> firewall.getFirewalledRequest(
            request("GET", "/products/42;color=red")
        ));
    }

    @Test
    void stillRejectsEncodedSlash() {
        StrictHttpFirewall firewall = firewallWithMatrixVariables();

        assertThrows(
            RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                request("GET", "/products/42%2Fadmin")
            )
        );
    }

    @Test
    void stillRejectsTraceMethod() {
        StrictHttpFirewall firewall = firewallWithMatrixVariables();

        assertThrows(
            RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                request("TRACE", "/products/42;color=red")
            )
        );
    }
}
```

### Reading the Results

- **Baseline PASS:** default blocks `;`, confirming the requirement genuinely needs an exception.
- **Valid case PASS:** the change admits the exact intended request format.
- **Encoded slash PASS:** the exception did not disable `%2F` rejection.
- **TRACE PASS:** the exception did not disable HTTP method allowlisting.

In Spring Security, direct firewall rejections throw `RequestRejectedException`. At the HTTP integration tier, the resulting status code depends on `RequestRejectedHandler` and surrounding layers; **do not rely solely on "seeing 400" as proof**.

A stronger test also checks semicolons on sensitive paths and combined encoding variants:

```java
@Test
void semicolonDoesNotImplicitlyPermitEncodedSlash() {
    StrictHttpFirewall firewall = firewallWithMatrixVariables();

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(
            request("GET", "/admin;view=all%2Fsecrets")
        ));
}
```

Here `;` is permitted by the exception, yet `%2F` must still be blocked. This **combined case** catches overly broad firewall relaxations.

> **Scope of unit tests:** These tests directly verify acceptance/rejection in `StrictHttpFirewall`. They do not yet prove `SecurityFilterChain` selection, `catalog:read` enforcement, controller matrix variable binding, or proxy path handling.

## 6. Adding Servlet Integration Tests

Once configured, use Spring Boot Test + MockMvc + Spring Security Test to test the full request path. The example below assumes `FirewallConfiguration`, `SecurityConfiguration`, `ProductController`, and test dependencies are present.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ProductFirewallIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(authorities = "catalog:read")
    void matrixVariableReachesControllerWhenAuthorized() throws Exception {
        mvc.perform(get("/products/42;color=red"))
            .andExpect(status().isOk())
            .andExpect(content().string("42:red"));
    }

    @Test
    @WithMockUser // Lacks catalog:read.
    void firewallAllowedRequestStillNeedsAuthorization() throws Exception {
        mvc.perform(get("/products/42;color=red"))
            .andExpect(status().isForbidden());
    }
}
```

These two tests verify the **application outcome**: a request passing the firewall reaches the controller only when authorized. This matters especially for matrix-variable URLs because the path evaluated by security matchers can differ from the full form seen by the controller.

**Be cautious when asserting status codes:** For `%2F` URLs, the default `DefaultRequestRejectedHandler` may rethrow `RequestRejectedException` rather than writing HTTP 400. If the app configures `HttpStatusRequestRejectedHandler(400)`, assert 400; otherwise assert the exception or behavior matching your active handler. Never hardcode an HTTP status without checking the real execution path.

Standalone API illustration for **returning 400**:

```java
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.firewall.HttpStatusRequestRejectedHandler;

void configureRejectedResponse(FilterChainProxy chain) {
    // Illustrative when you own the FilterChainProxy configuration.
    chain.setRequestRejectedHandler(
        new HttpStatusRequestRejectedHandler(400)
    );
}
```

This snippet **only illustrates the API**, not a bean to copy verbatim into an app—most projects let Spring Security construct `FilterChainProxy`. If changing the handler, configure it at the integration point appropriate for your version and architecture instead of creating a second chain.

## 7. Testing the Equivalent Exception in WebFlux

For Reactive apps, use a `StrictServerWebExchangeFirewall` bean. Never use Servlet's `StrictHttpFirewall` in WebFlux.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class ReactiveFirewallConfiguration {

    @Bean
    StrictServerWebExchangeFirewall httpFirewall() {
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();

        firewall.setAllowSemicolon(true);
        return firewall;
    }
}
```

### 7.1. Testing Reactive at the Firewall Layer

With `spring-test` and `reactor-test`, test the `Mono` returned by the firewall using `StepVerifier`. `Mono.defer` ensures both synchronous exceptions thrown on invocation and errors emitted inside the stream are captured by `StepVerifier`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveFirewallExceptionTest {

    private static Mono<ServerWebExchange> validate(
            StrictServerWebExchangeFirewall firewall,
            String rawUri) {

        return Mono.defer(() -> firewall.getFirewalledExchange(
            MockServerWebExchange.from(
                MockServerHttpRequest.get(rawUri).build()
            )
        ));
    }

    @Test
    void defaultRejectsSemicolon() {
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();

        StepVerifier.create(validate(
                firewall, "/products/42;color=red"))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }

    @Test
    void allowsExpectedPathButStillBlocksEncodedSlash() {
        StrictServerWebExchangeFirewall firewall =
            new StrictServerWebExchangeFirewall();
        firewall.setAllowSemicolon(true);

        StepVerifier.create(validate(
                firewall, "/products/42;color=red"))
            .expectNextCount(1)
            .verifyComplete();

        StepVerifier.create(validate(
                firewall, "/products/42%2Fadmin"))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

To cover HTTP methods in WebFlux, construct `MockServerHttpRequest.method(HttpMethod.TRACE, URI.create(...))` and assert `ServerExchangeRejectedException`. That tests method allowlisting specifically without mixing in controller behavior.

At the HTTP layer, Spring Security docs describe `HttpStatusExchangeRejectedHandler` returning 400 by default when the WebFlux firewall rejects a request. Proxies, gateways, or custom handlers may alter external behavior, so add `WebTestClient` integration tests against the running app.

## 8. Testing on the Real Network Path, Not Just in Test Frameworks

Mock requests do not fully simulate Nginx, load balancers, WAFs, CDNs, or Tomcat/Jetty/Undertow configs. A URL permitted in unit tests can be rejected or decoded by a container before reaching the firewall, and a URL expected to fail in the firewall may be blocked upstream first.

In an authorized test environment, send requests to staging:

```bash
# Valid case: preserves the exact semicolon in the path.
curl -i --path-as-is \
  'https://staging.example.test/products/42;color=red'

# Negative case: encoded slash must continue to be rejected at a defense tier.
curl -i --path-as-is \
  'https://staging.example.test/products/42%2Fadmin'

# Independent negative case: TRACE method must not be accepted.
curl -i -X TRACE --path-as-is \
  'https://staging.example.test/products/42;color=red'
```

These commands use illustrative domains. The valid case needs an identity with `catalog:read` or a matching test token. Getting 401 alone does not tell you whether the request cleared the firewall. When testing authenticated routes, use a properly authorized test account and keep credentials out of logs.

Correlate results across observation points:

| Observation Point | What to Clarify |
|---|---|
| Client/curl | HTTP status, redirects, response headers, expected body. |
| Reverse proxy/WAF | Did it rewrite, decode, normalize, or reject the URL before the app? |
| Spring Security app | Did `RequestRejectedException`/`ServerExchangeRejectedException` occur? Did it enter the security chain? |
| Authorization | Is a syntactically accepted request still blocked if permissions are lacking? |
| Controller | Were matrix variables bound properly? |
| Monitoring | Did firewall-rejection metrics spike unexpectedly after enabling the exception? |

More important than a single status code is **the rejecting reason and boundary**. On Servlet, a 400 may come from the container or a handler, and a 404 may simply mean an unmatched endpoint—completely different from a firewall rejection.

## 9. Passing Criteria and Easy-to-Miss Mistakes

### 9.1. Pass/Fail Table

| Case ID | Condition | Passing Evidence |
|---|---|---|
| FW-00 | Default firewall, request with `;` | Test confirms `RequestRejectedException` or `ServerExchangeRejectedException`. |
| FW-01 | Only `allowSemicolon` enabled, valid request | Firewall test passes; authorized integration test reaches controller with expected output. |
| FW-02 | Only `allowSemicolon` enabled, URL contains `%2F` | Firewall still rejects; business handler never executes. |
| FW-03 | Only `allowSemicolon` enabled, `TRACE` | Firewall rejects due to disallowed HTTP method. |
| AUTH-01 | Valid request lacking `catalog:read` | Authorization blocks it; not misclassified as firewall rejection. |
| DEPLOY-01 | URL traverses real gateway/container | Evidence confirms constraints hold or identifies exact blocking tier. |

**A test suite with only FW-01 is insufficient.** Include at least FW-02 or FW-03, paired with real runtime authorization verification.

### 9.2. Common Implementation Mistakes

**Mistake 1 — Enabling multiple flags to fix one URL.** For example, enabling `setAllowSemicolon(true)`, `setAllowUrlEncodedSlash(true)`, and `setUnsafeAllowAnyHttpMethod(true)` together. That opens request shapes unrelated to matrix variables. Narrow back to the minimal exception and write negative tests for every excluded feature.

**Mistake 2 — Testing only HTTP status codes.** A 404 endpoint does not prove the firewall rejected it, nor does a 403 prove the firewall caught a malformed URL. Test exceptions at the firewall tier and full request/authorization behavior in integration tests.

**Mistake 3 — Testing pre-decoded paths.** `/products/42/admin` does not substitute for `/products/42%2Fadmin`. Test inputs must preserve the **raw request target** to catch encoded-slash handling issues. Watch how proxies and servlet containers transform paths.

**Mistake 4 — Testing with an under-privileged user.** Every request returns 401/403, leading the team to think the firewall is still guarding everything. First classify which layer rejected the request, then use a properly authorized test account to verify the happy path.

**Mistake 5 — Missing path-matching bypasses.** With matrix variables in URLs, security matchers may inspect a path stripped of path parameters while MVC still parses the matrix variable. Verify high-sensitivity routes (`/admin/**`, `/internal/**`) and enforce checks in the service layer as well.

**Mistake 6 — Running only in MockMvc.** App config may look right while containers, gateways, or WAFs alter requests. Staging verification over the real network path is mandatory before rollout.

**Mistake 7 — Confusing the firewall with other HTTP defenses.** `StrictHttpFirewall` does not replace CSRF tokens, CORS, CSP/HSTS, session fixation protection, or service-layer authorization. Adding a semicolon exception is never a reason to disable any of those controls.

## 10. Extension Exercises

Complete these three changes in your learning environment and record results in your own test table:

1. **Replace the matrix variable requirement with a query parameter:** change `/products/42;color=red` to `/products/42?color=red` and remove `setAllowSemicolon(true)`. Compare firewall baseline, routing, and authorization. This usually lets you keep tighter defaults.
2. **Add a combined case:** `GET /products/42;color=red%2Fadmin`. Predict and verify that the encoded slash stays rejected even though `;` is allowed.
3. **Add an authorization flow:** send the same valid request as users with and without `catalog:read`. Prove the `200`/`403` difference stems from access control, not the firewall.

Self-check questions:

- **Why is testing only "the exception succeeds" insufficient?** Because it fails to detect whether other guardrails were inadvertently relaxed.
- **If a gateway returns 400, can you conclude `StrictHttpFirewall` works?** No; you need proof the request reached the firewall or direct firewall-tier unit tests.
- **When `setAllowSemicolon(true)` is set on a global firewall bean, can it be scoped strictly to `/products/**`?** Not automatically; the flag applies to all requests passing through that firewall instance. Design explicit controls or change the URL format.
- **If a request passes the firewall but returns 403, what is the cause?** Most likely authorization or a subsequent security layer; inspect logs and active config to pinpoint accurately.
- **If matrix variables are not truly necessary, what is the preferred option?** Use query parameters and keep default firewall rules.

## 11. Completion Checklist

- [ ] Documented the business justification for `;`; never open exceptions without need.
- [ ] Proved the default baseline rejects the request.
- [ ] Enabled only `setAllowSemicolon(true)`, leaving all other URL/method flags at defaults.
- [ ] Verified both the valid case and at least one firewall-rejected case after the change.
- [ ] Verified the valid endpoint still enforces authentication/authorization.
- [ ] Distinguished firewall-layer exceptions from HTTP handler/proxy status codes.
- [ ] Tested on the system's real stack (Servlet or WebFlux).
- [ ] Verified through real proxies/containers when deploying to staging.
- [ ] Established monitoring and rollback procedures in case bypasses or broken dependencies appear.

## References

- [Spring Security — Servlet HttpFirewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): `StrictHttpFirewall`, matrix variables, default HTTP methods, handling `RequestRejectedException`.
- [Spring Security — StrictHttpFirewall API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html): `setAllowSemicolon`, `setAllowUrlEncodedSlash`, and rejection conditions.
- [Spring Security — Servlet FilterChainProxy API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/FilterChainProxy.html): request flow and `setRequestRejectedHandler`.
- [Spring Security — DefaultRequestRejectedHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/DefaultRequestRejectedHandler.html): default handler that rethrows exceptions.
- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): configuring `StrictServerWebExchangeFirewall` and rejection behavior.
- [Spring Security — StrictServerWebExchangeFirewall API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): `getFirewalledExchange` and protection options.
