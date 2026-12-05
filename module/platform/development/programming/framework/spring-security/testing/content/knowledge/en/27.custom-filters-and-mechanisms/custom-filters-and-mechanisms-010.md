# Avoiding double filter registration across auto-configuration and manual wiring

## 1. Scenario and goal

A Spring Boot application uses Spring Security to protect its API. The team creates `RequestAuditFilter` to record a trace ID and the logged-in username. The filter is annotated with `@Component` so Spring can inject dependencies. Then the team also adds the same filter to security configuration using `http.addFilterBefore(...)`.

The app still starts and many tests still return HTTP 200 as expected. Yet on some requests, logs are written twice; on others, the filter runs while `SecurityContextHolder` still has no `Authentication`. The reason may be that the exact same filter is registered at **two different layers**: the Servlet container layer and the Spring Security layer.

This topic belongs to the **Custom Filters and Mechanisms** chapter in the **SPRING_SECURITY_TESTING** module. You need to verify real HTTP security using `spring-security-test` on Servlet and Reactive, with MockMvc, WebTestClient, Authentication/SecurityContext, and allowed or denied access cases. This lesson dives into **preventing duplicate filter registration**, then using tests to verify exact scope, position, and execution count.

After this lesson, you can:

1. Distinguish a Servlet container filter from a security filter managed by `FilterChainProxy`.
2. Explain why Spring Boot auto-registers beans of type `jakarta.servlet.Filter` and why `addFilterBefore` does not replace that registration.
3. Choose single ownership for a filter: Servlet container only or Spring Security only.
4. Use `FilterRegistrationBean#setEnabled(false)` to keep a filter as a Spring bean without auto-registering it with the container.
5. Design MockMvc and live HTTP tests to verify `SecurityContext`, filter position, execution counts, and registration config.
6. Avoid wrong fixes such as merely changing `@Order`, adding `OncePerRequestFilter`, or arbitrarily disabling security framework filters.
7. Recognize the analogous mechanism in WebFlux with `WebFilter` and `SecurityWebFilterChain`.

## 2. Two distinct filter layers in a Servlet application

In the Servlet stack, two concepts look alike yet are configured in different places:

| Layer | Owner | Common registration | Scope / ordering |
| --- | --- | --- | --- |
| **Servlet container** | Tomcat/Jetty/Undertow or another Servlet container | `FilterRegistrationBean`, `@WebFilter`, or Spring Boot auto-registering `Filter` beans | By URL pattern, dispatcher type, and container registration order |
| **Spring Security** | `FilterChainProxy` via `DelegatingFilterProxy` | `HttpSecurity#addFilterBefore`, `addFilterAfter`, `addFilterAt`, or security DSL | By matcher-selected `SecurityFilterChain` and security filter order |

`DelegatingFilterProxy` bridges the container to the `springSecurityFilterChain` bean; that bean is normally `FilterChainProxy`. `FilterChainProxy` finds the **first security chain matching the request**, then runs its security filter list.

```mermaid
flowchart TD
    A["HTTP request enters Servlet container"] --> B["Container Filter list"]
    B --> C["Standalone filter if auto-registered"]
    B --> D["DelegatingFilterProxy: springSecurityFilterChain"]
    D --> E["FilterChainProxy"]
    E --> F{"Which SecurityFilterChain matches?"}
    F --> G["Security context + authentication filters"]
    G --> H["Custom filter added via addFilterBefore"]
    H --> I["AuthorizationFilter and security filters"]
    I --> J["DispatcherServlet / Controller"]
    C -. "If the same filter bean was also added to Security" .-> H
```

The diagram does not fix whether the container filter comes before or after `DelegatingFilterProxy`: that depends on registration order. It illustrates how **the same object or two objects of the same type can have two registration paths**. A request can then pass through the filter in the container, and encounter that filter a second time inside the security chain.

### 2.1. What does registration via `@Bean` and `@Component` mean?

In embedded Servlet mode, Spring Boot automatically registers Spring beans implementing `Filter` with the Servlet container, unless a matching registration configuration controls or disables registration.

For example:

```java
@Component
class RequestAuditFilter extends OncePerRequestFilter {
    // ...
}
```

or:

```java
@Bean
RequestAuditFilter requestAuditFilter() {
    return new RequestAuditFilter();
}
```

both create a `Filter` bean that Spring Boot can **auto-register** with the Servlet container. If you then inject that bean and call:

```java
http.addFilterBefore(requestAuditFilter, AuthorizationFilter.class);
```

then `addFilterBefore` only adds the filter to the **Spring Security filter chain**; it does **not cancel** Spring Boot's Servlet registration.

**Consequences can include two executions, one execution at an unexpected layer, or one of the two runs getting skipped by an anti-duplication flag.** The exact outcome depends on the Filter type, registration order, dispatcher types, and when the request traverses the chain.

## 3. Broken configuration: the same bean in two places

The following is an **anti-pattern to recognize**, not production configuration:

```java
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.security.web.access.intercept.AuthorizationFilter;

@Component
class RequestAuditFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {
        // Wants to audit after Spring Security authenticates the user.
        var auth = SecurityContextHolder.getContext()
            .getAuthentication();
        System.out.println("audit user = " +
            (auth == null ? "<none>" : auth.getName()));
        chain.doFilter(request, response);
    }
}

@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain security(
            HttpSecurity http,
            RequestAuditFilter auditFilter) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated());
        // Wrong registration ownership:
        // the same @Component Filter may already be auto-registered
        // by Boot in the container, and is added to the chain again here.
        http.addFilterBefore(auditFilter, AuthorizationFilter.class);
        return http.build();
    }
}
```

The application may exhibit confusing symptoms:

- Audits are written an extra time relative to request counts on some code paths.
- Audits fire when `Authentication` is still `null` or anonymous because the filter ran at the container layer in the wrong order.
- The filter processes headers, tokens, request bodies, or MDC twice, corrupting results.
- An authenticated request gets blocked by logic in the filter running outside the security chain.
- `@WithMockUser` or MockMvc tests pass 200, yet real HTTP requests through the container behave differently.
- Changing `@Order` alters how the bug manifests while duplicate registration still remains.

**Do not assume duplicate logs automatically mean the exact same filter executed twice.** Logs can repeat due to interceptors, retries, redirects, async/error dispatches, or two separate instances. Inspect both **registration config** and **actual request flow**.

## 4. Choosing one registration owner: design rules

Before changing code, ask what the filter needs to do:

| Requirement | Where to register | Why |
| --- | --- | --- |
| Check Authentication/authorities or add a security policy | Inside Spring Security | Guarantees the selected chain/matcher and execution after chosen authentication |
| Add custom authentication logic | Inside Spring Security | Must coordinate with authentication, exception handling, context, and authorization |
| Record correlation IDs on all Servlet requests, even routes bypassing security | Servlet container | General infrastructure logic needing to run outside security matcher scope |
| CORS / security headers already supported by Spring Security DSL | Appropriate DSL configuration | Avoids adding duplicate filters or altering order |
| Audit needing both identity and HTTP details before authorization | Spring Security, at a defined position | Accesses `Authentication` and observes denied requests as intended |
| Outbound HTTP client filter/interceptor | HTTP client's filter/interceptor | Not part of the inbound Servlet chain |
| Reactive requests on WebFlux | WebFlux `WebFilter` or `SecurityWebFilterChain` | Does not use Servlet `FilterRegistrationBean` |

A filter may *theoretically* belong to multiple distinct chains, in which case explicitly design **instance, ordering, and matchers per chain**. Avoid adding container registration just to "ensure it always runs".

## 5. Option A: instantiate the filter only inside SecurityFilterChain

If the filter does not need to be a Spring `Filter` bean, the simplest approach is creating the instance inline and placing it only inside the security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;

@Configuration(proxyBeanMethods = false)
class SecurityConfig {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll());

        http.addFilterBefore(
            new RequestAuditFilter(),
            AuthorizationFilter.class);

        return http.build();
    }
}
```

In this approach, `RequestAuditFilter` is **not annotated with `@Component` and not declared as a separate `Filter` bean**. Spring Boot does not discover the created instance to auto-register it as a Servlet filter bean. The security chain becomes that instance's sole registration point.

Strength: minimal config, avoids confusion between container filters and security filters. Limitation: if the filter needs many dependencies, manual `new` instantiation can be harder to maintain. You can inject non-Filter dependencies into `SecurityConfig` and pass them to the constructor:

```java
@Bean
SecurityFilterChain security(
        HttpSecurity http, AuditService auditService) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .anyRequest().authenticated());
    http.addFilterBefore(
        new RequestAuditFilter(auditService),
        AuthorizationFilter.class);
    return http.build();
}
```

Here `AuditService` is a regular bean. The filter is owned by the security chain while dependencies are injected via constructor, so a `Filter` bean is not needed just for dependency injection.

**Note:** These are illustrative alternative approaches; do not declare two `SecurityFilterChain` beans with catch-all matchers in the same application expecting both to apply simultaneously.

## 6. Option B: when a Spring Filter bean is needed, disable container auto-registration

This is the approach recommended by Spring Security / Spring Boot documentation when a filter must be a Spring bean to receive dependencies or be injected in tests:

```java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;

@Configuration(proxyBeanMethods = false)
class SecurityConfig {

    @Bean
    RequestAuditFilter requestAuditFilter() {
        return new RequestAuditFilter();
    }

    @Bean
    FilterRegistrationBean<RequestAuditFilter>
            disableServletRegistration(RequestAuditFilter filter) {
        var registration =
            new FilterRegistrationBean<>(filter);
        registration.setEnabled(false);
        return registration;
    }

    @Bean
    SecurityFilterChain security(
            HttpSecurity http,
            RequestAuditFilter filter) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults());

        http.addFilterBefore(filter, AuthorizationFilter.class);
        return http.build();
    }
}
```

**Three essential pieces of the solution:**

1. `@Bean RequestAuditFilter`: creates a Spring-managed instance.
2. `new FilterRegistrationBean<>(filter)` with `setEnabled(false)`: tells Spring Boot **not to register this instance as a standalone Servlet filter**.
3. `http.addFilterBefore(filter, AuthorizationFilter.class)`: inserts the instance into the security chain at the chosen slot.

`setEnabled(false)` **only disables the Servlet registration managed by that registration bean**; it does not "turn off" logic inside `SecurityFilterChain`. Thus the same filter gets dependency injection while running solely at the desired security position.

In Sections 5–6 code, the position before `AuthorizationFilter` was picked so the filter observes context after common authentication components. For specific custom mechanisms, verify the exact order of active security filters rather than assuming one insertion point suits every filter.

### 6.1. What if using `@Component`?

You can keep:

```java
@Component
class RequestAuditFilter extends OncePerRequestFilter {
    // ...
}
```

and declare a **single** `FilterRegistrationBean<RequestAuditFilter>` with `setEnabled(false)`, while injecting the filter into `SecurityFilterChain`. When already using `@Component`, **do not declare a second `@Bean RequestAuditFilter`**. Those two bean declarations are alternatives.

If a project has multiple beans of the same class/filter type, verify the registration bean receives the **exact instance** added to the security chain; use `@Qualifier` when needed. Disabling container registration for instance A has no effect on a separate instance B created or registered elsewhere.

## 7. If a filter belongs to the Servlet container: do not add it to SecurityFilterChain

A pure Servlet filter for correlation IDs, request metrics, or logging can be registered at the container level:

```java
@Bean
FilterRegistrationBean<RequestCorrelationFilter>
        correlationFilterRegistration(
            RequestCorrelationFilter filter) {
    var registration = new FilterRegistrationBean<>(filter);
    registration.setUrlPatterns(List.of("/*"));
    registration.setOrder(Ordered.HIGHEST_PRECEDENCE);
    return registration;
}
```

Here do **not** call `http.addFilterBefore(filter, ...)` for this instance. For a container filter, `setOrder(...)` sets ordering in the **Servlet filter chain**, and `setUrlPatterns(...)` defines URL patterns. It does not select a relative slot inside `SecurityFilterChain`; if you need a verified `Authentication`, consider moving the logic into the security chain.

When using `@WebFilter` and `@ServletComponentScan`, or registering filters via the Servlet API at startup, recognize that they are also **independent registration sources**. If the same logic is also registered via `@Component` or `FilterRegistrationBean`, duplication risks remain.

Do not use `@Order(Ordered.HIGHEST_PRECEDENCE)` as a fix for double registration. `@Order` changes ordering; it does not remove a registration source. Likewise, altering `dispatcherTypes` changes when a filter is called without resolving why the same filter appears in two layers.

## 8. OncePerRequestFilter does not solve duplicate registration

`OncePerRequestFilter` provides a mechanism marking a request as already filtered to avoid running internal logic more than once during an eligible **request dispatch**. It is useful, yet **it is not a registration management tool**.

Several scenarios:

| Symptom | Possible cause | Fixed by `OncePerRequestFilter` alone? |
| --- | --- | --- |
| Same filter in container and security chain | Two registration points | No; must remove one registration |
| Filter's `doFilter` called twice, `doFilterInternal` only once | `already filtered` guard skips the nested run | No; security filter is still at wrong layer/order |
| Filter runs in container before authentication | Container order differs from security order | No; guard may cause the security-chain run to be skipped |
| Async/error dispatches trigger follow-up callbacks | Dispatcher types and filter config differ | Must review `shouldNotFilterAsyncDispatch`, `shouldNotFilterErrorDispatch`, and dispatcher types |
| Two filter beans of same type, different instances/names | Two bean/registration declarations | Guard may not block as expected; remove extra registration |

`OncePerRequestFilter`'s guard is managed via a request attribute and can be cleared when the filter completes. With nested container and security passes, the inner call may be skipped; on a subsequent dispatch it may run again depending on config. Therefore **you cannot conclude "not registered twice" simply because a counter in `doFilterInternal` equals 1**.

If a filter has important side effects (writing audits, consuming bodies, updating `SecurityContext`, or blocking access), double registration can still cause a security bug even when the guard makes logs look normal.

## 9. Example observable filter for tests

To observe the filter running in the intended security context, build a filter tracking execution count and `Authentication` name. This probe is strictly for tests/demos; production apps should use proper logging/metrics and never store shared `Authentication` state on a singleton.

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public final class RequestAuditFilter extends OncePerRequestFilter {
    private final AtomicInteger executions = new AtomicInteger();
    private final AtomicReference<String> observedUser =
        new AtomicReference<>("<not-run>");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        executions.incrementAndGet();
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();
        observedUser.set(authentication == null
            ? "<none>"
            : authentication.getName());

        chain.doFilter(request, response);
    }

    public int executions() {
        return executions.get();
    }

    public String observedUser() {
        return observedUser.get();
    }

    public void reset() {
        executions.set(0);
        observedUser.set("<not-run>");
    }
}
```

Expose this filter as a bean and register it via **Option B in Section 6**. The name `RequestAuditFilter` is consistent across examples, yet when copying code into a project keep **one class definition and one bean configuration**. A filter tracking shared state via `AtomicInteger` is only safe for non-parallel or isolated demo tests; never use a global counter like this to track production user identities.

Add a controller and test user:

```java
@RestController
class HelloController {
    @GetMapping("/api/hello")
    String hello() {
        return "ok";
    }
}

@Bean
UserDetailsService testUsers() {
    UserDetails alice = User.withUsername("alice")
        .password("{noop}secret") // For tests only.
        .roles("USER")
        .build();
    return new InMemoryUserDetailsManager(alice);
}
```

With `httpBasic()` in `SecurityConfig`, `/api/hello` requires an authenticated user. In practice, you can replace this with JWT/OAuth2 login, choosing a filter position and principal matching that mechanism.

## 10. MockMvc test: verifying the filter runs inside Spring Security

In Spring Boot 3.x, an integration test can use `@SpringBootTest` and `@AutoConfigureMockMvc`. The sample below assumes `SecurityConfig`, `HelloController`, and the test user from Section 9 are in the application context:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.boot.web.servlet.FilterRegistrationBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class RequestAuditFilterTest {

    @Autowired MockMvc mvc;
    @Autowired RequestAuditFilter auditFilter;
    @Autowired FilterRegistrationBean<RequestAuditFilter>
        disabledFilterRegistration;
    @Autowired FilterChainProxy springSecurityFilterChain;

    @BeforeEach
    void reset() {
        auditFilter.reset();
    }

    @Test
    void filterIsConfiguredOnlyInSecurityChain() {
        assertThat(disabledFilterRegistration.isEnabled()).isFalse();

        // Example application has only one SecurityFilterChain.
        long occurrences = springSecurityFilterChain.getFilterChains()
            .stream()
            .flatMap(chain -> chain.getFilters().stream())
            .filter(filter -> filter == auditFilter)
            .count();

        assertThat(occurrences).isEqualTo(1);
    }

    @Test
    void authenticatedRequestRunsAuditOnceWithIdentity()
            throws Exception {
        mvc.perform(get("/api/hello")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("ok"));

        assertThat(auditFilter.executions()).isEqualTo(1);
        assertThat(auditFilter.observedUser()).isEqualTo("alice");
    }

    @Test
    void missingAuthenticationIsRejected() throws Exception {
        mvc.perform(get("/api/hello"))
            .andExpect(status().isUnauthorized());
    }
}
```

Three layers of evidence:

1. `disabledFilterRegistration.isEnabled()` is `false`, confirming container registration was disabled at the source.
2. `FilterChainProxy` actually contains the **exact same instance** of `RequestAuditFilter` injected into the test.
3. A request with `with(user(...))` traverses the security chain, the filter sees `alice`, and the endpoint returns the expected body.

**Important:** `with(user("alice"))` injects a fake `Authentication` into the MockMvc request; it tests filter position and behavior **after `Authentication` is granted**, without running password verification. The unauthenticated test verifies that the HTTP Basic entry point returns 401 per configuration. To verify password checks, use `httpBasic("alice", "secret")` or an HTTP client sending Basic credentials against the test user store.

When multiple security chains exist, the same filter might be intentionally added **once per chain**, so counting across `getFilterChains()` here could exceed 1. In that case, identify which filter belongs to the chain matching `/api/hello` and avoid overlapping matchers. Do not treat `occurrences == 1` as a universal rule for all multi-chain architectures.

### 10.1. Why is count == 1 not enough?

A doubly registered `OncePerRequestFilter` instance can still increment `executions` only once due to its marker mechanism. Therefore, tests **must also verify that `FilterRegistrationBean` is disabled and the filter sits inside `SecurityFilterChain`**.

For critical systems, the live HTTP test in the next section confirms registration behavior on a real Servlet container. MockMvc simulates Servlet requests and can differ from an embedded container's actual registration lifecycle.

## 11. HTTP integration: verifying a real Servlet container

In a Spring Boot integration test, start the application with an embedded server on a random port to observe the real container → `DelegatingFilterProxy` → `FilterChainProxy` path. Boot 3.x example:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RequestAuditLiveHttpTest {

    @Autowired TestRestTemplate rest;
    @Autowired RequestAuditFilter auditFilter;

    @BeforeEach
    void reset() {
        auditFilter.reset();
    }

    @Test
    void embeddedContainerRunsFilterOnceForSimpleGet() {
        ResponseEntity<String> response =
            rest.withBasicAuth("alice", "secret")
                .getForEntity("/api/hello", String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isEqualTo("ok");
        assertThat(auditFilter.executions()).isEqualTo(1);
        assertThat(auditFilter.observedUser()).isEqualTo("alice");
    }
}
```

This case runs a synchronous GET request with no redirects or async/error dispatches, using a test-context user. Do not run parallel tests sharing the singleton counter. In real applications, HTTP clients may follow redirects or retry automatically; if measuring filter invocations, control those behaviors.

Results are most meaningful when combined with **registration checks** in Section 10. Again, `OncePerRequestFilter` alone cannot prove the container lacks a second registration by looking at one counter.

## 12. Do not register manually twice in MockMvc

In a Servlet test environment, filters can be added to the request pipeline twice even when production configuration is clean:

```java
// Test setup pattern to avoid when springSecurity() is already applied:
MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .addFilters(springSecurityFilterChain) // adds the same chain again
    .build();
```

`springSecurity()` is a `SecurityMockMvcConfigurers` helper that integrates Spring Security's filter chain into MockMvc; adding the same `FilterChainProxy` again can make tests run security filters twice or cause unexpected behavior.

**Appropriate manual setup:**

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

Or use `@SpringBootTest` + `@AutoConfigureMockMvc` and inject the Spring Boot-configured `MockMvc`; never re-add filters manually just because a test does not return the status you expected.

When using `MockMvcBuilders.standaloneSetup(controller)`, the full application context and security chain are absent compared to `webAppContextSetup`. `standaloneSetup` fits isolated controller/handler unit tests, yet cannot prove Servlet auto-registration, filter ordering, or real HTTP security.

`@AutoConfigureMockMvc(addFilters = false)` can be helpful for controller tests intentionally bypassing filters, yet it is **unsuitable for concluding that Spring Security protects an endpoint**. In security tests, keep filters active per application configuration and assert that anonymous requests are rejected too.

## 13. Multiple SecurityFilterChains: duplicate registration vs. selected chain

Spring Security can define multiple `SecurityFilterChain` beans:

```java
@Bean
@Order(1)
SecurityFilterChain api(
        HttpSecurity http, RequestAuditFilter audit) throws Exception {
    http.securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated());
    http.addFilterBefore(audit, AuthorizationFilter.class);
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain other(HttpSecurity http) throws Exception {
    return http.authorizeHttpRequests(auth -> auth
        .anyRequest().permitAll()).build();
}
```

This is an **independent example**; do not combine it as-is with the catch-all `SecurityConfig` in Section 6. With `FilterChainProxy`, whichever chain matches a request runs its own security filters. `/api/**` enters the API chain with audit; other requests enter the fallback chain. `@Order` here orders the **`SecurityFilterChain` beans**, without replacing container registration configuration.

If a filter is added to two chains with non-overlapping matchers, a single request still selects **only one chain**. This differs from a filter bean auto-registered in the Servlet container, where it can run outside every chain.

**Useful test matrix:**

| Request | Expected chain | Audit in security? | Expected |
| --- | --- | --- | --- |
| `GET /api/hello` | API | Yes | Filter sees `Authentication` if request is authenticated |
| `GET /health` | Fallback | No | Filter does not run inside Security chain |
| `GET /api/admin` lacking permission | API | Yes | Filter runs at expected position, HTTP result matches policy |
| `GET /unknown` | Depends on matcher | Depends on chain | Do not infer correctness solely from 404 on missing route |

Test real routes with concrete status codes. Simply printing the filter list once at startup logs does not prove which security chain handled a given request.

## 14. Other issues mistaken for "the filter ran twice"

**Async and error dispatches.** Servlet defines dispatcher types such as `REQUEST`, `ASYNC`, and `ERROR`. A request spawning async work or reaching an error dispatch can invoke certain filters on separate dispatch passes. `OncePerRequestFilter` offers `shouldNotFilterAsyncDispatch()` and `shouldNotFilterErrorDispatch()` hooks to control processing in those scenarios; they do not replace registration management.

**Redirects or retries.** An HTTP client may issue multiple consecutive requests due to redirects, retry logic, or interceptors. Each request is a valid traversal of the chain; distinguish HTTP request count from filter registration count.

**Forwards and includes.** Container dispatcher configuration governs filter scope; when forwards/includes exist, check how filter registration applies before concluding duplication.

**Multiple identical instances.** Two `@Bean` definitions or a `@Component` plus `new RequestAuditFilter()` in security config create **two objects** of the same class, each with its own state and logs. Configuring `FilterRegistrationBean` for bean A does not disable a separate instance B created or registered elsewhere.

**Same effect in both a filter and an interceptor.** Auditing inside both a `HandlerInterceptor` and a security filter can emit identical events. Do not conclude filter duplication merely from two similar log lines.

**Wrong insertion point.** Placing a filter before authentication causes it to observe anonymous or missing `Authentication`. Choose placement based on actual requirements and verify via tests rather than trying to patch it with container `@Order`.

## 15. Contrast with WebFlux/Reactive

In WebFlux, HTTP filters implement `org.springframework.web.server.WebFilter`, while Spring Security uses `SecurityWebFilterChain` and `ServerHttpSecurity`. Do not mechanically apply Servlet `jakarta.servlet.Filter`, `FilterRegistrationBean`, `HttpSecurity#addFilterBefore`, or `SecurityContextHolder`.

In Spring WebFlux, a `WebFilter` registered as a bean can become a **global WebFilter** used by WebFlux infrastructure. If the same filter is also inserted into `ServerHttpSecurity`, two registration mechanisms can likewise involve the filter in more than one processing layer.

One way to prevent this risk is **creating a non-global WebFilter** and adding it explicitly to the security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.reactive
    .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.web.server
    .SecurityWebFiltersOrder;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.server.WebFilter;
import reactor.core.publisher.Mono;

@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        WebFilter audit = (exchange, chain) -> {
            // Appropriate logging/tracing can be added here.
            return chain.filter(exchange);
        };

        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .addFilterBefore(audit, SecurityWebFiltersOrder.AUTHORIZATION)
            .build();
    }
}
```

The `audit` filter is instantiated inside the method and added to a security chain; it is neither annotated with `@Component` nor exposed as a global `@Bean WebFilter`. If the filter needs a service, inject the **service bean** into `security(ServerHttpSecurity http, AuditService service)` and pass it to the filter constructor. In WebFlux, read `Authentication` via `ReactiveSecurityContextHolder` inside the Reactive pipeline instead of assuming Servlet's `SecurityContextHolder` ThreadLocal.

Reactive testing should use `WebTestClient.bindToApplicationContext(context).apply(springSecurity())`, mutators like `mockUser()` or `mockJwt()`, and observe behavior per path; never use `MockMvc` to draw conclusions about `SecurityWebFilterChain`.

| Servlet / Spring Security | Reactive / WebFlux |
| --- | --- |
| `Filter`, `OncePerRequestFilter` | `WebFilter` |
| `FilterRegistrationBean` controls container registration | Global `WebFilter` bean picked up by WebFlux infrastructure |
| `HttpSecurity#addFilterBefore` | `ServerHttpSecurity#addFilterBefore` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `FilterChainProxy` | `WebFilterChainProxy` |
| `SecurityContextHolder` during Servlet processing | `ReactiveSecurityContextHolder` in Reactor Context |
| `MockMvc` | `WebTestClient` |

## 16. Checking registration everywhere: practical checklist

When suspecting a duplicate filter, verify step by step:

1. **Object definitions:** does the filter class have `@Component`? How many `@Bean` methods produce it? Is `new` constructing a second instance in config?
2. **Servlet registration:** does any `FilterRegistrationBean`, `DelegatingFilterProxyRegistrationBean`, `@WebFilter`, `@ServletComponentScan`, or Boot auto-registration apply to the filter?
3. **Spring Security registration:** which chain adds the filter via `addFilterBefore/After/At`, and what are the chain's matcher and `@Order`?
4. **Properly disabled:** when the filter belongs only in the security chain, does `FilterRegistrationBean` have `setEnabled(false)` and point to the exact instance?
5. **Auth position:** does the filter run before or after required authentication steps? Which principal does it see on valid requests?
6. **Request passes:** are there redirects, retries, async/error dispatches, or two actual HTTP calls?
7. **Test setup:** is MockMvc configured with security once, or are `FilterChainProxy`/custom filters being added a second time?
8. **HTTP behavior:** are anonymous, authorized, and under-privileged users handled per policy, and does the filter run in the right chain?

When debugging, enable appropriate Spring Security logging in tests, inspect the **filter list in `FilterChainProxy`**, and log per-request correlation IDs. Take care never to log JWTs, cookies, access tokens, or passwords. Prefer logging filter class names and order rather than credential details.

## 17. Minimum test suite

| Case | Setup / stimulus | Meaningful assertion |
| --- | --- | --- |
| Security-only filter | Filter bean + disabled registration | `isEnabled() == false` and exact instance in chain |
| Valid request | Protected GET with `with(user(...))` | 200; filter observes expected `Authentication` |
| Anonymous request | Protected GET without credentials | 401/redirect per entry point |
| Insufficient authority | GET endpoint requiring higher role | 403; filter runs at expected position |
| Request outside audit security matcher | GET endpoint on another chain | Audit does not run if only API chain holds it |
| Real container | `@SpringBootTest(RANDOM_PORT)` | Simple request succeeds cleanly with no signs of extra registration |
| Misconfigured double registration | Temporarily enable filter auto-registration alongside `addFilterBefore` | Config test catches enabled registration or abnormal audit placement |
| Async/error | Controlled separate dispatches | Do not misclassify legitimate dispatches as duplicate registration |
| Manual MockMvc | `webAppContextSetup` + `springSecurity()` | Do not re-add `FilterChainProxy` manually |
| Reactive | `WebTestClient` with security `WebFilterChain` | Neither global `WebFilter` bean nor unintended duplicate security-local filter |

Instrumentation should serve isolated individual tests only; never build a production-wide filter-counting framework just to verify this example. During real refactoring, prefer assertions on configuration and HTTP behavior over counting log lines.

## 18. Practice exercises

**Exercise 1 — Reproduce the bug.** Create `RequestAuditFilter` with `@Component` and add the bean via `HttpSecurity#addFilterBefore`. In tests, inspect container filter registrations and `SecurityFilterChain`, noting when the audit sees `Authentication`. Explain why a single counter inside `doFilterInternal` is insufficient.

**Exercise 2 — Fix via ownership.** Keep the filter as a bean and add a `FilterRegistrationBean` with `setEnabled(false)`. Verify the registration bean is disabled while the filter remains inside `SecurityFilterChain`.

**Exercise 3 — Write MockMvc integration tests.** With `@SpringBootTest` and `@AutoConfigureMockMvc`, test a request with `with(user("alice"))`, an anonymous request, and a request with insufficient authority. Assert expected HTTP status, body, and the principal observed by the audit.

**Exercise 4 — Live HTTP with Basic.** Run the app on a random port and send valid Basic credentials via a test HTTP client. Compare results with Servlet filter registration toggled on vs. off in an experimental branch; restore proper configuration afterward.

**Exercise 5 — Separate container and security filters.** Write a correlation-ID filter belonging only to the container and an Authentication-inspecting filter belonging only to the security chain. Choose appropriate matchers and explain why the two filters have different ordering and execution conditions.

**Exercise 6 — Multiple chains.** Configure separate security chains for `/api/**` and a fallback. Add auditing only to the API chain. Test GETs to both routes and confirm auditing does not run across all paths indiscriminately.

**Exercise 7 — Servlet/Reactive comparison.** Create a WebFlux demo with a global `WebFilter` and a filter inside `SecurityWebFilterChain`; adjust setup to keep only one registration point. Use `WebTestClient` to verify responses and how many times the audit logic executes.

A complete solution must prove **the filter resides at the right layer**, **no unintended container registration remains**, **test setup does not re-add it**, and **requests enforce proper authentication and authorization**. Observing `OncePerRequestFilter` run once is only part of the evidence, never a substitute for verifying configuration.

## 19. References

- [Spring Security — Architecture / Adding Filters to the Filter Chain](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `DelegatingFilterProxy`, `FilterChainProxy`, `addFilterBefore/After/At`, and warnings about filter beans invoked twice.
- [Spring Boot — Embedded Web Servers / Disable Registration of a Servlet or Filter](https://docs.spring.io/spring-boot/how-to/webserver.html): `FilterRegistrationBean#setEnabled(false)` example for filter beans.
- [Spring Framework — OncePerRequestFilter API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html): per-dispatch guard and async/error handling.
- [Spring Security — Testing MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): integrating `springSecurity()`, `with(user(...))`, and HTTP security testing.
- [Spring Security — Multiple SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `securityMatcher`, chain order, and filter matching.
- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `SecurityWebFilterChain` and `ServerHttpSecurity`.
- [Spring Security — Testing WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` with `springSecurity()`.
