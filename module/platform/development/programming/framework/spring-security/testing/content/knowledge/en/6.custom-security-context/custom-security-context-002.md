# Creating a Principal with Domain Fields Like `userId` or `tenantId`

## 1. When Username and Roles Are Not Enough for Security Testing

An application often needs to know **who the caller is** and **which data that caller is permitted to operate on**. For example, a multi-tenant document management system receives `GET /api/tenants/tenant-a/documents`. The user must have the `document:read` permission, yet that alone is still not enough: someone with permission to read `tenant-b`'s documents must not be able to read `tenant-a`'s documents.

`@WithMockUser(username = "alice", roles = "USER")` is very helpful when you only check usernames and authorities. However, if application code requires `userId`, `tenantId`, `organizationId`, or `accountType` directly from the authenticated user, the default principal of `@WithMockUser` does not represent those fields. The solution is to define a **domain principal** with a stable structure and construct an `Authentication` containing that principal in your test scenarios.

Within the scope of **Spring Security Testing**, this lesson focuses on modeling a custom identity, reading it from `SecurityContext`, and proving allowed/denied authorization via `MockMvc` or `WebTestClient`. The examples simulate an authenticated identity in order to test security behavior; password verification, JWT signature validation, and OIDC login require separate authentication tests.

After this lesson, you will be able to:

1. Distinguish `principal`, `Authentication`, `SecurityContext`, and tenant data appearing in the URL.
2. Design an immutable principal with `userId` and `tenantId`, avoiding confusing usernames with domain identifiers.
3. Attach the principal to a simulated authentication and access it safely via `@AuthenticationPrincipal` or `SecurityContextHolder`.
4. Test read permissions and tenant boundaries with allowed/denied cases, including the case where the principal has the wrong type.
5. Recognize the differences between Servlet/`MockMvc`, Reactive/`WebTestClient`, and JWT/OAuth2/OIDC tests.

## 2. Where Does the Principal Live in the Spring Security Model?

`SecurityContext` holds `Authentication`; `Authentication` carries the identity (`principal`), credentials (`credentials`, depending on type), and permissions (`GrantedAuthority`). The **principal** represents the logged-in subject; it is not synonymous with the permission set nor with a full database user record.

```mermaid
flowchart TD
    A[SecurityContext] --> B[Authentication]
    B --> C[principal: TenantPrincipal]
    B --> D[authorities: document:read]
    B --> E[authenticated: true]
    C --> F[userId = u-42]
    C --> G[tenantId = tenant-a]
    H[GET /api/tenants/tenant-a/documents] --> I[Check authority and tenant]
    F --> I
    G --> I
    D --> I
```

| Component | What does it mean? | Example |
| --- | --- | --- |
| `principal` | The caller's identity in the application | `TenantPrincipal("u-42", "tenant-a")` |
| `Authentication#getAuthorities()` | Permissions granted after authentication | `document:read`, `document:write` |
| `Authentication#isAuthenticated()` | Whether the authentication object is considered authenticated | `true` in a logged-in mock scenario |
| `SecurityContext` | Container holding the authentication in the current execution context | Test or request context |
| `tenantId` in URL | The target/data scope the client is requesting | `tenant-a` |

Key point: `tenantId` in the URL is **client input**. It only identifies the requested resource; it does not prove the caller belongs to that tenant. Access decisions must rely on the verified identity and server-side policy.

### `username`, `userId`, and `tenantId` Are Different

- `username` or email is a login/display name that can change with product policy.
- `userId` is typically the subject's stable internal identifier, suited for auditing and linking data.
- `tenantId` is the organization/customer scope within which the request is allowed to operate; it is not a `ROLE_USER` or `ROLE_ADMIN` permission.
- A person may belong to **multiple tenants**. In that case, the principal's `tenantId` can represent the **active tenant**; the application still must verify that the user is a valid member of the selected tenant. Never treat a client-supplied tenant ID as proof of membership.

## 3. Designing an Immutable Domain Principal

Suppose the application uses Java 17 or later and needs two fields: `userId` and `tenantId`. Create the following type in application code, for example `src/main/java/com/example/security/TenantPrincipal.java`:

```java
package com.example.security;

import java.security.Principal;

public record TenantPrincipal(String userId, String tenantId)
        implements Principal {

    public TenantPrincipal {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId must have a value");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId must have a value");
        }
    }

    @Override
    public String getName() {
        return userId;
    }
}
```

A `record` keeps fields immutable after creation; the compact constructor validates required values so tests cannot accidentally create a user with an empty tenant. `Principal#getName()` returns `userId`, giving places that read `authentication.getName()` a consistent value. If you use a plain record that does not implement `Principal`, the authentication name may be derived via the fallback rule of the `Authentication` type in use, such as the object's `toString()`.

This is a minimal learning model. In a real system, you might use a stronger identifier type like `UUID`, design a `TenantMembership` object, or include additional information genuinely needed for authorization decisions. Avoid putting passwords, access tokens, refresh tokens, secrets, or entire JPA entities into the principal. Data in the principal should be small, clear, and scoped to the authentication session lifecycle.

**Do not place authorities inside the principal merely for convenience.** In this design, the principal holds identity attributes while permissions live in `Authentication#getAuthorities()`. That makes it easy to test two distinct axes clearly: *right tenant but missing permission* and *sufficient permission but wrong tenant*.

### What Happens During Real Login?

Spring Security does not automatically know how to construct a `TenantPrincipal`. Once credentials have been verified by the appropriate mechanism (password, session, JWT, OIDC, etc.), the application's authentication layer must create or map the verified identity into the object used for authorization.

The example below is only a **post-authentication conversion helper**, not a login mechanism:

```java
// Only call after userId, tenantId, and authorities have been verified.
Authentication authenticatedUser(
        String verifiedUserId,
        String verifiedTenantId,
        Collection<? extends GrantedAuthority> verifiedAuthorities) {

    TenantPrincipal principal =
            new TenantPrincipal(verifiedUserId, verifiedTenantId);

    return UsernamePasswordAuthenticationToken.authenticated(
            principal, null, verifiedAuthorities);
}
```

In production, the `verified*` parameters must come from a server-verified/trusted source, such as an `AuthenticationProvider`, a tenant membership verification service, or validated and appropriately mapped JWT claims. Never call this function with an arbitrary `tenantId` taken from a client-supplied query parameter or header.

## 4. Creating a `SecurityContext` Containing the Principal for Tests

In a small unit test, you can construct an authentication directly to understand the structure:

```java
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

TenantPrincipal principal = new TenantPrincipal("u-42", "tenant-a");

Authentication authentication =
        UsernamePasswordAuthenticationToken.authenticated(
                principal,
                null,
                List.of(new SimpleGrantedAuthority("document:read")));

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
```

Here, `authentication.getPrincipal()` is `TenantPrincipal`; `authentication.getName()` is `u-42`; `authentication.getAuthorities()` contains `document:read`. Use `hasAuthority('document:read')` when checking this permission. By contrast, `hasRole('ADMIN')` typically looks for the `ROLE_ADMIN` authority, so do not confuse a role prefix with a custom permission.

In tests using Spring Test, let `@WithSecurityContext` and its listener handle setting up and clearing the context instead of calling `SecurityContextHolder.setContext(...)` across many tests. The direct approach is only suitable for isolated tests with explicit setup/cleanup; if you set the context manually, call `SecurityContextHolder.clearContext()` after the test to prevent identity leakage between test cases.

### Custom Annotation `@WithTenantPrincipal`

Place the annotation under `src/test/java/com/example/security/WithTenantPrincipal.java`:

```java
package com.example.security;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithTenantPrincipalFactory.class)
public @interface WithTenantPrincipal {

    String userId() default "u-42";

    String tenantId() default "tenant-a";

    String[] authorities() default { "document:read" };
}
```

The annotation describes the data for each scenario. You can vary the user, tenant, and permissions right at the test method without rewriting principal creation code.

Create the corresponding factory in `src/test/java/com/example/security/WithTenantPrincipalFactory.java`:

```java
package com.example.security;

import java.util.Arrays;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithTenantPrincipalFactory
        implements WithSecurityContextFactory<WithTenantPrincipal> {

    @Override
    public SecurityContext createSecurityContext(WithTenantPrincipal marker) {
        TenantPrincipal principal =
                new TenantPrincipal(marker.userId(), marker.tenantId());

        var authorities = Arrays.stream(marker.authorities())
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

On every call, the factory constructs a fresh `SecurityContext`. `WithSecurityContextFactory<WithTenantPrincipal>` is invoked by Spring Security Test through `WithSecurityContextTestExecutionListener`; the factory **returns** the context and does not install it into `SecurityContextHolder` itself. The listener sets up and cleans up the context at test lifecycle boundaries.

> `UsernamePasswordAuthenticationToken.authenticated(...)` here only represents a **mock-authenticated** user. No password check, JWT verification, `issuer` evaluation, or OIDC provider call occurs inside the factory.

## 5. Verifying the Principal with a Direct Test Case

When running with Spring Test (`@SpringBootTest` or `@ExtendWith(SpringExtension.class)` with appropriate configuration), you can verify that the annotation produces the right object and authorities:

```java
package com.example.security;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class TenantPrincipalContextTest {

    @Test
    @WithTenantPrincipal(userId = "u-42", tenantId = "tenant-a",
            authorities = { "document:read" })
    void principalCoDungTruongMien() {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();

        assertThat(auth).isNotNull();
        assertThat(auth.isAuthenticated()).isTrue();
        assertThat(auth.getName()).isEqualTo("u-42");
        assertThat(auth.getPrincipal()).isInstanceOf(TenantPrincipal.class);

        TenantPrincipal principal = (TenantPrincipal) auth.getPrincipal();
        assertThat(principal.userId()).isEqualTo("u-42");
        assertThat(principal.tenantId()).isEqualTo("tenant-a");

        assertThat(auth.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("document:read");
    }
}
```

This test verifies the **data contract** of the principal; it does not prove an endpoint will return `200`. To verify real HTTP protection, you need to run requests through the security filter chain and test both permissions and tenant boundaries.

## 6. Authorizing by Domain Principal in Servlet

Create a bean dedicated to tenant checks in `src/main/java`:

```java
package com.example.security;

import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("tenantAccess")
public class TenantAccess {

    public boolean matches(Authentication auth, String requestedTenantId) {
        return auth != null
                && auth.isAuthenticated()
                && auth.getPrincipal() instanceof TenantPrincipal principal
                && principal.tenantId().equals(requestedTenantId);
    }
}
```

The `instanceof` check is critical: not every authentication type carries a `TenantPrincipal`. With `@WithMockUser`, the principal is typically a default `UserDetails`; with a JWT Resource Server, the default principal is typically a `Jwt`. In those cases, the guard returns `false` instead of failing with a cast error.

A controller using the guard and checking the authority:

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
public class TenantDocumentController {

    @GetMapping("/{tenantId}/documents")
    @PreAuthorize("hasAuthority('document:read') "
            + "and @tenantAccess.matches(authentication, #tenantId)")
    public Map<String, String> documents(
            @PathVariable("tenantId") @P("tenantId") String tenantId,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            TenantPrincipal principal) {

        return Map.of("tenantId", tenantId, "userId", principal.userId());
    }
}
```

`@P("tenantId")` enables Spring Security to resolve `#tenantId` in SpEL even when the Java class is not compiled with `-parameters`. `@AuthenticationPrincipal` requires a principal of the expected type; `errorOnInvalidType = true` surfaces type mismatches clearly when the method is actually invoked. The rule checks both `document:read` **and** that the tenant matches the authenticated identity. If the application uses more complex domain rules, place them in a service or authorization component so they can be tested independently.

For the method above to be protected, the application needs method security enabled and a `SecurityFilterChain`. A minimal configuration can look like:

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

This configuration is tailored for the GET testing example. With default HTTP Basic, an unauthenticated request is handled by the authentication entry point and typically receives `401`; an authenticated request that fails `@PreAuthorize` receives `403`. The application's real login setup still needs to create a proper `TenantPrincipal` after authentication; simply declaring `httpBasic()` **does not automatically convert** a default Basic user into a domain principal.

### Testing the Endpoint with `MockMvc`

In a Spring Boot project, declare `spring-security-test` and the appropriate test libraries, for example in Gradle:

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The following tests assume the application already includes `TenantPrincipal`, `TenantAccess`, `TenantDocumentController`, `SecurityConfig`, and a `MockMvc` integrated with security filters:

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
class TenantDocumentHttpTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithTenantPrincipal(userId = "u-42", tenantId = "tenant-a",
            authorities = { "document:read" })
    void dungNguoiDungDungTenantDungQuyen() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/documents"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.userId").value("u-42"))
                .andExpect(jsonPath("$.tenantId").value("tenant-a"));
    }

    @Test
    @WithTenantPrincipal(tenantId = "tenant-a", authorities = {})
    void dungTenantNhungThieuQuyen() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/documents"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithTenantPrincipal(tenantId = "tenant-b",
            authorities = { "document:read" })
    void duQuyenNhungSaiTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/documents"))
                .andExpect(status().isForbidden());
    }

    @Test
    void khongXacThuc() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/documents"))
                .andExpect(status().isUnauthorized());
    }
}
```

Verification matrix:

| Principal | `document:read` permission | Tenant in URL | Expected with config above |
| --- | --- | --- | --- |
| `TenantPrincipal("u-42", "tenant-a")` | Yes | `tenant-a` | `200 OK` |
| `TenantPrincipal("u-42", "tenant-a")` | No | `tenant-a` | `403 Forbidden` |
| `TenantPrincipal("u-42", "tenant-b")` | Yes | `tenant-a` | `403 Forbidden` |
| Unauthenticated | None | `tenant-a` | `401 Unauthorized` with HTTP Basic |

You should also add a test case with `@WithMockUser(authorities = "document:read")` to confirm that the `TenantAccess` bean rejects a principal that is not a `TenantPrincipal` (`403`). This helps catch bugs where an application accidentally checks only the permission while bypassing the tenant boundary.

`@AutoConfigureMockMvc` in Spring Boot normally configures security filters for `MockMvc`. If you construct it manually via `MockMvcBuilders.webAppContextSetup(context)`, you need `.apply(springSecurity())` from Spring Security Test; otherwise, results may not reflect the security filter chain. The tests above do not send real HTTP traffic over a network port; they execute simulated requests within the Spring Test context.

## 7. Reading the Principal Safely Across Application Layers

In an MVC controller, `@AuthenticationPrincipal TenantPrincipal principal` is concise. In a service or lower-level code, you can read it as follows:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

if (authentication == null
        || !(authentication.getPrincipal() instanceof TenantPrincipal principal)) {
    throw new IllegalStateException("No valid TenantPrincipal present");
}

String userId = principal.userId();
String tenantId = principal.tenantId();
```

The `instanceof` check guards against cases where authentication is missing or the principal has another type. However, if this code is production authorization logic, handle exceptions in a way that matches your security policy and application architecture; `IllegalStateException` above only illustrates retrieving the data, not a convention for returning HTTP `401/403`.

| Access method | When to use | Notes |
| --- | --- | --- |
| `@AuthenticationPrincipal TenantPrincipal` | Servlet controller | Can return `null` on type mismatch unless `errorOnInvalidType` is enabled |
| `Authentication` passed into method | Need both identity attributes and authorities | Allows inspecting `getPrincipal()` and `getAuthorities()` directly |
| `SecurityContextHolder` | Synchronous Servlet code needing current context | Context is usually thread-bound and requires special handling for async execution |
| `ReactiveSecurityContextHolder` | Reactive/WebFlux flows | SecurityContext follows Reactor Context; do not assume the same thread |

Avoid passing `TenantPrincipal` deep through every layer just to read `tenantId`. Larger applications can define a `CurrentUser`/`CurrentTenant` abstraction at the boundary so policies stay clear, easy to mock, and less tightly coupled to Spring Security in the domain layer.

## 8. Testing Principals in Reactive/WebFlux Applications

In WebFlux, authentication propagates via the **Reactor Context**, rather than relying on ThreadLocal like typical `SecurityContextHolder` usage in Servlet. To simulate an authenticated request, `spring-security-test` provides the `mockAuthentication(...)` mutator for `WebTestClient`:

```java
import java.util.List;

import org.springframework.security.core.Authentication;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockAuthentication;

Authentication authentication =
        UsernamePasswordAuthenticationToken.authenticated(
                new TenantPrincipal("u-42", "tenant-a"),
                null,
                List.of(new SimpleGrantedAuthority("document:read")));

webTestClient.mutateWith(mockAuthentication(authentication))
        .get().uri("/api/tenants/tenant-a/documents")
        .exchange()
        .expectStatus().isOk();
```

This example assumes there is a **corresponding WebFlux endpoint** and `WebTestClient` is configured with Spring Security. For a client built from an application context, apply `SecurityMockServerConfigurers.springSecurity()` while building the client. You must also verify scenarios where `tenant-b` accesses `tenant-a`'s URL and returns `403`, as well as missing authority returning `403`; in a Reactive application, policies use `@EnableReactiveMethodSecurity` or the appropriate reactive authorization mechanism.

If testing **reactive method security** with the `@WithSecurityContext` annotation, integrate Spring Security Test's `ReactorContextTestExecutionListener` to populate the identity in the Reactor Context. Do not assume a single `SecurityContextHolder.setContext(...)` call on the test thread suffices for the entire reactive pipeline.

## 9. Custom Principals in JWT/OAuth2/OIDC Scenarios

Not every authentication mechanism produces the same principal type:

| Mechanism | Typical principal | Suitable testing approach |
| --- | --- | --- |
| Username/password via `UserDetailsService` | Application's or Spring Security's `UserDetails` | `@WithUserDetails` if loading a real test user, or custom factory if domain fields are needed |
| Custom `AuthenticationProvider` | Whatever principal type the provider creates | `@WithSecurityContext` or `authentication()` with the matching type |
| Default JWT Resource Server | `Jwt` inside `JwtAuthenticationToken` | `MockMvc` `jwt()` or WebFlux `mockJwt()` to test claims and authorities |
| OAuth2 login | `OAuth2User` | `oauth2Login()` / `mockOAuth2Login()` |
| OIDC login | `OidcUser` | `oidcLogin()` / `mockOidcLogin()` |

For example, if production policy reads `tenant_id` from a **verified JWT**, a test using `@WithTenantPrincipal` might not exercise the actual claim path. In that situation, use `jwt()`/`mockJwt()` with the `tenant_id` claim and appropriate scopes, then test the logic that converts claims into authorities/tenant. Conversely, if your application's authentication converter intentionally returns `TenantPrincipal` as the principal, test that converter and then you can use a custom factory to isolate authorization rules.

JWT/OAuth2/OIDC test helpers typically **simulate** an already-valid user/token. They are useful for testing controllers, security rules, and identity mapping; they do not by themselves verify JWT signatures, issuer, audience, token expiration, or the full login flow. Those require separate decoder, validator, filter, or integration tests.

## 10. Common Errors and How to Handle Them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Casting `authentication.getPrincipal()` fails | Actual authentication holds `UserDetails`, `Jwt`, or an anonymous string | Assert the type; use `instanceof`, proper type mapping, or the right test helper |
| `@AuthenticationPrincipal` receives `null` | Principal type mismatch; unauthenticated | Inspect filters, actual type, and consider `errorOnInvalidType = true` |
| Has permission but wrong-tenant request still returns `200` | Policy only checks `hasAuthority` | Add a check comparing the principal's tenant against the resource tenant |
| Wrong tenant returns `500` | Policy casts principal or invokes a nonexistent accessor | Guard with type and null checks before reading properties |
| `@WithTenantPrincipal` does not work | Missing Spring Test listener or annotation lacks runtime retention | Check `@WithSecurityContext`, `@Retention(RUNTIME)`, and Spring Test integration |
| `MockMvc` test does not execute filters | `MockMvc` built without attaching Spring Security | Use `@AutoConfigureMockMvc` or `.apply(springSecurity())` |
| `@PreAuthorize` has no effect | Method security not enabled | Check `@EnableMethodSecurity` / `@EnableReactiveMethodSecurity` |
| Real HTTP request to server lacks annotation principal | Annotations only set up test context and are not sent over the network | Send real credentials/tokens in the HTTP request; test server-side authentication |
| WebFlux loses context after async operators | Using ThreadLocal instead of Reactor Context | Use reactive security context and `WebTestClient.mutateWith(...)` |
| Mock JWT test passes but production reports invalid token | Mocking skipped token verification | Test decoder/validator, issuer, audience, and signature separately |

A particular risk in multi-tenant systems is **IDOR / cross-tenant access**: being able to read or modify another tenant's resources simply by changing an ID in the URL. Checking `hasRole('USER')` or `isAuthenticated()` is not enough to prevent this. Check ownership/data scope at the access boundary; when querying the database, scope queries by the verified tenant to reduce the risk of data exposure.

## 11. Practice Exercise: Varying Tenant and Permissions

Extend the example with a `POST /api/tenants/{tenantId}/documents` endpoint and the `document:write` authority. Try writing these cases:

1. Principal `u-42`, tenant `tenant-a`, with `document:write` → document creation succeeds when the request is valid.
2. Same tenant but only `document:read` → `403` due to missing write permission.
3. Has `document:write` but principal carries tenant `tenant-b` → `403` when writing to `tenant-a`.
4. Unauthenticated user → rejected according to the application's authentication entry point.
5. Servlet POST test with permission but missing CSRF token when CSRF is enabled → `403` due to CSRF protection; add `.with(csrf())` to isolate the authorization check.
6. If a user belongs to two tenants, clearly define the **active tenant switching** mechanism and test the case where the requested tenant is not in their verified list.

In `MockMvc`, you can add `.with(csrf())` from `SecurityMockMvcRequestPostProcessors` for state-changing requests. In WebFlux, use `mockAuthentication` for per-request identity and the corresponding CSRF utilities when CSRF protection is enabled.

### Self-Assessment Questions

- Why can `tenantId` in the URL not be used as the sole source to determine the principal's tenant?
- Where does `authentication.getName()` come from when the principal is a record implementing `java.security.Principal`?
- Why are both `document:read` and a tenant check needed in the same policy?
- How does `@WithMockUser` differ from `@WithTenantPrincipal` when a controller uses `@AuthenticationPrincipal TenantPrincipal`?
- Why is a mock principal in `@WithSecurityContext` not sufficient to verify JWT signatures or authentication through a real HTTP server?
- When moving from Servlet to Reactive, how must you change the way security context is retrieved and propagated?

## References

- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Testing MockMvc Requests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive Web Security Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Testing OAuth 2.0 in Servlet Applications](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)

A well-designed domain principal represents a verified identity using the fields the application requires, such as `userId` and `tenantId`, while letting `Authentication` hold the authorities. When testing with `@WithSecurityContext`, `MockMvc`, and `WebTestClient`, always pair **allowed** cases with **insufficient-permission, wrong-tenant, and unauthenticated** cases. Those denial tests are what confirm the application does not inadvertently turn a client-supplied ID into data access permission.
