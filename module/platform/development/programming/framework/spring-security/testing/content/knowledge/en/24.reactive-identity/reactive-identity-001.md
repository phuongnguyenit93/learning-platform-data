# mockUser with Name, Roles, or UserDetails

## 1. Creating Reactive Identity per Test Request

When testing a Spring WebFlux application, an endpoint may require a logged-in user, a specific role, or a business authority. We need to create different identities to verify both allowed and denied cases.

In **SPRING_SECURITY_TESTING**, the goal is to verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. Learners use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC. This lesson focuses on `SecurityMockServerConfigurers.mockUser()` for WebFlux: creating a default user, changing the username, assigning roles/authorities, or supplying a `UserDetails` instance.

After this lesson, you can:

- Use `mockUser()` to create a default user in `WebTestClient`.
- Use `mockUser("alice")` to set the username for the principal.
- Use `roles("ADMIN")` and `authorities(...)` following the prefix convention.
- Pass an existing `UserDetails` instance using `mockUser(userDetails)`.
- Distinguish mocked identity from authentication via password, `ReactiveUserDetailsService`, or JWT decoder.
- Inspect `Authentication` and `SecurityContext` in a Reactive flow.

## 2. What Does mockUser() Create?

`mockUser()` is a test utility from the package:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
```

It configures the `ServerWebExchange` for the test request with a `UserDetails` and an authenticated `UsernamePasswordAuthenticationToken`. Default values:

| Attribute | Default Value |
| --- | --- |
| Username | `user` |
| Password in UserDetails object | `password` |
| Authorities | `ROLE_USER` |
| Authentication | Authenticated `UsernamePasswordAuthenticationToken` |
| Principal | Object implementing `UserDetails` |

Example:

```java
client.mutateWith(mockUser())
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

If the endpoint requires an authenticated user, the default principal can access it. If the endpoint requires `ROLE_ADMIN` or another authority, the default user will be denied.

### This Is a Test-Constructed Identity

`mockUser()` does not submit a username/password through form login or HTTP Basic. It does not invoke `ReactiveAuthenticationManager`, does not query `ReactiveUserDetailsService`, and does not verify the password with `PasswordEncoder`. The test receives a mocked Authentication already marked as authenticated in order to focus on authorization.

Therefore, use `mockUser()` to prove:

- `authenticated()` allows an authenticated principal.
- `hasRole("ADMIN")` only allows a principal with the matching role authority.
- `hasAuthority("invoice:read")` requires the exact authority string.
- Controller/service receives the expected constructed username and authorities.

Do not use this test alone to conclude that form login, HTTP Basic, password hashing, or the real login flow works properly. Those flows require separate tests with the actual authentication provider.

## 3. Changing the Username with mockUser(String)

When you only need to change the identity while keeping the default password and role, pass the username:

```java
client.mutateWith(mockUser("alice"))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class)
    .isEqualTo("alice");
```

`mockUser("alice")` still uses the default password `password` and default authority `ROLE_USER`. This is a concise way to test ownership, auditing, or response content that depends on the username.

For example, a controller can read the principal name from the Reactive Security Context:

```java
@RestController
class IdentityController {
    @GetMapping("/api/me")
    Mono<String> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);
    }
}
```

In WebFlux, `SecurityContext` is propagated through the Reactor Context. `ReactiveSecurityContextHolder` retrieves the Authentication from the current publisher's context; it does not rely on a ThreadLocal `SecurityContextHolder` as in Servlet applications.

## 4. Assigning Roles with roles(...)

`roles(...)` accepts role names without a prefix. Spring Security automatically adds `ROLE_`:

```java
client.mutateWith(mockUser("alice").roles("ADMIN"))
    .get()
    .uri("/api/admin")
    .exchange()
    .expectStatus().isOk();
```

The principal above has the authority `ROLE_ADMIN`. Therefore, it satisfies:

```java
.pathMatchers("/api/admin").hasRole("ADMIN")
```

Do not pass the prefix into `roles`:

```java
// Wrong convention: roles automatically adds ROLE_
mockUser("alice").roles("ROLE_ADMIN");
```

Use `roles("ADMIN")` instead. If you want to specify the exact authority string, use `authorities(...)`.

### The Default Role Does Not Automatically Imply Other Roles

`mockUser()` creates `ROLE_USER` by default. It does not automatically include `ROLE_ADMIN`, `ROLE_MANAGER`, or API scopes. If an endpoint needs another role, declare that role explicitly.

| Test Configuration | Created Authority |
| --- | --- |
| `mockUser()` | `ROLE_USER` |
| `mockUser("alice")` | `ROLE_USER` |
| `mockUser("alice").roles("ADMIN")` | `ROLE_ADMIN` |
| `mockUser("alice").roles("MANAGER", "AUDITOR")` | `ROLE_MANAGER`, `ROLE_AUDITOR` |

## 5. Assigning Exact Authorities with authorities(...)

Role is a naming convention for authorities. For business permissions or scopes, it is usually better to use `authorities(...)` to pass the exact string to check:

```java
client.mutateWith(mockUser("alice").authorities(
        new SimpleGrantedAuthority("invoice:read"),
        new SimpleGrantedAuthority("invoice:approve")))
    .get()
    .uri("/api/invoices")
    .exchange()
    .expectStatus().isOk();
```

`authorities` does not automatically add `ROLE_`. Values are used as-is:

| Configuration | Authority |
| --- | --- |
| `roles("ADMIN")` | `ROLE_ADMIN` |
| `authorities("ADMIN")` | `ADMIN` |
| `authorities("ROLE_ADMIN")` | `ROLE_ADMIN` |
| `authorities("SCOPE_orders.read")` | `SCOPE_orders.read` |
| `authorities("invoice:read")` | `invoice:read` |

For example, `hasRole("ADMIN")` checks for `ROLE_ADMIN` by default. Thus, `authorities("ADMIN")` does not satisfy that condition. Conversely, `hasAuthority("ADMIN")` checks the exact string `ADMIN`.

You can also pass authority strings directly:

```java
client.mutateWith(mockUser("alice")
        .authorities("ROLE_USER", "invoice:read"))
    .get()
    .uri("/api/invoices")
    .exchange()
    .expectStatus().isOk();
```

Or pass a collection/`GrantedAuthority` objects if the test needs to build permissions dynamically:

```java
Collection<GrantedAuthority> permissions = List.of(
    new SimpleGrantedAuthority("ROLE_USER"),
    new SimpleGrantedAuthority("invoice:read")
);

client.mutateWith(mockUser("alice").authorities(permissions))
    .get()
    .uri("/api/invoices")
    .exchange()
    .expectStatus().isOk();
```

When a principal needs both roles and business authorities, use `authorities` and list all strings completely, including the role prefix:

```java
mockUser("alice").authorities(
    "ROLE_USER",
    "invoice:read",
    "invoice:approve"
);
```

Do not assume `roles` and `authorities` will accumulate automatically if chained. Choose one way to declare the final permission set; when using `authorities`, include any required roles in `ROLE_...` form.

## 6. Customizing Password and UserDetails Status

`UserExchangeMutator` allows further customization:

```java
client.mutateWith(mockUser("alice")
        .password("test-only-password")
        .roles("ADMIN"))
    .get()
    .uri("/api/admin")
    .exchange()
    .expectStatus().isOk();
```

The password is stored in the `UserDetails` object used as the test principal. It is not sent to an authentication provider and is not verified. There is no need to use production passwords or secret data in tests.

The builder also has status options such as `disabled(boolean)`, `accountLocked(boolean)`, `accountExpired(boolean)`, and `credentialsExpired(boolean)`. Understand the limitation: `mockUser` builds an already-authenticated Authentication from the provided UserDetails; it does not run the account status checks that `ReactiveAuthenticationManager`/authentication providers normally execute during login. Therefore, setting `disabled(true)` is not a reliable way to test that real login is rejected.

If the goal is to test disabled/locked accounts, write an integration test with the real authentication manager and `ReactiveUserDetailsService` or corresponding fixture, submit credentials through the actual authentication mechanism, and verify the login failure.

## 7. Passing an Existing UserDetails with mockUser(UserDetails)

When the application has a custom principal implementing `UserDetails`, or the test already has a prepared user fixture, use the overload:

```java
mockUser(UserDetails userDetails)
```

Example with Spring Security's standard `User`:

```java
UserDetails reviewer = User.withUsername("reviewer")
    .password("unused-in-this-test")
    .authorities(
        new SimpleGrantedAuthority("ROLE_AUDITOR"),
        new SimpleGrantedAuthority("reports:export"))
    .build();

client.mutateWith(mockUser(reviewer))
    .get()
    .uri("/api/reports/export")
    .exchange()
    .expectStatus().isOk();
```

This overload uses the exact `UserDetails` object passed as the principal to create `UsernamePasswordAuthenticationToken`. Authorities are taken from `userDetails.getAuthorities()`; username is taken from `userDetails.getUsername()`.

### When the Application Has a Custom Principal

Some applications use a custom principal class implementing `UserDetails` to carry extra domain data, such as an employee code or tenant:

```java
final class EmployeePrincipal implements UserDetails {
    private final String username;
    private final String employeeCode;
    private final Collection<? extends GrantedAuthority> authorities;

    EmployeePrincipal(
            String username,
            String employeeCode,
            Collection<? extends GrantedAuthority> authorities) {
        this.username = username;
        this.employeeCode = employeeCode;
        this.authorities = authorities;
    }

    public String getEmployeeCode() {
        return this.employeeCode;
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return this.authorities;
    }

    @Override
    public String getPassword() {
        return "unused-in-this-test";
    }

    @Override
    public String getUsername() {
        return this.username;
    }

    @Override
    public boolean isAccountNonExpired() { return true; }

    @Override
    public boolean isAccountNonLocked() { return true; }

    @Override
    public boolean isCredentialsNonExpired() { return true; }

    @Override
    public boolean isEnabled() { return true; }
}
```

Creating the fixture:

```java
UserDetails employee = new EmployeePrincipal(
    "alice",
    "EMP-1042",
    List.of(new SimpleGrantedAuthority("ROLE_REVIEWER"))
);

client.mutateWith(mockUser(employee))
    .get()
    .uri("/api/employee-code")
    .exchange()
    .expectStatus().isOk();
```

The controller/service can cast the principal to `EmployeePrincipal` when accessing domain attributes. In production, the cast must match the real authentication mechanism; the test principal must not hide a mismatch between the test principal type and the principal type produced by the login system.

### mockUser(UserDetails) Does Not Call UserDetailsService

The `UserDetails` overload does not look up the username in a database or invoke `ReactiveUserDetailsService`. You pass the prepared object directly. This is advantageous when creating a specific fixture for a case, but it also means the test does not verify loading the user from the data store.

If you need to verify user lookup, password, account status, or permission mapping from the database, write a separate test invoking the real authentication manager.

## 8. Configuring WebTestClient to Run Through Spring Security

Mutators from `SecurityMockServerConfigurers` are used with `WebTestClient`. With a test slice:

```java
@WebFluxTest(ReactiveIdentityController.class)
@Import(ReactiveIdentitySecurityConfig.class)
class ReactiveMockUserTest {
    @Autowired
    WebTestClient client;
}
```

When manually building the client from the application context, apply Spring Security test support:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`springSecurity()` integrates Spring Security testing support into `WebTestClient`. If a client is created manually without this step, mutators or the security filter chain may not work as expected.

Common static imports:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
```

In `@WebFluxTest` or `@SpringBootTest`, verify that the client is configured to go through `SecurityWebFilterChain`. Do not use a client bound directly only to a controller handler and conclude that authorization has been tested.

## 9. Complete Example: Roles, Authorities, and Identity Endpoint

Security configuration:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveIdentitySecurityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/public").permitAll()
                .pathMatchers("/api/me").authenticated()
                .pathMatchers("/api/admin").hasRole("ADMIN")
                .pathMatchers("/api/reports/export")
                    .hasAuthority("reports:export")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Controller fixture:

```java
@RestController
class ReactiveIdentityController {
    @GetMapping("/public")
    Mono<String> publicEndpoint() {
        return Mono.just("public");
    }

    @GetMapping("/api/me")
    Mono<String> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(Authentication::getName);
    }

    @GetMapping("/api/admin")
    Mono<String> admin() {
        return Mono.just("admin");
    }

    @GetMapping("/api/reports/export")
    Mono<String> export() {
        return Mono.just("export");
    }
}
```

Test:

```java
@WebFluxTest(ReactiveIdentityController.class)
@Import(ReactiveIdentitySecurityConfig.class)
class ReactiveMockUserAuthorizationTest {
    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        this.client = WebTestClient.bindToApplicationContext(this.context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void anonymousCanReadPublicEndpoint() {
        client.get().uri("/public")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void anonymousCannotReadIdentity() {
        client.get().uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void defaultMockUserHasUsernameUser() {
        client.mutateWith(mockUser())
            .get().uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("user");
    }

    @Test
    void usernameCanBeCustomized() {
        client.mutateWith(mockUser("alice"))
            .get().uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("alice");
    }

    @Test
    void defaultUserCannotAccessAdmin() {
        client.mutateWith(mockUser())
            .get().uri("/api/admin")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminRoleCanAccessAdmin() {
        client.mutateWith(mockUser("alice").roles("ADMIN"))
            .get().uri("/api/admin")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void rawAdminAuthorityDoesNotSatisfyHasRole() {
        client.mutateWith(mockUser("alice").authorities("ADMIN"))
            .get().uri("/api/admin")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void exactBusinessAuthorityCanExport() {
        client.mutateWith(mockUser("reviewer")
                    .authorities("reports:export"))
            .get().uri("/api/reports/export")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void adminRoleDoesNotAutomaticallyGrantExportAuthority() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
            .get().uri("/api/reports/export")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

These cases prove that username, role, and authority are independent of one another. `ROLE_ADMIN` does not automatically grant `reports:export`; if the policy requires admins to be able to export, grant the authority or configure the policy to express that.

## 10. Using UserDetails Fixtures in WebTestClient

When a test needs a principal more complex than the username/roles builder, prepare `UserDetails` beforehand:

```java
@Test
void suppliedUserDetailsBecomesPrincipal() {
    UserDetails reviewer = User.withUsername("reviewer")
        .password("unused")
        .authorities(
            new SimpleGrantedAuthority("ROLE_AUDITOR"),
            new SimpleGrantedAuthority("reports:export"))
        .build();

    client.mutateWith(mockUser(reviewer))
        .get().uri("/api/reports/export")
        .exchange()
        .expectStatus().isOk();
}
```

If an endpoint needs to read a custom principal, verify the principal type and properties in the controller/service test fixture. For example, an internal test-only endpoint might return:

```java
@GetMapping("/api/principal-type")
Mono<String> principalType() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getPrincipal)
        .map(principal -> principal.getClass().getSimpleName());
}
```

When using `mockUser(reviewer)` with standard `User`, the principal is the `UserDetails` instance passed in. When passing `EmployeePrincipal`, the principal preserves that custom type.

## 11. How Are @WithMockUser and mockUser Different?

Spring Security Reactive Test supports both the `@WithMockUser` annotation and the `mockUser()` mutator when `WebTestClient` has Spring Security test support integrated.

Annotation example:

```java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void annotationCanSetReactiveTestUser() {
    client.get().uri("/api/admin")
        .exchange()
        .expectStatus().isOk();
}
```

Mutator example:

```java
@Test
void requestCanUseMockUserMutator() {
    client.mutateWith(mockUser("alice").roles("ADMIN"))
        .get().uri("/api/admin")
        .exchange()
        .expectStatus().isOk();
}
```

| Approach | Strength | When to Choose |
| --- | --- | --- |
| `@WithMockUser` | Concise, sets identity at test method/class level | Tests with a fixed identity, needing quick readability |
| `mockUser()` | Attaches identity directly to the WebTestClient request; easy to create multiple principals in the same test | Need to change username/role per request or use multiple different requests |
| `mockUser(UserDetails)` | Keeps the principal as the prepared UserDetails object | Application requires a custom principal |

If a test sends multiple requests with different identities, per-request mutators make it clear which request uses which principal. Do not assume the identity of one request automatically carries over to the next request.

## 12. Distinguishing mockUser from JWT and OAuth2 Login

`mockUser()` creates a `UsernamePasswordAuthenticationToken` with a `UserDetails` principal. It fits when authorization is based on username, roles, and authorities.

If the application or service requires the principal to be a `JwtAuthenticationToken`, needs claims like `sub`/`tenant_id`, or tests a JWT converter, `mockJwt()` is more appropriate:

```java
client.mutateWith(mockJwt()
        .jwt(jwt -> jwt
            .subject("alice")
            .claim("tenant_id", "tenant-a"))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read")))
    .get().uri("/api/orders")
    .exchange()
    .expectStatus().isOk();
```

Similarly, OAuth2 Login or OIDC Login applications may require `mockOAuth2Login()` or `mockOidcLogin()`. Choose the mutator based on **the Authentication type the application actually receives**, not just by username.

JWT/OAuth2/OIDC mutators also construct mocked principals; they do not replace testing token signatures, issuer, audience, expiration, or the login flow with a real authorization server.

## 13. Common Mistakes When Using mockUser

| Symptom | Cause | Fix |
| --- | --- | --- |
| `hasRole("ADMIN")` returns `403` | Used `authorities("ADMIN")` instead of `ROLE_ADMIN` | Use `roles("ADMIN")` or `authorities("ROLE_ADMIN")` |
| Endpoint requiring `reports:export` is denied | Principal only has `ROLE_ADMIN` | Grant the `reports:export` authority separately |
| Controller receives username `user` instead of expected username | Used default `mockUser()` | Use `mockUser("alice")` |
| Custom principal fails to cast | Test used `mockUser("alice")` so principal is default UserDetails | Use `mockUser(customUserDetails)` |
| Test does not prove password login | `mockUser` creates an already-authenticated Authentication | Submit credentials through the real authentication provider |
| Disabled UserDetails still passes authorization | Mutator does not run provider account-status checks | Test ReactiveAuthenticationManager with a disabled user |
| Mutator has no effect | WebTestClient does not have Spring Security test support integrated | Apply `springSecurity()` when binding the client manually |
| Test returns different results than real request | Test principal differs from production Authentication type | Use mockJwt/mockOAuth2Login or an appropriate integration test |
| Request is not blocked despite missing role | Test does not pass through `SecurityWebFilterChain` | Check how WebTestClient and the filter chain are bound |

### Checklist Before Finishing Tests

- Does the username match the identity to be tested?
- Is the test using a role or an authority? What is the final string?
- If multiple permissions are needed, are they all listed in a single authority set?
- Does the endpoint require a custom principal or JWT claims?
- Does WebTestClient go through Spring Security test support and the security chain?
- Is the test confusing a mocked principal with a real login flow?
- Are there both positive and negative cases for the same endpoint?

## 14. Practice: Testing Invoice Approver Permissions

The API has the following endpoints:

| Endpoint | Policy |
| --- | --- |
| `GET /api/me` | Authenticated |
| `GET /api/invoices` | `invoice:read` |
| `POST /api/invoices/{id}/approve` | `invoice:approve` |
| `GET /api/admin/audit` | `ROLE_ADMIN` |
| Remaining requests | Denied |

Perform the following:

1. Use `mockUser()` to verify the default username and default role.
2. Use `mockUser("alice")` to test the endpoint returning the current username.
3. Use `mockUser("reviewer").roles("REVIEWER")` and verify it creates `ROLE_REVIEWER`.
4. Use `authorities("invoice:read")` to test the invoice reading endpoint; verify that the REVIEWER role does not automatically grant this permission.
5. Use `authorities("invoice:approve")` to test the approve operation; a principal with only read permission must be denied.
6. Create a `UserDetails` with both `ROLE_REVIEWER` and `invoice:approve`, and pass it via `mockUser(userDetails)`.
7. Create a custom `UserDetails` with an employee code and verify the controller/service reads the principal with the correct type.
8. Write a separate integration test with `ReactiveAuthenticationManager` to verify password or account status if required by business rules.

**Completion criteria:** tests create the correct username, roles, and authorities; distinguish `ROLE_` from permission strings; custom `UserDetails` is preserved as the principal; WebTestClient passes through the security chain; tests do not confuse constructing a mocked Authentication with verifying real credentials.

## 15. References

- [Spring Security Reference — Testing Authentication for WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html)
- [Spring Security API — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html)
- [Spring Security API — UserExchangeMutator](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.UserExchangeMutator.html)
