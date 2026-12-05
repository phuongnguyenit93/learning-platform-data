# Username, Mock Password, and Default Principal Type in `@WithMockUser`

## 1. Why Understanding the Mock Identity Matters

When testing Spring Security, we often want to know whether an authenticated user can read a resource, call an admin endpoint, or receive `403 Forbidden`. With the **`spring-security-test`** library, the `@WithMockUser` annotation sets up a pre-configured identity for a test case. The test can execute authorization logic without submitting a login form, querying an accounts table, or obtaining a JWT from an identity server.

However, three small details can cause confusing failures: **what the username in the test is, how the password is used, and what type the `principal` object has**. For example, if a controller expects a `CustomUserPrincipal` class while `@WithMockUser` creates `org.springframework.security.core.userdetails.User`, casting or injecting the principal with `@AuthenticationPrincipal` may not work as expected.

In the **SPRING_SECURITY_TESTING** module, this knowledge helps you use `MockMvc`, `WebTestClient`, and `SecurityContext` accurately to verify authentication, authorization, and HTTP protection across both Servlet and Reactive stacks. This lesson belongs to the **User Annotations** chapter and focuses on the data and object types that `@WithMockUser` actually creates.

After this lesson, you will know how to:

- Identify the default values of `username`, `password`, `roles`, and the principal.
- Choose between `value` and `username`, and understand the precedence order if both are specified.
- Read `SecurityContext`, `Authentication`, and `UserDetails` to inspect the mock user.
- Write tests that verify controller responses and HTTP status codes while recognizing the limitations of a mock password.
- Choose `@WithUserDetails`, `@WithSecurityContext`, or JWT/OAuth2/OIDC test support when the default principal is unsuitable.

## 2. What Does `@WithMockUser` Create in `SecurityContext`?

`@WithMockUser` is a Spring Security Test annotation:

```java
import org.springframework.security.test.context.support.WithMockUser;
```

In a test running with Spring Test, `WithSecurityContextTestExecutionListener` processes the annotation and populates a `SecurityContext` containing an authenticated `Authentication`. The `Authentication` is typically a `UsernamePasswordAuthenticationToken`; the object returned by `authentication.getPrincipal()` is an `org.springframework.security.core.userdetails.User` created for the test.

```mermaid
flowchart TD
    A["@WithMockUser(username = 'lan', roles = 'READER')"] --> B["Spring Security Test populates SecurityContext"]
    B --> C["Authentication: UsernamePasswordAuthenticationToken"]
    C --> D["principal: User (implements UserDetails)"]
    C --> E["authorities: ROLE_READER"]
    D --> F["username: lan"]
    D --> G["password: password (mock value)"]
```

This is a **pre-built authenticated state**. Spring Security Test does not invoke `AuthenticationManager`, `AuthenticationProvider`, `PasswordEncoder`, or `UserDetailsService` to prove that the user can actually log in. Nor does it issue a JWT, fetch an OAuth2 access token, or contact an OpenID Connect provider.

### Default Values

If you write `@WithMockUser` without passing any attributes, the typical values are:

| Component | Default Value | Meaning in Test |
| --- | --- | --- |
| `value` | `"user"` | Fallback username |
| `username` | `""` | Empty, so the username is taken from `value` |
| `password` | `"password"` | Mock password string for `UserDetails` |
| `roles` | `{"USER"}` | Generates authority `ROLE_USER` |
| `authorities` | `{}` | No explicit authorities declared |
| `Authentication` | `UsernamePasswordAuthenticationToken` | Marked as authenticated |
| `principal` | `org.springframework.security.core.userdetails.User` | Spring Security's `UserDetails` object |

Do not confuse `user` with a real account in the database, or `password` with a password that has passed verification or decoding. These values are placed into the security context by the testing framework.

## 3. Setting the Username: `value` and `username`

There are three common ways:

```java
@WithMockUser
// authentication.getName() == "user"

@WithMockUser("minh")
// authentication.getName() == "minh"

@WithMockUser(username = "minh")
// authentication.getName() == "minh"
```

`@WithMockUser("minh")` is shorthand for `value = "minh"`. The `username` attribute expresses the intent more clearly when declared alongside `password`, `roles`, or `authorities`:

```java
@Test
@WithMockUser(
    username = "linh",
    password = "test-only-secret",
    roles = "EDITOR"
)
void editorCanModifyDocument() {
    // The mock user has username "linh" and authority ROLE_EDITOR.
}
```

When **both `value` and `username` are specified**, a non-empty `username` takes precedence:

```java
@Test
@WithMockUser(value = "fallback-name", username = "effective-name")
void usernameOverridesValue() {
    String actualName = SecurityContextHolder.getContext()
            .getAuthentication()
            .getName();

    assertThat(actualName).isEqualTo("effective-name");
}
```

The example above uses Spring Security's `SecurityContextHolder` and AssertJ's `assertThat`. In real test code, pick **one of the two** attributes to avoid confusing readers.

The username is exposed in three easy-to-inspect places:

1. `authentication.getName()`: the login username string, e.g. `"linh"`.
2. `((UserDetails) authentication.getPrincipal()).getUsername()`: the username on the default principal object.
3. `@AuthenticationPrincipal UserDetails user`: the controller or method receives the current principal from Spring Security when security is properly integrated.

This name does not come from request parameters, a login cookie, or an HTTP Basic request header; the testing infrastructure populated the identity before the test ran.

## 4. What Effect Does the Mock Password Have?

Suppose you declare:

```java
@WithMockUser(
    username = "an",
    password = "local-test-password",
    roles = "ADMIN"
)
```

Spring Security Test creates a `User` principal whose `getPassword()` returns `"local-test-password"`. You can inspect it directly when verifying test fixtures:

```java
Authentication authentication = SecurityContextHolder.getContext()
        .getAuthentication();
UserDetails principal = (UserDetails) authentication.getPrincipal();

assertThat(principal.getUsername()).isEqualTo("an");
assertThat(principal.getPassword()).isEqualTo("local-test-password");
assertThat(authentication.isAuthenticated()).isTrue();
```

This **does not mean Spring Security verified that password string**. The test does not require the password to match a stored user record, nor does it require hashing with BCrypt/Argon2. Even if you pass `password = "wrong-password"` with `@WithMockUser`, `Authentication` is still marked as authenticated.

| What Is Tested | Can `@WithMockUser` Verify It? |
| --- | --- |
| An `ADMIN` endpoint accepts an identity with `ROLE_ADMIN` | Yes, provided the request runs through the security configuration under test |
| `UserDetails.getPassword()` contains the declared mock value | Yes, via an assertion in the test |
| Input password matches the encoded password in the database | No |
| `PasswordEncoder.matches(...)` is called during login | No |
| Failure when submitting a wrong password to form login/HTTP Basic | No; requires a test for the actual login process |

**Safe practice:** use only harmless placeholder passwords and avoid reusing real secrets. Do not return `getPassword()` from an API or log it just because tests can read it. Tests usually only need to verify `username` and `authorities`.

## 5. Default Principal Is `User`, Not Your Project's User Class

Spring Security uses the term `principal` to refer to the identity attached to an `Authentication`. Distinguish these three objects:

| Component | Typical Type with `@WithMockUser` | Responsibility |
| --- | --- | --- |
| `SecurityContext` | `SecurityContext` | Holds the current `Authentication` |
| `Authentication` | `UsernamePasswordAuthenticationToken` | Holds principal, authorities, and authentication status |
| `Authentication.getPrincipal()` | `org.springframework.security.core.userdetails.User` | Holds username, mock password, authorities; implements `UserDetails` |

Full inspection and assertion example:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;

Authentication auth = SecurityContextHolder.getContext().getAuthentication();

assertThat(auth.isAuthenticated()).isTrue();
assertThat(auth.getName()).isEqualTo("lan");
assertThat(auth.getPrincipal()).isInstanceOf(User.class);

UserDetails details = (UserDetails) auth.getPrincipal();
assertThat(details.getUsername()).isEqualTo("lan");
assertThat(details.getAuthorities())
        .extracting(GrantedAuthority::getAuthority)
        .contains("ROLE_READER");
```

Do not confuse this `User` class with a project-defined JPA entity `User`, DTO `UserDto`, or `AppUserPrincipal`. They may share similar properties, but they are distinct Java types.

If a controller declares:

```java
@GetMapping("/me")
String currentUser(@AuthenticationPrincipal UserDetails principal) {
    return principal.getUsername();
}
```

then the default principal satisfies `UserDetails`. Conversely, if the controller requires:

```java
@GetMapping("/me")
String currentUser(@AuthenticationPrincipal AppUserPrincipal principal) {
    return principal.getDisplayName();
}
```

then `@WithMockUser` does not construct `AppUserPrincipal`. With `@AuthenticationPrincipal`, an incompatible type typically results in `null` being injected (or a conversion error if `errorOnInvalidType = true` is enabled), so the method may throw an exception when accessing `principal`. This is a **principal type mismatch** issue, not necessarily an authorization failure.

Also note the case of `@AuthenticationPrincipal String username`: the default principal is a `User` object, not a `String`. To inject the username directly, you can use SpEL:

```java
@GetMapping("/me/name")
String name(@AuthenticationPrincipal(expression = "username") String username) {
    return username;
}
```

Or accept `Authentication` and call `getName()`, depending on how the controller is structured.

## 6. Complete Example: Verifying Username, Principal, and HTTP Status with `MockMvc`

Suppose a Spring MVC application exposes `GET /api/me` for authenticated users and `GET /api/admin` for administrators only. We want to verify the principal data while also testing actual HTTP protection.

### 6.1. Test Dependencies

For a Spring Boot project using Gradle, the relevant dependencies are needed (specific versions are managed by the project's BOM):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

With Maven, include `spring-security-test` with `scope=test`. The Java examples below assume Spring Boot, Spring Security 6+, Java 17+, and that the classes reside in the same package.

### 6.2. Controller Reading `UserDetails`

```java
// MeController.java
import java.util.List;
import java.util.Map;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class MeController {

    @GetMapping("/me")
    Map<String, Object> me(@AuthenticationPrincipal UserDetails principal) {
        List<String> authorities = principal.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList();

        return Map.of(
                "username", principal.getUsername(),
                "principalType", principal.getClass().getSimpleName(),
                "authorities", authorities
        );
    }

    @GetMapping("/admin")
    String admin() {
        return "admin-ok";
    }
}
```

`principalType` is returned in the example for easy observation while learning; production APIs usually should not expose internal principal class names.

### 6.3. Security Configuration

```java
// MeSecurityConfig.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MeSecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .requestMatchers("/api/me").authenticated()
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

With the HTTP Basic configuration above, an unauthenticated client accessing a protected endpoint receives `401 Unauthorized`. An authenticated user lacking the required role receives `403 Forbidden`.

### 6.4. Test Class

```java
// MeControllerSecurityTest.java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(MeController.class)
@Import(MeSecurityConfig.class)
class MeControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser
    void defaultUserHasExpectedNamePasswordAndPrincipalType() throws Exception {
        Authentication auth = SecurityContextHolder.getContext()
                .getAuthentication();
        assertThat(auth.isAuthenticated()).isTrue();
        assertThat(auth.getName()).isEqualTo("user");
        assertThat(auth.getPrincipal()).isInstanceOf(User.class);

        UserDetails principal = (UserDetails) auth.getPrincipal();
        assertThat(principal.getUsername()).isEqualTo("user");
        assertThat(principal.getPassword()).isEqualTo("password");
        assertThat(principal.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("ROLE_USER");

        mockMvc.perform(get("/api/me"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("user"))
                .andExpect(jsonPath("$.principalType").value("User"))
                .andExpect(jsonPath("$.authorities[0]").value("ROLE_USER"));
    }

    @Test
    @WithMockUser(
            username = "trang",
            password = "local-test-password",
            authorities = "reports:read"
    )
    void customUsernamePasswordAndAuthorityAreVisible() throws Exception {
        UserDetails principal = (UserDetails) SecurityContextHolder.getContext()
                .getAuthentication().getPrincipal();
        assertThat(principal.getUsername()).isEqualTo("trang");
        assertThat(principal.getPassword()).isEqualTo("local-test-password");

        mockMvc.perform(get("/api/me"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("trang"))
                .andExpect(jsonPath("$.authorities[0]").value("reports:read"));
    }

    @Test
    @WithMockUser(value = "fallback", username = "admin", roles = "ADMIN")
    void explicitUsernameHasPriorityAndAdminCanAccess() throws Exception {
        mockMvc.perform(get("/api/me"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("admin"))
                .andExpect(jsonPath("$.authorities[0]").value("ROLE_ADMIN"));

        mockMvc.perform(get("/api/admin"))
                .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "staff", roles = "READER")
    void readerCannotAccessAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithAnonymousUser
    void anonymousCannotAccessMeEndpoint() throws Exception {
        mockMvc.perform(get("/api/me"))
                .andExpect(status().isUnauthorized());
    }
}
```

### 6.5. Result Analysis

| Test Case | Principal / Identity | Verification Point | HTTP Result |
| --- | --- | --- | --- |
| Default | `User(username=user, password=password)` | `ROLE_USER`, principal type `User` | `GET /api/me` → `200` |
| Custom | `User(username=trang, password=local-test-password)` | Authority `reports:read` | `GET /api/me` → `200` |
| Both name attributes | `username=admin` takes precedence | Role `ADMIN` produces `ROLE_ADMIN` | `GET /api/admin` → `200` |
| User with `READER` role | `username=staff` | Missing `ROLE_ADMIN` | `GET /api/admin` → `403` |
| Anonymous | No authenticated user created via `@WithMockUser` | Endpoint requires authentication | `GET /api/me` → `401` |

Because `@WebMvcTest` is combined with `@Import(MeSecurityConfig.class)`, requests are processed using the security configuration under test. When using `MockMvc`, verify that Spring Security filters are actually integrated; if filters are disabled or the wrong `SecurityFilterChain` is loaded, the HTTP status may not reflect the intended policy.

Note: the two assertions on `getPassword()` only verify **fixture** data and say nothing about real-world password security. The success of `GET /api/me` stems from the identity being mocked as authenticated.

## 7. Effect of `roles` and `authorities` on the Principal

Username and password do not determine permissions. Permissions are stored in the principal's `GrantedAuthority` list:

```java
@WithMockUser(username = "admin01", roles = "ADMIN")
// principal.getAuthorities(): ROLE_ADMIN

@WithMockUser(username = "reader01", authorities = "document:read")
// principal.getAuthorities(): document:read
```

By default convention, `hasRole("ADMIN")` requires the `ROLE_ADMIN` authority. If `roles = "ADMIN"` is used, Spring Security Test adds the `ROLE_` prefix. If `authorities = "document:read"` is used, the string is kept verbatim for use with `hasAuthority("document:read")`.

Choose `roles` **or** `authorities` according to how the application's policy is configured. When `authorities` is explicitly specified, this list replaces the list generated from `@WithMockUser`'s `roles`; do not expect the default `ROLE_USER` to be added. Passing `roles = "ROLE_ADMIN"` is also incorrect because `roles` does not accept a user-supplied `ROLE_` prefix.

## 8. Class-Level, Method-Level, and Reactive Applications

The three attributes `username`, `password`, and `roles` behave the same whether the annotation is placed on a class or a method:

```java
@WithMockUser(username = "default-user", password = "pwd-default", roles = "READER")
class ReportControllerTest {

    @Test
    void usesClassIdentity() {
        // username=default-user, password=pwd-default, ROLE_READER
    }

    @Test
    @WithMockUser(username = "admin-user", password = "pwd-admin", roles = "ADMIN")
    void methodOverridesClassIdentity() {
        // username=admin-user, password=pwd-admin, ROLE_ADMIN
        // Does not automatically inherit ROLE_READER from the class annotation.
    }
}
```

A method-level annotation **overrides** the class-level annotation for that test. `SecurityContext` is prepared and cleared by the Spring Test mechanism according to the test lifecycle; one method should not depend on authentication state left behind by another method.

In **Reactive** applications (Spring WebFlux), `@WithMockUser` still provides the corresponding username/password/principal values. However, Spring Security Reactive stores security details in the **Reactor Context** rather than relying solely on a `ThreadLocal`-based `SecurityContextHolder` like synchronous Servlet code. For HTTP testing, integrate `WebTestClient` with WebFlux security test support; Spring Security Test provides `ReactorContextTestExecutionListener` when using annotations in Reactive tests.

Structure example:

```java
@WebFluxTest(ReactiveProfileController.class)
@Import(ReactiveSecurityConfig.class)
class ReactiveProfileSecurityTest {
    @Autowired WebTestClient webTestClient;

    @Test
    @WithMockUser(username = "lan", roles = "READER")
    void readerCanGetProfile() {
        webTestClient.get().uri("/api/profile")
                .exchange()
                .expectStatus().isOk();
    }
}
```

This is a skeleton example: `ReactiveProfileController` and `ReactiveSecurityConfig` are WebFlux classes that must be provided by the project, where security configuration uses `SecurityWebFilterChain`. For per-request customization, `WebTestClient` also supports `mutateWith(mockUser("lan"))` when Spring Security test configuration is applied. Whether using Servlet or Reactive, **the default principal from `@WithMockUser` still does not automatically become a `Jwt`, `OidcUser`, or custom principal**.

## 9. When Should You Not Use the Default Principal?

If the system stores additional fields such as `tenantId`, `userId`, or `displayName` in a custom principal, `@WithMockUser` cannot construct those fields. Similarly, a controller expecting a `Jwt` or `OidcUser` will not receive the proper type with `@WithMockUser` alone.

| Testing Need | Appropriate Tool | Explanation |
| --- | --- | --- |
| Username, mock password, standard roles | `@WithMockUser` | Quickly creates a default authenticated `User` |
| Want `UserDetails` loaded by the application from `UserDetailsService` | `@WithUserDetails` | Uses principal data from the service in the test context; still does not verify login passwords |
| Want a custom principal or different `Authentication` type | `@WithSecurityContext` | Provide a custom factory that creates the `SecurityContext` |
| Want to attach `UserDetails` per `MockMvc` request | `.with(user(userDetails))` | Keeps per-request control over the identity |
| Testing JWT Resource Server authorization | `.with(jwt())` in `MockMvc`, or `mockJwt()` in `WebTestClient` | Creates a mocked `Jwt` and matching authorities |
| Testing OAuth2 or OIDC principals | `.with(oauth2Login())`, `.with(oidcLogin())`, and related mutators | Uses the proper OAuth2/OIDC user type |
| Testing real login via form, Basic, or real tokens | Integration tests hitting the real authentication endpoint | Verifies passwords, tokens, auth errors, and related configuration |

Even tools like `jwt()` or `mockJwt()` mainly create a **mock identity/token** to test post-authentication security; if you need to verify signatures, issuer, audience, or the token acquisition flow, build dedicated tests for the real authentication components.

## 10. Common Mistakes

1. **Assuming `password` represents verified credentials.** `@WithMockUser(password = "...")` only stores a mock password string in `UserDetails`; the test remains authenticated.
2. **Casting `getPrincipal()` to an application entity.** The default principal is `org.springframework.security.core.userdetails.User`, so use `UserDetails` or create an appropriate custom principal.
3. **Using `@AuthenticationPrincipal String username` without an expression.** The principal is `User`; use `@AuthenticationPrincipal(expression = "username")`, `UserDetails`, or `Authentication.getName()`.
4. **Setting both `value` and `username` and reading the wrong name.** When `username` is non-empty, it takes precedence.
5. **Thinking `roles = "ADMIN"` creates the `ADMIN` authority.** It actually creates `ROLE_ADMIN`; check against `hasRole` and `hasAuthority` accordingly.
6. **Expecting `@WithMockUser` to invoke `UserDetailsService`.** The test framework creates the principal directly; use `@WithUserDetails` when you need the principal loaded from your service.
7. **Confusing `403` with a password error.** With `@WithMockUser`, `403` typically comes from authorization policies (or protections like CSRF on write requests), not from checking the annotation's password.
8. **Using the default test principal for endpoints requiring `Jwt`/`OidcUser`.** Choose the protocol-appropriate mock to verify principal types and claims.

## 11. Practice Exercise

Given an endpoint `GET /api/orders/me` requiring authentication and `GET /api/orders/admin` requiring the `ADMIN` role. Write a test class with the following cases:

1. Use default `@WithMockUser`. Assert that `authentication.getName()` equals `"user"`, the principal is a `UserDetails`, the password equals `"password"`, and authorities contain `ROLE_USER`.
2. Use `@WithMockUser(username = "mai", password = "fixture-only", roles = "CUSTOMER")`. Verify the `/me` endpoint receives username `mai` and `principal.getPassword()` reflects the fixture.
3. Use `@WithMockUser(value = "name-a", username = "name-b", roles = "ADMIN")`. Verify the effective username is `name-b` and the admin endpoint returns an allowed response.
4. Use `@WithMockUser(username = "mai", authorities = "orders:read")`. Explain why this does not grant `ROLE_ADMIN`.
5. If the controller expects `@AuthenticationPrincipal AppUserPrincipal`, propose how to replace `@WithMockUser` to produce the right principal type.

**Self-check question:** If you set `@WithMockUser(username = "admin", password = "wrong", roles = "ADMIN")` and the test successfully accesses the admin API, can you conclude that the application accepts wrong passwords? **No.** The test only confirms that the authorization layer permits `ROLE_ADMIN` in a context already marked as authenticated; the annotation's password string never passed through the login process.

## 12. Takeaway

By default, `@WithMockUser` creates username `user`, mock password `password`, authority `ROLE_USER`, and a principal of type `org.springframework.security.core.userdetails.User` (which implements `UserDetails`). A non-empty `username` takes precedence over `value`; `password` is only test data and does not prove successful authentication. When writing tests for `MockMvc` or `WebTestClient`, match the principal type used by your application code, and keep testing **identity/authorization** separate from testing **real login or token verification**.
