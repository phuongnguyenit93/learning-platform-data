# Distinguishing Authenticated Users Who Are Forbidden Access

## 1. Meaning of an Authenticated Request Receiving 403

In Spring Security, **authentication** answers the question "who is this request?", while **authorization** answers the question "is this identity allowed to perform the requested action?". The two stages are related but not identical.

A user can log in successfully and be fully recognized by Spring Security, yet still be denied access to an administrative resource. For example, account `mai` with `ROLE_USER` calls `/api/admin/report`, whereas the endpoint requires `ROLE_ADMIN`. The typical outcome is:

- HTTP status: `403 Forbidden`.
- Security state: the request still has an authenticated `Authentication`.
- Identity: username is still `mai`.
- Current authorities: `ROLE_USER`, without `ROLE_ADMIN`.

This is an essential scenario to test in the **SPRING_SECURITY_TESTING** module. Learners use `spring-security-test` to verify authentication, authorization, and HTTP protection on Servlet and Reactive applications, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC.

This lesson in the **Result Assertions** chapter focuses on proving that a request was denied **after the identity was already authenticated**. We will combine status `403` with `authenticated()`, username, roles/authorities, and appropriate response checks.

## 2. Distinguishing Authentication Failure from Access Denied

### 2.1. Two Error Categories Take Two Different Processing Paths

At the Servlet layer, Spring Security uses `ExceptionTranslationFilter` to turn security exceptions into HTTP responses. Two main groups of scenarios:

| Scenario | Identity State | Typical Handling Component | Typical Response |
| --- | --- | --- | --- |
| No credentials to enter a protected resource | Anonymous | `AuthenticationEntryPoint` | `401` or login redirect |
| Wrong credentials or invalid token | No valid `Authentication` created | Authentication mechanism and entry point | Usually `401` |
| Authenticated but missing role/authority | Authenticated | `AccessDeniedHandler` | Usually `403` |
| Authenticated but missing JWT scope | Authenticated | Authorization and access-denied handling | Usually `403` |
| Authenticated but missing CSRF token | May already be Authenticated | `CsrfFilter` and access-denied handling | Usually `403` |
| Remember-me does not satisfy fully authenticated | Remember-me | Entry point may require stronger authentication | `401`, redirect, or config-dependent response |

`AuthenticationEntryPoint` initiates an authentication mechanism when a request lacks a qualifying identity. `AccessDeniedHandler` handles access-denied situations. For a fully authenticated user, missing permissions usually lead to `403`.

### 2.2. Why 403 Alone Does Not Prove the User Is Logged In

HTTP `403` only says the server rejected the request. It does not prove on its own that the cause was a missing role. For example:

- `CsrfFilter` can reject a `POST` request missing a CSRF token.
- A custom filter can send `403` before URL authorization is evaluated.
- The application might configure a custom handler for anonymous requests.
- Some authorization setups intentionally hide resources with `403`.

Therefore, if the goal is to test "an authenticated user lacking permission", combine:

```java
.andExpect(status().isForbidden())
.andExpect(authenticated().withUsername("mai"))
```

If the policy involves roles, add `withRoles(...)`; if it involves scopes or permissions, add `withAuthorities(...)` or inspect the authority set via `withAuthentication(...)`.

### 2.3. Comparing 401, 403, and Anonymous

| Request | HTTP Assertion | Security Assertion | Conclusion |
| --- | --- | --- | --- |
| No credentials calling an API requiring login | `isUnauthorized()` in Basic/Bearer APIs | `unauthenticated()` | No valid identity |
| Regular user calling admin endpoint | `isForbidden()` | `authenticated().withRoles("USER")` | Authenticated, missing role |
| Valid JWT missing scope | `isForbidden()` | `authenticated()` and check present scopes | Authenticated, missing authority |
| User with matching permission | `isOk()` | `authenticated().withRoles("ADMIN")` | Authenticated and permitted |
| Anonymous calling `permitAll()` endpoint | May be `isOk()` | `unauthenticated()` | Public endpoint, login not required |

With form login, an anonymous request may receive a `302` redirect instead of `401`. Determine expected responses according to your application's `SecurityFilterChain` and `AuthenticationEntryPoint`.

## 3. Setting Up the Servlet Example with MockMvc

### 3.1. Dependencies and Test Configuration

A Spring Boot Servlet application needs `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-test`, and the security test dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Integration test setup:

```java
@SpringBootTest
@AutoConfigureMockMvc
class AuthorizationDenialTest {

    @Autowired
    MockMvc mockMvc;
}
```

`@AutoConfigureMockMvc` integrates the application's servlet filter chain. If you build `MockMvc` manually with `MockMvcBuilders.webAppContextSetup(context)`, apply `.apply(springSecurity())`. If the filter chain is not involved, test results may fail to reflect actual security policies.

Common static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

The examples omit routine imports. Depending on the snippet, you will need `Authentication`, `GrantedAuthority`, `SimpleGrantedAuthority`, `HttpStatus`, `HttpServletResponse`, `MediaType`, `JwtAuthenticationToken`, and the corresponding Spring/JUnit classes.


### 3.2. Controller and Policy

Suppose the API has a profile endpoint and an admin endpoint:

```java
@RestController
@RequestMapping("/api")
class ReportController {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/admin/report")
    String adminReport() {
        return "admin-report";
    }
}
```

Policy:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
}
```

Demo accounts:

```java
@Bean
UserDetailsService users() {
    return new InMemoryUserDetailsManager(
        User.withUsername("mai")
            .password("{noop}secret")
            .roles("USER")
            .build(),
        User.withUsername("quantri")
            .password("{noop}secret")
            .roles("ADMIN")
            .build()
    );
}
```

`{noop}` is only for demo data. Real applications need an appropriate `PasswordEncoder`. The `hasRole("ADMIN")` rule checks for the `ROLE_ADMIN` authority.

## 4. Testing an Authenticated User Missing a Role

### 4.1. Using the `user()` Request Post-Processor

`user("mai").roles("USER")` creates an authenticated test identity. When calling an endpoint requiring `ADMIN`, the request is denied:

```java
@Test
void ordinaryUserIsAuthenticatedButCannotReadAdminReport() throws Exception {
    mockMvc.perform(get("/api/admin/report")
                .with(user("mai").roles("USER")))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withRoles("USER"));
}
```

This test verifies three independent facts:

1. The endpoint rejects the request with HTTP 403.
2. Spring Security still recognizes user `mai`.
3. The user has role `USER`, not the `ADMIN` role required by the policy.

This is an authorization test; it does not verify passwords because `user()` injects a mock identity into the request.

### 4.2. Using `@WithMockUser`

When multiple requests in a test method need the same user, `@WithMockUser` can make setup cleaner:

```java
@Test
@WithMockUser(username = "mai", roles = "USER")
void mockUserRemainsAuthenticatedWhenAuthorizationFails() throws Exception {
    mockMvc.perform(get("/api/admin/report"))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withRoles("USER"));
}
```

`@WithMockUser` sets up the test `SecurityContext` before the test runs. The matcher on the request result proves the mock identity was used during the `MockMvc` call. It does not test actual login processing or credential verification.

### 4.3. Comparing with an Authorized User

```java
@Test
void adminCanReadAdminReport() throws Exception {
    mockMvc.perform(get("/api/admin/report")
                .with(user("quantri").roles("ADMIN")))
           .andExpect(status().isOk())
           .andExpect(authenticated()
                   .withUsername("quantri")
                   .withRoles("ADMIN"))
           .andExpect(content().string("admin-report"));
}
```

The passing test acts as a control for the denied test. If both the regular user and admin tests return 403, the role, filter chain, or matcher configuration may be wrong.

## 5. Checking Authorities and Scopes Instead of Roles Only

Not every policy uses roles. Resource servers commonly use scopes such as `SCOPE_report:read`; business applications may use permissions like `document:approve`.

Suppose an endpoint requires:

```java
.requestMatchers("/api/reports").hasAuthority("SCOPE_report:read")
```

Mocked JWT having only the write scope:

```java
@Test
void authenticatedJwtWithoutReadScopeIsForbidden() throws Exception {
    mockMvc.perform(get("/api/reports")
                .with(jwt()
                    .jwt(token -> token.subject("account-42"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_report:write"))))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication)
                       .isInstanceOf(JwtAuthenticationToken.class);
               assertThat(authentication.getAuthorities())
                       .extracting(GrantedAuthority::getAuthority)
                       .contains("SCOPE_report:write")
                       .doesNotContain("SCOPE_report:read");
           }));
}
```

Here `jwt()` creates a mocked `JwtAuthenticationToken`. The test verifies authorization after the JWT identity is established; it does not verify the token's signature, issuer, audience, or expiration. If you need to test the decoder/validator, write an integration test sending a Bearer token through the resource server.

If an endpoint uses a custom permission, assert the full authority:

```java
@Test
void authenticatedUserWithoutApprovePermissionIsForbidden() throws Exception {
    mockMvc.perform(post("/api/documents/42/approve")
                .with(user("mai").authorities(
                    new SimpleGrantedAuthority("document:read")))
                .with(csrf()))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertThat(authentication.getName()).isEqualTo("mai");
               assertThat(authentication.getAuthorities())
                       .extracting(GrantedAuthority::getAuthority)
                       .contains("document:read")
                       .doesNotContain("document:approve");
           }));
}
```

This example assumes the `POST` endpoint has a `hasAuthority("document:approve")` rule. The CSRF token is included so the test focuses on authorization; omit `.with(csrf())` in a separate test if you intentionally want to test CSRF.

## 6. Distinguishing Access Denied from CSRF Rejection

A `POST` request can be blocked before Spring Security evaluates roles/authorities due to a missing CSRF token. Thus, two tests can both receive status 403 while testing different things.

### 6.1. Missing Role with a Valid CSRF Token

```java
@Test
void userWithValidCsrfButWithoutAdminRoleGets403() throws Exception {
    mockMvc.perform(post("/api/admin/rebuild")
                .with(user("mai").roles("USER"))
                .with(csrf()))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withRoles("USER"));
}
```

Here the CSRF token is valid, so the request proceeds to the authorization step. The policy requires `ADMIN`, but the user only has `USER`.

### 6.2. Having the Role but Missing the CSRF Token

```java
@Test
void adminWithoutCsrfTokenIsRejected() throws Exception {
    mockMvc.perform(post("/api/admin/rebuild")
                .with(user("quantri").roles("ADMIN")))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("quantri")
                   .withRoles("ADMIN"));
}
```

Here the user holds the right role, yet the request can still be rejected by `CsrfFilter` due to the missing token. This is not evidence that the `ADMIN` role lacks permission; it proves the CSRF protection layer is active.

When investigating a 403 test, ask:

- Does the request have an authenticated identity?
- Which authority does the URL rule or method security require?
- Did the CSRF filter or a custom filter block the request earlier?
- Is there a custom `AccessDeniedHandler` altering the status/body?

## 7. Checking Authorization in Method Security

Authorization can be placed on URLs or directly on methods. Service example:

```java
@Service
class ReportService {

    @PreAuthorize("hasRole('ADMIN')")
    public String generateAdminReport() {
        return "admin-report";
    }
}
```

The application must enable method security:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

When a controller calls the service and the user lacks the role, the exception from method security is typically translated into HTTP 403 by the Spring Security filter chain:

```java
@Test
@WithMockUser(username = "mai", roles = "USER")
void methodSecurityDeniesUserButKeepsAuthentication() throws Exception {
    mockMvc.perform(get("/api/admin/report"))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withRoles("USER"));
}
```

This test requires the controller to actually invoke `ReportService.generateAdminReport()` and the filter chain to be integrated. If you test the service directly instead of via MockMvc, assert the access-denied exception corresponding to your Spring Security version rather than expecting an HTTP status.

In Spring Security 6+, method security typically uses `@EnableMethodSecurity`; the older `@EnableGlobalMethodSecurity` configuration has been superseded. Match the API to your project's version.

## 8. Remember-Me and Fully Authenticated Cases

An easily overlooked nuance: "authenticated" does not always mean "fully authenticated". Spring Security distinguishes anonymous, remember-me, and fully authenticated states via `AuthenticationTrustResolver`.

- `authenticated()` in result matchers confirms the request has an `Authentication` considered authenticated, not anonymous.
- The `fullyAuthenticated()` rule requires a fully authenticated identity and excludes remember-me authentication.
- A sensitive endpoint might require the user to log in again or perform stronger authentication, even while a remember-me session still permits access to regular endpoints.

Policy example:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/account/**").authenticated()
    .requestMatchers("/payments/confirm").fullyAuthenticated()
    .anyRequest().permitAll()
)
```

Do not use a single `authenticated()` test to conclude that a `fullyAuthenticated()` endpoint will grant access. Create a test with the proper `Authentication`/remember-me type and assert the status per the policy. When a request is denied because it only has remember-me, the framework may trigger re-authentication through an entry point rather than treating it like a regular user missing a role.

## 9. Checking `AccessDeniedHandler` and Error Responses

When a request is authenticated but lacks permission, `AccessDeniedHandler` can return 403 with a custom error body. Example API handler writing JSON:

```java
http.exceptionHandling(exceptions -> exceptions
    .accessDeniedHandler((request, response, exception) -> {
        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.getWriter().write("""
            {"code":"ACCESS_DENIED","message":"Insufficient permission"}
            """);
    })
);
```

A test can verify both the identity and the response contract:

```java
@Test
@WithMockUser(username = "mai", roles = "USER")
void accessDeniedResponseIncludesStableErrorCode() throws Exception {
    mockMvc.perform(get("/api/admin/report")
                .accept(MediaType.APPLICATION_JSON))
           .andExpect(status().isForbidden())
           .andExpect(authenticated().withUsername("mai"))
           .andExpect(content().contentTypeCompatibleWith(
                   MediaType.APPLICATION_JSON))
           .andExpect(jsonPath("$.code").value("ACCESS_DENIED"));
}
```

The handler snippet is illustrative and should be adapted to how your application writes responses. The default `AccessDeniedHandler` does not automatically produce JSON with a `code` field like above. Only assert the body after a custom handler is configured.

## 10. JWT, OAuth2, and OIDC: Identity Can Be Valid Without Sufficient Authority

### 10.1. Valid JWT Missing Scope

In a resource server, scopes are usually mapped to authorities with the `SCOPE_` prefix. If an endpoint requires `SCOPE_report:read`, a token carrying only `SCOPE_report:write` can be authenticated yet denied by authorization.

When using `jwt()` in MockMvc, tests can assert:

- Status is 403.
- `Authentication` is `JwtAuthenticationToken`.
- Subject matches the mocked token.
- Available scopes do not include the scope required by the endpoint.

### 10.2. OAuth2/OIDC Login Missing Mapped Role or Claim

With OAuth2 Login, the principal can be an `OAuth2User`; with OIDC Login, the principal is typically an `OidcUser`. The application may map groups/claims from the provider into authorities. If the mapping lacks the `ADMIN` group, the user logs in successfully yet is not permitted to open admin features.

Tests using `oauth2Login()` or `oidcLogin()` can construct mocked principals and authorities to verify rules. Assert `OAuth2AuthenticationToken`/principal along with the required authorities when that is part of the requirement. These post-processors do not verify the authorization code flow or real tokens from a provider.

## 11. Reactive: Testing Forbidden Users with `WebTestClient`

`SecurityMockMvcResultMatchers` is only for Servlet/MockMvc. With WebFlux, use `WebTestClient` and `SecurityMockServerConfigurers`:

```java
webTestClient.mutateWith(mockUser("mai").roles("USER"))
             .get().uri("/api/admin/report")
             .exchange()
             .expectStatus().isForbidden();
```

This snippet assumes the Reactive endpoint requires the `ADMIN` role and `WebTestClient` is configured with Spring Security Reactive. `mockUser()` creates an authenticated test identity; status 403 shows the request was not allowed.

`WebTestClient` has no direct result matcher equivalent to MockMvc's `authenticated()`. If you need to inspect identity/authorities under a Reactive policy, you can:

- Test the logic of `ReactiveAuthorizationManager` or method security at the appropriate layer.
- Create a test-specific `ServerAccessDeniedHandler` to observe needed metadata in the test context.
- Use a test-only diagnostic endpoint to verify `ReactiveSecurityContextHolder`, without exposing that sensitive endpoint in production.

For Reactive JWT, `mockJwt()` also creates a mocked `Authentication`. To verify the decoder and real tokens, write a separate test running through the Reactive resource server.

## 12. Assertion Matrix for Denied Cases

| Goal | Request Post-Processor / Setup | Key Assertions |
| --- | --- | --- |
| Anonymous blocked from API | No user/token added | `status().isUnauthorized()` and `unauthenticated()` (for Basic/Bearer APIs) |
| User with `USER` role blocked from admin | `user("mai").roles("USER")` | `isForbidden()` and `authenticated().withRoles("USER")` |
| User missing authority | `user(...).authorities(...)` | `isForbidden()` and `withAuthorities(...)`/`withAuthentication(...)` |
| JWT missing scope | `jwt()` with a different scope than required | `isForbidden()` and inspect `JwtAuthenticationToken` |
| `POST` missing CSRF | Valid identity, no `.with(csrf())` | `isForbidden()` and identity matcher if applicable |
| `POST` with authority and CSRF | Identity with permission and `.with(csrf())` | Success status and `authenticated()` |
| Remember-me not meeting fully authenticated | Remember-me `Authentication` | Status/redirect per entry point and policy |
| Method security denies | `@WithMockUser` lacking role | `isForbidden()` and username/role |

When testing a denial case, identify **which layer rejected the request**. The same 403 status can come from URL authorization, method security, CSRF, or a custom filter. Asserting the current identity and authorities narrows down the cause.

## 13. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `403` yet `unauthenticated()` fails | The request has an authenticated identity | Use `authenticated()` and check authorities |
| Only asserting `isForbidden()` | Does not establish identity or reason for denial | Add username, role/authority, and response assertions |
| Using `withRoles("ROLE_USER")` | Confusing role name with full authority | Use `withRoles("USER")`; `ROLE_USER` belongs in `withAuthorities(...)` |
| Mock JWT denied even though token has scope | Generated authority does not match policy | Check the `SCOPE_` prefix and mapping converter |
| `POST` returns 403 even though user has the role | Missing or invalid CSRF token | Add `.with(csrf())` when testing business authorization |
| `@WithMockUser` does not test real login | Annotation pre-builds `Authentication` | Write credential/HTTP token tests passing through the authentication filter |
| Method security has no effect in tests | `@EnableMethodSecurity` not enabled or controller does not call the secured bean | Check configuration and actual call path |
| WebFlux test uses MockMvc matchers | Wrong Servlet API used | Use `WebTestClient` and Reactive utilities |

## 14. Hands-On Exercise

Using the admin and report APIs from this lesson, complete the following:

1. Create a test where user `mai` with `ROLE_USER` calls `/api/admin/report`; assert status 403, username `mai`, and role `USER`.
2. Create a test where user `quantri` has `ROLE_ADMIN`; assert a request to the same endpoint returns 200.
3. Create an endpoint requiring `SCOPE_report:read`; send a mocked JWT having only `SCOPE_report:write` and assert 403 while `Authentication` remains a `JwtAuthenticationToken`.
4. Create a `POST` endpoint requiring role `ADMIN`. Compare a test with an `ADMIN` user missing a CSRF token against a test with a `USER` user who has a CSRF token. Explain why the two requests are rejected at different protection layers.
5. Enable method security with `@PreAuthorize("hasRole('ADMIN')")`; verify that the service is denied and the controller translates the outcome into HTTP 403.
6. Try the `fullyAuthenticated()` policy with a remember-me state and explain why `authenticated()` is insufficient to describe that policy.
7. With WebFlux, use `mockUser("mai").roles("USER")` to call an endpoint requiring `ADMIN` and assert 403 with `WebTestClient`.

**Completion criteria:** The learner proves that a denied request can still carry an authenticated identity; distinguishes missing permissions from anonymous access and CSRF; picks the right matcher for roles, authorities, or tokens; and explains the differences between Servlet and Reactive.

## Official References

- [Spring Security — Exception Translation](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Security MockMvc Result Matchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
