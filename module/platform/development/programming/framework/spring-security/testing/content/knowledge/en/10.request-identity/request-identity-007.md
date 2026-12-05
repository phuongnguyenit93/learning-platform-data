# Intentionally Combining User Annotations and Request Post-Processors

In Spring Security testing with `MockMvc`, there are two common ways to prepare an identity: annotations such as `@WithMockUser` set up a default `SecurityContext` for a test method or test class; request post-processors such as `.with(user(...))`, `.with(anonymous())`, and `.with(authentication(...))` prepare an identity for a specific request. Intentionally combining the two mechanisms lets a single test method verify multiple scenarios: the default user is allowed, another user is denied, an administrator is allowed, and an unauthenticated visitor is blocked.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module, where learners verify real authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. The focus here is **how to combine user annotations with request post-processors** to precisely control incoming identities, correctly interpret the causes of `200`/`401`/`403` outcomes, and avoid misconceptions about scope of impact.

## 1. Two Layers of Identity Setup in One Test

### Annotation establishing a default identity

`@WithMockUser` creates a `SecurityContext` for a test method or test class through the Spring Security Test listener. Example:

```java
@Test
@WithMockUser(username = "reader", roles = "READER")
void readerCanReadReports() throws Exception {
    mockMvc.perform(get("/api/reports"))
           .andExpect(status().isOk());
}
```

In this method, the request does not need `.with(user(...))` because the default identity was prepared by the annotation. The principal is typically an `org.springframework.security.core.userdetails.User` created by Spring Security Test, with username `reader` and corresponding authority `ROLE_READER`.

Annotations are ideal when most requests in a method share a single identity. Placing an annotation at the class level establishes a default for test methods in that class; an annotation on a method states that method's specific precondition. This is **test context**, not a real login process or an account newly created in a database.

### Request post-processor overriding identity for a single request

When one request needs an identity different from the default, use `.with(...)`:

```java
mockMvc.perform(get("/api/reports")
        .with(user("admin").roles("ADMIN")))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/reports")
        .with(anonymous()))
    .andExpect(status().isUnauthorized());
```

A request post-processor sets security data for the request constructed by that `perform(...)` call. When combined with `@WithMockUser`, an identity declared explicitly on the request **overrides the default context for that specific request**. Other requests in the same method continue using the annotation's default context if no post-processor overrides them.

This can be visualized as:

```mermaid
flowchart TD
    A["@WithMockUser: reader / ROLE_READER"] --> B["MockMvc test method"]
    B --> C{"Does request have .with(...)?"}
    C -->|No| D["Uses default identity reader"]
    C -->|user(admin)| E["This request uses admin"]
    C -->|user(writer)| F["This request uses writer"]
    C -->|anonymous()| G["This request is an anonymous visitor"]
    D --> H["SecurityFilterChain"]
    E --> H
    F --> H
    G --> H
```

**Practical rule:** the annotation describes the test's default state; the request post-processor describes the exception or specific identity to test right on that request. There is no need to attach both an annotation and a post-processor to every request when they already share a clear default.

## 2. Commonly Combined APIs

| Tool | Scope and impact | When to use |
| --- | --- | --- |
| `@WithMockUser` | Default context for method/class; standard principal, mocked roles/authorities | Multiple requests with the same user |
| `@WithUserDetails` | Default context fetching `UserDetails` from `UserDetailsService` | Need a principal loaded by the application's service |
| `.with(user("name").roles(...))` | `UserDetails` identity for a single request | Testing a role different from the annotation |
| `.with(user(customUserDetails))` | Custom `UserDetails` principal for a single request | Controller needs domain principal data |
| `.with(authentication(auth))` | Specific `Authentication` object for a single request | Need custom token/principal/authority types |
| `.with(securityContext(context))` | Pre-built `SecurityContext` for a single request | Need direct control over the context |
| `.with(anonymous())` | Anonymous request | Testing unauthenticated visitors |
| `.with(csrf())` | Valid CSRF token for the request | Testing authorization of POST/PUT/PATCH/DELETE without missing CSRF masking the result |

Post-processors can be combined on the same request when they control orthogonal concerns, such as identity and CSRF:

```java
mockMvc.perform(post("/api/reports")
        .with(user("admin").roles("ADMIN"))
        .with(csrf()))
    .andExpect(status().isCreated());
```

Here `user(...)` prepares the authentication while `csrf()` prepares the CSRF token. One post-processor does not replace the other. For post-processors that both modify `SecurityContext`, choose **only one identity-setting mechanism per request** so intent and results do not depend on chaining order.

## 3. Sample Access Policy for Reports

Suppose an API exposes two operations:

- `GET /api/reports` allows only roles `READER` or `ADMIN`.
- `POST /api/reports` allows only role `ADMIN`; CSRF remains enabled by default.

Servlet configuration:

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
class ReportSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAnyRole("READER", "ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/reports")
                    .hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Minimal controller to observe responses:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/api/reports")
    String reports() {
        return "reports";
    }

    @PostMapping("/api/reports")
    @ResponseStatus(HttpStatus.CREATED)
    String createReport() {
        return "created";
    }
}
```

In a Maven project, add the test dependency if not already present:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Use Spring Boot to wire `MockMvc` with the filter chain:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportAccessTests {

    @Autowired
    MockMvc mockMvc;
}
```

If constructing `MockMvc` manually with `MockMvcBuilders`, integrate Spring Security using `.apply(springSecurity())`. Do not disable filters via `@AutoConfigureMockMvc(addFilters = false)` when the goal is testing HTTP authorization.

## 4. One Test Method: Annotation as Default, Post-Processor Overriding per Request

This is the core scenario of the lesson. The test method starts with `reader` set by `@WithMockUser`. Then individual requests explicitly exercise different identities:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ReportAccessTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "reader", roles = "READER")
    void annotationProvidesDefaultAndRequestProcessorsOverrideIt()
            throws Exception {

        // No .with(...) specified: uses reader from @WithMockUser.
        mockMvc.perform(get("/api/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("reports"));

        // This request uses writer; the annotation does not grant READER.
        mockMvc.perform(get("/api/reports")
                .with(user("writer").roles("WRITER")))
            .andExpect(status().isForbidden());

        // This request uses admin, permitted by the rule.
        mockMvc.perform(get("/api/reports")
                .with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk());

        // This request is handled as an unauthenticated visitor.
        mockMvc.perform(get("/api/reports")
                .with(anonymous()))
            .andExpect(status().isUnauthorized());

        // The annotation's default identity still applies to subsequent requests.
        mockMvc.perform(get("/api/reports"))
            .andExpect(status().isOk());
    }
}
```

Inspect the results per request:

| Order | Effective identity | How prepared | Result with HTTP Basic |
| --- | --- | --- | --- |
| 1 | reader / `ROLE_READER` | `@WithMockUser` | `200` |
| 2 | writer / `ROLE_WRITER` | `.with(user(...))` | `403` |
| 3 | admin / `ROLE_ADMIN` | `.with(user(...))` | `200` |
| 4 | anonymous | `.with(anonymous())` | `401` |
| 5 | reader / `ROLE_READER` | Falls back to default context | `200` |

The second request demonstrates that the request post-processor overrides the default identity on that request. The fifth request demonstrates that overriding does not mutate the annotation into a writer/anonymous state for the rest of the method. This style is very helpful when comparing several principals within a single business scenario.

**Note on responses:** the `401` and `403` codes in the table assume the HTTP Basic configuration. If the application uses form login, anonymous requests may receive a `302` redirect. An authenticated user lacking permission typically receives `403`. Always verify against the application's actual `AuthenticationEntryPoint` and `AccessDeniedHandler`.

## 5. Combining Annotations and Post-Processors for State-Changing Requests

When testing `POST`, `PUT`, `PATCH`, or `DELETE`, separate authorization decisions from CSRF checks. In the sample configuration, `POST /api/reports` requires `ADMIN` and CSRF is enabled.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
@WithMockUser(username = "reader", roles = "READER")
void adminOverrideMustAlsoHaveValidCsrf() throws Exception {

    // Overrode reader with admin, but the request lacks CSRF.
    mockMvc.perform(post("/api/reports")
            .with(user("admin").roles("ADMIN")))
        .andExpect(status().isForbidden());

    // Same admin identity, adding a valid CSRF token.
    mockMvc.perform(post("/api/reports")
            .with(user("admin").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isCreated());

    // Unoverridden request still uses default reader; CSRF is valid
    // but reader lacks the ADMIN role.
    mockMvc.perform(post("/api/reports")
            .with(csrf()))
        .andExpect(status().isForbidden());
}
```

The three outcomes have three distinct explanations:

1. Admin without CSRF: `403` because the CSRF filter blocks the request.
2. Admin with CSRF: `201` because it passes CSRF and holds `ROLE_ADMIN`.
3. Reader with CSRF: `403` because it lacks the `ROLE_ADMIN` permission.

The third check is crucial: if you only assert a `403` response, you do not know whether the request was blocked by CSRF or by authorization. Adding a valid token isolates the authorization condition. Conversely, a missing-token test must keep an identity with sufficient permissions to confirm CSRF is protecting the endpoint.

## 6. Combining `@WithUserDetails` with Request Post-Processors

`@WithUserDetails` fits when an application has a real `UserDetailsService` that produces a custom principal and the test wants the service-loaded principal as its default:

```java
@Test
@WithUserDetails("alice")
void userDetailsServiceProvidesDefaultPrincipal() throws Exception {
    mockMvc.perform(get("/api/profile"))
           .andExpect(status().isOk());
}
```

This annotation loads `UserDetails` from the `UserDetailsService` bean in the test context to build the `SecurityContext`. It **does not send Alice's password over HTTP** and does not perform login authentication. If a single request needs a different user, you can apply `.with(user(otherUserDetails))` on that request, provided the principal implements `UserDetails` and satisfies the controller.

Conceptual example:

```java
@Test
@WithUserDetails("alice")
void loadedPrincipalIsDefaultButOneRequestUsesBob() throws Exception {

    // Uses the UserDetails loaded for Alice.
    mockMvc.perform(get("/api/profile"))
           .andExpect(status().isOk());

    UserDetails bob = User.withUsername("bob")
            .password("unused")
            .authorities("ROLE_USER")
            .build();

    // This request uses Bob instead of Alice.
    mockMvc.perform(get("/api/profile")
            .with(user(bob)))
           .andExpect(status().isOk());

    // A new unoverridden request returns to default principal Alice.
    mockMvc.perform(get("/api/profile"))
           .andExpect(status().isOk());
}
```

The snippet above assumes the application has a `UserDetailsService` bean returning Alice and a profile endpoint permitting both Alice and Bob. If the endpoint expects a custom domain principal, Bob's fixture must use the exact implementation required by the controller.

## 7. When Should You Use `authentication(...)` or `securityContext(...)`?

User annotations are usually enough for straightforward role tests. However, sometimes a controller or service depends on a specific authentication type, such as `JwtAuthenticationToken` or a principal that does not implement `UserDetails`. In such cases, a request post-processor can override the default identity with the exact object:

```java
Authentication customAuth =
        UsernamePasswordAuthenticationToken.authenticated(
                new TenantPrincipal("alice", "acme"),
                null,
                List.of(new SimpleGrantedAuthority("reports:read"))
        );

mockMvc.perform(get("/api/tenant-reports")
        .with(authentication(customAuth)))
    .andExpect(status().isOk());
```

If an entire context is already prepared, use `.with(securityContext(context))`:

```java
SecurityContext requestContext = SecurityContextHolder.createEmptyContext();
requestContext.setAuthentication(customAuth);

mockMvc.perform(get("/api/tenant-reports")
        .with(securityContext(requestContext)))
    .andExpect(status().isOk());
```

When a request specifies `authentication(...)` or `securityContext(...)`, that becomes the request's explicit identity, replacing the default identity from the annotation. Avoid chaining multiple context-setting post-processors on the same request; pick a single approach so results remain readable and independent of ordering.

## 8. Scope and Lifecycle of Annotations and Request Post-Processors

To combine them accurately, distinguish their scopes:

| Component | Scope | Lifecycle |
| --- | --- | --- |
| `@WithMockUser` on class | Default for test methods in the class | Set up by Spring Security Test before each method and cleared per test lifecycle |
| `@WithMockUser` on method | That test method | Prepared before the method runs |
| `@WithUserDetails` | Test method/class, like `@WithMockUser` | Loads principal via the test context's `UserDetailsService` |
| `.with(user(...))` | Specific `MockMvc.perform(...)` request | Applies only to the constructed request |
| `.with(anonymous())` | Specific request | Establishes guest state for that request |
| `.with(csrf())` | Specific request | Adds a test CSRF token to the request |

Annotations do not create a production login session. Nor do request post-processors write accounts to a database or guarantee the context persists to the next HTTP request. If you want to verify saving/restoring `SecurityContext` across a session, test the real login/session flow using the same `MockHttpSession` per application configuration.

Also avoid mutating `SecurityContextHolder.getContext()` directly to swap identities between requests in the same test when the goal is testing request-specific identity. That mutates the current thread's context, harms readability, and risks leaking state into other tests if cleanup fails. `.with(...)` clearly expresses which identity belongs to which request.

## 9. Common Mistakes When Combining Both Mechanisms

### Applying an annotation and forgetting the request that needs an override

If a method has `@WithMockUser(roles = "ADMIN")`, any request without `.with(...)` runs with ADMIN privileges. Do not pick an overly permissive default for tests checking restricted access and forget to override with an ordinary user or anonymous visitor. Choose a default matching the method's primary scenario.

### Using `user("anonymousUser")` to simulate an anonymous visitor

`user("anonymousUser")` still constructs a mocked user authentication; matching the default anonymous principal name does not turn it into an `AnonymousAuthenticationToken`. Use `.with(anonymous())` to test unauthenticated visitors.

### Assuming a request post-processor alters the annotation for the whole method

`.with(user(...))` prepares an identity only for the request on which it is invoked. It does not alter the annotation or `TestSecurityContextHolder` default for subsequent requests. You can verify this by sending an overridden request followed by a non-overridden request in the same method.

### Chaining multiple identity-setting post-processors

Do not chain `.with(user(...))` and `.with(authentication(...))` on the same request and rely on ordering to decide the effective identity. Pick one identity post-processor. You can combine it with orthogonal post-processors such as `csrf()`.

### Reading `403` without identifying which filter rejected the request

A `403` can stem from a missing role, CSRF, or business logic. For state-changing requests, supply a valid CSRF token when testing authorization and keep a separate test for missing/invalid CSRF. For tenant or ownership rules, inspect the response body or controller interactions to pinpoint which layer denied access.

### Using `@WithMockUser` with an incompatible principal type

`@WithMockUser` provides a standard principal. If a controller uses `@AuthenticationPrincipal CustomPrincipal`, this annotation may not supply the required type. Use `@WithUserDetails` if a service returns a custom `UserDetails`, or `.with(user(customUserDetails))`/`.with(authentication(customAuth))` to provide the exact principal.

### Disabling the filter chain when testing authorization

`@AutoConfigureMockMvc(addFilters = false)` or `standaloneSetup(...)` without the Spring Security filter can allow requests to skip real rules. Ensure `MockMvc` integrates Spring Security, then test both allowed and denied cases.

## 10. Servlet and Reactive Boundary

The `@WithMockUser` plus `.with(...)` examples in this lesson use Spring Security Test for Servlet and `MockMvc`. In WebFlux, requests are issued via `WebTestClient` with request-specific security configurers via `mutateWith(...)`, such as `mockUser()` or `mockJwt()`:

```java
WebTestClient securedClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

securedClient
    .mutateWith(SecurityMockServerConfigurers.mockUser("admin")
            .roles("ADMIN"))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

The snippet above illustrates a Reactive request with a mocked `ADMIN` user. It does not use `SecurityMockMvcRequestPostProcessors`. When you need a default identity or test context in WebFlux, use the corresponding Reactive test helpers and verify how they propagate through the Reactor Context. Do not assume Servlet thread-local context is automatically read by WebFlux.

## 11. Exercise: Building an Identity Matrix Inside One Test Method

Suppose `GET /api/invoices` permits `ACCOUNTANT` and `ADMIN`; `POST /api/invoices` permits only `ADMIN` with CSRF enabled. Write a test method annotated with `@WithMockUser(username = "accountant", roles = "ACCOUNTANT")` and add request post-processors to verify:

1. Unoverridden GET request: accountant is allowed.
2. GET request with `user("clerk").roles("CLERK")`: receives `403`.
3. GET request with `user("admin").roles("ADMIN")`: is allowed.
4. GET request with `anonymous()`: is challenged for authentication per the entry point.
5. POST request with `user("admin").roles("ADMIN")` but missing CSRF: receives `403` due to CSRF.
6. POST request with the same admin identity and valid `csrf()`: is allowed.
7. POST request with `csrf()` but without overriding the default accountant identity: receives `403` due to missing `ADMIN` role.
8. Final unoverridden GET request: still uses accountant from the annotation.

When reviewing outcomes, record **default identity**, **applied post-processor**, **effective authority**, **CSRF token**, and **which layer produced the response**. Annotations reduce fixture repetition; request post-processors let you test intentional exceptions right on each request. Combining both mechanisms produces readable tests with unambiguous identities that clearly separate reasons for permission or denial.
