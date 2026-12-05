# Detecting Duplicate Filter Registration or Missing Filter Configuration

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on **Servlet/Spring MVC with MockMvc**: diagnosing when a filter is registered twice or excluded from the test pipeline.

After this lesson, you will be able to:

1. Distinguish a filter bean existing in the Spring context from a filter actually registered in MockMvc.
2. Recognize the two common Spring Security integration paths: Boot auto-configuration and manual builder with `springSecurity()`.
3. Find the root cause when a filter is added twice, skipped, or when requests match no `SecurityFilterChain`.
4. Use anonymous, insufficient-role, authorized-role, and CSRF cases to verify behavior instead of checking beans alone.
5. Read filter chain logs and inspect configuration within the test's exact scope.

## 1. Two Opposite Failure Modes

When testing Spring Security with MockMvc, two issues are easily confused:

- **Missing filter:** requests go straight to MVC/controllers without executing the filters under test. An endpoint that ought to reject can return 200.
- **Filter registered twice:** the same filter or filter chain appears multiple times in the pipeline. Some filters may process the request repeatedly, log twice, or trigger side effects multiple times; filters extending `OncePerRequestFilter` mark the request to avoid duplicate execution within the same request, so symptoms may not look identical across all filters.

~~~mermaid
flowchart TB
    A["MockMvc.perform(request)"] --> B{"Filter chain attached properly?"}
    B -->|No filter| C["DispatcherServlet / Controller<br/>invoked without protection layer"]
    B -->|Once| D["Security filters run properly"]
    B -->|Duplicate filter| E["Filter may run twice<br/>or cause side effects"]
    C --> F["Results outside test scope"]
    D --> G["Authentication / authorization checks"]
    E --> H["Unpredictable results / duplicate handling"]
~~~

The goal is a pipeline containing the exact required filters, with each filter registered via the right mechanism and in the proper order.

## 2. Understanding the Two MockMvc Configuration Paths

### 2.1. Spring Boot Auto-Registers Filters

With Spring Boot:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class ArticleSecurityTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

`@AutoConfigureMockMvc` creates MockMvc from the web application context. By default `addFilters = true`, so servlet `Filter`s found in the application context are registered with MockMvc, including security filters if Spring Security infrastructure is loaded.

When Boot provides MockMvc this way, use the injected instance. Do not build another builder yourself just to call `springSecurity()` for the same purpose.

### 2.2. Manually Building MockMvc from WebApplicationContext

If not using Boot auto-configured MockMvc, you can build it manually:

~~~java
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

`SecurityMockMvcConfigurers.springSecurity()` connects the `springSecurityFilterChain` entry filter from the context and enables test security context support. With this approach, do not additionally call `.addFilters(securityFilterChain)` for that same filter.

### 2.3. Do Not Mix Both Approaches into the Same Pipeline

A common mistake is retrieving the filter bean and adding it manually while also calling the configurer that registers it:

~~~java
Filter securityFilter =
    context.getBean("springSecurityFilterChain", Filter.class);

// Illustrative example of a configuration that risks adding the same filter twice:
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .addFilters(securityFilter)
    .apply(springSecurity())
    .build();
~~~

In this builder, `.addFilters(securityFilter)` already added the filter, while `springSecurity()` also inserts Spring Security's entry filter into the pipeline. Do not combine both operations for the same filter. Pick one integration path:

- Use `.apply(springSecurity())` when building manually from `WebApplicationContext`.
- Use `@AutoConfigureMockMvc` and inject Boot's created MockMvc.
- Only use `.addFilters(...)` directly when you intentionally manage a specific filter and are not adding the same filter via a configurer.

Creating two **distinct MockMvc instances** is not in itself duplicate registration. The problem occurs when the same filter is inserted multiple times into **one pipeline**.

## 3. Verifying Filters Exist in the Context

First, confirm Spring created the expected security beans. With bean-style Spring Security configuration:

~~~java
@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public").permitAll()
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

You can check beans in a test:

~~~java
@Autowired
ApplicationContext context;

@Test
void securityConfigurationIsLoaded() {
    assertThat(context.getBeansOfType(SecurityFilterChain.class))
        .containsKey("applicationSecurity");

    assertThat(context.getBean("springSecurityFilterChain"))
        .isInstanceOf(Filter.class);
}
~~~

Required imports include `org.springframework.context.ApplicationContext`, `jakarta.servlet.Filter`, `org.springframework.security.web.SecurityFilterChain`, and static `org.assertj.core.api.Assertions.assertThat`.

The check above confirms:

1. The `applicationSecurity` policy bean was loaded.
2. The `springSecurityFilterChain` entry bean exists and is of type `Filter`.

However, this is only a **Spring context check**. It does not yet prove MockMvc is using that filter. For instance, `@AutoConfigureMockMvc(addFilters = false)` can still leave the beans existing in the context while failing to register them with MockMvc.

Do not cast the `springSecurityFilterChain` bean to `FilterChainProxy` without verifying its actual runtime type; the bean may be wrapped. Use the `jakarta.servlet.Filter` interface for general inspection and integration.

## 4. Verifying Filters Actually Run on Requests

The strongest evidence is request behavior through the pipeline. With section 3's policy:

| Request | Identity | Result with HTTP Basic |
| --- | --- | --- |
| `GET /api/public` | Anonymous | 200 |
| `GET /api/admin` | Anonymous | 401 |
| `GET /api/admin` | VIEWER | 403 |
| `GET /api/admin` | ADMIN | 200 |

Test example:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class FilterRegistrationTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousCannotAccessAdmin() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void viewerIsForbidden() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminIsAllowed() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isOk());
    }
}
~~~

Required imports include JUnit `@Test`, `@Autowired`, `SpringBootTest`, `AutoConfigureMockMvc`, `WithMockUser`, `MockMvc`, and static imports `get`, `status`.

When anonymous receives 401, VIEWER receives 403, and ADMIN receives 200 as expected, that is strong evidence the URL policy is enforced on requests. If all three return 200, inspect filters and matchers. If all three return 401, the test may be using the default security chain or mocked identities are not being applied.

### CSRF as a Complementary Check

For a POST endpoint with default CSRF enabled:

~~~java
@Test
@WithMockUser(roles = "ADMIN")
void postWithoutTokenIsRejected() throws Exception {
    mockMvc.perform(post("/api/admin/reports"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(roles = "ADMIN")
void postWithTokenIsAccepted() throws Exception {
    mockMvc.perform(post("/api/admin/reports").with(csrf()))
        .andExpect(status().isCreated());
}
~~~

Static imports `post`, `status`, and `SecurityMockMvcRequestPostProcessors.csrf` are needed. If both requests with and without a token reach the controller, either `CsrfFilter` is not registered or CSRF was disabled in the policy. Distinguish these two causes before drawing conclusions.

## 5. Diagnosing a Missing Filter

Common causes:

| Cause | Symptom | How to resolve |
| --- | --- | --- |
| `@AutoConfigureMockMvc(addFilters = false)` | Filter bean exists yet anonymous requests reach controller | Remove `addFilters = false` for security tests |
| Using `standaloneSetup(controller)` | Controller runs but application filters are absent | Use web context or integrate filters intentionally |
| Manual builder missing `springSecurity()` | Web context exists yet requests skip security chain | Add `.apply(springSecurity())` once |
| `@WebMvcTest` did not load custom config | Default chain or different policy applies | Import the right `SecurityConfiguration` |
| URL matches no chain | Filter proxy may run yet selects no security chain for the request | Check `securityMatcher` and fallback chain |
| Rule permits access | Filters run yet request still returns 200 | Check `permitAll`, `requestMatchers`, and rule order |
| Incorrect mock identity | Test role does not match policy authority | Check `ROLE_` prefix, `@WithMockUser`, and request processors |

In particular, **a filter being invoked does not mean the request is guaranteed to be blocked**. `FilterChainProxy` can run yet find no `SecurityFilterChain` matching the request. Or the selected chain has a `permitAll` rule. Therefore, inspect both matcher configuration and endpoint responses.

### Checking When Using a Manual Builder

For a web-context builder, security setup normally requires:

~~~java
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

If using `standaloneSetup` for an isolated controller, understand that it does not automatically inherit all application MVC configs and filter beans. A specific filter can be passed into the appropriate configurer, yet verify precisely which pipeline the test is exercising.

## 6. Diagnosing a Filter Registered Twice

Duplicate filters can arise from these scenarios:

1. Using `@AutoConfigureMockMvc` (which already registers context filters) and then adding a filter again via a custom `MockMvcBuilderCustomizer` or custom builder.
2. Calling `.addFilters(securityFilter)` while also calling `.apply(springSecurity())` for the same filter.
3. A custom filter registered via multiple configurations or multiple `FilterRegistrationBean`s.
4. A configuration registering a filter additionally alongside another registration elsewhere—for instance, both declaring a filter bean for Boot to auto-add to MockMvc and creating an extra manual registration for the same instance.

Merely importing the same configuration class does not inherently register a filter twice; look for two actual registration paths or two additions to the same builder.

Symptoms may include:

- A filter with side effects gets invoked multiple times, such as logging audit events or incrementing counters twice.
- Logs show the same filter appearing repeatedly in the chain.
- Requests get processed twice in a custom filter layer.
- Security context, response headers, or request wrappers behave unexpectedly.
- Some filters cannot execute twice due to once-per-request tracking, so duplicate registration does not always produce an obvious response error.

### Inventorying Filter Beans and Registration Beans

You can list filter beans in the context:

~~~java
@Test
void listFilterBeans() {
    Map<String, Filter> filters = context.getBeansOfType(Filter.class);
    filters.forEach((name, filter) ->
        System.out.println(name + " -> " + filter.getClass().getName()));
}
~~~

If the application uses Spring Boot, you can additionally inspect `FilterRegistrationBean`s to understand which filters are registered with the servlet context:

~~~java
Map<String, FilterRegistrationBean> registrations =
    context.getBeansOfType(FilterRegistrationBean.class);

registrations.forEach((name, registration) ->
    System.out.println(name + " -> " + registration.getFilter().getClass().getName()));
~~~

This requires importing `org.springframework.boot.web.servlet.FilterRegistrationBean`, `java.util.Map`, and `jakarta.servlet.Filter`. This is a diagnostic step, not a rigid assertion for every application: some filters may be registered by infrastructure in other ways, and Spring Security's entry filter may be wrapped. Do not conclude duplication solely because the same filter type appears in both lists; verify **the exact instance/registration** and request execution path.

### Using an Invocation-Counting Filter to Investigate Custom Filters

If you suspect a custom filter is registered twice, you can use a simple diagnostic filter in a test:

~~~java
AtomicInteger invocations = new AtomicInteger();

Filter countingFilter = (request, response, chain) -> {
    invocations.incrementAndGet();
    chain.doFilter(request, response);
};

MockMvc mvc = MockMvcBuilders.webAppContextSetup(context)
    .addFilters(countingFilter)
    .addFilters(countingFilter) // Intentionally add the same filter twice to observe.
    .build();

mvc.perform(get("/api/public"))
    .andExpect(status().isOk());

assertThat(invocations.get()).isEqualTo(2);
~~~

This example illustrates that the builder accumulates `addFilters` calls; it intentionally creates a broken configuration to observe behavior and is **not meant for real test suites**. With `OncePerRequestFilter`, a second invocation can be skipped by the request marker, so do not rely on this kind of counter to assume every filter executes twice.

The counting example requires importing `java.util.concurrent.atomic.AtomicInteger`, `jakarta.servlet.Filter`, `MockMvcBuilders`, and static `get`. In a real test, instantiate `invocations` before each check or reset the counter so results do not depend on prior runs.

## 7. Rule of Thumb: Pick One Integration Path

| MockMvc setup style | Recommended filter registration | Avoid |
| --- | --- | --- |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Inject Boot-created MockMvc; keep `addFilters = true` | Manually re-adding filters already registered by Boot |
| `webAppContextSetup(context)` | `.apply(springSecurity())` | Calling both configurer and `.addFilters` for the same security filter |
| `standaloneSetup(controller)` | Add filters/configurers intentionally if the test needs filters | Assuming standalone loads all application filters |
| Pure MVC test not testing filters | Consider disabling filters, explicitly documenting test scope | Using these results as authorization proof |

With Spring Boot, the typical setup should be:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class SecurityIntegrationTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

With a manual builder, the typical setup should be:

~~~java
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

Pick one of the two approaches per MockMvc instance. Never add the security filter a second time through a secondary mechanism.

## 8. Logging and Observing FilterChainProxy

When you need to see which chain a request selects, enable logging in test config:

~~~properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
~~~

Logs help determine:

- Whether `FilterChainProxy` receives the request.
- Which `SecurityFilterChain` is selected.
- Which security filters participate in handling.
- Whether the request is stopped by authentication, authorization, or CSRF.

Exact log formatting varies across versions. Do not assert verbatim log text in tests; use logs for diagnosis and use status/headers/body to verify behavior.

If logs do not show `FilterChainProxy` receiving requests, check how MockMvc is constructed and how filters are registered. If the proxy receives requests yet matches no chain, check `securityMatcher` and fallback chains. If the right chain is chosen yet status codes are wrong, inspect authorization rules, authentication, and CSRF.

## 9. Symptom and Troubleshooting Table

| Symptom | Possibilities | First check to perform |
| --- | --- | --- |
| Anonymous access to admin returns 200 | Missing filter or chain mismatch | Verify `addFilters`, `springSecurity()`, matchers |
| Anonymous gets 401 yet ADMIN also gets 401 | Mock user not passed to request or different default chain | Check `@WithMockUser` and custom chain |
| Custom filter logs audit twice | Filter added twice to builder/registration | Inventory beans, registrations, and builder customizers |
| POST missing CSRF token still allowed | `CsrfFilter` not running or CSRF disabled | Inspect filter chain and CSRF policy |
| Security header appears twice | Duplicate filter/header writer or duplicate registration | Inspect response headers and filter config |
| `springSecurityFilterChain` bean exists yet MockMvc does not protect | Filter bean not registered with that MockMvc instance | Check Boot auto-config or `apply(springSecurity())` |
| Logs show chain yet endpoint still returns 200 | Rule permits access or wrong matcher/rule | Check matcher ordering and `permitAll` |
| Filter runs twice yet response unchanged | Filter may be `OncePerRequestFilter` or idempotent | Measure side effects of the specific filter; do not check status alone |

## 10. Practice Exercises

**Exercise 1 — Missing filter.** Disable `addFilters` in a test and call the admin endpoint anonymously. Observe the response; then re-enable filters and write a 401 assertion.

**Exercise 2 — Duplicate registration.** Using a counting filter, add the same filter twice via `addFilters` and observe the counter. Then remove the duplicate registration and confirm the filter runs once.

**Exercise 3 — Mixing two mechanisms.** Build a builder calling both `addFilters(securityFilter)` and `apply(springSecurity())`. Identify why this configuration risks adding the filter twice and fix it to use a single integration path.

**Exercise 4 — Checking matchers.** Create two `SecurityFilterChain`s with different `@Order` and `securityMatcher` values. Write tests for URLs belonging to each chain and a URL matching neither chain.

**Exercise 5 — Full-layer verification.** Write cases for anonymous 401, VIEWER 403, ADMIN 200, POST without CSRF 403, and POST with CSRF 201. Cross-check `FilterChainProxy` logs with assertion outcomes.

## 11. Key Takeaways

**Missing filters and duplicate filter registration are two distinct errors.** Having the `springSecurityFilterChain` bean in the context does not mean MockMvc uses it; conversely, a filter can be added multiple times when mixing auto-registration and manual addition.

With Boot-created MockMvc, the default `@AutoConfigureMockMvc` and injecting the instance are usually all you need. With a manual builder from a web context, call `.apply(springSecurity())` once. Verify using both allowed and denied cases, check CSRF, and inspect `FilterChainProxy` when needed. Never rely on a single 200 response or bean existence to conclude that filters are wired properly.
