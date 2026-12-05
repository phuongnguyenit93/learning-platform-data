# SecurityMockMvcResultMatchers and Security Results After a Request

## 1. Why Assert Security Results?

In Spring Security testing, receiving HTTP `200 OK`, `401 Unauthorized`, or `403 Forbidden` only tells you the **HTTP communication result**. A security test case also needs to answer: does that request have an authenticated user, what is the username, which authorities were attached to the `Authentication`, and did the application enforce the expected access policy?

This is part of the **SPRING_SECURITY_TESTING** testing technique: verifying authentication, authorization, and HTTP protection mechanisms on a Servlet application using `MockMvc` and `spring-security-test`. The checks in this guide can be combined with `@WithMockUser`, `user()`, `httpBasic()`, `formLogin()`, `jwt()`, `oauth2Login()`, or `oidcLogin()`. In Reactive applications, use `WebTestClient` and its corresponding test utilities; `SecurityMockMvcResultMatchers` is specifically for **Spring MVC/Servlet**.

Suppose a document management system has these rules:

| Scenario | Expected HTTP Status with HTTP Basic Configuration | Authentication State to Verify |
| --- | --- | --- |
| Unauthenticated user calls `/api/me` | `401` | No authenticated user |
| Login with wrong password | `401` | No authenticated user |
| User with role `USER` calls `/api/me` | `200` | Authenticated, matching username/role |
| User with role `USER` calls `/api/admin/report` | `403` | Still an authenticated user, but missing required authority |
| User with role `ADMIN` calls `/api/admin/report` | `200` | Authenticated with role `ADMIN` |
| Logged-in user sends `POST` without a CSRF token when CSRF is enabled | `403` | Request is rejected even though an identity is present |

The status codes in the table depend on the `SecurityFilterChain` configuration. With form login, an unauthenticated request is typically redirected with `302` to the login page; for APIs using Bearer tokens, how error codes are returned also depends on the `AuthenticationEntryPoint` and `AccessDeniedHandler`. You should not assume every application returns the same status codes.

## 2. Where `SecurityMockMvcResultMatchers` Fits

The `org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers` class provides `ResultMatcher` implementations to chain with `MockMvc.andExpect(...)`:

```java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.*;

mockMvc.perform(get("/api/me").with(user("an").roles("USER")))
       .andExpect(status().isOk())
       .andExpect(authenticated().withUsername("an").withRoles("USER"));
```

Here there are **two complementary assertion layers**:

1. `status().isOk()` from `MockMvcResultMatchers` checks the HTTP status.
2. `authenticated().withUsername(...).withRoles(...)` from `SecurityMockMvcResultMatchers` asserts the identity and authorities in the request processing result.

Test flow diagram:

```mermaid
flowchart TD
    A["MockMvc.perform(request)"] --> B["Spring Security FilterChain"]
    B --> C["Handles authentication, CSRF, authorization, and controller"]
    C --> D["MvcResult: response and test security context"]
    D --> E["status(), header(), jsonPath()..."]
    D --> F["authenticated() / unauthenticated()"]
    E --> G["Verify all security requirements"]
    F --> G
```

`SecurityMockMvcResultMatchers` focuses on **authentication evidence attached to the request result**. It does not replace checking status, response body, headers, side effects on data, or authorization conditions. Conversely, checking `authenticated()` alone does not prove the user was allowed to access the resource: a request can return `403` even when an identity has been authenticated.

### Key Matchers

| Matcher | Meaning | Example |
| --- | --- | --- |
| `authenticated()` | There is an authenticated user, not just anonymous authentication | `.andExpect(authenticated())` |
| `unauthenticated()` | There is no authenticated user | `.andExpect(unauthenticated())` |
| `authenticated().withUsername("an")` | Checks the principal's username | `.andExpect(authenticated().withUsername("an"))` |
| `authenticated().withRoles("USER")` | Checks roles using Spring Security's role convention | `.andExpect(authenticated().withRoles("USER"))` |
| `authenticated().withAuthorities("SCOPE_report:read")` | Checks authorities by their full names | `.andExpect(authenticated().withAuthorities("SCOPE_report:read"))` |
| `authenticated().withAuthentication(auth -> ...)` | Performs custom assertions on the `Authentication` object | See section 5 |

`withRoles("ADMIN")` takes the role name **without** the `ROLE_` prefix; Spring Security typically represents this role as the authority `ROLE_ADMIN`. `withAuthorities(...)` takes the full authority name, such as `ROLE_ADMIN` or `SCOPE_report:read`. Do not write `withRoles("ROLE_ADMIN")` out of habit, as that confuses roles with authorities.

## 3. Setting Up the Servlet Test Environment

In a Spring Boot project with `spring-boot-starter-web`, `spring-boot-starter-security`, and `spring-boot-starter-test`, add the security test library if it is not already present:

```xml
<!-- pom.xml: version is managed by the Spring Boot BOM -->
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Gradle:

```groovy
testImplementation 'org.springframework.security:spring-security-test'
```

`MockMvc` must run with the **Spring Security filter chain**. A common setup in Spring Boot is:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ApiSecurityTest {
    @Autowired MockMvc mockMvc;
}
```

When building `MockMvc` manually from a `WebApplicationContext`, apply `springSecurity()`:

```java
mockMvc = MockMvcBuilders.webAppContextSetup(context)
        .apply(springSecurity())
        .build();
```

`springSecurity()` integrates the filter chain along with test context support, which is required for request post-processors such as `user()` and annotations such as `@WithMockUser`. If you use `standaloneSetup(...)` without attaching the filters properly, tests may bypass access control and produce false positives. Prefer a configuration with the real security filter chain for HTTP behavior tests.

## 4. End-to-End Example: Testing Allowed and Denied Requests

To make this concrete, the sample application exposes three endpoints:

```java
@RestController
@RequestMapping("/api")
class SampleApi {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/admin/report")
    String report() {
        return "report-ready";
    }

    @PostMapping("/items")
    ResponseEntity<Void> createItem() {
        return ResponseEntity.status(HttpStatus.CREATED).build();
    }
}
```

The following `SecurityFilterChain` enables HTTP Basic, keeps CSRF enabled by default, and requires the `ADMIN` role for the admin report:

```java
@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/api/admin/**").hasRole("ADMIN")
                    .requestMatchers("/api/**").authenticated()
                    .anyRequest().permitAll()
                )
                .httpBasic(Customizer.withDefaults());
        return http.build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
                User.withUsername("an")
                    .password("{noop}pass")
                    .roles("USER")
                    .build(),
                User.withUsername("quantri")
                    .password("{noop}pass")
                    .roles("ADMIN")
                    .build()
        );
    }
}
```

`{noop}` is used here only to simplify test data; a real application must use an appropriate password encoder. This controller and configuration must lie within the component scan scope of the Spring Boot application under test.

### 4.1. Sample Test Suite

Key static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

The tests below use JUnit Jupiter (`@Test`), `@SpringBootTest`, `@AutoConfigureMockMvc`, and `@Autowired`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ApiSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousCannotReadProtectedApi() throws Exception {
        mockMvc.perform(get("/api/me"))
               .andExpect(status().isUnauthorized())
               .andExpect(unauthenticated());
    }

    @Test
    void invalidBasicCredentialsAreRejected() throws Exception {
        mockMvc.perform(get("/api/me").with(httpBasic("an", "wrong")))
               .andExpect(status().isUnauthorized())
               .andExpect(unauthenticated());
    }

    @Test
    void correctBasicCredentialsIdentifyTheUser() throws Exception {
        mockMvc.perform(get("/api/me").with(httpBasic("an", "pass")))
               .andExpect(status().isOk())
               .andExpect(authenticated().withUsername("an").withRoles("USER"))
               .andExpect(jsonPath("$.username").value("an"));
    }

    @Test
    void authenticatedUserWithoutAdminRoleIsForbidden() throws Exception {
        mockMvc.perform(get("/api/admin/report")
                    .with(user("an").roles("USER")))
               .andExpect(status().isForbidden())
               .andExpect(authenticated().withUsername("an").withRoles("USER"));
    }

    @Test
    void adminCanReadReport() throws Exception {
        mockMvc.perform(get("/api/admin/report")
                    .with(user("quantri").roles("ADMIN")))
               .andExpect(status().isOk())
               .andExpect(authenticated().withUsername("quantri").withRoles("ADMIN"))
               .andExpect(content().string("report-ready"));
    }

    @Test
    void csrfIsRequiredForPost() throws Exception {
        mockMvc.perform(post("/api/items")
                    .with(user("an").roles("USER")))
               .andExpect(status().isForbidden())
               .andExpect(authenticated().withUsername("an"));

        mockMvc.perform(post("/api/items")
                    .with(user("an").roles("USER"))
                    .with(csrf()))
               .andExpect(status().isCreated())
               .andExpect(authenticated().withUsername("an"));
    }
}
```

The `invalidBasicCredentialsAreRejected` test differs fundamentally from a test using `.with(user("an"))`:

- `httpBasic("an", "wrong")` generates an `Authorization: Basic ...` header. The **real authentication filter** reads that header and verifies the credentials through the application's configured mechanism.
- `user("an").roles("USER")` injects a simulated authenticated identity into the request. It is suitable for isolating **authorization** or controller logic tests, but it does not test password verification.
- `@WithMockUser(username = "an", roles = "USER")` also creates a test authentication context, commonly used when multiple requests in a test method need the same identity.

Choose how you supply the identity based on your test objective. Do not use `user()` or `@WithMockUser` to claim that a login endpoint or real password verification succeeded.

### 4.2. Interpreting `401` and `403` Results Correctly

Distinguish between the two layers:

- **`401` + `unauthenticated()`**: the request failed to provide a valid identity to access a protected resource; with HTTP Basic, the server also typically returns a `WWW-Authenticate` header.
- **`403` + `authenticated()`**: the request has an authenticated identity, but was denied by an authorization rule or another protection check (for example, a missing CSRF token).

Do not jump to reverse conclusions mechanically: HTTP `403` **does not guarantee** there is always an authenticated user, and HTTP `200` **does not guarantee** the endpoint requires authentication. Some filters block a request before authentication completes; a `permitAll()` endpoint can return `200` for an anonymous user. Write both status assertions and security assertions according to the endpoint's **actual configuration**.

## 5. Deeper Assertions on Authentication and Authorities

`authenticated()` can chain multiple conditions together:

```java
mockMvc.perform(get("/api/me").with(user("an").roles("USER")))
       .andExpect(authenticated()
           .withUsername("an")
           .withRoles("USER")
           .withAuthorities("ROLE_USER"));
```

When you need to check the token type, principal, or application-specific details, use `withAuthentication(Consumer<Authentication>)`:

```java
import static org.assertj.core.api.Assertions.assertThat;

mockMvc.perform(get("/api/me").with(user("an").roles("USER")))
       .andExpect(authenticated().withAuthentication(auth -> {
           assertThat(auth).isInstanceOf(UsernamePasswordAuthenticationToken.class);
           assertThat(auth.getName()).isEqualTo("an");
           assertThat(auth.getAuthorities())
               .extracting(GrantedAuthority::getAuthority)
               .contains("ROLE_USER");
       }));
```

Custom assertions should focus on **properties meaningful to the policy**, such as `Authentication.getName()`, token type, claims, or the list of authorities. Avoid comparing the entire principal object if it contains environment-dependent data such as creation timestamps, session details, or framework-added attributes.

Some versions also provide methods such as `withAuthenticationPrincipal(...)`, `withAuthenticationName(...)`, and `withSecurityContext(...)` on `AuthenticatedMatcher`. Use them only when you need to check a specific characteristic; common cases are usually covered by `withUsername`, `withRoles`, `withAuthorities`, or a custom lambda.

## 6. Form Login Scenario: Comparing Before and After Login

For an application with `formLogin(Customizer.withDefaults())` enabled and an `an/pass` account, `formLogin()` builds a `POST /login` request with a valid CSRF token. You can assert:

```java
mockMvc.perform(formLogin().user("an").password("pass"))
       .andExpect(status().is3xxRedirection())
       .andExpect(authenticated().withUsername("an"));

mockMvc.perform(formLogin().user("an").password("wrong"))
       .andExpect(status().is3xxRedirection())
       .andExpect(unauthenticated());
```

With the default configuration, successful login typically redirects to `/` and failure redirects to `/login?error`; applications with custom success/failure handlers may redirect elsewhere or return JSON. Therefore, only add `redirectedUrl(...)` after confirming the application's redirect policy.

`authenticated()` on the login request proves that an `Authentication` was created while processing that request. If the business requirement is to **persist the login across subsequent requests**, you also need to test passing the session/cookie back and accessing a protected endpoint, rather than treating the first matcher as sufficient proof of session persistence.

## 7. JWT, OAuth2, and OIDC: Checking Mocked Security Contexts

For resource servers, you often need to verify policies based on JWT scopes or claims. `jwt()` from `SecurityMockMvcRequestPostProcessors` creates a mock JWT and puts a `JwtAuthenticationToken` into the test context. The example below assumes `/api/report` has a `hasAuthority("SCOPE_report:read")` rule and the resource server is configured to accept JWTs:

```java
mockMvc.perform(get("/api/report")
            .with(jwt()
                .jwt(token -> token.subject("account-42"))
                .authorities(new SimpleGrantedAuthority("SCOPE_report:read"))))
       .andExpect(status().isOk())
       .andExpect(authenticated().withAuthorities("SCOPE_report:read"))
       .andExpect(authenticated().withAuthentication(auth -> {
           assertThat(auth).isInstanceOf(JwtAuthenticationToken.class);
           JwtAuthenticationToken jwtAuth = (JwtAuthenticationToken) auth;
           assertThat(jwtAuth.getToken().getSubject()).isEqualTo("account-42");
       }));
```

To test a **missing scope**, change the request's authorities to `SCOPE_report:write` and expect `403` if the policy requires `SCOPE_report:read`. Distinguish `SCOPE_report:read` from `ROLE_ADMIN`: these are two different authorities unless the application explicitly configures a mapping between them.

With OAuth2 Login or OIDC Login, `oauth2Login()` and `oidcLogin()` also create an appropriate principal for controller or authorization testing. For example, when a controller receives an `OidcUser` and the application has OAuth2/OIDC configured:

```java
mockMvc.perform(get("/api/oidc-profile")
            .with(oidcLogin().idToken(token -> token.claim("email", "an@example.test"))))
       .andExpect(status().isOk())
       .andExpect(authenticated().withAuthentication(auth -> {
           assertThat(auth.getPrincipal()).isInstanceOf(OidcUser.class);
           OidcUser user = (OidcUser) auth.getPrincipal();
           assertThat(user.getEmail()).isEqualTo("an@example.test");
       }));
```

The OAuth2/OIDC example is a **pattern applicable to matching endpoints and configurations**, not part of `SampleApi` in section 4; adjust the URL, authority requirements, and OAuth2 dependencies to match the actual application.

**Important testing limitation:** `jwt()`, `oauth2Login()`, and `oidcLogin()` primarily mock the authentication outcome. They **do not prove** that the application verified the JWT signature, `iss`, `aud`, token expiration, OAuth2 callback flow, authorization code exchange, or ID Token from an identity provider. To test that path, write separate test cases using a real Bearer token / mocked decoder, provider responses, or an appropriate integration environment.

## 8. Do Not Confuse Request Results with `SecurityContextHolder` After the Request

Spring Security manages `SecurityContextHolder` per request lifecycle. The filter chain typically **clears the context from the thread** after the request finishes. Therefore, the following approach is unreliable for asserting `MockMvc` results:

```java
mockMvc.perform(get("/api/me").with(user("an")));

// Do not rely on the thread's SecurityContextHolder after perform(...)
Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
```

Assert directly on `MvcResult` using `authenticated()` or `unauthenticated()`. If you have a special need to export the test context back for repository operations after the request, Spring Security Test provides `SecurityMockMvcResultHandlers.exportTestSecurityContext()`. When using it, make sure to clean up the context between tests to avoid state leakage.

Another point: a passing matcher **does not mean** the request saved the `SecurityContext` into the HTTP session or issued tokens to the client properly. Check `Set-Cookie`, session reuse, or response tokens according to the application's contract when that is part of the test requirement.

## 9. Defining Test Scope and Avoiding False Conclusions

| Technique | Directly Simulates / Verifies | Insufficient to Conclude |
| --- | --- | --- |
| `.with(user(...))` or `@WithMockUser` + `authenticated()` | Authorization and handling logic when an authenticated identity is present | Password verification and external login |
| `.with(httpBasic(...))` + matcher | Basic header passing through the authentication filter and configured authentication mechanism | Other OAuth2/JWT protocols |
| `formLogin()` + `authenticated()` / `unauthenticated()` | Form login processing outcome and creation of `Authentication` | Whether the login session survives across the next request |
| `.with(jwt())` + matcher | Authority/claim rules and how the controller receives `JwtAuthenticationToken` | Verification of actual token signature, algorithm, and issuer/audience |
| `status()` / `jsonPath()` / `header()` | HTTP contract, response content, and metadata | Identity/authorities without corresponding security assertions |

Common mistakes:

1. **Only asserting `200` or `403`** and concluding that authorization is fully tested. Assert identity/roles when the requirement needs proof of authentication state.
2. **Using a role instead of an authority or vice versa.** `roles("ADMIN")` produces `ROLE_ADMIN`; OAuth2 scope checks usually use `SCOPE_...`.
3. **Forgetting CSRF in state-changing requests.** When CSRF is enabled, `POST`, `PUT`, `PATCH`, and `DELETE` can be blocked before the controller runs. Use `.with(csrf())` when testing the business flow; intentionally omit the token when testing CSRF enforcement.
4. **Attaching `user()` and assuming login was tested.** That is simulated identity data, not credential verification.
5. **Not attaching Spring Security to MockMvc.** If the filter chain is absent, test results do not reflect the application's access policy.
6. **Equating `403` with "missing role".** Consider CSRF, method security policies, exception configuration, and custom filters as well.
7. **Using Servlet matchers for Reactive.** With WebFlux, you need `WebTestClient`, Reactive security configuration, and the WebFlux utilities from `spring-security-test`.

### What About Reactive Applications?

`SecurityMockMvcResultMatchers` is a `MockMvc` API and does not apply to `WebTestClient`. With WebFlux, you check status and body using `WebTestClient`'s `expectStatus()`/`expectBody()`, combined with `SecurityMockServerConfigurers.mockUser()`, `mockJwt()`, or `@WithMockUser` support depending on the test type. Conceptual example:

```java
webTestClient.mutateWith(mockUser("an").roles("USER"))
             .get().uri("/api/me")
             .exchange()
             .expectStatus().isOk();
```

The snippet above requires statically importing `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser` and a `WebTestClient` configured with Spring Security Reactive. If you want to assert identity in WebFlux, you can inspect the response from an endpoint or the `Authentication` handling inside an appropriate test case; do not call `authenticated()` from Servlet MockMvc as shown above.

## 10. Practice Exercise and Completion Criteria

Add a `GET /api/editor/reviews` endpoint to `SampleApi`, allowing only the `EDITOR` role. Write at least four test cases: anonymous is denied, `USER` is denied even when authenticated, `EDITOR` is allowed, and the `EDITOR` request must be identified with the expected username/role. Then create `POST /api/editor/reviews` to test both missing CSRF token and valid token cases. If the application uses JWT, try replacing the role with the `SCOPE_review:write` authority and distinguish a missing-scope case from an invalid token.

A test suite meets the lesson objectives when the reader can:

- Explain the difference between HTTP status and `Authentication` state.
- Correctly use `authenticated()`, `unauthenticated()`, `withUsername()`, `withRoles()`, `withAuthorities()`, and `withAuthentication(...)`.
- Separately test anonymous access, failed authentication, authenticated-but-unauthorized access, authorized access, and missing CSRF tokens.
- Clearly distinguish which tests only mock the user/JWT and which tests actually pass through the authentication filter.
- Avoid relying on `SecurityContextHolder` after `MockMvc.perform(...)` completes, and properly distinguish Servlet tools from Reactive tools.

## Official References

- [Spring Security — SecurityMockMvcResultMatchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security — Setting Up MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Running a Test as a User in Spring MVC Test](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security — Testing Form Based Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/form-login.html)
- [Spring Security — Testing OAuth 2.0, OIDC and JWT](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — SecurityMockMvcResultHandlers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-handlers.html)
