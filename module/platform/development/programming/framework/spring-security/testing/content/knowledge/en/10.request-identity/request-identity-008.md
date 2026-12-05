# Default Identity Differs from Request-Specific Identity

In a test method using `MockMvc`, you can establish a default user with `@WithMockUser` or `@WithUserDetails`. However, a test scenario often involves multiple identities: a reader allowed to view reports, a writer lacking permission, an administrator permitted to act, and an unauthenticated visitor blocked. Spring Security Test lets you combine **test default identity** with **per-request identity** using request post-processors such as `.with(user(...))`, `.with(anonymous())`, or `.with(authentication(...))`.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module. Learners use `spring-security-test` to verify authentication, authorization, and HTTP protection in Servlet and Reactive applications. The focus here is distinguishing the scope of default identity versus request-specific identity, understanding intentional overrides, and testing allowed or denied results without confusing state across requests.

## 1. Two Distinct Questions: Who Does the Test Represent and Who Does the Request Represent?

A test method can begin with a shared identity. For example, every action in a scenario happens while user `reader` is logged in. This is the **test's default identity**. The `@WithMockUser` annotation is usually the concise way to establish that default:

```java
@Test
@WithMockUser(username = "reader", roles = "READER")
void readerCanReadReports() throws Exception {
    mockMvc.perform(get("/api/reports"))
           .andExpect(status().isOk());
}
```

Yet within the same scenario, you may want to try a request as if sent by `admin`, `writer`, or an anonymous visitor. In that case, the identity is declared directly on the request:

```java
mockMvc.perform(get("/api/admin")
        .with(user("admin").roles("ADMIN")))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/reports")
        .with(anonymous()))
    .andExpect(status().isUnauthorized());
```

Keep these two questions separate:

- **Default identity:** which context is the test method/class prepared with if a request specifies no dedicated identity?
- **Request identity:** which principal, authentication, and authorities accompany the specific request sent via `perform(...)`?

When a request specifies an identity via a request post-processor, that request's context is used for processing that request. It does not alter the annotation, does not turn the request's user into the new default for subsequent requests, and does not modify database accounts.

## 2. Common Sources of Default Identity

Not every default is configured the same way. In Spring Security tests, three sources appear most often:

| Default source | Scope | When to use |
| --- | --- | --- |
| `@WithMockUser` | Test method or class | Need a simple mocked username/roles |
| `@WithUserDetails` | Test method or class | Need a principal loaded from the test context's `UserDetailsService` |
| `MockMvcBuilders.defaultRequest(...)` | Requests created by one `MockMvc` instance | Need default properties across many requests of a test client |

### `@WithMockUser`

`@WithMockUser` creates a test context with Spring Security Test's standard principal. Example:

```java
@Test
@WithMockUser(username = "reader", roles = "READER")
void defaultReader() throws Exception {
    mockMvc.perform(get("/api/reports"))
           .andExpect(status().isOk());
}
```

`roles = "READER"` produces the `ROLE_READER` authority by default convention. This annotation does not call the login pipeline, does not verify passwords, and does not create a real user session.

### `@WithUserDetails`

If the application has a `UserDetailsService` producing a custom domain principal, the default can come from that service:

```java
@Test
@WithUserDetails("alice")
void defaultPrincipalComesFromUserDetailsService() throws Exception {
    mockMvc.perform(get("/api/profile"))
           .andExpect(status().isOk());
}
```

The annotation loads `UserDetails` from the `UserDetailsService` bean in the test context. It lets tests use a principal closer to the application's real structure, while still not sending passwords over HTTP or performing real login authentication.

### `defaultRequest(...)` on the MockMvc builder

A default request can be configured on the `MockMvc` client:

```java
MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .defaultRequest(get("/")
                .with(user("default-reader").roles("READER")))
        .apply(springSecurity())
        .build();
```

A default request is a fixture on the `MockMvc` instance. Requests built from that client inherit default properties via Spring MVC Test's merging mechanism; a specific request can supply its own properties or post-processors for its scenario. This is not a login session created in a browser or in production.

**Do not mix multiple default sources carelessly.** If a test simultaneously uses `@WithMockUser`, configures `defaultRequest(...with(user(...)))`, and reuses a session carrying a context, readers cannot easily tell which identity is being tested. Choose one primary default source per test or client and place overrides on the requests that need them.

## 3. How Request Post-Processors Set a Request-Specific Identity

APIs in `SecurityMockMvcRequestPostProcessors` return a `RequestPostProcessor` to customize a request before it enters the security filter chain.

| Post-processor | Prepared identity/context | Purpose |
| --- | --- | --- |
| `user("alice").roles("READER")` | Mocked `UserDetails` principal and corresponding authorities | A specific user on a single request |
| `user(customUserDetails)` | Custom `UserDetails` principal | Controller needs domain attributes |
| `authentication(auth)` | An `Authentication` instance | Testing an exact token/principal type |
| `securityContext(context)` | A pre-built `SecurityContext` | Direct control over the request context |
| `anonymous()` | Anonymous request | Testing unauthenticated visitors |
| `csrf()` | Valid CSRF token | Supplying a token for state-changing requests |

Example of one request using a different user from the default:

```java
mockMvc.perform(get("/api/admin")
        .with(user("root").roles("ADMIN")))
    .andExpect(status().isOk());
```

If the method has `@WithMockUser(username = "reader", roles = "READER")`, the request above is evaluated with identity `root` and authority `ROLE_ADMIN`. The next request without a dedicated identity post-processor still uses the default `reader` context from the test context, provided no other context/session source is configured for that request.

This mental model can be represented as:

```mermaid
flowchart TD
    A["Test method / MockMvc client"] --> B["Default identity"]
    B --> C{"Does request have its own identity processor?"}
    C -->|No| D["Uses default identity"]
    C -->|Yes| E["Uses identity specified for request"]
    D --> F["Spring Security filter chain"]
    E --> F
    F --> G["Authorization and controller"]
```

The diagram shows how tests are structured. In real applications, sessions, `SecurityContextRepository`, and test configurations can supply other contexts; therefore keep fixtures simple and confirm the effective identity via appropriate responses and assertions.

## 4. Sample Application: Default Reader, Admin Override, and Anonymous Override

Suppose an API exposes two endpoints:

- `GET /api/reports` allows `READER` or `ADMIN`.
- `GET /api/admin` allows only `ADMIN`.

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
class IdentityScopeSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAnyRole("READER", "ADMIN")
                .requestMatchers(HttpMethod.GET, "/api/admin")
                    .hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Controller returning the username so effective identity is easy to observe:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityScopeController {

    @GetMapping("/api/reports")
    String reports(Authentication authentication) {
        return "reports-for-" + authentication.getName();
    }

    @GetMapping("/api/admin")
    String admin(Authentication authentication) {
        return "admin-for-" + authentication.getName();
    }
}
```

In test scope, the project requires the `spring-security-test` dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Spring Boot can auto-configure `MockMvc` with the application's servlet filters:

```java
@SpringBootTest
@AutoConfigureMockMvc
class IdentityScopeTests {

    @Autowired
    MockMvc mockMvc;
}
```

If constructing `MockMvc` manually via `MockMvcBuilders`, integrate Spring Security with `.apply(springSecurity())`. Do not disable filters when the goal of the test is checking real authorization.

## 5. One Test Method with Multiple Request-Specific Identities

Here is a complete example showing default identity and request-specific identities. `reader` is set by the annotation. Subsequent requests use the default, override with admin, override with writer, override with anonymous, and finally return to the default:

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
class IdentityScopeTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "reader", roles = "READER")
    void requestIdentityCanDifferFromTestDefault() throws Exception {

        // No override: uses reader from @WithMockUser.
        mockMvc.perform(get("/api/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("reports-for-reader"));

        // This request uses admin, not reader.
        mockMvc.perform(get("/api/admin")
                .with(user("root").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin-for-root"));

        // This request uses writer; authenticated but missing ADMIN role.
        mockMvc.perform(get("/api/admin")
                .with(user("writer").roles("WRITER")))
            .andExpect(status().isForbidden());

        // This request is an anonymous visitor.
        mockMvc.perform(get("/api/reports")
                .with(anonymous()))
            .andExpect(status().isUnauthorized());

        // New unoverridden request: default reader is still used.
        mockMvc.perform(get("/api/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("reports-for-reader"));
    }
}
```

Results under the HTTP Basic configuration:

| Request | Effective identity | Result | Reason |
| --- | --- | --- | --- |
| `GET /api/reports` | reader / `ROLE_READER` | `200` | Default from annotation, sufficient permission |
| `GET /api/admin` | root / `ROLE_ADMIN` | `200` | Request post-processor overrides default |
| `GET /api/admin` | writer / `ROLE_WRITER` | `403` | Authenticated but missing `ROLE_ADMIN` |
| `GET /api/reports` | anonymous | `401` | Anonymous request; HTTP Basic challenges for authentication |
| `GET /api/reports` | reader / `ROLE_READER` | `200` | New request returns to default |

Status `401` depends on `AuthenticationEntryPoint`. With form login, anonymous requests may receive a `302` redirect. Authenticated users missing a role typically receive `403`. Confirm responses against the application's real configuration.

## 6. Default Identity on a MockMvc Client via defaultRequest

`@WithMockUser` binds defaults to the test lifecycle. Another approach is setting a default identity at the `MockMvc` client level:

```java
MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .defaultRequest(get("/")
                .with(user("baseline-reader").roles("READER")))
        .apply(springSecurity())
        .build();
```

In this example, `baseline-reader` is the client's default fixture. When a request needs another identity, declare a post-processor right on that request:

```java
// Uses the client's default identity.
mockMvc.perform(get("/api/reports"))
    .andExpect(status().isOk());

// Only this request uses admin.
mockMvc.perform(get("/api/admin")
        .with(user("admin").roles("ADMIN")))
    .andExpect(status().isOk());

// Only this request is anonymous.
mockMvc.perform(get("/api/reports")
        .with(anonymous()))
    .andExpect(status().isUnauthorized());
```

`defaultRequest(...)` can set many shared client properties, not only identity. When combined with a specific request builder, verify which properties are inherited and which are replaced by the request. For identity, keep one clear default source and one override post-processor on the request under test.

Avoid using `defaultRequest(...with(user(...)))` and `@WithMockUser` together in the same test without a clear reason. Both can act as a baseline; having two baselines makes it harder to tell where a context came from when a test fails.

## 7. Combining Request-Specific Identity with CSRF and Orthogonal Post-Processors

A state-changing request may require both an identity and a CSRF token. These two post-processors serve distinct roles:

```java
mockMvc.perform(post("/api/reports")
        .with(user("admin").roles("ADMIN"))
        .with(csrf()))
    .andExpect(status().isCreated());
```

If the test method has `@WithMockUser(username = "reader", roles = "READER")`, `user("admin")` prepares the specific identity for the POST request; `csrf()` adds a valid token. A request without `user(...)` but with `csrf()` still uses the default `reader` identity. Consequently, it may be rejected for missing `ROLE_ADMIN` even though CSRF is valid.

| Request identity | CSRF | Expected result | Cause |
| --- | --- | --- | --- |
| admin | Valid | `201` | Sufficient permission and passes CSRF |
| admin | Missing | `403` | Rejected by CSRF filter |
| default reader | Valid | `403` | Missing `ROLE_ADMIN` |
| anonymous | Valid | `401` with HTTP Basic | Unauthenticated |

To distinguish the two `403` causes, keep an adequately privileged identity when testing missing CSRF; when testing insufficient permission, supply a valid CSRF token. Never collapse distinct rejection causes into a single ambiguous assertion.

## 8. `authentication(...)` and `securityContext(...)` Are Also Per-Request Overrides

When a controller requires a custom principal or token type, a request can use `.with(authentication(auth))`:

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

Or if an entire context is already prepared:

```java
SecurityContext requestContext = SecurityContextHolder.createEmptyContext();
requestContext.setAuthentication(customAuth);

mockMvc.perform(get("/api/tenant-reports")
        .with(securityContext(requestContext)))
    .andExpect(status().isOk());
```

When applied to one request in a test annotated with `@WithMockUser`, these post-processors supply a dedicated identity/context for that request. Other unoverridden requests continue using the baseline, unless a session or another context source intervenes.

Each request should use **only one primary post-processor to set identity**. Do not combine `user(...)` with `authentication(...)` or `securityContext(...)` on the same request and rely on execution order to determine the principal. You can pair an identity post-processor with an orthogonal post-processor like `csrf()`.

## 9. `@WithAnonymousUser` and Request-Level Overrides

If an entire test method should begin in an anonymous state, use `@WithAnonymousUser`:

```java
@Test
@WithAnonymousUser
void anonymousDefaultCanBeOverriddenForOneRequest() throws Exception {

    // Default is an anonymous visitor.
    mockMvc.perform(get("/api/reports"))
        .andExpect(status().isUnauthorized());

    // This specific request is assigned admin.
    mockMvc.perform(get("/api/admin")
            .with(user("admin").roles("ADMIN")))
        .andExpect(status().isOk());

    // Next request returns to the default anonymous state.
    mockMvc.perform(get("/api/reports"))
        .andExpect(status().isUnauthorized());
}
```

`@WithAnonymousUser` has test method/class scope, whereas `.with(anonymous())` sets anonymous state for a specific request. When the default is already anonymous and only one request needs an authenticated user, use `.with(user(...))` or `.with(authentication(...))` to express the exception.

Do not confuse `user("anonymousUser")` with anonymous access. `user("anonymousUser")` still builds a mocked user authentication; for an unauthenticated visitor, use `@WithAnonymousUser` or `.with(anonymous())`.

## 10. Context Scope, Sessions, and Other Identity Sources

A test's default identity is not the same as a real login session. Distinguish among:

1. **Test context:** `@WithMockUser`/`@WithUserDetails` establishes context for the test lifecycle.
2. **MockMvc default request:** `defaultRequest(...)` supplies default attributes for requests from that client.
3. **Request-specific context:** `.with(user(...))`, `.with(authentication(...))`, or `.with(securityContext(...))` prepares a request-specific identity.
4. **Session or context repository:** mechanism saving/restoring `SecurityContext` across requests according to application configuration.
5. **Real credentials or bearer tokens:** data sent over HTTP and verified by filters, providers, or decoders.

A request post-processor does not prove that the context will be saved for the next request. Likewise, an annotation does not prove the login pipeline succeeded. If you need to test sessions, logout, or `SecurityContextRepository`, run a real integration flow using `MockHttpSession` when the application actually relies on sessions, then assert the state of the following request.

Do not manually mutate `SecurityContextHolder` to switch identities across requests in the same test when the goal is testing request-specific identity. That mutates the current thread's context and easily introduces order or cleanup dependencies across tests.

## 11. Common Mistakes and How to Fix Them

### Overly permissive default

If a method carries `@WithMockUser(roles = "ADMIN")`, unoverridden requests receive ADMIN permissions. A test meant for an ordinary user might accidentally pass because of an overly broad default fixture. Pick a default matching the common scenario, then override only when needed.

### Assuming a request override alters the entire method

`.with(user(...))` prepares identity only for the current request. It does not change the annotation or the default for later requests. Send a subsequent unoverridden request to confirm the baseline remains as intended.

### Letting multiple default sources compete

Combining `@WithMockUser`, `defaultRequest(...)`, and a session containing an authentication makes the identity source hard to trace. Pick one primary baseline and keep other sources minimal. When verifying sessions, isolate that in a dedicated integration test.

### Using the wrong principal type

`@WithMockUser` typically creates a standard `User` principal. If a controller expects `@AuthenticationPrincipal CustomPrincipal`, use `@WithUserDetails` when the service returns that type, or request-level `user(customUserDetails)`/`authentication(customAuth)`.

### Applying multiple identity post-processors to the same request

Do not stack multiple context-setting post-processors to create "layered identities." Each request should have one explicit identity source. Pairing with `csrf()` is fine because a CSRF token serves a separate purpose.

### Looking only at HTTP status codes

`401` typically indicates an unauthenticated request challenged per the entry point; `403` typically indicates an authenticated request lacking permission, or blocked by CSRF or business logic. Inspect the response body, effective principal, and filter chain configuration to pinpoint where denial occurred.

### Disabling the filter chain

`@AutoConfigureMockMvc(addFilters = false)` or `standaloneSetup(...)` without security filters can prevent tests from exercising authorization rules. Ensure the Spring Security filter chain runs before trusting test outcomes.

## 12. Servlet and Reactive Boundary

The `@WithMockUser` and `SecurityMockMvcRequestPostProcessors` APIs in these examples apply to Servlet `MockMvc`. For WebFlux applications, use `WebTestClient` and Reactive test configurers via `SecurityMockServerConfigurers`, such as `mockUser()` or `mockJwt()` inside `mutateWith(...)`.

```java
WebTestClient securedClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

securedClient
    .mutateWith(SecurityMockServerConfigurers.mockUser("reader")
            .roles("READER"))
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();
```

This snippet illustrates a Reactive request with a mocked identity. If you need a baseline across multiple requests, structure helpers or client configuration with Reactive APIs; do not assume WebFlux automatically reads Servlet's thread-local `SecurityContextHolder`. Both default identity and request-specific identity still need explicit control in every test.

## 13. Exercise: Testing Baselines and Overrides

Suppose `GET /api/invoices` permits `ACCOUNTANT` and `ADMIN`; `POST /api/invoices` permits only `ADMIN` with CSRF enabled. Write a test method with `@WithMockUser(username = "accountant", roles = "ACCOUNTANT")` and execute:

1. Unoverridden GET: accountant is allowed.
2. GET with `user("clerk").roles("CLERK")`: receives `403`.
3. GET with `user("admin").roles("ADMIN")`: is allowed.
4. GET with `anonymous()`: is challenged for authentication per the entry point.
5. POST with admin but missing CSRF: receives `403` due to CSRF.
6. POST with admin and valid `csrf()`: is allowed.
7. POST with valid CSRF but without overriding identity: receives `403` because accountant lacks ADMIN.
8. Final unoverridden GET: still uses default accountant.

After each request, record **who the baseline is**, **whether a post-processor overrode it**, **the effective authority**, **whether CSRF is valid**, and **which layer generated the response**. A good test accurately reflects the identity under test; combining annotations and request post-processors at their proper scopes allows fixture reuse while still covering both allowed and denied cases.
