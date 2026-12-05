# `authentication()` with a Specific `Authentication`

In Spring Security testing, sometimes a simple username and role are not enough to reproduce the scenario under test. An application may use a custom principal, a specific `Authentication` implementation produced by an authentication mechanism, or additional attributes read directly by controllers and the authorization layer. With `MockMvc` on the Servlet stack, `SecurityMockMvcRequestPostProcessors.authentication(authentication)` lets you **attach a test-prepared `Authentication` object directly to the request under test**.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module: verifying authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. The focus here is how to build, pass, and verify a specific `Authentication` using `MockMvc`. Techniques with `@WithMockUser`, `SecurityContext`, JWT/OAuth2/OIDC, and `WebTestClient` are compared so you can choose the right tool for each identity type and understand the boundaries of mocking.

## 1. What Information Does `Authentication` Represent?

In Spring Security, `Authentication` is an interface that describes both an authentication request and a successful authentication result. It exposes the following information:

| Property/method | Meaning in testing |
| --- | --- |
| `getPrincipal()` | Object representing the subject: username, `UserDetails`, domain principal, `Jwt`, etc. |
| `getCredentials()` | Credential data (password, token, etc.); in many post-authentication scenarios this can be `null` |
| `getAuthorities()` | List of `GrantedAuthority` instances used for authorization decisions |
| `isAuthenticated()` | Flag indicating the object is marked authenticated; anonymous tokens require appropriate detection |
| `getName()` | Subject name according to the `Principal` interface |
| `getDetails()` | Accompanying metadata depending on the authentication type, such as request data or custom metadata |

An `Authentication` typically resides inside a `SecurityContext`, retrieved from `SecurityContextHolder` when Spring Security processes a request:

```mermaid
flowchart LR
    A["MockMvc.perform(request.with(authentication(auth)))"] --> B["SecurityContext in the request"]
    B --> C["Authentication: principal + authorities + details"]
    C --> D["SecurityFilterChain and access rules"]
    D --> E["Controller / service or HTTP rejection"]
```

**What is a specific `Authentication`?** It is a concrete instance of an implementation class—such as `UsernamePasswordAuthenticationToken`, `TestingAuthenticationToken`, or `JwtAuthenticationToken`—whose principal and authority list are defined by the test. The test does not need an existing database account to prepare this instance.

It is essential to distinguish **preparing an authenticated state** from **executing an authentication pipeline**. When using `authentication(auth)`, Spring Security Test does not validate passwords, decode tokens, verify JWT signatures, or call an OAuth2 provider. The test-supplied object itself is the input to the access decision.

## 2. Syntax of `SecurityMockMvcRequestPostProcessors.authentication(...)`

The `authentication(Authentication)` method lives in package:

```java
org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors
```

Calling it on `MockMvc` uses `.with(...)`:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

Authentication auth = UsernamePasswordAuthenticationToken.authenticated(
        "alice",
        null,
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
);

mockMvc.perform(get("/api/me").with(authentication(auth)));
```

Here, `UsernamePasswordAuthenticationToken.authenticated(...)` creates a token marked as authenticated with `ROLE_USER`. That information is placed into the test request's `SecurityContext` when `MockMvc` has Spring Security properly integrated. It **does not send** a username/password over HTTP headers, does not trigger a login flow, and does not register Alice in the system.

### Token creation forms to distinguish

```java
// Authenticated: suitable for testing post-login authorization.
Authentication signedIn = UsernamePasswordAuthenticationToken.authenticated(
        "alice", null,
        List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
);

// Unauthenticated: merely an authentication request carrying username/password.
Authentication rawCredentials =
        UsernamePasswordAuthenticationToken.unauthenticated(
                "alice", "test-password");
```

`authentication(rawCredentials)` **does not automatically invoke `AuthenticationManager` to turn it into an authenticated token**. Therefore, do not supply an unauthenticated token and assume `.with(authentication(...))` alone grants access to the controller.

For other token types, check how that specific type is constructed. Avoid casually calling `setAuthenticated(true)` on an unauthenticated token to simulate login; some implementations deliberately disallow this to prevent improper privilege escalation. For post-authentication tests, prefer constructors or factories designed for an authenticated state with an explicit authority list.

## 3. When to Choose `authentication(...)` Over `user(...)`?

Both APIs share a trait: both attach mocked identity information to a `MockMvc` request. The difference is **the level of control over the object**.

| Approach | What you explicitly supply | Suitable use case |
| --- | --- | --- |
| `user("alice").roles("ADMIN")` | Username, mock password, and roles | Simple access control checks with a `UserDetails` principal |
| `user(customUserDetails)` | Custom `UserDetails` | Controller needs account data from a custom `UserDetails` |
| `authentication(authentication)` | **The entire `Authentication` instance**, including type, principal, authorities, details | Need a specialized authentication, a non-`UserDetails` principal, or logic that inspects token type |
| `securityContext(context)` | An entire pre-built `SecurityContext` | Need direct control over the context attached to the request |
| `@WithMockUser` | Default security context for a test method/class | Multiple requests in one test share the same username and roles |

For example, if a controller reads a custom `AuthenticatedPrincipal`/`Principal` that does not implement `UserDetails`, `user("alice")` does not create the right type. `authentication(...)` can carry that exact principal while still passing through the security filter chain.

If a test needs to verify **how a real token is produced** from HTTP Basic, form login, a bearer token, or an OIDC authorization code, send the authentication data through the actual HTTP channel and let the application's security mechanism process it. `authentication(...)` fits **post-authentication** testing, especially permissions and principal data in downstream layers.

## 4. Example: A Domain Principal and Explicit `Authentication`

Suppose a multi-tenant system needs to know which user is sending a request and which tenant they belong to. We define a small principal implementing `java.security.Principal`:

```java
import java.security.Principal;

public record ActorPrincipal(
        String username,
        String tenantId
) implements Principal {

    @Override
    public String getName() {
        return username;
    }
}
```

`ActorPrincipal` does not implement `UserDetails`. We can place it inside an authenticated `UsernamePasswordAuthenticationToken`:

```java
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

private static Authentication actor(
        String username, String tenantId, String... authorities) {

    List<SimpleGrantedAuthority> granted = java.util.Arrays.stream(authorities)
            .map(SimpleGrantedAuthority::new)
            .toList();

    return UsernamePasswordAuthenticationToken.authenticated(
            new ActorPrincipal(username, tenantId),
            null,
            granted
    );
}
```

For example, `actor("alice", "acme", "reports:read")` contains:

- A principal of exact type `ActorPrincipal`, username `alice`, and `tenantId` `acme`.
- Authority **`reports:read`** written with the exact domain string.
- `isAuthenticated() == true` via the authenticated token factory.
- `null` credentials because tests do not need and should not retain real passwords.

If a controller requires `@AuthenticationPrincipal ActorPrincipal`, passing the exact principal catches identity-mapping mistakes rather than merely checking HTTP status codes.

## 5. Sample Servlet Application for Testing Authentication and Authorization

The example provides three endpoints:

- `GET /api/me`: an authenticated user can read their identity.
- `GET /api/tenants/{tenantId}/reports`: requires the `reports:read` authority; inside the controller, it also verifies whether the principal's tenant matches the URL.
- `GET /api/admin`: requires the `ADMIN` role, corresponding to the default `ROLE_ADMIN` authority.

Spring Security 6 configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class RequestAuthenticationSecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .requestMatchers(HttpMethod.GET, "/api/tenants/*/reports")
                    .hasAuthority("reports:read")
                .requestMatchers(HttpMethod.GET, "/api/admin")
                    .hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Sample controller:

```java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class RequestAuthenticationController {

    @GetMapping("/api/me")
    Map<String, String> me(
            @AuthenticationPrincipal(errorOnInvalidType = true)
            ActorPrincipal actor) {

        return Map.of(
                "username", actor.username(),
                "tenantId", actor.tenantId());
    }

    @GetMapping("/api/tenants/{tenantId}/reports")
    ResponseEntity<String> reports(
            @PathVariable String tenantId,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            ActorPrincipal actor) {

        if (!tenantId.equals(actor.tenantId())) {
            return ResponseEntity.status(HttpStatus.FORBIDDEN)
                    .body("forbidden-tenant");
        }

        return ResponseEntity.ok("report-for-" + tenantId);
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin-allowed";
    }
}
```

In this example, `SecurityFilterChain` checks HTTP permissions before the controller runs. The tenant comparison rule is executed by the controller once the user already holds the `reports:read` authority. These are two independent mechanisms, yet both must be tested.

Because the endpoints use `GET`, CSRF is not required by default for these requests. When switching to `POST`/`PUT`/`PATCH`/`DELETE`, test CSRF protection separately when required by configuration to avoid confusing a `403` caused by missing CSRF with a `403` caused by missing authorization.

## 6. Configuring `MockMvc` with the Spring Security Filter Chain

To compile and run the example, the project needs `spring-security-test` in test dependencies:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

In Spring Boot, the test class can be declared as follows:

```java
@SpringBootTest
@AutoConfigureMockMvc
class RequestAuthenticationSecurityTest {
    @Autowired
    MockMvc mockMvc;
}
```

`@AutoConfigureMockMvc` normally integrates servlet filters registered by the application, including Spring Security when configured. If constructing via builder manually:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

`springSecurity()` wires the security filter chain and Spring Security Test `SecurityContext` support. Running `standaloneSetup(controller)` alone without a security filter, or using `@AutoConfigureMockMvc(addFilters = false)`, can cause authentication and authorization assertions to fail to reflect the application's HTTP security mechanisms.

Configuration must **match the test context**: the controller, security configuration, and related beans must be present in the `ApplicationContext`. These code snippets are components to assemble into a Spring Boot Servlet application using Spring Security, not standalone classes runnable without a project.

## 7. Test Suite Using `authentication(auth)`

With `ActorPrincipal`, the controller, and the security configuration defined, the tests construct specific `Authentication` instances per request:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Arrays;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class RequestAuthenticationSecurityTest {

    @Autowired
    MockMvc mockMvc;

    private static Authentication actor(
            String username, String tenantId, String... authorities) {

        List<SimpleGrantedAuthority> granted = Arrays.stream(authorities)
                .map(SimpleGrantedAuthority::new)
                .toList();

        return UsernamePasswordAuthenticationToken.authenticated(
                new ActorPrincipal(username, tenantId), null, granted);
    }

    @Test
    void authenticatedUserCanReadIdentity() throws Exception {
        Authentication alice = actor("alice", "acme", "reports:read");

        mockMvc.perform(get("/api/me").with(authentication(alice)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"))
            .andExpect(jsonPath("$.tenantId").value("acme"));
    }

    @Test
    void userWithoutPermissionCannotReadReports() throws Exception {
        Authentication alice = actor("alice", "acme", "reports:write");

        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(authentication(alice)))
            .andExpect(status().isForbidden());
    }

    @Test
    void authorizedUserCanReadOwnTenantReports() throws Exception {
        Authentication alice = actor("alice", "acme", "reports:read");

        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(authentication(alice)))
            .andExpect(status().isOk())
            .andExpect(content().string("report-for-acme"));
    }

    @Test
    void authorizedUserCannotReadOtherTenantReports() throws Exception {
        Authentication alice = actor("alice", "other", "reports:read");

        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(authentication(alice)))
            .andExpect(status().isForbidden())
            .andExpect(content().string("forbidden-tenant"));
    }

    @Test
    void ordinaryUserCannotAccessAdmin() throws Exception {
        Authentication alice = actor("alice", "acme", "ROLE_USER");

        mockMvc.perform(get("/api/admin").with(authentication(alice)))
            .andExpect(status().isForbidden());
    }

    @Test
    void administratorCanAccessAdmin() throws Exception {
        Authentication admin = actor("root", "acme", "ROLE_ADMIN");

        mockMvc.perform(get("/api/admin").with(authentication(admin)))
            .andExpect(status().isOk())
            .andExpect(content().string("admin-allowed"));
    }

    @Test
    void anonymousCannotReadIdentity() throws Exception {
        mockMvc.perform(get("/api/me").with(anonymous()))
            .andExpect(status().isUnauthorized());
    }
}
```

Results under the illustrated HTTP Basic configuration:

| Scenario | Principal and authority | Result | Cause |
| --- | --- | --- | --- |
| Read `/api/me` | Alice, `reports:read` | `200` | Authenticated token; endpoint requires `authenticated()` |
| View reports, missing permission | Alice, `reports:write` | `403` | Blocked by security filter chain |
| View reports, matching tenant | Alice, `reports:read`, tenant `acme` | `200` | Sufficient authority and matching tenant |
| View reports, wrong tenant | Alice, `reports:read`, tenant `other` | `403` | Rejected by controller per business rule |
| Read `/api/admin`, missing role | Alice, `ROLE_USER` | `403` | Missing `ROLE_ADMIN` |
| Read `/api/admin`, sufficient role | Root, `ROLE_ADMIN` | `200` | Holds required authority |
| Read `/api/me` anonymously | `anonymous()` | `401` | HTTP Basic challenges for authentication |

Two tests returning `403` may still verify **different behaviors**. If the authority is missing, the controller is never called. If the authority is present but the tenant is wrong, the controller makes the decision to reject. Separate them to avoid conflating security rule enforcement with business logic.

**Status `401` depends on configuration.** With form login, an anonymous visitor may receive a `302` redirect; with a custom API, they may receive a JSON error. `403` for an authenticated user missing an authority is typical, though it should be verified against the actual `AccessDeniedHandler`.

## 8. Custom `Authentication`: Verifying the Exact Principal, Name, Details, and Authorities

A key goal of `authentication(...)` is verifying the **exact `Authentication` type** expected by the application. The principal does not have to implement `UserDetails`. It can implement `Principal` like `ActorPrincipal` in the example, or be a domain object wrapped inside a custom `Authentication`.

With `ActorPrincipal` implementing `Principal`, `UsernamePasswordAuthenticationToken.getName()` obtains the name from `principal.getName()`. This allows endpoints reading `Authentication` via a method parameter or `SecurityContextHolder` to use the exact username.

Example controller receiving the entire authentication:

```java
@GetMapping("/api/authentication-info")
Map<String, Object> info(Authentication authentication) {
    return Map.of(
        "name", authentication.getName(),
        "authenticated", authentication.isAuthenticated(),
        "authorities", authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .toList()
    );
}
```

To run this example, declare the mapping in the controller and open the corresponding rule in `SecurityFilterChain`. Never extract `Authentication.getCredentials()` to return to clients; many implementations may hold secrets or data that must never appear in responses or logs.

### A simple `TestingAuthenticationToken`

Spring Security provides `TestingAuthenticationToken`, convenient when you only want to assign a principal and authorities in a test:

```java
import org.springframework.security.authentication.TestingAuthenticationToken;

Authentication testAuth =
        new TestingAuthenticationToken("alice", "unused", "ROLE_USER");

mockMvc.perform(get("/api/authentication-info")
        .with(authentication(testAuth)));
```

`TestingAuthenticationToken` here has a `String` principal. It is **not** compatible with a controller requiring `@AuthenticationPrincipal ActorPrincipal`, and does not signify that a username/password passed a real provider. When an endpoint relies on a specific principal class, construct that exact class and supply a fitting `Authentication`.

### Testing `details` when business logic relies on metadata

Some applications attach metadata via `Authentication.setDetails(...)` to store authentication source or request information. With an implementation that allows setting details:

```java
var testAuth = new TestingAuthenticationToken(
        "alice", "unused", "ROLE_USER");

testAuth.setDetails(Map.of("source", "internal-sso"));

mockMvc.perform(get("/api/authentication-info")
        .with(authentication(testAuth)));
```

This is merely an example of test-supplied data. `authentication(...)` does not automatically generate metadata such as remote address or session ID; if the application actually relies on such metadata, model it consistently with the active implementation and add matching assertions.

## 9. Directly Attaching a Prepared `JwtAuthenticationToken`

For an OAuth2 Resource Server, the post-authentication identity typically has type `JwtAuthenticationToken`. When you need to test behavior based on a prepared JWT principal/authorities, you can pass that token directly:

```java
import java.util.List;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

Jwt jwt = Jwt.withTokenValue("token-for-test-only")
        .header("alg", "none")
        .subject("alice")
        .claim("tenant_id", "acme")
        .build();

Authentication jwtAuth = new JwtAuthenticationToken(
        jwt,
        List.of(new SimpleGrantedAuthority("SCOPE_reports.read"))
);

mockMvc.perform(get("/api/reports")
        .with(authentication(jwtAuth)));
```

This example assumes the application exposes `GET /api/reports` compatible with `JwtAuthenticationToken` and a rule such as `hasAuthority("SCOPE_reports.read")`. It illustrates how to preserve the Resource Server's exact authentication type. The `SCOPE_reports.read` authority was **pre-assigned** by the test, not produced by a `JwtAuthenticationConverter` that just ran.

`spring-security-test` also provides `jwt()` and `opaqueToken()` specifically for `MockMvc` to prepare bearer authentication types more conveniently. Choose `authentication(jwtAuth)` when you want to explicitly construct the full instance yourself; choose `jwt()` when you only want to specify claims and authorities with a concise fluent API.

**Limitation:** neither `authentication(jwtAuth)` nor `jwt()` proves that a real token has a valid signature, is unexpired, has the expected issuer/audience, or is accepted by the decoder. To verify those steps, write a separate test sending a real Bearer token through the security filter, using a decoder/validator configured for the test goal.

Similarly, if the application uses `OAuth2AuthenticationToken` or `OidcUser`, preparing a matching `Authentication` for tests only verifies **post-login** logic. The OAuth2 authorization code flow, redirects, token exchange, and ID Token validation must be tested separately when covered by quality requirements.

## 10. How Does `authentication(...)` Differ from `securityContext(...)` and `@WithMockUser`?

### Comparison with `securityContext(...)`

`authentication(auth)` takes an `Authentication` and prepares the appropriate context for the request. When you need direct control over a pre-constructed `SecurityContext`, use `securityContext(context)`:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(actor("alice", "acme", "reports:read"));

mockMvc.perform(get("/api/me").with(securityContext(context)))
    .andExpect(status().isOk());
```

This is useful when a test already has a `SecurityContext` from a factory or helper. If you only need to supply **a specific authentication**, `authentication(auth)` is shorter and communicates the intent directly.

### Comparison with `@WithMockUser`

`@WithMockUser` creates a default `SecurityContext` for **an entire test method or class**:

```java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void userFromAnnotation() throws Exception {
    mockMvc.perform(get("/api/admin"))
           .andExpect(status().isOk());
}
```

The snippet above works because `/api/admin` only checks an authority and does not require a custom principal. However, if switched to `/api/me` in this example—which requires `ActorPrincipal` with `errorOnInvalidType = true`—the standard principal from `@WithMockUser` **does not have the right type**. The annotation is better suited for endpoints that only read standard usernames/authorities. When a controller requires `ActorPrincipal`, supply an `Authentication` carrying the right principal, such as `actor(...)`.

Choose `.with(authentication(auth))` when two different identities are needed within the same test method:

```java
@Test
void comparePermissionsOnTwoRequests() throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(authentication(actor("alice", "acme", "ROLE_USER"))))
        .andExpect(status().isForbidden());

    mockMvc.perform(get("/api/admin")
            .with(authentication(actor("root", "acme", "ROLE_ADMIN"))))
        .andExpect(status().isOk());
}
```

`.with(authentication(...))` is **the identity of the built request**, not a guarantee that a login session has been persisted. If a test uses `defaultRequest(...)`, a shared session, or context persistence/restoration configuration, manage identity sources explicitly so a request does not receive an unintended principal.

## 11. Misconceptions That Lead Tests to Wrong Conclusions

### Misconception 1: Simply attaching an `Authentication` means login was tested

False. `authentication(...)` does not exercise `AuthenticationManager`, `AuthenticationProvider`, `UserDetailsService`, `PasswordEncoder`, or Bearer token decoding. To test a wrong password, submit credentials via `httpBasic(...)` or form login per the real configuration; to test real JWTs, send a Bearer request through the decoder/validator.

### Misconception 2: Any token can stand in for any principal

For example, a `UsernamePasswordAuthenticationToken` holding `ActorPrincipal` cannot fully replace `JwtAuthenticationToken` if the controller casts or inspects JWT claims. Simulate **the exact authentication type expected by the endpoint**. A test with a `String` principal does not prove a controller using `@AuthenticationPrincipal ActorPrincipal` works.

### Misconception 3: `isAuthenticated() == true` guarantees a real login occurred

Some mock tokens and even anonymous authentication can have `isAuthenticated()` set to `true`. Spring Security distinguishes anonymous from genuinely authenticated users through dedicated mechanisms such as `AuthenticationTrustResolver`. In authorization tests, use `authenticated()`/`anonymous()` rules and explicit `anonymous()` test cases rather than inspecting a boolean alone.

### Misconception 4: `403` always means missing authority

A `403` can also originate from CSRF on state-changing requests or from tenant/business logic in a controller. When testing authority rules on `POST`/`PUT`/`DELETE` with CSRF enabled, provide a valid token (`with(csrf())`) and write separate failing CSRF tests. On the `GET` requests in the examples above, the cause of `403` is separated into missing authority and wrong tenant.

### Misconception 5: No need to run the filter chain in `MockMvc`

When tests bypass the Spring Security filter chain, a controller returning `200` does not confirm the endpoint is protected. Use `@AutoConfigureMockMvc` with filters enabled or `webAppContextSetup(...).apply(springSecurity())`. Ensure method security is active when testing `@PreAuthorize`/`@PostAuthorize`.

### Misconception 6: `authentication(auth)` applies to every subsequent HTTP request

It applies only to **the request processed by that `RequestPostProcessor`**. If multiple requests should share a default, configure that intentionally via a fixture/builder or appropriate session—do not extrapolate from a single `perform(...)`. Testing session persistence or logout requires a dedicated test.

## 12. Servlet and Reactive Boundary

`SecurityMockMvcRequestPostProcessors.authentication(...)` is an API for `MockMvc` and `MockHttpServletRequest` on the Servlet stack. WebFlux applications use `WebTestClient` and configurers from `SecurityMockServerConfigurers`. Example testing a mocked user in Reactive:

```java
WebTestClient securedClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

securedClient.mutateWith(
        SecurityMockServerConfigurers.mockUser("alice")
                .roles("USER"))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

The example only applies if the Reactive application has `GET /api/me` permitting `ROLE_USER` and the WebFlux context is configured accordingly. For Reactive JWT you can use `mockJwt()`; for Reactive OAuth2 Login/OIDC there are corresponding dedicated helpers. Do not pass a `MockMvc` `RequestPostProcessor` directly to `WebTestClient`.

## 13. Exercise: Building an Intentional `Authentication`

Suppose an API `GET /api/tenants/{tenantId}/orders` requires the `orders:read` authority and only allows viewing data for the matching tenant.

1. Create `ActorPrincipal("lan", "north")` and an authenticated `UsernamePasswordAuthenticationToken` with `orders:read`. Assert that a request to `/api/tenants/north/orders` succeeds.
2. Keep the same principal but change the authority to `orders:write`; expect `403` from the filter chain.
3. Keep `orders:read` but call `/api/tenants/south/orders`; expect `403` from the controller's tenant check.
4. Call the same endpoint with `anonymous()`; verify the response according to the actual `AuthenticationEntryPoint`, such as `401` when HTTP Basic is enabled.
5. Replace `ActorPrincipal` with a `String` principal while keeping the authorities. Observe what happens when the controller expects `@AuthenticationPrincipal ActorPrincipal`.
6. Create an `Authentication` via the `unauthenticated(...)` factory and explain why `authentication(...)` does not authenticate it automatically.
7. If the endpoint is changed to `POST`, supply a valid CSRF token when testing authorities and add a separate test for missing/invalid CSRF.

Each case should clearly identify the **`Authentication` type**, **principal**, **authorities**, **authenticated state**, **HTTP rule**, and **where the response is produced**. When these elements are explicitly controlled, `authentication(auth)` becomes a powerful tool for verifying authorization and post-authentication identity usage while preserving a clear boundary from real login and real token validation tests.
