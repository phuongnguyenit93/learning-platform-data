# `withAuthentication` to Inspect Specific Token Types or Principals

## 1. Why Inspect `Authentication` in Depth?

A request returning `200 OK` and passing the `authenticated()` check shows that the request carried an identity accepted by Spring Security in the test context. However, in many applications, the next crucial question is **which `Authentication` type represents that identity, what data the principal holds, and which authorities are being used for authorization**.

For instance, an application might expect a `JwtAuthenticationToken` from a resource server, yet a test accidentally injects a `UsernamePasswordAuthenticationToken` via `@WithMockUser`. The endpoint could still return `200` if it only uses an `authenticated()` rule, while the logic reading JWT claims or the actual tenant name remains untested. Similarly, an OAuth2/OIDC request has an `OAuth2User` or `OidcUser` principal; checking only the username does not verify the `email`, `subject`, or `issuer` claims.

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection with `spring-security-test` on Servlet (`MockMvc`) and Reactive (`WebTestClient`). This lesson in the **Result Assertions** chapter focuses on the Servlet API **`SecurityMockMvcResultMatchers.authenticated().withAuthentication(...)`**, which inspects the `Authentication` object recorded in the request result.

Main objectives:

- Distinguish `Authentication`, `Principal`, `GrantedAuthority`, and data inside a token.
- Use `withAuthentication(Consumer<Authentication>)` to verify the runtime type and data of a token/principal.
- Combine token-type checks with HTTP status, username, roles/authorities, response payload, and denied cases.
- Distinguish tests using mocked identities (`@WithMockUser`, `user()`, `jwt()`, `oauth2Login()`, `oidcLogin()`) from tests passing through real authentication mechanisms.
- Recognize the boundary between `MockMvc` on Servlet and `WebTestClient` on Reactive.

## 2. Where Does `withAuthentication` Sit in the API?

The `Authentication` object belongs to `org.springframework.security.core.Authentication` and has these key members:

| Member | Role | Example |
| --- | --- | --- |
| `getPrincipal()` | Object representing the recognized identity | `UserDetails`, `Jwt`, `OAuth2User`, `OidcUser`, custom principal |
| `getName()` | Identifier name determined by the `Authentication` type | `mai`, `account-42` |
| `getAuthorities()` | Permissions used by the authorization mechanism | `ROLE_USER`, `SCOPE_report:read` |
| `isAuthenticated()` | Object-level authentication flag | `true` for an authenticated token |
| `getDetails()` | Auxiliary information about the request or authentication mechanism, if any | `WebAuthenticationDetails` |
| `getCredentials()` | Credential data if still retained in the token | May be `null` or erased after login |

Spring Security provides several implementations of the `Authentication` interface. Two requests can both be "authenticated" while holding completely different token types.

`SecurityMockMvcResultMatchers` provides request result matchers; to access `Authentication`, use:

```java
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.authenticated;

mockMvc.perform(get("/api/me").with(user("mai")))
       .andExpect(authenticated().withAuthentication(authentication -> {
           assertThat(authentication).isInstanceOf(
                   UsernamePasswordAuthenticationToken.class);
           assertThat(authentication.getName()).isEqualTo("mai");
       }));
```

In this example, `withAuthentication` accepts a `Consumer<Authentication>`. The lambda runs while `andExpect(...)` evaluates the result; if an assertion inside the lambda fails, the test fails.

This syntax is different from the **request post-processor** `SecurityMockMvcRequestPostProcessors.authentication(authentication)`: the post-processor *supplies a token into the request*, whereas `authenticated().withAuthentication(...)` *reads and asserts the token in the test result*.

```mermaid
flowchart TD
    A["Build MockMvc request"] --> B["Spring Security FilterChain"]
    B --> C["MvcResult and SecurityContext saved for matchers"]
    C --> D["authenticated()"]
    D --> E["withAuthentication(auth -> {...})"]
    E --> F{"auth instanceof?"}
    F --> G["UsernamePasswordAuthenticationToken"]
    F --> H["JwtAuthenticationToken"]
    F --> I["OAuth2AuthenticationToken"]
    F --> J["Custom Authentication type"]
    G --> K["Inspect principal / authorities"]
    H --> K
    I --> K
    J --> K
```

### When Should You Use It and When Is It Unnecessary?

A simple check like `authenticated().withUsername("mai")` is usually enough when you only need to verify the account. Use `withAuthentication(...)` when the requirement also depends on the **token type**, **principal type**, **claims**, **domain attributes**, or a specific authority rule.

You do not have to inspect every internal property of `Authentication`. Assert only the facts that serve the security contract; checking too many internal classes or environment-dependent details can make tests brittle across framework upgrades without catching more business bugs.

## 3. Setting Up the Servlet Project and Running Example

A Spring Boot Servlet application needs the appropriate test dependencies: `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-test`, and `spring-security-test`.

With Maven, the specific `spring-security-test` declaration is:

```xml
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

When using the Spring Boot BOM, the Spring Security version is typically managed by the BOM. The token-inspection examples in this lesson use JUnit Jupiter and AssertJ, which come with `spring-boot-starter-test`.

Create a demo controller with endpoints for regular users, administrators, and users with report-read permission:

```java
@RestController
@RequestMapping("/api")
class ExampleController {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/admin")
    String admin() {
        return "admin-data";
    }

    @GetMapping("/reports")
    String reports() {
        return "report-data";
    }
}
```

Protect the endpoints with an illustrative configuration:

```java
@Configuration
class ExampleSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/admin").hasRole("ADMIN")
                    .requestMatchers("/api/reports").hasAuthority("SCOPE_report:read")
                    .requestMatchers("/api/**").authenticated()
                    .anyRequest().permitAll()
                )
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
                User.withUsername("mai")
                    .password("{noop}secret")
                    .authorities("ROLE_USER", "SCOPE_report:read")
                    .build()
        );
    }
}
```

The classes must lie within the component scan scope of the Spring Boot application. Standard Spring/Java imports are omitted to focus on the core idea. `{noop}` is only for examples; real applications must use a secure `PasswordEncoder`.

The test class is created using Spring Boot configuration:

```java
@SpringBootTest
@AutoConfigureMockMvc
class AuthenticationTypeTest {

    @Autowired
    MockMvc mockMvc;

    // Tests from the following sections
}
```

Common static imports:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

`@AutoConfigureMockMvc` applies the application's servlet filters by default. If you create `MockMvc` manually via `webAppContextSetup(context)`, call `.apply(springSecurity())` to integrate `springSecurityFilterChain` and test context support. Avoid `standaloneSetup(...)` without the filter chain when the goal is to verify HTTP protection.

## 4. Checking `UsernamePasswordAuthenticationToken` and `UserDetails`

### 4.1. HTTP Basic Passing Through the Authentication Filter

With the `mai/secret` account in the configuration above, a request using `httpBasic(...)` sends an `Authorization: Basic ...` header. Spring Security authenticates through the filter and the configured `UserDetailsService`.

```java
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;

@Test
void validBasicCredentialsProduceExpectedAuthentication() throws Exception {
    mockMvc.perform(get("/api/me")
                .with(httpBasic("mai", "secret")))
           .andExpect(status().isOk())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication)
                       .isInstanceOf(UsernamePasswordAuthenticationToken.class);

               assertThat(authentication.isAuthenticated()).isTrue();
               assertThat(authentication.getName()).isEqualTo("mai");
               assertThat(authentication.getPrincipal())
                       .isInstanceOf(UserDetails.class);

               UserDetails principal = (UserDetails) authentication.getPrincipal();
               assertThat(principal.getUsername()).isEqualTo("mai");

               assertThat(authentication.getAuthorities())
                       .extracting(GrantedAuthority::getAuthority)
                       .contains("ROLE_USER", "SCOPE_report:read");
           }))
           .andExpect(jsonPath("$.username").value("mai"));
}
```

Here there are three layers of evidence:

1. **HTTP:** `status().isOk()` verifies the request was permitted.
2. **Security context:** `authenticated().withAuthentication(...)` verifies the token type, principal, and authorities under the demo app's Basic/UserDetails mechanism.
3. **Response contract:** `jsonPath(...)` verifies the controller returned the recognized identity name.

With a custom `AuthenticationProvider`, the post-authentication token may be a different type. Therefore, asserting `UsernamePasswordAuthenticationToken` is only valid if that is the **contract or authentication design** of the system under test.

### 4.2. Mocked Identity via `@WithMockUser`

`@WithMockUser` does not send real credentials over HTTP Basic. Spring Security Test pre-builds the security context, typically as a `UsernamePasswordAuthenticationToken` containing a `User` principal:

```java
@Test
@WithMockUser(username = "mai", roles = "USER")
void mockUserCreatesUsernamePasswordToken() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isOk())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication)
                       .isInstanceOf(UsernamePasswordAuthenticationToken.class);
               assertThat(authentication.getPrincipal())
                       .isInstanceOf(UserDetails.class);
               assertThat(authentication.getName()).isEqualTo("mai");
           }));
}
```

This test is valuable when testing a controller/service or an authorization rule in an **authenticated** state. It does not prove that the system verified passwords, account locking, or `AuthenticationProvider` rules when a real client logs in.

### 4.3. Invalid Credentials Case

When credentials are invalid, do not call `withAuthentication(...)` to assert an authenticated token that does not exist. Instead, use `unauthenticated()`:

```java
@Test
void wrongPasswordIsRejected() throws Exception {
    mockMvc.perform(get("/api/me")
                .with(httpBasic("mai", "wrong")))
           .andExpect(status().isUnauthorized())
           .andExpect(unauthenticated());
}
```

The HTTP `401` in this example comes from HTTP Basic. If the application uses form login, an unauthenticated result is typically a redirect to the login page; for a resource server, the response depends on the `AuthenticationEntryPoint`. Always tie the security matcher to the specific endpoint policy.

## 5. Checking JWT Token Type and Claims with `withAuthentication`

In a JWT-based resource server, the authentication object is typically `JwtAuthenticationToken` and the principal is `Jwt`. If an endpoint requires the `report:read` scope, Spring Security commonly maps it to `SCOPE_report:read`.

Example for `GET /api/reports`, assuming the project has OAuth2 resource server/JWT dependencies and the appropriate filter chain:

```java
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@Test
void mockedJwtHasExpectedTypeAndClaims() throws Exception {
    mockMvc.perform(get("/api/reports")
                .with(jwt()
                    .jwt(token -> token
                        .subject("account-42")
                        .claim("tenant_id", "tenant-a"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_report:read"))))
           .andExpect(status().isOk())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication).isInstanceOf(JwtAuthenticationToken.class);

               JwtAuthenticationToken jwtAuth =
                       (JwtAuthenticationToken) authentication;

               assertThat(jwtAuth.getToken().getSubject()).isEqualTo("account-42");
               assertThat(jwtAuth.getToken().getClaimAsString("tenant_id"))
                       .isEqualTo("tenant-a");
               assertThat(jwtAuth.getAuthorities())
                       .extracting(GrantedAuthority::getAuthority)
                       .contains("SCOPE_report:read");
           }))
           .andExpect(content().string("report-data"));
}
```

Here the **token type is asserted with `isInstanceOf(JwtAuthenticationToken.class)`**, while the key values come from `JwtAuthenticationToken.getToken()`. We do not have to guess that `sub` is the username or that a scope always becomes a role.

To test a JWT request **lacking permission**, supply a different authority and assert `403` along with the token type:

```java
@Test
void jwtWithoutReadScopeIsForbiddenButStillAuthenticated() throws Exception {
    mockMvc.perform(get("/api/reports")
                .with(jwt()
                    .jwt(token -> token.subject("account-42"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_report:write"))))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication).isInstanceOf(JwtAuthenticationToken.class);
               assertThat(authentication.getAuthorities())
                       .extracting(GrantedAuthority::getAuthority)
                       .contains("SCOPE_report:write")
                       .doesNotContain("SCOPE_report:read");
           }));
}
```

**Important limitation:** `jwt()` from `SecurityMockMvcRequestPostProcessors` creates a mocked JWT and authentication context for testing. The two checks above **do not prove** that the application verified the JWT signature, algorithm, `iss`, `aud`, or `exp`. To test those steps, write a separate test sending an `Authorization: Bearer ...` header through `BearerTokenAuthenticationFilter` and a real `JwtDecoder`/validator or equivalent test setup.

If the application uses opaque Bearer tokens, the token and principal may have different types (for example, `BearerTokenAuthentication` with `OAuth2AuthenticatedPrincipal`). Do not assert `JwtAuthenticationToken` merely because the request carries a Bearer token; match the token type the application actually uses.

## 6. Checking `OAuth2AuthenticationToken`, `OAuth2User`, and `OidcUser`

With OAuth2 Login, the typical `Authentication` is `OAuth2AuthenticationToken`, and the principal is usually `OAuth2User`. With OpenID Connect, the principal usually implements `OidcUser`. These types are relevant when controllers need information from an identity provider.

### 6.1. OAuth2 Login: Reading Principal Attributes

Once the application is configured for OAuth2 Login and `/api/oauth-profile` expects this identity, you can write:

```java
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.user.OAuth2User;

@Test
void oauth2LoginContainsUserAttributes() throws Exception {
    mockMvc.perform(get("/api/oauth-profile")
                .with(oauth2Login()
                    .attributes(attributes -> attributes.put("login", "mai"))))
           .andExpect(status().isOk())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication).isInstanceOf(OAuth2AuthenticationToken.class);
               assertThat(authentication.getPrincipal()).isInstanceOf(OAuth2User.class);

               OAuth2User principal = (OAuth2User) authentication.getPrincipal();
               assertThat(principal.getAttribute("login")).isEqualTo("mai");
           }));
}
```

This is an extended example: `/api/oauth-profile` must be created and permitted in the actual application. The test mocks the OAuth2 principal and **does not** test redirecting to the provider, callbacks, authorization code exchange for an access token, or token signatures.

### 6.2. OIDC Login: Principal Is `OidcUser`

With OIDC, `OidcUser` provides the ID Token and claims such as `sub` and `email`. Test pattern:

```java
import org.springframework.security.oauth2.core.oidc.user.OidcUser;

@Test
void oidcLoginContainsEmailClaim() throws Exception {
    mockMvc.perform(get("/api/oidc-profile")
                .with(oidcLogin().idToken(token ->
                    token.subject("oidc-sub-42")
                         .claim("email", "mai@example.test"))))
           .andExpect(status().isOk())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication).isInstanceOf(OAuth2AuthenticationToken.class);
               assertThat(authentication.getPrincipal()).isInstanceOf(OidcUser.class);

               OidcUser principal = (OidcUser) authentication.getPrincipal();
               assertThat(principal.getSubject()).isEqualTo("oidc-sub-42");
               assertThat(principal.getEmail()).isEqualTo("mai@example.test");
           }));
}
```

Similarly, `/api/oidc-profile` here is a standalone example endpoint requiring a matching controller and policy. Seeing `OidcUser.getEmail()` return the claim from the mocked token only proves **principal-reading logic**, not that an OIDC provider actually issued or signed a valid ID Token.

If the application uses a custom claim as the identifier name, do not assert only `authentication.getName()` and assume all claims are right. You can assert individual claims directly on `OidcUser.getIdToken()` or `Jwt.getClaims()` as required by business rules.

## 7. Checking a Custom Application Principal

A multi-tenant application might place `tenantId`, `accountId`, or account type inside its principal. In that case, `withUsername(...)` checks only part of the picture.

Suppose you define a Java 17 principal:

```java
import java.security.Principal;

record TenantPrincipal(String name, String tenantId) implements Principal {
    @Override
    public String getName() {
        return name;
    }
}
```

To test how an endpoint receives this custom principal, you can use the `authentication(...)` request post-processor:

```java
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

@Test
void requestCarriesTenantPrincipal() throws Exception {
    TenantPrincipal principal = new TenantPrincipal("mai", "tenant-a");

    Authentication supplied = UsernamePasswordAuthenticationToken.authenticated(
            principal,
            null,
            List.of(new SimpleGrantedAuthority("ROLE_USER")));

    mockMvc.perform(get("/api/me").with(authentication(supplied)))
           .andExpect(status().isOk())
           .andExpect(authenticated().withAuthentication(actual -> {
               assertThat(actual).isInstanceOf(UsernamePasswordAuthenticationToken.class);
               assertThat(actual.getPrincipal()).isInstanceOf(TenantPrincipal.class);

               TenantPrincipal tenantPrincipal = (TenantPrincipal) actual.getPrincipal();
               assertThat(tenantPrincipal.name()).isEqualTo("mai");
               assertThat(tenantPrincipal.tenantId()).isEqualTo("tenant-a");
           }));
}
```

In this example, the `Authentication` name comes from `TenantPrincipal`'s `Principal.getName()`. This is a test that **pre-supplies a custom identity**, useful for testing endpoint logic under a tenant context. It does not verify the mechanism that turns an HTTP token into a `TenantPrincipal`; that requirement needs a separate integration test using the real filter/provider.

There are two very easy-to-confuse APIs here:

| API | Position | Purpose |
| --- | --- | --- |
| `.with(authentication(supplied))` | Request post-processor on `MockHttpServletRequestBuilder` | Injects a pre-built mock `Authentication` into the request |
| `.andExpect(authenticated().withAuthentication(actual -> ...))` | Result matcher on `MvcResult` | Inspects the `Authentication` present in the request result |

If your project sets up user context via annotations, you can use `@WithSecurityContext` with a custom factory to build complex principals. That changes **how the test is set up**; the assertion side using `withAuthentication(...)` follows the exact same principle.

## 8. Combining Token Type, Authorization, and Response

### 8.1. `200` Can Have the Right HTTP Status but the Wrong Principal Type

Suppose the policy only requires `authenticated()`, yet the controller expects a JWT to read a tenant claim. A test containing only:

```java
mockMvc.perform(get("/api/me").with(user("mai")))
       .andExpect(status().isOk())
       .andExpect(authenticated());
```

does not prove a JWT entered the system. If this is a JWT endpoint, pass `jwt()` with the required claims in the test, then verify `JwtAuthenticationToken` as in section 5.

### 8.2. `403` Does Not Mean Unauthenticated

A request carrying a regular user's `UsernamePasswordAuthenticationToken` accessing a `hasRole("ADMIN")` endpoint:

```java
mockMvc.perform(get("/api/admin")
            .with(user("mai").roles("USER")))
       .andExpect(status().isForbidden())
       .andExpect(authenticated().withAuthentication(authentication -> {
           assertThat(authentication)
                   .isInstanceOf(UsernamePasswordAuthenticationToken.class);
           assertThat(authentication.getName()).isEqualTo("mai");
       }));
```

The two conditions do not contradict each other: the user is authenticated, just missing the role. In practice, `403` can also come from CSRF or custom filters; check the cause in each configuration.

### 8.3. Anonymous Requires a Different Matcher

An anonymous request may carry an `AnonymousAuthenticationToken` created by `AnonymousAuthenticationFilter`. That token is not treated as an authenticated user in the sense of `authenticated()`.

```java
mockMvc.perform(get("/api/me"))
       .andExpect(status().isUnauthorized())
       .andExpect(unauthenticated());
```

With HTTP Basic in our example, an unauthenticated request returns `401`; with form login it may redirect `302`. Do not use `authenticated().withAuthentication(...)` to assert the principal of an unauthenticated request. If you genuinely need to check how the framework places `AnonymousAuthenticationToken` during internal processing, use an appropriate filter/service-layer test rather than confusing it with the result matcher for authenticated requests.

## 9. Common Pitfalls When Checking Token Types

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `ClassCastException` when casting `Authentication` to `JwtAuthenticationToken` | Request is using `user()` or HTTP Basic | Assert `isInstanceOf(...)` before casting and use the right identity source |
| `authenticated()` passes but JWT claims are missing | Test only supplied a mock user or token omitted claims | Use `jwt().jwt(builder -> ...)` and assert the needed claim values |
| Test with `oidcLogin()` passes but real OAuth2 callback fails | OIDC identity was only mocked | Add integration tests covering the OAuth2/OIDC flow and handlers |
| HTTP Basic test passes but token type differs from expected | The project's `AuthenticationProvider` returns a custom token type | Check the provider design; do not hardcode `UsernamePasswordAuthenticationToken` if it is not the contract |
| Checking `getCredentials()` fails after login | Spring Security may erase credentials after authentication | Do not require the password to remain in `Authentication` when that is not a requirement |
| Comparing full `getDetails()` fails across environments | Details hold addresses, sessions, or request metadata | Assert stable, security-relevant properties |
| Reading `SecurityContextHolder` after `perform()` returns empty | Filter chain cleared the context at the end of the request | Use `andExpect(authenticated().withAuthentication(...))` |
| Test stays green even when endpoint is unprotected | `MockMvc` does not have the Spring Security filter chain attached | Use `@AutoConfigureMockMvc` or `.apply(springSecurity())` appropriately |

Type checks should generally be paired with **at least one business attribute**: `sub`/`tenant_id` for JWT, username for Basic, email/subject for OIDC, or `tenantId` for a custom principal. Checking only the token class can miss cases where **another user's** identity was injected into the request.

## 10. Why Not Read `SecurityContextHolder` After `perform()`?

Spring Security is responsible for populating `SecurityContext` during request processing and typically clears it from the thread after the filter chain finishes. Therefore:

```java
mockMvc.perform(get("/api/me").with(user("mai")));

// Avoid asserting the request result this way:
Authentication a = SecurityContextHolder.getContext().getAuthentication();
```

The object `a` on the test thread is not a reliable source for asserting the `Authentication` of the request that just completed. Attach your assertion to `MvcResult`:

```java
mockMvc.perform(get("/api/me").with(user("mai")))
       .andExpect(authenticated().withAuthentication(auth ->
           assertThat(auth.getName()).isEqualTo("mai")));
```

If you need to prove that a session remains valid after login, write a test **on a subsequent request** that passes back the corresponding session/cookie or token. `withAuthentication(...)` only checks the request currently under test; it does not prove that the context was persisted.

## 11. The Equivalent Approach on Reactive with `WebTestClient`

`SecurityMockMvcResultMatchers.authenticated().withAuthentication(...)` is only for **Servlet/MockMvc**. WebFlux stores the security context in the reactive stream, typically accessed via `ReactiveSecurityContextHolder`, so the Servlet matcher cannot be used directly.

For WebFlux, `spring-security-test` provides utilities such as `SecurityMockServerConfigurers.mockUser()`, `mockJwt()`, and `@WithMockUser` support. You can assert status and response using `WebTestClient`, for example with a Reactive endpoint that returns the username:

```java
// static import SecurityMockServerConfigurers.mockUser

webTestClient.mutateWith(mockUser("mai").roles("USER"))
             .get().uri("/api/me")
             .exchange()
             .expectStatus().isOk()
             .expectBody()
             .jsonPath("$.username").isEqualTo("mai");
```

If you want to prove that the principal inside WebFlux has a specific type, write a test at the controller/service layer or expose a needed attribute through the response and assert it with `expectBody()`. On a Reactive resource server, `mockJwt()` still only provides a mocked JWT; to verify the decoder and JWT signature, write an integration test running a real Bearer token through Reactive security.

## 12. Hands-On Exercise and Completion Criteria

Add tests for the following scenarios in the sample application:

1. **Basic:** send `httpBasic("mai", "secret")`, assert HTTP `200`, `Authentication` is `UsernamePasswordAuthenticationToken`, and the principal is `UserDetails` with username `mai`.
2. **Wrong password:** send `httpBasic("mai", "wrong")`, assert HTTP `401` and `unauthenticated()`. Explain why `withAuthentication(...)` is not used in this case.
3. **Authorization:** send `user("mai").roles("USER")` to `/api/admin`, assert HTTP `403` while the identity is still recognized as `mai`'s `UsernamePasswordAuthenticationToken`.
4. **JWT:** use `jwt()` to set `sub=account-42`, `tenant_id=tenant-a`, and authority `SCOPE_report:read`; verify `JwtAuthenticationToken`, both claims, and the `/api/reports` status.
5. **Custom principal:** create `TenantPrincipal("mai", "tenant-a")`, pass it with the `authentication(...)` request post-processor, and assert `tenantId` inside `withAuthentication(...)`. Then change `tenant-a` to another value to verify the test catches the mismatch.

An exercise solution meets expectations when the learner distinguishes **Authentication type** from **principal type**, asserts the exact data required by the security policy, does not confuse HTTP status with authentication state, and clearly states which cases rely on mocked data.

## Official References

- [Spring Security — Testing Spring MVC and MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Security Result Matchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Running a Test as a User](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security — Testing OAuth2, OIDC and JWT](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
