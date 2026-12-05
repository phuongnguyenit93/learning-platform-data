# addFilters=false and Why It Can Cause Authorization Tests to Pass Falsely

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on **Spring MVC with MockMvc** and the `@AutoConfigureMockMvc(addFilters = false)` option: understanding how it alters the test pipeline and why a test suite can turn green even though HTTP access rules were never enforced.

After this lesson, you will be able to:

1. Explain how `addFilters` controls registering servlet filters from the application context into MockMvc.
2. Distinguish the existence of a `SecurityFilterChain` bean from security filters actually executing on requests.
3. Recognize that a controller-only test can return 200 even when the user lacks permissions.
4. Write a test suite covering 401, 403, and 200 to verify the filter chain.
5. Know when method security can still run even if servlet filters are disabled.
6. Choose proper configuration fixes instead of disabling all filters to bypass test context errors.

## 1. What Does addFilters Do?

When using Spring Boot Test:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class ArticleSecurityTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

`@AutoConfigureMockMvc` creates `MockMvc` based on the web application context. The `addFilters` attribute determines whether servlet `Filter`s registered in the application context are added to the MockMvc pipeline. The default value is `true`.

When you write:

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

Boot-configured MockMvc will **not register filters obtained from the application context**. This includes the Spring Security filter chain as well as other servlet filters registered in that context, not just a single security filter.

An important consequence: the `SecurityFilterChain` bean may still exist, `FilterChainProxy` may still be created, and configuration may still be loaded in the Spring context, yet MockMvc does not invoke those filters when executing requests. Therefore, the existence of the bean does not prove that requests passed through the filter.

~~~mermaid
flowchart TB
    A["@SpringBootTest + WebEnvironment.MOCK"] --> B["ApplicationContext"]
    B --> C["SecurityFilterChain / FilterChainProxy"]
    B --> D["Other servlet Filters"]
    E["@AutoConfigureMockMvc(addFilters=true)"] --> F["MockMvc"]
    C --> F
    D --> F
    G["@AutoConfigureMockMvc(addFilters=false)"] --> H["MockMvc does not register<br/>filters from context"]
    H --> I["DispatcherServlet / Controller"]
    F --> J["Request passes through filter chain"]
    J --> I
~~~

`addFilters = false` does not remove beans from the Spring context and does not alter policies in `HttpSecurity`. It changes **the request path inside MockMvc**.

## 2. Why Can Authorization Tests Pass Falsely?

Suppose the application has an endpoint `GET /api/admin` restricted to role `ADMIN`:

~~~java
@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

Controller:

~~~java
@RestController
class AdminController {
    @GetMapping("/api/admin")
    String admin() {
        return "admin data";
    }
}
~~~

When a request passes through Spring Security:

- Anonymous users must be challenged to authenticate: HTTP Basic in the example returns 401.
- Authenticated users who only have `ROLE_VIEWER` must be denied: 403.
- Users with `ROLE_ADMIN` are allowed: 200.

If filters are disabled, requests can go from MockMvc into `DispatcherServlet` and straight to the controller without passing through `AuthorizationFilter`. The controller returns `"admin data"`, so a test checking only the controller's 200 response still passes green.

This is a **false green**: the test proves the controller works, yet the author might mistakenly assume authorization was verified.

Example of a test that creates a false sense of security while bypassing policy:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc(addFilters = false)
class MisleadingAdminTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void viewerAlsoReachesTheController() throws Exception {
        // Diagnostic only: 200 here exposes that URL authorization was skipped.
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isOk());
    }
}
~~~

This test receives 200 because the controller runs. Yet because filters do not run, the exact same result happens for `VIEWER` or anonymous requests. It does not prove `hasRole("ADMIN")` is enforced.

Required imports for this example include JUnit `@Test`, `@Autowired`, `SpringBootTest`, `AutoConfigureMockMvc`, `WithMockUser`, `MockMvc`, and static imports `get`, `status`. The `viewerAlsoReachesTheController` test is a diagnostic check to expose the misconfiguration; do not keep that 200 assertion as a valid security expectation.

If you add a negative case:

~~~java
@Test
@WithMockUser(roles = "VIEWER")
void viewerMustBeForbidden() throws Exception {
    mockMvc.perform(get("/api/admin"))
        .andExpect(status().isForbidden());
}
~~~

this case fails under `addFilters = false` because the controller still returns 200. Negative cases are critical checks for detecting missing filters.

## 3. @WithMockUser Does Not Replace Security Filters

`@WithMockUser` lets Spring Security Test create a mocked `Authentication` in `SecurityContext` for the test. It is very useful for testing authorization, but its scope must be understood accurately:

- The annotation creates an identity/authorities for the test.
- It does not automatically register `SecurityFilterChain` in MockMvc.
- It does not cause `AuthorizationFilter` to run if the servlet filter chain has been skipped.
- It does not check username/password, password encoders, or the user store.

When filters are disabled, the mocked context may still reside on the test thread and be readable by code calling `SecurityContextHolder` directly. Method security via Spring AOP proxies can also still run if enabled and the real bean is invoked. Yet that **does not prove URL authorization at the servlet filter layer** was tested.

Distinguish the layers:

| Security layer | Execution mechanism | Effect of addFilters=false |
| --- | --- | --- |
| URL authorization (`requestMatchers`, `hasRole`) | Servlet security filters, typically including `AuthorizationFilter` | Skipped if the filter chain is not registered |
| Authentication via HTTP Basic/form login/bearer token | Authentication filters | Does not run through the filter chain |
| CSRF | `CsrfFilter` | Not checked at the filter layer |
| Security headers | Relevant security filters | Not added by skipped filters |
| Method security (`@PreAuthorize`) | Method interceptor / Spring AOP proxy | May still run; does not depend on servlet filter registration |
| Business rules inside services | Application code | Still runs if the controller invokes the service |

Therefore, do not conclude that "addFilters=false disables all security". It skips filters registered in MockMvc. Security layers running via other mechanisms, such as method security, can still operate if configured and proxied.

## 4. Proper Test Example with Filters Enabled

Keep `SecurityConfiguration` and `AdminController` from section 2. Use this configuration:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc // addFilters defaults to true
class AdminSecurityTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousCannotReadAdmin() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void viewerCannotReadAdmin() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanReadAdmin() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isOk())
            .andExpect(content().string("admin data"));
    }
}
~~~

Three test cases verify three distinct states:

| Identity | Result | What is proven |
| --- | --- | --- |
| Anonymous | 401 with HTTP Basic | Entry point rejects unauthenticated requests |
| `VIEWER` | 403 | Authenticated user lacks sufficient permissions |
| `ADMIN` | 200 | User with permission is granted access |

If using form login or a custom entry point, anonymous requests may receive 302 or another status per the application's contract. Assert results matching the real configuration.

### Testing CSRF Alongside the Filter Chain

If a data-creation endpoint is a `POST` and CSRF is enabled:

~~~java
@PostMapping("/api/admin/reports")
@ResponseStatus(HttpStatus.CREATED)
void createReport() {
}
~~~

This controller snippet requires importing `PostMapping`, `ResponseStatus`, and `HttpStatus` from Spring MVC/Spring HTTP.

Test cases:

~~~java
@Test
@WithMockUser(roles = "ADMIN")
void postWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/api/admin/reports"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(roles = "ADMIN")
void postWithCsrfIsAccepted() throws Exception {
    mockMvc.perform(post("/api/admin/reports").with(csrf()))
        .andExpect(status().isCreated());
}
~~~

The POST tests need static imports `post`, `status`, and `SecurityMockMvcRequestPostProcessors.csrf`.

Without `CsrfFilter`, both requests can reach the controller and receive 201. This shows `addFilters = false` affects more than role authorization: it also bypasses CSRF and other servlet filters.

## 5. Which Filters Are Affected?

The `addFilters` attribute applies to servlet filters discovered in the application context when Boot configures MockMvc. For example:

| Filter / filter group | Role | What is lost when unregistered? |
| --- | --- | --- |
| Spring Security filter chain | Authentication, authorization, CSRF, security headers | Requests bypass HTTP security checks |
| Custom authentication filter | Handles custom tokens or headers | Tokens/headers are not processed in that filter |
| CORS filter | Checks CORS and handles preflight responses | Outcomes do not represent the filter's CORS policy |
| Character encoding filter | Normalizes request/response encoding | Encoding may differ from the real application |
| Request logging / tracing filter | Logs or attaches request metadata | Tests cannot verify that filter's behavior |
| Custom tenant / correlation filter | Sets up tenant or request context | Controllers may lack metadata normally received in production |

Not all web components are servlet filters. For instance, `HandlerInterceptor` and MVC argument resolvers have their own lifecycles. `addFilters = false` does not turn off all MVC infrastructure; it only affects Boot's registration of filters from the application context into MockMvc.

## 6. When to Use addFilters=false?

It can be used when a test's sole objective is pure controller testing and the author **intentionally excludes the servlet filter layer**. For example:

- Testing JSON serialization or mappings of a controller independently.
- Testing validation or exception responses where the test does not target filters.
- An MVC test that must be isolated from a custom filter outside the scope under examination.

However, if a test is named after or used as evidence for authentication, URL authorization, CSRF, CORS, or security headers, do not disable filters.

A clear way to organize is separating test classes:

~~~java
// Pure controller test; makes no claims about HTTP security.
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc(addFilters = false)
class ArticleControllerMvcTest {
    @Autowired
    MockMvc mockMvc;
}

// Security policy test; must run through filters.
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class ArticleSecurityTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

The two test classes serve different goals. Do not reuse passing results from `ArticleControllerMvcTest` to conclude that the security policy is verified.

## 7. What If the Context Hits Filter or Dependency Errors?

Sometimes authors add `addFilters = false` because a MockMvc test fails to start due to a custom filter or a missing filter dependency. Doing so makes the error vanish while simultaneously stripping out the behavior a security test is supposed to verify.

Find the specific cause instead:

1. **Missing filter bean:** import the configuration registering the filter or supply the appropriate dependency.
2. **Filter requires an external service:** replace out-of-scope collaborators with mocks; keep the real filter if it is under test.
3. **Slice test missing security config:** use `@Import(SecurityConfiguration.class)` and supply dependencies needed by the chain.
4. **Duplicate filter registration:** inspect both auto-configuration and manual registration config; do not add the same filter twice.
5. **Only one unrelated filter gets in the way:** design a cleaner test slice or filter configuration, and maintain a security integration test suite with full Spring Security filters.

When building MockMvc manually from the context, integrate Spring Security as follows:

~~~java
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

Do not use a builder without `springSecurity()` and conclude that URL authorization has been tested. If you need to test a controller standalone with `standaloneSetup`, keep it clearly separated from filter chain tests.

## 8. Distinguishing URL Authorization from Method Security

An application may protect an endpoint at two tiers:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/reports").hasRole("ADMIN")
    .anyRequest().authenticated()
);
~~~

and:

~~~java
@PreAuthorize("hasAuthority('REPORT_READ')")
public Report readReport() {
    // ...
}
~~~

URL rules execute inside the servlet security filter chain. Method rules execute via a Spring AOP proxy/interceptor when method security is enabled. Therefore:

- With `addFilters = false`, the URL rule above is not enforced by MockMvc's security filters.
- The `@PreAuthorize` method rule may still execute if the bean is Spring-proxied, method security is enabled, and the request actually calls through the proxy.
- A passing method security test does not prove URL authorization or CSRF works.
- A controller test using a mocked service cannot test method security inside the service's real implementation.

Write separate tests for each security layer if both matter.

## 9. Signs That a Test Is Skipping Filters

| Sign | What to check |
| --- | --- |
| Anonymous call to admin URL still returns 200 | `addFilters = false` or filter chain not attached |
| Viewer call to admin URL still returns 200 | `AuthorizationFilter` not running or matcher does not match |
| POST without CSRF still returns 201 | `CsrfFilter` not running |
| Security headers vanish | Header filters not registered |
| Test has `@WithMockUser` yet does not differentiate roles | Test identity does not mean URL authorization ran |
| `springSecurityFilterChain` bean exists yet requests pass through | Bean is in context but not registered with MockMvc |

You can inspect filter beans in the context to confirm configuration loaded, yet final proof must come from request behavior. An anonymous test must be blocked and an insufficient-role test must receive a denial response matching the application's configuration.

## 10. Practice Exercises

**Exercise 1 — Create a false green.** Enable `@AutoConfigureMockMvc(addFilters = false)` and write a `@WithMockUser(roles = "ADMIN")` test for `GET /api/admin`. Confirm the test gets 200. Then try anonymous and VIEWER on the same instance, and explain why responses no longer reflect the role rule.

**Exercise 2 — Restore filters.** Remove `addFilters = false`, re-run the anonymous, VIEWER, and ADMIN cases. Record the 401/403/200 results under the HTTP Basic configuration.

**Exercise 3 — CSRF.** Try a `POST` with filters disabled, then enable filters and compare requests with and without `with(csrf())`.

**Exercise 4 — Separate test scopes.** Create an MVC test class that does not need filters and a security test class using the default filter-enabled configuration. Name the tests so reviewers never confuse the two scopes.

**Exercise 5 — Method security.** Enable `@EnableMethodSecurity`, protect a service with `@PreAuthorize`, and compare a test invoking the real bean against one invoking a mock. Explain why method security can still run even when servlet filters are disabled.

## 11. Key Takeaways

`@AutoConfigureMockMvc(addFilters = false)` skips registering **servlet filters from the application context** into MockMvc. Security beans may still exist, yet URL authorization, authentication filters, CSRF, and security headers are not enforced through that request's filter chain.

A test checking only that a controller returns 200 can turn green even when anonymous requests or insufficient-role users pass right through. **To verify HTTP authorization, keep filters enabled and always include denied cases** alongside allowed ones. Use `addFilters = false` only for pure MVC tests with an explicitly documented scope, never as security proof.
