# SecurityMockMvcConfigurers.springSecurity for Connecting Test Infrastructure

## Lesson Objectives

In the **MockMvc Setup** chapter of the **SPRING_SECURITY_TESTING** module, learners need to verify authentication, authorization, and HTTP protection using `spring-security-test`. This lesson focuses on **Servlet/Spring MVC** applications and the `SecurityMockMvcConfigurers.springSecurity()` method: the bridge that makes `MockMvc` requests actually pass through the Spring Security mechanism in the test application context.

By the end of this lesson, you will be able to:

1. Explain why merely having `@WithMockUser` or a `SecurityFilterChain` bean in the context is not enough to confirm that a `MockMvc` instance is testing HTTP security.
2. Use `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build()` properly.
3. Distinguish manual integration from Spring Boot's `@AutoConfigureMockMvc`.
4. Verify identities via `@WithMockUser`, `with(user(...))`, 401/403 status codes, and CSRF on the **same pipeline**.
5. Diagnose missing filters, mismatched context configurations, duplicate filter registrations, and confusion between mocked authentication and real authentication.

## 1. Why Does MockMvc Need Integration with Spring Security?

`MockMvc` creates a `MockHttpServletRequest`, feeds the request into Spring MVC, and lets you assert on responses **without opening a real HTTP port**. However, the ability to test URL mappings, controllers, or JSON **does not automatically guarantee** that the security filter chain is attached to the `MockMvc` instance you are using.

Suppose the application configuration requires the `EDITOR` role for `POST /api/articles`. If a test only instantiates the controller via `standaloneSetup(controller)` without adding filters, the controller may return **201 Created** even for an anonymous user. That outcome shows the controller runs; it does not confirm the authorization policy works.

When using `webAppContextSetup(context)`, Spring MVC pulls configuration from `WebApplicationContext`. Even so, **a manual builder still needs Spring Security integration** so security filters participate in requests and `SecurityContext` mocking utilities behave consistently. The standard integration call is:

~~~java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

MockMvc mockMvc = webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
~~~

This is the static `springSecurity()` method in the `SecurityMockMvcConfigurers` class from `spring-security-test`; it is **not** a `springSecurity()` method on `HttpSecurity` or a custom bean with that name written by the application.

## 2. Which Components Does springSecurity() Connect?

A Servlet application may define one or more `SecurityFilterChain` beans. Spring Security gathers these chains into an entry filter, typically under the bean name **`springSecurityFilterChain`**. The internal coordinator is `FilterChainProxy`, responsible for choosing the chain matching the request and running its security filters.

`SecurityMockMvcConfigurers.springSecurity()` performs the necessary integration steps between Spring MVC Test and Spring Security Test:

- Retrieves the **entry filter** `springSecurityFilterChain` from `WebApplicationContext` to place it into `MockMvc`'s pipeline.
- Connects **`TestSecurityContextHolder`** support with request processing via post-processors provided by Spring Security Test, allowing the security context created for the test to be used within the mock MVC flow.
- Enables test helpers such as `@WithMockUser`, `with(user(...))`, `with(authentication(...))`, or authentication-related assertions to operate on a request with security integrated.

~~~mermaid
flowchart TD
    A["JUnit test"] --> B["MockMvc.perform(...)"]
    C["@WithMockUser / with(user(...))"] --> D["Test SecurityContext"]
    E["WebApplicationContext"] --> F["springSecurityFilterChain bean"]
    G[".apply(springSecurity())"] --> H["Configure MockMvc<br/>filter + test context"]
    D --> H
    F --> H
    B --> H
    H --> I["FilterChainProxy:<br/>select SecurityFilterChain"]
    I --> J["Authentication / Authorization<br/>CSRF / security headers"]
    J --> K["DispatcherServlet / Controller<br/>if request is allowed"]
    K --> L["andExpect(...)"]
~~~

**The two parts complement each other:** having a mock identity in the test context does not prove security filters ran; having a filter bean in the Spring context does not prove the **MockMvc instance** registered that filter. *Denied* test cases (e.g., 401, 403) are what verify the expected end-to-end behavior.

> **Note on bean type:** `SecurityFilterChain` is the policy for a set of requests; `FilterChainProxy` is the dispatcher. The `springSecurityFilterChain` bean exposes the `jakarta.servlet.Filter` interface to callers. Depending on the Spring Security version, it may be wrapped by another component; do not blindly cast this bean to `FilterChainProxy`.

## 3. Preparing a Spring Boot Servlet Project

The following example uses Spring Boot 3.x, Spring MVC, Spring Security 6.x, Java 17+, and JUnit Jupiter. On other versions, auto-configuration annotation packages may vary; the core idea remains configuring `SecurityFilterChain` and integrating it properly with `MockMvc`.

In Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

`spring-boot-starter-test` provides JUnit, Spring Test, and MockMvc; `spring-security-test` provides `springSecurity()`, `@WithMockUser`, and the security request post-processors. With Maven, use the corresponding artifacts and the `test` scope for the two test dependencies.

### 3.1. Controller and SecurityFilterChain

File `src/main/java/example/DemoApplication.java`:

~~~java
package example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }
}
~~~

File `src/main/java/example/ArticleController.java`:

~~~java
package example;

import java.security.Principal;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ArticleController {
    @GetMapping("/api/public")
    public String publicInfo() {
        return "public";
    }

    @GetMapping("/api/me")
    public String currentUser(Principal principal) {
        return principal.getName();
    }

    @PostMapping("/api/articles")
    public ResponseEntity<Void> createArticle() {
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }
}
~~~

File `src/main/java/example/SecurityConfiguration.java`:

~~~java
package example;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public").permitAll()
                .requestMatchers(HttpMethod.POST, "/api/articles")
                    .hasRole("EDITOR")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            // Keep default CSRF enabled to verify POST with/without a token.
            .build();
    }
}
~~~

The example establishes clear rules:

| Request | User | Expected outcome |
| --- | --- | --- |
| `GET /api/public` | Anonymous | 200 |
| `GET /api/me` | Anonymous | 401 with HTTP Basic |
| `GET /api/me` | Authenticated | 200; body is the username |
| `POST /api/articles` + valid CSRF | `VIEWER` | 403 due to missing `ROLE_EDITOR` |
| `POST /api/articles` + valid CSRF | `EDITOR` | 201 |
| `POST /api/articles` without CSRF | `EDITOR` | 403 |

Note the difference between **logging in** and **being authorized**: `@WithMockUser(roles = "EDITOR")` creates the `ROLE_EDITOR` authority for the test without performing a user lookup or password check.

## 4. Using springSecurity() with webAppContextSetup

The following `src/test/java/example/ArticleSecurityMockMvcTest.java` file illustrates attaching the security configurer to a **manually built** builder.

~~~java
package example;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.webAppContextSetup;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ArticleSecurityMockMvcTest {
    @Autowired
    WebApplicationContext context;

    MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        mockMvc = webAppContextSetup(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void publicRequestIsAllowed() throws Exception {
        mockMvc.perform(get("/api/public"))
            .andExpect(status().isOk())
            .andExpect(content().string("public"));
    }

    @Test
    void anonymousRequestIsRejected() throws Exception {
        mockMvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "linh", roles = "VIEWER")
    void annotationSetsAuthenticatedUser() throws Exception {
        mockMvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(content().string("linh"));
    }

    @Test
    void requestProcessorSetsAuthenticatedUser() throws Exception {
        mockMvc.perform(get("/api/me")
                .with(user("mai").roles("VIEWER")))
            .andExpect(status().isOk())
            .andExpect(content().string("mai"));
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void insufficientRoleIsRejected() throws Exception {
        mockMvc.perform(post("/api/articles").with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "EDITOR")
    void editorCanCreateArticle() throws Exception {
        mockMvc.perform(post("/api/articles").with(csrf()))
            .andExpect(status().isCreated());
    }

    @Test
    @WithMockUser(roles = "EDITOR")
    void editorWithoutCsrfIsRejected() throws Exception {
        mockMvc.perform(post("/api/articles"))
            .andExpect(status().isForbidden());
    }
}
~~~

In the example:

- `@SpringBootTest(webEnvironment = MOCK)` loads `WebApplicationContext` without running a real HTTP server.
- `webAppContextSetup(context)` lets MockMvc use the MVC components loaded in the context.
- `.apply(springSecurity())` wires in the security filter and enables using the test `SecurityContext`.
- `@WithMockUser` applies an identity at the test-method level; `with(user(...))` applies an identity specific to **one request**.
- `with(csrf())` supplies a valid CSRF token to separate a 403 caused by access permissions from a 403 caused by CSRF.

The `anonymousRequestIsRejected`, `insufficientRoleIsRejected`, and `editorWithoutCsrfIsRejected` cases are especially valuable: they confirm that scenarios that ought to be blocked actually are blocked, reducing the risk of **false-green** tests when filters are not loaded.

### Why Not Only Check 200/201?

Suppose `.apply(springSecurity())` is accidentally omitted. A request going straight to the controller can return 200/201, so "allowed" tests still pass. However, cases expecting 401/403 will fail. Therefore, a security test suite must include **allowed, unauthenticated, authenticated with insufficient role, and missing/invalid CSRF**.

Request flow diagram:

~~~mermaid
flowchart LR
    A["@WithMockUser / with(user)"] --> B["Request SecurityContext"]
    C["MockMvc.perform"] --> D["springSecurity() applied"]
    B --> D
    D --> E["Security filters"]
    E --> F{"Validation passes?"}
    F -->|No| G["401 / 403"]
    F -->|Yes| H["Controller"]
    H --> I["200 / 201"]
~~~

## 5. Relationship with TestSecurityContextHolder and Request Post-Processors

Spring Security Test supports several ways to configure mocked authentication:

| Usage | Where is the identity set? | Suitable for testing |
| --- | --- | --- |
| `@WithMockUser(username = "linh", roles = "EDITOR")` | Test method/class, via Spring Test infrastructure | Request authorization within a test |
| `with(user("linh").roles("EDITOR"))` | On a specific MockMvc request | Two requests in the same test with different identities |
| `with(anonymous())` | A specific request | Public routes and anonymous scenarios |
| `with(authentication(authentication))` | A request, using a test-supplied `Authentication` object | Custom principal and authorities |
| `with(jwt())` | A request, mocked `JwtAuthenticationToken` | Resource server scope/authority authorization |
| `with(oauth2Login())` or `with(oidcLogin())` | A request, principal after OAuth2/OIDC login | Post-login authorization rules |

`@WithMockUser` is prepared by Spring Security Test via test execution listener infrastructure, creating the appropriate `SecurityContext` for the test. Request post-processors such as `with(user(...))` or `with(authentication(...))` prepare authentication on the **request**. The security configurer integrates this test context handling with MockMvc's filter chain.

Example running two identities on the same MockMvc instance:

~~~java
mockMvc.perform(get("/api/me")
        .with(user("alice").roles("VIEWER")))
    .andExpect(status().isOk())
    .andExpect(content().string("alice"));

mockMvc.perform(get("/api/me")
        .with(user("bob").roles("EDITOR")))
    .andExpect(status().isOk())
    .andExpect(content().string("bob"));
~~~

`@WithMockUser` and `with(user(...))` help isolate authorization tests, yet they **do not invoke** `AuthenticationProvider` to check username/password. Likewise, `with(jwt())` does not prove a JWT signature was verified by a decoder. To test the real authentication path, send an `Authorization` header or login payload to the configured filter and do not use a pre-authenticated post-processor for that case.

> Avoid calling `SecurityContextHolder.setContext(...)` manually and assuming MockMvc will read that exact context for every request. Spring Security manages context lifecycle through filters and its storage repository; `@WithMockUser` and the post-processors provided by `spring-security-test` are the more reliable choices for tests.

## 6. Comparison with @AutoConfigureMockMvc in Spring Boot

When using Spring Boot and wanting less boilerplate, you can let Boot create `MockMvc`:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class ArticleSecurityBootTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousCannotReadProfile() throws Exception {
        mockMvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

Corresponding imports: `org.springframework.boot.test.context.SpringBootTest`, `org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc` (Spring Boot 3.x), `org.springframework.beans.factory.annotation.Autowired`, JUnit `@Test`, and MockMvc request/result static imports.

`@AutoConfigureMockMvc` registers a `MockMvc` linked to the web application context. By default `addFilters = true`, so `Filter`s in the test context, including security filters if present, are applied. With `spring-security-test` on the classpath, Boot can provide the necessary Spring Security Test integration; you usually only need to inject `MockMvc`.

**You do not need to create a second builder** if the Boot-provided MockMvc instance already has filters. What matters is knowing which instance the test calls:

~~~java
// Boot manages MockMvc:
@AutoConfigureMockMvc
@Autowired MockMvc bootMockMvc;

// Or build a separate MockMvc manually from WebApplicationContext:
MockMvc manualMockMvc = webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

These two lines represent **two alternative configuration styles**. Avoid accidentally adding the same filter twice to **the same builder**, as running a filter repeatedly can cause erroneous behavior.

A configuration that easily breaks security tests:

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

It disables filter registration on the Boot-created MockMvc, which can cause 401/403 assertions to break. This setting is occasionally useful for pure controller tests, but unsuitable when the goal is asserting that an endpoint is protected by Spring Security.

## 7. The standaloneSetup and springSecurity(Filter) Case

`MockMvcBuilders.standaloneSetup(controller)` builds an MVC environment around the controller; it **does not automatically look up filters from the Spring context**. If you want to integrate an existing security filter, `SecurityMockMvcConfigurers` also has an overload accepting a `Filter` object:

~~~java
import jakarta.servlet.Filter;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;

Filter securityFilter =
    context.getBean("springSecurityFilterChain", Filter.class);

MockMvc securedStandalone = MockMvcBuilders.standaloneSetup(controller)
    .apply(springSecurity(securityFilter))
    .build();
~~~

Here `context` is a `WebApplicationContext` that has loaded Spring Security; `controller` is the instance provided by the test. The snippet illustrates a specialized configuration, not a *context-less* standalone model. Types `MockMvc`, `MockMvcBuilders`, and the `controller` bean must be imported/supplied in the appropriate test class.

This approach only wires in the filter you pass; it **does not automatically load all** `@ControllerAdvice`, custom message converters, MVC argument resolvers, or method-security proxies from the application context. When the goal is verifying the application's real security configuration, `webAppContextSetup(context).apply(springSecurity())` generally requires less manual assembly.

Distinguish two operations:

- `.addFilters(filter)`: directly adds a servlet filter to MockMvc, useful when you only need to test a filter or configure manually.
- `.apply(springSecurity(...))`: uses Spring Security Test's specialized configurer to attach the filter **and** enable mocked authentication context support.

When using helpers like `@WithMockUser` or `with(user(...))`, pick the full integration configuration matching how you build MockMvc.

## 8. When springSecurity() Does Not Behave as Expected

### 8.1. springSecurityFilterChain Not Found

`springSecurity()` does not generate a security policy for a context without web security. If the entry filter bean is missing, the builder cannot complete.

Check in order:

1. Does the project have the `spring-boot-starter-security`/corresponding Spring Security web dependency?
2. Does the test load the right `SecurityConfiguration` and `SecurityFilterChain` beans?
3. Does `@WebMvcTest` create a slice context different from the real application context? Is `@Import(SecurityConfiguration.class)` or an appropriate test configuration needed?
4. Does `context.getBean("springSecurityFilterChain", Filter.class)` return a filter?

Example introspection in a test:

~~~java
@Autowired
ApplicationContext applicationContext;

@Test
void securityFilterExists() {
    assertThat(applicationContext
        .getBean("springSecurityFilterChain"))
        .isInstanceOf(jakarta.servlet.Filter.class);
}
~~~

Assumed imports: `org.springframework.context.ApplicationContext` and `org.assertj.core.api.Assertions.assertThat`. This checks **bean existence**, which is not enough to prove MockMvc registered or executed the filter. Pair it with a denied request case.

### 8.2. Bean Exists, Yet Anonymous Still Gets 200

Common when the test uses a **different** MockMvc instance from the one configured with `springSecurity()`, or filter registration is disabled. Additionally, with multiple `SecurityFilterChain` beans, the request may **match no chain** or match a chain permitting access.

Example applying policy only to `/api/**`:

~~~java
http.securityMatcher("/api/**");
~~~

A `/admin` request falls outside that matcher region. If the application has no fallback chain, out-of-scope routes may pass through no Spring Security chain at all. Check `securityMatcher`, chain `@Order`s, and test both inside and outside matched regions.

### 8.3. Test Has @WithMockUser Yet Still Receives 401/403

Common causes include:

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `@WithMockUser` yet request is anonymous | MockMvc/test context integration is missing or test uses an unconfigured instance | Use `.apply(springSecurity())` or Boot's auto-configured MockMvc |
| `@WithMockUser(roles = "EDITOR")` still gets 403 | `POST` request missing CSRF token | Add `with(csrf())`; write a separate missing-token test |
| `@WithMockUser(roles = "ADMIN")` still gets 403 | Rule requires a different authority, or a different chain was selected than expected | Check `ROLE_` prefix, `hasAuthority`, and chain matchers |
| Anonymous gets 302 instead of 401 | `formLogin` redirects to the login page | Assert the redirect matching the actual contract rather than forcing HTTP Basic |
| No SecurityContext in controller | Context filter or post-processor not attached, or incompatible request builder used | Check MockMvc config and test identity on `GET /api/me` |
| Filter runs twice | Both auto-register and manual filter addition used on the same builder | Establish one unified filter registration path |

In particular, `with(csrf())` only **creates a CSRF token on the request**. It does not add `CsrfFilter` to MockMvc. If the test does not pass through the filter, CSRF tests can produce misleading results.

### 8.4. Inspecting the Filter Chain When Investigating

You can enable test logging:

~~~properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
~~~

Logs help identify which chain and related filters are applied to a request; exact log content varies by version. With multiple chains, remember to distinguish `http.securityMatcher(...)` (scope of the chain) from `authorizeHttpRequests().requestMatchers(...)` (authorization rules inside the selected chain).

## 9. Limitations of This Integration and Reactive Scope

`springSecurity()` is for **Servlet MVC Test**. It lets you test security filters and Spring MVC logic within a single process; it **does not run TLS handshakes, TCP sockets, reverse proxies, or a servlet container listening on real HTTP**. When the goal is testing real infrastructure behavior, add `@SpringBootTest(webEnvironment = RANDOM_PORT)` and a client sending requests over HTTP.

For **Reactive/WebFlux** applications, the types and APIs differ:

| Servlet | Reactive |
| --- | --- |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `FilterChainProxy` | `WebFilterChainProxy` |
| `MockMvc` | `WebTestClient` |
| `SecurityMockMvcConfigurers.springSecurity()` | `SecurityMockServerConfigurers.springSecurity()` |
| `with(user(...))`, `with(jwt())` | `mutateWith(mockUser())`, `mutateWith(mockJwt())` |

With WebFlux, bind `WebTestClient` to the reactive application context and apply the reactive security configurer. Do not use Servlet's `SecurityMockMvcConfigurers.springSecurity()` with `WebTestClient`. Helpers like `mockJwt()` or `jwt()` mock authentication to test authorization; they do not inherently verify the signature or validity of a real JWT.

## 10. Practice Exercises

**Exercise 1 — Detecting a missing filter.** Remove `.apply(springSecurity())` from `ArticleSecurityMockMvcTest`. Run the GET/POST cases and record the changes: which unauthorized access cases are no longer blocked? Restore the configuration after observing.

**Exercise 2 — Two identities in one test.** Using `with(user(...))`, call `GET /api/me` twice with `alice` and `bob`, comparing their respective response bodies. Then use `@WithMockUser` on another method and compare the scope of application.

**Exercise 3 — Distinguishing 403 from role vs. CSRF.** Write a POST request with `ROLE_VIEWER` plus valid CSRF, a `ROLE_EDITOR` request missing CSRF, and a `ROLE_EDITOR` request with valid CSRF. Explain why the first two can both return 403 yet have different blocking mechanisms.

**Exercise 4 — Comparing Boot and manual builder.** Run the same cases from section 4 using `@AutoConfigureMockMvc` and using `webAppContextSetup(context).apply(springSecurity())`. Verify identical results when both instances are properly integrated.

**Exercise 5 — Testing security context and multiple chains.** Add a dedicated `SecurityFilterChain` for `/admin/**`, apply `@Order`, and test a URL matching this chain. Observe what happens if an overly broad chain is placed before the dedicated chain.

## 11. Key Takeaways

**`SecurityMockMvcConfigurers.springSecurity()` connects Spring Security infrastructure to a MockMvc built from `WebApplicationContext`.** It brings the context's security filter into the pipeline and prepares `TestSecurityContextHolder` integration for test cases with mocked authentication.

For a security test to be valuable, verify simultaneously that **the configuration bean is loaded, the filter actually runs on the MockMvc instance in use, and both allowed and denied cases are checked**. `@WithMockUser` or `with(jwt())` is great for authorization testing, yet does not replace testing real credentials/token authentication and does not prove HTTP transport outside the JVM is protected.
