# Creating the Exact `Authentication` Type Expected by the Application

## 1. Why Can a Test Fail Even When the User Is Logged In?

In Spring Security, `Authentication` is not merely an `authenticated = true` flag. It is a **typed object** carrying a principal, credentials (if any), authorities, and sometimes a token, claims, client details, or session state. Your application may depend on that object's exact type when making authorization decisions.

For example, an endpoint may require a `JwtAuthenticationToken` to read the `tenant_id` claim. If a test only puts `@WithMockUser(username = "alice", authorities = "SCOPE_invoice.read")`, the mocked user has the right authority, yet the created `Authentication` is a `UsernamePasswordAuthenticationToken`; its principal is typically `User`, not `Jwt`. The outcome can be a `403`, a `ClassCastException`, or `null` data when the controller expects a JWT-typed principal.

The same issue occurs when an application uses a domain type like `TenantAuthentication`, while a test passes a `TenantPrincipal` inside a different token type. **Having the right principal does not guarantee having the right `Authentication`.** The type, state, and data that the application actually reads must match.

Within the **SPRING_SECURITY_TESTING** module, the goal is to verify authentication, authorization, and HTTP protections using `spring-security-test` on Servlet and Reactive stacks: `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, along with simulated JWT/OAuth2/OIDC forms. This lesson focuses on selecting and constructing **the exact `Authentication` type for a test case**, then observing both allowed and denied requests.

After this lesson, you will be able to:

1. Inspect production code to determine which `Authentication` type a policy, controller, or service expects.
2. Construct a custom `Authentication` with the right principal and authorities, and inject it into tests via `@WithSecurityContext`.
3. Distinguish `UsernamePasswordAuthenticationToken`, `JwtAuthenticationToken`, `OAuth2AuthenticationToken`, and the `OidcUser` principal.
4. Use `authentication()`/`jwt()` for `MockMvc` and `mockAuthentication()`/`mockJwt()` for `WebTestClient` at the proper request scope.
5. Verify `200`, `401`, and `403` across cases with valid permissions, missing permissions, wrong tenant, and wrong authentication type.

## 2. Identifying the Exact Authentication Contract Before Writing Tests

Each `SecurityContext` holds an `Authentication`; each authentication has at least a principal, authorities, and an `isAuthenticated()` status:

```mermaid
flowchart TD
    A[SecurityContext] --> B[Concrete Authentication]
    B --> C[Token type]
    B --> D[Principal]
    B --> E[Authorities]
    C --> F[UsernamePasswordAuthenticationToken]
    C --> G[JwtAuthenticationToken]
    C --> H[OAuth2AuthenticationToken]
    C --> I[Application's TenantAuthentication]
    D --> J[User, Jwt, OidcUser, TenantIdentity...]
    E --> K[ROLE_USER, SCOPE_invoice.read, invoice:read...]
```

| What application code needs | Authentication type expected in test | Typical principal | Suitable test tool |
| --- | --- | --- | --- |
| `Authentication` with `ROLE_USER`, no subtype dependency | `UsernamePasswordAuthenticationToken` suffices | `User`/`UserDetails` | `@WithMockUser`, `user()` |
| `UserDetails` from an application source | Usually `UsernamePasswordAuthenticationToken` | Custom `UserDetails` | `@WithUserDetails` |
| `TenantAuthentication` or a custom domain token | **The exact** subtype used by the application | `TenantIdentity` or domain principal | `@WithSecurityContext` + factory, `authentication()` |
| `JwtAuthenticationToken` or `@AuthenticationPrincipal Jwt` | `JwtAuthenticationToken` | `Jwt` containing claims | `jwt()`/`mockJwt()`, custom factory if needed |
| OAuth2 login with `OAuth2User` | `OAuth2AuthenticationToken` | `OAuth2User` | `oauth2Login()`/`mockOAuth2Login()` |
| OIDC login with `OidcUser` | Usually `OAuth2AuthenticationToken` | `OidcUser` | `oidcLogin()`/`mockOidcLogin()` |

**Distinguish three questions when designing a test case:**

- *Type*: Does `authentication instanceof JwtAuthenticationToken` or `TenantAuthentication` hold?
- *Identity and permissions*: Do `getPrincipal()`, `getName()`, and `getAuthorities()` contain the data production code requires?
- *Authentication flow*: Does the test aim to simulate an already-verified identity or to test whether an actual password/token gets verified?

`spring-security-test` primarily helps establish an **authenticated** context to exercise authorization and request handling. Tests using simulated tokens do not by themselves prove JWT signatures, issuer, audience, expiration, or the OIDC flow with an identity provider. If you need to verify those, write dedicated decoder/validator/filter tests or integration tests over the real authentication protocol.

## 3. Core Example: An Application Requiring `TenantAuthentication`

Suppose a multi-tenant invoicing system exposes `GET /api/tenants/{tenantId}/invoices`. To be allowed to read, the caller must:

1. Be logged in with a `TenantAuthentication` created by the application's authentication mechanism.
2. Have the `invoice:read` authority.
3. Have a principal `tenantId` matching the tenant requested in the path.

Let's build a complete Servlet example around this idea. Production classes go under `src/main/java/com/example/security`, and annotations/factories/tests go under `src/test/java/com/example/security`. The example uses Java 17+ and Spring Security with method security.

### 3.1. Principal Carrying Only Domain Identity

File `TenantIdentity.java`:

```java
package com.example.security;

import java.security.Principal;

public record TenantIdentity(String userId, String tenantId)
        implements Principal {

    public TenantIdentity {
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

`userId` is the user identifier; `tenantId` is the verified domain scope. Implementing `Principal` allows `Authentication#getName()` to return `userId`. Do not store passwords, refresh tokens, or full JPA entities in the principal.

### 3.2. Defining the Application's `Authentication` Subtype

File `TenantAuthentication.java`:

```java
package com.example.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;

public final class TenantAuthentication extends AbstractAuthenticationToken {

    private final TenantIdentity principal;

    // Only call this constructor after identity/permissions have been verified,
    // or inside a test factory intentionally mocking a logged-in user.
    public TenantAuthentication(
            TenantIdentity principal,
            Collection<? extends GrantedAuthority> authorities) {
        super(authorities);
        this.principal = Objects.requireNonNull(principal);
        super.setAuthenticated(true);
    }

    @Override
    public TenantIdentity getPrincipal() {
        return principal;
    }

    @Override
    public Object getCredentials() {
        return null;
    }
}
```

`TenantAuthentication` is a **concrete object type**. It extends `AbstractAuthenticationToken`, stores authorities via the superclass, returns `TenantIdentity` from `getPrincipal()`, and retains no credentials in the authenticated token. `super.setAuthenticated(true)` represents a completed authentication result. In production, only a trusted authentication layer—after verifying identity and permissions—should issue an instance in this state; this constructor is also used for simulated tests.

An important distinction:

```java
TenantIdentity principal = new TenantIdentity("u-42", "tenant-a");

// A. Correct principal, but Authentication is a DIFFERENT type:
Authentication ordinary = UsernamePasswordAuthenticationToken.authenticated(
        principal, null, List.of(new SimpleGrantedAuthority("invoice:read")));

// B. Same principal, but Authentication is the application's exact subtype:
Authentication domain = new TenantAuthentication(
        principal, List.of(new SimpleGrantedAuthority("invoice:read")));

assert ordinary instanceof UsernamePasswordAuthenticationToken;
assert !(ordinary instanceof TenantAuthentication);
assert domain instanceof TenantAuthentication;
```

This illustrative snippet requires importing `java.util.List`, `Authentication`, `UsernamePasswordAuthenticationToken`, and `SimpleGrantedAuthority`. Both A and B can be marked authenticated and carry the same authority, yet `instanceof TenantAuthentication` is only true for B. Hence comparing `getPrincipal()` or the authority list alone is insufficient when production code depends on the subtype.

### 3.3. Authorization Rule Checking Both Subtype and Tenant

File `TenantInvoicePolicy.java`:

```java
package com.example.security;

import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("tenantInvoicePolicy")
public final class TenantInvoicePolicy {

    public boolean belongsToTenant(
            Authentication authentication, String requestedTenantId) {
        return authentication instanceof TenantAuthentication token
                && token.isAuthenticated()
                && token.getPrincipal().tenantId().equals(requestedTenantId);
    }
}
```

Using `instanceof` with a pattern variable returns `false` when a test supplies `UsernamePasswordAuthenticationToken`, `JwtAuthenticationToken`, or an anonymous authentication instead of throwing a `ClassCastException`. The code checks `tenantId` from the verified identity rather than trusting a client-declared header or URL.

File `TenantInvoiceController.java`:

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
public final class TenantInvoiceController {

    @GetMapping("/{tenantId}/invoices")
    @PreAuthorize("hasAuthority('invoice:read') and "
            + "@tenantInvoicePolicy.belongsToTenant(authentication, #tenantId)")
    public Map<String, String> readInvoices(
            @PathVariable("tenantId") @P("tenantId") String tenantId,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            TenantIdentity identity) {
        return Map.of("tenantId", tenantId, "userId", identity.userId());
    }
}
```

`@P("tenantId")` lets Spring Security bind the method parameter to the `#tenantId` SpEL variable even when the compiler does not retain parameter names. `@AuthenticationPrincipal` retrieves the principal from the **current authentication**, while `@PreAuthorize` ensures it comes from a `TenantAuthentication` with the right authority and tenant before running the method body. Annotations alone do not activate method security; `@EnableMethodSecurity` is required.

An illustrative configuration for testing GET requests with an HTTP Basic entry point is:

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
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

This configuration uses HTTP Basic so unauthenticated requests are blocked, allowing the examples below to expect `401` for anonymous requests and `403` for authenticated requests lacking permission. **Default HTTP Basic does not automatically create `TenantAuthentication`**: real production code needs a custom `AuthenticationProvider` or converter to issue the right subtype after verifying credentials. The tests here intentionally supply a simulated token to verify authorization logic without going through that login flow.

## 4. Creating the Exact `TenantAuthentication` with `@WithSecurityContext`

When multiple tests need this authentication type, define an annotation describing the identity and a factory returning a `SecurityContext`. This lives under `src/test/java`.

### 4.1. Scenario Annotation

File `WithTenantAuthentication.java`:

```java
package com.example.security;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithTenantAuthenticationFactory.class)
public @interface WithTenantAuthentication {

    String userId() default "u-42";

    String tenantId() default "tenant-a";

    String[] permissions() default { "invoice:read" };
}
```

`@Retention(RUNTIME)` allows the listener to read the annotation at runtime. `@WithSecurityContext(factory = ...)` specifies what constructs the context. The `userId`, `tenantId`, and `permissions` attributes create a concise scenario language like `@WithTenantAuthentication(tenantId = "tenant-b")`.

### 4.2. Factory Building the **Exact Subtype** Token

File `WithTenantAuthenticationFactory.java`:

```java
package com.example.security;

import java.util.Arrays;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithTenantAuthenticationFactory
        implements WithSecurityContextFactory<WithTenantAuthentication> {

    @Override
    public SecurityContext createSecurityContext(
            WithTenantAuthentication marker) {

        TenantIdentity identity =
                new TenantIdentity(marker.userId(), marker.tenantId());

        var authorities = Arrays.stream(marker.permissions())
                .map(SimpleGrantedAuthority::new)
                .toList();

        TenantAuthentication authentication =
                new TenantAuthentication(identity, authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

The factory must return a **new context** on each invocation, with `TenantAuthentication` as the authentication. Do not call `SecurityContextHolder.setContext()` inside the factory: Spring Security Test's `WithSecurityContextTestExecutionListener` handles setting up and clearing the context across the test lifecycle. The marker values are simulated data and only carry meaning in tests.

Why is this better than using `@WithMockUser` and forcing the principal to `TenantIdentity`? Because `@WithMockUser` creates its default authentication type; changing only the principal while forgetting the subtype can still cause a guard or service to treat the caller as the wrong type. The factory above ensures the trio **token subtype — principal subtype — authorities** aligns with the same scenario.

## 5. Verifying with `MockMvc`: Allowed, Insufficient Permission, Wrong Tenant, and Wrong Type

With Spring Boot, add the Spring Security testing library and test starter in Gradle:

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The following test assumes the classes defined in sections 3 and 4 exist in the application; `@SpringBootTest` loads the configuration and `@AutoConfigureMockMvc` integrates security filters:

```java
package com.example.security;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class TenantInvoiceSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithTenantAuthentication(
            userId = "u-42", tenantId = "tenant-a",
            permissions = { "invoice:read" })
    void dungSubtypeDungQuyenDungTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.userId").value("u-42"))
                .andExpect(jsonPath("$.tenantId").value("tenant-a"));
    }

    @Test
    @WithTenantAuthentication(permissions = {})
    void dungSubtypeNhungThieuQuyen() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithTenantAuthentication(tenantId = "tenant-b")
    void duQuyenNhungSaiTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "invoice:read")
    void duQuyenNhungSaiSubtype() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isForbidden());
    }

    @Test
    void chuaDangNhap() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices"))
                .andExpect(status().isUnauthorized());
    }
}
```

A notable point in `duQuyenNhungSaiSubtype()`: `@WithMockUser` has the exact `invoice:read` authority string, yet `authentication instanceof TenantAuthentication` evaluates to `false`. Thanks to this case, we verify that the application actually enforces the **authentication type contract**, rather than only checking authority strings.

| Subject provided in test | Authority | Tenant in token | Result with example config |
| --- | --- | --- | --- |
| `TenantAuthentication` | `invoice:read` | `tenant-a` | `200 OK` |
| `TenantAuthentication` | None | `tenant-a` | `403 Forbidden` |
| `TenantAuthentication` | `invoice:read` | `tenant-b` | `403 Forbidden` |
| `UsernamePasswordAuthenticationToken` from `@WithMockUser` | `invoice:read` | No `TenantIdentity` | `403 Forbidden` |
| Anonymous | None | None | `401 Unauthorized` with HTTP Basic entry point |

These are expected status codes **under the illustrative configuration**. An application using form login, a bearer entry point, or a custom handler may respond differently for unauthenticated cases. If a test returns `200` despite missing permissions, check `@EnableMethodSecurity` and whether security filters are attached to `MockMvc` before doubting the factory.

### Asserting the Subtype Directly in a Test

To separate context-building errors from HTTP configuration errors, you can write a small test using Spring Test:

```java
@Test
@WithTenantAuthentication(userId = "u-42", tenantId = "tenant-a")
void contextCoDungAuthentication() {
    Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication).isInstanceOf(TenantAuthentication.class);
    assertThat(authentication.isAuthenticated()).isTrue();
    assertThat(authentication.getName()).isEqualTo("u-42");
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactly("invoice:read");

    TenantAuthentication typed = (TenantAuthentication) authentication;
    assertThat(typed.getPrincipal().tenantId()).isEqualTo("tenant-a");
}
```

This snippet is an additional method inside a test class already running under Spring Test; it requires static importing `org.assertj.core.api.Assertions.assertThat` and importing `Authentication`, `GrantedAuthority`, and `SecurityContextHolder`. If this check PASSES while HTTP returns `403`, look for the cause in the policy, filters, method security, or the tested path.

### When Only One Request Needs a Special Authentication

If a single test needs to send two requests with two different identities, use `SecurityMockMvcRequestPostProcessors.authentication(...)` per request. Suppose `mvc` is a `MockMvc` wired with Spring Security:

```java
TenantAuthentication token = new TenantAuthentication(
        new TenantIdentity("u-88", "tenant-a"),
        List.of(new SimpleGrantedAuthority("invoice:read")));

mvc.perform(get("/api/tenants/tenant-a/invoices")
        .with(authentication(token)))
    .andExpect(status().isOk());
```

This snippet uses static import `SecurityMockMvcRequestPostProcessors.authentication`, along with imports for `List`, `SimpleGrantedAuthority`, `get`, and `status`. `authentication(token)` customizes the context for the current request, whereas `@WithTenantAuthentication` on a method or class is prepared by the listener for the test lifecycle. The two approaches serve two different scopes.

If you build `MockMvc` manually using `MockMvcBuilders.webAppContextSetup(context)`, include `.apply(springSecurity())` to integrate the Spring Security filter chain and request post-processors. Do not infer from a passing `MockMvc` test that an HTTP request sent to a real running server will also receive the context: annotations and `MockMvc` post-processors do not send credentials over the network.

## 6. Switching to JWT: You Must Create `JwtAuthenticationToken`

A Resource Server may rely on `JwtAuthenticationToken`, where `getToken()` returns a `Jwt` containing claims; the token's principal is typically also the `Jwt`. If the code under test runs:

```java
if (authentication instanceof JwtAuthenticationToken jwtAuth) {
    String tenantId = jwtAuth.getToken().getClaimAsString("tenant_id");
    String subject = jwtAuth.getToken().getSubject();
}
```

then supplying `TenantAuthentication` from the previous example will **not match the subtype**. The test also needs to put the `tenant_id` claim inside the `Jwt` and supply authorities matching the policy (`SCOPE_invoice.read` when using the `invoice.read` scope with the Resource Server's default converter).

### 6.1. With `MockMvc`, Prefer the `jwt()` Helper per Request

Suppose `/api/jwt-invoices/tenant-a` is protected using `JwtAuthenticationToken`, the `tenant_id` claim, and the `SCOPE_invoice.read` authority. You can configure it like this:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

mvc.perform(get("/api/jwt-invoices/tenant-a")
        .with(jwt()
                .jwt(builder -> builder
                        .subject("u-42")
                        .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority("SCOPE_invoice.read"))))
    .andExpect(status().isOk());
```

This example targets the **corresponding JWT endpoint**, not the `TenantInvoiceController` from section 3: the controller in section 3 explicitly requires `TenantAuthentication` and will reject `JwtAuthenticationToken` even if the JWT has valid claims and authorities. Imports/test setup must include `SimpleGrantedAuthority`, `get`, `status`, and security filters.

An easy point to miss is the mapping between scopes and authorities. In a default Resource Server, the `invoice.read` scope typically maps to the `SCOPE_invoice.read` authority; `hasAuthority('invoice:read')` will not automatically match `SCOPE_invoice.read`. When specifying authorities directly in test helpers, reflect your application's actual converter and policy.

### 6.2. For Annotation-Based Tests, Build a Factory Producing the Exact JWT Subtype

If many tests need a JWT with a fixed claim structure, a custom `@WithSecurityContext` can also create a `JwtAuthenticationToken`. Place these two types under `src/test/java`:

```java
package com.example.security;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ ElementType.METHOD, ElementType.TYPE })
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithJwtTenantFactory.class)
public @interface WithJwtTenant {

    String subject() default "u-42";

    String tenantId() default "tenant-a";

    String[] authorities() default { "SCOPE_invoice.read" };
}
```

File `WithJwtTenantFactory.java`:

```java
package com.example.security;

import java.time.Instant;
import java.util.Arrays;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithJwtTenantFactory
        implements WithSecurityContextFactory<WithJwtTenant> {

    @Override
    public SecurityContext createSecurityContext(WithJwtTenant marker) {
        Instant now = Instant.now();
        Jwt jwt = Jwt.withTokenValue("jwt-for-test-only")
                .header("alg", "none")
                .subject(marker.subject())
                .claim("tenant_id", marker.tenantId())
                .issuedAt(now)
                .expiresAt(now.plusSeconds(600))
                .build();

        var authorities = Arrays.stream(marker.authorities())
                .map(SimpleGrantedAuthority::new)
                .toList();

        JwtAuthenticationToken authentication =
                new JwtAuthenticationToken(jwt, authorities, marker.subject());

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

`Jwt` here is merely a **mocked data object in tests**. The `alg: none` header and dummy token string are not a production access token usable over the network; the factory does not invoke `JwtDecoder`. What is verified is that the application accepts `JwtAuthenticationToken`, reads `sub`/`tenant_id`, receives authorities, and enforces authorization. If starting the Resource Server context requires a `JwtDecoder` bean, the Spring test configuration still needs an appropriate decoder configuration/bean, even when mocked requests do not decode tokens.

### 6.3. When Do You Need to Test the Real Decoder?

A test suite using `jwt()` or `@WithJwtTenant` can PASS even when production has misconfigured the issuer, audience, or public key. Those belong to the **token verification process**. To verify them, send valid and invalid bearer tokens through the resource-server authentication layer and let the decoder/validator process them, rather than pre-injecting a `JwtAuthenticationToken` into the context.

## 7. OAuth2 Login and OIDC: Different Authentication Types and Principal Types

JWT Resource Server and OAuth2/OIDC login are often conflated because both involve tokens or claims, yet the authentication and principal types can differ:

| Case | Common `Authentication` | `getPrincipal()` | Usage in `MockMvc` |
| --- | --- | --- | --- |
| OAuth2 login | `OAuth2AuthenticationToken` | `OAuth2User` | `.with(oauth2Login())` |
| OIDC login | `OAuth2AuthenticationToken` | `OidcUser` | `.with(oidcLogin())` |
| JWT Resource Server | `JwtAuthenticationToken` | `Jwt` | `.with(jwt())` |
| App maps OAuth2/OIDC to a domain token | Subtype defined by the app | Domain principal by design | `authentication(...)` or custom factory |

If a controller injects `@AuthenticationPrincipal OidcUser user`, supplying `@WithMockUser` alone falls short. `@WithMockUser` does not create an `OidcUser` and lacks an OpenID Connect ID token. A test request with OIDC login can be written as:

```java
mvc.perform(get("/profile")
        .with(oidcLogin()
                .idToken(token -> token
                        .subject("u-42")
                        .claim("tenant_id", "tenant-a"))))
    .andExpect(status().isOk());
```

This snippet assumes `/profile` is an OIDC endpoint and statically imports `SecurityMockMvcRequestPostProcessors.oidcLogin`; if the endpoint checks authorities, configure the matching authorities on the helper. `oidcLogin()` supplies an `OidcUser` principal while the authentication is typically still an `OAuth2AuthenticationToken`. Do not assume that having an `OidcUser` means the authentication is a `JwtAuthenticationToken`: an ID token in an OIDC login session and a bearer token in a Resource Server serve different flows.

Similarly, `oauth2Login()` produces an `OAuth2User`; testing a controller that expects a JWT with `oauth2Login()` easily causes a subtype mismatch. If production custom-maps an OIDC user into a domain `Authentication`, take the actual output type of that authentication converter/provider as the contract for your tests.

## 8. Reactive/WebFlux: Create the Right Token and Put It in the Right Place

In Servlet applications, `SecurityContextHolder` typically stores the context per thread. With WebFlux, Spring Security uses the **Reactor Context**, because execution may hop across threads. Constructing a `TenantAuthentication` correctly while only calling `SecurityContextHolder.setContext(...)` on the test thread does not guarantee a reactive endpoint will receive it.

For `WebTestClient`, use `mockAuthentication(...)` per request:

```java
import java.util.List;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockAuthentication;

Authentication token = new TenantAuthentication(
        new TenantIdentity("u-42", "tenant-a"),
        List.of(new SimpleGrantedAuthority("invoice:read")));

webTestClient.mutateWith(mockAuthentication(token))
        .get().uri("/api/reactive/tenants/tenant-a/invoices")
        .exchange()
        .expectStatus().isOk();
```

This example assumes a **separate Reactive application** with route `/api/reactive/tenants/tenant-a/invoices` and a policy checking `TenantAuthentication`; it does not run directly against the MVC controller in section 3. If creating `WebTestClient` from an application context, apply `SecurityMockServerConfigurers.springSecurity()` when building the client. `@EnableReactiveMethodSecurity` is needed if policies use method security on reactive services.

When a Reactive application expects a JWT, switch to `mockJwt()` instead of `mockAuthentication()` with `TenantAuthentication`:

```java
webTestClient.mutateWith(mockJwt()
        .jwt(builder -> builder
                .subject("u-42")
                .claim("tenant_id", "tenant-a"))
        .authorities(new SimpleGrantedAuthority("SCOPE_invoice.read")))
        .get().uri("/api/reactive/jwt-invoices/tenant-a")
        .exchange()
        .expectStatus().isOk();
```

This snippet uses static import `SecurityMockServerConfigurers.mockJwt` and assumes a matching JWT endpoint. WebFlux also provides `mockOAuth2Login()` and `mockOidcLogin()`. For **reactive method security** tests using `@WithSecurityContext`, Spring Security Test's `ReactorContextTestExecutionListener` must be integrated so the identity appears in the Reactor Context; do not rely solely on a ThreadLocal `SecurityContextHolder`.

## 9. Lifecycle and Commonly Misunderstood Limitations

`WithSecurityContextTestExecutionListener` reads the annotation and calls the factory to obtain a `SecurityContext` before the test. By default, the listener prepares the context before `@BeforeEach` (`TestExecutionEvent.TEST_METHOD`). You can change the timing with `setupBefore = TestExecutionEvent.TEST_EXECUTION`, in which case the context is prepared after `@BeforeEach` and before the test body. If setup code needs to read the principal, choose the timing accordingly.

The factory should **create a fresh** context/token per test, avoid mutable singletons, and avoid setting `SecurityContextHolder` directly. The listener cleans up state after the test; manually setting the context in another helper without clearing it can leak users between tests. When customizing `@TestExecutionListeners`, take care not to drop Spring Security Test's listeners accidentally.

Some common limitations:

- `@WithSecurityContext` mainly affects the context during Spring Test execution; it does not automatically add an `Authorization` header to HTTP requests sent to a server over a real port (`RANDOM_PORT`).
- `MockMvc` needs the security filter chain attached, such as via Spring Boot's `@AutoConfigureMockMvc` or `.apply(springSecurity())` with a manual builder.
- An already-authenticated request can still receive `403` due to missing authorities, wrong tenant, wrong subtype, or other rules.
- For `POST`, `PUT`, and `DELETE` in Servlet when CSRF protection is enabled, a request with valid authentication can still return `403` if the CSRF token is missing. Use `.with(csrf())` to test authorization in isolation.
- A custom `Authentication` in tests does not prove that production's `AuthenticationProvider` actually issues that same subtype; test the production mapping/authentication flow separately if required.

## 10. Fastest-Order Error Diagnosis

| Symptom | First hypothesis | How to verify |
| --- | --- | --- |
| `ClassCastException` when casting `Authentication` | Mock token differs from the subtype production expects | Assert `authentication.getClass()`; update the factory/helper |
| `@AuthenticationPrincipal` returns `null` | Principal has the wrong type even though the token has permissions | Assert `getPrincipal().getClass()`; use the right JWT/OIDC/custom helper |
| Has authority yet still returns `403` | Wrong subtype, tenant, method security, or another policy | Check `instanceof`, tenant claim, authority list, and authorization expression |
| Wrong subtype yet returns `200` | Policy checks only authority and ignores token contract | Add a wrong-subtype test case and an `instanceof` guard if required by domain rules |
| Mock JWT has `scope` but `hasAuthority` fails to match | `SCOPE_` prefix or a converter with a different convention | Assert authorities after conversion; use exact values in `jwt()` |
| OIDC controller cannot read claims | Using `@WithMockUser` or `jwt()` instead of `OidcUser` | Use `oidcLogin()`/`mockOidcLogin()` or the matching custom converter |
| Direct service test PASSES but `MockMvc` bypasses security | Missing security filters or method security config | Check `springSecurity()`, `SecurityFilterChain`, `@EnableMethodSecurity` |
| Request to real server returns `401` despite `@WithSecurityContext` | Mock context does not travel over the network | Send a bearer token/session/cookie as the server expects |
| WebFlux loses identity across operators | Relying on ThreadLocal | Use Reactor Context or `WebTestClient.mutateWith(...)` |
| Mock JWT PASSES while real tokens are rejected | Helper does not verify signature/issuer/audience | Test decoder/validator and authentication flow separately |

A helpful check is to observe **all four pieces of information** in a Spring Test: `authentication.getClass()`, `authentication.getPrincipal().getClass()`, `authentication.getAuthorities()`, and domain data (such as `tenantId` or JWT claims). In real environments, avoid logging raw credentials, access tokens, or sensitive data while diagnosing issues.

## 11. Practice Exercise

Add a `POST /api/tenants/{tenantId}/invoices` endpoint requiring `invoice:write` and `TenantAuthentication`. Write these test cases:

1. `TenantAuthentication` with `invoice:write`, matching tenant, and CSRF token (for Servlet) → invoice creation allowed.
2. Same tenant but only `invoice:read` → `403`.
3. Has `invoice:write` but a different tenant → `403`.
4. `@WithMockUser(authorities = "invoice:write")` → `403` due to wrong subtype.
5. Unauthenticated → responds according to the configured entry point (e.g. `401` with HTTP Basic).
6. Write an additional **separate JWT endpoint** requiring `SCOPE_invoice.write` and claim `tenant_id`; use `jwt()`/`mockJwt()` and prove changing `tenant_id` causes the test to be denied.

To reinforce understanding, answer:

- Why can two objects with the same principal and authorities but different `Authentication` classes produce different authorization outcomes?
- When is `@WithMockUser` enough, and when is `@WithSecurityContext` needed?
- What type does `JwtAuthenticationToken#getPrincipal()` usually hold, and how does it differ from an OIDC login principal?
- Why cannot `.with(jwt())` and `.with(oidcLogin())` be used interchangeably for the same endpoint?
- What does a test returning `403` prove, and why do you also need a corresponding `200` case?
- With a real HTTP server and WebFlux, how must you change the way identity is passed compared to a Servlet test using `SecurityContextHolder`?

## References

- [Spring Security — Testing Method Security (`@WithSecurityContext`)](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)
- [Spring Security — MockMvc Request Post Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html)
- [Spring Security — Testing OAuth 2.0 (Servlet)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — `Authentication` Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)

When designing Spring Security tests, start from the **authentication contract that the application consumes**. A proper `SecurityContext` must hold a token of the right subtype, a principal of the right type, and the right permissions/scope data. Then use `200`, `401`, and `403` test cases to prove the system allows the right subject and rejects missing permissions, wrong tenants, and wrong authentication types.
