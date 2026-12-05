# Custom Principals and the Limitations of `@WithMockUser`

## 1. Why Do Custom Principals Matter?

In Spring Security, the **principal** is the object representing the currently authenticated identity. For simple applications, a username and a list of permissions may suffice. However, real-world systems often need extra data such as `accountId`, `tenantId`, `displayName`, account type, or domain-specific attributes. Controllers and services can receive these properties through `@AuthenticationPrincipal`.

`@WithMockUser` is a fast way to test authorization, yet it creates a default principal of type `org.springframework.security.core.userdetails.User`. The annotation does not allow specifying a custom principal class. If application code requires `AppUserPrincipal`, a test using `@WithMockUser` cannot supply the exact object the controller expects.

This lesson belongs to the **User Annotations** chapter of the **SPRING_SECURITY_TESTING** module. The module teaches how to verify authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive applications; learners use `MockMvc`, `WebTestClient`, `SecurityContext`, and JWT/OAuth2/OIDC mock utilities.

After this lesson, you will be able to:

- Recognize the principal type that `@WithMockUser` creates and what data it cannot supply.
- Use `@WithUserDetails` to load a custom principal implementing `UserDetails`.
- Attach a custom principal per request using `user(UserDetails)` in `MockMvc`.
- Create custom test annotations using `@WithSecurityContext` and a factory.
- Understand how `@AuthenticationPrincipal` handles a mismatched principal type.
- Choose the appropriate helper for JWT, OAuth2, OIDC, and WebFlux.

## 2. Default Principal of `@WithMockUser`

Example:

```java
@Test
@WithMockUser(username = "mai", roles = "ADMIN")
void userCanAccessAdminFeature() {
    Authentication authentication = SecurityContextHolder.getContext()
            .getAuthentication();

    assertThat(authentication.getName()).isEqualTo("mai");
    assertThat(authentication.getPrincipal())
            .isInstanceOf(org.springframework.security.core.userdetails.User.class);
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactly("ROLE_ADMIN");
}
```

Typically, the created context contains:

| Component | Typical Value |
| --- | --- |
| `Authentication` type | `UsernamePasswordAuthenticationToken` |
| Principal | `org.springframework.security.core.userdetails.User` |
| Principal role/kind | Spring Security's default `UserDetails` implementation |
| Username | Value from `username` or `value` |
| Password | Mock string from the `password` attribute |
| Authorities | Generated from `roles` or taken verbatim from `authorities` |

`@WithMockUser` **does not** construct the application's user entity, does not call `UserDetailsService`, and does not add custom attributes like `accountId` or `tenantId`. It is suited when the test goal is simply checking authorization rules based on username and authorities.

For example, if a controller has:

```java
@GetMapping("/me")
String me(@AuthenticationPrincipal AppUserPrincipal principal) {
    return principal.getDisplayName();
}
```

then the default principal from `@WithMockUser` is not an `AppUserPrincipal`. Declaring `@WithMockUser(username = "mai")` does not make Spring automatically convert `User` into the project's principal class.

## 3. What Happens When `@AuthenticationPrincipal` Receives the Wrong Type?

`@AuthenticationPrincipal` extracts `Authentication.getPrincipal()` and binds it to the controller parameter. If the principal is incompatible with the parameter type, the default behavior is to resolve to `null`. If `errorOnInvalidType = true` is set, Spring throws a `ClassCastException` to surface the type mismatch explicitly:

```java
@GetMapping("/me")
String me(
        @AuthenticationPrincipal(errorOnInvalidType = true)
        AppUserPrincipal principal) {
    return principal.getDisplayName();
}
```

With `@WithMockUser`, the principal is `User`, which is incompatible with `AppUserPrincipal`. Without `errorOnInvalidType`, the controller may receive `null` and fail when accessing properties. When enabled, the type conversion error is reported more clearly.

Do not try to work around the test by casting:

```java
AppUserPrincipal principal =
        (AppUserPrincipal) SecurityContextHolder.getContext()
                .getAuthentication()
                .getPrincipal();
```

against a context created by `@WithMockUser`. Casting does not change the runtime object; it only makes the failure surface right on the cast line. Create the exact principal type the application expects.

## 4. Approach 1: Use `@WithUserDetails` If the Principal Implements `UserDetails`

If the application has a `UserDetailsService` and that service returns a custom principal, `@WithUserDetails` is usually the most natural choice.

### 4.1. Creating a Custom Principal

```java
public final class AppUserPrincipal implements UserDetails {

    private final Long accountId;
    private final String tenantId;
    private final String username;
    private final String password;
    private final Collection<? extends GrantedAuthority> authorities;

    public AppUserPrincipal(
            Long accountId,
            String tenantId,
            String username,
            String password,
            Collection<? extends GrantedAuthority> authorities) {
        this.accountId = accountId;
        this.tenantId = tenantId;
        this.username = username;
        this.password = password;
        this.authorities = List.copyOf(authorities);
    }

    public Long getAccountId() { return accountId; }
    public String getTenantId() { return tenantId; }

    @Override public String getUsername() { return username; }
    @Override public String getPassword() { return password; }
    @Override public Collection<? extends GrantedAuthority> getAuthorities() {
        return authorities;
    }
    @Override public boolean isAccountNonExpired() { return true; }
    @Override public boolean isAccountNonLocked() { return true; }
    @Override public boolean isCredentialsNonExpired() { return true; }
    @Override public boolean isEnabled() { return true; }

    public String getDisplayName() {
        return username + "@" + tenantId;
    }
}
```

This principal carries two custom properties, `accountId` and `tenantId`, while still fulfilling the `UserDetails` contract. In a real project, the constructor might accept an entity or DTO mapped by the service.

### 4.2. `UserDetailsService` Returning That Principal Type

```java
@Service("appUserDetailsService")
class AppUserDetailsService implements UserDetailsService {

    private final AccountRepository accountRepository;

    AppUserDetailsService(AccountRepository accountRepository) {
        this.accountRepository = accountRepository;
    }

    @Override
    public UserDetails loadUserByUsername(String username) {
        Account account = accountRepository.findByUsername(username)
                .orElseThrow(() ->
                        new UsernameNotFoundException("Account not found"));

        List<GrantedAuthority> authorities = account.getAuthorities().stream()
                .map(SimpleGrantedAuthority::new)
                .toList();

        return new AppUserPrincipal(
                account.getId(),
                account.getTenantId(),
                account.getUsername(),
                account.getPasswordHash(),
                authorities
        );
    }
}
```

### 4.3. Using `@WithUserDetails` in Tests

The controller can inject the custom principal type and return its custom fields:

```java
record ProfileResponse(Long accountId, String tenantId) {}

@RestController
class ProfileController {

    @GetMapping("/me")
    ProfileResponse me(@AuthenticationPrincipal AppUserPrincipal principal) {
        return new ProfileResponse(
                principal.getAccountId(),
                principal.getTenantId()
        );
    }
}
```

```java
@SpringBootTest
@AutoConfigureMockMvc
class AppProfileSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithUserDetails(
        value = "mai",
        userDetailsServiceBeanName = "appUserDetailsService"
    )
    void controllerReceivesCustomPrincipal() throws Exception {
        Object principal = SecurityContextHolder.getContext()
                .getAuthentication()
                .getPrincipal();

        assertThat(principal).isInstanceOf(AppUserPrincipal.class);
        AppUserPrincipal appUser = (AppUserPrincipal) principal;
        assertThat(appUser.getAccountId()).isEqualTo(42L);
        assertThat(appUser.getTenantId()).isEqualTo("tenant-a");

        mockMvc.perform(get("/me"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.accountId").value(42L))
                .andExpect(jsonPath("$.tenantId").value("tenant-a"));
    }
}
```

Requirement: user `mai` must exist in the service's data source before the annotation is processed. If fixtures are created in `@BeforeEach`, consider `setupBefore = TestExecutionEvent.TEST_EXECUTION`. `@WithUserDetails` loads the principal returned by the service, but does not verify passwords through `AuthenticationManager`.

## 5. Approach 2: Passing a Custom Principal for a Single `MockMvc` Request

If you want to supply a principal per request without calling `UserDetailsService`, you can use the `user(UserDetails)` request post-processor:

```java
@Test
void requestUsesCustomPrincipal() throws Exception {
    AppUserPrincipal principal = new AppUserPrincipal(
            42L,
            "tenant-a",
            "mai",
            "{noop}test-only",
            List.of(new SimpleGrantedAuthority("report:read"))
    );

    mockMvc.perform(get("/me").with(user(principal)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.accountId").value(42L));
}
```

Important import:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
```

The `user(UserDetails)` overload uses the exact `UserDetails` instance passed in as the principal for that test request. This is helpful when you:

- Want to test multiple tenants or account IDs within the same test class.
- Do not need to test `UserDetailsService` or the repository.
- Want to construct custom principal scenarios quickly without seeding a database.

Note: `user(principal)` is a `MockMvc` request post-processor, not an attribute of `@WithMockUser`. With this approach, each request carries the identity attached directly to the request; do not confuse it with annotations that set up context for the test method lifecycle.

## 6. Approach 3: Creating a Custom Annotation with `@WithSecurityContext`

When a principal needs custom data without depending on a database, or when you want to reuse fixtures across many tests, you can create a custom annotation. Spring Security Test supports the `@WithSecurityContext` meta-annotation, linking your annotation to a factory that builds the `SecurityContext`.

### 6.1. Defining the Annotation

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithSecurityContext(factory = WithAppUserSecurityContextFactory.class)
public @interface WithAppUser {
    long accountId() default 42L;
    String tenantId() default "tenant-a";
    String username() default "mai";
    String[] authorities() default {"report:read"};
}
```

### 6.2. Factory Creating the `SecurityContext`

```java
public class WithAppUserSecurityContextFactory
        implements WithSecurityContextFactory<WithAppUser> {

    @Override
    public SecurityContext createSecurityContext(WithAppUser annotation) {
        List<GrantedAuthority> authorities =
                Arrays.stream(annotation.authorities())
                        .map(SimpleGrantedAuthority::new)
                        .toList();

        AppUserPrincipal principal = new AppUserPrincipal(
                annotation.accountId(),
                annotation.tenantId(),
                annotation.username(),
                "{noop}test-only",
                authorities
        );

        Authentication authentication =
                new UsernamePasswordAuthenticationToken(
                        principal,
                        principal.getPassword(),
                        principal.getAuthorities()
                );

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

The factory creates an authenticated token using the three-argument constructor of `UsernamePasswordAuthenticationToken`, then places it into a fresh context. Do not use the two-argument constructor here, because that constructor creates an unauthenticated token.

### 6.3. Using the Annotation

```java
@Test
@WithAppUser(
    accountId = 100L,
    tenantId = "tenant-b",
    username = "linh",
    authorities = {"report:read", "report:approve"}
)
void customAnnotationBuildsPrincipal() {
    AppUserPrincipal principal = (AppUserPrincipal)
            SecurityContextHolder.getContext()
                    .getAuthentication()
                    .getPrincipal();

    assertThat(principal.getAccountId()).isEqualTo(100L);
    assertThat(principal.getTenantId()).isEqualTo("tenant-b");
    assertThat(principal.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactlyInAnyOrder("report:read", "report:approve");
}
```

Imports for the factory:

```java
import java.util.Arrays;
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContext;
import org.springframework.security.test.context.support.WithSecurityContextFactory;
```

For a custom annotation, declare `@Retention(RUNTIME)` so Spring Test can read it at runtime, and an appropriate `@Target` if you want to place it on methods or classes. You can also expose a `setupBefore` attribute on `@WithSecurityContext` if you need to adjust when the context is created.

## 7. Comparing the Three Ways to Create Custom Principals

| Approach | Principal Source | Requires `UserDetailsService`? | Best Suited When |
| --- | --- | --- | --- |
| `@WithUserDetails` | Service loads by username | Yes | You want the real principal and authorities supplied by the application |
| `.with(user(customUserDetails))` | Test-created object per request | No | Each request needs its own fixture without testing the service |
| `@WithSecurityContext` | Custom factory | Not required | You want a reusable annotation creating custom authentication/principals |

`@WithMockUser` remains a good choice when you only need a simple username and permissions. There is no need to switch every test to a custom principal if the controller does not use custom fields.

## 8. Testing Authorization with Custom Principals

Custom principals frequently carry tenant or account IDs. Tests should not merely assert that the controller reads those fields; verify that the security policy actually enforces them.

Service example:

```java
@PreAuthorize("@tenantAccess.canRead(#tenantId, authentication.principal)")
public Report loadReport(String tenantId) {
    // ...
}
```

In tests, create principals with specific tenants and verify:

| Principal | Resource Tenant | Expected Outcome |
| --- | --- | --- |
| `accountId=42, tenantId=tenant-a` | `tenant-a` | Allowed |
| `accountId=42, tenantId=tenant-a` | `tenant-b` | Denied |
| Principal missing tenant | `tenant-a` | Denied or validation error per contract |
| Anonymous principal | `tenant-a` | Cannot access private resources |

If using `@PreAuthorize`, enable method security and invoke the bean through the Spring proxy. If testing over HTTP, use `MockMvc` with real security filters to verify both authentication and authorization.

## 9. Limitations with JWT, OAuth2, and OIDC

Not every principal implements `UserDetails`. In a JWT Resource Server, the principal is typically `Jwt`; with OAuth2 Login it may be `OAuth2User`; with OIDC Login it is `OidcUser`. `@WithUserDetails` does not create those types merely because they have a username or authorities.

| Principal Type Expected by Application | Appropriate Spring Security Test Tool |
| --- | --- |
| Custom `UserDetails` | `@WithUserDetails`, `user(customUserDetails)` |
| `Jwt` | `jwt()` in `MockMvc`, `mockJwt()` in `WebTestClient` |
| `OAuth2User` | `oauth2Login()` or corresponding OAuth2 configurer |
| `OidcUser` | `oidcLogin()` |
| Fully custom `Authentication` or principal | `@WithSecurityContext` or custom request post-processor |

JWT example:

```java
mockMvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
                .subject("client-42")
                .claim("tenant_id", "tenant-a")
        )))
    .andExpect(status().isOk());
```

The `jwt()` helper creates a mock JWT authentication to test authorization. It does not verify signatures, issuer, audience, or expiration of a real token. If the application converts a `tenant_id` claim into a field on a custom principal, test that JWT converter/mapper separately.

## 10. Reactive: Testing Principals and Context with `WebTestClient`

Spring WebFlux propagates the security context via the Reactor Context. `WebTestClient` helpers allow setting a mock user or JWT per request. Simple user example:

```java
webTestClient
    .mutateWith(mockUser().roles("USER"))
    .get()
    .uri("/me")
    .exchange()
    .expectStatus().isOk();
```

Or with JWT:

```java
webTestClient
    .mutateWith(mockJwt().jwt(jwt -> jwt
            .subject("client-42")
            .claim("tenant_id", "tenant-a")
    ))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

These snippets are illustrative skeletons; configure `WebTestClient` with Spring Security and the application's Reactive controllers and security chain. When an application uses only `ReactiveUserDetailsService`, synchronous `@WithUserDetails` cannot call a service returning `Mono<UserDetails>`; use Reactive configurers or write dedicated fixtures.

`mockUser()` creates a mock identity following the standard user model; do not assume it constructs arbitrary application-specific principal classes. If a Reactive controller requires `AppUserPrincipal`, test the Reactive authentication flow or the converter building that principal with appropriate fixtures, then verify the principal type and properties through the endpoint. For JWT, use `mockJwt()` when the controller expects `Jwt`; if a custom principal is mapped from claims, test that mapping step separately.

Avoid reading `SecurityContextHolder` under the assumption that the context always resides on the current thread in WebFlux. Verify results via `WebTestClient` or access the Reactor Context through Spring Security Reactive mechanisms.

## 11. Common Mistakes and How to Handle Them

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `@WithMockUser` causes `@AuthenticationPrincipal AppUserPrincipal` to be null | Default principal is Spring's `User` | Use `@WithUserDetails`, `user(customUserDetails)`, or a custom factory |
| Casting principal throws `ClassCastException` | Incompatible runtime type | Inspect `Authentication.getPrincipal()` before casting |
| `@WithUserDetails` cannot find the bean | Test context lacks the service | Load the bean via test config or use `@SpringBootTest` |
| Custom principal is missing a field | Service/factory failed to map the field | Check constructors and mappers |
| Authorities are right yet tenant check fails | Test granted roles without setting tenant context | Build the principal with the right tenant and verify the policy |
| `@WithSecurityContext` is not recognized | Annotation lacks runtime retention or factory has wrong generic type | Check meta-annotation, `@Retention`, and factory |
| JWT test fails because controller expects `AppUserPrincipal` | JWT helper creates a `Jwt` principal | Use the matching JWT converter or test the right principal type |
| WebFlux does not see the principal | Missing security configurer / Reactor Context integration | Configure `WebTestClient` with Spring Security |

When a test fails, verify in order: **runtime type of the principal → where the principal was created → authorities → domain attributes → security chain or method security**. This separates principal-type errors from authorization failures.

## 12. Practice Exercise

A multi-tenant application has `AppUserPrincipal` containing `accountId`, `tenantId`, `username`, and authorities. Endpoints:

- `GET /tenant/{tenantId}/reports` requires `report:read` and the user belonging to that tenant.
- `POST /tenant/{tenantId}/reports/publish` requires `report:publish` and valid CSRF.

Complete the following:

1. Create `AppUserPrincipal implements UserDetails` with `accountId` and `tenantId`.
2. Have `UserDetailsService` return that principal; write a test using `@WithUserDetails`.
3. Use `user(customUserDetails)` to build two requests with different tenants and compare outcomes.
4. Create a `@WithAppUser` annotation using `@WithSecurityContext` to reuse fixtures.
5. Write tests where a matching tenant is allowed and a mismatched tenant is denied.
6. Try `@WithMockUser` against a controller expecting `AppUserPrincipal`; observe the behavior when the principal type mismatches.
7. If the API uses JWT, write a `jwt()` test inspecting the `tenant_id` claim; write a separate test for the converter mapping claims into the principal/authorities.

**Self-check question:** Can you use `@WithMockUser(username = "mai")` and cast the principal to `AppUserPrincipal`? **No.** This annotation creates a default `User` principal; to get a custom principal, create the exact type using `@WithUserDetails`, a request post-processor, or `@WithSecurityContext`.

## 13. Takeaway

`@WithMockUser` only creates a default principal of type `org.springframework.security.core.userdetails.User`, so it cannot provide custom application-specific principal fields. When a custom principal implements `UserDetails`, use `@WithUserDetails` to load it from a service or `user(customUserDetails)` to attach it per `MockMvc` request. When a custom factory is needed, create an annotation with `@WithSecurityContext`. For JWT/OAuth2/OIDC, pick the helper matching the principal type, and always verify both principal type and authorities before concluding an endpoint is properly protected.
