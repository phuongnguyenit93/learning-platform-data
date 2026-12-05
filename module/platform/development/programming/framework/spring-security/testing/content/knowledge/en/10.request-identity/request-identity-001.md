# SecurityMockMvcRequestPostProcessors and Scope of Impact

In Spring Security Testing, **request identity** is the identity that the security system sees when processing **a specific HTTP request**. `SecurityMockMvcRequestPostProcessors`, part of the `spring-security-test` library, prepares an identity, authentication credentials, or security values directly at the `MockMvc.perform(...)` call. This lets you verify authentication, authorization, and HTTP protection rules of a Servlet application without going through the entire real login flow in every test case.

This lesson focuses on **`SecurityMockMvcRequestPostProcessors` and the scope of impact of each mocking approach**. This tool is designed for `MockMvc`/Servlet; for Reactive applications using `WebTestClient`, Spring Security provides a different testing support suite. Understanding this distinction helps avoid passing tests that do not actually verify what the author intended.

## 1. What Does a RequestPostProcessor Change?

`RequestPostProcessor` is a Spring MVC Test interface invoked by `MockMvc` to customize the `MockHttpServletRequest` before the request passes through filters and controllers. Spring Security adds specialized post-processors that can be applied via `.with(...)`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(get("/api/profile").with(user("alice").roles("USER")))
       .andExpect(status().isOk());
```

In this example, `user("alice").roles("USER")` prepares a user that is **already authenticated in the test context**, so the filter chain and controller see the `alice` identity. That **does not mean** Spring Security just received Alice's password, queried a user database, or performed a real HTTP login.

The processing model can be visualized as follows:

```mermaid
flowchart LR
    A["MockMvc.perform(request.with(...))"] --> B["RequestPostProcessor prepares the request"]
    B --> C["Spring Security filter chain"]
    C --> D["Checks authentication, authorization, CSRF"]
    D --> E["Controller or rejection response"]
```

**Important requirement:** the mechanism that injects the mocked `SecurityContext` into request processing requires Spring Security integration with `MockMvc`. In Spring Boot, `@AutoConfigureMockMvc` normally configures the application's filter chain automatically; when building `MockMvc` manually, you must apply `springSecurity()` or configure the appropriate filter. Adding `.with(user(...))` to a `MockMvc` instance that does not run the security filter **does not** prove that the endpoint is protected.

## 2. Classifying APIs by Scope of Impact

The methods below are commonly used members of `SecurityMockMvcRequestPostProcessors` (package `org.springframework.security.test.web.servlet.request`). They all appear inside `.with(...)`, but they do not simulate the same security step.

| Post-processor | Primary impact on the request | What does it NOT prove? |
| --- | --- | --- |
| `user("alice")`, `user(UserDetails)` | Creates a user identity with a mocked `Authentication`; customizable with `roles(...)`, `authorities(...)` | Does not verify passwords, `UserDetailsService`, or the real login flow |
| `anonymous()` | Represents an anonymous request, even if the test has a default identity | Does not simulate logging out or clearing a server-side login session |
| `authentication(authentication)` | Directly uses an `Authentication` object created by the test | Does not prove that object was produced by an actual authentication mechanism |
| `securityContext(context)` | Supplies a test-provided `SecurityContext` to the request | Does not by itself verify context persistence/restoration across an HTTP session lifecycle |
| `httpBasic(username, password)` | Adds the HTTP `Authorization: Basic ...` header | Does not authenticate by itself; requires the filter chain and HTTP Basic configuration to actually process the header |
| `csrf()` | Adds a valid CSRF token as supported by the test environment; provides `asHeader()`, `useInvalidToken()` | Does not replace real `CsrfFilter` verification; only meaningful when CSRF is enabled and applied to the request |
| `jwt()` | Prepares a mocked `JwtAuthenticationToken`, allowing claims and authorities to be specified | Does not verify the JWT signature, issuer, audience, or real token decoding pipeline |
| `opaqueToken()` | Prepares an authenticated opaque bearer token identity | Does not call a real introspection service |
| `oauth2Login()` | Simulates a user logged in via OAuth2 Login | Does not execute redirects, the authorization code flow, or token exchange with the provider |
| `oidcLogin()` | Simulates an OpenID Connect user and ID Token information | Does not prove the ID Token was signed and verified by the provider |
| `oauth2Client()` | Prepares OAuth2 authorized client data for the request | Does not verify access token issuance or refresh flows |
| `x509()` | Provides an X.509 certificate for the request to test certificate authentication | Does not verify the full TLS handshake or network infrastructure trust |

Two groups should be distinguished:

- **Simulating an authenticated state:** `user`, `authentication`, `securityContext`, `jwt`, `opaqueToken`, `oauth2Login`, `oidcLogin`. Suitable for testing **post-authentication access rules** based on principal, role, authority, or claim.
- **Providing input for a security mechanism to process:** `httpBasic` supplies the Basic header; `csrf` supplies the CSRF token. In these cases, the outcome also depends on the corresponding filter chain and security configuration.

`anonymous()` is a tool for testing behavior when **no login identity is present**; `oauth2Client()` supplies an OAuth2 client context and does not imply an authenticated user.

## 3. Setting Up MockMvc for Real Security Testing in a Servlet Application

For a Maven project, the test dependency is typically:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

In a Spring Boot application using `spring-boot-starter-security`, `MockMvc` can be injected as follows:

```java
@SpringBootTest
@AutoConfigureMockMvc
class DocumentSecurityTests {
    @Autowired MockMvc mockMvc;
}
```

If creating `MockMvc` with a builder to explicitly wire security into tests:

```java
@Autowired WebApplicationContext webContext;

MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(webContext)
        .apply(springSecurity())
        .build();
```

Static import for this configuration:

```java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
```

`springSecurity()` wires `FilterChainProxy` along with support for propagating the test `SecurityContext` into requests. When using only `standaloneSetup(controller)` without attaching the appropriate security filter, a test can still return `200` even though the endpoint should require authentication. Likewise, `@AutoConfigureMockMvc(addFilters = false)` removes servlet filters from test execution, so it is unsuitable for drawing conclusions about HTTP security.

**Single-call scope:** `.with(...)` applies only to the request built for that `perform(...)` call. It does not implicitly log in globally, modify users in the database, store browser tokens, or guarantee that the next request retains the same identity. A default identity can be configured with `MockMvcBuilders.defaultRequest(...)` across multiple requests, but that is a test harness choice, not a login session created in the system. Do not infer `SecurityContext` persistence across requests without separately testing the session and context repository mechanisms.

## 4. A Complete Example: Authentication, Roles, and CSRF

Suppose an application has an endpoint to read the current username and an endpoint to delete a document. The following configuration requires authentication to view the profile, the `ADMIN` role to delete, and enables HTTP Basic. CSRF remains enabled under Spring Security's default configuration.

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/documents/me").authenticated()
                .requestMatchers(HttpMethod.DELETE, "/api/documents/**").hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class DocumentController {
    @GetMapping("/api/documents/me")
    String currentUser(Authentication authentication) {
        return authentication.getName();
    }

    @DeleteMapping("/api/documents/{id}")
    ResponseEntity<Void> deleteDocument(@PathVariable long id) {
        return ResponseEntity.noContent().build();
    }
}
```

Here the delete controller is only an example and does not yet interact with a database. The tests use `@SpringBootTest` and `@AutoConfigureMockMvc` on an application containing these two components:

```java
@SpringBootTest
@AutoConfigureMockMvc
class DocumentSecurityTests {
    @Autowired MockMvc mockMvc;

    @Test
    void anonymousUserCannotReadProfile() throws Exception {
        mockMvc.perform(get("/api/documents/me").with(anonymous()))
            .andExpect(status().isUnauthorized()); // 401 with HTTP Basic
    }

    @Test
    void knownUserCanReadOwnIdentity() throws Exception {
        mockMvc.perform(get("/api/documents/me")
                    .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void ordinaryUserCannotDeleteEvenWithValidCsrf() throws Exception {
        mockMvc.perform(delete("/api/documents/42")
                    .with(user("alice").roles("USER"))
                    .with(csrf()))
            .andExpect(status().isForbidden()); // 403 due to missing ROLE_ADMIN
    }

    @Test
    void adminWithoutCsrfCannotDelete() throws Exception {
        mockMvc.perform(delete("/api/documents/42")
                    .with(user("admin").roles("ADMIN")))
            .andExpect(status().isForbidden()); // 403 due to CSRF
    }

    @Test
    void adminWithCsrfCanDelete() throws Exception {
        mockMvc.perform(delete("/api/documents/42")
                    .with(user("admin").roles("ADMIN"))
                    .with(csrf()))
            .andExpect(status().isNoContent()); // 204
    }
}
```

Commonly used imports for this example:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.Authentication;
import org.springframework.test.web.servlet.MockMvc;
```

Read the result matrix by **cause**, not just by HTTP status code:

| Request | Identity | CSRF | Expected result in the example |
| --- | --- | --- | --- |
| `GET /api/documents/me` | `anonymous()` | Not required | `401` because unauthenticated; HTTP Basic requires authentication |
| `GET /api/documents/me` | `user("alice")` | Not required | `200`, returns name `alice` |
| `DELETE /api/documents/42` | `USER` | Valid | `403` due to missing role |
| `DELETE /api/documents/42` | `ADMIN` | Missing | `403` due to CSRF |
| `DELETE /api/documents/42` | `ADMIN` | Valid | `204`, deletion permitted |

Status `401` is **not** a fixed outcome for every application receiving an anonymous request: if form login is configured, the request may receive a redirect to the login page (`302`); details also depend on the `AuthenticationEntryPoint`. The two `403` cases in the table have different causes, so change **one condition at a time** when isolating the rule under test.

## 5. `user`, `authentication`, `securityContext`, and `@WithMockUser`

### `user(...)`: concise choice for role/authority checks

```java
mockMvc.perform(get("/api/reports")
        .with(user("analyst").roles("REPORT_VIEWER")));

mockMvc.perform(get("/api/reports")
        .with(user("analyst")
                .authorities(new SimpleGrantedAuthority("reports:read"))));
```

`roles("REPORT_VIEWER")` creates the `ROLE_REPORT_VIEWER` authority following Spring Security conventions; **do not** include the `ROLE_` prefix in the value passed to `roles(...)`. Conversely, `authorities(...)` uses the exact string provided, so `hasRole("REPORT_VIEWER")` and `hasAuthority("reports:read")` are two distinct rules.

`user(UserDetails)` can supply a principal with custom fields when an endpoint reads user attributes, yet it is still **pre-populating an identity for testing**. It does not invoke a user-loading service or match passwords on that request.

### `authentication(...)` and `securityContext(...)`: fine-grained control

When a specific `Authentication` type is needed (for example, with a custom principal), you can construct it yourself and attach it to the request:

```java
Authentication auth = new TestingAuthenticationToken(
        "service-account", "unused", "ROLE_ADMIN");

mockMvc.perform(get("/api/documents/me").with(authentication(auth)))
       .andExpect(status().isOk())
       .andExpect(content().string("service-account"));
```

When a test needs multiple attributes inside a single `SecurityContext`:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(new UsernamePasswordAuthenticationToken(
        "operator", "unused",
        List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))));

mockMvc.perform(get("/api/documents/me").with(securityContext(context)))
       .andExpect(content().string("operator"));
```

These approaches are useful when testing logic that depends on the principal's type or properties. However, because the test supplied an `Authentication` directly, you cannot conclude that the real login endpoint produces that same `Authentication` type.

### Comparison with `@WithMockUser`

```java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void canReadWithAnnotation() throws Exception {
    mockMvc.perform(get("/api/documents/me"))
           .andExpect(content().string("alice"));
}
```

`@WithMockUser` prepares the `SecurityContext` at **test method or class scope** via the Spring Security Test execution listener. `.with(user(...))` prepares the identity at **single-request scope**. Choose the annotation when multiple requests in one test share the same identity; choose `.with(...)` when a single test compares multiple roles/anonymous access or overrides the identity per request. Both require proper integration so `MockMvc` can use the mocked context; neither tests actual password login.

## 6. Post-Processors That Supply Input to Filters: HTTP Basic and CSRF

### `httpBasic(...)` tests the header-based authentication path

```java
mockMvc.perform(get("/api/documents/me")
        .with(httpBasic("alice", "correct-password")))
       .andExpect(status().isOk());
```

Unlike `user(...)`, `httpBasic(...)` only encodes the username/password pair into an HTTP Basic header. A `200` result here **requires** the application to have HTTP Basic enabled and an `AuthenticationProvider`/`UserDetailsService` that accepts those credentials. If the password is wrong or the provider rejects it, the result is typically `401` under an HTTP Basic configuration. Use `user(...)` to test post-authentication authorization decisions; use `httpBasic(...)` to test the Basic authentication entry path through the filter chain.

### `csrf()` tests protection on state-changing requests

```java
// Valid token in a request parameter.
mockMvc.perform(post("/api/items").with(csrf()));

// Valid token in an HTTP header.
mockMvc.perform(post("/api/items").with(csrf().asHeader()));

// Intentionally invalid token to verify rejection.
mockMvc.perform(post("/api/items").with(csrf().useInvalidToken()))
       .andExpect(status().isForbidden());
```

Typically, Spring Security applies CSRF to potentially state-changing methods (`POST`, `PUT`, `PATCH`, `DELETE`) when enabled; safe methods such as `GET` do not require a token. `csrf()` does not assign a user identity and does not by itself allow a request to bypass role checks. If the application has disabled CSRF or excluded a path via a matcher, a test with an invalid token may **not** be blocked by CSRF; that outcome reflects the very configuration being verified.

## 7. JWT, Opaque Token, OAuth2 Login, and OIDC Identities

These APIs are especially useful when the goal is to test endpoints that enforce **authorization after a token or login has already been accepted**.

### JWT for OAuth2 Resource Server

Suppose an endpoint `/api/reports` is protected with `hasAuthority("SCOPE_reports.read")`, and the application has a corresponding `oauth2ResourceServer(...jwt...)` configuration:

```java
mockMvc.perform(get("/api/reports")
        .with(jwt()
            .jwt(token -> token.subject("alice")
                               .claim("tenant", "acme"))
            .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))))
       .andExpect(status().isOk());

mockMvc.perform(get("/api/reports")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.write"))))
       .andExpect(status().isForbidden());
```

In this test, `jwt()` places a pre-built `JwtAuthenticationToken` onto the request. It allows testing rules based on `Authentication`, scopes/authorities, and claims; it **does not** prove that a real incoming JWT string is decoded, signature-checked, or converted from scopes to authorities properly in production. If you need to test claim-to-authority conversion, test `JwtAuthenticationConverter` separately or test the bearer token flow through an appropriate decoder.

### Opaque token

```java
mockMvc.perform(get("/api/reports")
        .with(opaqueToken()
            .attributes(attributes -> attributes.put("sub", "alice"))
            .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))))
       .andExpect(status().isOk());
```

`opaqueToken()` simulates a principal authenticated via an opaque token; it does not contact an introspection server. When you need to test introspection failures, caching, or token validity, you must test the real authentication path with a test-configured introspector.

### OAuth2 Login and OIDC

```java
mockMvc.perform(get("/account")
        .with(oauth2Login()
            .attributes(attributes -> attributes.put("name", "Alice"))));

mockMvc.perform(get("/account")
        .with(oidcLogin()
            .idToken(token -> token.claim("email", "alice@example.test"))));
```

`oauth2Login()` prepares an `OAuth2AuthenticationToken` for a user logged in via OAuth2; `oidcLogin()` prepares an identity carrying OpenID Connect information. Both are well suited for testing controllers and access rules based on an OAuth2/OIDC principal. They do not verify provider redirects, callbacks, `authorization_code` handling, or real ID Token validation. If business logic relies on an OAuth2 authorized client to call another API, `oauth2Client()` supplies the client context for the request; token issuance/refresh flows must be tested separately when that is the goal.

**Configuration note:** the JWT/OAuth2/OIDC examples illustrate applications with matching endpoints and security configurations. You cannot drop them into a test whose application only configures HTTP Basic as in section 4 and expect the same outcome by default. A post-processor builds input for the request; **the application's actual rules** determine whether access is granted or denied.

## 8. When Are Tests Not Yet Trustworthy Enough?

A test using a request post-processor primarily answers the question: *"If a request carries this identity/authority and runs through the application's Spring Security configuration, does the system permit or deny it correctly?"* It does not necessarily answer: *"Can the user actually log in, is the token valid, or is the session protected?"*

| Symptom | Risk | How to add verification |
| --- | --- | --- |
| Every test uses `with(user("admin"))` | Unknown whether anonymous or under-privileged requests are rejected | Add `anonymous()` and insufficient-role cases |
| Only asserting `status().isForbidden()` for `POST`/`DELETE` | `403` may come from CSRF rather than authorization | Add `with(csrf())` to authorization tests; test missing/invalid CSRF separately |
| `MockMvc` does not run security filters | Controller responses can lead tests to false conclusions | Use `@AutoConfigureMockMvc` with filters enabled or `.apply(springSecurity())` |
| `jwt()` passes while real tokens fail | Decoder/validator/converter has not been tested | Test decoder, converter, or real Bearer requests through the filter separately |
| `httpBasic(...)` is rejected even though `user(...)` passes | Real authentication entry path is misconfigured or lacks valid accounts | Check `UserDetailsService`, `AuthenticationProvider`, password encoding, and filter |
| Endpoint has `@PreAuthorize` but test does not run method security | HTTP tests do not cover the full authorization policy | Enable `@EnableMethodSecurity` in the test context and test method logic too |
| One test sets multiple identities without controlling per-request scope | Easy to confuse which request uses which principal | Pass `.with(...)` explicitly on each `perform(...)` call |

In addition, Spring Security Test provides **result matchers** to assert post-processing state, such as `authenticated()` and `unauthenticated()` in `SecurityMockMvcResultMatchers`. Their job is to **verify** the outcome; they are not `RequestPostProcessor`s for **assigning** an identity. In this lesson, `status()` and `content()` are Spring MVC Test matchers.

### Servlet and Reactive Boundary

`SecurityMockMvcRequestPostProcessors` works with Servlet/`MockMvc`'s `MockHttpServletRequest`. For Reactive WebFlux, use `WebTestClient` and its dedicated mock configurers, such as `SecurityMockServerConfigurers.springSecurity()`, `mockUser()`, or `mockJwt()` inside `mutateWith(...)`. Do not copy `MockMvc`'s `.with(user(...))` to `WebTestClient`: the two APIs have different request models and testing suites.

## 9. Practical Workflow for Choosing a Post-Processor

1. **Identify what needs to be proven.** If it is *who is allowed access*, prefer `user()`, `anonymous()`, `jwt()`, or the matching principal type. If it is *whether HTTP Basic login works*, use `httpBasic()` with credentials recognized by the test provider.
2. **Run requests through the real security filter chain.** Ensure `MockMvc` has Spring Security configured properly while keeping relevant `authorizeHttpRequests`, CSRF, and method security rules active.
3. **Separate conditions.** Create cases for anonymous access, missing authority, sufficient authority, and missing/invalid/valid CSRF. Assert HTTP status along with response body or business side effects when needed.
4. **Do not equate mocking with external integration.** Write dedicated tests for `UserDetailsService`, JWT decoders, OAuth2/OIDC login flows, introspection, or TLS client certificates when the project must guarantee those behaviors.
5. **Match outcomes against the active configuration.** The same request may receive `401`, `302`, or `403` depending on the `AuthenticationEntryPoint`, CSRF, and how the application handles access denied.

Once you clearly understand **which post-processors pre-populate an identity and which only supply input data**, you can write Spring Security tests that are both fast and meaningful: accurately verifying the authentication, authorization, and HTTP protection boundaries that `MockMvc` actually exercises, while knowing when full integration tests are needed.
