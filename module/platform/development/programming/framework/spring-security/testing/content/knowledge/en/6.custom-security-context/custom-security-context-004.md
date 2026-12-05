# Assigning Explicit Authorities According to Test Policy

## 1. Permission Testing Must Start from the Application's Policy

A logged-in user is not automatically permitted to perform every action. In an invoicing system, a reader can view invoices but cannot issue invoices; a finance staff member can record payments but cannot manage users. If a test simply sets `@WithMockUser` with a default role and verifies the endpoint returns `200`, the test may accidentally grant more permissions than the real scenario and miss an authorization vulnerability.

Spring Security represents permissions through `GrantedAuthority`. An `Authentication` can carry multiple authorities; expressions like `hasAuthority`, `hasAnyAuthority`, `hasRole`, and `hasAnyRole` use them to decide whether to allow or deny access. When testing, we must assign the **exact minimal set of permissions for each scenario**, then test both allowed actions and actions that must be denied.

Within the **SPRING_SECURITY_TESTING** module, this topic connects a custom `SecurityContext` to verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks. This lesson focuses on translating business policy into explicit authorities in tests, distinguishing roles/scopes/authorities, and ensuring permissions are never over-granted.

After this lesson, you will be able to:

- Read an application's policy and determine the authorities required for each action.
- Distinguish roles prefixed with `ROLE_`, custom authorities, and OAuth2/JWT scopes prefixed with `SCOPE_`.
- Create a test annotation/factory that takes an explicit list of authorities, granting no permissions by default.
- Test an allowed/denied matrix using `MockMvc` or `WebTestClient`.
- Identify errors caused by mismatched authority strings, role prefixes, scope mappings, or unapplied security configurations.

## 2. Role, Authority, Permission, and Scope

These concepts are related, not synonymous:

| Concept | Meaning | Example | Common check |
| --- | --- | --- | --- |
| Role | A role group, typically bundling multiple responsibilities | `FINANCE`, `SUPPORT` | `hasRole('FINANCE')` |
| Authority | A permission string that Spring Security compares directly | `invoice:read`, `invoice:issue` | `hasAuthority('invoice:read')` |
| Permission | Application-domain permission terminology; usually mapped to an authority | `invoice:read` or `document:approve` | Typically `hasAuthority(...)` or a policy service |
| OAuth2 scope | Scope granted to an access token | `invoice.read` | Resource Server usually maps this to `SCOPE_invoice.read` |

`GrantedAuthority` is the contract Spring Security uses to represent a permission. `SimpleGrantedAuthority` is a straightforward implementation holding a single authority string. Strings are compared literally; `invoice:read`, `INVOICE:READ`, and `invoice.read` are three distinct values.

### 2.1. `hasRole` and `hasAuthority` Are Not Interchangeable

Under the default configuration, `hasRole('FINANCE')` checks for the `ROLE_FINANCE` authority. You do not pass the `ROLE_` prefix into `hasRole`:

```java
@PreAuthorize("hasRole('FINANCE')")
public void issueInvoice() {
    // ...
}
```

By contrast, `hasAuthority` compares the exact string passed to it:

```java
@PreAuthorize("hasAuthority('invoice:issue')")
public void issueInvoice() {
    // ...
}
```

In tests:

```java
@WithMockUser(roles = "FINANCE")
void financeRole() { /* authority is ROLE_FINANCE */ }

@WithMockUser(authorities = "invoice:issue")
void invoiceIssuePermission() { /* authority is invoice:issue */ }
```

In `@WithMockUser`, pick `roles` or `authorities` according to the policy. `roles` gets the default role prefix prepended by Spring; `authorities` is used verbatim. Do not use both attributes in the same annotation. If the application configures a custom role prefix via `GrantedAuthorityDefaults`, make sure tests reflect that exact configuration.

### 2.2. A JWT Scope Is Not Automatically Equivalent to an Application Permission

In an OAuth2 Resource Server, the default `JwtGrantedAuthoritiesConverter` reads scopes from the `scope` or `scp` claim and produces authorities prefixed with `SCOPE_`. For example, the scope `invoice.read` usually becomes `SCOPE_invoice.read`. Therefore:

- `hasAuthority('SCOPE_invoice.read')` checks the authority under the default mapping.
- `hasAuthority('invoice:read')` checks a separate application permission, which requires a custom converter or mapping if derived from claims.
- `hasRole('FINANCE')` does not automatically match the `invoice.read` scope.

Do not rename scopes into permissions solely inside tests to make tests pass. Tests must mirror the policy and converter running in the application.

## 3. Turning Policy into a Test Matrix

Suppose an application manages invoices for multiple tenants. The policy for reading invoices is:

1. The request must have an authenticated user.
2. The authentication must carry a principal with a `tenantId`.
3. The user must have the `invoice:read` authority.
4. The principal's tenant must match the requested tenant.

The policy for issuing invoices requires `invoice:issue` and a matching tenant. No default role is considered sufficient unless the policy explicitly states so.

Before writing tests, build a matrix:

| Case | Granted authorities | Principal's tenant | Action | Expected |
| --- | --- | --- | --- | --- |
| Reader in matching tenant | `invoice:read` | `tenant-a` | Read `tenant-a` | Allowed |
| User with only issue permission | `invoice:issue` | `tenant-a` | Read `tenant-a` | Denied |
| User with no permissions | Empty | `tenant-a` | Read `tenant-a` | Denied |
| Has permission but wrong tenant | `invoice:read` | `tenant-b` | Read `tenant-a` | Denied |
| Has general role but lacks permission | `ROLE_FINANCE` | `tenant-a` | Read `tenant-a` | Denied if policy does not map this role |
| Unauthenticated | None | None | Read `tenant-a` | Denied at authentication entry point |

The matrix forces us to test both **sufficient** and **necessary** conditions. If only the matching-tenant reader case returns `200`, the tests have not proved that users lacking permissions or belonging to another tenant are blocked.

```mermaid
flowchart TD
    A[HTTP request] --> B{Authenticated?}
    B -- No --> U[401 per entry point]
    B -- Yes --> C{Has invoice:read?}
    C -- No --> F[403 Forbidden]
    C -- Yes --> D{Principal has tenant?}
    D -- No --> F
    D -- Yes --> E{Principal tenant matches requested tenant?}
    E -- No --> F
    E -- Yes --> G[200 OK]
```

## 4. Defining Identity and Policy for the Example

For illustration, the principal holds only the user identifier and tenant. Place `InvoicePrincipal.java` in `src/main/java/com/example/security`:

```java
package com.example.security;

import java.security.Principal;

public record InvoicePrincipal(String userId, String tenantId)
        implements Principal {

    public InvoicePrincipal {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
    }

    @Override
    public String getName() {
        return userId;
    }
}
```

Define the authority names used in the application in `InvoiceAuthorities.java`:

```java
package com.example.security;

public final class InvoiceAuthorities {

    public static final String READ = "invoice:read";
    public static final String ISSUE = "invoice:issue";
    public static final String REFUND = "invoice:refund";

    private InvoiceAuthorities() {
    }
}
```

Centralizing permission names in one place reduces typos in Java code. SpEL expressions such as `hasAuthority('invoice:read')` still need the exact string. If you want to avoid repeating strings in SpEL, you can reference Java constants via `T(com.example.security.InvoiceAuthorities).READ`, provided the package and class are accessible to SpEL in the application.

Create the tenant-checking component in `InvoiceTenantPolicy.java`:

```java
package com.example.security;

import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("invoiceTenantPolicy")
public class InvoiceTenantPolicy {

    public boolean matches(Authentication authentication, String requestedTenant) {
        return authentication != null
                && authentication.isAuthenticated()
                && authentication.getPrincipal() instanceof InvoicePrincipal principal
                && principal.tenantId().equals(requestedTenant);
    }
}
```

This component checks only the principal and tenant. The `invoice:read` authority is checked separately with `hasAuthority`, making it clear in tests whether a denial was caused by missing permission or a tenant mismatch.

Illustrative controller:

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
    @PreAuthorize("hasAuthority('invoice:read') and "
            + "@invoiceTenantPolicy.matches(authentication, #tenantId)")
    public Map<String, String> readInvoices(
            @PathVariable("tenantId") @P("tenantId") String tenantId,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            InvoicePrincipal principal) {
        return Map.of("tenantId", tenantId, "userId", principal.userId());
    }
}
```

`@P("tenantId")` supplies the parameter name for the SpEL expression. Enable method security with `@EnableMethodSecurity`; otherwise `@PreAuthorize` may not execute. The application also needs a `SecurityFilterChain` protecting unauthenticated requests. With the default HTTP Basic entry point, anonymous requests typically receive `401`, while authenticated users lacking permissions or having the wrong tenant receive `403`.

## 5. Creating an Annotation and Factory for Explicit Authorities

`@WithMockUser` works well if you only need a simple username and authorities. When tests need a principal with a tenant or domain attributes, create a custom annotation so each scenario's permission set is declared directly.

### 5.1. An Annotation That Grants Permissions Only When Requested by the Test

Place `WithInvoiceUser.java` in `src/test/java/com/example/security`:

```java
package com.example.security;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithInvoiceUserFactory.class)
public @interface WithInvoiceUser {

    String userId() default "u-42";

    String tenantId() default "tenant-a";

    // No default authorities: each test must explicitly state the required permissions.
    String[] authorities() default {};
}
```

Setting `authorities = {}` by default is intentional. When a test forgets to declare permissions, the created user has no authorities and the test will not accidentally pass a policy due to default permissions. This applies the principle of **least privilege** directly inside the test fixture.

### 5.2. Factory Converting Strings to `GrantedAuthority`

Create `WithInvoiceUserFactory.java`:

```java
package com.example.security;

import java.util.Arrays;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithInvoiceUserFactory
        implements WithSecurityContextFactory<WithInvoiceUser> {

    @Override
    public SecurityContext createSecurityContext(WithInvoiceUser marker) {
        InvoicePrincipal principal =
                new InvoicePrincipal(marker.userId(), marker.tenantId());

        var authorities = Arrays.stream(marker.authorities())
                .map(String::trim)
                .filter(value -> !value.isEmpty())
                .distinct()
                .map(SimpleGrantedAuthority::new)
                .toList();

        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        principal, null, authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

The factory constructs a new `SecurityContext`, a principal, and the exact list of authorities declared on the annotation. `SimpleGrantedAuthority` preserves the string verbatim after trimming leading/trailing whitespace; `distinct()` avoids duplicate authorities. In a real project, you can choose to reject empty strings rather than filtering them if you want misconfigured fixtures to fail fast. Either way, do not automatically prepend `ROLE_` or `SCOPE_` to custom permissions.

`UsernamePasswordAuthenticationToken.authenticated(...)` creates an authenticated token for testing purposes. If production requires a different subtype such as `JwtAuthenticationToken` or a custom token, the factory must build that exact subtype; this lesson assumes the controller only needs a standard `Authentication` paired with `InvoicePrincipal`.

### 5.3. Declaring the Authority Set Directly on Tests

```java
@Test
@WithInvoiceUser(authorities = { "invoice:read" })
void readerCanRead() { /* ... */ }

@Test
@WithInvoiceUser(authorities = { "invoice:issue" })
void issuerDoesNotAutomaticallyRead() { /* ... */ }

@Test
@WithInvoiceUser(authorities = {})
void userWithoutPermissionIsDenied() { /* ... */ }
```

The test names express the policy; the authority lists state exactly what the user is granted. The `invoice:issue` permission does not imply `invoice:read` unless the application configures a role hierarchy or policy mapping establishing that relationship. Tests should reflect actual permission relationships rather than assuming inheritance.

## 6. Verifying the Policy with `MockMvc`

Add the appropriate test dependencies, for example with Gradle and Spring Boot:

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The test example below assumes the controller, policy, annotation, and factory above are present; Spring Boot configures `MockMvc` with security filters:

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
class InvoiceAuthorityTests {

    @Autowired
    MockMvc mvc;

    @Test
    @WithInvoiceUser(userId = "reader-1", tenantId = "tenant-a",
            authorities = { "invoice:read" })
    void readerDungTenantDuocPhep() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.userId").value("reader-1"));
    }

    @Test
    @WithInvoiceUser(tenantId = "tenant-a", authorities = { "invoice:issue" })
    void issuerKhongMacDinhCoQuyenRead() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithInvoiceUser(tenantId = "tenant-a", authorities = {})
    void khongCoAuthorityBiTuChoi() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithInvoiceUser(tenantId = "tenant-b", authorities = { "invoice:read" })
    void coQuyenNhungSaiTenantBiTuChoi() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    void anonymousBiTuChoi() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isUnauthorized());
    }
}
```

These outcomes assume the HTTP Basic entry point and method security from the example configuration. If an application uses a login page or a custom `AuthenticationEntryPoint`, the status for anonymous requests might be a redirect or a custom response. Do not confuse `401` with `403`: `401` means no valid authentication is present; `403` means the request is authenticated but disallowed by policy.

### 6.1. Inspecting the Actual Authorities Created by the Factory

When a test returns an unexpected status, verify the context first:

```java
@Test
@WithInvoiceUser(userId = "reader-1", tenantId = "tenant-a",
        authorities = { "invoice:read" })
void factoryGanDungAuthorities() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.isAuthenticated()).isTrue();
    assertThat(authentication.getPrincipal())
            .isInstanceOf(InvoicePrincipal.class);
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactly("invoice:read");
}
```

This method lives inside a Spring Test-enabled class; it needs a static import of `assertThat` from AssertJ and imports for `Authentication`, `GrantedAuthority`, and `SecurityContextHolder`. It verifies the populated data rather than replacing HTTP tests: the filter chain, method security, and tenant policy still must be tested via request tests.

### 6.2. Request-Scoped Authorities with `MockMvc`

If only a single request needs a specific authority and no domain principal is required, use a request post-processor:

```java
mvc.perform(get("/api/public-report")
        .with(user("auditor").authorities(
                new SimpleGrantedAuthority("report:read"))))
    .andExpect(status().isOk());
```

This snippet needs static import `SecurityMockMvcRequestPostProcessors.user`. `user()` creates a per-request mock user; `.authorities(...)` assigns authorities verbatim. When an endpoint expects `InvoicePrincipal`, use `authentication(...)` with a token carrying the proper principal or the custom annotation/factory above. If building `MockMvc` manually, apply `.apply(springSecurity())` to attach the Spring Security filter chain.

## 7. Role-Based Permissions and Role Hierarchy

Some systems prefer managing roles at a group level and mapping them to fine-grained permissions. For instance, `ROLE_FINANCE_MANAGER` might include `invoice:read` and `invoice:issue`. Spring Security supports `RoleHierarchy`; however, whether the hierarchy takes effect depends on how the application configures it and where permissions are checked.

Two common strategies:

| Strategy | Representation | What tests must prove |
| --- | --- | --- |
| Grant fine-grained permissions directly | Authentication contains `invoice:read`, `invoice:issue` | Each test receives only the exact permission for the action under test |
| Grant a role and derive permissions via hierarchy/mapping | Authentication contains `ROLE_FINANCE_MANAGER` | The hierarchy configuration actually derives the expected permissions; the role does not grant extra permissions outside policy |

If production uses a role hierarchy, write integration tests to verify the inheritance relationship. A unit test that merely constructs `SimpleGrantedAuthority("ROLE_FINANCE_MANAGER")` does not automatically prove `invoice:read` is derived. When testing policies directly, you can supply the resolved effective authorities; when testing the hierarchy configuration, run through the actual hierarchy component in use.

Do not grant both `ROLE_ADMIN` and all fine-grained permissions in a fixture if production policy only assigns the role and relies on mapping. Overly broad fixtures can mask mapping bugs or allow an endpoint to pass due to excess permissions.

## 8. JWT Scopes and Authorities in Resource Server Tests

When an endpoint is protected by JWT, determine whether the policy expects a **scope authority** or a **custom permission**. For example, if the endpoint uses:

```java
@PreAuthorize("hasAuthority('SCOPE_invoice.read')")
```

then tests must supply the exact `SCOPE_invoice.read`. With `MockMvc`, the `jwt()` helper constructs a request with a `JwtAuthenticationToken`:

```java
mvc.perform(get("/api/jwt/invoices")
        .with(jwt()
                .jwt(token -> token
                        .subject("u-42")
                        .claim("scope", "invoice.read"))
                .authorities(new SimpleGrantedAuthority("SCOPE_invoice.read"))))
    .andExpect(status().isOk());
```

This example is for a Resource Server endpoint using JWT. It requires static importing `SecurityMockMvcRequestPostProcessors.jwt`, importing `SimpleGrantedAuthority`, and ensuring `MockMvc` has security filters attached. When passing `.authorities(...)` explicitly, the test checks the policy against the supplied authority; it **does not prove** that the `scope` claim is mapped correctly by the converter.

To test the default converter, you can test the output of `JwtGrantedAuthoritiesConverter` separately:

```java
Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "none")
        .claim("scope", "invoice.read profile")
        .build();

JwtGrantedAuthoritiesConverter converter = new JwtGrantedAuthoritiesConverter();
Collection<GrantedAuthority> authorities = converter.convert(jwt);

assertThat(authorities)
        .extracting(GrantedAuthority::getAuthority)
        .contains("SCOPE_invoice.read", "SCOPE_profile");
```

This tests the claim-to-authority mapping; it requires importing `Jwt`, `JwtGrantedAuthoritiesConverter`, `Collection`, `GrantedAuthority`, and AssertJ. If the application registers a custom converter, test the actual bean/converter instead of instantiating the default converter in the test. Mock JWTs also do not verify signatures, issuer, or audience; those token-validation checks require separate tests.

## 9. Reactive: Assigning Authorities per `WebTestClient` Request

In WebFlux, the security context travels through the Reactor Context. Use `WebTestClient` with Spring Security Test to attach authentication and authorities to each request.

If you only need a mock user with simple authorities:

```java
webTestClient.mutateWith(mockUser()
        .authorities(new SimpleGrantedAuthority("invoice:read")))
        .get().uri("/api/reactive/invoices")
        .exchange()
        .expectStatus().isOk();
```

If the endpoint requires a domain principal, build an authentication with the matching principal and authorities and use `mockAuthentication`:

```java
Authentication authentication = UsernamePasswordAuthenticationToken.authenticated(
        new InvoicePrincipal("u-42", "tenant-a"),
        null,
        List.of(new SimpleGrantedAuthority("invoice:read")));

webTestClient.mutateWith(mockAuthentication(authentication))
        .get().uri("/api/reactive/tenants/tenant-a/invoices")
        .exchange()
        .expectStatus().isOk();
```

Both examples assume matching Reactive routes and policies exist. Statically import `mockUser`/`mockAuthentication` from `SecurityMockServerConfigurers`. When creating the client from an application context, apply `springSecurity()` while building `WebTestClient`. For reactive method security, enable `@EnableReactiveMethodSecurity`; if using `@WithSecurityContext` in reactive tests, ensure `ReactorContextTestExecutionListener` is integrated. Do not rely on `SecurityContextHolder`'s ThreadLocal to propagate identity across a reactive pipeline.

## 10. Common Mistakes When Assigning Authorities

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `hasAuthority('invoice:read')` denied despite `roles = "FINANCE"` | Role generates `ROLE_FINANCE`, not automatically equal to `invoice:read` | Check the app's role-to-permission mapping; grant the right authority or test the hierarchy |
| `hasRole('FINANCE')` denied with `authorities = "FINANCE"` | `hasRole` looks for `ROLE_FINANCE` by default | Use `roles = "FINANCE"` or pass `ROLE_FINANCE` verbatim to authorities |
| JWT has `scope` but policy rejects it | Actual authority is `SCOPE_invoice.read`, while policy checks `invoice:read` | Inspect the converter and align the policy |
| Test always passes even when permissions are removed | Fixture grants overly broad default authorities or a role hierarchy applies | Default authorities to empty and assert the actual granted list |
| Test fails due to whitespace or case mismatch | Authorities are compared by exact string match | Use constants, avoid manual typing, and inspect factory output |
| Request lacking permission returns `200` | Method security not enabled or filter chain not attached | Check `@EnableMethodSecurity`, `@AutoConfigureMockMvc`, `.apply(springSecurity())` |
| Anonymous returns `403` instead of `401` | Entry point/access-denied handler or app auth config differs from example | Inspect `AuthenticationEntryPoint` and HTTP configuration |
| Authorized POST still returns `403` | Missing CSRF token in an app with CSRF enabled | Use `.with(csrf())` to test authorization independently |
| WebFlux test does not receive authority | Authentication not in Reactor Context or client lacks security configurer | Use `mutateWith(...)`, `springSecurity()`, and proper reactive config |

A useful rule of thumb is to assert the authority list in important fixtures. If the policy requires `invoice:read`, assert explicitly that the authentication contains `invoice:read`, rather than merely asserting `isAuthenticated() == true`.

## 11. Practice Exercise

Extend the invoicing application with two endpoints:

- `GET /api/tenants/{tenantId}/invoices` requiring `invoice:read`.
- `POST /api/tenants/{tenantId}/invoices` requiring `invoice:issue` and a valid CSRF token if CSRF is enabled.

Write at least the following cases using `MockMvc`:

1. A user with only `invoice:read` can read invoices for the matching tenant.
2. A user with only `invoice:read` cannot issue invoices.
3. A user with only `invoice:issue` can issue invoices but cannot read them by default.
4. A user with the right authority but wrong tenant is denied.
5. A user with no authorities is denied on both endpoints.
6. An anonymous user is blocked at the authentication entry point.
7. A dedicated test verifying role hierarchy if the application defines `ROLE_FINANCE_MANAGER` as including both permissions above.
8. A POST test with the authority but without a CSRF token is rejected for CSRF; add `.with(csrf())` to confirm the authorization check succeeds.

Next, port one endpoint to WebFlux and repeat at least one allowed case, one missing-permission case, and one wrong-tenant case with `WebTestClient`.

### Self-Assessment Questions

- Why does `roles = "FINANCE"` not automatically satisfy `hasAuthority('invoice:read')`?
- Why should a test annotation default `authorities = {}`?
- If a `jwt()` test passes `.authorities(...)` explicitly, what has been tested and what remains untested regarding the `scope` claim?
- When should you grant a role versus granting a permission directly in tests?
- Why do tests need both `200` and `403` cases instead of only verifying that an endpoint denies access?
- A `POST` request returning `403` could be due to missing authority or missing CSRF; how do you distinguish the two causes?

## References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — `@WithMockUser` and `@WithSecurityContext`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Request Post Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html)
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)

An authorization test is valuable when the granted authorities come directly from policy, the fixture's permission set is explicitly scoped, and scenarios with missing permissions or out-of-scope access are all rejected. Treat `Authentication` as a concrete permission set bound to a verified identity; test permissions and tenants independently to catch both over-privileged grants and cross-tenant access bugs.
