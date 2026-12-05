# Creating a Domain User Annotation with @WithSecurityContext

In an application with multiple tenants, business roles, and organization-scoped access, a simple username is often **not enough** to express who is making a request. For instance, a user with `userId = "u-101"` belongs to `tenant-a` and holds `ROLE_ANALYST`; having the same role in `tenant-b` does not automatically allow reading `tenant-a`'s data.

`@WithMockUser(username = "alice", roles = "ANALYST")` works well when testing rules based on username and authority. However, if a controller or service uses `@AuthenticationPrincipal DomainPrincipal` to read `userId`, `tenantId`, and domain attributes, the default principal created by `@WithMockUser` **is not** a `DomainPrincipal`. This can cause tests using only `@WithMockUser` to miss the application's actual execution path.

This lesson belongs to the **Integrated Practice** chapter of the **SPRING_SECURITY_TESTING** module. We will create a `@WithDomainUser` annotation built on **`@WithSecurityContext`** to populate a test `SecurityContext` with a domain-typed principal, test Servlet endpoints via **MockMvc**, and combine roles, tenancy, CSRF, and allowed/denied HTTP cases. At the end, we distinguish this technique from **real JWT/OAuth2/OIDC**, **Reactive WebTestClient**, out-of-process HTTP servers, and test isolation management.

## 1. Learning Outcomes and Technique Boundaries

After this lesson, learners will be able to:

1. Explain why `@WithMockUser` does not always satisfy a custom principal requirement.
2. Declare a `@WithDomainUser` annotation with `userId`, `tenantId`, `displayName`, and `roles`.
3. Implement `WithSecurityContextFactory<WithDomainUser>` to create an isolated `SecurityContext` and an authenticated `Authentication`.
4. Apply the annotation on JUnit 5 methods to run MockMvc through the **real SecurityFilterChain** and verify `401/403/200/201`.
5. Distinguish denials caused by missing roles, wrong tenant, and missing CSRF.
6. Understand when `SecurityContextTestExecutionListener` sets up and clears the context, along with limitations around `@Async` or live HTTP servers.
7. Decide when to test real authentication mechanisms instead of only attaching a mock Authentication.

**Scope:** `@WithDomainUser` simulates **an already-succeeded authentication result**. The annotation does not generate valid passwords, sign JWTs, call opaque-token introspection, or execute OAuth2 Authorization Code or OIDC callbacks. It is a tool for testing **authorization decisions and how the application consumes the post-authentication principal**.

## 2. Designing the Domain Scenario: Analyst, Editor, and Tenant

Suppose the application exposes an API:

| Action | Route | Security Conditions |
| --- | --- | --- |
| Read reports | `GET /api/tenants/{tenantId}/reports` | Authenticated, holds `ROLE_ANALYST`, belongs to the requested tenant |
| Create report | `POST /api/tenants/{tenantId}/reports` | Authenticated, holds `ROLE_EDITOR`, matching tenant, valid CSRF |
| Anonymous report read | Same GET | Denied; 401 with the sample HTTP Basic entry point |
| Different tenant user | Same GET/POST | Denied with 403 even if holding the required role |

We want tests to read naturally:

```java
@Test
@WithDomainUser(
    userId = "u-101",
    tenantId = "tenant-a",
    roles = {"ANALYST"})
void analystOfTenantA_whenReadingTenantAReports_isAllowed() {
    // ...
}
```

Contrast that with repeatedly building `SecurityContext` manually in each test:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(new UsernamePasswordAuthenticationToken(
    new DomainPrincipal("u-101", "tenant-a", "Alice"),
    null,
    List.of(new SimpleGrantedAuthority("ROLE_ANALYST"))));
SecurityContextHolder.setContext(context);
```

Manual setup is not wrong if lifecycle cleanup is handled properly, but it invites code duplication, inconsistencies across tests, and forgetting to restore `SecurityContextHolder`. A custom annotation centralizes the security fixture in **one reusable place managed by Spring Security Test**.

## 3. Internal Workflow of @WithSecurityContext

`@WithSecurityContext` is a meta-annotation from `spring-security-test`. With the Spring TestContext framework and its test execution listeners, it lets a custom annotation specify a **factory that creates the SecurityContext**.

```mermaid
flowchart TD
    A["@Test + @WithDomainUser"] --> B["SecurityContextTestExecutionListener"]
    B --> C["WithDomainUserSecurityContextFactory"]
    C --> D["DomainPrincipal(userId, tenantId, displayName)"]
    C --> E["ROLE_ANALYST / ROLE_EDITOR"]
    D --> F["UsernamePasswordAuthenticationToken"]
    E --> F
    F --> G["SecurityContextHolder: createEmptyContext"]
    G --> H["MockMvc + Spring Security filters"]
    H --> I["Controller @AuthenticationPrincipal DomainPrincipal"]
    I --> J["Method security: role + tenant check"]
    J --> K["200, 201, 401, or 403"]
    K --> L["Listener clears test SecurityContext"]
```

Three layers of responsibility should stay distinct:

| Component | Responsibility |
| --- | --- |
| `@WithDomainUser` | Declares **fixture data** right at the test |
| `WithDomainUserSecurityContextFactory` | Translates fixture data into principal, authorities, and Authentication |
| `SecurityContextTestExecutionListener` | Sets up and clears SecurityContext according to the test lifecycle |

Do not expect `@WithDomainUser` to inject roles into an out-of-process HTTP request. The factory executes inside the **test JVM** and does not produce credentials that travel over the network.

## 4. Dependencies and Sample Application Configuration

This lesson uses Spring Boot 3.x, Spring Security 6.x, Java 17+, JUnit Jupiter, Spring MVC, and MockMvc. Gradle:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Place `DomainPrincipal`, controller, service, and `SecurityFilterChain` under the application's `src/main/java`. Place `@WithDomainUser`, the factory, and the test class under **`src/test/java`**: we want to use the real domain principal in production, without shipping **a user-impersonation mechanism** to production.

A suggested layout:

```text
src/main/java/com/example/reports/
  DomainPrincipal.java
  TenantReportService.java
  TenantReportController.java
  DomainSecurityConfig.java

src/test/java/com/example/reports/
  WithDomainUser.java
  WithDomainUserSecurityContextFactory.java
  TenantReportSecurityTests.java
```

This is an **illustrative layout in the lesson**, not files being created in the current step. The Java snippets below assume the same `com.example.reports` package to focus on SecurityContext; if split across packages, import the corresponding domain classes.

## 5. DomainPrincipal: Immutable Business Identity

A simple principal can be a Java record. So that `Authentication.getName()` and generic APIs behave consistently, have it implement `java.security.Principal`:

```java
package com.example.reports;

import java.security.Principal;

public record DomainPrincipal(
        String userId,
        String tenantId,
        String displayName) implements Principal {

    @Override
    public String getName() {
        return userId;
    }
}
```

We choose `userId` as the stable principal name instead of a display name that could collide. `tenantId` provides the tenant-scoped authorization context. `displayName` is for display only and **does not grant permissions**.

In a real system, `DomainPrincipal` must be constructed from an **authenticated and trusted source**: a login result, user directory, policy database, decoder-verified token, or validated converter. Never accept `tenantId` from an arbitrary request header and treat it as an authenticated principal.

## 6. SecurityFilterChain and Application Method Security

For tests to be meaningful, keep real security configuration and clear role separation:

```java
package com.example.reports;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class DomainSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/tenants/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            // CSRF is kept at its default configuration.
            .build();
    }
}
```

Here:

- `.authenticated()` ensures requests carry an accepted Authentication.
- `@PreAuthorize` on the service enforces the **role**.
- The service checks the **tenant** against the authenticated principal.
- Spring Security's CSRF protects POST operations.

`httpBasic()` is chosen to illustrate anonymous requests returning 401. A project using form login may return 302 to the login page, while a JWT Resource Server may return 401 with `WWW-Authenticate: Bearer`. **Do not change production's authentication mechanism just so tests get a tidy HTTP status code**.

### Service Checking Role and Tenant

```java
package com.example.reports;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
class TenantReportService {

    @PreAuthorize("hasRole('ANALYST')")
    public String readReports(
            DomainPrincipal principal, String requestedTenant) {
        verifyTenant(principal, requestedTenant);
        return "reports-for-" + requestedTenant;
    }

    @PreAuthorize("hasRole('EDITOR')")
    public String createReport(
            DomainPrincipal principal, String requestedTenant) {
        verifyTenant(principal, requestedTenant);
        return "created-for-" + requestedTenant;
    }

    private void verifyTenant(
            DomainPrincipal principal, String requestedTenant) {

        if (!principal.tenantId().equals(requestedTenant)) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN,
                "Tenant access denied");
        }
    }
}
```

Tests missing the role are blocked by method security via `@PreAuthorize`. Tests with the right role but wrong tenant enter `verifyTenant()` and are rejected. These are two distinct mechanisms that can both return **403**. In real applications, the tenant check may live in an `AuthorizationManager`, a policy service, or the data access layer; this example separates it so the condition is clear.

### Controller Receiving the Typed Principal

```java
package com.example.reports;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tenants")
class TenantReportController {

    private final TenantReportService service;

    TenantReportController(TenantReportService service) {
        this.service = service;
    }

    @GetMapping("/{tenantId}/reports")
    String list(
            @PathVariable String tenantId,
            @AuthenticationPrincipal DomainPrincipal principal) {
        return service.readReports(principal, tenantId);
    }

    @PostMapping("/{tenantId}/reports")
    @ResponseStatus(HttpStatus.CREATED)
    String create(
            @PathVariable String tenantId,
            @AuthenticationPrincipal DomainPrincipal principal) {
        return service.createReport(principal, tenantId);
    }
}
```

If a test uses `@WithMockUser`, the principal is typically Spring Security Test's `UserDetails` object, **not `DomainPrincipal`**. Under default resolution, `@AuthenticationPrincipal DomainPrincipal` can evaluate to `null` when the type does not match, causing the service to fail or the test to miss the real policy. A custom annotation solves that exact issue.

Do not assume that having `DomainPrincipal` in tests means every production authentication mechanism produces `DomainPrincipal` automatically. If production uses JWT/OIDC, a principal-mapping layer is required; test that mapping separately.

## 7. Creating the @WithDomainUser Annotation with @WithSecurityContext

This is the core of the lesson. File **`src/test/java/com/example/reports/WithDomainUser.java`**:

```java
package com.example.reports;

import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ElementType.METHOD, ElementType.TYPE})
@Retention(RetentionPolicy.RUNTIME)
@Inherited
@WithSecurityContext(
    factory = WithDomainUserSecurityContextFactory.class)
public @interface WithDomainUser {

    String userId() default "u-101";

    String tenantId() default "tenant-a";

    String displayName() default "Alice";

    // Use business role names without the ROLE_ prefix.
    String[] roles() default {"ANALYST"};
}
```

Meaning of the meta-annotations:

- `@Target({METHOD, TYPE})`: usable on test methods or entire test classes.
- `@Retention(RUNTIME)`: allows the test listener to inspect the annotation at runtime.
- `@Inherited`: supports class-level annotation inheritance under Java's annotation inheritance rules; does not automatically apply to arbitrary composed structures.
- `@WithSecurityContext(factory = ...)`: specifies the factory class that creates the Authentication and SecurityContext for the test.

The defaults fit the example, yet in multi-tenant codebases, **explicitly specify user/tenant** in cases where ownership is central. The goal is for readers to see the access conditions directly in the test name and annotation.

`roles = {"ANALYST"}` is a **role name without `ROLE_`**. The factory converts it to `SimpleGrantedAuthority("ROLE_ANALYST")`. Do not confuse `ROLE_ANALYST` with an OAuth2 scope `SCOPE_reports:read`: roles and scopes use different prefixes.

## 8. Creating WithSecurityContextFactory<WithDomainUser>

File **`src/test/java/com/example/reports/WithDomainUserSecurityContextFactory.java`**:

```java
package com.example.reports;

import java.util.ArrayList;
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithDomainUserSecurityContextFactory
        implements WithSecurityContextFactory<WithDomainUser> {

    @Override
    public SecurityContext createSecurityContext(WithDomainUser user) {
        if (user.userId().isBlank() || user.tenantId().isBlank()) {
            throw new IllegalArgumentException(
                "userId and tenantId must not be blank");
        }

        DomainPrincipal principal = new DomainPrincipal(
            user.userId(),
            user.tenantId(),
            user.displayName());

        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String role : user.roles()) {
            if (role.isBlank() || role.startsWith("ROLE_")) {
                throw new IllegalArgumentException(
                    "roles must be non-blank and must omit ROLE_");
            }

            authorities.add(
                new SimpleGrantedAuthority("ROLE_" + role));
        }

        var authentication = new UsernamePasswordAuthenticationToken(
            principal,
            null,       // Test fixture does not use real credentials.
            authorities // Three-arg constructor creates an authenticated token.
        );

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();

        context.setAuthentication(authentication);
        return context;
    }
}
```

Key details to understand:

1. `WithSecurityContextFactory<WithDomainUser>` receives the exact annotation declared on the test.
2. `DomainPrincipal` carries `userId` and `tenantId` matching the application domain.
3. `new SimpleGrantedAuthority("ROLE_" + role)` builds the authority expected by `hasRole("ANALYST")`.
4. The `UsernamePasswordAuthenticationToken(principal, credentials, authorities)` constructor creates an Authentication **marked as authenticated**. This is strictly a **test privilege**, not how production users are verified.
5. `SecurityContextHolder.createEmptyContext()` allocates a **fresh context** per factory invocation; never fetch and mutate an existing context on the test thread.
6. The factory **returns** the SecurityContext; it does not call `SecurityContextHolder.setContext()` itself. The test listener handles setting and clearing the context.

To test an authenticated user without business roles, pass `roles = {}`. If the application uses scope or permission authorities, design a separate attribute (such as `authorities`) with its own mapping rules rather than blindly prepending `ROLE_` to every string.

### Why Not Use the Two-Argument UsernamePasswordAuthenticationToken Constructor?

The two-argument constructor `new UsernamePasswordAuthenticationToken(principal, credentials)` produces an **unauthenticated** token. Using it for an annotation representing a signed-in user will fail `.authenticated()` and method security checks.

In this test, we use the three-argument constructor with factory-validated authorities, or the static `UsernamePasswordAuthenticationToken.authenticated(...)` factory in Spring Security versions that provide it. This construction is **appropriate only for a trusted test factory**, never inside a production request handler accepting client input.

## 9. Integration Testing with MockMvc: Allowed, Denied, and CSRF

Place the test class in `src/test/java` in the same package as the sample classes:

```java
package com.example.reports;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class TenantReportSecurityTests {

    @Autowired
    MockMvc mvc;

    @Test
    @WithDomainUser(
        userId = "u-101",
        tenantId = "tenant-a",
        roles = {"ANALYST"})
    void analystOfTenantA_whenReadingTenantAReports_isAllowed()
            throws Exception {

        mvc.perform(get("/api/tenants/tenant-a/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("reports-for-tenant-a"));
    }

    @Test
    @WithDomainUser(
        userId = "u-202",
        tenantId = "tenant-b",
        roles = {"ANALYST"})
    void analystOfTenantB_whenReadingTenantAReports_isForbidden()
            throws Exception {

        mvc.perform(get("/api/tenants/tenant-a/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithDomainUser(
        userId = "u-101",
        tenantId = "tenant-a",
        roles = {"VIEWER"})
    void viewerOfTenantA_whenReadingReports_isForbidden()
            throws Exception {

        mvc.perform(get("/api/tenants/tenant-a/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymous_whenReadingTenantAReports_isUnauthorized()
            throws Exception {

        mvc.perform(get("/api/tenants/tenant-a/reports"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithDomainUser(
        userId = "u-303",
        tenantId = "tenant-a",
        roles = {"EDITOR"})
    void editorOfTenantA_whenCreatingWithoutCsrf_isForbidden()
            throws Exception {

        mvc.perform(post("/api/tenants/tenant-a/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithDomainUser(
        userId = "u-303",
        tenantId = "tenant-a",
        roles = {"EDITOR"})
    void editorOfTenantA_whenCreatingWithCsrf_isCreated()
            throws Exception {

        mvc.perform(post("/api/tenants/tenant-a/reports")
                .with(csrf()))
            .andExpect(status().isCreated())
            .andExpect(content().string("created-for-tenant-a"));
    }

    @Test
    @WithDomainUser(
        userId = "u-202",
        tenantId = "tenant-b",
        roles = {"EDITOR"})
    void editorOfTenantB_whenCreatingTenantAReportWithCsrf_isForbidden()
            throws Exception {

        mvc.perform(post("/api/tenants/tenant-a/reports")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

Note: there is no `.with(user(...))` on individual requests. `@WithDomainUser` supplies the Authentication for the **test method** via Spring TestContext. MockMvc requests inside the test pass through the filter chain, method security, and controller.

### Interpreting the Exact Cause of Each Outcome

| Test | Authentication in Test | Action | Expected | Cause |
| --- | --- | --- | --- | --- |
| Analyst tenant-a | `ROLE_ANALYST`, tenant-a | GET tenant-a | 200 | Valid role and matching tenant |
| Analyst tenant-b | `ROLE_ANALYST`, tenant-b | GET tenant-a | 403 | Valid role but **wrong tenant** |
| Viewer tenant-a | `ROLE_VIEWER`, tenant-a | GET tenant-a | 403 | Valid tenant but **missing role** |
| Anonymous | No user attached | GET tenant-a | 401 | Authentication required; Basic entry point |
| Editor tenant-a missing CSRF | `ROLE_EDITOR`, tenant-a | POST tenant-a | 403 | **CSRF**, not role |
| Editor tenant-a with CSRF | `ROLE_EDITOR`, tenant-a | POST tenant-a | 201 | Valid role/tenant and CSRF |
| Editor tenant-b with CSRF | `ROLE_EDITOR`, tenant-b | POST tenant-a | 403 | Valid CSRF, **wrong tenant** |

In POST cases measuring role or tenant, always send `.with(csrf())` so CSRF does not block early. In the case intentionally testing CSRF, supply a **valid** role and tenant. This is how to design tests that **isolate a single denial cause**.

A single `403` does not prove which layer rejected the request; you need well-prepared preconditions, a matching 201 control pair, and when needed, verification of service/persistence interactions to confirm no data changed.

## 10. Directly Inspecting the SecurityContext Built by the Factory

Alongside MockMvc, you can verify the `Authentication` and principal inside the test thread. Add the following method in a `@SpringBootTest` class managed by the TestContext framework:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

@Test
@WithDomainUser(
    userId = "u-404",
    tenantId = "tenant-c",
    displayName = "Carol",
    roles = {"ANALYST", "EDITOR"})
void domainAnnotation_whenBuildingContext_setsPrincipalAndRoles() {

    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication).isNotNull();
    assertThat(authentication.isAuthenticated()).isTrue();
    assertThat(authentication.getPrincipal())
        .isInstanceOf(DomainPrincipal.class);

    DomainPrincipal principal =
        (DomainPrincipal) authentication.getPrincipal();

    assertThat(principal.userId()).isEqualTo("u-404");
    assertThat(principal.tenantId()).isEqualTo("tenant-c");
    assertThat(principal.displayName()).isEqualTo("Carol");
    assertThat(authentication.getName()).isEqualTo("u-404");

    assertThat(authentication.getAuthorities())
        .extracting(GrantedAuthority::getAuthority)
        .containsExactlyInAnyOrder(
            "ROLE_ANALYST", "ROLE_EDITOR");
}
```

This is a **fixture verification** check. It catches factory bugs such as prepending `ROLE_` twice, `getName()` mismatching `userId`, or an unexpected principal type. However, it **does not replace** MockMvc tests: a factory producing the right `Authentication` does not prove the filter chain and method security enforce policy.

Also, do not treat `authentication.isAuthenticated()` as proof of "password verified": the factory intentionally constructs an authenticated token directly, which is valid for tests but is not the production login flow.

## 11. setupBefore Timing and TestExecutionListener

By default, `@WithSecurityContext` uses `TestExecutionEvent.TEST_METHOD`. Spring Security Test sets up the context **before `@BeforeEach` runs** in the Spring TestContext lifecycle.

```text
Spring TestContext (default TEST_METHOD):
  beforeTestMethod
    -> SecurityContextTestExecutionListener creates @WithDomainUser
  @BeforeEach
  @Test
  @AfterEach
  afterTestMethod
    -> Listener clears SecurityContextHolder
```

When fixture setup inside `@BeforeEach` needs to know the current identity, this is the desired behavior. If instead you want `@BeforeEach` to run **before the test security context is attached**, configure the meta-annotation:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithSecurityContext;

// A separate annotation variant, not declared alongside
// @WithDomainUser defined in section 7.
@WithSecurityContext(
    factory = WithDomainUserSecurityContextFactory.class,
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
```

In `TEST_EXECUTION` mode, the listener attaches the context just before the `@Test` body runs, **after `@BeforeEach`**. The snippet above shows the **meta-annotation parameter**, not a standalone compilable Java class. Apply it inside the corresponding annotation declaration when needed.

Do not change `setupBefore` by guesswork to fix a failing test; ask whether fixture setup in `@BeforeEach` needs to observe the security context.

### Who Clears SecurityContext After the Test?

`SecurityContextTestExecutionListener` clears the context established during the test lifecycle. This prevents subsequent tests on the JUnit thread from accidentally inheriting the previous test's `userId` or `roles`.

However, if a test spawns its own executor and calls `SecurityContextHolder.setContext(...)` on a **worker thread**, cleanup on the test thread **does not automatically clear** the worker's context. For `@Async`, use propagation such as `DelegatingSecurityContextAsyncTaskExecutor` and test that the context is restored even when tasks throw exceptions.

## 12. Class-Level Annotations and Method-Level Overrides

Because the annotation has `@Target(TYPE)`, it can be placed on a class:

```java
@SpringBootTest
@AutoConfigureMockMvc
@WithDomainUser(
    userId = "u-101",
    tenantId = "tenant-a",
    roles = {"ANALYST"})
class TenantAAnalystContractTests {

    @Autowired MockMvc mvc;

    @Test
    void defaultAnalyst_whenReadingOwnReports_isAllowed()
            throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/reports"))
            .andExpect(status().isOk());
    }

    @Test
    @WithDomainUser(
        userId = "u-202",
        tenantId = "tenant-b",
        roles = {"ANALYST"})
    void tenantBAnalyst_whenReadingTenantAReports_isForbidden()
            throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/reports"))
            .andExpect(status().isForbidden());
    }
}
```

A method with its own annotation uses the **method-level** fixture rather than the class default. When testing anonymous requests, **avoid placing a class-level `@WithDomainUser`** or override with `@WithAnonymousUser` as supported by Spring Security Test.

Avoid setting a highly privileged default user across an entire test suite if most tests are meant to prove anonymous or under-privileged requests are denied. An overly powerful default fixture can cause denial tests to pass falsely or get overlooked.

## 13. From Static Annotations to Dynamic Fixtures: When Alternatives Are Needed

`@WithDomainUser` fits well when a test method's identity is known at compile time. However, Java annotations accept **constant** values only; they cannot read a dynamic `tenantId` from a `@ParameterizedTest` invocation.

A valid pattern:

```java
@WithDomainUser(
    userId = "u-101",
    tenantId = "tenant-a",
    roles = {"ANALYST"})
@ParameterizedTest
@ValueSource(strings = {"tenant-b", "tenant-c"})
void analystOfTenantA_whenReadingOtherTenants_isForbidden(
        String targetTenant) throws Exception {

    mvc.perform(get("/api/tenants/{tenantId}/reports", targetTenant))
        .andExpect(status().isForbidden());
}
```

Remember to import `org.junit.jupiter.params.ParameterizedTest` and `org.junit.jupiter.params.provider.ValueSource`, and place the method in a class with `mvc`. Here the **user is constant**, while the target tenant varies per row.

When you need to vary the **source principal, role, and tenant** per row, better options include:

- Writing dedicated test methods with `@WithDomainUser` for critical security contracts.
- Using `SecurityMockMvcRequestPostProcessors.authentication(authentication)` per MockMvc request with a fixture builder creating the corresponding `DomainPrincipal` + authorities.
- Building a dedicated JUnit extension/`TestTemplate` for complex matrices, with explicit cleanup and lifecycle management.

Do not try to pass `MethodSource` values directly into annotation attributes; Java does not support that.

### Can the Factory Use Dependency Injection?

Yes. Factories in Spring Security Test support autowiring through Spring TestContext — for example, querying a **test-only directory** for sample identities. However, avoid having the factory hit a real IdP, production database, or remote service just to build a principal: tests become slow, flaky, and lose the benefit of **isolated authorization testing**. To verify that a real directory/JWT/IdP produces the right user/tenant, write integration tests specifically for that mapping.

## 14. Isolating SecurityContext, Sessions, and Data Between Tests

A clean annotation is only one piece of a trustworthy test suite. Distinguish:

| State | Managed By | Risk If Reused |
| --- | --- | --- |
| `SecurityContextHolder` on JUnit thread | Spring Security Test listener | Later test intended to be anonymous still carries Authentication |
| SecurityContext on worker executor | Executor wrapper / app mechanism | Bob's task observes Alice |
| `MockHttpSession` | Fixture / MockMvc request | Anonymous test inherits logged-in session |
| HTTP session on live server | Server-issued session cookie | Subsequent request accidentally runs under previous user |
| Database row/tenant ownership | Fixture transaction + cleanup | Cross-tenant test "passes" because no data exists |
| JWT/opaque tokens and client credentials | Test IdP / issuer / fixture | Expired token, wrong scope, or secrets leaked to logs |

Key principles:

1. Create an independent fixture per test; never store a mutable `SecurityContext` in a static field.
2. Let the Spring Security Test listener clear the test method's context; when spawning extra threads, add explicit cleanup on those threads.
3. Never share a `MockHttpSession` between logged-in and anonymous cases unless intentional.
4. When real persistence is involved, verify denied requests **neither create nor modify data**, especially in wrong-tenant cases.
5. With a real HTTP server, `@Transactional` on the JUnit test thread **does not roll back** transactions committed on the server thread. Clean up outside test-managed transactions or use isolated schemas/databases.
6. Never print access tokens, session cookies, SAML responses, or personal data to test reports or CI logs.

**Do not use `@DirtiesContext` solely to "clear the user" after each test**. Most `@WithSecurityContext` tests are managed by the listener; dirtying the `ApplicationContext` slows down the suite without replacing proper session, database, or worker-thread cleanup.

## 15. Connection to Reactive WebTestClient and Live HTTP Boundaries

`@WithSecurityContext` integrates with Spring TestContext. In Servlet apps, the MockMvc examples above read `SecurityContextHolder` from the test-managed context. In WebFlux, authentication is stored in the **Reactor Context**, requiring proper integration between Spring Security Test and `WebTestClient` for the Reactive stack.

### WebFlux Mock Server

A WebFlux application can configure:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();
```

When Spring TestContext and Spring Security Test's `ReactorContextTestExecutionListener` are properly configured, `@WithSecurityContext` can support Reactive tests. Still, **verify Authentication is properly populated in the Reactor Context** before concluding method security works; do not copy a Servlet `SecurityFilterChain` directly into `SecurityWebFilterChain`.

When attaching Authentication **explicitly per mock-server WebTestClient request**, use `SecurityMockServerConfigurers.mockAuthentication(authentication)` with a domain `Authentication` built by a test fixture. While its API differs from `@WithDomainUser`, it ensures the Reactive request carries the intended principal.

### Live or Out-of-Process HTTP Servers

`WebTestClient.bindToServer()` and `TestRestTemplate` send HTTP over the network. **`@WithDomainUser` does not inject a SecurityContext into a remote server**; it does not attach `Authorization: Bearer ...`, HTTP Basic headers, or session cookies to the request.

Against a live server, tests must go through the authentication mechanism implemented by the application: Basic credentials, validly signed JWTs, introspected opaque tokens, OAuth2/OIDC login/sessions, or a test IdP matching the protocol.

This is why an integrated test suite should maintain **two distinct groups**:

| Test Group | What to Use | Valid Claim |
| --- | --- | --- |
| Authorization and principal usage *post-authentication* | `@WithDomainUser` + MockMvc | Controller/service uses userId/tenantId/roles accurately and blocks missing permissions |
| Authentication and principal mapping *from real credentials* | HTTP requests + appropriate filter/provider/decoder/IdP | Real server produces the right Authentication/DomainPrincipal and enforces policy |

If production creates a `JwtAuthenticationToken` whose principal is a `Jwt`, while the controller expects `DomainPrincipal`, `@WithDomainUser` tests can still pass even though production fails on the principal type mismatch. Add tests specifically covering the converter/mapper from `Jwt` or OIDC user to the domain principal instead of relying solely on mock annotations.

## 16. Troubleshooting Common Issues

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `@AuthenticationPrincipal DomainPrincipal` is `null` | Test uses `@WithMockUser`, which creates a different principal type | Use a custom factory or inspect production principal mapping |
| `hasRole("ANALYST")` always returns 403 | Factory created authority `ANALYST` instead of `ROLE_ANALYST` | Assert `getAuthorities()` and check prefixes |
| Anonymous request unexpectedly returns 200 | Annotation placed at class level or stale session | Confirm the test does not inherit an Authentication |
| Missing-role test returns 403 for unclear reason | POST lacks CSRF before reaching method security | Add `.with(csrf())` to role-isolation cases |
| Tenant-b reads tenant-a | Test checks role only; service misses tenant check | Write a same-role, different-tenant case expecting 403 |
| `@WithDomainUser` missing despite method annotation | Test does not run with Spring TestContext listener | Verify `@SpringBootTest`/SpringExtension and TestExecutionListeners |
| Context leaks after test | Manual `setContext` on worker thread or static fixture without cleanup | Separate listener cleanup and worker cleanup |
| `@BeforeEach` does not see user | Annotation uses `setupBefore = TEST_EXECUTION` | Switch to `TEST_METHOD` if fixture setup needs context |
| WebFlux test lacks principal | Reactor Context did not receive test Authentication | Check `springSecurity()`, Reactor listener, or `mockAuthentication()` |
| MockMvc passes but RANDOM_PORT returns 401 | Annotation does not produce real HTTP credentials | Send valid headers or cookies to the server |
| JWT test passes but production token fails | Custom annotation bypasses `JwtDecoder` | Write JWT integration tests with real signature/issuer/audience |
| Factory DB lookup causes flaky tests | Missing seed data or shared non-isolated fixtures | Use explicit test-only data or mock repositories at the proper layer |

Never "fix" production by adding `permitAll()`, removing method security, or disabling CSRF just to make `@WithDomainUser` "work". Identify whether the issue lies in the **test fixture**, **Spring TestContext lifecycle**, **principal mapping**, or **security policy**.

## 17. Hands-On Practice Exercises

1. Create an immutable `DomainPrincipal` with `userId`, `tenantId`, and `displayName`; implement `Principal.getName()` returning `userId`.
2. Create the `@WithDomainUser` annotation with `@Target(METHOD, TYPE)`, `@Retention(RUNTIME)`, and `@WithSecurityContext(factory = ...)`.
3. Implement `WithDomainUserSecurityContextFactory` to build an authenticated `UsernamePasswordAuthenticationToken` with `ROLE_ANALYST` and a fresh context.
4. Write a test reading `SecurityContextHolder` directly to assert principal type, `userId`, `tenantId`, `displayName`, and authorities.
5. Write a test where an analyst in `tenant-a` reads `tenant-a` reports (200), then switch to `tenant-b` with the **same role** and assert 403.
6. Write a test for a viewer in the same tenant without `ROLE_ANALYST` and assert 403 from method security.
7. Write a test where an editor in `tenant-a` POSTs without CSRF (403), then with CSRF (201). Explain why these two cases cannot replace role tests.
8. Place `@WithDomainUser` on a class, then override it at the method level for a principal in another tenant. Add a `@WithAnonymousUser` case and assert 401.
9. Use `@ParameterizedTest` to keep the principal fixed while varying the tenant in the URL; explain the constant-value limitation of annotations.
10. Compare `TEST_METHOD` and `TEST_EXECUTION` by having `@BeforeEach` inspect `SecurityContextHolder`.
11. Port the tests to a WebFlux mock server. Confirm Reactor Context/Authentication is populated before asserting policy; contrast with `bindToServer()`.
12. Add a real JWT/OIDC integration test: the server converts verified credentials into `DomainPrincipal`, then verify same-tenant and cross-tenant policies. Compare its scope with `@WithDomainUser`.

## 18. Key Takeaways

- **`@WithSecurityContext` enables domain-meaningful fixture annotations**, such as `@WithDomainUser(userId, tenantId, roles)`, instead of duplicating Authentication boilerplate in every test.
- **Factories must return an isolated `SecurityContext`** containing the right principal type and properly prefixed authorities; `SecurityContextTestExecutionListener` manages binding and clearing the context for the test.
- **Role and tenant are independent conditions.** A user with the right role in the wrong tenant must still be denied; tests need separate negative cases for each.
- **Do not confuse CSRF denials with missing-role denials.** When testing authorization on POST, supply a valid CSRF token before evaluating permissions.
- **`@WithDomainUser` simulates an already-authenticated identity**; it does not check passwords, JWT signatures, introspection, or real OAuth2/OIDC flows.
- **Class-level, method-level, and `setupBefore` have distinct lifecycles.** Avoid letting a high-privilege fixture accidentally apply to anonymous tests.
- **SecurityContext on worker threads and Reactor Context cannot be assumed from JUnit's ThreadLocal.** Apply proper propagation and isolation per stack.
- **A live HTTP server receives no Authentication from test JVM annotations.** Send real credentials and test production converters/principal mappers.
- **A strong integration suite checks both allow and deny**, with test names describing identity, action, and expected outcome for fast CI diagnosis.

Within **SPRING_SECURITY_TESTING**, `@WithDomainUser` keeps tests aligned with domain language: **which user, in which tenant, holding which permissions, allowed to do what, and denied when**. By preserving the boundary between *mock Authentication for testing authorization* and *real authentication mechanisms*, custom annotations become a powerful tool without obscuring essential HTTP-layer security tests.
