# `authorities` and Explicit Authority Names in `@WithMockUser`

## 1. Problem to Solve

In an application protected by Spring Security, being **authenticated** is not enough to access every resource. A user may be allowed to view reports but not approve them; a support agent may read customer profiles but not delete them. Permissions like `report:read`, `report:approve`, or `customer:delete` are typically represented as **authorities**.

When writing tests with the `spring-security-test` library, `@WithMockUser(authorities = ...)` lets you assign these authorities directly to a mock identity. You do not need to create a real account, log in with a password, issue a JWT, or call an OAuth2/OIDC server just to verify authorization rules in isolation.

This lesson belongs to the **User Annotations** chapter of the **SPRING_SECURITY_TESTING** module. The goal is to understand the exact values that `authorities` places into `SecurityContext` and how those values are matched via `MockMvc` on Servlet or `WebTestClient` on Reactive. This enables you to verify both **allowed** and **denied** HTTP requests and recognize when to mock JWT/OAuth2/OIDC instead of using `@WithMockUser`.

After this lesson, you will be able to:

- Use `authorities` to grant one or more specific permissions to a mock user.
- Distinguish the exact matching of `hasAuthority`/`hasAnyAuthority` from the `ROLE_` convention of `roles`/`hasRole`.
- Explain why mismatches in letter case, delimiters, or prefixes cause `403 Forbidden`.
- Inspect authorities in `Authentication`, the default principal, and HTTP request outcomes.
- Write positive, negative, anonymous, and CSRF-enabled POST tests inside a real Spring Security context.

## 2. Where Do Authorities Live?

In Spring Security, `Authentication` holds the authenticated identity and a collection of `GrantedAuthority` objects. Each `GrantedAuthority` typically carries a permission string:

```text
SecurityContext
  └── Authentication (authenticated)
        ├── principal: User(username = "mai")
        └── authorities:
              ├── SimpleGrantedAuthority("report:read")
              └── SimpleGrantedAuthority("report:approve")
```

`@WithMockUser` creates the `SecurityContext` for a test through the Spring Test infrastructure. The default principal is `org.springframework.security.core.userdetails.User`, and the `Authentication` is typically a `UsernamePasswordAuthenticationToken`. This data is pre-populated in an **authenticated** state, meaning the annotation does not verify passwords, JWT signatures, or real login sessions.

An authority can take many naming forms:

| Authority Example | Illustrative Meaning | Naming Convention |
| --- | --- | --- |
| `report:read` | Allowed to read reports | Fine-grained application-defined permission |
| `report:approve` | Allowed to approve reports | Fine-grained application-defined permission |
| `customer:delete` | Allowed to delete customer profiles | Fine-grained application-defined permission |
| `ROLE_ADMIN` | Holds the `ADMIN` role | Spring Security's default role convention |
| `SCOPE_reports.read` | Scope `reports.read` mapped to an authority | Common default convention in JWT Resource Servers |

There is no mandatory `object:action` format for all applications. Spring Security compares the **granted authority string** with the **string required by the authorization rule**; naming conventions belong to the system's policy design.

## 3. Declaring an Explicit Authority

Example of a test requiring a user with permission to read reports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "mai", authorities = "report:read")
void readerCanAccessReports() {
    // User "mai" has exact authority "report:read".
}
```

The `authorities` attribute accepts a string array, so passing a single string or an array literal are both valid:

```java
@WithMockUser(authorities = "report:read")
// Equivalent to:
@WithMockUser(authorities = {"report:read"})
```

With `authorities`, Spring Security Test **preserves the declared value verbatim**. It does not automatically prepend `ROLE_`, `SCOPE_`, change letter case, or alter delimiters.

```text
@WithMockUser(authorities = "report:read")
                 │
                 ▼
GrantedAuthority("report:read")
                 │
                 ▼
hasAuthority("report:read")      → matches
hasAuthority("REPORT_READ")      → does not match
hasAuthority("ROLE_report:read") → does not match
```

For example:

```java
@WithMockUser(username = "mai", authorities = "Report:Read")
```

does not satisfy a rule requiring `hasAuthority("report:read")`, because **`Report:Read` differs from `report:read`**. Authority values are not automatically normalized when creating the test context; if the project's rule uses `report.read`, declare that exact string.

## 4. Multiple Authorities and `SecurityContext` Data

An identity can hold multiple permissions:

```java
@Test
@WithMockUser(
    username = "linh",
    authorities = {"report:read", "report:approve", "audit:view"}
)
void principalHasExplicitPermissions() {
    Authentication authentication = SecurityContextHolder.getContext()
            .getAuthentication();

    assertThat(authentication.isAuthenticated()).isTrue();
    assertThat(authentication.getName()).isEqualTo("linh");
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactlyInAnyOrder(
                    "report:read",
                    "report:approve",
                    "audit:view"
            );
}
```

Types used above:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import static org.assertj.core.api.Assertions.assertThat;
```

This is a Spring Test-based test, such as `@SpringBootTest`, `@WebMvcTest`, or `@ExtendWith(SpringExtension.class)` with an appropriate context. `WithSecurityContextTestExecutionListener` processes the annotation to populate the `SecurityContext` before the test method runs.

To verify the presence of individual permissions, prefer `contains` or `containsExactlyInAnyOrder` rather than relying on list ordering, unless ordering is actually part of a contract your application requires.

### Do Not Confuse the Principal with Authorities

`@WithMockUser(username = "linh", authorities = "report:read")` still creates a Spring Security `User` principal. The `authorities` attribute only controls the `GrantedAuthority` list; it **does not turn the principal into** your project's user entity, `Jwt`, `OAuth2User`, or `OidcUser`.

If application code requires a custom principal with `tenantId`, `userId`, or token claims, you need another testing mechanism such as `@WithUserDetails`, `@WithSecurityContext`, or JWT/OAuth2/OIDC mock support. Granting the right authorities does not satisfy a **principal type** requirement.

## 5. How `authorities` Differs from `roles`

This is the core distinction:

| Annotation | Actual Authority | Matching Rule |
| --- | --- | --- |
| `@WithMockUser(roles = "ADMIN")` | `ROLE_ADMIN` | `hasRole("ADMIN")` |
| `@WithMockUser(authorities = "ADMIN")` | `ADMIN` | `hasAuthority("ADMIN")` |
| `@WithMockUser(authorities = "ROLE_ADMIN")` | `ROLE_ADMIN` | `hasRole("ADMIN")` or `hasAuthority("ROLE_ADMIN")` |
| `@WithMockUser(authorities = "report:read")` | `report:read` | `hasAuthority("report:read")` |
| `@WithMockUser(authorities = "SCOPE_reports.read")` | `SCOPE_reports.read` | `hasAuthority("SCOPE_reports.read")` |

`roles = "ADMIN"` generates `ROLE_ADMIN` because Spring Security Test applies the `ROLE_` prefix by convention. In contrast, `authorities = "ADMIN"` **does not** add a prefix automatically.

Thus, the following combinations produce different outcomes under the default role rule:

```java
// Satisfies hasRole("ADMIN"):
@WithMockUser(roles = "ADMIN")

// Also satisfies hasRole("ADMIN"):
@WithMockUser(authorities = "ROLE_ADMIN")

// Does not satisfy hasRole("ADMIN"):
@WithMockUser(authorities = "ADMIN")
```

### When Both `roles` and `authorities` Are Declared

When `authorities` is **non-empty**, the explicit permission list takes precedence and `roles` is not used to generate additional authorities:

```java
@WithMockUser(
    username = "linh",
    roles = "ADMIN",
    authorities = "report:read"
)
// Effective authority: report:read
// ROLE_ADMIN is not automatically added.
```

To combine a role and a fine-grained permission, list them directly:

```java
@WithMockUser(authorities = {"ROLE_ADMIN", "report:read"})
```

A common pitfall is writing `@WithMockUser(roles = "ADMIN", authorities = "report:read")` and expecting a test calling an endpoint protected by `hasRole("ADMIN")` to succeed. Without `ROLE_ADMIN` in the authority list, that rule denies access.

> **Selection rule of thumb:** `roles` fits when the policy uses roles with the default prefix; `authorities` fits when you need exact control over each permission string or need to combine roles with fine-grained permissions.

## 6. Matching Permissions with `hasAuthority` and `hasAnyAuthority`

Spring Security provides common rules:

```java
.hasAuthority("report:read")
.hasAnyAuthority("report:read", "report:approve")
.hasRole("ADMIN")
.hasAnyRole("READER", "ADMIN")
```

Suppose a user has exactly two authorities: `report:read` and `audit:view`. Then:

| Rule Under Verification | Outcome | Explanation |
| --- | --- | --- |
| `hasAuthority("report:read")` | Allowed | Exact string match present |
| `hasAuthority("report:approve")` | Denied | Missing required authority |
| `hasAnyAuthority("audit:view", "report:approve")` | Allowed | Has `audit:view`; only one permission is needed |
| `hasAnyAuthority("report:approve", "customer:delete")` | Denied | Holds none of the listed permissions |
| `hasRole("ADMIN")` | Denied by default | Missing `ROLE_ADMIN` |

`hasAnyAuthority` is an **OR** condition: the user only needs one of the listed authorities, not all of them. If business logic requires both permissions, construct an explicit AND condition.

In method security, you can use:

```java
@PreAuthorize("hasAuthority('report:approve')")
public void approveReport(long reportId) {
    // ...
}

@PreAuthorize("hasAuthority('report:read') and hasAuthority('audit:view')")
public void readSensitiveAudit(long reportId) {
    // ...
}
```

`@PreAuthorize` annotations are enforced only when the application has enabled the corresponding method security support, such as `@EnableMethodSecurity`. If method security is not enabled, a passing test does not prove the expression was evaluated.

## 7. End-to-End Example: HTTP Verification with `MockMvc`

The following example models a reporting system with three actions:

- `GET /reports/{id}` requires `report:read`.
- `POST /reports/{id}/approve` requires `report:approve`.
- `GET /admin/reports` requires the `ADMIN` role, corresponding to authority `ROLE_ADMIN` by convention.

The goal is to test **exact authority strings**, distinguish `200 OK`, `204 No Content`, `401 Unauthorized`, and `403 Forbidden`, and rule out CSRF errors when evaluating POST authorization.

### 7.1. Project Dependencies

A Spring Boot Servlet project using Gradle needs Spring MVC, Spring Security, JUnit 5, and Spring Security Test:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

This example targets Spring Boot 3 / Spring Security 6 and Java 17+. In a different Spring Boot generation, starter names or test annotation packages may vary; check against your actual version. The Java classes below are assumed to be in the same package so importing application classes does not clutter the example.

### 7.2. Sample Controller

```java
// ReportController.java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/reports/{id}")
    String getReport(@PathVariable long id) {
        return "report-" + id;
    }

    @PostMapping("/reports/{id}/approve")
    ResponseEntity<Void> approveReport(@PathVariable long id) {
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/admin/reports")
    String adminReports() {
        return "admin-ok";
    }
}
```

The endpoints are intentionally simple so the tests focus on HTTP protection rather than database or business logic.

### 7.3. `SecurityFilterChain` Using Explicit Authorities

```java
// ReportSecurityConfig.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/admin/reports")
                    .hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, "/reports/*")
                    .hasAuthority("report:read")
                .requestMatchers(HttpMethod.POST, "/reports/*/approve")
                    .hasAuthority("report:approve")
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        // CSRF remains enabled for POST.
        return http.build();
    }
}
```

This configuration does not grant `report:read` to users on its own. It only states that requests to that endpoint **require** an authority with the matching string. Supplying the authority belongs to the authentication layer or, in tests, to `@WithMockUser`.

### 7.4. Complete Test Class

```java
// ReportControllerSecurityTest.java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(ReportController.class)
@Import(ReportSecurityConfig.class)
class ReportControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "mai", authorities = "report:read")
    void readerCanGetReport() throws Exception {
        Authentication authentication = SecurityContextHolder.getContext()
                .getAuthentication();

        assertThat(authentication.getName()).isEqualTo("mai");
        assertThat(authentication.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("report:read");

        mockMvc.perform(get("/reports/42"))
                .andExpect(status().isOk())
                .andExpect(content().string("report-42"));
    }

    @Test
    @WithMockUser(authorities = "Report:Read")
    void permissionNameIsCaseSensitive() throws Exception {
        mockMvc.perform(get("/reports/42"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "report:read")
    void readerCannotApproveWithoutPermission() throws Exception {
        mockMvc.perform(post("/reports/42/approve").with(csrf()))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "report:approve")
    void approverCanApproveWithCsrf() throws Exception {
        mockMvc.perform(post("/reports/42/approve").with(csrf()))
                .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(
            authorities = {"report:read", "report:approve", "ROLE_ADMIN"}
    )
    void multipleExplicitAuthoritiesPermitSeveralActions() throws Exception {
        mockMvc.perform(get("/reports/42"))
                .andExpect(status().isOk());
        mockMvc.perform(post("/reports/42/approve").with(csrf()))
                .andExpect(status().isNoContent());
        mockMvc.perform(get("/admin/reports"))
                .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(authorities = "ADMIN")
    void bareAdminAuthorityDoesNotMatchHasRoleAdmin() throws Exception {
        mockMvc.perform(get("/admin/reports"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN", authorities = "report:read")
    void explicitAuthoritiesTakePriorityOverRoles() throws Exception {
        Authentication authentication = SecurityContextHolder.getContext()
                .getAuthentication();
        assertThat(authentication.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("report:read");

        mockMvc.perform(get("/admin/reports"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithAnonymousUser
    void anonymousCannotReadReport() throws Exception {
        mockMvc.perform(get("/reports/42"))
                .andExpect(status().isUnauthorized());
    }
}
```

### 7.5. Why Does Each Case Produce That Result?

| Identity / Authority | Request | Expected Result | Cause |
| --- | --- | --- | --- |
| `report:read` | `GET /reports/42` | `200` | Exact match for `hasAuthority("report:read")` |
| `Report:Read` | `GET /reports/42` | `403` | Letter case mismatch |
| `report:read` | `POST /reports/42/approve` + CSRF | `403` | Missing `report:approve` |
| `report:approve` | `POST /reports/42/approve` + CSRF | `204` | Sufficient permission and valid CSRF |
| `report:read`, `report:approve`, `ROLE_ADMIN` | All three endpoints | `200`, `204`, `200` | Holds each required permission |
| `ADMIN` | `GET /admin/reports` | `403` | `hasRole("ADMIN")` requires `ROLE_ADMIN` by default |
| `roles = "ADMIN"` with `authorities = "report:read"` | `GET /admin/reports` | `403` | Explicit authorities take precedence |
| Anonymous | `GET /reports/42` | `401` | HTTP Basic rejects unauthenticated requests |

**Distinguishing authorization errors from CSRF errors:** when CSRF is enabled, `POST`, `PUT`, `PATCH`, and `DELETE` typically require a valid CSRF token. If a POST request lacks a token, Spring Security may return `403` before checking authorities. Thus, in `readerCannotApproveWithoutPermission`, `.with(csrf())` isolates the denial reason as **missing the `report:approve` permission**. `@WithMockUser` does not generate a CSRF token automatically.

**Distinguishing `401` from `403`:** in the HTTP Basic setup above, unauthenticated guests receive `401`; authenticated users lacking the authority receive `403`. If the application uses form login, unauthenticated guests may be redirected to the login page. Therefore, the expected HTTP status for anonymous clients must be derived from the specific security configuration.

## 8. Placing `authorities` on a Class or on a Method?

If many test cases share a common permission, place the annotation on the class:

```java
@WithMockUser(username = "reader-user", authorities = "report:read")
class ReportAccessTest {

    @Test
    void defaultReaderCanOpenReport() {
        // Uses report:read from the class-level annotation.
    }

    @Test
    @WithMockUser(
        username = "approver-user",
        authorities = {"report:read", "report:approve"}
    )
    void approverHasBothPermissions() {
        // Method-level annotation replaces the class configuration.
    }

    @Test
    @WithAnonymousUser
    void guestCannotOpenReport() {
        // Anonymous context replaces the context containing report:read.
    }
}
```

A method-level annotation **overrides**, rather than merges with, the class-level annotation. If the class has `report:read` while a method only declares `report:approve`, that method **does not automatically gain** `report:read`. List every permission that the test case requires.

Spring Test sets up and clears `SecurityContext` around each test lifecycle; never write a test assuming authorities from a previous method will remain for the next method.

## 9. `WebTestClient` in Reactive Applications

In WebFlux, `@WithMockUser(authorities = "report:read")` likewise represents a mock user with authority `report:read`. The difference is that Spring Security Reactive binds security details to the **Reactor Context**, rather than relying solely on a Servlet-style `ThreadLocal` `SecurityContextHolder`.

Test structure example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(ReactiveReportController.class)
@Import(ReactiveReportSecurityConfig.class)
class ReactiveReportSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    @WithMockUser(authorities = "report:read")
    void readerCanGetReport() {
        webTestClient.get().uri("/reports/42")
                .exchange()
                .expectStatus().isOk();
    }
}
```

This is an **illustrative skeleton**: the application must supply `ReactiveReportController`, `ReactiveReportSecurityConfig`, and a `SecurityWebFilterChain` with matching policies. Spring Security Test's Reactor integration must be enabled for annotations to take effect in reactive pipelines.

If you need to swap authorities **per request** instead of annotating the whole method, you can use `SecurityMockServerConfigurers.mockUser`:

```java
// static imports from SecurityMockServerConfigurers: mockUser, csrf
webTestClient
    .mutateWith(mockUser("mai").authorities(
            new SimpleGrantedAuthority("report:approve")
    ))
    .mutateWith(csrf())
    .post()
    .uri("/reports/42/approve")
    .exchange()
    .expectStatus().isNoContent();
```

This snippet assumes `WebTestClient` is already configured with Spring Security support; `SimpleGrantedAuthority` comes from `org.springframework.security.core.authority`. For POST, `csrf()` helps verify the result is due to the **right authority** and a CSRF-valid request. Do not mistakenly use `MockMvc` request post-processors with `WebTestClient`.

## 10. When Authorities Come from JWT, OAuth2, or OIDC

In Resource Server applications, permission data may originate from token claims, for example:

```json
{
  "sub": "mai",
  "scope": "reports.read reports.approve"
}
```

With Spring Security's common default JWT converter, scopes are mapped to `SCOPE_reports.read` and `SCOPE_reports.approve`. If an API checks `hasAuthority("SCOPE_reports.read")`, a pure authorization test can be written as:

```java
@WithMockUser(authorities = "SCOPE_reports.read")
```

However, this test only proves **the authorization outcome once that authority already exists**. It does not prove that the Resource Server reads the right claim, verifies the JWT signature, validates issuer/audience, or translates claims into authorities correctly in production. `@WithMockUser`'s principal is still a mock `User`, not a `Jwt`.

To simulate a JWT request in `MockMvc`, use Spring Security Test's `jwt()`:

```java
mockMvc.perform(get("/reports/42")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("report:read")
        )))
    .andExpect(status().isOk());
```

This is a usage pattern requiring appropriate endpoint and Resource Server configuration. With `WebTestClient`, you can use `mockJwt()`; for OAuth2 Login or OIDC applications, tools such as `oauth2Login()` and `oidcLogin()` apply in their respective contexts. Claim-converter tests and real token verification tests must be designed separately to cover the full expected behavior.

### Custom Authorities and Multi-Tenancy

In multi-tenant systems, an authority name alone may not suffice to decide access. For example, two users both hold `report:read`, yet each may only read reports belonging to their own organization. `@WithMockUser(authorities = "report:read")` only tests **coarse/general access permission**; it does not populate `tenantId`, ownership relationships, or custom user data.

If logic also requires JWT claims, custom principal attributes, or object-level authorization, create fixtures reflecting those conditions and write allowed/denied cases at the appropriate processing layer.

## 11. Common Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `authorities = "ADMIN"` yet `hasRole("ADMIN")` returns `403` | Default policy expects `ROLE_ADMIN` | Use `roles = "ADMIN"` or `authorities = "ROLE_ADMIN"` |
| `authorities = "Report:Read"` fails `hasAuthority("report:read")` | Letter case mismatch | Match the exact permission name from the policy |
| `authorities = "report_read"` fails `hasAuthority("report:read")` | Delimiter mismatch | Use a consistent naming convention |
| Declaring `roles` and `authorities` causes the role to vanish | Non-empty `authorities` takes precedence | List both `ROLE_ADMIN` and fine-grained permissions in `authorities` |
| `@WithMockUser` has the right permission but controller cannot inject `Jwt` | Default principal is `User` | Use mock JWT/OAuth2/OIDC or a custom security context |
| Authorized user calling POST still gets `403` | Likely missing CSRF token | Add valid CSRF and inspect the security chain |
| Anonymous user does not receive `401` as the test expects | Application uses another entry point, e.g., form login | Check the unauthenticated response policy |
| Test always returns `200` even after changing authorities | Security filters or real policy may not be applied | Check `MockMvc`/`WebTestClient` and security test setup |
| `@PreAuthorize` does not block despite missing authority | Method security not enabled or call bypasses proxy | Verify `@EnableMethodSecurity` and how the method is invoked |
| Test uses `SCOPE_...` but real tokens lack that permission | Scope/claim converter has not been verified | Also test `JwtGrantedAuthoritiesConverter` and Resource Server config |

When encountering `403 Forbidden`, check in order: **whether the request passed CSRF**, **what `GrantedAuthority` values `Authentication` actually holds**, and **the exact string the policy requires**. This separates permission issues from request-construction mistakes.

## 12. Practice Exercise

Suppose an API has three actions:

| Endpoint | Security Rule |
| --- | --- |
| `GET /invoices/{id}` | `hasAuthority("invoice:read")` |
| `POST /invoices/{id}/pay` | `hasAuthority("invoice:pay")` and valid CSRF |
| `GET /admin/invoices` | `hasRole("ADMIN")` |

Write a test class covering these scenarios:

1. With `@WithMockUser(authorities = "invoice:read")`, assert that `SecurityContext` holds exactly `invoice:read`, then call `GET /invoices/7`; expect it to be permitted.
2. With the same identity, send `POST /invoices/7/pay` with CSRF and verify it is denied due to missing `invoice:pay`.
3. Try `@WithMockUser(authorities = "invoice:pay")`; expect `POST /invoices/7/pay` with CSRF to succeed while `GET /invoices/7` is denied if read permission is required.
4. Create an identity carrying `invoice:read`, `invoice:pay`, and `ROLE_ADMIN` in the same `authorities` array; verify all three actions are allowed.
5. Use `@WithMockUser(authorities = "ADMIN")` and explain why it does not pass `hasRole("ADMIN")` in the default configuration.
6. Declare `@WithMockUser(roles = "ADMIN", authorities = "invoice:read")`; observe the actual authority and explain why `ROLE_ADMIN` is not added.
7. Create an anonymous guest test case with `@WithAnonymousUser`; compare the actual response against what HTTP Basic or form login requires in the application.

**Hint for task 4:** use `@WithMockUser(authorities = {"invoice:read", "invoice:pay", "ROLE_ADMIN"})`. For task 5, `ADMIN` differs from `ROLE_ADMIN`; for task 6, `authorities` has a value so it takes precedence over `roles`.

## 13. Takeaway

`@WithMockUser(authorities = "...")` assigns **the exact declared permission strings** into `Authentication`; it neither prepends `ROLE_` nor normalizes names. `hasAuthority` requires the matching string, whereas `hasRole("ADMIN")` looks for `ROLE_ADMIN` by default. If `authorities` is non-empty, it takes precedence over `roles`; to grant multiple permission types, list all of them in the `authorities` array.

When verifying HTTP with `MockMvc` or `WebTestClient`, always test both allowed and denied cases, ensure security filters are active, and keep authorization errors distinct from CSRF errors. For JWT/OAuth2/OIDC, remember that **setting mock authorities** only tests authorization; real identity creation, claim conversion, and token verification require their own dedicated tests.
