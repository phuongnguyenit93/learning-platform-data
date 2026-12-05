# `authenticated()` to Check for the Presence of an Authenticated User

## 1. Goal: Proving the Request Has a Valid Identity

An endpoint returning HTTP `200 OK` is not enough to conclude that Spring Security authenticated the caller. The endpoint might be configured with `permitAll()`, the security filter might not have participated in the test, or the controller might return data successfully without credentials. Conversely, an endpoint returning `403 Forbidden` might still be processing an **authenticated** user who lacks the required authority.

In the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to verify authentication, authorization, and HTTP protection on Servlet and Reactive applications. This lesson dives into a tool for **Servlet + MockMvc**: `SecurityMockMvcResultMatchers.authenticated()`. This matcher helps answer the question:

> **After MockMvc processes this request, did Spring Security record an authenticated user in the test result?**

This is a different question from "what HTTP code was returned?", "what roles does the user have?", and "was the password/JWT actually verified?". Those questions require additional checks.

After this lesson, the reader will be able to:

- Use `authenticated()` and `unauthenticated()` in `MockMvc.andExpect(...)`.
- Distinguish between an authenticated user, an anonymous user, and a user with an identity who lacks authority.
- Combine the matcher with HTTP status codes, username/roles, and response content to fully describe security outcomes.
- Choose appropriately among `httpBasic()`, `@WithMockUser`, `user()`, and `jwt()` for the test's objective.
- Understand why you should not read `SecurityContextHolder` from the test thread after the request finishes, as well as the boundary between MockMvc and WebTestClient.

## 2. What Does `authenticated()` Actually Check?

`authenticated()` is a static factory method on the class:

```java
org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers
```

It creates a `ResultMatcher` to inspect the authentication state recorded by Spring Security for the request that `MockMvc` just executed. The simplest example:

```java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;

mockMvc.perform(get("/api/me").with(user("linh")))
       .andExpect(status().isOk())
       .andExpect(authenticated());
```

Step-by-step meaning:

1. `perform(...)` executes the mock request through `MockMvc`.
2. `with(user("linh"))` creates an authenticated `Authentication` for testing and attaches it to the request.
3. `status().isOk()` verifies the HTTP response has status `200`.
4. `authenticated()` verifies the request has an **authenticated** user state according to Spring Security Test.

This matcher checks the authentication state without requiring a specific username. If you need to assert the identity, you can chain:

```java
.andExpect(authenticated().withUsername("linh"))
```

If you also need roles:

```java
.andExpect(authenticated().withUsername("linh").withRoles("USER"))
```

### Authenticated vs. Anonymous Authentication

In Spring Security, an anonymous request can be represented by an `AnonymousAuthenticationToken`. Even though this token may report `isAuthenticated() == true` at the Java method level, Spring Security still treats it as **anonymous** in security decisions. The `authenticated()` matcher distinguishes this case and does not treat anonymous as a genuinely authenticated user.

The counterpart of `authenticated()` is `unauthenticated()`:

```java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;

mockMvc.perform(get("/api/me"))
       .andExpect(status().isUnauthorized())
       .andExpect(unauthenticated());
```

`unauthenticated()` is appropriate for requests without credentials or with invalid credentials. It is also appropriate for public endpoints accessed anonymously, even when the endpoint returns `200`.

| Request State | Matcher Usually Needed | Illustrative HTTP Result |
| --- | --- | --- |
| Not logged in, calling an API requiring authentication | `unauthenticated()` | `401` if using HTTP Basic |
| Sending HTTP Basic with wrong password | `unauthenticated()` | `401` |
| Authenticated and authorized | `authenticated()` | `200` |
| Authenticated but missing role | `authenticated()` | `403` |
| Accessing a `permitAll()` endpoint without logging in | `unauthenticated()` | `200` |
| Sending a logged-in request without a CSRF token | `authenticated()` can be used when the identity is established on the request | `403` |

The HTTP codes are examples, not rules of the matcher. Form login typically redirects with `302`; Bearer token APIs and custom handlers may return different results. The authentication state must be checked according to the active configuration.

## 3. Setting Up `spring-security-test` and `MockMvc`

For a Spring Boot Servlet project with `spring-boot-starter-web`, `spring-boot-starter-security`, and `spring-boot-starter-test`, add the following test dependency if it is not already present:

```xml
<!-- Maven; version is typically managed by the Spring Boot BOM -->
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Or with Gradle:

```groovy
testImplementation 'org.springframework.security:spring-security-test'
```

When using a Spring Boot integration test, the basic setup is:

```java
@SpringBootTest
@AutoConfigureMockMvc
class AuthenticationResultTest {
    @Autowired MockMvc mockMvc;
}
```

`@AutoConfigureMockMvc` registers the application's filters by default, including Spring Security if the application declares it. If you build `MockMvc` manually from a `WebApplicationContext`, you need to apply security support:

```java
mockMvc = MockMvcBuilders.webAppContextSetup(context)
        .apply(springSecurity())
        .build();
```

`springSecurity()` comes from `SecurityMockMvcConfigurers.springSecurity`. It attaches the Spring Security filter chain and enables transferring the test security context into requests.

**Setup pitfall to avoid:** building `MockMvcBuilders.standaloneSetup(controller)` without integrating the appropriate security mechanism, and then relying on a success status to conclude the endpoint is protected. For tests verifying HTTP security behavior, make sure the request actually passes through the application's filter chain.

## 4. Complete Example: One API, Multiple Authentication States

Suppose the system has `/api/me` requiring login, `/api/public` allowing everyone, and `/api/admin` restricted to the `ADMIN` role.

### 4.1. Sample Controller and Access Policy

```java
@RestController
@RequestMapping("/api")
class AccountController {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/public")
    String publicInfo() {
        return "public";
    }

    @GetMapping("/admin")
    String admin() {
        return "admin-data";
    }
}
```

```java
@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/public").permitAll()
                    .requestMatchers("/api/admin").hasRole("ADMIN")
                    .requestMatchers("/api/**").authenticated()
                    .anyRequest().permitAll()
                )
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    UserDetailsService userDetailsService() {
        return new InMemoryUserDetailsManager(
                User.withUsername("linh")
                    .password("{noop}secret")
                    .roles("USER")
                    .build()
        );
    }
}
```

These classes must lie within the component scan scope of the Spring Boot application; standard Java/Spring imports are omitted to focus on the logic. The `{noop}` password is only for this test example; real systems need a proper `PasswordEncoder`. The configuration above uses HTTP Basic so the `401`/`403` cases are predictable.

### 4.2. Checking for the Presence of an Authenticated User

The test below sends valid HTTP Basic credentials. Spring Security processes the header and loads the user details from `UserDetailsService`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class AuthenticationResultTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void validCredentialsProduceAuthenticatedRequest() throws Exception {
        mockMvc.perform(get("/api/me").with(httpBasic("linh", "secret")))
               .andExpect(status().isOk())
               .andExpect(authenticated())
               .andExpect(authenticated().withUsername("linh"))
               .andExpect(jsonPath("$.username").value("linh"));
    }

    @Test
    void missingCredentialsAreNotAuthenticated() throws Exception {
        mockMvc.perform(get("/api/me"))
               .andExpect(status().isUnauthorized())
               .andExpect(unauthenticated());
    }

    @Test
    void wrongPasswordDoesNotAuthenticate() throws Exception {
        mockMvc.perform(get("/api/me").with(httpBasic("linh", "wrong")))
               .andExpect(status().isUnauthorized())
               .andExpect(unauthenticated());
    }

    @Test
    void anonymousVisitorCanAccessPublicResource() throws Exception {
        mockMvc.perform(get("/api/public"))
               .andExpect(status().isOk())
               .andExpect(unauthenticated())
               .andExpect(content().string("public"));
    }

    @Test
    void authenticatedUserCanStillBeDeniedAuthorization() throws Exception {
        mockMvc.perform(get("/api/admin")
                    .with(user("linh").roles("USER")))
               .andExpect(status().isForbidden())
               .andExpect(authenticated().withUsername("linh")
                                         .withRoles("USER"));
    }
}
```

These are five independent test cases. The first test proves that an identity is present **and** the endpoint allows access. The next two tests verify cases without valid credentials. The fourth test proves that `200` does not imply authenticated. The last test proves that `403` does not imply unauthenticated: user `linh` is recognized but does not have `ROLE_ADMIN`.

The sample policy uses `hasRole("ADMIN")`. Therefore `.roles("USER")` is equivalent to assigning authority `ROLE_USER`; the `withRoles("USER")` method also takes the role name **without** the `ROLE_` prefix.

### 4.3. `@WithMockUser`: Testing Logic When a User Is Already Present

When testing an endpoint that expects an existing identity, an annotation can make the test shorter:

```java
@Test
@WithMockUser(username = "linh", roles = "USER")
void mockUserIsVisibleToRequest() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isOk())
           .andExpect(authenticated().withUsername("linh"));
}
```

In this example, Spring Security Test prepares the `SecurityContext` with a mock user before running the test. Thus `authenticated()` confirms that the system **sees the mock identity** in the request, rather than testing real password verification. `@WithMockUser` is useful when focusing on the `authenticated()` condition or authorization policies; use `httpBasic()` as in section 4.2 if the goal is to exercise HTTP Basic credential verification.

## 5. Choosing an `Authentication` Source Aligned with the Test Goal

| Way of Providing Identity | What Happens? | What Can Be Concluded When `authenticated()` Passes? |
| --- | --- | --- |
| `@WithMockUser` | The test framework pre-creates a `SecurityContext` with a mock user | The request executes with the pre-created identity |
| `.with(user("linh"))` | A request post-processor attaches a mock principal to the request | A mock identity is present in the request context |
| `.with(httpBasic("linh", "secret"))` | Sends a Basic header so the real filter verifies credentials | The Basic mechanism recognized the identity under the current configuration |
| `.with(jwt())` | Attaches a mock `JwtAuthenticationToken` to the request | The request has a mock JWT identity |
| `.with(oauth2Login())` or `.with(oidcLogin())` | Creates logged-in OAuth2/OIDC information for testing | The request sees a mock OAuth2/OIDC principal |

JWT example when a resource server has its own endpoint and rules:

```java
mockMvc.perform(get("/api/profile")
            .with(jwt().jwt(token -> token.subject("user-42"))))
       .andExpect(status().isOk())
       .andExpect(authenticated());
```

The snippet above **assumes** `/api/profile` exists, allows an authenticated JWT identity, and `MockMvc` has Spring Security attached. `jwt()` places a mock authentication into the request; it does not prove that the application's decoder verified the signature, issuer, audience, or token expiration. Testing the real Bearer token path requires sending an `Authorization: Bearer ...` header through the configured `JwtDecoder`/resource server mechanism and testing invalid token cases separately.

The same applies to OAuth2/OIDC: the matcher can prove a mock principal is present, but it does not test the authorization code flow, token exchange, or token verification with the identity provider.

## 6. Reading `authenticated()` Together with HTTP Results to Avoid False Conclusions

### `authenticated()` Alone Does Not Prove Authorization

Example:

```java
mockMvc.perform(get("/api/admin").with(user("linh").roles("USER")))
       .andExpect(status().isForbidden())
       .andExpect(authenticated());
```

The two assertions do not contradict each other at all. `authenticated()` says the request has an authenticated user; `isForbidden()` says the request is not allowed to access the resource. To fully explain why, add `.withRoles("USER")` or an authority matcher matching the policy under test.

### `status().isOk()` Alone Does Not Prove Authentication

Example:

```java
mockMvc.perform(get("/api/public"))
       .andExpect(status().isOk())
       .andExpect(unauthenticated());
```

A `permitAll()` endpoint allows anonymous access and therefore does not require an authenticated principal. This case is especially important when testing public endpoint configurations.

### `authenticated()` Alone Does Not Prove the Login Session Remains Valid

The matcher observes the state of **the request under test**. A successful login request can produce an `Authentication`, but to verify that the session persists on subsequent requests, you need to reuse the session/cookie or inspect the response token according to the application's mechanism.

If the application uses form login, a check can be written as follows (with a filter chain enabling `formLogin()` and a corresponding test account):

```java
mockMvc.perform(formLogin().user("linh").password("secret"))
       .andExpect(status().is3xxRedirection())
       .andExpect(authenticated().withUsername("linh"));
```

Form login succeeding in this request is no substitute for a follow-up test that uses the created session. With form login configuration, the default redirect or custom handlers can also affect the expected status and location.

### `authenticated()` Does Not Replace Checking Identity Attributes

A test with only `.andExpect(authenticated())` still passes if the request has a valid account other than the one expected. For endpoints that require a specific user, write:

```java
.andExpect(authenticated().withUsername("linh").withRoles("USER"))
```

If you need to inspect the `Authentication` type, principal, or complex authorities, you can use `authenticated().withAuthentication(auth -> { ... })`. Add these assertions only when they tie directly to the API's requirements; the primary goal of `authenticated()` remains checking **the presence of an authenticated identity**.

## 7. `SecurityContext` During and After a Request

Spring Security attaches `Authentication` to `SecurityContext` during the request lifecycle and typically clears the context from the thread after the filter chain finishes. Therefore, you should not verify the result by reading `SecurityContextHolder` right after `perform()`:

```java
mockMvc.perform(get("/api/me").with(user("linh")));

// Do not use this result as an identity assertion for the request that just ran:
Authentication auth = SecurityContextHolder.getContext().getAuthentication();
```

The appropriate way with MockMvc is to assert directly on `MvcResult`:

```java
mockMvc.perform(get("/api/me").with(user("linh")))
       .andExpect(authenticated());
```

This also prevents tests from accidentally reading leftover state from an earlier `SecurityContext` setup. If you need to test code running inside a controller/service, write an appropriate test for that layer or inspect the response reflecting the identity returned by the endpoint.

## 8. What to Use in Reactive Applications?

`SecurityMockMvcResultMatchers.authenticated()` belongs to `spring-security-test` for **Spring MVC/Servlet**; do not call this matcher on `WebTestClient`. With WebFlux, use `WebTestClient` configured with Spring Security Reactive, combined with `mockUser()`, `mockJwt()`, or `@WithMockUser` depending on the test type.

Example with a protected Reactive endpoint `/api/me`:

```java
// static import SecurityMockServerConfigurers.mockUser
webTestClient.mutateWith(mockUser("linh").roles("USER"))
             .get().uri("/api/me")
             .exchange()
             .expectStatus().isOk()
             .expectBody()
             .jsonPath("$.username").isEqualTo("linh");
```

Here `WebTestClient` asserts the HTTP outcome and returned payload; the identity is supplied by `mockUser()`. If you need to prove that the Reactive authentication mechanism actually processes tokens or credentials, send the request through the corresponding filter and authentication manager/decoder instead of relying only on `mockUser()`.

## 9. Common Errors and How to Handle Them

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Endpoint returns `200` but `authenticated()` fails | Public endpoint, anonymous request, or filter chain was not applied | Verify policy; if the endpoint is public use `unauthenticated()`, if login is required check MockMvc setup |
| `authenticated()` passes but request returns `403` | Identity is present but lacks permission or is blocked by another mechanism | Check `hasRole`/`hasAuthority` rules, CSRF, and handlers; assert role/authority as well |
| Test using `@WithMockUser` passes but real login fails | The test bypassed credential verification | Add `httpBasic()`, form login, or real HTTP Bearer token tests depending on the mechanism |
| Username/role check does not match | Mocked identity differs from expectation or `ROLE_` was confused | Compare `withUsername`, `withRoles`, and `withAuthorities` with the right semantics |
| `SecurityContextHolder` is empty after request | Filter chain clears state at the end of the request | Assert with `andExpect(authenticated())` on the request result |
| Trying to use `authenticated()` with `WebTestClient` | Test API belongs to Servlet, not Reactive | Use `expectStatus()`, `expectBody()`, and WebFlux security test utilities |

When a test fails, read the request, response, security matcher, and filter chain configuration together. An HTTP status code alone is rarely enough to tell whether the error stems from authentication, authorization, or a protection check like CSRF.

## 10. Hands-On Exercise

Extend the example in section 4 with three requirements:

1. Add an `admin` account with role `ADMIN`. Write a test for `GET /api/admin` with `status().isOk()`, `authenticated()`, and `withRoles("ADMIN")`. Then switch to the `linh` account and explain why `authenticated()` still passes while the status becomes `403`.
2. Add a `GET /api/health` endpoint with `permitAll()`. Compare two requests: an anonymous request and a `.with(user("linh"))` request. Both can return `200`, yet the security matchers must differ.
3. Add a test using `@WithMockUser(username = "khach")` and a test using `httpBasic("khach", "wrong")`. Analyze the difference between a **mock identity** and **credential verification through the filter**.

**Completion criteria:** The learner can state the `authenticated()`/`unauthenticated()` result for each request, accurately explain why HTTP status and authentication state are not identical, and select the identity-providing mechanism suited to the test objective.

## References

- [Spring Security Reference — Testing Spring MVC Applications](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security Reference — Security Result Matchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security Reference — Setting Up MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security Reference — Running a Test as a User](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security Reference — Testing OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security Reference — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
