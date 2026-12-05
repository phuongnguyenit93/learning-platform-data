# webAppContextSetup vs. standaloneSetup: Differences in Configuration Scope

## Lesson Objectives

In the **MockMvc Setup** chapter of the **SPRING_SECURITY_TESTING** module, we learn how to verify authentication, authorization, and HTTP protection mechanisms using `spring-security-test`. For **Servlet/Spring MVC** applications, an important initial decision is whether to create `MockMvc` via `webAppContextSetup(...)` or `standaloneSetup(...)`. Both process mock requests inside the JVM, but they obtain their **MVC and Spring Security configurations** from different sources.

After this lesson, you will be able to:

1. Explain the exact scope of both builders and their relationship with `WebApplicationContext`.
2. Know which components are present by default and which must be registered manually: controllers, `@ControllerAdvice`, message converters, validators, interceptors, and servlet filters.
3. Understand why a `standaloneSetup` test can return **200 OK** on a route that should require authentication.
4. Set up `webAppContextSetup(...).apply(springSecurity())` to test the actual `SecurityFilterChain` of the **test application context**.
5. Choose the appropriate testing level among `standaloneSetup`, `@WebMvcTest`, `@SpringBootTest`, and testing with a real HTTP server.

## 1. Same MockMvc, Different Configuration Sources

`MockMvcBuilders` has two commonly used entry points:

~~~java
// Use Spring MVC infrastructure from an initialized WebApplicationContext:
MockMvc mvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
    .build();

// Build a test MVC environment around the specified controller:
MockMvc mvc = MockMvcBuilders.standaloneSetup(controller)
    .build();
~~~

Both approaches use `MockHttpServletRequest` / `MockHttpServletResponse` objects to invoke the Spring MVC pipeline **without going through a TCP port**. The difference lies in how `DispatcherServlet` and the accompanying MVC components are created:

~~~mermaid
flowchart TB
    A["MockMvcBuilders"] --> B["webAppContextSetup(context)"]
    A --> C["standaloneSetup(controller)"]
    B --> D["Test's WebApplicationContext"]
    D --> E["MVC beans + configuration<br/>present in the context"]
    C --> F["Provided controller<br/>+ basic default MVC setup"]
    C --> G["Customizations declared<br/>directly on the builder"]
    E --> H["MockMvc.perform(...)"]
    F --> H
    G --> H
~~~

**`webAppContextSetup`** uses the MVC beans and configuration from the loaded `WebApplicationContext`: `HandlerMapping`, `HandlerAdapter`, `ViewResolver`, `@ControllerAdvice`, data converters, and related configurations provided by the context. The exact scope depends on the type of context loaded: a full `@SpringBootTest` versus a `@WebMvcTest` that loads only a slice of the application.

**`standaloneSetup`** takes the directly passed controller(s) and builds a default MVC configuration for testing. It still recognizes `@GetMapping`, `@PostMapping`, binding, and many basic MVC behaviors. However, it **does not automatically scan all application beans**, nor does it automatically inherit MVC/Security customizations declared in the application context. Whatever you want to use must be explicitly provided or registered.

An important boundary: **`webAppContextSetup` does not automatically mean the Security Filter Chain is properly wired into MockMvc**. When building with the builder manually, integrate Spring Security via `.apply(springSecurity())`; with `@AutoConfigureMockMvc`, Spring Boot typically registers filters from the test context under its default configuration.

## 2. Configuration Scope Comparison Table

| Aspect | `webAppContextSetup(context)` | `standaloneSetup(controller)` |
| --- | --- | --- |
| Input | An initialized `WebApplicationContext` | One or more controller instances |
| Startup process | Requires a Spring TestContext/web context | Can run without starting a Spring context |
| Controller and dependencies | Uses beans/proxies created and injected by Spring | Uses the passed instance; dependencies must be supplied manually if instantiated with `new` |
| `@ControllerAdvice` / global exception handlers | Pulled from beans present in the context | Requires `setControllerAdvice(...)` to use custom ones |
| Message converters / JSON formatting | Follows the MVC configuration in the test context | Standalone defaults or `setMessageConverters(...)` |
| Formatters, converters, validators, argument resolvers | Follows the MVC configuration in the test context | Only defaults and those explicitly added via the builder |
| Interceptors | Follows the loaded MVC configuration | Registered manually via `addInterceptors(...)` |
| Servlet filters | Can connect the context's filter chain when properly integrated | Does not automatically pull application filters; must be added manually |
| Spring Security authorization at HTTP layer | Testable with the test context's real `SecurityFilterChain` when attached to MockMvc | No `SecurityFilterChain` unless you explicitly integrate one |
| Method security such as `@PreAuthorize` | Testable if proxies and method security are enabled in the context | Does not automatically create security proxies for controllers/services built with `new` |
| Typical goal | Testing MVC behavior + security configuration wired into the test context | Testing an isolated controller, mapping, serialization, results, and errors |
| Detecting application config errors | Better within the scope of the context actually loaded | Limited, because application configuration may be bypassed |

Do not infer that `standaloneSetup` has **zero** MVC configuration: it sets up the default components needed to run a controller. The difference lies in **whether the application's own configuration is inherited**.

## 3. Practical Example: Same Endpoint, Different Security Outcomes

Suppose an application has a public endpoint and an `ADMIN`-only endpoint. We will create two `MockMvc` instances in the same test class targeting the exact same controller, to clearly see the role of the filter chain.

### 3.1. Sample Servlet Application

The example uses modern Spring Boot, Spring MVC, and Spring Security (`SecurityFilterChain` syntax). File `src/main/java/example/DemoApplication.java`:

~~~java
package example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }
}

@RestController
class AdminController {
    @GetMapping("/api/public")
    String publicInfo() {
        return "public";
    }

    @GetMapping("/api/admin")
    String adminInfo() {
        return "admin";
    }
}

@Configuration
class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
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

With this HTTP Basic configuration, `GET /api/admin` without a user must return **401 Unauthorized**, an authenticated user lacking `ROLE_ADMIN` must receive **403 Forbidden**, and a user with the `ADMIN` role receives **200 OK**. These numbers are tied to **the configuration in this example**, not a fixed rule for every application (form login can redirect with 302).

Commonly used Gradle test dependencies:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

The application requires `spring-boot-starter-web` and `spring-boot-starter-security` at runtime. If using Maven, add the corresponding test dependencies in the `test` scope.

### 3.2. Two Builders in One Test Class

File `src/test/java/example/MockMvcScopeTest.java`:

~~~java
package example;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.standaloneSetup;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class MockMvcScopeTest {
    @Autowired
    WebApplicationContext context;

    @Autowired
    AdminController controller;

    MockMvc contextMvc;
    MockMvc standaloneMvc;

    @BeforeEach
    void setUp() {
        contextMvc = webAppContextSetup(context)
            .apply(springSecurity())
            .build();

        standaloneMvc = standaloneSetup(controller)
            .build();
    }

    @Test
    void standaloneDoesNotAutomaticallyLoadSecurityFilters() throws Exception {
        // The controller runs, but there is no HTTP authorization layer.
        standaloneMvc.perform(get("/api/admin"))
            .andExpect(status().isOk())
            .andExpect(content().string("admin"));
    }

    @Test
    void contextWithSecurityRejectsAnonymous() throws Exception {
        contextMvc.perform(get("/api/admin"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void contextWithSecurityRejectsInsufficientRole() throws Exception {
        contextMvc.perform(get("/api/admin"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void contextWithSecurityAcceptsAdmin() throws Exception {
        contextMvc.perform(get("/api/admin"))
            .andExpect(status().isOk())
            .andExpect(content().string("admin"));
    }

    @Test
    void publicEndpointWorksInBoth() throws Exception {
        standaloneMvc.perform(get("/api/public"))
            .andExpect(status().isOk());
        contextMvc.perform(get("/api/public"))
            .andExpect(status().isOk());
    }
}
~~~

The first test **intentionally demonstrates a test-scope gap**: it returns 200 on `/api/admin` because the standalone builder registered the controller but **did not register the servlet security filters**. That is not a proven vulnerability in the running application; it is a sign that the test fails to verify HTTP authorization.

In the tests using `contextMvc`, `springSecurity()` integrates `springSecurityFilterChain` from `WebApplicationContext`, so the `hasRole("ADMIN")` policy is enforced. `@WithMockUser` creates an identity in `SecurityContext` to test authorization; it **does not verify passwords or the real login flow**.

> In the example, `standaloneSetup(controller)` receives a Spring-injected controller because the test class runs with `@SpringBootTest`. When writing a true standalone test to save context startup cost, you usually instantiate the controller yourself via its constructor along with mock dependencies. Using the same Spring context here is solely to compare the two builders under easily observable conditions.

### 3.3. Expected Results

| Test case | Builder | Result in example | Why |
| --- | --- | --- | --- |
| `GET /api/admin`, anonymous | Plain `standaloneSetup` | 200 | No filter checks roles |
| `GET /api/admin`, anonymous | `webAppContextSetup` + Security | 401 | HTTP Basic requires authentication |
| `GET /api/admin`, `VIEWER` | `webAppContextSetup` + Security | 403 | Missing `ROLE_ADMIN` |
| `GET /api/admin`, `ADMIN` | `webAppContextSetup` + Security | 200 | Authenticated with sufficient role |
| `GET /api/public`, anonymous | Both | 200 | Controller works, route is public |

The key takeaway is **same controller, same request, yet different processing pipelines because the filter configurations differ**. A result only counts as evidence of endpoint protection when the test actually traverses the security mechanisms under verification.

## 4. If You Must Use standaloneSetup, How Do You Add Configuration?

`standaloneSetup` suits small test cases focused on a controller. For controllers with dependencies, prefer constructor injection so tests can easily supply mocks:

~~~java
OrderService service = mock(OrderService.class);
OrderController controller = new OrderController(service);

MockMvc mvc = MockMvcBuilders.standaloneSetup(controller)
    .build();
~~~

This is an **illustrative structural pattern**, assuming the project already defines `OrderService`, `OrderController`, and uses Mockito. The example emphasizes that the builder does not automatically look up service beans to supply a controller created with `new`.

Useful configuration hooks:

| `StandaloneMockMvcBuilder` API | Purpose |
| --- | --- |
| `setControllerAdvice(...)` | Bring specific exception handlers/controller advice into the test |
| `setMessageConverters(...)` | Configure JSON/XML/body conversion to test |
| `setValidator(...)` | Use a custom validator for `@Valid` / `@Validated` |
| `setConversionService(...)` | Use a custom converter/formatter |
| `setCustomArgumentResolvers(...)` | Add the application's argument resolvers |
| `addInterceptors(...)` | Insert a `HandlerInterceptor` to test |
| `addFilters(...)` | Add one or more servlet filters |

Example declaring several MVC parts with test-supplied instances:

~~~java
MockMvc mvc = MockMvcBuilders.standaloneSetup(controller)
    .setControllerAdvice(errorAdvice)
    .setMessageConverters(jsonConverter)
    .setValidator(validator)
    .addInterceptors(auditInterceptor)
    .build();
~~~

Here `errorAdvice`, `jsonConverter`, `validator`, and `auditInterceptor` are objects the test must create/provide beforehand; the code illustrates the configuration API. They are **not automatically loaded** from the Spring context.

### Is Adding Spring Security to standalone Enough?

A technique you can use is passing the actual `Filter` from the `springSecurityFilterChain` bean and integrating it with the `springSecurity(filter)` overload:

~~~java
// In a test with WebApplicationContext:
Filter securityFilterChain =
    context.getBean("springSecurityFilterChain", Filter.class);

MockMvc securedStandaloneMvc = MockMvcBuilders
    .standaloneSetup(controller)
    .apply(springSecurity(securityFilterChain))
    .build();
~~~

Corresponding imports: `jakarta.servlet.Filter`; `MockMvcBuilders` and `SecurityMockMvcConfigurers.springSecurity`. `springSecurity(filter)` connects the passed filter along with Spring Security Test support for `MockMvc`. This approach requires the application to have provided the right filter chain; it **does not automatically bring along the entire MVC configuration** from the context, and if the test still has to load the full context just to obtain the filter, the speed advantage of standalone diminishes.

For tests aimed purely at verifying a controller's mappings or JSON, a compact standalone setup makes sense. However, to prove an endpoint is protected according to application policy, `webAppContextSetup` and the security configuration from the test context are usually the less error-prone path.

## 5. Impact on Other Security Layers

### 5.1. SecurityContext and Identity Mocking

In `spring-security-test`, utilities such as `@WithMockUser`, `with(user("alice"))`, `with(jwt())`, `with(oauth2Login())`, and `with(oidcLogin())` help create **mocked** authentication state. They are especially useful for authorization tests because you do not need to go through a login flow or external identity provider.

However, **creating a mock user does not replace attaching `SecurityFilterChain`**. A test using `@WithMockUser(roles = "ADMIN")` and calling `standaloneSetup(controller)` cannot automatically be considered a role-based security test. When the filter chain is absent, the test may only be exercising controller code.

For JWT/OAuth2/OIDC, separate two goals:

- **Authorization test:** mock the principal/authorities to check routes, scopes, and roles; use the integrated security pipeline.
- **Authentication test:** send credentials or tokens through the application's actual authentication mechanism to test the decoder, validator, provider, and error handling. `with(jwt())` does not automatically verify the signature, issuer, audience, or expiration of a real token.

### 5.2. Method Security Differs from Servlet Filters

`@PreAuthorize` and method security annotations are applied by Spring via proxies/interceptors when method security is enabled, such as with `@EnableMethodSecurity`. If you instantiate a service/controller with `new` and pass it into standalone, that proxy does not appear automatically, so annotations may not be enforced.

Conversely, if you pass into standalone a **security-proxied bean** obtained from the context, some method security may still execute even when servlet filters are not wired in. Therefore, you should not claim "standalone always skips all security"; you must identify **the exact layer under test** and how objects are created. To verify HTTP protection, observe the path through `SecurityFilterChain`.

### 5.3. CSRF, CORS, and Security Headers

CSRF, CORS, and many security headers are handled at the filter layer. When standalone lacks the appropriate filters:

- A `POST` without a CSRF token can go straight into the controller.
- CORS preflight or response headers may differ from the running application.
- Headers added by Spring Security, such as `X-Content-Type-Options`, may not appear.

For example, with a `SecurityFilterChain` where CSRF is enabled, a `POST` to a write endpoint generally requires a valid token; in MockMvc, you can use `with(csrf())` for a valid request and `with(csrf().useInvalidToken())` for a rejection case. Only conclude that CSRF protection is tested when the relevant security filter is present and tests cover both valid and invalid cases.

## 6. Comparison with @WebMvcTest and @SpringBootTest

The two builders are **ways to construct MockMvc**; the two annotations below are **ways to load the Spring test context**. They live at different decision layers.

| Option | Spring context loaded | Where does MockMvc get its configuration? | Suitable when |
| --- | --- | --- | --- |
| `standaloneSetup(new Controller(...))` | Not required | Standalone defaults + manual declarations | Testing an isolated controller with mocked dependencies |
| `@WebMvcTest(SomeController.class)` + `@AutoConfigureMockMvc` (often auto-applied by Boot) | Web/MVC slice; some other beans/configs are not loaded | From the slice's web context | Testing a controller and the MVC/Security config belonging to the slice |
| `@SpringBootTest(webEnvironment = MOCK)` + `@AutoConfigureMockMvc` | Broader application context, depending on test config | From the loaded web context | Testing MVC/Security integration within the application |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` + HTTP client | Application and embedded web server running on a real port | Requests go through HTTP and the servlet container | Testing server behavior, cookies, network/container infrastructure |

In Spring Boot, `@WebMvcTest` typically auto-configures MockMvc and loads only web-layer-related beans, including the Spring Security configuration selected/loaded by the slice. However, **the slice may lack `SecurityFilterChain`, services, or dependencies/configurations required for production behavior**. Declare imports or mock the needed dependencies and verify with an access-denied test.

Example with `@SpringBootTest`:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class BootMvcTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

`@AutoConfigureMockMvc` lets Boot create `MockMvc` from the context; by default registered filters are included in MockMvc (unless disabled, e.g., `addFilters = false`). Unlike manual builder calls, you do not have to call `webAppContextSetup(...)` in the test. Avoid mixing a Boot-provided `MockMvc` with a separate `standaloneSetup` and assuming both instances share the same configuration.

**For Reactive/WebFlux applications**, the appropriate tool is `WebTestClient`, not `MockMvc`. `WebTestClient.bindToController(...)` and `WebTestClient.bindToApplicationContext(...)` likewise reflect the difference between per-controller configuration and context-based configuration, but you must use the corresponding reactive security integration. Only `WebTestClient.bindToServer()` creates a client communicating with a running HTTP server.

Note: **`WebEnvironment.MOCK` still has no real HTTP server**. `webAppContextSetup` can test Spring Security logic very close to the application inside the test context, but it does not perform TCP/TLS handshakes, proxy forwarding, or interaction with a running servlet container. When those must be verified, switch to `RANDOM_PORT` and send requests with a real HTTP client.

## 7. Choosing a Builder Based on the Question to Answer

~~~mermaid
flowchart TD
    A["What do you want to verify?"] --> B{"Only controller logic,<br/>binding, JSON, error handling?"}
    B -->|Yes| C["standaloneSetup<br/>+ required configuration"]
    B -->|No| D{"Need MVC config +<br/>test context's Spring Security?"}
    D -->|Yes| E["webAppContextSetup(context)<br/>.apply(springSecurity())"]
    D -->|No| F{"Need HTTP server / TLS<br/>/ proxy or network?"}
    F -->|Yes| G["RANDOM_PORT + HTTP client<br/>and appropriate infrastructure"]
    F -->|No| H["Unit test / method security test<br/>for the specific target"]
~~~

In a project with multiple controllers and authorization rules, an effective organization is typically:

1. Use `standaloneSetup` for pure controller tests where you precisely control the required dependencies and MVC customizations.
2. Use `@WebMvcTest` or `webAppContextSetup` to check MVC configuration, advice, formatters, and filters within the chosen context scope.
3. Use `@SpringBootTest` + security filters for critical security cases: anonymous blocked, wrong role/scope blocked, sufficient permissions allowed, valid/invalid CSRF, and authentication failures.
4. Supplement with real HTTP tests when requirements depend on the container, session cookies across proxies, TLS, or external system integrations.

### Self-Check for a Security Test

Before trusting a test result, answer:

- Does the test load the right `SecurityFilterChain`?
- Is `MockMvc` obtained from the context or a standalone builder? Are filters actually wired into that instance?
- Is there an anonymous or insufficiently privileged user test case that **gets denied** under the chosen authentication mechanism?
- Are `@WithMockUser` or `jwt()` being used to test authorization, or are we confusing them with testing real authentication?
- Are the necessary `@ControllerAdvice`, converters, validation, and method-security proxy beans present in the test scope?

A `status().isOk()` test on a standalone controller can be very useful for confirming a response. Yet that same test is **insufficient as evidence** that the route is protected by Spring Security if the security pipeline is not integrated.

## 8. Practice Exercises

**Exercise 1 — Spotting a false positive.** Starting from the application in section 3, add a test `standaloneMvc.perform(get("/api/admin")).andExpect(status().isUnauthorized())`. Explain why the test fails and why the mistake lies in the test-scope assumption rather than necessarily in the application configuration.

**Exercise 2 — Testing role-based authorization with two roles.** Add `GET /api/reports` for `REPORT_VIEWER` only. Write one denied case and one allowed case using `contextMvc` with `@WithMockUser`.

**Exercise 3 — Testing CSRF.** Add a `POST /api/admin` endpoint for `ADMIN`. Using `contextMvc`, distinguish the responses for requests with `with(csrf())`, without a token, and with an invalid token. Explain why a standalone test without filters cannot prove CSRF protection.

**Exercise 4 — Comparing MVC configuration.** Add a `@RestControllerAdvice` that converts exceptions into structured JSON. Check the response with `webAppContextSetup` and `standaloneSetup`; then register the advice manually on standalone and compare again.

**Exercise 5 — Evaluating scope.** Replace `@SpringBootTest` with `@WebMvcTest(AdminController.class)` and supply any dependencies or security configuration needed for the slice. Identify each change in loaded scope and re-verify the `401/403/200` cases.

## 9. Key Takeaways

`webAppContextSetup` uses **the MVC configuration already present in the test's WebApplicationContext**, making it suitable for testing application behavior alongside the actually loaded security beans. `standaloneSetup` builds **a minimal MVC environment around the provided controller**, which is convenient for isolated testing but easily misses filters, advice, converters, or proxies unless the test registers them.

For **SPRING_SECURITY_TESTING**, the most important step is verifying **whether the test request passes through the right `SecurityFilterChain`**. An endpoint returning 200 in a test only proves that the controller succeeded within **that test's configuration scope**; to conclude that authentication/authorization rules work, you must test both allowed and denied cases against the corresponding security pipeline.
