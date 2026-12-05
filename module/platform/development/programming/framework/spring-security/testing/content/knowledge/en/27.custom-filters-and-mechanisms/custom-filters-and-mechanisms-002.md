# Integration testing to verify filter position in SecurityFilterChain

In the **Custom Filters and Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module, the goal is to verify authentication, authorization, and real HTTP protection using `spring-security-test`. You use `MockMvc` in Servlet applications and `WebTestClient` in Reactive applications, combined with `@WithMockUser`, `SecurityContext`, mocked JWT/OAuth2/OIDC, and **allowed or denied** test cases. When adding a custom security filter, merely testing that it runs is not enough: **the filter must sit in the right position in the security chain so that it sees the required identity, processes the request at the right time, and does not accidentally bypass other protection mechanisms**.

For example, an access logging filter needs to read the authenticated principal. If it runs **before** `BasicAuthenticationFilter`, the request may not have a principal yet when inspected. Conversely, a filter that needs to preprocess a request before authorization decisions must run **before** `AuthorizationFilter`. If placed after `AuthorizationFilter`, the filter might never execute when a request is rejected.

This lesson guides you through writing **integration tests with a real filter chain** using `MockMvc` to prove the relative order between custom filters and Spring Security filters. Alongside HTTP `200`/`401`/`403` tests, we will inspect request traces, test branches blocked before reaching the controller, inspect filter chain structure, and recognize differences with WebFlux's `SecurityWebFilterChain`.

## 1. Why does filter order determine security outcomes?

In Servlet applications, a request typically passes through components in the following relative order:

```mermaid
flowchart TD
    A["MockMvc / HTTP request"] --> B["FilterChainProxy (springSecurityFilterChain)"]
    B --> C["SecurityContextHolderFilter"]
    C --> D["BasicAuthenticationFilter"]
    D --> E["Custom filter after authentication"]
    E --> F["AnonymousAuthenticationFilter and related filters"]
    F --> G["ExceptionTranslationFilter"]
    G --> H["Custom filter before authorization"]
    H --> I["AuthorizationFilter"]
    I --> J["Custom filter after authorization"]
    J --> K["DispatcherServlet / Controller"]
```

The diagram focuses on the milestones needed for this lesson; the actual chain contains many other filters and varies depending on login mechanism, session, CSRF, CORS, Spring Security version, and application configuration. Meaningful milestones include:

- **After authentication:** the filter can read `SecurityContextHolder.getContext().getAuthentication()` if the login mechanism succeeded.
- **Before authorization:** the filter can collect data, check a business condition, or record a trace *before* `AuthorizationFilter` makes its decision.
- **After authorization:** the filter is only reached when preceding filters call `FilterChain.doFilter(...)`; if authorization denies access, downstream filters do not run.
- **Chain scope:** a `SecurityFilterChain` only applies to requests matching its `RequestMatcher`; a filter added to that chain does not automatically run for all URLs.

For a blocked request, the absence of a downstream filter's trace can itself be evidence of the expected position. A test that only checks that the controller returns `403` cannot prove whether your filter ran before or after the rejection point.

## 2. Distinguishing Servlet filters from Spring Security filters

In the Servlet ecosystem, two scopes are easily confused:

| Component | Where is it registered? | Testing implication |
| --- | --- | --- |
| Container-managed Servlet `Filter` | Via `FilterRegistrationBean`, `@WebFilter`, or servlet registration mechanisms | Runs in container filter order; may sit outside `FilterChainProxy` |
| Spring Security `FilterChainProxy` | Itself a Servlet filter typically named `springSecurityFilterChain` | Selects the matching `SecurityFilterChain` for a request and invokes its inner security filters |
| Custom filter added via `HttpSecurity.addFilterBefore/After` | Inside a `SecurityFilterChain` | Order is established relative to a known security filter type |
| `OncePerRequestFilter` | A base type for writing Servlet filters | Helps prevent duplicate execution per dispatch where appropriate, **does not define ordering itself** |
| Spring WebFlux `WebFilter` | Inside the WebFlux pipeline; can be added to `SecurityWebFilterChain` | Uses Reactor context and `WebTestClient`, not Servlet `FilterChain` directly |

A common configuration mistake is making a custom `Filter` a Spring bean that the container auto-registers, **while also** adding the same filter to `HttpSecurity`. The filter may then execute twice or run outside its intended position. If the goal is a filter inside Spring Security's chain, control registration so it is wired only in the right place; if the filter is also a bean, consider disabling automatic Servlet registration with a `FilterRegistrationBean` having `setEnabled(false)` and verify the application setup.

## 3. Filter registration APIs and what to prove

Spring Security Servlet provides common extension points:

```java
http.addFilterBefore(customFilter, BasicAuthenticationFilter.class);
http.addFilterAfter(customFilter, BasicAuthenticationFilter.class);
http.addFilterAt(customFilter, UsernamePasswordAuthenticationFilter.class);
```

| API | Meaning | What the test should assert |
| --- | --- | --- |
| `addFilterBefore(A, B.class)` | Places `A` before the registered order position for type `B` | `A` executes before `B` for requests passing through both |
| `addFilterAfter(A, B.class)` | Places `A` after the registered order position for type `B` | `A` sees state produced by `B`, provided `B` lets the request continue |
| `addFilterAt(A, B.class)` | Places `A` at the same order position as `B` | Do not rely on deterministic ordering among multiple filters at the same position; consider replacing the mechanism rather than just placing next to it |
| `securityMatcher(...)` | Selects the entire `SecurityFilterChain` for requests | Matching endpoints go through the chain containing the filter; other endpoints may use a different chain |
| `authorizeHttpRequests(...requestMatchers(...))` | Defines permissions **inside** the selected chain | A `permitAll` endpoint can still pass through custom filters in the same chain |

**Do not use `@Order` on an arbitrary filter to infer its position inside `SecurityFilterChain`.** `@Order` generally relates to bean/container filter ordering or ordering among chains, whereas `HttpSecurity` manages internal security filter ordering via its own registry. When an application has multiple chains, `@Order` on `SecurityFilterChain` beans determines the order in which they are evaluated to pick the first matching chain.

## 4. Example: testing one filter after HTTP Basic and two filters around AuthorizationFilter

Let's construct a Servlet scenario with three test filters:

1. `PrincipalProbeFilter` placed **after `BasicAuthenticationFilter`**; it writes the observed authentication name into the request attribute `probe.principal`.
2. `TraceFilter("before-authz")` placed **before `AuthorizationFilter`**; it appends a marker to the `probe.trace` attribute.
3. `TraceFilter("after-authz")` placed **after `AuthorizationFilter`**; it appends a marker to the same attribute **if the request is allowed through**.

Traces stay within the test request and do not log credentials or tokens. This is an observation technique for the example; in production, avoid writing sensitive data to responses or logs.

### 4.1. Filter reading principal after Basic Authentication

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

final class PrincipalProbeFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        request.setAttribute(
                "probe.principal",
                authentication == null ? "(none)" : authentication.getName());

        chain.doFilter(request, response);
    }
}
```

When a request carries valid HTTP Basic credentials, `BasicAuthenticationFilter` authenticates and puts the result into the security context before calling downstream filters. Therefore, this filter expects to see `alice` or `bob`. For a request without credentials, positioned **right after BasicAuthenticationFilter** and **before AnonymousAuthenticationFilter**, it may see `null`. When Basic credentials are wrong, `BasicAuthenticationFilter` may invoke the authentication entry point directly without calling the rest of the chain; in that case the probe does not run.

### 4.2. Filter recording execution order traces

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

final class TraceFilter implements Filter {

    private final String marker;

    TraceFilter(String marker) {
        this.marker = marker;
    }

    String marker() {
        return marker;
    }

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain)
            throws IOException, ServletException {

        String previous = (String) request.getAttribute("probe.trace");
        String next = previous == null ? marker : previous + ">" + marker;
        request.setAttribute("probe.trace", next);

        chain.doFilter(request, response);
    }
}
```

We use plain `Filter` for the two `TraceFilter` instances because the example wants to observe **each instance**. If we used two instances of the same `OncePerRequestFilter` subclass without distinguishing the "already filtered" marker name, duplicate-execution avoidance per request could make results confusing. In a real application, design registration and "once per request" semantics per dispatcher type intentionally.

### 4.3. SecurityFilterChain configuration and controller

The example targets Spring Boot 3.x / Spring Security 6.x (Jakarta Servlet). Minimal configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Configuration
@EnableWebSecurity
class ProbeSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.securityMatcher("/api/**")
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/api/public").permitAll()
                .requestMatchers("/api/private").hasRole("READER")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        http.addFilterAfter(
                new PrincipalProbeFilter(), BasicAuthenticationFilter.class);
        http.addFilterBefore(
                new TraceFilter("before-authz"), AuthorizationFilter.class);
        http.addFilterAfter(
                new TraceFilter("after-authz"), AuthorizationFilter.class);

        return http.build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}pw").roles("READER").build(),
            User.withUsername("bob")
                .password("{noop}pw").roles("GUEST").build());
    }
}

@RestController
class ProbeController {

    @GetMapping("/api/private")
    String privateResource() {
        return "private";
    }

    @GetMapping("/api/public")
    String publicResource() {
        return "public";
    }
}
```

Key points to understand:

- `securityMatcher("/api/**")` selects requests entering this chain; both `/api/private` and `/api/public` match.
- `permitAll()` on `/api/public` **does not mean earlier filters are skipped**.
- `hasRole("READER")` requires authority `ROLE_READER`. User `alice` has it, while `bob` only has `ROLE_GUEST`.
- `httpBasic(...)` processes the `Authorization: Basic ...` header. Tests send **real HTTP credentials through the filter**, rather than directly injecting a principal into `SecurityContext`.
- The test filters are instantiated **directly inside `HttpSecurity` configuration** without declaring extra Servlet filter beans, avoiding double registration.

Because `/api/**` is the only chain in this illustrative configuration, paths outside this scope must be controlled in a real application. A multi-chain system typically includes a fallback chain protecting unmatched requests; do not generalize this example's policy to an entire system while leaving other endpoints uncovered.

## 5. MockMvc integration tests verifying real behavior

Once `ProbeSecurityConfig` and `ProbeController` are in place, use `@SpringBootTest` with `@AutoConfigureMockMvc` so Spring Security filters are attached to `MockMvc`. The example below declares a minimal Spring Boot test context and imports only the two classes from Section 4, avoiding reliance on a larger application's component scan.

```java
import static org.hamcrest.Matchers.equalTo;
import static org.hamcrest.Matchers.nullValue;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.request;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(classes = FilterPositionIntegrationTest.TestApp.class)
@AutoConfigureMockMvc
class FilterPositionIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({ProbeSecurityConfig.class, ProbeController.class})
    static class TestApp {}

    @Test
    void readerDuQuyen_chayCaHaiPhiaAuthorization() throws Exception {
        mockMvc.perform(get("/api/private")
                .with(httpBasic("alice", "pw")))
            .andExpect(status().isOk())
            .andExpect(content().string("private"))
            .andExpect(request().attribute("probe.principal", equalTo("alice")))
            .andExpect(request().attribute(
                    "probe.trace", equalTo("before-authz>after-authz")));
    }

    @Test
    void daXacThucNhungThieuRole_dungTaiAuthorization() throws Exception {
        mockMvc.perform(get("/api/private")
                .with(httpBasic("bob", "pw")))
            .andExpect(status().isForbidden())
            .andExpect(request().attribute("probe.principal", equalTo("bob")))
            .andExpect(request().attribute(
                    "probe.trace", equalTo("before-authz")));
    }

    @Test
    void khongCredential_biYeuCauXacThuc() throws Exception {
        mockMvc.perform(get("/api/private"))
            .andExpect(status().isUnauthorized())
            .andExpect(request().attribute("probe.principal", equalTo("(none)")))
            .andExpect(request().attribute(
                    "probe.trace", equalTo("before-authz")));
    }

    @Test
    void saiMatKhau_dungNgayTaiBasicAuthentication() throws Exception {
        mockMvc.perform(get("/api/private")
                .with(httpBasic("alice", "wrong-password")))
            .andExpect(status().isUnauthorized())
            .andExpect(request().attribute("probe.principal", nullValue()))
            .andExpect(request().attribute("probe.trace", nullValue()));
    }

    @Test
    void permitAll_vanDiQuaCustomFilters() throws Exception {
        mockMvc.perform(get("/api/public"))
            .andExpect(status().isOk())
            .andExpect(content().string("public"))
            .andExpect(request().attribute("probe.principal", equalTo("(none)")))
            .andExpect(request().attribute(
                    "probe.trace", equalTo("before-authz>after-authz")));
    }
}
```

This is an integration test example using **HTTP Basic and a real SecurityFilterChain**. With the minimal context above, only the illustrative chain and controller exist. When moving to `@SpringBootTest` in a real application, ensure no higher-priority chain with `@Order` intercepts `/api/**` requests; databases or external services may need dedicated test configuration if they bring unrelated dependencies.

`httpBasic("alice", "pw")` in Spring Security Test generates the Authorization Basic header for the request; the **real authentication filter** processes the submitted username/password. Unlike `.with(user("alice"))` or `@WithMockUser`, this can detect if the Basic filter failed to run or if a filter reads the identity in the wrong order.

## 6. Interpreting evidence from the five HTTP cases

| Request | Result | `probe.principal` | `probe.trace` | Conclusion |
| --- | --- | --- | --- | --- |
| `alice` + valid password → `/api/private` | `200` | `alice` | `before-authz>after-authz` | Basic authenticates before probe; Authorization allows through |
| `bob` + valid password → `/api/private` | `403` | `bob` | `before-authz` | Probe reads principal, pre-authorization marker runs; post-authorization marker does not |
| No credentials → `/api/private` | `401` | `(none)` | `before-authz` | Probe runs after Basic with no authentication yet; authorization rejects anonymous |
| `alice` + wrong password → `/api/private` | `401` | No attribute | No attribute | Basic short-circuits before the request reaches the test filters |
| No credentials → `/api/public` | `200` | `(none)` | `before-authz>after-authz` | `permitAll` still lets the request pass through internal filters |

**What is proven:** within the same chain, the filter can observe the principal after HTTP Basic authenticates, runs before the authorization decision, and only reaches the post-authorization filter when the request is allowed through. This provides behavioral evidence complementing the ordering declared in `HttpSecurity`.

**What is not yet proven by these tests alone:** the absolute position of every filter in a Spring Security version, JWT token decoding/introspection, handling of all dispatch types, or the impact of other security chains. Those goals require separate tests.

## 7. Inspecting the structural order of FilterChainProxy

HTTP tests show runtime effects. To catch misplacement directly in configuration, we can also inspect the **filter list** built by `FilterChainProxy` after Spring initializes.

Illustrative example when the test context has only the `apiSecurity` chain from Section 4:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import jakarta.servlet.Filter;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.authentication.www.BasicAuthenticationFilter;

@SpringBootTest(classes = FilterPositionIntegrationTest.TestApp.class)
class FilterOrderStructureTest {

    @Autowired
    FilterChainProxy proxy;

    @Test
    void thuTuDuocGhiTrongSecurityFilterChain() {
        List<Filter> filters = proxy.getFilterChains()
                .get(0).getFilters();

        int basic = find(filters, BasicAuthenticationFilter.class);
        int probe = find(filters, PrincipalProbeFilter.class);
        int authorization = find(filters, AuthorizationFilter.class);
        int before = traceIndex(filters, "before-authz");
        int after = traceIndex(filters, "after-authz");

        assertTrue(basic < probe);
        assertTrue(probe < before);
        assertTrue(before < authorization);
        assertTrue(authorization < after);
    }

    private static int find(List<Filter> filters, Class<?> kind) {
        for (int i = 0; i < filters.size(); i++) {
            if (kind.isInstance(filters.get(i))) {
                return i;
            }
        }
        throw new AssertionError("Missing filter: " + kind.getName());
    }

    private static int traceIndex(List<Filter> filters, String marker) {
        for (int i = 0; i < filters.size(); i++) {
            if (filters.get(i) instanceof TraceFilter trace
                    && marker.equals(trace.marker())) {
                return i;
            }
        }
        throw new AssertionError("Missing TraceFilter: " + marker);
    }
}
```

**Scope note:** `getFilterChains().get(0)` only makes sense in a single-chain example. In a multi-chain application, locate the exact `SecurityFilterChain` matching the target URL before calling `getFilters()`; do not assume the first element is always the API chain. Some matchers depend on the servlet context or `HandlerMapping`, so select the chain using a test request built accurately for the application's configuration.

Structural inspection shows the order in the list, but by itself **does not prove** that the filter was actually invoked, saw a principal, or where a request stopped. Therefore, the structural test only complements the `MockMvc` HTTP cases from the previous section.

## 8. Detecting confusion when multiple SecurityFilterChains exist

An application might have:

```java
@Bean
@Order(1)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/admin/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasRole("ADMIN"))
        .httpBasic(Customizer.withDefaults());
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http.securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults());
    http.addFilterAfter(
        new PrincipalProbeFilter(), BasicAuthenticationFilter.class);
    return http.build();
}
```

Here `PrincipalProbeFilter` belongs to `apiChain` and **does not** belong to `adminChain`. `FilterChainProxy` picks the **first matching chain** for a request; it does not merge two chains and run all filters from both. Therefore, a test sending `/admin/status` cannot be used to assert whether `apiChain`'s filter works properly or not.

The test matrix must identify which chain is selected:

| URL | Expected chain | Does the API probe run? |
| --- | --- | --- |
| `/api/reports` | `apiChain` | Yes, if the request reaches the probe's position |
| `/admin/status` | `adminChain` | No, unless the admin chain also adds the probe |
| `/other` | Matches neither chain above | Needs a fallback chain/dedicated policy; do not assume it is protected |

When a high-priority chain has an overly broad matcher like `/**`, subsequent chains may never be selected. Integration tests should verify at least one representative URL per chain and one URL outside expected ranges. In production, have a proper fallback policy to avoid accidentally leaving requests outside any security chain.

## 9. Why @WithMockUser is not enough to test placement after an authentication filter

A test like:

```java
mockMvc.perform(get("/api/private").with(user("alice").roles("READER")))
    .andExpect(status().isOk());
```

or:

```java
@WithMockUser(username = "alice", roles = "READER")
@Test
void canRead() throws Exception {
    mockMvc.perform(get("/api/private"))
        .andExpect(status().isOk());
}
```

can be suitable for testing `hasRole` rules because they pre-populate authentication for the test. However, with a principal pre-set in the test context, a filter **before** `BasicAuthenticationFilter` can also see the identity. The test will PASS even if the filter's position is no longer what you intended.

To prove the **effect of the actual HTTP Basic/JWT/OAuth2 mechanism**, send credentials in a real request and let the corresponding security filter authenticate them. In the example, `httpBasic(...)` clearly distinguishes state **before and after** `BasicAuthenticationFilter`.

Similarly, MockMvc's `.with(jwt())` creates a mocked `JwtAuthenticationToken` and usually bypasses Bearer JWT decoding. If the goal is to test a custom filter placed after the Bearer authentication filter that must only read claims **after the decoder verifies the token**, send `Authorization: Bearer <signed-token>` and configure an appropriate test `JwtDecoder`. Do not use `.with(jwt())` results to conclude that the token decoder executed.

## 10. Common mistakes that make filter position tests unreliable

**Asserting only that the filter was called.** Even if the filter runs in the wrong position, an invocation counter can still pass. Verify state before/after authentication and traces before/after authorization on both allowed and blocked requests.

**Using response headers without testing blocked paths.** A filter may write a header before calling `chain.doFilter(...)`, yet an exception handler or response wrapper might alter the response. With `MockMvc` and this example, request attributes observe order more reliably. HTTP response checks are still needed when the product genuinely requires a header.

**Not running security filters in MockMvc.** Building `MockMvcBuilders.standaloneSetup(controller)` without applying Spring Security may skip the filter chain. Use `@SpringBootTest` + `@AutoConfigureMockMvc` with default filters, or `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity())` with a properly configured context.

**Registering a custom filter in both the servlet container and HttpSecurity.** Double registration easily causes two invocations or one invocation outside `FilterChainProxy`. Inspect beans/`FilterRegistrationBean` and use request trace readbacks to confirm actual behavior.

**Placing a filter after AuthorizationFilter and expecting it to run on 403.** When authorization denies access, downstream filters do not receive the request. If the filter must record denied requests as well, redesign its placement or use authorization event hooks.

**Confusing unauthenticated with unauthorized.** With HTTP Basic: missing or invalid credentials typically yield `401`; authenticated without `ROLE_READER` typically yields `403`. With form login or custom entry points, status codes may differ.

**Forgetting CSRF on POST requests.** A POST request with the right role but no CSRF token can receive `403` very early from `CsrfFilter`. To test ordering near `AuthorizationFilter`, use GET or provide a valid CSRF token via `.with(csrf())`, and test CSRF branches separately.

**Assuming fixed ordering across all versions and all filters.** Spring Security changes security context handling, authorization managers, and login mechanisms across versions. Test the relative order of filters serving your application policy rather than hardcoding a full framework filter list.

**Ignoring async/error dispatches.** `OncePerRequestFilter` provides extension points to decide whether to filter async/error dispatches. If the filter has responsibilities during those dispatches, test them explicitly instead of inferring from a synchronous GET.

## 11. In Reactive applications, the equivalent concept is SecurityWebFilterChain

Spring WebFlux uses `WebFilter`, `SecurityWebFilterChain`, and `ServerHttpSecurity`, rather than Servlet `FilterChain` or thread-local `SecurityContextHolder` in the same way.

```java
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.server.WebFilter;
import reactor.core.publisher.Mono;

WebFilter trace = (exchange, chain) -> {
    exchange.getAttributes().put("probe.reactive", "before-authz");
    return chain.filter(exchange);
};

SecurityWebFilterChain reactiveSecurity =
        http.authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/public").permitAll()
                .anyExchange().authenticated())
            .httpBasic(Customizer.withDefaults())
            .addFilterAt(trace, SecurityWebFiltersOrder.AUTHORIZATION)
            .build();
```

This is a **configuration illustration**: `http` is the framework-provided `ServerHttpSecurity`, and `Customizer` needs the appropriate import. `SecurityWebFiltersOrder.AUTHORIZATION` is WebFlux's order slot for the authorization step; placing a custom filter at the **same order** does not itself guarantee which runs first. When deterministic ordering is required for a policy, evaluate the mechanisms already provided by Spring Security (such as `ReactiveAuthorizationManager`) and design/test the exact placement accordingly.

Reactive testing uses `WebTestClient` bound to an application context with the security chain:

```java
WebTestClient client = WebTestClient.bindToApplicationContext(context)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

client.get().uri("/api/public")
        .exchange().expectStatus().isOk();

client.get().uri("/api/private")
        .exchange().expectStatus().isUnauthorized();
```

If a filter needs to read authentication in WebFlux, it must retrieve it from `ReactiveSecurityContextHolder`/Reactor context at **subscription time**, without assuming Servlet's `SecurityContextHolder.getContext()` holds the same data. Just like Servlet, `WebTestClient.mutateWith(mockUser())` mocks a principal to test rules, whereas testing with a real Bearer header/token endpoint verifies the actual token authentication path.

## 12. Checklist before concluding a filter is in the right position

- Identified **which security chain** handles the target URL and which authentication mechanism must run before the custom filter.
- Registered the filter using `addFilterBefore`/`addFilterAfter` against an appropriate anchor filter type; do not rely on ordering among filters at the same `addFilterAt` position.
- Tests execute the **real filter chain** via `MockMvc` with Spring Security enabled, or via `WebTestClient` with WebFlux security.
- Credentials flow through the **real authentication filter** when testing placement after authentication; do not rely solely on pre-populated mock principals.
- Test cases cover authorized (`200`), authenticated but lacking permission (`403`), unauthenticated (`401`), and invalid credentials (blocked early).
- Pre- and post-authorization traces appear in the expected order on allowed requests, and downstream filters do not run when authorization denies.
- Verified that `permitAll` endpoints still traverse filters in the same chain unless they explicitly opt out.
- No duplicate registration outside in the Servlet container and inside the Spring Security chain.
- With multiple `SecurityFilterChain` beans, verified `@Order` and each chain's matcher, with an appropriate fallback.
- For POST/PUT/DELETE, separated CSRF failures from authentication/authorization failures.
- Treated filter-list tests only as **structural** evidence; at least one HTTP integration test still proves runtime behavior.

**Expected outcome:** the test suite not only confirms that the custom filter is invoked, but proves that it runs after the required authentication mechanism, before or after the authorization point as designed, and within the right `SecurityFilterChain` for the request. `MockMvc` traces alongside HTTP `200`/`401`/`403` outcomes clarify the difference between **registered position** and **actual runtime behavior when a request is allowed or blocked**.
