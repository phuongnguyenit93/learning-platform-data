# `securityContext` with a Complete Pre-Built Context

In Spring Security, a request is processed based on the current security context. That context typically holds an `Authentication` object describing the request's principal and permissions. When a test needs to pre-populate **an entire `SecurityContext`**, rather than passing only an individual `Authentication`, `SecurityMockMvcRequestPostProcessors.securityContext(context)` provides a way to attach that context to a `MockMvc` request.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module, focusing on verifying authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. It explains the structure of `SecurityContext`, how to create an empty context and attach an `Authentication`, how to reuse context-building helpers, request-level scope of impact, and what to verify when an application persists context across sessions. The end compares it with `user(...)`, `authentication(...)`, `@WithMockUser`, and the Reactive testing toolkit.

## 1. What Information Does `SecurityContext` Hold?

`SecurityContext` is the Spring Security interface representing the **current security context**. The core element managed by this interface is an `Authentication` object:

- `getAuthentication()` returns the identity/authentication bound to the context; it may be `null` if no authentication is set.
- `setAuthentication(authentication)` sets the `Authentication` object for the context.
- `SecurityContextHolder` provides the current context to code executing in the security processing flow.

An `Authentication` can contain a principal, credentials, authorities, and details. `SecurityContext` wraps it so the framework and application exchange that context consistently. Accordingly, the phrase "complete context" in this lesson means preparing and passing a **full `SecurityContext` object** rather than just passing an `Authentication` for a request post-processor to wrap into a context.

```mermaid
flowchart TD
    A["MockMvc request"] --> B["SecurityContext"]
    B --> C["Authentication"]
    C --> D["Principal"]
    C --> E["Credentials"]
    C --> F["GrantedAuthority"]
    C --> G["Details"]
    B --> H["SecurityContextHolder / security filter chain"]
    H --> I["Authorization and controller"]
```

Common context-related components:

| Component | Role |
| --- | --- |
| `SecurityContext` | Container for the current security context |
| `SecurityContextImpl` | Common implementation of `SecurityContext` |
| `Authentication` | Object describing identity and authentication state |
| `SecurityContextHolder` | Access point for the current context according to Spring Security's storage strategy |
| `SecurityContextRepository` | Mechanism for loading/saving context across requests per application configuration |

Normally you do not need to implement `SecurityContext` yourself. Calling `SecurityContextHolder.createEmptyContext()` creates a fresh context under the active strategy, to which you attach the authentication under test.

## 2. Syntax of `securityContext(context)` in MockMvc

The `securityContext(SecurityContext)` method belongs to `SecurityMockMvcRequestPostProcessors` in package:

```java
org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors
```

It returns a `RequestPostProcessor` that prepares the request with the supplied context:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.securityContext;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);

mockMvc.perform(get("/api/me").with(securityContext(context)));
```

In the example, the `context` variable already holds an `Authentication` before being passed to the request. The request post-processor uses that exact context so Spring Security can consult it during processing. It **does not validate credentials**, does not call `AuthenticationManager`, and does not create accounts in a database.

One distinction to note: `securityContext(context)` is an API for Servlet `MockMvc`. In Reactive applications, the security context lives in the Reactor Context and is configured with the corresponding WebFlux tools; do not pass a Servlet request post-processor to `WebTestClient`.

## 3. Creating a Fresh Context and Attaching a Prepared Authentication

A safe, readable pattern is to create an empty context for each test request:

```java
import java.util.List;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

private static SecurityContext contextFor(
        String username, String... authorities) {

    Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                    username,
                    null,
                    java.util.Arrays.stream(authorities)
                            .map(SimpleGrantedAuthority::new)
                            .toList()
            );

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(authentication);
    return context;
}
```

When calling `contextFor("alice", "ROLE_USER")`, we obtain a new context containing an authentication marked as authenticated with `String` principal `alice` and authority `ROLE_USER`. There is no real password in this test; credentials are left `null` because the goal is testing post-authentication access decisions.

You can use `TestingAuthenticationToken` when you want a shorter fixture:

```java
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(
        new TestingAuthenticationToken("alice", "unused", "ROLE_USER")
);
```

`TestingAuthenticationToken` is convenient for tests, though the principal in this example is a `String`. If a controller requires a domain principal class, attach that exact principal type to `Authentication`; the context does not convert principals automatically.

### Why use `createEmptyContext()`?

`SecurityContextHolder.createEmptyContext()` creates a new context without mutating the current one. This prevents accidentally modifying a context instance shared by another test or earlier code. The test then sets the authentication on the fresh context and passes it to that specific request.

Avoid writing helpers that call `SecurityContextHolder.getContext().setAuthentication(...)` to prepare identities across requests. That mutates the current thread's context, which can introduce test-order dependencies or state leaks if cleanup is incomplete. With `MockMvc`, a request post-processor declares the input right at `perform(...)`.

## 4. Example: A Custom Principal Inside the Context

Suppose an application manages data by organization and needs a principal carrying both a username and a `tenantId`:

```java
import java.security.Principal;

public record TenantPrincipal(
        String username,
        String tenantId
) implements Principal {

    @Override
    public String getName() {
        return username;
    }
}
```

Create a helper that returns a context with this principal:

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

private static SecurityContext tenantContext(
        String username, String tenantId, String... authorities) {

    List<SimpleGrantedAuthority> granted = Arrays.stream(authorities)
            .map(SimpleGrantedAuthority::new)
            .toList();

    Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                    new TenantPrincipal(username, tenantId),
                    null,
                    granted
            );

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(authentication);
    return context;
}
```

The resulting context carries the principal type, tenant information, and authorities. When a controller receives `@AuthenticationPrincipal TenantPrincipal`, tests can verify tenant-dependent behavior without creating real accounts or executing a login flow.

## 5. Configuring the Servlet Application So Context Flows Through the Filter Chain

Sample application with two endpoints:

- `GET /api/me` requires an authenticated user.
- `GET /api/tenants/{tenantId}/reports` requires the `reports:read` authority, and the tenant in the URL must match the principal's tenant.

Spring Security configuration:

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
class ContextSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .requestMatchers(HttpMethod.GET, "/api/tenants/*/reports")
                    .hasAuthority("reports:read")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Controller using the principal:

```java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ContextController {

    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/api/tenants/{tenantId}/reports")
    ResponseEntity<String> reports(
            @PathVariable String tenantId,
            @AuthenticationPrincipal TenantPrincipal principal) {

        if (!tenantId.equals(principal.tenantId())) {
            return ResponseEntity.status(HttpStatus.FORBIDDEN)
                    .body("forbidden-tenant");
        }

        return ResponseEntity.ok("reports-for-" + tenantId);
    }
}
```

The filter chain determines whether the request has sufficient authentication/authority to reach the controller. The controller checks the tenant condition after the request passes the `reports:read` rule. These two layers produce two distinct causes for a `403`, so tests should keep them separate.

The examples use `GET` to focus on context and authorization. When switching to `POST`, `PUT`, `PATCH`, or `DELETE`, also account for CSRF if CSRF protection is enabled in the application.

## 6. Preparing MockMvc with Spring Security

Add the `spring-security-test` dependency in test scope:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Spring Boot, the standard `MockMvc` setup is:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityContextRequestTest {

    @Autowired
    MockMvc mockMvc;
}
```

`@AutoConfigureMockMvc` integrates the application context's servlet filters by default. Do not disable filters if the test's goal is to verify the security filter chain.

If building `MockMvc` manually, apply Spring Security:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

If filters are disabled with `@AutoConfigureMockMvc(addFilters = false)` or a controller is set up with `standaloneSetup(...)` without integrating the security filter, a `200` response may only prove the controller executed. It does not prove the application's authorization rules are enforced.

## 7. Using `securityContext(context)` per Request

Once the `tenantContext(...)` helper is ready, each test case can supply a different context right on the request:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.securityContext;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class SecurityContextRequestTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void authenticatedContextCanReadIdentity() throws Exception {
        SecurityContext context =
                tenantContext("alice", "acme", "reports:read");

        mockMvc.perform(get("/api/me").with(securityContext(context)))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void contextWithRequiredAuthorityCanReadOwnTenant() throws Exception {
        SecurityContext context =
                tenantContext("alice", "acme", "reports:read");

        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(securityContext(context)))
            .andExpect(status().isOk())
            .andExpect(content().string("reports-for-acme"));
    }

    @Test
    void contextWithoutRequiredAuthorityIsForbidden() throws Exception {
        SecurityContext context =
                tenantContext("alice", "acme", "reports:write");

        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(securityContext(context)))
            .andExpect(status().isForbidden());
    }

    @Test
    void contextWithWrongTenantIsForbiddenByController() throws Exception {
        SecurityContext context =
                tenantContext("alice", "other", "reports:read");

        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(securityContext(context)))
            .andExpect(status().isForbidden())
            .andExpect(content().string("forbidden-tenant"));
    }

    @Test
    void anonymousRequestCannotReadIdentity() throws Exception {
        mockMvc.perform(get("/api/me").with(anonymous()))
            .andExpect(status().isUnauthorized());
    }
}
```

Expected result matrix with the HTTP Basic configuration above:

| Request | Supplied context | Result | Decision point |
| --- | --- | --- | --- |
| `GET /api/me` | Authenticated Alice | `200`, body `alice` | Controller |
| `GET /api/tenants/acme/reports` | Alice, tenant `acme`, `reports:read` | `200` | Filter chain allows; controller verifies tenant |
| `GET /api/tenants/acme/reports` | Alice, tenant `acme`, `reports:write` | `403` | Authorization rule blocks before controller |
| `GET /api/tenants/acme/reports` | Alice, tenant `other`, `reports:read` | `403` | Controller rejects mismatched tenant |
| `GET /api/me` | `anonymous()` | `401` | HTTP Basic entry point challenges for authentication |

Status `401` depends on `AuthenticationEntryPoint`. If the application uses form login, an anonymous request may receive a `302` redirect. An authenticated user lacking an authority typically receives `403`. Do not treat one HTTP status code as fixed across every configuration.

## 8. Empty Context, Context with Authentication, and Anonymous Context

A fresh `SecurityContext` may contain no authentication yet:

```java
SecurityContext emptyContext = SecurityContextHolder.createEmptyContext();

mockMvc.perform(get("/api/me")
        .with(securityContext(emptyContext)))
    .andExpect(status().isUnauthorized()); // With HTTP Basic
```

When the filter chain has anonymous authentication enabled, a request without an authentication may be populated with an `AnonymousAuthenticationToken` by `AnonymousAuthenticationFilter`. This differs from manually creating a `UsernamePasswordAuthenticationToken` named `anonymousUser`; that token may behave as an ordinary authenticated identity.

To directly express the intent "anonymous request," `.with(anonymous())` is usually clearer. An empty context is useful when the main goal is testing how the system handles a context with no authentication attached or a context factory that returns an empty state.

| Context state | Contents | Testing significance |
| --- | --- | --- |
| Empty context | `getAuthentication() == null` | No authentication in the incoming context |
| Authenticated context | Prepared `Authentication` | Tests post-authentication authorization |
| Context with anonymous token | `AnonymousAuthenticationToken` | Tests policies for unauthenticated visitors |
| Context with unauthenticated token | `Authentication.isAuthenticated() == false` | Not treated as a successful login by default |

Do not inspect `Authentication.isAuthenticated()` alone to decide whether a request is anonymous or authenticated. Use `authenticated()`/`anonymous()` rules or the corresponding state matchers, because Spring Security has dedicated anonymous detection.

## 9. Differences Between `securityContext(...)`, `authentication(...)`, and `user(...)`

These three request post-processors are closely related but differ in level of control:

| API | Input data | When to choose |
| --- | --- | --- |
| `user("alice").roles("USER")` | Username and roles to build a standard `UserDetails` principal | Simple tests with username and permissions |
| `user(customUserDetails)` | A custom `UserDetails` | Controller needs a domain principal implementing `UserDetails` |
| `authentication(auth)` | A specific `Authentication` | Need full control over token type, principal, credentials, details, and authorities |
| `securityContext(context)` | A pre-built `SecurityContext` | Need to build context via a helper/factory, preserve the context object, or pass a custom context implementation |

If a test only needs to swap a principal and authorities, `authentication(auth)` is usually shorter. If you already have a shared context-building helper or need to test context attachment logic, `securityContext(context)` makes that structure explicit.

Example comparing `authentication(...)` and `securityContext(...)`:

```java
Authentication authentication =
        UsernamePasswordAuthenticationToken.authenticated(
                "alice", null,
                List.of(new SimpleGrantedAuthority("ROLE_USER"))
        );

// Approach 1: pass Authentication so the post-processor builds an appropriate context.
mockMvc.perform(get("/api/me").with(authentication(authentication)));

// Approach 2: construct SecurityContext explicitly and set Authentication.
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);

mockMvc.perform(get("/api/me").with(securityContext(context)));
```

Both approaches serve the same goal when there is only a single authentication. Choose the second approach when constructing or reusing the context object itself is part of the scenario.

### Comparison with `@WithMockUser`

`@WithMockUser` creates a default `SecurityContext` at test method/class scope via the Spring Security Test listener:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void userFromAnnotationCanReadProfile() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isOk());
}
```

This annotation is convenient when requests within a method share a simple identity. It does not let you pass a pre-built context instance created by the test. If a controller requires a custom principal, `@WithMockUser` may not supply the right type; in that case, construct an `Authentication` or `SecurityContext` holding the appropriate principal.

## 10. Do Not Confuse Request Context with Session-Persisted Context

One of the most important points when using `securityContext(context)` is **the scope of test data**. The request post-processor prepares the context for the request being built. That alone does not prove Spring Security will save the context into an HTTP session and restore it on the next request in production.

Distinguish among:

1. **Context attached to a single test request:** use `.with(securityContext(context))` to test controllers/filters with a prepared security state.
2. **Context saved and loaded across multiple requests:** depends on `SecurityContextRepository`, session policy, how the filter chain persists the context, and application configuration.
3. **Thread-bound context:** `SecurityContextHolder` uses its configured strategy (typically thread-local in Servlet apps); do not share or mutate a mutable context across parallel tests.
4. **Context after logout:** requires testing the logout handler, session invalidation, cookies, and subsequent requests; a single `securityContext(context)` call does not simulate logout.

If the goal is to verify that login establishes a session, use `MockHttpSession` and execute the real login flow, then send a subsequent request using that same session. If the application is stateless, verify that the next request must supply credentials/tokens per policy; do not assume a session will preserve the context.

Conceptual example showing that session testing must use the application's real authentication mechanism:

```java
// Pseudocode: adjust URL, form parameters, and assertions to match real login.
MvcResult loginResult = mockMvc.perform(post("/login")
        .param("username", "alice")
        .param("password", "correct-password"))
    .andReturn();

MockHttpSession session =
        (MockHttpSession) loginResult.getRequest().getSession(false);

mockMvc.perform(get("/api/me").session(session))
    .andExpect(status().isOk());
```

This is a separate **login/session integration flow**. Do not substitute `securityContext(context)` for it when what must be proven is the login and session persistence mechanism.

## 11. Common Mistakes When Preparing a Context

### Reusing a mutable context across multiple requests

`SecurityContext` is mutable via `setAuthentication(...)`. If the same instance is reused across requests and modified between tests, results can depend on execution order. Creating a fresh context via `createEmptyContext()` in each helper/request keeps test data independent.

### Setting an unauthenticated token and expecting the request to succeed

A `UsernamePasswordAuthenticationToken.unauthenticated(...)` containing a username/password is merely pending credentials. `securityContext(context)` does not automatically submit it through `AuthenticationManager`. If you want to test post-login behavior, prepare an authenticated token; if you want to test the login process, send credentials through the real authentication mechanism.

### Setting global context directly on `SecurityContextHolder`

Calling `SecurityContextHolder.getContext().setAuthentication(...)` in test setup mutates the current thread's state and can affect other tests if not cleaned up. Prefer a request post-processor so identity is scoped clearly to the request. If a test must modify the context holder directly, save/restore or clear the context in an appropriate `finally` block or lifecycle hook.

### Not running the security filter chain

A test using `standaloneSetup` or `addFilters = false` may fail to exercise authorization. Integrate the filter chain, then test both allowed and denied requests.

### Confusing a CSRF `403` with an authorization `403`

On state-changing requests, CSRF can block before authorization runs. When testing permissions, supply a valid token with `.with(csrf())` if CSRF is enabled; test missing or invalid tokens in separate tests.

### Confusing a context principal with a database-loaded user

`securityContext(context)` uses the exact data provided by the test. It does not call `UserDetailsService`, does not validate account status flags, and does not prove principal fields were mapped properly from a database. If you need to verify account loading, write tests for the service or use `@WithUserDetails` in a matching test context.

## 12. Servlet and Reactive Boundary

`SecurityMockMvcRequestPostProcessors.securityContext(context)` is an API for Servlet `MockMvc`. In WebFlux, Spring Security stores the security context in the Reactor Context and provides `SecurityMockServerConfigurers` for `WebTestClient`.

Example testing a Reactive request with a mocked user:

```java
WebTestClient securedClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

securedClient
    .mutateWith(SecurityMockServerConfigurers.mockUser("alice")
            .roles("USER"))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

If you need a custom context or principal in Reactive code, use the corresponding Reactive APIs and ensure they are written to the request's Reactor Context. Do not populate a Servlet thread-local `SecurityContext` assuming WebFlux will read it automatically. Likewise, `mockJwt()` in `WebTestClient` serves mocked bearer authentication; it does not verify signatures or real token decoders.

## 13. Exercise: Building a Shared Context for Multiple Request Types

Suppose an endpoint `GET /api/tenants/{tenantId}/invoices` requires `invoice:read` and the principal's tenant must match the URL. Build a helper `invoiceContext(username, tenantId, authorities...)` returning a `SecurityContext` populated with the appropriate `Authentication`, then write test cases where:

1. Alice belongs to tenant `north`, has `invoice:read`, accesses `/api/tenants/north/invoices`, and receives `200`.
2. Bob belongs to the same tenant but only has `invoice:write`, receiving `403` from the authorization rule.
3. Carol has `invoice:read` but belongs to tenant `south`, calls the `north` tenant URL, and receives `403` from the controller.
4. Send an `anonymous()` request and verify the `AuthenticationEntryPoint` response.
5. Create an empty `SecurityContext` and observe how the anonymous filter handles the request when anonymous authentication is enabled.
6. Use `authentication(auth)` to test the same principal; explain why the authorization result can match `securityContext(context)`.
7. Write a separate session/login test if business requirements state that the context must be saved and restored across multiple HTTP requests.

When reading the outcomes, clearly separate **the incoming context**, **the inner authentication**, **the evaluated authority**, **controller business rules**, and **the application's context persistence mechanism**. `securityContext(context)` is useful when a test needs full control over a pre-built context object; tests for real login, sessions, tokens, and context lifecycle must still pass through their corresponding real mechanisms.
