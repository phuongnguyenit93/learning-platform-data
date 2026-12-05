# @WebMvcTest and the Security Beans Required in the Slice

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on **Spring MVC slice tests** with `@WebMvcTest`: how to select the controller under test, bring Spring Security configuration into the test context, and supply dependent beans so tests accurately reflect expected behavior.

After this lesson, you will be able to:

1. Explain that `@WebMvcTest` loads a web slice rather than the entire application context.
2. Identify why a custom `SecurityFilterChain` may be absent if its configuration is not imported.
3. Bring `SecurityConfiguration` and related security beans into the slice using `@Import`.
4. Provide mocks for services, repositories, or authentication dependencies needed by controllers or security configs.
5. Write test cases for anonymous, authorized, unauthorized, and CSRF scenarios using `MockMvc`.
6. Distinguish testing authorization with mocked identities from testing real authentication.

## 1. @WebMvcTest Is a Slice of the Application

`@WebMvcTest` creates a **Spring MVC test slice**. Instead of instantiating all application services, repositories, schedulers, and infrastructure components, it focuses on web-facing components: selected controllers, MVC infrastructure, message converters, formatters, validation, and related web components.

Example:

~~~java
@WebMvcTest(ArticleController.class)
class ArticleControllerTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

The test class above instructs Spring Boot to create a web context for `ArticleController` and provide `MockMvc`. It does not mean every `@Configuration` bean, service, or security component in the production application is loaded.

Types of components that typically appear in the slice:

- `@Controller` and `@RestController` classes specified or selected according to slice rules.
- `@ControllerAdvice` and `@RestControllerAdvice` for MVC exception handling.
- Conversion/serialization components, `Converter`, `GenericConverter`, `Filter`, `HandlerInterceptor`, `WebMvcConfigurer`, and `HandlerMethodArgumentResolver` relevant to the web layer.
- MVC infrastructure and auto-configurations selected by `@WebMvcTest`.

`@Service`, `@Repository`, or general application configurations are usually not automatically included in the slice. If a controller depends on a service, the test must supply the appropriate dependency, typically as a mock bean.

~~~mermaid
flowchart TB
    A["@WebMvcTest(ArticleController.class)"] --> B["Web MVC test slice"]
    B --> C["Selected controller"]
    B --> D["MVC infrastructure<br/>JSON / validation / binding"]
    B --> E["Selected web components"]
    B --> F["Security auto-configuration<br/>if enabled"]
    G["@Import(SecurityConfiguration.class)"] --> H["Custom SecurityFilterChain<br/>and imported config"]
    I["@MockitoBean / @MockBean"] --> J["Mock service or dependency"]
    C --> K["MockMvc"]
    D --> K
    E --> K
    F --> K
    H --> K
    J --> C
~~~

**Slice scope is a test design decision.** A slice test runs fast and isolates well, yet only proves behavior for the beans actually present in the context. When a bean is missing or replaced by a mock, the results do not automatically represent the entire production application.

## 2. Why Must Security Configuration Be Imported?

Spring Security in a Servlet application is typically configured via one or more `SecurityFilterChain` beans. For example:

~~~java
@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

`@WebMvcTest` does not scan and load every application configuration like `@SpringBootTest`. A `@Configuration` class defining a custom chain may sit outside the set of components selected by the slice. If that configuration is not imported, the test may run with Spring Boot's default security auto-configuration or a different test configuration.

Therefore, if the goal is to test the URL policy in `SecurityConfiguration`, bring it into the context:

~~~java
@WebMvcTest(ArticleController.class)
@Import(SecurityConfiguration.class)
class ArticleControllerSecurityTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

`@Import` brings the specified configuration into the slice. When `SecurityConfiguration` declares a `SecurityFilterChain`, this bean can be used to build the context's filter infrastructure. `@WebMvcTest` in Spring Boot also includes MockMvc integration and related auto-configurations; if Spring Security is on the classpath, security configuration can participate in the slice. However, **you should not rely on the default configuration to represent the application's custom chain**.

### Default Security Auto-Configuration Differs from a Custom Chain

When no custom chain configuration is present, Spring Boot can generate default web security if auto-configuration conditions match. That often causes endpoints to require authentication even when you have not imported your own configuration. Consequently, a test receiving 401 **does not prove** your production custom matchers, roles, or authentication entry point were loaded.

Distinguish clearly:

| Test context state | What can be concluded |
| --- | --- |
| Boot's default security config present | Requests may be protected by default; custom policy is not yet proven |
| Custom `SecurityConfiguration` imported | Rules defined by that configuration can be tested, provided required dependencies are also present |
| No security filter present | Requests may pass straight to the controller; 200/201 results do not prove authorization |
| Wrong test configuration imported | Test only proves the policy in the loaded test configuration |

To verify, inspect the chain bean in the context and write discriminating request cases: public URL, private URL, user lacking the role, and user with the role.

## 3. Complete Example: Importing SecurityFilterChain into @WebMvcTest

We build an API with three behaviors: public read, admin-area read, and article creation restricted to `EDITOR`. CSRF is kept enabled by default to illustrate `POST` testing.

### 3.1. Controller

File `src/main/java/example/ArticleController.java`:

~~~java
package example;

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

    @GetMapping("/api/admin")
    public String adminInfo() {
        return "admin";
    }

    @PostMapping("/api/articles")
    public ResponseEntity<Void> createArticle() {
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }
}
~~~

### 3.2. Security Configuration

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

The `applicationSecurity` bean is the configuration the test wants to verify. It allows public GETs, requires role `ADMIN` on GET admin, and requires role `EDITOR` on POST articles. HTTP Basic is enabled so anonymous requests produce an easily observable 401. CSRF is not disabled.

### 3.3. Slice Test Class

File `src/test/java/example/ArticleControllerSecurityTest.java`:

~~~java
package example;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(ArticleController.class)
@Import(SecurityConfiguration.class)
class ArticleControllerSecurityTest {
    @Autowired
    MockMvc mockMvc;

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
            .andExpect(status().isOk());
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

`@WebMvcTest(ArticleController.class)` creates a slice focused on the controller. `@Import(SecurityConfiguration.class)` brings the custom chain into the slice. `@WithMockUser` creates a mocked authentication to test authorization; `with(csrf())` supplies a CSRF token for a valid POST request.

Expected results in this configuration:

| Test case | Result | Reason |
| --- | --- | --- |
| GET public, anonymous | 200 | `permitAll()` |
| GET admin, anonymous | 401 | HTTP Basic entry point |
| GET admin, VIEWER | 403 | Missing `ROLE_ADMIN` |
| GET admin, ADMIN | 200 | Sufficient role |
| POST articles, EDITOR + CSRF | 201 | Sufficient role and valid CSRF |
| POST articles, EDITOR, missing CSRF | 403 | Rejected by `CsrfFilter` |

If the application uses form login or a custom entry point, the anonymous case may return 302 or another status per contract. Assert against the actual configuration.

## 4. Which Beans Need to Be Brought into the Slice?

Not every test needs to import the same set of beans. Start from **the request path** and **the dependencies referenced in the configuration**.

| Bean / component | When needed in `@WebMvcTest`? | How to include |
| --- | --- | --- |
| Custom `SecurityFilterChain` | When testing the application's URL/CSRF/header policies | `@Import(SecurityConfiguration.class)` |
| `@EnableMethodSecurity` configuration | When testing `@PreAuthorize` / method security | Import the configuration class enabling method security |
| `UserDetailsService` | When the chain or authentication provider needs real user lookup in the test | Import an appropriate implementation or replace with a mock if the goal allows |
| `AuthenticationProvider` | When testing a custom authentication mechanism | Import the provider and its dependencies |
| `PasswordEncoder` | When the authentication provider needs to compare passwords | Import the appropriate encoder bean; match the application's configuration |
| `JwtDecoder` | When testing a resource server with real bearer tokens | Import the resource server config and supply a suitable test decoder |
| OAuth2 client / authorized client services | When testing OAuth2 client behavior related to MVC | Import config and provide the required services/client registrations |
| Controller services | When the controller calls business logic | Mock bean or import the service if real logic is needed in the test |
| Custom `@ControllerAdvice` | When verifying global error formatting | May be discovered by the slice; otherwise use `@Import` |
| Custom filter/interceptor | When it is part of the path under test | Ensure slice discovery or import/register explicitly |

### 4.1. Importing Only Necessary Configuration

For example, a security configuration takes a helper bean:

~~~java
@Configuration
class SecurityConfiguration {
    @Bean
    SecurityFilterChain applicationSecurity(
            HttpSecurity http,
            ApiAuthenticationProvider provider) throws Exception {
        return http
            .authenticationProvider(provider)
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

If you import this class into `@WebMvcTest`, Spring must be able to resolve `ApiAuthenticationProvider`. You can import the provider and its required dependencies, or replace dependencies with mock beans if the test only aims to check authorization rules and not the authentication provider.

With Spring Framework 6.2+, you can use `@MockitoBean`; older Spring Boot versions commonly use `@MockBean`. Example (pick the annotation matching your project version):

~~~java
@WebMvcTest(ArticleController.class)
@Import(SecurityConfiguration.class)
class ArticleControllerSliceTest {
    @MockitoBean
    ArticleService articleService;
}
~~~

`@MockitoBean` replaces the matching bean in the test context with a mock. If your project does not yet support this annotation, use `@MockBean` from Spring Boot Test for your version. Do not declare both for the same dependency.

### 4.2. What Can Importing Security Configuration Pull In?

A configuration class may reference other beans via its constructor or `@Bean` method parameters. When imported, Spring must instantiate the required dependencies. For example:

~~~java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        JwtDecoder jwtDecoder) throws Exception {
    return http
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(jwt -> jwt.decoder(jwtDecoder))
        )
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .build();
}
~~~

In a slice, `JwtDecoder` may be absent if the resource server config or decoder bean is not auto-loaded. If the test only checks authorization with a mocked JWT, you can supply a minimal mock/test decoder bean to build the filter chain, then use `with(jwt())` on requests. If the goal is verifying that the decoder validates real tokens, you must provide a real/suitable test decoder and send a bearer token through the filter; do not use `with(jwt())` for that case.

## 5. Default Configuration and the "Test Still Returns 401" Pitfall

A slice with Spring Security on the classpath can be protected by Spring Boot's **default security auto-configuration**. Thus, the following test:

~~~java
@WebMvcTest(ArticleController.class)
class ArticleControllerTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousIsRejected() throws Exception {
        mockMvc.perform(get("/api/admin"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

can return 401 even though the application's custom `SecurityConfiguration` **has not been imported**. That result only shows that whatever configuration is currently in the slice blocked the request; it does not prove `hasRole("ADMIN")` or custom matchers were applied.

Write policy-discriminating tests:

- A URL permitted to anonymous users must return 200.
- An ADMIN-only URL must reject anonymous users.
- An authenticated VIEWER must be denied on the ADMIN route.
- ADMIN must be allowed.
- A POST with valid CSRF and one missing the token must yield two different outcomes.

Such a suite catches tests accidentally using the default chain or missing a custom chain much better than a standalone 401 assertion.

### Do Not Disable Filters to Make Tests Pass

`@AutoConfigureMockMvc(addFilters = false)` turns off filter registration on the Boot-created MockMvc. This setting can be handy for an MVC test unconcerned with filters, yet is **inappropriate for verifying Spring Security**. When filters are disabled, 401/403 and CSRF cases may not reflect application behavior.

If tests must traverse custom filters, keep filter registration enabled by default and supply the right beans in the context.

## 6. Testing Method Security in an MVC Slice

`@PreAuthorize` is method security, distinct from URL-based authorization in `SecurityFilterChain`. To test annotations on a service or controller, you must ensure method security is enabled and the invoked object is a bean wrapped with a security proxy.

Example configuration:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

If the controller calls a service annotated with `@PreAuthorize`, the slice must have the service bean (or an appropriate substitute) and the configuration enabling method security:

~~~java
@Service
class ReportService {
    @PreAuthorize("hasAuthority('REPORT_READ')")
    String report() {
        return "report";
    }
}
~~~

When a test merely mocks `ReportService`, calls go directly to the mock and therefore do not test method security inside the service. If the goal is verifying the annotation on the service, bring the real service and its required dependencies into the test context, enable method security, and invoke it through the Spring-managed proxy bean. If the goal is solely testing HTTP authorization at the URL layer, there is no need to pull the entire real service into the slice.

## 7. JWT, OAuth2, and Authentication in a Slice

Choose beans by test type:

| Goal | Beans/config needed | How to craft the request |
| --- | --- | --- |
| Test roles/scopes after authentication | Custom `SecurityFilterChain`; corresponding resource server config | `with(jwt())` or mocked authentication |
| Test JWT decoder/validator | Resource server config and real or suitable test `JwtDecoder` | `Authorization: Bearer ...` header with a test token |
| Test OAuth2 login principal/roles | Security config and login components within test scope | `with(oauth2Login())` |
| Test OIDC principal/claims | Appropriate OIDC/security config | `with(oidcLogin())` |
| Test authorization code redirect/callback | Client registration, authorized client services, and required endpoint/callback config | Flow-based redirect/callback test or integration test |

Spring Security Test's `with(jwt())`, `oauth2Login()`, and `oidcLogin()` create mocked authentications/principals. They are useful for checking access permissions and authority mapping, yet do not automatically verify JWT signatures, issuers, audiences, token expiration, or authorization code exchanges with an Identity Provider.

With `@WebMvcTest`, import only the OAuth2/JWT configuration needed for the question under test. If you want to test the full login flow with an external provider or cookies/sessions across multiple requests, consider `@SpringBootTest` or a dedicated integration test instead of stuffing the whole system into an MVC slice.

## 8. Common Errors and How to Diagnose Them

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Anonymous GET admin returns 200 | Filters not registered, matcher does not match, or controller is tested with another config | Check chain, filters, matchers, and denied cases |
| Anonymous GET admin returns 401, yet VIEWER also gets 401 | Identity not set, or test uses default chain lacking expected role rules | Import custom config and check `@WithMockUser` |
| ADMIN still receives 403 | Authority/prefix mismatch, different chain selected, or CSRF on POST | Check `hasRole`/`hasAuthority`, `@Order`, CSRF |
| Context fails to start due to missing service/provider | Slice does not load application beans | Mock or import the proper dependency |
| `JwtDecoder` not found | Resource server config references a bean outside the slice | Provide a decoder matching the test goal |
| Controller returns 500 when calling service | Service absent from slice or mock unconfigured | Use `@MockitoBean`/`@MockBean` and stub behavior |
| `@PreAuthorize` does not block | Method security not enabled, service mocked, or call bypasses proxy | Import config, use real proxied bean |
| 401/403 tests vanish after disabling filters | `addFilters = false` skips security filters | Re-enable filters in security tests |
| Single test passes but full suite fails | Shared state, custom context, or improper mock reset | Clean state, configure mocks explicitly, remove order dependence |

Debugging checklist:

1. Is `@WebMvcTest` selecting the right controller?
2. Has the custom `SecurityConfiguration` been `@Import`ed?
3. Are all dependencies referenced by `SecurityFilterChain` present in the context?
4. Does MockMvc register filters? Was `addFilters = false` accidentally used?
5. Does the request match the right `SecurityFilterChain` and authorization rule?
6. Does the mock identity have the right authorities, and do POST requests include a CSRF token when required?
7. Is the test accidentally mocking the very service whose method security you intend to verify?

## 9. Choosing Between @WebMvcTest and @SpringBootTest

| Criterion | `@WebMvcTest` | `@SpringBootTest` + `@AutoConfigureMockMvc` |
| --- | --- | --- |
| Scope | MVC slice, only selected/imported beans | Broader application context per test config |
| Speed | Usually faster | Usually slower |
| Controller dependencies | Usually mocked | Can use real beans or mocks |
| Custom SecurityFilterChain | Usually must be imported explicitly if not loaded by the slice | Usually loaded alongside application config |
| Goal | Controller, MVC mappings, responses, and targeted security policy | Integration of many beans/configs across the application |
| Limitation | Does not prove full production wiring | Still MockMvc; does not test TCP/TLS/real server |

If the goal is solely testing specific endpoints and authorization rules, `@WebMvcTest` is a compact choice. If you need to verify multiple interacting configurations or a real authentication provider, `@SpringBootTest` may fit better. When a real HTTP server is needed, use `webEnvironment = RANDOM_PORT` and a real client.

### Note for Reactive/WebFlux

`@WebMvcTest` and `MockMvc` are for Servlet MVC. Reactive applications use `WebTestClient`, `SecurityWebFilterChain`, and reactive security test configurers such as `SecurityMockServerConfigurers.springSecurity()`. Do not apply Servlet filter imports or `@WebMvcTest` to a WebFlux pipeline.

## 10. Practice Exercises

**Exercise 1 — Spotting the default chain.** Create a `@WebMvcTest` without importing custom security config. Observe the anonymous response, then import `SecurityConfiguration` and rewrite the public/admin cases. Explain why the initial 401 did not prove the custom policy was loaded.

**Exercise 2 — Testing permissions.** Use `@WithMockUser` with roles VIEWER, ADMIN, and EDITOR to test the corresponding endpoints. Cover both allowed and denied cases.

**Exercise 3 — Security config dependencies.** Add a `UserDetailsService` or `AuthenticationProvider` to the configuration. Identify which dependencies the slice does not auto-create, then decide whether to import the real ones or replace them with mocks based on the test goal.

**Exercise 4 — JWT.** Use `with(jwt())` to test missing/sufficient scopes. Then write a separate test sending a bearer token through `JwtDecoder` and explain the difference between the two tests.

**Exercise 5 — Method security.** Add `@PreAuthorize` on a service. Run tests when the service is a mock and when it is a real proxied bean; observe which case actually checks the annotation.

## 11. Key Takeaways

**`@WebMvcTest` creates an MVC slice, so custom security configs and non-web-layer dependencies must be brought in deliberately.** Use `@Import(SecurityConfiguration.class)` to test custom chains; use mock beans for services or providers when the goal does not require running real implementations; and import method security config when testing `@PreAuthorize`.

An MVC slice test only proves the behavior of **the beans and filters present in that slice**. Test public URLs, anonymous requests, insufficient-role users, authorized users, and CSRF. When you need to verify authentication providers, JWT decoders, sessions, or full application wiring, expand the test scope accordingly.
