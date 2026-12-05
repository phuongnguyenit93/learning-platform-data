# `user()` with Username, Mock Password, and Roles

In Spring Security Testing, many tests need to answer a very specific question: **if an HTTP request is sent by user Alice with the `USER` or `ADMIN` role, will the application allow or deny it?** For Servlet applications using `MockMvc`, `SecurityMockMvcRequestPostProcessors.user(...)` lets you create an authenticated identity directly on each request. You explicitly set the username, mock password, and roles to test access rules without executing a real login for every scenario.

This is a core part of the `SPRING_SECURITY_TESTING` module: using `spring-security-test` to verify authentication, authorization, and HTTP protection. This lesson focuses on `MockMvc`'s `user(...)`; JWT/OAuth2/OIDC and Reactive testing with `WebTestClient` use mocking mechanisms suited to each application model.

## 1. Which Layer Does `user(...)` Operate At?

`user(...)` is a method on `SecurityMockMvcRequestPostProcessors`, in package:

```java
org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors
```

It returns a `RequestPostProcessor` that configures the `MockHttpServletRequest` before `MockMvc` executes the request. A simple example:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/me")
        .with(user("alice")))
    .andExpect(status().isOk());
```

The code above **assumes `/api/me` exists and accepts an authenticated user**. `user("alice")` creates an identity treated as already authenticated for that request, rather than submitting a username/password to the application's authentication mechanism. The security layer and controller can read this identity through `SecurityContext`/`Authentication` if `MockMvc` has Spring Security properly integrated.

```mermaid
flowchart LR
    A["get('/api/me').with(user('alice'))"] --> B["Creates mocked principal and Authentication"]
    B --> C["SecurityContext in MockMvc request"]
    C --> D["Spring Security evaluates access rule"]
    D --> E["Controller or access denied"]
```

**Limitation to remember:** `user(...)` does not call `AuthenticationManager`, does not look up the user in `UserDetailsService`, does not compare passwords, and does not create a real login session. This tool is suited for verifying **behavior after a user has been authenticated**.

## 2. Basic Syntax, Username, and Defaults

Use `.with(user(...))` on the request builder:

```java
mockMvc.perform(get("/api/me").with(user("alice")));

mockMvc.perform(get("/api/me")
        .with(user("bob")
            .password("mock-password")
            .roles("USER")));
```

The core options are:

| Syntax | Meaning in the test request |
| --- | --- |
| `user("alice")` | Creates a principal with username `alice` |
| `.password("mock-password")` | Sets the password value on the mocked `UserDetails`; does not validate the password |
| `.roles("USER")` | Assigns the `ROLE_USER` authority following Spring Security conventions |
| `.roles("USER", "ADMIN")` | Assigns both `ROLE_USER` and `ROLE_ADMIN` |
| `.authorities(new SimpleGrantedAuthority("report:read"))` | Assigns a specific authority without automatically prepending `ROLE_` |
| `user(existingUserDetails)` | Uses a test-prepared `UserDetails` instance as the principal |

With `user("alice")` and no further customization, Spring Security Test uses the default password `"password"` and default role `"USER"` (corresponding authority `ROLE_USER`). `alice` is still the username you pass in, not an account that must exist in the database.

Most tests should specify roles explicitly when roles determine the outcome, because readers can immediately see the purpose of the test case:

```java
// Explicitly state the sender's role.
mockMvc.perform(get("/api/reports")
        .with(user("alice").roles("REPORT_VIEWER")));
```

## 3. How Is the Username Read?

In the Servlet security model, the common structure is `SecurityContextHolder` holding a `SecurityContext`, which contains an `Authentication` and a principal. With `user("alice")`, the default principal is a Spring Security `UserDetails` object carrying the username `alice`.

A controller can retrieve this identity through several standard APIs:

```java
@RestController
class ProfileController {

    @GetMapping("/api/me")
    String currentUsername(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/principal")
    String principalName(@AuthenticationPrincipal UserDetails userDetails) {
        return userDetails.getUsername();
    }
}
```

The corresponding tests:

```java
@Test
void getUsernameFromAuthentication() throws Exception {
    mockMvc.perform(get("/api/me").with(user("alice")))
           .andExpect(status().isOk())
           .andExpect(content().string("alice"));
}

@Test
void getUsernameFromUserDetails() throws Exception {
    mockMvc.perform(get("/api/principal").with(user("bob")))
           .andExpect(status().isOk())
           .andExpect(content().string("bob"));
}
```

These assertions verify that the principal was injected into the HTTP processing flow and that the controller reads the username accurately. They **do not** verify that Alice/Bob have real accounts or valid credentials in the system.

**Note when using a custom principal:** if the application casts the principal to a custom domain class such as `CurrentAccount`, `user("alice")` with the default `UserDetails` principal may not fit. Use `user(customUserDetails)` if your custom principal implements `UserDetails`, or use `authentication(...)` with the exact principal type the system expects.

## 4. The Password in `user(...).password(...)` Is Only Mock Data

The method name `password(...)` can easily be misunderstood. The snippet below still places an **authenticated** user onto the request even though the password string is completely wrong compared to any real password:

```java
mockMvc.perform(get("/api/me")
        .with(user("alice")
            .password("a-password-that-was-never-validated")
            .roles("USER")))
    .andExpect(status().isOk());
```

A `200` result here is only valid if `/api/me` allows authenticated users. It does not prove the password above is valid because **no password matching step** is performed by `user(...)`.

Distinguish between these two scenarios:

| Test goal | How to build the request | Component under test |
| --- | --- | --- |
| Can an authenticated user view the profile? | `.with(user("alice").roles("USER"))` | `authenticated()`/role rule and controller |
| Is the username/password sent via HTTP Basic valid? | `.with(httpBasic("alice", "correct-password"))` | `BasicAuthenticationFilter` and configured authentication mechanism |
| Is a wrong password rejected by HTTP Basic? | `.with(httpBasic("alice", "wrong-password"))` | Real HTTP Basic authentication path in the test environment |

Example with HTTP Basic:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;

mockMvc.perform(get("/api/me")
        .with(httpBasic("alice", "wrong-password")))
    .andExpect(status().isUnauthorized());
```

The `401` assertion above **depends on configuration**: the application must enable HTTP Basic and have a test provider/user that rejects the given password. Using only `user(...)`, tests cannot detect `PasswordEncoder` bugs, locked accounts, invalid login credentials, or `UserDetailsService` lookup failures.

Do not place real user passwords into test fixtures. With `user(...).password(...)`, any non-sensitive placeholder value is sufficient for testing post-authentication behavior. If business requirements call for verifying real authentication, write dedicated tests for `AuthenticationProvider` or the corresponding HTTP Basic/form login flow.

## 5. `roles` and `authorities` Are Not Synonymous

Spring Security typically stores granted permissions as `GrantedAuthority` instances. By convention, a role is represented as an authority prefixed with `ROLE_`:

```java
// Produces a GrantedAuthority named ROLE_ADMIN.
user("manager").roles("ADMIN");

// Produces two GrantedAuthorities: ROLE_USER and ROLE_ADMIN.
user("manager").roles("USER", "ADMIN");

// Explicit authority, keeping the exact name report:read.
user("analyst").authorities(
    new SimpleGrantedAuthority("report:read"));
```

Because `.roles(...)` automatically prepends `ROLE_`, writing `.roles("ROLE_ADMIN")` is **incorrect** in this API. When you already have an authority named `ROLE_ADMIN` or `report:read`, pass it directly to `.authorities(...)` to preserve the exact string.

| Request setup | Actual authority | Matching rule |
| --- | --- | --- |
| `user("alice").roles("USER")` | `ROLE_USER` | `hasRole("USER")` or `hasAuthority("ROLE_USER")` |
| `user("alice").roles("ADMIN")` | `ROLE_ADMIN` | `hasRole("ADMIN")` or `hasAuthority("ROLE_ADMIN")` |
| `user("alice").roles("USER", "ADMIN")` | `ROLE_USER`, `ROLE_ADMIN` | `hasAnyRole("USER", "ADMIN")` |
| `user("alice").authorities(new SimpleGrantedAuthority("report:read"))` | `report:read` | `hasAuthority("report:read")` |

By default convention, `hasRole("ADMIN")` checks for the `ROLE_ADMIN` authority, whereas `hasAuthority("ADMIN")` looks for the exact authority `ADMIN`. If the system configures a custom role prefix, align your test conventions with the application configuration instead of assuming every project uses `ROLE_`.

A common mistake is testing only with `ADMIN`, seeing `200`, and concluding the endpoint is protected. To confirm an authorization rule, you must test at least one request **without the required permission** and verify that it is denied.

## 6. Practical MockMvc Example: `USER`, `ADMIN`, and Anonymous Requests

Suppose a Spring Boot application has two endpoints: `/api/me` requires authentication; `/api/admin/reports` allows only the `ADMIN` role. Servlet Spring Security configuration:

```java
@Configuration
@EnableWebSecurity
class HttpSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .requestMatchers("/api/me").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class IdentityController {

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/admin/reports")
    String adminReport() {
        return "admin-allowed";
    }
}
```

With Spring Boot, we boot the test application and let the Spring Security filter chain process the requests:

```java
@SpringBootTest
@AutoConfigureMockMvc
class IdentitySecurityTest {

    @Autowired MockMvc mockMvc;

    @Test
    void anonymousCannotReadProfile() throws Exception {
        mockMvc.perform(get("/api/me").with(anonymous()))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void normalUserCanReadProfile() throws Exception {
        mockMvc.perform(get("/api/me")
                    .with(user("alice").password("unused").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void normalUserCannotReadAdminReports() throws Exception {
        mockMvc.perform(get("/api/admin/reports")
                    .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadAdminReports() throws Exception {
        mockMvc.perform(get("/api/admin/reports")
                    .with(user("root").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin-allowed"));
    }
}
```

To use the tests above, include the appropriate imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
```

Expected results under the **HTTP Basic configuration in the example**:

| Request | Supplied identity | Result | Reason |
| --- | --- | --- | --- |
| `GET /api/me` | Anonymous | `401` | Unauthenticated; HTTP Basic requires login |
| `GET /api/me` | Alice, `ROLE_USER` | `200`, body `alice` | Authenticated |
| `GET /api/admin/reports` | Alice, `ROLE_USER` | `403` | Authenticated but missing `ROLE_ADMIN` |
| `GET /api/admin/reports` | Root, `ROLE_ADMIN` | `200`, body `admin-allowed` | Access permitted |

**Distinguishing `401` and `403`:** unauthenticated requests typically receive `401` with HTTP Basic. Authenticated requests lacking permission typically receive `403`. If the application uses form login or a different `AuthenticationEntryPoint`, anonymous requests may be redirected (`302`) instead of `401`. Do not assume one fixed status code across all configurations.

The example uses `GET` to focus on identity and roles. If changed to `POST`, `PUT`, `PATCH`, or `DELETE`, CSRF must also be considered: even a user with `ROLE_ADMIN` can receive `403` due to a missing CSRF token. In that case, use `.with(csrf())` in authorization tests and add a missing-token test case to verify CSRF protection separately.

### Requirements for Tests to Reflect Spring Security Configuration

In a Maven project, add the test dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

`@AutoConfigureMockMvc` in Spring Boot typically configures `MockMvc` with the application's filters. If constructing `MockMvc` manually, the common setup is:

```java
MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

`springSecurity()` resides in `SecurityMockMvcConfigurers` and can be statically imported from `org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity`. If a controller is built using only `standaloneSetup(...)` without integrating the security filter, a `200` response is not enough to prove the application checked authentication and permissions. Likewise, `@AutoConfigureMockMvc(addFilters = false)` is unsuitable for evaluating HTTP security rules through the filter chain.

## 7. Using `user(UserDetails)` When Specific Principal Attributes Are Needed

Not every endpoint only reads `Authentication.getName()`. Some applications read the principal for account status or data used in authorization decisions. When you need precise control over the supplied `UserDetails`, create a fixture in the test:

```java
UserDetails reportViewer = User.withUsername("minh")
        .password("test-only-password")
        .authorities("report:read")
        .build();

mockMvc.perform(get("/api/reports")
        .with(user(reportViewer)));
```

Here `User` is `org.springframework.security.core.userdetails.User`, not an application database entity. `user(reportViewer)` **does not call** `UserDetailsService.loadUserByUsername("minh")` and does not check the password in the fixture. It uses the supplied values to build the request identity.

If a project-defined `UserDetails` includes extra fields such as `accountId`, the controller can read them via `@AuthenticationPrincipal`. For the test to be valid, the mocked principal class must match the exact type expected by the controller. When testing a custom `Authentication` that cannot be represented by `UserDetails`, `authentication(authentication)` or `securityContext(context)` is a better fit.

**What makes `user(UserDetails)` distinct:** it is a way to control the principal injected into the request, not a guarantee that those attributes were loaded or verified through the application's real login mechanism.

## 8. Scope of `user(...)` and Differences from `@WithMockUser`

When the same test needs to compare multiple roles, `.with(user(...))` states the intent clearly right on each request:

```java
@Test
void compareUserAndAdmin() throws Exception {
    mockMvc.perform(get("/api/admin/reports")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());

    mockMvc.perform(get("/api/admin/reports")
                .with(user("root").roles("ADMIN")))
            .andExpect(status().isOk());
}
```

The identity from `.with(user(...))` is prepared for **that specific request**; it does not alter global settings for other tests, create a persistent login session, or write users to the database. If `MockMvc.defaultRequest(...)` is configured with a default post-processor, an identity may appear across multiple requests due to **test suite configuration**; do not interpret that as the result of production session persistence.

Spring Security Test also provides the `@WithMockUser` annotation:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void useMethodLevelIdentity() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isOk())
           .andExpect(content().string("alice"));
}
```

`@WithMockUser` creates a default `SecurityContext` at **test method** or **test class** scope through the Spring Security Test execution listener. `.with(user(...))` creates the identity directly on **a single request**, which is very convenient when using different users within the same test method. Both create mock data for the security context, so neither verifies real passwords.

| Scenario | Typically suitable option |
| --- | --- |
| The whole test method uses one identity | `@WithMockUser` |
| Need to test Alice and Admin in the same method | `.with(user(...))` on each `perform(...)` |
| Controller needs a custom `UserDetails` | `.with(user(customUserDetails))` if principal type matches |
| Need to test `AuthenticationProvider` and password encoder | Send real credentials through the enabled authentication mechanism |

`anonymous()` helps test unauthenticated behavior, even in tests that have a default identity. When testing anonymous state, ensure the request does not actually receive an identity from default configuration, a session, or a previously prepared security context.

## 9. Common Mistakes and How to Verify Them

### Mistake 1: Treating `password("wrong")` as a wrong-password test

```java
// Not a wrong-password login test!
mockMvc.perform(get("/api/me")
        .with(user("alice").password("wrong").roles("USER")))
    .andExpect(status().isOk());
```

`200` only reflects that the request was given an authenticated identity and the endpoint allowed it. To test a wrong password, send credentials via form login, HTTP Basic, or whichever authentication mechanism the application actually uses.

### Mistake 2: Confusing `roles` with `authorities`

```java
// The hasRole("ADMIN") rule checks ROLE_ADMIN.
user("alice").roles("ADMIN");

// The hasAuthority("report:read") rule checks report:read.
user("alice").authorities(
    new SimpleGrantedAuthority("report:read"));
```

When `hasRole("ADMIN")` is denied even though the fixture contains `"ADMIN"`, it usually relates to how `GrantedAuthority` is represented or how the prefix is configured. Inspect the actual authority string rather than guessing whether to add or strip `ROLE_`.

### Mistake 3: Testing only the allowed case

If only the `ADMIN` test gets `200`, you do not yet know whether `USER` or anonymous requests are blocked. Every important rule should have at least one **allowed** case and one **denied** case, with identity/roles explicitly stated.

### Mistake 4: Bypassing the filter chain or method security

`@PreAuthorize`, `@PostAuthorize`, and method-level rules are only enforced when tests enable method security and invoke through the proper AOP proxy mechanism. `@EnableMethodSecurity` must be present in the test configuration when the application relies on these annotations. For HTTP security, ensure the filter chain runs inside `MockMvc` before trusting the outcome.

### Mistake 5: Using `user()` to draw conclusions about JWT/OIDC or Reactive

`SecurityMockMvcRequestPostProcessors.user(...)` creates a `UsernamePasswordAuthenticationToken` backed by `UserDetails`. It does not represent all characteristics of `JwtAuthenticationToken` or `OAuth2AuthenticationToken`. If an endpoint relies on JWT claims/scopes or an OIDC principal, use the matching mock helper (`jwt()`, `oauth2Login()`, `oidcLogin()`) when testing Servlet apps. For WebFlux/`WebTestClient`, use the Reactive helpers such as `mockUser()` and `mockJwt()` via `mutateWith(...)` instead of `MockMvc` syntax.

## 10. Practice Exercise: Designing a Test Matrix

Given an endpoint `GET /api/reports/monthly` requiring `hasRole("ANALYST")`, perform the following steps in an application with Spring Security integrated:

1. Use `.with(user("lan").roles("ANALYST"))`; expect the endpoint to return data successfully.
2. Use `.with(user("nam").roles("USER"))`; expect `403` since the user is authenticated but lacks the required role.
3. Use `.with(anonymous())`; determine the response code according to the actual `AuthenticationEntryPoint` (`401` with HTTP Basic or a redirect if using form login).
4. Change Lan's mock password to a different string; explain why the authorization decision does not change based on that value alone.
5. If the requirement switches to the explicit permission `hasAuthority("report:monthly:read")`, replace `.roles("ANALYST")` with `.authorities(new SimpleGrantedAuthority("report:monthly:read"))` and update the denied test accordingly.

A good test clearly shows **which username**, **which authority**, **which request**, and **which rule** determined the result. `user(...)` supports these post-authentication tests very effectively, while password validity and real login flows must be proven with dedicated authentication tests.
