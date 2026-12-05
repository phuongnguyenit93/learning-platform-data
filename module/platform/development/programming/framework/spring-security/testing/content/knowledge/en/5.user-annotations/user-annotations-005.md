# Distinguishing `ROLE_*` from `SCOPE_*` in Authorization Conditions

## 1. Why Are There Two Prefixes for Permissions?

In Spring Security, a request may be successfully authenticated and still receive `403 Forbidden` if the identity does not carry the right permission. For example, a user granted the administrative role `ADMIN` can call an admin API; a client application granted the OAuth2 scope `reports.read` can read reports. Those two permission types typically appear in `Authentication` as the strings:

```text
ROLE_ADMIN
SCOPE_reports.read
```

The key point: **both `ROLE_` and `SCOPE_` can appear in `GrantedAuthority`, yet they come from different conventions**. Spring Security does not automatically treat `ROLE_ADMIN` as equivalent to `SCOPE_ADMIN` or `SCOPE_reports.read`. The authorization check compares the actual authorities against the required string.

This lesson belongs to the **User Annotations** chapter of the **SPRING_SECURITY_TESTING** module, where learners use `spring-security-test`, `@WithMockUser`, `SecurityContext`, `MockMvc`, and `WebTestClient` to verify authentication, authorization, and HTTP protection on both Servlet and Reactive stacks. This topic also lays the foundation for testing mocked JWT/OAuth2/OIDC and distinguishing allowed cases from denied cases.

After this lesson, you will be able to:

- Explain why `@WithMockUser(roles = "ADMIN")` creates `ROLE_ADMIN`, whereas a JWT with scope `reports.read` is typically mapped to `SCOPE_reports.read`.
- Use `hasRole`, `hasAnyRole`, `hasAuthority`, and `hasAnyAuthority` appropriately for your authority data.
- Write tests that intentionally construct distinct `ROLE_` and `SCOPE_` values to catch misconfigured authorization policies.
- Understand the scope of `@WithMockUser`, `jwt()`, and `mockJwt()`, especially when the application uses a custom claim converter.
- Design HTTP tests covering `200`, `204`, `401`, `403`, and CSRF protection.

## 2. Common Foundation: `GrantedAuthority`

Spring Security represents granted permissions using the `GrantedAuthority` interface. In the common case, `SimpleGrantedAuthority` holds a permission name as a `String`. Authorities reside in `Authentication.getAuthorities()`:

```java
Authentication authentication = SecurityContextHolder.getContext()
        .getAuthentication();

for (GrantedAuthority authority : authentication.getAuthorities()) {
    System.out.println(authority.getAuthority());
}
```

Example output might be:

```text
ROLE_ADMIN
SCOPE_reports.read
SCOPE_reports.write
```

This list is the set of permissions evaluated by **authorization rules**. Spring Security does not require every authority to carry a fixed prefix; `report:approve` or `invoice:read` are equally valid names if the application defines them that way.

| Concept | Example at Business or Token Layer | Typical Authority | Key Point to Remember |
| --- | --- | --- | --- |
| Role | `ADMIN` | `ROLE_ADMIN` | `ROLE_` prefix is used by the default role convention |
| Role | `READER` | `ROLE_READER` | `hasRole("READER")` requires `ROLE_READER` by default |
| OAuth2 scope | `reports.read` | `SCOPE_reports.read` | Default scope converter typically prepends `SCOPE_` |
| OAuth2 scope | `reports.write` | `SCOPE_reports.write` | `hasAuthority("SCOPE_reports.write")` matches the full string |
| Custom permission | `report:approve` | `report:approve` | Use `hasAuthority` with the exact name |

Names like `ADMIN` and `reports.read` in the table above are examples only. An application can define a different policy or converter, so the **actual authority** is always the deciding fact.

## 3. `ROLE_`: Convention from Role to Authority

In many applications, a role is a business-meaningful permission group such as `ADMIN`, `MANAGER`, or `READER`. By default, Spring Security typically checks roles via an authority prefixed with `ROLE_`:

```java
.requestMatchers("/admin/**").hasRole("ADMIN")
```

This rule expects the user to have `ROLE_ADMIN`. The `@WithMockUser` annotation from `spring-security-test` follows the same convention:

```java
@WithMockUser(username = "lan", roles = "ADMIN")
// Authentication.getAuthorities() contains ROLE_ADMIN.
```

`roles` can be an array:

```java
@WithMockUser(roles = {"ADMIN", "AUDITOR"})
// ROLE_ADMIN, ROLE_AUDITOR
```

Do not pre-include the prefix in the `roles` parameter:

```java
@WithMockUser(roles = "ROLE_ADMIN") // Wrong: role already has ROLE_.
```

Spring Security Test rejects roles that already carry `ROLE_` in the `roles` attribute. Use `roles = "ADMIN"` or declare `authorities = "ROLE_ADMIN"` explicitly.

**There is no default rule** that an admin possesses every other role. If `hasRole("READER")` is required, an identity with only `ROLE_ADMIN` can be denied unless the policy explicitly permits admins, a role hierarchy is applied, or the user is also granted `ROLE_READER`.

## 4. `SCOPE_`: OAuth2 Scope Conversion Convention, Common with JWT

In OAuth2, a *scope* describes granted access boundaries, such as `reports.read` or `reports.write`. A JWT access token may carry scopes in the `scope` claim:

```json
{
  "sub": "client-42",
  "scope": "reports.read reports.write"
}
```

Or in the `scp` claim, typically as an array:

```json
{
  "sub": "client-42",
  "scp": ["reports.read", "reports.write"]
}
```

With a JWT Resource Server and Spring Security's default `JwtGrantedAuthoritiesConverter`, scopes are mapped into authorities prefixed with **`SCOPE_`**:

```text
JWT claim: scope = "reports.read reports.write"
                          |
                          v
                 JwtGrantedAuthoritiesConverter
                          |
                          v
           SCOPE_reports.read   SCOPE_reports.write
```

A typical endpoint configuration uses:

```java
.requestMatchers(HttpMethod.GET, "/reports/**")
    .hasAuthority("SCOPE_reports.read")
.requestMatchers(HttpMethod.POST, "/reports/**")
    .hasAuthority("SCOPE_reports.write")
```

Note three points:

1. `SCOPE_` **is not a prefix for every permission**. It is typically the output of a *scope-to-authority converter* at the OAuth2/JWT authentication layer.
2. A JWT containing a `scope` claim does not mean every application configuration produces `SCOPE_...`; an application may swap the converter, set a different prefix, or read another claim.
3. `@WithMockUser` does not parse JWTs and does not run `JwtGrantedAuthoritiesConverter` to derive scopes. To mock a scope with the annotation, declare the **full authority**.

Examples:

```java
@WithMockUser(authorities = "SCOPE_reports.read")
// Correct when policy requires hasAuthority("SCOPE_reports.read").

@WithMockUser(authorities = "reports.read")
// Does not automatically become SCOPE_reports.read.

@WithMockUser(roles = "reports.read")
// Creates ROLE_reports.read, which differs from SCOPE_reports.read.
```

## 5. Direct Comparison: `hasRole` vs. `hasAuthority`

`hasRole` checks according to the **role convention**; `hasAuthority` checks an **explicit authority string**:

| Security Condition | Required Authority by Default |
| --- | --- |
| `hasRole("ADMIN")` | `ROLE_ADMIN` |
| `hasAnyRole("ADMIN", "READER")` | At least one of `ROLE_ADMIN`, `ROLE_READER` |
| `hasAuthority("ROLE_ADMIN")` | `ROLE_ADMIN` |
| `hasAuthority("SCOPE_reports.read")` | `SCOPE_reports.read` |
| `hasAnyAuthority("SCOPE_reports.read", "SCOPE_reports.write")` | At least one of the two authorities |
| `hasAuthority("reports.read")` | `reports.read` verbatim |

Consider these ways of preparing a test identity:

| `@WithMockUser` | Effective Authority | `hasRole("ADMIN")` | `hasAuthority("SCOPE_reports.read")` |
| --- | --- | --- | --- |
| `roles = "ADMIN"` | `ROLE_ADMIN` | Pass | Fail |
| `authorities = "ROLE_ADMIN"` | `ROLE_ADMIN` | Pass | Fail |
| `authorities = "SCOPE_reports.read"` | `SCOPE_reports.read` | Fail | Pass |
| `authorities = "reports.read"` | `reports.read` | Fail | Fail |
| `authorities = "SCOPE_ADMIN"` | `SCOPE_ADMIN` | Fail | Fail |
| `authorities = {"ROLE_ADMIN", "SCOPE_reports.read"}` | Both | Pass | Pass |

These two checks do not imply one another. `ROLE_ADMIN` does not automatically grant `SCOPE_reports.read`; likewise, `SCOPE_reports.read` does not automatically grant `ROLE_READER`.

Sometimes code accidentally writes:

```java
.hasRole("SCOPE_reports.read")
```

That does not check an OAuth2 scope. Under the default convention, it looks for the authority `ROLE_SCOPE_reports.read`, which is completely different from `hasAuthority("SCOPE_reports.read")`.

### When `roles` and `authorities` Appear Together

With `@WithMockUser`, when a **non-empty `authorities`** is declared, it is used instead of authorities generated from `roles`:

```java
@WithMockUser(
    roles = "ADMIN",
    authorities = "SCOPE_reports.read"
)
// Only has SCOPE_reports.read; ROLE_ADMIN is not automatically added.
```

To grant both permission types, write:

```java
@WithMockUser(authorities = {"ROLE_ADMIN", "SCOPE_reports.read"})
```

## 6. Directly Inspecting `SecurityContext` in Tests

To confirm the identity was constructed properly, assert on `Authentication.getAuthorities()` rather than guessing from the annotation name:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

// The method below is placed in a test class with Spring Test integration.
@Test
@WithMockUser(
    username = "linh",
    authorities = {"ROLE_ADMIN", "SCOPE_reports.read"}
)
void userHasRoleAndScopeAuthorities() {
    Authentication auth = SecurityContextHolder.getContext()
            .getAuthentication();

    assertThat(auth.isAuthenticated()).isTrue();
    assertThat(auth.getName()).isEqualTo("linh");
    assertThat(auth.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactlyInAnyOrder(
                    "ROLE_ADMIN",
                    "SCOPE_reports.read"
            );
}
```

`@WithMockUser` must be processed by the Spring Test infrastructure, such as `SpringExtension` or a Spring Boot test slice. In a Servlet environment, `SecurityContextHolder` normally accesses the context bound to the current thread. With WebFlux, Spring Security carries the context through the **Reactor Context**, so asserting HTTP responses with `WebTestClient` typically reflects the reactive pipeline more accurately.

## 7. Complete Servlet Example with `MockMvc`

Let's build a small API with three authorization rules:

- `GET /api/admin` requires `ROLE_ADMIN`.
- `GET /api/reports` requires `SCOPE_reports.read`.
- `POST /api/reports/publish` requires `SCOPE_reports.write` and a valid CSRF token.

The goal of this example is to show that **an admin role does not automatically grant the report-reading scope** and vice versa, while isolating authorization failures from CSRF errors.

### 7.1. Dependencies

For a Spring Boot project using Spring MVC, Spring Security, and JUnit 5, example Gradle declaration:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The following snippets use standard Spring Boot 3 / Spring Security 6 APIs and Java 17+. `PermissionController`, `PermissionSecurityConfig`, and `PermissionControllerSecurityTest` are assumed to be in the same package.

### 7.2. Simple Controller

```java
// PermissionController.java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PermissionController {

    @GetMapping("/api/admin")
    String adminArea() {
        return "admin-ok";
    }

    @GetMapping("/api/reports")
    String reports() {
        return "reports-ok";
    }

    @PostMapping("/api/reports/publish")
    ResponseEntity<Void> publishReport() {
        return ResponseEntity.noContent().build();
    }
}
```

### 7.3. HTTP Security Rules

```java
// PermissionSecurityConfig.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class PermissionSecurityConfig {

    @Bean
    SecurityFilterChain permissionSecurityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/admin")
                    .hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.POST, "/api/reports/publish")
                    .hasAuthority("SCOPE_reports.write")
                .anyRequest().denyAll()
        );
        http.httpBasic(Customizer.withDefaults());
        // Keep default CSRF to properly test POST requests.
        return http.build();
    }
}
```

`hasRole("ADMIN")` looks for `ROLE_ADMIN` using the default prefix. The other two rules look for **exact** `SCOPE_reports.read` and `SCOPE_reports.write`. `httpBasic()` configures a `401 Unauthorized` response for unauthenticated clients requesting protected resources; if form login is used, the result may be a redirect.

### 7.4. Testing Permissions and HTTP Status Codes

```java
// PermissionControllerSecurityTest.java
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

@WebMvcTest(PermissionController.class)
@Import(PermissionSecurityConfig.class)
class PermissionControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "admin01", roles = "ADMIN")
    void adminRoleAllowsAdminEndpointButNotScopeEndpoint() throws Exception {
        Authentication auth = SecurityContextHolder.getContext()
                .getAuthentication();
        assertThat(auth.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("ROLE_ADMIN");

        mockMvc.perform(get("/api/admin"))
                .andExpect(status().isOk())
                .andExpect(content().string("admin-ok"));

        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "reader01", authorities = "SCOPE_reports.read")
    void readScopeAllowsReportButNotAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isOk())
                .andExpect(content().string("reports-ok"));

        mockMvc.perform(get("/api/admin"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "reports.read")
    void bareScopeNameDoesNotMatchScopePrefixedPolicy() throws Exception {
        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void readerCannotPublishEvenWithCsrf() throws Exception {
        mockMvc.perform(post("/api/reports/publish").with(csrf()))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_reports.write")
    void writerCanPublishWithCsrf() throws Exception {
        mockMvc.perform(post("/api/reports/publish").with(csrf()))
                .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(
        authorities = {
            "ROLE_ADMIN", "SCOPE_reports.read", "SCOPE_reports.write"
        }
    )
    void combinedAuthoritiesAllowAllThreeActions() throws Exception {
        mockMvc.perform(get("/api/admin"))
                .andExpect(status().isOk());
        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isOk());
        mockMvc.perform(post("/api/reports/publish").with(csrf()))
                .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(roles = "ADMIN", authorities = "SCOPE_reports.read")
    void explicitAuthoritiesReplaceRolesInWithMockUser() throws Exception {
        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isOk());
        mockMvc.perform(get("/api/admin"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithAnonymousUser
    void anonymousCannotReadReports() throws Exception {
        mockMvc.perform(get("/api/reports"))
                .andExpect(status().isUnauthorized());
    }
}
```

### 7.5. Result Matrix to Observe

| Mock Identity | Request | Expected | Explanation |
| --- | --- | --- | --- |
| `roles = "ADMIN"` | `GET /api/admin` | `200` | Has `ROLE_ADMIN` |
| `roles = "ADMIN"` | `GET /api/reports` | `403` | Lacks `SCOPE_reports.read` |
| `authorities = "SCOPE_reports.read"` | `GET /api/reports` | `200` | Matches scope authority |
| `authorities = "SCOPE_reports.read"` | `GET /api/admin` | `403` | Lacks `ROLE_ADMIN` |
| `authorities = "reports.read"` | `GET /api/reports` | `403` | Missing prefix required by policy |
| `authorities = "SCOPE_reports.read"` | `POST /api/reports/publish` + CSRF | `403` | Lacks write scope |
| `authorities = "SCOPE_reports.write"` | `POST /api/reports/publish` + CSRF | `204` | Has write scope and valid CSRF |
| `ROLE_ADMIN`, `SCOPE_reports.read`, `SCOPE_reports.write` | All three endpoints | `200`, `200`, `204` | Holds all required permissions |
| Anonymous | `GET /api/reports` | `401` | Unauthenticated, HTTP Basic |

The POST cases pass `.with(csrf())` to satisfy CSRF protection. Without CSRF, a POST request can receive `403` even when the user holds `SCOPE_reports.write`; in that case the result **does not prove the user lacks the scope**. Therefore, supply a valid CSRF token when you want to measure POST authorization independently.

These are HTTP tests at the Spring MVC layer: ensure `@WebMvcTest` keeps security filters active, `@Import` loads the intended `SecurityFilterChain`, and the matchers reflect the policy you want to verify. If filters are intentionally disabled, tests only invoke the controller and no longer verify real authorization.

## 8. Testing Mock JWTs with `MockMvc`

`@WithMockUser(authorities = "SCOPE_reports.read")` is suitable for **isolating** an authorization rule, but the principal it creates is `org.springframework.security.core.userdetails.User`. In a JWT Resource Server, the principal is typically a `Jwt` inside a `JwtAuthenticationToken`.

When you want to mock a JWT-style identity per `MockMvc` request, Spring Security Test provides `jwt()`:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

@Test
void jwtWithExplicitAuthorityCanReadReports() throws Exception {
    mockMvc.perform(get("/api/reports")
            .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read")
            )))
            .andExpect(status().isOk());
}
```

This method creates a mock `JwtAuthenticationToken` with the specified authority. If you want to simulate a `scope` claim and the test helper's standard mapping, you can use:

```java
@Test
void jwtWithScopeClaimCanReadReports() throws Exception {
    mockMvc.perform(get("/api/reports")
            .with(jwt().jwt(jwt -> jwt
                    .claim("scope", "reports.read")
            )))
            .andExpect(status().isOk());
}
```

By default, `jwt()` uses Spring Security Test's scope converter to produce `SCOPE_reports.read`. When you set `.authorities(...)` explicitly, you control the exact permissions mocked. If the application has a **custom** claim converter, these request post-processors do not automatically verify your production converter logic.

The snippets above can be placed in `PermissionControllerSecurityTest` after adding the listed imports; since the sample endpoints only check authorities, they demonstrate authorization on a mock JWT request. To verify the **Bearer token filter, `JwtDecoder`, signatures, expiration, issuer, or audience**, write dedicated integration tests with a real Resource Server configuration. `jwt()` mocks an already-authenticated identity and does not replace decoding and validating tokens received from HTTP headers.

## 9. Method Security and Permission Expressions

In addition to URL-based policies, Spring Security can use `@PreAuthorize` when method security is enabled:

```java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("hasRole('ADMIN')")
public void openAdministration() {
    // Requires ROLE_ADMIN by default convention.
}

@PreAuthorize("hasAuthority('SCOPE_reports.read')")
public void readReport() {
    // Requires exact SCOPE_reports.read.
}

@PreAuthorize("hasRole('ADMIN') and hasAuthority('SCOPE_reports.write')")
public void publishSensitiveReport() {
    // Requires both admin role and write scope.
}
```

For these annotations to take effect, the application must enable `@EnableMethodSecurity` and calls must pass through the Spring-managed proxy/interceptor. A test calling the method directly on an instance created with `new` does not prove the condition was checked.

`hasAnyRole` and `hasAnyAuthority` are **OR** operations: only one permission in the list is needed. If both `ROLE_ADMIN` and `SCOPE_reports.write` must be present simultaneously, use an `and` expression or an equivalent rule.

## 10. WebFlux with `WebTestClient`

In Reactive applications, `ROLE_ADMIN` and `SCOPE_reports.read` remain authority strings checked with the same semantics. The notable difference is that Spring Security propagates the context via the **Reactor Context**, and HTTP is verified with `WebTestClient`.

Skeleton example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.reactive.server.WebTestClient;

@WebFluxTest(ReactivePermissionController.class)
@Import(ReactivePermissionSecurityConfig.class)
class ReactivePermissionSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    @WithMockUser(roles = "ADMIN")
    void roleAllowsAdminRoute() {
        webTestClient.get().uri("/api/admin")
                .exchange()
                .expectStatus().isOk();
    }

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void scopeAllowsReportRoute() {
        webTestClient.get().uri("/api/reports")
                .exchange()
                .expectStatus().isOk();
    }
}
```

This is a structural example: the project must define `ReactivePermissionController`, `ReactivePermissionSecurityConfig`, and a corresponding `SecurityWebFilterChain`. Spring Security Test infrastructure must be integrated with the client for context from annotations to take effect.

When you need a mock JWT per request, use `SecurityMockServerConfigurers.mockJwt`:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

webTestClient
    .mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")
    ))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

For CSRF-protected POST requests, add `.mutateWith(csrf())` from the same `SecurityMockServerConfigurers` to isolate denial causes:

```java
webTestClient
    .mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.write")
    ))
    .mutateWith(csrf())
    .post()
    .uri("/api/reports/publish")
    .exchange()
    .expectStatus().isNoContent();
```

The client must have compatible Spring Security test configuration, such as `springSecurity()` when using `bindToApplicationContext`. The mock configurers for `WebTestClient` differ from `MockMvc`'s `jwt()` request post-processor; do not mix APIs between the two environments.

## 11. Roles from JWT Claims and Custom Converters

Not every JWT carries a `scope` claim. Many identity providers put roles into a custom claim:

```json
{
  "sub": "user-17",
  "roles": ["ADMIN", "AUDITOR"]
}
```

The default `JwtGrantedAuthoritiesConverter` focuses on common scope claims, so **do not assume** that the `roles` array above is automatically converted into `ROLE_ADMIN`. If the application decides to use the `roles` claim as its role source, a corresponding converter must be configured.

Illustrative example:

```java
import org.springframework.security.oauth2.server.resource.authentication
        .JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication
        .JwtGrantedAuthoritiesConverter;

JwtGrantedAuthoritiesConverter roleConverter =
        new JwtGrantedAuthoritiesConverter();
roleConverter.setAuthoritiesClaimName("roles");
roleConverter.setAuthorityPrefix("ROLE_");

JwtAuthenticationConverter authenticationConverter =
        new JwtAuthenticationConverter();
authenticationConverter.setJwtGrantedAuthoritiesConverter(roleConverter);
```

If the `roles` claim contains `ADMIN`, the converter above can produce `ROLE_ADMIN`. **Note:** the configuration above replaces the default scope-based authority extraction; it does not automatically merge in `SCOPE_...`. To support both roles and scopes from the same token, create a converter that combines both permission sources, then test that combining logic separately.

Visualizing the paths:

```mermaid
flowchart TD
    A["Identity Source"] --> B["WithMockUser roles = ADMIN"]
    A --> C["WithMockUser authorities = SCOPE_reports.read"]
    A --> D["JWT scope = reports.read"]
    A --> E["JWT roles = ADMIN"]
    B --> F["ROLE_ADMIN"]
    C --> G["SCOPE_reports.read"]
    D --> H["Default JwtGrantedAuthoritiesConverter"]
    H --> G
    E --> I["Custom roles converter"]
    I --> F
    F --> J["hasRole ADMIN"]
    G --> K["hasAuthority SCOPE_reports.read"]
```

In OAuth2 Login or OIDC systems, the `Authentication` type, principal, and how the provider grants authorities also depend on the login flow and application mapping. Do not treat `@WithMockUser(roles = "ADMIN")` as proof that roles were properly extracted from an ID token or access token. Use appropriate mock tools such as `oauth2Login()`/`oidcLogin()`, or integration tests against the identity source.

## 12. Testing Strategy to Avoid Missing Authority Mapping Bugs

A system using JWT should separate at least three testing questions:

| Question | Typical Tool | What It Proves |
| --- | --- | --- |
| Given `ROLE_ADMIN`, does the admin endpoint allow access? | `@WithMockUser(roles = "ADMIN")` | Authorization rule once the authority exists |
| Given `SCOPE_reports.read`, does the report endpoint allow access? | `@WithMockUser(authorities = "SCOPE_reports.read")` | Authorization rule matching the scope authority string |
| Does a real token's `scope` or `roles` claim produce the expected authorities? | Converter test with `Jwt` and real config | Claim-to-authority mapping logic |
| Is an HTTP token with an invalid signature or expired timestamp rejected? | Resource Server and `JwtDecoder` integration test | Token verification process |
| Does the controller receive the expected JWT/OIDC principal? | `jwt()`, `mockJwt()`, `oauth2Login()`, `oidcLogin()` depending on stack | Application behavior with the proper mocked principal type |

Each test answers one question. A passing `@WithMockUser(authorities = "SCOPE_reports.read")` test returning `200` is not enough to conclude that a real JWT token carries the right scope, because this annotation never invokes the token decoder.

For systems allowing both an admin role and a report-reading scope, define the policy clearly. For example:

```java
// Allow ADMIN or user with read scope:
.access((authentication, context) -> {
    var authorities = authentication.get().getAuthorities();
    boolean allowed = authorities.stream().anyMatch(a ->
            a.getAuthority().equals("ROLE_ADMIN")
            || a.getAuthority().equals("SCOPE_reports.read"));
    return new AuthorizationDecision(allowed);
})
```

This illustrates an OR rule for `authorizeHttpRequests` in Spring Security 6 (requires importing `AuthorizationDecision`). In real projects, prefer clear, centralized policy expressions and write tests for **both branches** plus a case with neither permission; only use this extension when business rules genuinely allow admins to read without the scope.

## 13. Common Pitfalls

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `roles = "ADMIN"` fails `hasAuthority("SCOPE_reports.read")` | Role creates `ROLE_ADMIN`, not a scope | Grant the needed authority or update policy per requirements |
| `authorities = "reports.read"` returns `403` | Policy looks for `SCOPE_reports.read` | Declare the full string |
| `roles = "reports.read"` returns `403` | Generates `ROLE_reports.read`, not a scope | Use `authorities = "SCOPE_reports.read"` |
| `hasRole("SCOPE_reports.read")` does not work | `hasRole` adds `ROLE_` by default | Use `hasAuthority("SCOPE_reports.read")` |
| `roles = "ROLE_ADMIN"` breaks test setup | Duplicate prefix in `roles` | Use `roles = "ADMIN"` |
| Setting both `roles` and `authorities` drops the role | Non-empty `authorities` takes precedence | Declare both `ROLE_ADMIN` and `SCOPE_...` in the authorities array |
| `@WithMockUser` test passes yet `@AuthenticationPrincipal Jwt` fails | Default principal is `User`, not `Jwt` | Use `jwt()`, `mockJwt()`, or appropriate test config |
| JWT has `roles: ["ADMIN"]` yet lacks `ROLE_ADMIN` | Missing converter for `roles` claim | Test/configure a role converter |
| JWT has `scope` yet lacks `SCOPE_...` | Converter changed prefix or claim source | Inspect the actual converter |
| POST with write scope still returns `403` | Likely missing CSRF token | Supply valid CSRF before evaluating authorization |
| Anonymous guest receives `302` instead of `401` | Form login mechanism uses redirects | Check the entry point and match expectations to config |
| MockMvc test always returns `200` despite missing authority | Security filter or chain not applied | Check test configuration and filters |

When a test receives `403`, inspect **the identity's actual authorities**, **the authority required by the policy**, and **request protection layers such as CSRF**. Randomly switching `ROLE_` to `SCOPE_` can mask real permission-mapping bugs in production.

## 14. Practice Exercise

An invoice management application has these policies:

| Endpoint | Policy |
| --- | --- |
| `GET /invoices` | `hasAuthority("SCOPE_invoices.read")` |
| `POST /invoices/close` | `hasAuthority("SCOPE_invoices.write")` + CSRF |
| `GET /admin/invoices` | `hasRole("ADMIN")` |

Perform the following:

1. Write a `@WithMockUser(roles = "ADMIN")` test for both GET endpoints. Predict the outcome for each endpoint and inspect `SecurityContext` to confirm the authority is `ROLE_ADMIN`.
2. Write a `@WithMockUser(authorities = "SCOPE_invoices.read")` test for both GET endpoints. Explain why holding the read scope does not automatically make someone an admin.
3. Write a test with `authorities = "invoices.read"` and compare it against `SCOPE_invoices.read`.
4. Write tests for `POST /invoices/close` with `SCOPE_invoices.read`, then with `SCOPE_invoices.write`. Both requests must include valid CSRF to clearly isolate authorization failures.
5. Write a test with `authorities = {"ROLE_ADMIN", "SCOPE_invoices.read", "SCOPE_invoices.write"}` and verify all three endpoints are allowed.
6. Suppose a JWT contains `{"scope": "invoices.read"}`. Mock it with `jwt()` or `mockJwt()` and verify the `SCOPE_invoices.read` authority at the HTTP layer.
7. Suppose a JWT contains `{"roles": ["ADMIN"]}`, with no `scope`. Determine why the default scope converter is insufficient, then design a dedicated test for the role converter if the application actually uses this claim.
8. Add a `@WithAnonymousUser` test case and verify the unauthenticated status according to the application's entry point.

**Self-check:** With `@WithMockUser(authorities = "SCOPE_invoices.read")`, is an endpoint protected by `hasRole("INVOICE_READER")` allowed? **No, by default.** The user holds `SCOPE_invoices.read`, not `ROLE_INVOICE_READER`. The two authorities are treated as equivalent only if the application explicitly defines a rule or mapping step expressing that equivalence.

## 15. Takeaway

`ROLE_ADMIN` and `SCOPE_reports.read` are both `GrantedAuthority` strings, yet they represent different **role** and **scope** conventions. `@WithMockUser(roles = "ADMIN")` creates `ROLE_ADMIN`; `@WithMockUser(authorities = "SCOPE_reports.read")` preserves the explicit authority verbatim. `hasRole("ADMIN")` requires `ROLE_ADMIN` by default, whereas `hasAuthority("SCOPE_reports.read")` requires the exact scope authority name.

In Spring Security's JWT Resource Server, the default converter typically turns scope `reports.read` into `SCOPE_reports.read`; custom converters may differ. When testing with `MockMvc` or `WebTestClient`, cover both passing and failing cases, supply CSRF for protected requests, and separately test claim mapping, token verification, and principal types when the application uses real JWT/OAuth2/OIDC.
