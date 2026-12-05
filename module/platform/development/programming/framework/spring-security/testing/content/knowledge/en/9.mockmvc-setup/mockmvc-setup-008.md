# @Import Test Configuration Without Replacing the Policy Under Verification

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on **Spring MVC slice tests** with `@WebMvcTest`: supplementing the configuration needed by the test context while preserving the security policy the test intends to verify.

After this lesson, you will be able to:

1. Distinguish the application's security configuration from test-only support configuration.
2. Use `@Import` to bring a custom `SecurityFilterChain` and `@TestConfiguration` into an MVC slice.
3. Supply mocks for controller dependencies without creating a different security policy.
4. Recognize when a test chain can shadow or alter the policy under test.
5. Write public, anonymous, insufficient-role, authorized-role, and CSRF cases to verify the real configuration.

## 1. Purpose of @Import in an MVC Slice

`@WebMvcTest` creates a test context focused on Spring MVC. It selects the controller and required web infrastructure, yet does not load the entire application configuration like `@SpringBootTest`. Therefore, a custom `SecurityFilterChain` configuration may not appear in the slice unless the test brings it in.

`@Import` lets you explicitly declare configurations or beans to include:

~~~java
@WebMvcTest(ArticleController.class)
@Import(SecurityConfiguration.class)
class ArticleControllerSecurityTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

In the example, `SecurityConfiguration` is the configuration under verification. `@Import` brings that exact configuration into the slice so Spring constructs security filters according to the declared policy.

When the controller needs services, repositories, or clients absent from the slice, the test can supply separate support beans. A clean way to organize this is importing **both the security configuration under test and a test fixture configuration**:

~~~java
@WebMvcTest(ArticleController.class)
@Import({
    SecurityConfiguration.class,
    ArticleMvcTestSupport.class
})
class ArticleControllerSecurityTest {
    // ...
}
~~~

The two configurations carry two distinct responsibilities:

| Configuration | Responsibility | Does it change the security policy? |
| --- | --- | --- |
| Application's `SecurityConfiguration` | Defines URL matchers, roles, authentication, CSRF, and filter chain | This is the policy under test |
| `ArticleMvcTestSupport` | Provides mock services, fixtures, or helper beans for the MVC slice | No, if it only supplies supporting dependencies |

The rule is **import the real security configuration you want to test, then add only the missing dependencies**. Do not create a different security policy just to make tests easier to run.

## 2. Bean Graph of the Test Context

~~~mermaid
flowchart TB
    A["@WebMvcTest(ArticleController.class)"] --> B["MVC slice context"]
    B --> C["ArticleController"]
    B --> D["MockMvc + MVC infrastructure"]
    E["@Import(SecurityConfiguration.class)"] --> F["Production SecurityFilterChain"]
    G["@Import(ArticleMvcTestSupport.class)"] --> H["Test fixture / mock dependencies"]
    F --> I["Security filters"]
    H --> C
    C --> J["Request / response"]
    I --> J
    D --> J
~~~

A slice can include the real controller, real `SecurityFilterChain` configuration, method security configuration if needed, mocks for out-of-scope services/clients, plus custom converters/advice/filters used by the request.

You do not need to bring every production bean into a slice. However, every bean referenced by imported configurations must be resolvable when the context initializes. For example, if `SecurityConfiguration` takes a `JwtDecoder` via a `@Bean` parameter, the test must provide a suitable decoder, even when requests use mocked JWTs to test authorization.

## 3. Example: Importing Real Policy and Separate Test Fixtures

The example uses Spring Boot 3.x, Spring Security 6.x, Java 17+, and JUnit Jupiter. The policy requires role `ADMIN` to read the admin page, role `EDITOR` to create articles, and permits access to the public endpoint. CSRF is kept at its default.

### 3.1. Controller and Service

File `src/main/java/example/ArticleService.java`:

~~~java
package example;

public interface ArticleService {
    String findById(String id);
    void create();
}
~~~

File `src/main/java/example/ArticleController.java`:

~~~java
package example;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ArticleController {
    private final ArticleService articleService;

    public ArticleController(ArticleService articleService) {
        this.articleService = articleService;
    }

    @GetMapping("/api/public")
    public String publicInfo() {
        return "public";
    }

    @GetMapping("/api/admin")
    public String adminInfo() {
        return "admin";
    }

    @GetMapping("/api/articles/{id}")
    public String article(@PathVariable String id) {
        return articleService.findById(id);
    }

    @PostMapping("/api/articles")
    public ResponseEntity<Void> createArticle() {
        articleService.create();
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }
}
~~~

### 3.2. Application Security Policy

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
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/admin").hasRole("ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/articles").hasRole("EDITOR")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

This is the policy under test. The test will import this class and will not declare a substitute `SecurityFilterChain`.

### 3.3. Test-Only Configuration

File `src/test/java/example/ArticleMvcTestSupport.java`:

~~~java
package example;

import static org.mockito.Mockito.mock;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
class ArticleMvcTestSupport {
    @Bean
    ArticleService articleService() {
        return mock(ArticleService.class);
    }
}
~~~

`ArticleMvcTestSupport` only supplies a mock `ArticleService` so the controller can be instantiated in the slice. It does not define a `SecurityFilterChain`, does not disable CSRF, and does not alter authorization rules. Because the service implementation is outside the MVC slice, the test verifies routing and security without requiring a real database or business service.

If you want to stub or verify the mock, the test can inject `ArticleService` and use Mockito:

~~~java
when(articleService.findById("42")).thenReturn("Spring Security");
verify(articleService).create();
~~~

The statements above require static imports for `when` and `verify` from `org.mockito.Mockito`.

### 3.4. Test Importing Both Configurations

File `src/test/java/example/ArticleControllerSecurityTest.java`:

~~~java
package example;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(ArticleController.class)
@Import({
    SecurityConfiguration.class,
    ArticleMvcTestSupport.class
})
class ArticleControllerSecurityTest {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    ArticleService articleService;

    @BeforeEach
    void setUp() {
        when(articleService.findById("42")).thenReturn("Spring Security");
    }

    @Test
    void anonymousCanReadPublicEndpoint() throws Exception {
        mockMvc.perform(get("/api/public"))
            .andExpect(status().isOk());
    }

    @Test
    void anonymousCannotReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void viewerCannotReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isOk())
            .andExpect(content().string("admin"));
    }

    @Test
    @WithMockUser(roles = "USER")
    void authenticatedUserCanReadArticle() throws Exception {
        mockMvc.perform(get("/api/articles/42"))
            .andExpect(status().isOk())
            .andExpect(content().string("Spring Security"));
    }

    @Test
    @WithMockUser(roles = "EDITOR")
    void editorCanCreateArticleWithCsrf() throws Exception {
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

This test uses the real controller, the real security policy, and the mock service. `@WithMockUser` creates a mocked identity to check authorization; `with(csrf())` provides a valid token for the POST request. Denied cases confirm that the filter chain is enforcing the imported policy.

### 3.5. Expected Results

| Request | Identity | Result |
| --- | --- | --- |
| `GET /api/public` | Anonymous | 200 |
| `GET /api/admin` | Anonymous | 401 with HTTP Basic |
| `GET /api/admin` | VIEWER | 403 |
| `GET /api/admin` | ADMIN | 200 |
| `GET /api/articles/42` | USER | 200, mock service returns data |
| `POST /api/articles` | EDITOR + valid CSRF | 201 |
| `POST /api/articles` | EDITOR, missing CSRF | 403 |

401/403 may differ if the application uses form login or a custom entry point. The table above describes results for the HTTP Basic configuration in the example.

## 4. What Not to Import into Tests

### 4.1. Do Not Create a Second SecurityFilterChain Just for Tests

An easy way to defeat the test's purpose is writing a test configuration:

~~~java
@TestConfiguration
class UnsafeTestSecurityConfiguration {
    @Bean
    SecurityFilterChain testChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
            .csrf(csrf -> csrf.disable())
            .build();
    }
}
~~~

If this configuration is imported instead of the production policy, tests may pass green because every request is permitted. Yet they no longer check the authorization or CSRF the application actually uses.

When multiple `SecurityFilterChain` beans exist, `FilterChainProxy` selects **the first chain matching the request** in order. A test chain with a broad matcher can sit ahead and shadow the chain under test. `@Primary` is not the ordering mechanism for chains in `FilterChainProxy`; look at `@Order` and `securityMatcher(...)`.

Only declare a separate chain in a test when the actual goal is testing a test-specific policy. Even then, clearly state which policy the test verifies and do not use its results to conclude the production policy is verified.

### 4.2. Do Not Disable Filters to Dodge Context Errors

`@AutoConfigureMockMvc(addFilters = false)` or builder configurations without Spring Security integration can let requests go straight to the controller. If the test is meant to check HTTP security, do not use this approach to dodge bean errors or make assertions turn green.

If the context lacks a service, provider, or decoder, add the right required dependency or mock out-of-scope dependencies. Do not drop `SecurityFilterChain` just to make the slice start cleanly.

### 4.3. Do Not Mock the Policy Under Verification

If `SecurityFilterChain` is replaced by a mock, the test cannot verify real matchers, filters, CSRF, or authorization rules. Mock collaborators sitting behind the policy (services, clients, repositories, or providers when authentication is not the target), while the chain under verification must remain the real configuration.

## 5. @Import, @TestConfiguration, and @MockitoBean

These three mechanisms work together, yet serve different purposes:

| Mechanism | Role | Use when |
| --- | --- | --- |
| `@Import(SecurityConfiguration.class)` | Brings a specific security configuration into the slice | Verifying the real policy |
| `@Import(TestSupportConfiguration.class)` | Adds test-only beans | Fixtures, converters, or helper dependencies are needed |
| `@MockitoBean` | Replaces a bean in the context with a Mockito mock | Isolating a collaborator already registered in the context |
| `@MockBean` | Spring Boot's mock bean mechanism in older versions | Project is not yet using Spring Framework 6.2+ |

Example using `@MockitoBean` instead of a test configuration providing the service:

~~~java
@WebMvcTest(ArticleController.class)
@Import(SecurityConfiguration.class)
class ArticleControllerSecurityTest {
    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    ArticleService articleService;
}
~~~

`@MockitoBean` belongs to `org.springframework.test.context.bean.override.mockito.MockitoBean` and is available in Spring Framework 6.2+. For older Spring Boot projects, `@MockBean` is the corresponding choice (deprecated in some newer Boot versions). Do not simultaneously use both `@MockitoBean` and a `@TestConfiguration` declaring a bean of the same type for the same purpose.

**Note when replacing beans:** if the security configuration receives `UserDetailsService`, `AuthenticationProvider`, `JwtDecoder`, or other dependencies via `@Bean` method parameters, Spring needs corresponding beans to build the chain. `@MockitoBean` can supply a dependency when the test does not check its implementation. If the test needs to verify real authentication, use an appropriate implementation and test data rather than a mock.

## 6. When SecurityConfiguration Has Multiple Dependencies

Suppose the application's chain enables a JWT resource server:

~~~java
@Bean
SecurityFilterChain apiChain(HttpSecurity http, JwtDecoder jwtDecoder)
        throws Exception {
    return http
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(jwt -> jwt.decoder(jwtDecoder))
        )
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/reports").hasAuthority("SCOPE_reports.read")
            .anyRequest().authenticated()
        )
        .build();
}
~~~

If this configuration class is imported, the slice requires a `JwtDecoder`. When only checking authorization with a mocked JWT, you can supply a mock decoder to build the chain and then use `with(jwt())` on requests. The `jwt()` post-processor creates a mocked authentication without invoking the decoder to verify signatures.

If the goal is testing real tokens, provide a suitable test decoder and send an `Authorization: Bearer ...` header through the filter chain. Do not use a mock decoder or `with(jwt())` to conclude that signatures, issuers, audiences, or token expirations are verified.

Similarly, if authentication configuration uses `UserDetailsService` and `PasswordEncoder`, identify what the test is checking:

- **Authorization:** `@WithMockUser` can be used; no user lookup or password check is needed.
- **Authentication:** the appropriate provider and dependencies are needed; submit credentials through the real filter and verify the authentication outcome.

## 7. Method Security and Supporting Configurations

URL authorization in `SecurityFilterChain` and method security are two distinct layers. If a test needs to verify `@PreAuthorize`, import the configuration with `@EnableMethodSecurity` and invoke the real Spring-proxied bean:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

If the service is mocked with `@MockitoBean`, the method body and security interceptor on the real implementation do not run. In that case the test can still check URL rules, yet does not prove service-level method security.

Other supporting configurations that can be imported when within test scope:

- `@ControllerAdvice` or `@RestControllerAdvice` to verify error formatting.
- CORS configuration when testing `OPTIONS` preflight requests.
- Custom servlet filters if those filters are part of the request path.
- Custom converters, formatters, or argument resolvers if binding depends on them.
- Custom authentication entry points or access denied handlers if the chain references those beans.

Import only what the test needs. An overly broad slice loses speed and isolation benefits; an overly narrow slice can omit policies or dependencies that need verification.

## 8. Diagnosing Unexpected Results

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Public endpoint returns 401 | Custom chain not imported; default security is active | Import the real policy and check matchers |
| Admin endpoint returns 200 to anonymous | Filters not registered or request matches no chain | Check filters, `securityMatcher`, and denied cases |
| ADMIN still receives 403 | Wrong authority/prefix or another chain selected | Check `hasRole`, `hasAuthority`, `@Order` |
| Context fails to start | Missing dependency of imported configuration | Add test beans or mock the right collaborators |
| POST returns 403 | Missing CSRF token or insufficient permissions | Separate POST with CSRF and missing-token cases |
| Green results for every role | Test `permitAll()` chain shadowed the real policy | Remove the test chain and import the production config |
| Method security does not deny | `@EnableMethodSecurity` not enabled, or service mocked | Use real proxied bean and import method security config |
| Bean override conflict | Test and app configs declare a non-overridable bean | Use `@MockitoBean` intentionally or supply only missing beans |

Checklist:

1. Is the test importing the exact `SecurityConfiguration` under verification?
2. Does any test configuration define an extra `SecurityFilterChain`?
3. If multiple chains exist, do ordering and matchers cause another chain to be picked first?
4. Are dependencies referenced by the chain present in the slice?
5. Does MockMvc actually register security filters?
6. Are there anonymous, insufficient-role, authorized-role, and CSRF cases?
7. Did the test accidentally mock the provider/decoder when the goal is authentication?

When needed, enable `org.springframework.security.web.FilterChainProxy` logging at `DEBUG` or `TRACE` to observe which chain gets chosen for requests. Logs aid diagnosis; response assertions and denied test cases remain the primary behavioral evidence.

## 9. Distinguishing @WebMvcTest from @SpringBootTest

| Criterion | `@WebMvcTest` | `@SpringBootTest` + `@AutoConfigureMockMvc` |
| --- | --- | --- |
| Context | MVC slice, requires importing out-of-slice configs | Broader application context |
| Speed | Usually faster | Usually slower |
| Controller dependencies | Usually mocked or selectively imported | Can use real beans |
| Custom security policy | Should be imported explicitly so it is clear which chain is tested | Usually loaded with application configuration |
| Goal | Controller, mappings, responses, and targeted policy | Integration of multiple beans/configs |
| Real HTTP server? | No | No with `WebEnvironment.MOCK`; yes with `RANDOM_PORT` |

`@WebMvcTest` fits when the question focuses on one controller and a clearly importable policy. `@SpringBootTest` fits better when you need to verify multiple configurations or authentication dependencies inside the application context. When TLS, proxies, or a servlet container are needed, use `RANDOM_PORT` and a real HTTP client.

**For Reactive/WebFlux**, use `WebTestClient`, `SecurityWebFilterChain`, and `SecurityMockServerConfigurers.springSecurity()`. `@WebMvcTest` and servlet `SecurityFilterChain` in this lesson apply only to Spring MVC.

## 10. Practice Exercises

**Exercise 1 — Import the right policy.** Create a `@WebMvcTest` without importing the custom chain; observe responses for public and admin endpoints. Then import `SecurityConfiguration` and rewrite the 200/401/403 cases.

**Exercise 2 — Add fixtures.** Create a `@TestConfiguration` providing only a mock `ArticleService`. Import it alongside `SecurityConfiguration` and explain why mocking the service does not alter role rules.

**Exercise 3 — Detect a shadowing chain.** Create a test config with a `SecurityFilterChain` using `permitAll()`. Observe why the test no longer verifies the production policy; inspect chain ordering when multiple beans exist.

**Exercise 4 — Authentication dependencies.** Add `AuthenticationProvider`, `UserDetailsService`, `PasswordEncoder`, or `JwtDecoder` to the security configuration. Decide which beans must be real and which can be mocked based on authorization vs. authentication goals.

**Exercise 5 — Method security.** Import `@EnableMethodSecurity` configuration, use a real proxied service, and check `@PreAuthorize`. Compare with a test using a mocked service.

## 11. Key Takeaways

**`@Import` should supply the exact configurations and missing beans for an MVC slice.** Import the real `SecurityConfiguration` to test the application's policy, and use `@TestConfiguration`, `@MockitoBean`, or `@MockBean` to provide test-supporting dependencies.

Avoid creating an overly broad test `SecurityFilterChain` or disabling filters to make tests turn green, as doing so may stop verifying the policy meant to protect the application. Test both allowed and denied requests, and clearly distinguish mocked authorization from real authentication.
