# `withUsername`, `withRoles`, and Checking Authorities with the Right API

## 1. Lesson Objective

When writing security tests, verifying that a request is authenticated is only the first step. A user might log in successfully, yet the system could assign the wrong account name, mistakenly grant the `ADMIN` role, or omit the `SCOPE_report:read` authority. Such mistakes can cause endpoints to return results outside the intended policy.

In the **SPRING_SECURITY_TESTING** module, we verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. The **Result Assertions** chapter focuses on checking outcomes after a request. This lesson specifically covers three assertion groups on **Spring MVC/Servlet with `MockMvc`**:

- `authenticated().withUsername(...)`: checks the user's identity.
- `authenticated().withRoles(...)`: checks the list of roles using the standard `ROLE_` prefix.
- `authenticated().withAuthorities(...)`: checks full authorities, including roles, permissions, or OAuth2 scopes.

Important note: the overloads of `withAuthorities` **differ across Spring Security versions**. Choose the right API signature before copying examples into your project.

By the end of this lesson, you will be able to distinguish username, role, and authority; write assertions on both successful and denied requests; and select appropriate assertions for `@WithMockUser`, HTTP Basic, and mocked JWT/OAuth2/OIDC.

## 2. Three Related but Non-Identical Concepts

An `Authentication` typically contains a principal, an identity name, and a collection of `GrantedAuthority`:

```mermaid
flowchart TD
    A["Request Authentication"] --> B["Principal / identity name"]
    A --> C["Collection<GrantedAuthority>"]
    B --> D["withUsername(\"mai\")"]
    C --> E["ROLE_USER"]
    C --> F["SCOPE_report:read"]
    C --> G["document:approve"]
    E --> H["withRoles(\"USER\")"]
    E --> I["withAuthorities(...)"]
    F --> I
    G --> I
```

| Aspect | Typical Values | Appropriate Matcher | Notes |
| --- | --- | --- | --- |
| Account name | `mai`, `quantri`, `account-42` | `withUsername("mai")` | Not the user's display name |
| Role | `USER`, `ADMIN` | `withRoles("USER")` | The matcher adds the `ROLE_` prefix by default convention |
| Role authority | `ROLE_USER`, `ROLE_ADMIN` | `withAuthorities(...)` | Must pass the full value |
| OAuth2/JWT scope | `SCOPE_report:read` | `withAuthorities(...)` | Scopes do not automatically become roles |
| Fine-grained app permission | `document:approve` | `withAuthorities(...)` | No `ROLE_` prefix needed if the policy uses `hasAuthority` |

Under Spring Security's standard convention, `hasRole("ADMIN")` requires the `ROLE_ADMIN` authority; `hasAuthority("SCOPE_report:read")` checks for the exact string `SCOPE_report:read`. These comparisons are case-sensitive. A custom authority name may use a different prefix, as long as it matches how the application configures and creates authorities.

This distinction matters greatly when a user holds multiple authorities. For example:

```text
username: mai
authorities:
  - ROLE_USER
  - SCOPE_report:read
  - document:approve
```

This user has the `USER` role, along with a scope and a permission. Checking `withRoles("USER")` alone is not enough to prove the other two authorities were granted properly.

## 3. Setting Up `MockMvc` with Spring Security

In a Spring Boot Servlet application using `spring-boot-starter-web`, `spring-boot-starter-security`, and `spring-boot-starter-test`, add `spring-security-test` in the test scope:

```xml
<!-- Maven: version is managed by the Spring Boot BOM when present -->
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Or Gradle:

```groovy
testImplementation 'org.springframework.security:spring-security-test'
```

Common integration test configuration:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityResultTest {
    @Autowired MockMvc mockMvc;
}
```

If you construct `MockMvc` manually with `MockMvcBuilders.webAppContextSetup(context)`, call `.apply(springSecurity())` to attach the security filter chain and test `SecurityContext` support. The `ResultMatcher` instances in this lesson are for `MockMvc`; do not call them directly on WebFlux's `WebTestClient`.

Required static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

### A Sample Application

Suppose there are three endpoints: viewing your own profile, viewing an admin dashboard, and viewing reports. The controller uses `Authentication` to return the username in the first endpoint:

```java
@RestController
@RequestMapping("/api")
class ExampleController {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/admin/dashboard")
    String dashboard() {
        return "admin-dashboard";
    }

    @GetMapping("/reports")
    String reports() {
        return "reports-ready";
    }
}
```

Apply URL policies in two different styles—role and authority:

```java
@Configuration
class ExampleSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/admin/**").hasRole("ADMIN")
                    .requestMatchers("/api/reports").hasAuthority("SCOPE_report:read")
                    .requestMatchers("/api/**").authenticated()
                    .anyRequest().permitAll()
                )
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    UserDetailsService userDetailsService() {
        return new InMemoryUserDetailsManager(
                User.withUsername("mai")
                    .password("{noop}secret")
                    .authorities("ROLE_USER", "SCOPE_report:read")
                    .build()
        );
    }
}
```

The sample classes must reside within the Spring Boot application's component scan scope. Standard Java/Spring imports are omitted to keep focus on the matchers. `{noop}` is only for demo data; real applications must use an appropriate password encoding method. HTTP Basic helps distinguish tests whose credentials pass through the filter from tests that mock an identity with `user()`.

## 4. `withUsername`: The Expected Account Was Recognized

`authenticated()` only tells you that the request has an authenticated identity. `withUsername` adds the requirement that **this identity must have the expected name**:

```java
@Test
void basicAuthShouldIdentifyMai() throws Exception {
    mockMvc.perform(get("/api/me")
                .with(httpBasic("mai", "secret")))
           .andExpect(status().isOk())
           .andExpect(authenticated().withUsername("mai"))
           .andExpect(jsonPath("$.username").value("mai"));
}
```

If the system mistakenly resolves a different principal, the username check catches the bug even when the response still returns `200`. The `jsonPath` check cross-verifies the JSON payload returned by the controller to the client.

When the username is pre-populated via `@WithMockUser`, the meaning differs:

```java
@Test
@WithMockUser(username = "mai", roles = "USER")
void mockIdentityShouldMatchUsername() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isOk())
           .andExpect(authenticated().withUsername("mai"));
}
```

This test proves the endpoint handles the **mock identity** supplied by Spring Security Test properly; it does not test password verification. When you need to verify the real HTTP Basic path, use `httpBasic(...)` as in the previous example.

Further distinction:

- `withUsername("mai")` checks the username associated with the principal in the test result.
- `withAuthenticationName("mai")` checks `Principal.getName()` on the `Authentication` via the matcher API. This is useful when you need to verify the name field resolved by a specific authentication type.
- Do not equate username with full name, email, or employee ID if your application's principal uses a different field as its identifier name.

For JWT/OIDC, the `Authentication` name may be derived from `sub` or a configured claim. When you need to be certain about a specific claim, inspect the principal/token directly rather than assuming the `email` claim is the username.

## 5. `withRoles`: Verifying Roles and the `ROLE_` Prefix

A role is modeled as a `GrantedAuthority`. By default, Spring Security uses the `ROLE_` prefix; the `withRoles` method **automatically prepends** this prefix to the roles passed in.

```java
@Test
void adminRoleShouldAllowDashboard() throws Exception {
    mockMvc.perform(get("/api/admin/dashboard")
                .with(user("quantri").roles("ADMIN")))
           .andExpect(status().isOk())
           .andExpect(authenticated()
                   .withUsername("quantri")
                   .withRoles("ADMIN"))
           .andExpect(content().string("admin-dashboard"));
}
```

Here `user("quantri").roles("ADMIN")` creates the `ROLE_ADMIN` authority. Hence the correct matcher is `withRoles("ADMIN")`, not `withRoles("ROLE_ADMIN")`. Adding the prefix manually easily causes a mismatch (for example, expecting `ROLE_ROLE_ADMIN`).

If a user has multiple roles:

```java
mockMvc.perform(get("/api/me")
            .with(user("linh").roles("USER", "AUDITOR")))
       .andExpect(status().isOk())
       .andExpect(authenticated()
               .withUsername("linh")
               .withRoles("USER", "AUDITOR"));
```

When roles differ by at least one entry, pass the matching expected set of roles rather than passing `withRoles("ADMIN")` just because part of the system's permissions includes the word `ADMIN`.

**Limitation to know:** `withRoles` is not an inventory tool for every authority. In Spring Security 7.x, the API documentation states that this matcher only verifies authorities starting with `ROLE_` and ignores non-role authorities. For projects mixing `ROLE_USER`, `SCOPE_report:read`, and custom permissions, use `withAuthorities(...)` or a custom assertion on `Authentication` to verify the full authority set. Do not assume mixed-authority handling is identical across versions.

## 6. `withAuthorities`: Choosing the Right Overload for Your Version

An authority is the string represented by `GrantedAuthority.getAuthority()`, such as `ROLE_USER`, `SCOPE_report:read`, or `document:approve`. Unlike `withRoles`, checking authorities requires passing **the full value**, including any prefix.

### 6.1. Example Compatible with Spring Security 6.x and 7.x

In Spring Security **6.5.x**, `AuthenticatedMatcher` exposes the overload:

```java
withAuthorities(Collection<? extends GrantedAuthority> expected)
```

Spring Security **7.x** still includes this overload. Therefore, using `List.of(new SimpleGrantedAuthority(...))` works across both lines:

```java
import java.util.List;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@Test
void reportAccessShouldHaveExactAuthorities() throws Exception {
    mockMvc.perform(get("/api/reports")
                .with(user("mai").authorities(
                        new SimpleGrantedAuthority("ROLE_USER"),
                        new SimpleGrantedAuthority("SCOPE_report:read"))))
           .andExpect(status().isOk())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withAuthorities(List.of(
                           new SimpleGrantedAuthority("ROLE_USER"),
                           new SimpleGrantedAuthority("SCOPE_report:read"))))
           .andExpect(content().string("reports-ready"));
}
```

`withAuthorities(Collection<? extends GrantedAuthority>)` compares a collection against `Authentication.getAuthorities()`. When asserting the **entire expected set of authorities**, list every authority that applies to that request. If the policy includes both a role and a scope, do not include only the role and forget the scope.

This also avoids a common compilation error on Spring Security 6.x:

```java
// Fails on Spring Security 6.5.x: no String... overload yet
// .andExpect(authenticated().withAuthorities("SCOPE_report:read"));

// Works on 6.5.x and 7.x:
.andExpect(authenticated().withAuthorities(
        List.of(new SimpleGrantedAuthority("SCOPE_report:read"))));
```

The second snippet only applies to a request whose **only** authority is `SCOPE_report:read`; if the request also carries `ROLE_USER` or other authorities, include them in the expected collection or use a partial-check strategy as in section 6.3.

### 6.2. New Overload in Spring Security 7.x

In Spring Security 7.x, the API adds:

```java
withAuthorities(String... authorities)
```

When your project uses a version that supports this overload, you can write it concisely:

```java
mockMvc.perform(get("/api/reports")
            .with(user("mai").authorities(
                    new SimpleGrantedAuthority("ROLE_USER"),
                    new SimpleGrantedAuthority("SCOPE_report:read"))))
       .andExpect(status().isOk())
       .andExpect(authenticated().withAuthorities(
               "ROLE_USER", "SCOPE_report:read"));
```

If your IDE reports that `withAuthorities(String...)` does not exist, check the actual **`spring-security-test`** version on your classpath, as you may be on the 6.x line. Do not guess the version from whatever documentation page is open in your browser; use the Javadoc matching your application's version or the version managed by the Spring Boot BOM.

Another overload, `withRoles(String rolePrefix, String[] roles)`, was introduced in Spring Security 7.0 for custom role prefixes. Do not use this overload in Spring Security 6.x; on 6.x, when the system uses authorities with a prefix other than `ROLE_`, assert them with `withAuthorities`.

### 6.3. Checking Just One Authority Among Many

Sometimes you do not want to assert **the entire collection**, but only prove that an account has a specific scope, lacks a dangerous role, or receives authorities from multiple sources. In that case, use `withAuthentication(Consumer<Authentication>)`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.security.core.GrantedAuthority;

mockMvc.perform(get("/api/reports")
            .with(user("mai").authorities(
                    new SimpleGrantedAuthority("ROLE_USER"),
                    new SimpleGrantedAuthority("SCOPE_report:read"))))
       .andExpect(status().isOk())
       .andExpect(authenticated().withAuthentication(auth -> {
           assertThat(auth.getAuthorities())
               .extracting(GrantedAuthority::getAuthority)
               .contains("SCOPE_report:read")
               .doesNotContain("ROLE_ADMIN");
       }));
```

The difference: `contains(...)` only checks that the required authority is present; `doesNotContain(...)` confirms an authority is absent. This style of assertion is useful when authorities are added dynamically or when testing specifically for privilege-escalation risks, though it does not replace checking the full set of authorities if the security contract requires an exact fixed set.

### 6.4. Role of Complex `GrantedAuthority` Implementations

`SimpleGrantedAuthority` fits roles, scopes, and permissions represented as strings. If an application builds a custom `GrantedAuthority` implementation holding complex data, `getAuthority()` might return `null`. In that situation, string comparisons alone cannot capture the whole policy; inspect the actual authority objects using `withAuthentication(...)` and an assertion tailored to that data structure.

## 7. Denied Cases Also Need Identity and Authority Checks

In many systems, two requests can both return `403` for different reasons. If `ROLE_USER` requests an admin endpoint, the user may **already be authenticated** but lack `ROLE_ADMIN`:

```java
@Test
void ordinaryUserCannotOpenAdminDashboard() throws Exception {
    mockMvc.perform(get("/api/admin/dashboard")
                .with(user("mai").roles("USER")))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withRoles("USER"));
}
```

If `/api/reports` requires `SCOPE_report:read`, a user who only has `SCOPE_report:write` is denied:

```java
@Test
void userWithoutReadScopeCannotViewReports() throws Exception {
    mockMvc.perform(get("/api/reports")
                .with(user("mai").authorities(
                        new SimpleGrantedAuthority("SCOPE_report:write"))))
           .andExpect(status().isForbidden())
           .andExpect(authenticated()
                   .withUsername("mai")
                   .withAuthorities(List.of(
                           new SimpleGrantedAuthority("SCOPE_report:write"))));
}
```

Both tests simultaneously verify the policy status and **the actual authorities of the blocked request**. If you only assert `isForbidden()`, the test does not reveal whether the request failed due to a wrong role, wrong scope, CSRF, or another filter.

Conversely, for an anonymous request:

```java
mockMvc.perform(get("/api/admin/dashboard"))
       .andExpect(status().isUnauthorized())
       .andExpect(unauthenticated());
```

With `httpBasic()` as in the sample configuration, the anonymous status is `401`. In an application using form login, unauthenticated requests are typically redirected to the login page; do not assume `401` is the outcome for every authentication mechanism.

## 8. JWT, OAuth2/OIDC: Checking the Right Fields and Authority Types

In a resource server, Spring Security commonly maps scopes to authorities with the `SCOPE_` prefix. For instance, the `report:read` scope can become the `SCOPE_report:read` authority. The `jwt()` request post-processor simulates an authenticated JWT principal:

```java
mockMvc.perform(get("/api/reports")
            .with(jwt()
                .jwt(token -> token.subject("account-42"))
                .authorities(new SimpleGrantedAuthority("SCOPE_report:read"))))
       .andExpect(status().isOk())
       .andExpect(authenticated()
               .withAuthorities(List.of(
                       new SimpleGrantedAuthority("SCOPE_report:read"))))
       .andExpect(authenticated().withAuthentication(auth -> {
           assertThat(auth).isInstanceOf(JwtAuthenticationToken.class);
           JwtAuthenticationToken jwtAuth = (JwtAuthenticationToken) auth;
           assertThat(jwtAuth.getToken().getSubject()).isEqualTo("account-42");
       }));
```

Here `/api/reports` is the endpoint from section 3's example; to run this snippet independently, the project must also include the appropriate JWT dependencies. `jwt()` simply puts a mocked token into `SecurityContext` and **does not verify signature, `iss`, `aud`, or `exp` like a real Bearer token request**. Therefore, use the matcher to verify mapped authorities and write separate test cases for JWT verification if that is a requirement.

With OAuth2/OIDC Login, `oauth2Login()` and `oidcLogin()` also create principals and authorities for testing. However, `withUsername(...)` should not be used by default to check arbitrary OIDC claims. If the requirement involves email, subject, issuer, or custom claims, use `withAuthentication(...)` to obtain the `OAuth2AuthenticationToken`/`OidcUser` and assert those values directly.

Illustrative example assuming an `/api/oidc-profile` endpoint exists and accepts an OIDC principal:

```java
mockMvc.perform(get("/api/oidc-profile")
            .with(oidcLogin().idToken(id ->
                    id.claim("email", "mai@example.test"))))
       .andExpect(status().isOk())
       .andExpect(authenticated().withAuthentication(auth -> {
           assertThat(auth.getPrincipal()).isInstanceOf(OidcUser.class);
           OidcUser principal = (OidcUser) auth.getPrincipal();
           assertThat(principal.getEmail()).isEqualTo("mai@example.test");
       }));
```

This is an extended scenario, not an endpoint of the sample controller; the URL, filters, and authorization rules must match the application under test. Mocked OIDC tests do not prove the full authorization code flow or ID Token verification against the identity provider.

## 9. Differences When Using WebTestClient in Reactive Applications

`authenticated().withUsername(...)`, `withRoles(...)`, and `withAuthorities(...)` refer to `SecurityMockMvcResultMatchers`, which belong to the Servlet processing path. Do **not** port these matchers verbatim to `WebTestClient` in Spring WebFlux.

WebFlux uses test configurers such as `SecurityMockServerConfigurers.mockUser()` and `mockJwt()`, combined with WebTestClient's HTTP and body assertions:

```java
// import static org.springframework.security.test.web.reactive.server
//     .SecurityMockServerConfigurers.mockUser;

webTestClient.mutateWith(mockUser("mai").roles("USER"))
             .get().uri("/api/me")
             .exchange()
             .expectStatus().isOk()
             .expectBody()
             .jsonPath("$.username").isEqualTo("mai");
```

This snippet assumes a Reactive `/api/me` endpoint returning JSON with a `username` field. To test authorities in Reactive logic, you can verify a response that reflects allowed permissions or test components using `ReactiveSecurityContextHolder` at the service/controller layer with the appropriate approach. `mockUser()` and `mockJwt()` only mock identity; they do not replace tests for the real authentication pipeline.

## 10. Diagnosing Errors and Designing Meaningful Assertions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `authenticated()` passes but `withUsername` fails | Logged in with a different principal than expected, or test expects the wrong name | Inspect the request's `Authentication` and actual identifier field |
| `withRoles("ROLE_ADMIN")` fails | Included the `ROLE_` prefix in the role value | Use `withRoles("ADMIN")`; assert full authorities with `ROLE_ADMIN` if needed |
| `withRoles("USER")` passes yet `SCOPE_report:read` is missing | Only checked roles, not scopes/permissions | Add `withAuthorities(...)` or a custom assertion with `withAuthentication(...)` |
| `withAuthorities("SCOPE_x")` does not compile | Using Spring Security 6.x, which lacks the `String...` overload | Use `withAuthorities(List.of(new SimpleGrantedAuthority("SCOPE_x")))` |
| Request returns `403` even though `authenticated()` passes | User is authenticated but lacks authority or is blocked by another protection layer | Check `hasRole`, `hasAuthority`, CSRF, and custom handlers |
| Mocked `jwt()` test passes but real HTTP token fails | Mock bypasses signature/claim verification by the decoder | Add a test sending a Bearer token through the filter and `JwtDecoder` |
| Matcher passes but endpoint lacks expected policy | `MockMvc` does not have the filter chain attached or test loads a different config | Integrate Spring Security with MockMvc and verify test configuration |

### Checklist When Writing a Security Result Assertion

1. **Identify the expected identity**: who the user is (`withUsername`) or which token/claim object is expected (`withAuthentication`).
2. **Identify the policy**: whether the endpoint requires a role via `hasRole` or an authority via `hasAuthority`.
3. **Choose the API matching the policy**: `withRoles` for default roles; `withAuthorities` for full authorities; a lambda when partial checks or special structures are needed.
4. **Check your version**: on Spring Security 6.x, use the collection overload of `withAuthorities`; the string overload is available in 7.x.
5. **Check status and payload separately**: `authenticated()` alone does not prove access was granted, and `status().isOk()` alone does not prove identity.

Do not compare the entire `Authentication` when the goal is just a username or a single authority. The principal may contain runtime data such as details, tokens, or session info; overly broad assertions become brittle and fail to reflect business requirements.

## 11. Practice Exercise

Starting from the sample controller, complete the following tasks:

1. Add an `quantri` account with the `ADMIN` role. Write a test that is allowed to access `/api/admin/dashboard`, checking `status().isOk()`, `withUsername("quantri")`, and `withRoles("ADMIN")` together.
2. Create a user with `ROLE_USER` and `SCOPE_report:read`. Write a test for `/api/reports` using the collection overload of `withAuthorities`; then add `document:approve` to the account and update the assertion to reflect the full set of authorities.
3. Write a test for `/api/reports` with only `SCOPE_report:write`, expecting `403` and confirming that the identity is still authenticated. Explain why checking `withRoles("USER")` would not answer the question about scope.
4. Write two equivalent assertions for Spring Security 6.x and 7.x. Point out which one uses `withAuthorities(Collection<? extends GrantedAuthority>)` and which one uses `withAuthorities(String...)`.
5. With a mocked JWT, verify `sub=account-42` and authority `SCOPE_report:read`, and explain the limitation of this test regarding JWT signature verification.

**Completion criteria:** The learner chooses the right matcher for each type of data, explains the `ROLE_` prefix, handles the overload difference between Spring Security 6.x and 7.x properly, and asserts both HTTP results and request security information.

## Official References

- [Spring Security — SecurityMockMvcResultMatchers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/result-matchers.html)
- [Spring Security 6.5 — AuthenticatedMatcher API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/servlet/response/SecurityMockMvcResultMatchers.AuthenticatedMatcher.html)
- [Spring Security 7.x — AuthenticatedMatcher API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/response/SecurityMockMvcResultMatchers.AuthenticatedMatcher.html)
- [Spring Security — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — Testing OAuth2/OIDC/JWT](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
