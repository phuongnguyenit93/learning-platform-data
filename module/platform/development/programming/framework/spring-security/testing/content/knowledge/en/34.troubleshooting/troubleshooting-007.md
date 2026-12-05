# Endpoint Returns 200 Because Filters Are Disabled, Matchers Miss It, or permitAll Is Configured

In the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to verify **authentication, authorization, and HTTP protection** across Servlet and Reactive applications. `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC help build **allowed** and **denied** request cases. A dangerous failure occurs when a test or API returns **`200 OK`** for an endpoint that should reject unauthenticated or under-privileged callers.

For example, the contract requires `GET /api/reports/42` to allow only `ROLE_ADMIN`. Yet the test:

```java
mockMvc.perform(get("/api/reports/42"))
        .andExpect(status().isOk());
```

still PASSES without sending credentials. There are at least three distinct layers of root causes to separate:

1. **Filters disabled or not attached to the test client:** the request goes straight to the MVC controller, bypassing `FilterChainProxy`.
2. **Matcher misses the route:** Spring Security is active in the app, yet no `SecurityFilterChain` is selected for the actual URL/method.
3. **`permitAll` or overly broad rule:** the request passes through the security chain, yet the authorization policy lets it reach the controller.

In addition, a test might **think it is sending an anonymous request** when `@WithMockUser`, `defaultRequest`, a session/cookie, or `jwt()` already supplied an authentication. Therefore, `200` is only a symptom; you need to determine **where the actual request traveled, which principal it carried, and which rule permitted it**.

## 1. Confirm Whether 200 Is a Bug or Matches the Contract

Before editing configuration, write down an expected matrix **independent of the implementation**. For our sample app:

| Request | Identity | Policy | Expected |
| --- | --- | --- | --- |
| `GET /public/ping` | Anonymous | `permitAll` | `200` |
| `GET /api/reports/42` | Anonymous | Must log in, requires `ROLE_ADMIN` | `401` with HTTP Basic entry point |
| `GET /api/reports/42` | `ROLE_VIEWER` | Insufficient role | `403` |
| `GET /api/reports/42` | `ROLE_ADMIN` | Sufficient role | `200` |
| `GET /api/reports/42` | Wrong Basic password | Unauthenticated | `401` |
| `GET /api/unknown` | `ROLE_ADMIN` | No permitted route | `403` per `denyAll` rule in example |

**`401` and `403` are not invariant rules across every configuration.** APIs using HTTP Basic/Bearer may return `401` for anonymous callers; form login may redirect `302`; custom entry points may produce different responses. This lesson intentionally uses **HTTP Basic**, disables form login, and defines a `denyAll` fallback to keep expectations transparent.

Before concluding a `200` response is a security bypass, also check:

- Is the request hitting the **exact HTTP method, URI, context path, and servlet path**?
- Is there an `Authorization` header, cookie/session, or principal from a test fixture?
- Does the returned body come from the expected controller or a different handler?
- Is the endpoint public by business contract, or only "permitted" unintentionally?

A test asserting only status `200` does not show it came from the **right** handler, and certainly does not prove authentication/authorization are working.

## 2. Quick Diagnostic Tree: From Request to Policy

```mermaid
flowchart TD
    A["Protected endpoint unexpectedly returns 200"] --> B{"Does request carry mock principal/old session?"}
    B -->|Yes| C["Create clean anonymous request; remove @WithMockUser, defaultRequest, cookies"]
    B -->|No| D{"Does client run SecurityFilterChain?"}
    C --> D
    D -->|No| E["Check addFilters=false, standaloneSetup, missing springSecurity()"]
    D -->|Yes| F{"Does any chain match the request?"}
    F -->|No| G["Check securityMatcher, @Order, fallback chain"]
    F -->|Yes| H{"Which authorization rule matches first?"}
    H -->|Broad permitAll| I["Order specific rules first, narrow permitAll"]
    H -->|Rule requires role| J["Verify principal/authorities and method security"]
    E --> K["Re-run 200/401/403 tests"]
    G --> K
    I --> K
    J --> K
```

Work through this sequence rather than editing `securityMatcher`, `requestMatchers`, CSRF, authentication mechanisms, and expected statuses all at once. Changing multiple layers simultaneously makes it hard to know which change resolved the problem.

## 3. First Cause: MockMvc Is Not Running Spring Security Filters

In **Spring MVC Servlet**, `FilterChainProxy` is the servlet filter dispatching internal `SecurityFilterChain`s. If `MockMvc` bypasses this filter layer, controllers still run normally. That produces a **false positive**: the `200` test passes because security was never evaluated.

### 3.1. standaloneSetup: Useful for Controllers, Insufficient for Security

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

MockMvc controllerOnly = MockMvcBuilders
        .standaloneSetup(new ReportController())
        .build();

controllerOnly.perform(get("/api/reports/42"))
        .andExpect(status().isOk()); // Does NOT prove it is protected!
```

This assumes `ReportController` has no dependencies and its report-reading handler returns `200`. `standaloneSetup` fits **controller unit/slice tests**, yet does not automatically load the full Spring Security application context or security filters.

When the goal is verifying HTTP permissions, use a `WebApplicationContext` containing the security chain:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

MockMvc secured = MockMvcBuilders.webAppContextSetup(context)
        .apply(springSecurity())
        .build();
```

Here `context` is the Servlet test `WebApplicationContext`, which has loaded `springSecurityFilterChain`. `.apply(springSecurity())` integrates Spring Security Test with `MockMvc`; it does not invent policies if the context lacks security configuration.

### 3.2. @AutoConfigureMockMvc(addFilters = false)

In a Spring Boot test, the following configuration is an **immediate red flag to inspect** when a protected endpoint unexpectedly returns `200`:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = false)
class ControllerWithoutServletFiltersTest {
    // Servlet Filters, including Spring Security filters, are not
    // auto-registered into MockMvc under this configuration.
}
```

`addFilters = false` can be used intentionally to test a controller **without filters**. It is **unsuitable** if the test claims to prove the endpoint is enforced by `SecurityFilterChain`. For security integration tests, use `@AutoConfigureMockMvc` and ensure the config loads the right filter chain.

`@WebMvcTest` also requires care: it loads a partial context and typically integrates Spring Security per slice settings, yet **you cannot assume all production security beans were loaded**. A default security chain differing from production can make tests pass for the wrong reason. When testing production policy, import the relevant configuration or use `@SpringBootTest` with a clear verification scope.

## 4. Complete Example: Proper Configuration and a 200/401/403 Regression Suite

Let's build a small Spring MVC app as a **baseline reference** before testing the three failure modes. Examples use Java 17+, Spring Boot 3.x, Spring Security 6.x, JUnit Jupiter, and `spring-security-test`. The `{noop}` passwords and users belong solely to test fixtures and must never be used in production.

### 4.1. Sample App Controller

```java
package example.securitydiagnostics;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/public/ping")
    String ping() {
        return "pong";
    }

    @GetMapping("/api/reports/{id}")
    String read(@PathVariable("id") long id) {
        return "secret-report:" + id;
    }
}
```

### 4.2. Real Filter Chain Configuration

Avoid restricting the whole chain's scope with a narrow matcher in the baseline example; a single chain with a `denyAll` fallback protects all undeclared requests:

```java
package example.securitydiagnostics;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class DiagnosticSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                    .requestMatchers("/public/ping").permitAll()
                    .requestMatchers("/api/reports/**").hasRole("ADMIN")
                    .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .formLogin(AbstractHttpConfigurer::disable)
                .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
                User.withUsername("viewer")
                    .password("{noop}pw").roles("VIEWER").build(),
                User.withUsername("admin")
                    .password("{noop}pw").roles("ADMIN").build());
    }
}
```

The policy requires authority `ROLE_ADMIN`. Spring Security prepends `ROLE_` by default when using `hasRole("ADMIN")`; in tests, `roles("ADMIN")` generates `ROLE_ADMIN`. Do not confuse this with OAuth2 Resource Server `SCOPE_reports.read` authorities.

### 4.3. Test Using Real Spring Security Filters

```java
package example.securitydiagnostics;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(classes = ReportSecurityRegressionTest.TestApp.class)
@AutoConfigureMockMvc
class ReportSecurityRegressionTest {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({DiagnosticSecurityConfig.class, ReportController.class})
    static class TestApp {}

    @Autowired MockMvc mvc;

    @Test
    void publicEndpoint_anonymousGets200() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(content().string("pong"))
            .andExpect(header().string(
                    "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void protectedEndpoint_anonymousMustGet401() throws Exception {
        mvc.perform(get("/api/reports/42"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedViewer_lackingRoleMustGet403()
            throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(httpBasic("viewer", "pw")))
            .andExpect(status().isForbidden());
    }

    @Test
    void authorizedAdmin_gets200AndExpectedBody() throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(httpBasic("admin", "pw")))
            .andExpect(status().isOk())
            .andExpect(content().string("secret-report:42"));
    }

    @Test
    void wrongBasicPassword_mustGet401() throws Exception {
        mvc.perform(get("/api/reports/42")
                .with(httpBasic("admin", "bad-password")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void sufficientRoleWithoutMatchingRouteRule_mustGet403()
            throws Exception {
        mvc.perform(get("/api/unknown")
                .with(httpBasic("admin", "pw")))
            .andExpect(status().isForbidden());
    }
}
```

In this sample setup, Spring Security adds `X-Content-Type-Options: nosniff` by default. Thus a public `200` response **still carries security headers** if the request passed through the chain. That is a useful signal for distinguishing `permitAll` from bypassed filters, **yet not absolute proof**: an application might disable headers or write them itself. Always pair it with `401/403` tests on protected endpoints.

**Value of negative tests:** if someone accidentally adds `@AutoConfigureMockMvc(addFilters = false)`, changes the rule to `permitAll`, or lets the request fall outside every chain, the anonymous `401` test turns red. If you only keep the admin `200` test, all three mistakes slip through unnoticed.

## 5. Second Cause: securityMatcher Misses the Endpoint

A `SecurityFilterChain` bean does not necessarily protect every URL. When you set `securityMatcher(...)`, you restrict **the scope to which the entire chain applies**.

Broken configuration example:

```java
@Bean
SecurityFilterChain onlyInternal(HttpSecurity http)
        throws Exception {
    return http
        // Only this chain exists, applying only to /api/internal/**.
        .securityMatcher("/api/internal/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasRole("ADMIN"))
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

If there is **no other chain or fallback chain**, `GET /api/reports/42` **does not match** `/api/internal/**`. `FilterChainProxy` finds no applicable `SecurityFilterChain`; the request can reach the controller and return `200` even without authentication. `anyRequest().hasRole("ADMIN")` here applies only **inside the selected chain**.

Two distinct matcher levels:

| API | What does it select? | If it does not match |
| --- | --- | --- |
| `http.securityMatcher("/api/internal/**")` | Whether to run the **entire security chain** | That chain's filters are not applied to the request |
| `authorizeHttpRequests(auth -> auth.requestMatchers(...))` | Which **authorization rule** applies inside the chosen chain | Evaluates next rule or `anyRequest` |
| `anyRequest().denyAll()` | Denies everything remaining **inside the current chain** | Does not protect URLs outside `securityMatcher` |

### Fix: Proper Matchers and Explicit Fallback

If you want an API chain applying only to `/api/**`, while other URLs remain protected by a fallback:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http.securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/reports/**").hasRole("ADMIN")
            .anyRequest().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain fallbackChain(HttpSecurity http)
        throws Exception {
    return http
        // No securityMatcher restriction: catches remaining requests.
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

In a real `@Configuration` class, import `@Bean`, `@Order`, `HttpSecurity`, `SecurityFilterChain`, and `Customizer`. This is an **alternative example** replacing the single-bean chain in section 4; do not load conflicting beans into the same test context simultaneously. `@Order(1)` selects the API chain first; the fallback catches remaining URLs.

**Subtle bug:** giving a chain with `securityMatcher("/**")` and `permitAll` `@Order(1)` prevents an `@Order(2)` admin/API chain from **ever being selected**. `FilterChainProxy` selects the **first matching chain**, rather than merging rules across all chains.

## 6. Third Cause: permitAll Is Too Broad or Misordered

`permitAll` is an **intentional** authorization decision: it allows both anonymous and authenticated users to access the specified resources. If a rule is overly broad, the protected endpoint returns `200` because the policy **genuinely permits it**.

Broken example:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .requestMatchers("/api/reports/**").hasRole("ADMIN")
    .anyRequest().denyAll());
```

The first rule already matches `/api/reports/42`, so the subsequent `hasRole("ADMIN")` rule never gets a chance to decide the request. Depending on DSL and version, the framework may reject certain unreachable rules or merely warn, so check both configuration **and HTTP behavior**.

Correct setup for the example contract:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers("/api/reports/**").hasRole("ADMIN")
    .anyRequest().denyAll());
```

Another variant is matching the **wrong HTTP method**:

```java
// Only restricts POST; GET can fall through to overly broad permitAll.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/api/reports/**")
        .hasRole("ADMIN")
    .anyRequest().permitAll());
```

With this config, `GET /api/reports/42` passes through the `permitAll` fallback. Add an appropriate `GET` rule or replace the fallback with `denyAll` per real contract. Also verify `/**`, `/api/*`, `/api/**`, paths with context paths, trailing slashes, URL encoding, or multiple servlets so matchers do not cover a different scope than intended.

### permitAll Is Completely Different from web.ignoring()

| Configuration | Does filter chain run? | Endpoint authorization | Notable point |
| --- | --- | --- | --- |
| `requestMatchers("/public/**").permitAll()` | **Yes**, if the chain matches | Allowed | Security headers and other filters can still run |
| `web.ignoring().requestMatchers("/public/**")` | **Skips** the Spring Security chain for that path | Not evaluated in chain | Can lose security headers/related filters |
| No `SecurityFilterChain` matches | No chain security filters run | No authorization decision from chain | Handler may return `200` if no other guard exists |

`WebSecurityCustomizer` example reserved strictly for resources that genuinely should be ignored:

```java
@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring()
            .requestMatchers("/static/public-assets/**");
}
```

Do not move a policy-governed route into `ignoring()` just to "fix a 403." For most public routes, `permitAll` preserves security filters and headers. **Invalid Basic credentials can still be rejected by the authentication filter even on a `permitAll` route**, because `permitAll` does not disable authentication filters running before authorization.

## 7. Using a Probe Filter to Distinguish "Chain Didn't Run" from "permitAll"

When stronger proof than security headers is needed, you can temporarily attach a **test/diagnostic-only probe filter** to the `SecurityFilterChain` under inspection. The probe marks the `HttpServletRequest` without logging tokens or passwords.

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.web.filter.OncePerRequestFilter;

final class SecurityChainProbeFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {
        request.setAttribute("probe.security-chain-hit", Boolean.TRUE);
        chain.doFilter(request, response);
    }
}
```

Register the probe in the chain under test:

```java
http.addFilterBefore(new SecurityChainProbeFilter(),
        AuthorizationFilter.class);
```

This snippet requires importing `org.springframework.security.web.access.intercept.AuthorizationFilter` and must be added while configuring `HttpSecurity` **before `http.build()`**. Do not declare the probe as a container-registered Servlet filter bean if the goal is proving it executes **inside** the security chain; double registration can mislead tests.

In `MockMvc`:

```java
import static org.hamcrest.Matchers.equalTo;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.request;

mvc.perform(get("/public/ping"))
    .andExpect(status().isOk())
    .andExpect(request().attribute(
            "probe.security-chain-hit", equalTo(Boolean.TRUE)));
```

If `/public/ping` is `permitAll` **inside the chain containing the probe**, the marker is present. If the request was bypassed via `web.ignoring()`, unmatched `securityMatcher`, or `MockMvc` running without filters, the marker is absent.

**Diagnostic limitation:** a probe placed before `AuthorizationFilter` will not necessarily run if an **earlier** authentication filter stops the request (e.g., wrong HTTP Basic password). Thus, an absent marker on a 401 request does not automatically prove the chain never ran. Use a public credential-free request or compare multiple cases; combine the probe with inspecting the filter chain and 401/403 tests.

## 8. Inspecting the List of SecurityFilterChains and Selected Chain

In Servlet apps, Spring Security builds `FilterChainProxy` with one or more `SecurityFilterChain` instances. You can inspect its structure after context startup:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.SecurityFilterChain;

class SecurityChainStructureTest {

    @Autowired
    @Qualifier("springSecurityFilterChain")
    FilterChainProxy proxy;

    @Test
    void filterChainsAreInitialized() {
        assertThat(proxy.getFilterChains()).isNotEmpty();

        for (SecurityFilterChain chain : proxy.getFilterChains()) {
            assertThat(chain.getFilters()).isNotEmpty();
            // If needed, inspect filter class names; do not print credentials.
        }
    }
}
```

This example must live inside a **Spring test context containing the `springSecurityFilterChain` bean**, such as `@SpringBootTest` in section 4; a standalone test class without the Spring Test extension will not inject the bean. Do not check only `getFilterChains().size()` and conclude your URL is protected. A chain existing **does not mean** a specific request matches that chain.

When investigating matchers, you can iterate `chain.matches(request)` using a `MockHttpServletRequest` constructed with the **exact** servlet path/context path/method of the real request. However, some matchers rely on Spring MVC handler mappings or servlet context, so **HTTP integration tests via `MockMvc` remain the decisive proof**, while manual matcher inspection is a diagnostic aid.

### Evidence to Gather Together

- Does an anonymous `GET /api/reports/42` test return `401` or `200`?
- Do public responses carry default security headers, if config has not disabled them?
- Is the `springSecurityFilterChain` bean present with the expected number of chains?
- Which chain matches the URL and at what `@Order`?
- Does `probe.security-chain-hit` appear on a request targeting the expected chain?
- Are `@WithMockUser`, `jwt()`, a session/cookie, or `defaultRequest` supplying authentication beforehand?

Never log bearer tokens, session cookies, Basic passwords, client secrets, or personal info into CI logs during diagnostics.

## 9. An "Anonymous" Request May Actually Already Carry an Identity

Not every request lacking an `Authorization` header is anonymous in tests. Other authentication sources include:

| Source | Example | Why it easily makes an endpoint return 200 |
| --- | --- | --- |
| `@WithMockUser` | Annotation on test method or class | Test's `SecurityContext` already holds a role |
| `.with(user(...))` | MockMvc request post-processor | Creates a mock authentication directly |
| `.with(jwt())` / `opaqueToken()` | Mock token in Resource Server test | Supplies mock authorities, skips decoder |
| `MockMvcBuilders.defaultRequest(...)` | Sets default principal/session | Every request on that client inherits the fixture |
| Reused `MockHttpSession` | Prior request logged in | Subsequent requests carry authenticated session |
| `WebTestClient.mutateWith(mockUser())` | Mutated Reactive client | Requests using that client carry mock authentication |
| Custom test `SecurityContextHolder` | Manually set thread-local without cleanup | Can leak identity scope across unit/integration tests |

Example of a request mistakenly thought to be anonymous:

```java
@Test
@WithMockUser(username = "admin", roles = "ADMIN")
void testNamedAnonymousButActuallyRunsAsAdmin() throws Exception {
    mvc.perform(get("/api/reports/42"))
        .andExpect(status().isOk());
}
```

This test is **allowed** to return `200` under the `ROLE_ADMIN` policy. It does not prove anonymous access works. To test anonymous behavior, use a test method **without** `@WithMockUser`, without inheriting a class-level annotation, and without reusing a logged-in session/cookie. When overriding mock context is truly needed, set up/clear the context in the proper lifecycle.

`@WithMockUser` and `jwt()` are great for authorization tests, yet **do not confirm authentication filters received and verified real credentials**. To test HTTP Basic, use `httpBasic(...)`; to test real JWTs, send a Bearer token signed with a test key and configure a matching decoder.

## 10. Diagnostic Matrix: Identifying the Cause from Observations

| Controlled observation | Highest-probability suspect | Next verification step |
| --- | --- | --- |
| Standalone `MockMvc` returns 200, Spring-context client returns 401 | Standalone lacks security filters | Ensure security suite uses filter-enabled client |
| `@AutoConfigureMockMvc(addFilters=false)` returns 200 | Filters bypassed in test | Restore default auto-configured filters |
| Endpoint A returns 401, endpoint B still returns 200 anonymously | B's chain matcher or authorization rule is wrong | Inspect `securityMatcher`, actual URL, `permitAll` |
| Request matches no chain even though security beans exist | `securityMatcher` too narrow or missing fallback chain | Inspect all `@Order` values and fallback |
| Chain matches and probe runs, yet anonymous still gets 200 | `permitAll` too broad or wrong authorization rule | Inspect `requestMatchers` order and HTTP methods |
| Real anonymous returns 401, `@WithMockUser` returns 200 | Correct behavior when role matches | Do not confuse mock principal with anonymous |
| Admin has role yet gets 403 on POST | CSRF or mismatched authority/method | Separate `csrf()` from authorization test |
| Test returns 302 instead of 401 | Form login entry point | Verify contract, do not blindly alter status |
| `403` despite valid credentials and right role | `ROLE_` vs `SCOPE_`, tenant/owner guard, or method security | Check service-layer rules and authorities |
| 200 body comes from unexpected endpoint | Different URI/mapping/controller | Assert body/handler, not just HTTP status |

**Distinguish the three failure layers:** filter not running = no enforcement from the chain; matcher misses = chain not selected or a different rule matched; `permitAll` = chain ran and allowed it by policy. Fixes and regression tests differ for each group.

## 11. Special Cases: Method Security, CSRF, and Custom Filters

Even when `SecurityFilterChain` is active, an endpoint may still return `200` because **method security did not run**. For instance, `@PreAuthorize` on a service has no effect if `@EnableMethodSecurity` is missing or code calls the method via self-invocation rather than through a Spring proxy. In that situation, inspect more than `requestMatchers`; ensure an HTTP test reaches the real service to verify method-level policy.

```java
@PreAuthorize("hasRole('ADMIN')")
public String adminOnly() {
    return "secret";
}
```

To test this annotation, calls must pass through the Spring proxy bean with method security enabled. Calling `new MyService().adminOnly()` in a unit test does not prove `@PreAuthorize` will execute.

For CSRF on Servlet, POST/PUT/PATCH/DELETE requests can be rejected with `403` **before** reaching authorization. Hence, when debugging an **unexpected 200** on GET, start with GET to exclude CSRF; when testing roles on POST, supply valid CSRF with `.with(csrf())`. Keep a separate missing-CSRF test to ensure you never accidentally disable CSRF protection.

Custom filters can also bypass controllers or sit at the wrong position. For example, a custom JWT filter that fails to reject invalid tokens may let a request through with weak authentication. Inspect filter ordering, determine which handler enforces authentication/authorization, and add invalid-token/under-privileged cases. Never treat debug logs or "the filter was called" as proof in place of denial assertions.

## 12. WebFlux Variant: SecurityWebFilterChain and WebTestClient

Spring WebFlux **does not** use Servlet `FilterChainProxy`/`MockMvc` in the same way. It uses `SecurityWebFilterChain`, `WebFilter`, and `ReactiveSecurityContextHolder`. Still, the diagnostic model is identical: does the client run WebFlux security, does a chain match the exchange, and are authorization rules right?

WebFlux security config example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveDiagnosticSecurity {

    @Bean
    SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
        return http.authorizeExchange(exchange -> exchange
                    .pathMatchers("/public/**").permitAll()
                    .pathMatchers("/api/reports/**").hasRole("ADMIN")
                    .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

To verify rules through the WebFlux application context:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(springSecurity())
        .configureClient()
        .build();

client.get().uri("/api/reports/42")
        .exchange()
        .expectStatus().isUnauthorized();

client.mutateWith(mockUser("viewer").roles("VIEWER"))
    .get().uri("/api/reports/42")
    .exchange().expectStatus().isForbidden();

client.mutateWith(mockUser("admin").roles("ADMIN"))
    .get().uri("/api/reports/42")
    .exchange().expectStatus().isOk();
```

This example requires a WebFlux `context` with the `/api/reports/42` handler and the config above; `mockUser()` calls **mock** identity in the Reactor context. If `WebTestClient.bindToController(...)` is used without configuring security filters, requests can go directly to the handler. If `bindToServer()` is used, real HTTP requests go to a server: client-side `mockUser()` mutations do not become HTTP credentials for the remote server. In that case, send Basic/Bearer headers and configure server security properly.

### Missed Matchers in WebFlux

`ServerHttpSecurity.securityMatcher(...)` likewise limits the **entire security chain**. With multiple `SecurityWebFilterChain`s, `@Order` and matchers determine which chain is chosen; `anyExchange().denyAll()` does not protect exchanges outside the chain's scope. A narrow chain without a fallback can leave other endpoints unchecked by that chain. Do not copy Servlet `HttpSecurity` `securityMatcher` syntax straight into WebFlux without the appropriate `ServerWebExchangeMatcher`.

## 13. Investigating JWT/OAuth2/OIDC When an Endpoint Unexpectedly Returns 200

Common post-processors:

| Tool | Purpose | What is **not** proven |
| --- | --- | --- |
| `MockMvc.with(jwt())` | Mocks `JwtAuthenticationToken` and authorities | Signature/issuer/audience/exp via `JwtDecoder` |
| `MockMvc.with(opaqueToken())` | Mocks opaque-token authentication | Real HTTP introspection endpoint |
| `WebTestClient.mutateWith(mockJwt())` | Mocks JWT authentication in WebFlux | Reactive JWT decoder and Bearer filter |
| `mockOidcLogin()` | Mocks an OIDC logged-in principal | Authorization code flow, nonce/state, ID token verification |
| `@WithMockUser` | Mock username/password authentication | Login/Basic credential verification |

If an API is expected to reject invalid Bearer tokens yet `.with(jwt())` returns `200`, that result can be **expected for a mocked test**: the token-decoding filter was bypassed for the test's goal. To prove the real trust boundary, send `Authorization: Bearer ...` and use an actual decoder/introspector in the test context.

When an endpoint requires `SCOPE_reports.read` while `mockJwt()` only grants `ROLE_ADMIN`, the two authorities are not automatically equivalent. Read the application's actual `hasRole`, `hasAuthority`, and claim-to-authority converter. Also check whether granting `permitAll` to login callbacks or public metadata accidentally covers all `/api/**` routes.

## 14. Controlled Debugging Techniques in CI

To track down an unexpected `200`, follow a safe, repeatable sequence:

1. **Fix the request:** method, URI, host/context path, non-sensitive headers, credential type, and expected status.
2. **Create two opposing cases:** anonymous must be denied and an authorized principal must be allowed.
3. **Verify the client actually runs security:** check `@AutoConfigureMockMvc`, `standaloneSetup`, `springSecurity()`, and test slices.
4. **Inspect active chains:** `FilterChainProxy#getFilterChains()`, chain order, matchers, fallbacks, and custom filters.
5. **Inspect authorization policy:** `permitAll`, rule ordering, `anyRequest`, method-specific matchers, chain-scoped security matchers.
6. **Isolate principal:** remove default `@WithMockUser`, stale sessions, and unnecessary mock JWTs.
7. **Enable controlled security logging only in test profiles** when needed; avoid logging tokens/passwords/cookies and never leave arbitrary DEBUG/TRACE enabled in production.
8. **Change one cause at a time**, re-run the same cases, and preserve the negative test as a regression test.

When logging is needed, local test configuration can look like:

```properties
# Only in test environments authorized to observe security decisions.
logging.level.org.springframework.security=DEBUG
```

Limit logs and scrub sensitive data before attaching to CI artifacts. Security logs **help explain** chains/filters/rules; they never replace HTTP assertions and side-effect checks.

## 15. Minimum Regression Suite to Prevent Unexpected 200 Bugs

| Test case | Expected under baseline config | Bug prevented |
| --- | --- | --- |
| Public anonymous GET | `200` and body `pong` | Tightening security too far, accidentally blocking public |
| Protected anonymous GET | `401` | Filters bypassed, missed matcher, overly broad `permitAll` |
| Protected VIEWER GET | `403` | Role rule loosened, wrong authority |
| Protected ADMIN GET | `200`, right body | Right permissions yet wrong handler or over-blocking |
| Wrong Basic password | `401` | Authentication filter/provider disabled or tests only using mocks |
| Unpermitted URL | `403` for ADMIN | `denyAll` fallback genuinely enforced |
| Public response security headers | Present when defaults enabled | Detects bypassed filters on public routes |
| POST right role, missing CSRF | `403` when CSRF enabled | Unintentional CSRF disablement |

You do not need hundreds of combinations at the integration layer when unit tests already cover fine-grained authorization rules. However, **never drop denial cases**: they are the earliest sensors when a matcher, filter, or `permitAll` change widens policy.

## 16. Mistakes to Avoid

**Seeing a `SecurityFilterChain` bean and assuming every URL is safe.** A chain with a narrow matcher may leave other URLs unprotected. Always test specific URLs and fallbacks.

**Seeing `200` and changing expected status to `200` to make the pipeline green.** Only change expectations if the official business contract changed. Otherwise, you are hiding a vulnerability.

**Using `standaloneSetup` for security integration tests.** It is great for controller unit tests, yet requires proper security filter wiring when testing authorization.

**Using `@AutoConfigureMockMvc(addFilters = false)` in permission tests.** This can disable the very mechanism you intend to test.

**Confusing `securityMatcher` and `requestMatchers`.** One selects the chain, the other selects rules inside the chain. `anyRequest().denyAll()` has no effect outside the chain.

**Placing a wildcard `permitAll` before sensitive rules.** Narrow rules become unreachable; reorder them and keep negative tests on protected endpoints.

**Forgetting `@Order` when multiple chains exist.** A broad chain ranked higher can shadow the entire API/admin chain.

**Assuming `permitAll` and `web.ignoring` are identical.** Both can return `200`, yet only `permitAll` keeps requests flowing through security filters when the chain matches.

**Confusing `@WithMockUser` with anonymous.** A test request carrying a test-configured authentication legitimately returns `200`; write a truly anonymous test.

**Assuming 403 always means missing role.** For POSTs, CSRF can reject before role checks run. Separate role tests from CSRF tests.

**Treating `mockJwt()` as proof the decoder ran.** Mock authentication skips many credential verification steps; test with real Bearer tokens when verifying trust boundaries.

**Turning on sensitive logs for debugging.** Never put tokens, cookies, passwords, or user data into CI logs or incident reports.

## 17. Checklist to Confirm Root Cause and Fix Safely

- The endpoint has a clearly documented **authorization contract**; the unexpected `200` was reproduced with a concrete request.
- Anonymous tests carry no `@WithMockUser`, default principals, logged-in sessions, or unintended mock JWTs.
- For Servlet, `MockMvc` runs `springSecurityFilterChain`; `standaloneSetup`/`addFilters=false` are not used for permission tests.
- For Reactive, `WebTestClient` properly binds/applies WebFlux security, or the real server runs `SecurityWebFilterChain`.
- Verified which chain matches the actual URI/method, `@Order` ordering, and fallbacks when multiple chains exist.
- Distinguished `securityMatcher` (chain scope) from `requestMatchers` (authorization rules).
- `permitAll` rules cover only public endpoints; no wildcard precedes sensitive rules.
- `web.ignoring` is not used to skip routes needing authentication, authorization, or security headers.
- Included at least one unauthenticated `401` test, one under-privileged `403` test, one authorized `200` test, and one invalid password/token test.
- For mutating requests, isolated CSRF and verified zero side effects when requests are denied.
- Did not confuse `ROLE_*` with `SCOPE_*` or assume `@PreAuthorize` runs when services are called outside a proxy.
- Preserved changes as regression tests rather than merely adjusting expected statuses to match current responses.

**Conclusion:** when a protected endpoint unexpectedly returns `200`, you cannot diagnose it by looking only at the controller or a single `hasRole(...)` line. Check in order: **does the client run security filters → does a chain match → which authorization rule decides → what identity does the actual request carry**. The three root causes—**disabled filters**, **missed matchers**, and **overly broad `permitAll`**—require different fixes, and all three must be locked down by negative `401/403` HTTP tests and positive `200` tests on the real Spring Security stack.
