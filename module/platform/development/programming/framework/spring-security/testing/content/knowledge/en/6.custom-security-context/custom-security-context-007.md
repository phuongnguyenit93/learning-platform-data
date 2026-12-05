# Parameterizing Annotations for Multiple Roles or Tenants

## 1. Why Do We Need Parameterized Test Annotations?

An application often has multiple user groups and multiple data scopes. For instance, `FINANCE` can view invoices, `AUDITOR` can also view them but cannot issue them; a user may operate inside `tenant-a` without permission to read `tenant-b`. If every scenario gets its own separate annotation like `@WithFinanceUser`, `@WithAuditorUser`, and `@WithTenantAUser`, the number of fixtures grows quickly and becomes hard to maintain.

Instead, we can define **one parameterized test annotation** to describe the identity, active tenant, multiple roles, and specific permissions. The factory reads those attributes and constructs an `Authentication` with the corresponding `GrantedAuthority` list. Each test simply declares its scenario data:

```java
@WithTenantUser(
    userId = "u-42",
    tenantId = "tenant-a",
    roles = { "FINANCE", "AUDITOR" },
    permissions = { "invoice:read" }
)
```

In the **SPRING_SECURITY_TESTING** module, this approach supports verifying authentication and authorization on Servlet and Reactive stacks using `spring-security-test`, `MockMvc`, `WebTestClient`, and simulated authentications. This lesson focuses on expressing multiple roles and tenants with one flexible fixture while testing both allowed and denied cases.

After this lesson, you will be able to:

- Design an annotation accepting `userId`, `tenantId`, multiple roles, and multiple permissions.
- Map roles to `ROLE_`-prefixed authorities while keeping permissions verbatim.
- Use `hasRole`, `hasAnyRole`, `hasAuthority`, and `hasAnyAuthority` accurately against policy.
- Write tests for multiple roles, missing roles, missing permissions, and tenant mismatches.
- Reuse annotations at the class or method level while keeping each scenario independent.
- Recognize when a single `tenantId` represents an active tenant and when multi-tenant membership checks are needed.

## 2. Distinguishing Roles, Permissions, and Tenants

Roles and permissions are frequently used together yet represent two different dimensions of policy:

| Attribute | Meaning | Example | Mapping in Spring Security |
| --- | --- | --- | --- |
| Role | User responsibility group | `FINANCE`, `AUDITOR` | `ROLE_FINANCE`, `ROLE_AUDITOR` |
| Permission | Specific action allowed | `invoice:read`, `invoice:issue` | `invoice:read`, `invoice:issue` |
| Tenant | Data scope the current identity may operate on | `tenant-a` | Typically a principal/claim attribute checked separately by policy |

Under default conventions, `hasRole('FINANCE')` checks the `ROLE_FINANCE` authority; the argument to `hasRole` does not need the prefix. `hasAuthority('invoice:read')` performs an exact string comparison and adds no prefix. Therefore, the factory must define clearly how roles and permissions are transformed:

- `roles = { "FINANCE" }` produces `ROLE_FINANCE`.
- `permissions = { "invoice:read" }` produces `invoice:read`.
- `tenantId = "tenant-a"` goes into the principal; it does not turn into a role or permission.

Do not pass `roles = { "ROLE_FINANCE" }` if the factory adds the `ROLE_` prefix itself, as the result becomes `ROLE_ROLE_FINANCE`. Likewise, do not turn a tenant into an authority if the application policy compares the tenant against the resource. Roles/permissions answer *what the user may do*; the tenant answers *in which scope the user may act*.

## 3. Designing a Multi-Parameter Annotation

The running example is an invoice-reading API in a multi-tenant application. Place the minimal principal in `src/main/java/com/example/security/TenantPrincipal.java`:

```java
package com.example.security;

import java.security.Principal;

public record TenantPrincipal(String userId, String tenantId)
        implements Principal {

    public TenantPrincipal {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId must not be blank");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId must not be blank");
        }
    }

    @Override
    public String getName() {
        return userId;
    }
}
```

Place the test annotation in `src/test/java/com/example/security/WithTenantUser.java`:

```java
package com.example.security;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@Inherited
@Documented
@WithSecurityContext(factory = WithTenantUserFactory.class)
public @interface WithTenantUser {

    String userId() default "u-42";

    String tenantId() default "tenant-a";

    // Role values omit ROLE_; the factory is responsible for adding the prefix.
    String[] roles() default {};

    // Permissions are kept verbatim.
    String[] permissions() default {};
}
```

The annotation uses `String[]` so a test can grant multiple roles or permissions. Both arrays default to empty, keeping the fixture aligned with least privilege: each test must declare explicitly what it needs. `@Retention(RUNTIME)` lets Spring Security Test read the parameters at runtime; `@WithSecurityContext` links the annotation to its factory.

## 4. Factory Mapping Roles and Permissions to Authorities

Place `WithTenantUserFactory.java` in `src/test/java/com/example/security`:

```java
package com.example.security;

import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithTenantUserFactory
        implements WithSecurityContextFactory<WithTenantUser> {

    @Override
    public SecurityContext createSecurityContext(WithTenantUser marker) {
        TenantPrincipal principal =
                new TenantPrincipal(marker.userId(), marker.tenantId());

        Set<GrantedAuthority> authorities = new LinkedHashSet<>();

        for (String role : marker.roles()) {
            String normalizedRole = requireValue(role, "role");
            if (normalizedRole.startsWith("ROLE_")) {
                throw new IllegalArgumentException(
                        "Declare roles without the ROLE_ prefix: " + normalizedRole);
            }
            authorities.add(new SimpleGrantedAuthority("ROLE_" + normalizedRole));
        }

        for (String permission : marker.permissions()) {
            authorities.add(new SimpleGrantedAuthority(
                    requireValue(permission, "permission")));
        }

        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        principal, null, authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }

    private static String requireValue(String value, String field) {
        if (value == null || value.isBlank() || !value.equals(value.trim())) {
            throw new IllegalArgumentException(
                    field + " must not be blank or have leading/trailing whitespace");
        }
        return value;
    }
}
```

The factory performs three distinct steps:

1. Builds a `TenantPrincipal` from the annotation's `userId` and `tenantId`.
2. Converts each role to `ROLE_` plus the role name; permissions remain verbatim.
3. Creates a fresh `Authentication` and `SecurityContext` for this test execution.

`LinkedHashSet` eliminates duplicate authorities while preserving declaration order, making assertions easy to read. `requireValue` causes misconfigured fixtures (blank strings or leading/trailing whitespace) to fail fast during context preparation. The factory does not query real memberships; therefore, if the application supports multiple tenants, tests must either declare verified tenants per scenario or use another factory backed by a membership service.

`UsernamePasswordAuthenticationToken.authenticated(...)` only simulates a completed authentication to test authorization. It does not execute password authentication. If a production controller or service requires a different `Authentication` subtype, the factory must construct that exact type per the application's contract.

## 5. Application Policy Using Roles, Permissions, and Tenant

Create the tenant-checking component in `src/main/java/com/example/security/TenantPolicy.java`:

```java
package com.example.security;

import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("tenantPolicy")
public class TenantPolicy {

    public boolean matches(Authentication authentication, String requestedTenant) {
        return authentication != null
                && authentication.isAuthenticated()
                && authentication.getPrincipal() instanceof TenantPrincipal principal
                && principal.tenantId().equals(requestedTenant);
    }
}
```

The controller requires the user to hold either the `FINANCE` or `AUDITOR` role, have the `invoice:read` permission, and match the tenant:

```java
package com.example.security;

import java.util.Map;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.parameters.P;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tenants")
public class InvoiceController {

    @GetMapping("/{tenantId}/invoices")
    @PreAuthorize("hasAnyRole('FINANCE', 'AUDITOR') "
            + "and hasAuthority('invoice:read') "
            + "and @tenantPolicy.matches(authentication, #tenantId)")
    public Map<String, String> readInvoices(
            @PathVariable("tenantId") @P("tenantId") String tenantId,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            TenantPrincipal principal) {
        return Map.of("tenantId", tenantId, "userId", principal.userId());
    }
}
```

`hasAnyRole('FINANCE', 'AUDITOR')` means the user holds at least one role in the list. If the factory grants both roles, the user still satisfies the condition; if it grants only `AUDITOR`, the user is also allowed provided they have the permission and matching tenant. `hasAuthority('invoice:read')` is an independent condition, so a role does not substitute for the permission. `@P("tenantId")` lets SpEL reference the method parameter reliably even when parameter names are not preserved by the compiler.

The application needs `@EnableMethodSecurity` enabled and a `SecurityFilterChain` requiring authentication. With the default HTTP Basic entry point, anonymous requests typically return `401`; authenticated users lacking the role/permission or belonging to the wrong tenant return `403`.

## 6. Parameterizing Multiple Roles

The following tests use the same annotation while describing different combinations of permissions:

```java
@Test
@WithTenantUser(roles = { "FINANCE" },
        permissions = { "invoice:read" })
void financeCanRead() {
    // ...
}

@Test
@WithTenantUser(roles = { "AUDITOR" },
        permissions = { "invoice:read" })
void auditorCanRead() {
    // ...
}

@Test
@WithTenantUser(roles = { "FINANCE", "AUDITOR" },
        permissions = { "invoice:read" })
void userCanHoldMultipleRoles() {
    // ...
}

@Test
@WithTenantUser(roles = { "SUPPORT" },
        permissions = { "invoice:read" })
void unrelatedRoleIsDenied() {
    // ...
}
```

With the policy `hasAnyRole('FINANCE', 'AUDITOR')`, the first three cases are allowed when the remaining conditions hold; `SUPPORT` is rejected. If the policy uses `hasRole('FINANCE') and hasRole('AUDITOR')`, the user must have **both** roles. Write expressions to match business rules rather than assuming a list of roles in the annotation automatically implies AND or OR; the relationship is determined by the policy.

### Roles and Permissions Do Not Automatically Imply Each Other

Having `ROLE_FINANCE` does not automatically grant `invoice:read`. For a role to grant multiple permissions, the application must configure a `RoleHierarchy`, `GrantedAuthoritiesMapper`, or an explicit conversion policy. Tests should pass through that mechanism when the goal is to verify the mapping. Do not manually add permissions in the annotation just to make a test pass when production expects permissions to be derived from roles.

## 7. Parameterizing Multiple Tenants

Since `tenantId` is a property of the principal, the same roles/permissions can be tested across different tenants:

```java
@Test
@WithTenantUser(userId = "reader-a", tenantId = "tenant-a",
        roles = { "AUDITOR" }, permissions = { "invoice:read" })
void auditorReadsTenantA() {
    // Request to /api/tenants/tenant-a/invoices is allowed.
}

@Test
@WithTenantUser(userId = "reader-b", tenantId = "tenant-b",
        roles = { "AUDITOR" }, permissions = { "invoice:read" })
void auditorCannotReadTenantAWhenActiveInTenantB() {
    // Request to /api/tenants/tenant-a/invoices is denied.
}
```

Both tests share the same role and permission, differing only in the principal's tenant. This isolates the variable to prove the authorization decision genuinely checks the tenant.

**A user belonging to multiple tenants:** the current annotation models one active tenant at a time. If a user has memberships in `tenant-a` and `tenant-b`, one test per tenant can use the same `userId` with a different `tenantId`. In a real application, the server must verify the user's membership before creating the principal or switching the active tenant; never take the tenant from the URL and assume the user has access there. If policy needs to know *all* tenants a user belongs to, design a principal holding the verified membership set or inject a membership service into the factory and build the context from what the service returns.

## 8. Testing with `MockMvc`

With Spring Boot, test dependencies typically include:

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The integration test below assumes `InvoiceController`, `TenantPolicy`, `SecurityFilterChain`, method security, and the declared annotation/factory are present:

```java
package com.example.security;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class TenantRoleParameterizationTests {

    @Autowired
    MockMvc mvc;

    @Test
    @WithTenantUser(userId = "u-finance", tenantId = "tenant-a",
            roles = { "FINANCE" }, permissions = { "invoice:read" })
    void financeRoleCanReadOwnTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.userId").value("u-finance"));
    }

    @Test
    @WithTenantUser(userId = "u-auditor", tenantId = "tenant-a",
            roles = { "AUDITOR" }, permissions = { "invoice:read" })
    void auditorRoleCanReadOwnTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk());
    }

    @Test
    @WithTenantUser(roles = { "FINANCE", "AUDITOR" },
            permissions = { "invoice:read" })
    void multipleRolesAreMapped() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk());
    }

    @Test
    @WithTenantUser(roles = { "SUPPORT" },
            permissions = { "invoice:read" })
    void unrelatedRoleIsDenied() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithTenantUser(roles = { "FINANCE" }, permissions = {})
    void missingPermissionIsDenied() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithTenantUser(tenantId = "tenant-b", roles = { "AUDITOR" },
            permissions = { "invoice:read" })
    void sameRoleButWrongTenantIsDenied() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    void anonymousIsRejected() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isUnauthorized());
    }
}
```

Expected outcome matrix:

| Roles | Permissions | Tenant in principal | Tenant in request | Outcome |
| --- | --- | --- | --- | --- |
| `FINANCE` | `invoice:read` | `tenant-a` | `tenant-a` | `200` |
| `AUDITOR` | `invoice:read` | `tenant-a` | `tenant-a` | `200` |
| `FINANCE`, `AUDITOR` | `invoice:read` | `tenant-a` | `tenant-a` | `200` |
| `SUPPORT` | `invoice:read` | `tenant-a` | `tenant-a` | `403` |
| `FINANCE` | Empty | `tenant-a` | `tenant-a` | `403` |
| `AUDITOR` | `invoice:read` | `tenant-b` | `tenant-a` | `403` |
| Anonymous | None | None | `tenant-a` | `401` per HTTP Basic entry point |

If a test missing a role still returns `200`, check whether method security and the policy are actually active. If anonymous returns a redirect instead of `401`, that may be the expected behavior for form login. When building `MockMvc` manually with `MockMvcBuilders`, remember `.apply(springSecurity())`; `@AutoConfigureMockMvc` usually integrates the filter chain in Spring Boot.

## 9. Using Annotations at the Class Level and Method Level

`@WithSecurityContext` can be applied via custom annotations at the test class or test method level. Class level is convenient when many tests share a default identity; method level is convenient when individual tests vary roles, permissions, or tenants.

Example setting a class-level default:

```java
@SpringBootTest
@AutoConfigureMockMvc
@WithTenantUser(userId = "u-default", tenantId = "tenant-a",
        roles = { "AUDITOR" }, permissions = { "invoice:read" })
class InvoiceReadTests {

    @Test
    void defaultAuditorReadsTenantA() {
        // Uses the context declared at the class level.
    }

    @Test
    @WithTenantUser(userId = "u-finance", tenantId = "tenant-b",
            roles = { "FINANCE" }, permissions = { "invoice:read" })
    void financeUserUsesAnotherTenant() {
        // Uses the context declared for this scenario.
    }
}
```

When a different context is needed, place the annotation directly on the test method so the scenario reads clearly. Avoid stacking multiple custom security annotations on the same element and relying on undefined precedence. If one test class holds too many scenarios with widely differing identities, splitting into smaller classes can make policies easier to read.

## 10. Per-Request Authentication and WebFlux

### 10.1. Multiple Identities in One Servlet Test

If a test method needs to send multiple requests as different tenants, use the `authentication(...)` request post-processor instead of mutating a shared context:

```java
Authentication tenantA = UsernamePasswordAuthenticationToken.authenticated(
        new TenantPrincipal("u-42", "tenant-a"), null,
        List.of(new SimpleGrantedAuthority("ROLE_AUDITOR"),
                new SimpleGrantedAuthority("invoice:read")));

Authentication tenantB = UsernamePasswordAuthenticationToken.authenticated(
        new TenantPrincipal("u-42", "tenant-b"), null,
        List.of(new SimpleGrantedAuthority("ROLE_AUDITOR"),
                new SimpleGrantedAuthority("invoice:read")));

mvc.perform(get("/api/tenants/tenant-a/invoices")
        .with(authentication(tenantA)))
    .andExpect(status().isOk());

mvc.perform(get("/api/tenants/tenant-a/invoices")
        .with(authentication(tenantB)))
    .andExpect(status().isForbidden());
```

This example requires static import `SecurityMockMvcRequestPostProcessors.authentication` and the corresponding matchers and request builders. Each request gets its own authentication. This works well for comparing two identities inside one test without mutating the principal or token used by an earlier request.

### 10.2. Reactive with `WebTestClient`

In WebFlux, the security context propagates through the Reactor Context. `WebTestClient` provides `mockAuthentication(...)` to supply an authentication with a specific principal and authorities:

```java
Authentication auditor = UsernamePasswordAuthenticationToken.authenticated(
        new TenantPrincipal("u-auditor", "tenant-a"), null,
        List.of(new SimpleGrantedAuthority("ROLE_AUDITOR"),
                new SimpleGrantedAuthority("invoice:read")));

webTestClient.mutateWith(mockAuthentication(auditor))
        .get().uri("/api/reactive/tenants/tenant-a/invoices")
        .exchange()
        .expectStatus().isOk();
```

This example assumes a matching Reactive route and policy are configured; use static import `SecurityMockServerConfigurers.mockAuthentication`. If the client is built from an application context, integrate `springSecurity()` when building `WebTestClient`. To test another tenant, construct a new authentication with `tenant-b`, call the same URI, and expect `403`. Do not use `SecurityContextHolder` ThreadLocal to propagate context through a reactive pipeline.

## 11. Common Mistakes When Parameterizing Annotations

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `hasRole('FINANCE')` fails to match | Factory did not prepend `ROLE_`, or annotation already included the prefix | Specify roles without prefix; let the factory alone add the prefix |
| `hasAuthority('invoice:read')` fails to match | `ROLE_` was prepended to permission or the string was altered | Keep permissions verbatim and inspect actual authorities |
| User has one of several roles but is still denied | Policy uses `hasRole(A) and hasRole(B)` while test grants only one role | Use `hasAnyRole` if policy is OR; combine `hasRole` with AND if both are required |
| Wrong-tenant user can still read data | Policy checks only role/permission without checking tenant | Check the tenant from the verified principal against the resource tenant |
| Tests have too many permissions by default | Annotation provides default roles/permissions | Default arrays to empty and declare permissions explicitly per test |
| Role is expected to imply permission but test fails | Role hierarchy/mapper not configured, or test bypasses mapper | Test the actual mapping instead of manually adding permissions in fixtures |
| Factory rejects role value as invalid | Role name includes prefix or whitespace | Pass `FINANCE`, `AUDITOR`; do not pass `ROLE_FINANCE` |
| Reactive test does not see authentication | Context not placed into Reactor Context | Use `WebTestClient.mutateWith(...)` and the reactive security configurer |

## 12. Practice Exercise

Extend `@WithTenantUser` to support an invoice-issuing endpoint:

1. `GET /api/tenants/{tenantId}/invoices` requires either `FINANCE` or `AUDITOR`, the `invoice:read` permission, and a matching tenant.
2. `POST /api/tenants/{tenantId}/invoices` requires the `FINANCE` role, the `invoice:issue` permission, a matching tenant, and valid CSRF if CSRF is enabled.
3. Write tests for someone with both `FINANCE` and `AUDITOR`, someone with only `AUDITOR`, someone with only `SUPPORT`, and someone with the right role but missing permission.
4. Use the same `userId` with two different tenants to prove the tenant check in the policy works.
5. Write a test verifying the factory creates the exact strings `ROLE_FINANCE`, `ROLE_AUDITOR`, `invoice:read` and never produces `ROLE_ROLE_FINANCE`.
6. Repeat one allowed case and one wrong-tenant case on a Reactive endpoint with `WebTestClient`.

### Self-Assessment Questions

- Why does `roles = { "FINANCE", "AUDITOR" }` not automatically determine whether the policy is AND or OR?
- Where should the factory add the `ROLE_` prefix, and why should the annotation not require test authors to type it?
- Why must tenant checks be evaluated separately from roles and permissions?
- When does a multi-tenant user need a principal carrying the active tenant, and when do they need a list of verified memberships?
- What is the difference between `@WithTenantUser` and the `authentication(...)` request post-processor?
- When migrating a test to WebFlux, what mechanism injects authentication into the request pipeline?

## References

- [Spring Security — Testing Method Security and `@WithSecurityContext`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — `hasRole` and `hasAuthority` Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — MockMvc Request Post Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)

A well-parameterized annotation lets a single factory express diverse roles, permissions, and tenants while keeping each test's exact grants transparent. Have the factory translate roles and permissions consistently, store the tenant on the principal, and enforce the tenant in policy. When you do, allowed and denied test cases accurately reflect the application's authorization matrix.
