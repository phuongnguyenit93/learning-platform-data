# Building Custom Post-Processors for Application Test Conventions

The built-in Spring Security Test request post-processors such as `user(...)`, `anonymous()`, `authentication(...)`, and `csrf()` cover most HTTP testing scenarios. However, real applications often have their own conventions: tenant headers, organization IDs, correlation IDs, domain principals, device info, or metadata that controllers and filters read. When multiple tests repeat the same setup for that data, you can build a **custom `RequestPostProcessor`** to encapsulate the fixture into a concise, consistent, and maintainable API.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module. Learners verify real authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. The focus here is how to build custom post-processors for your application's test conventions, compose them with built-in processors, control per-request scope, and avoid turning test fixtures into shortcuts that distort security behavior.

## 1. What Is a `RequestPostProcessor`?

`RequestPostProcessor` is a Spring MVC Test interface in package `org.springframework.test.web.servlet.request`. It takes a `MockHttpServletRequest` and returns the customized request before `MockMvc` executes it:

```java
package org.springframework.test.web.servlet.request;

public interface RequestPostProcessor {
    MockHttpServletRequest postProcessRequest(
            MockHttpServletRequest request);
}
```

Built-in post-processors such as `user(...)` and `csrf()` also implement this interface. They can add headers, parameters, cookies, request attributes, or security data used by Spring Security Test.

Apply a post-processor with `.with(...)`:

```java
mockMvc.perform(get("/api/reports")
        .with(customRequestPostProcessor()));
```

When `MockMvc` constructs a request, the post-processor is invoked to adjust the request before it enters the servlet filter chain and controller. This makes it the right extension point for setting up recurring test conventions.

```mermaid
flowchart LR
    A["MockMvc request builder"] --> B["Custom RequestPostProcessor"]
    B --> C["Prepared MockHttpServletRequest"]
    C --> D["Spring Security filter chain"]
    D --> E["Controller / exception handling"]
```

A post-processor is **not a filter** and does not replace Spring Security configuration. It prepares the test request; the filter chain and application still decide whether the request is permitted or denied.

## 2. When Should You Create a Custom Post-Processor?

Consider building a helper when multiple tests repeat the same setup steps:

- Every request for a tenant must send an `X-Tenant-ID` header per application convention.
- Controllers require a principal carrying `accountId`, `tenantId`, or custom domain attributes.
- Tests routinely need an authentication with a specific set of authorities.
- Internal APIs expect metadata such as `X-Client-Name` or `X-Correlation-ID`.
- A group of endpoints combines identity, tenant, and several default headers.

You do not need a custom post-processor for every single value. If only one test adds one header, `header(...)` or `.with(request -> ...)` may be enough. A custom post-processor becomes valuable when it names a **meaningful test convention** and removes repetitive setup code.

| Scenario | Suitable approach |
| --- | --- |
| A single request just adds a header | Use built-in helper or short lambda |
| Many tests send the tenant header | Create `tenantHeader(tenantId)` |
| Many tests need a standard user with roles | Wrap `user(username).roles(...)` in a helper |
| Controller needs a custom principal and authorities | Build the matching `Authentication` and attach `SecurityContext` |
| Need to test CSRF | Use built-in `csrf()`; do not rewrite it unless there is a custom convention |
| Need to test real login/session | Send credentials through the login filter and inspect the session; mock post-processors do not replace that flow |

## 3. Simple Post-Processor: Preparing a Header per Application Convention

Suppose reporting endpoints read the tenant from the `X-Tenant-ID` header. We create a small helper:

```java
package com.example.testsecurity;

import org.springframework.test.web.servlet.request.RequestPostProcessor;

public final class AppRequestPostProcessors {

    private AppRequestPostProcessors() {
    }

    public static RequestPostProcessor tenantHeader(String tenantId) {
        return request -> {
            request.setHeader("X-Tenant-ID", tenantId);
            return request;
        };
    }
}
```

In tests:

```java
mockMvc.perform(get("/api/reports")
        .with(AppRequestPostProcessors.tenantHeader("acme")))
    .andExpect(status().isOk());
```

`setHeader(...)` sets the header value on the mock request. When multiple headers are needed, add `setHeader(...)` calls inside the same processor or build a helper accepting a clear metadata structure.

Do not put complex business logic inside a post-processor. The example above only prepares HTTP input; the controller/filter must still check whether that header is valid and allowed for the current principal.

**Security note:** a client-supplied `X-Tenant-ID` header does not by itself become a trusted identity source. The application must verify that the requested tenant belongs to the authenticated user's scope or derive the tenant from a trusted source. The post-processor only helps tests produce headers consistently; it does not turn a header into proof of access rights.

## 4. Combining a Custom Post-Processor with Built-In `user(...)`

If the standard `UserDetails` principal is sufficient, you can delegate to Spring Security's built-in post-processor instead of building the authentication manually:

This is an extended variation of the helper in section 3. When placing it in a project, keep the methods in a single `AppRequestPostProcessors` class.

```java
package com.example.testsecurity;

import org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

public final class AppRequestPostProcessors {

    private AppRequestPostProcessors() {
    }

    public static RequestPostProcessor tenantHeader(String tenantId) {
        return request -> {
            request.setHeader("X-Tenant-ID", tenantId);
            return request;
        };
    }

    public static RequestPostProcessor tenantUser(
            String username, String tenantId, String... roles) {

        return request -> {
            request.setHeader("X-Tenant-ID", tenantId);
            return SecurityMockMvcRequestPostProcessors
                    .user(username)
                    .roles(roles)
                    .postProcessRequest(request);
        };
    }
}
```

Usage:

```java
mockMvc.perform(get("/api/reports")
        .with(AppRequestPostProcessors.tenantUser(
                "alice", "acme", "READER")))
    .andExpect(status().isOk());
```

The helper above encapsulates two conventions: the tenant header and a user with roles. It still uses Spring Security Test's standard principal creation, so it fits when controllers read ordinary usernames/authorities. If controllers require a custom domain principal, build a helper that produces that exact principal type as shown next.

Keep helpers in the test source set, such as `src/test/java`, so they never become production APIs or get misused as a real authentication mechanism.

## 5. Creating a Domain Principal and Attaching SecurityContext in the Post-Processor

Suppose the application has a controller that needs the principal's tenant. We create a domain principal implementing `java.security.Principal`:

```java
package com.example.security;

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

Now the custom post-processor can build an authenticated `Authentication` carrying the exact principal type and test-provided authorities:

```java
package com.example.testsecurity;

import java.util.Arrays;
import java.util.List;

import com.example.security.TenantPrincipal;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

public final class AppRequestPostProcessors {

    private AppRequestPostProcessors() {
    }

    public static RequestPostProcessor tenantHeader(String tenantId) {
        return request -> {
            request.setHeader("X-Tenant-ID", tenantId);
            return request;
        };
    }

    public static RequestPostProcessor tenantUser(
            String username, String tenantId, String... authorities) {

        return request -> {
            request.setHeader("X-Tenant-ID", tenantId);

            List<SimpleGrantedAuthority> granted = Arrays.stream(authorities)
                    .map(SimpleGrantedAuthority::new)
                    .toList();

            Authentication authentication =
                    UsernamePasswordAuthenticationToken.authenticated(
                            new TenantPrincipal(username, tenantId),
                            null,
                            granted
                    );

            SecurityContext context =
                    SecurityContextHolder.createEmptyContext();
            context.setAuthentication(authentication);

            return SecurityMockMvcRequestPostProcessors
                    .securityContext(context)
                    .postProcessRequest(request);
        };
    }
}
```

The post-processor creates the context **inside `postProcessRequest`**, so each invocation creates a fresh context. This avoids sharing a mutable `SecurityContext` across multiple test requests. The principal is `TenantPrincipal`, not `UserDetails`; thus controllers can accept it via `@AuthenticationPrincipal TenantPrincipal`.

In this example, authorities are passed verbatim. When a test calls `tenantUser("alice", "acme", "reports:read")`, the token holds authority `reports:read`. There is no automatic `ROLE_` prefixing like helpers using `user(...).roles(...)`.

## 6. Sample Application: Verifying Tenant, Principal, and Authorities

Suppose `GET /api/tenants/{tenantId}/reports` requires authority `reports:read`. The controller checks that the tenant in the URL matches both the principal's tenant and the request header.

Security configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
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
                .requestMatchers(
                    HttpMethod.GET,
                    "/api/tenants/*/reports"
                ).hasAuthority("reports:read")
                .requestMatchers(
                    HttpMethod.POST,
                    "/api/tenants/*/reports"
                ).hasAuthority("reports:publish")
                .anyRequest().denyAll())
            .build();
    }
}
```

Controller:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/api/tenants/{tenantId}/reports")
    ResponseEntity<String> reports(
            @PathVariable String tenantId,
            @RequestHeader("X-Tenant-ID") String requestedTenant,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            TenantPrincipal principal) {

        if (!tenantId.equals(principal.tenantId())
                || !tenantId.equals(requestedTenant)) {
            return ResponseEntity.status(HttpStatus.FORBIDDEN)
                    .body("tenant-forbidden");
        }

        return ResponseEntity.ok("reports-for-" + tenantId);
    }

    @PostMapping("/api/tenants/{tenantId}/reports")
    ResponseEntity<String> publishReports(
            @PathVariable String tenantId,
            @RequestHeader("X-Tenant-ID") String requestedTenant,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            TenantPrincipal principal) {

        if (!tenantId.equals(principal.tenantId())
                || !tenantId.equals(requestedTenant)) {
            return ResponseEntity.status(HttpStatus.FORBIDDEN)
                    .body("tenant-forbidden");
        }

        return ResponseEntity.status(HttpStatus.CREATED)
                .body("published-for-" + tenantId);
    }
}
```

The controller uses the principal to check the authenticated identity against the requested tenant. The header is validated as part of the request convention, yet the header itself grants no permissions; the authorization filter chain requires `reports:read` for GET and `reports:publish` for POST before the controller runs.

## 7. Testing with the Custom Helper

The tests below use `tenantUser(...)` to build consistent identities and headers:

```java
import static com.example.testsecurity.AppRequestPostProcessors.tenantUser;
import static com.example.testsecurity.AppRequestPostProcessors.tenantHeader;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TenantRequestPostProcessorTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void readerCanReadOwnTenantReports() throws Exception {
        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(tenantUser("alice", "acme", "reports:read")))
            .andExpect(status().isOk())
            .andExpect(content().string("reports-for-acme"));
    }

    @Test
    void missingAuthorityIsRejectedBySecurity() throws Exception {
        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(tenantUser("alice", "acme", "reports:write")))
            .andExpect(status().isForbidden());
    }

    @Test
    void principalFromAnotherTenantIsRejectedByController()
            throws Exception {
        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(tenantUser("alice", "other", "reports:read")))
            .andExpect(status().isForbidden())
            .andExpect(content().string("tenant-forbidden"));
    }

    @Test
    void requestHeaderCanBeOverriddenForNegativeCase() throws Exception {
        mockMvc.perform(get("/api/tenants/acme/reports")
                .with(tenantUser("alice", "acme", "reports:read"))
                .with(tenantHeader("other")))
            .andExpect(status().isForbidden())
            .andExpect(content().string("tenant-forbidden"));
    }
}
```

Inspect results by processing layer:

| Test case | Principal | Authority | URL / principal / header tenant | Result |
| --- | --- | --- | --- | --- |
| Read matching tenant | Alice / `acme` | `reports:read` | `acme / acme / acme` | `200` |
| Missing authority | Alice / `acme` | `reports:write` | `acme / acme / acme` | `403` from filter chain |
| Principal from another tenant | Alice / `other` | `reports:read` | `acme / other / other` | `403` from controller |
| Overridden header | Alice / `acme` | `reports:read` | `acme / acme / other` | `403` from controller |

The missing-authority test is blocked by the filter chain before the controller runs. The two tenant-mismatch tests hold sufficient authority, so they enter the controller and are rejected by business rules. Separating cases like this clarifies exactly what data the post-processor prepares and which layer makes each decision.

## 8. Combining Custom Post-Processors with `csrf()` and Built-In Helpers

Do not reimplement capabilities already provided by Spring Security Test. For example, if a `POST` endpoint requires tenant, principal, and CSRF, combine your custom helper with `csrf()`:

```java
import static com.example.testsecurity.AppRequestPostProcessors.tenantUser;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mockMvc.perform(post("/api/tenants/acme/reports")
        .with(tenantUser("admin", "acme",
                "reports:publish"))
        .with(csrf()))
    .andExpect(status().isCreated())
    .andExpect(content().string("published-for-acme"));
```

Here the custom helper sets principal, authorities, and the tenant header; `csrf()` adds a valid CSRF token. Both post-processors have distinct responsibilities, so they compose cleanly on the same request.

To test a CSRF failure, keep a sufficiently privileged principal and omit `csrf()` or use `csrf().useInvalidToken()`. To test missing authorization, provide a valid CSRF token so `403` truly comes from the authorization rule.

Avoid embedding CSRF inside `tenantUser(...)` if only some endpoints require a token. Composing independent concerns at the call site makes it clear which requests require CSRF protection.

## 9. Combining Post-Processors via Composition

A custom post-processor can invoke another post-processor inside `postProcessRequest`. This is helpful when an application convention involves multiple preparation steps:

```java
public static RequestPostProcessor readerInTenant(
        String username, String tenantId) {

    return request -> {
        request.setHeader("X-Tenant-ID", tenantId);

        return SecurityMockMvcRequestPostProcessors
                .user(username)
                .roles("READER")
                .postProcessRequest(request);
    };
}
```

This helper lives in the same `AppRequestPostProcessors` class and needs the same `SecurityMockMvcRequestPostProcessors` and `RequestPostProcessor` imports as previous examples.

In this example, the helper wraps `user(username).roles("READER")` and adds the header. The underlying post-processor remains responsible for creating the authentication per Spring Security Test conventions.

You can also create a general utility to compose multiple post-processors:

```java
public static RequestPostProcessor compose(
        RequestPostProcessor... processors) {

    return request -> {
        var result = request;
        for (RequestPostProcessor processor : processors) {
            result = processor.postProcessRequest(result);
        }
        return result;
    };
}
```

Usage:

```java
mockMvc.perform(get("/api/reports")
        .with(compose(
                tenantHeader("acme"),
                user("alice").roles("READER"))))
    .andExpect(status().isOk());
```

`compose(...)` applies post-processors in the order passed. Order matters if two processors write the same header, parameter, or attribute; a later processor may overwrite an earlier value if using setter APIs. Only introduce a composition helper when it makes test conventions more readable; otherwise, multiple explicit `.with(...)` calls are usually more transparent.

## 10. Guidelines for Designing Maintainable Post-Processors

A good test helper preserves these properties:

1. **Intent-revealing names:** `tenantUser(...)` is clearer than `setup1(...)`.
2. **Fresh data per request:** never share a mutable `SecurityContext` across calls.
3. **Focused responsibilities:** identity, tenant header, and CSRF are separate concerns; combine them only when the convention genuinely needs it.
4. **Explicit authorities:** distinguish `roles("ADMIN")` producing `ROLE_ADMIN` from `authorities("reports:read")` keeping the exact permission string.
5. **No hidden privileges:** helpers should never secretly add `ROLE_ADMIN` or bypass authorization just to make tests pass.
6. **Live in the test source set:** avoid packaging test fixtures as production authentication mechanisms.
7. **Do not obscure inputs:** helper parameters should make clear which username, tenant, and authorities are used.
8. **Reuse standard APIs whenever possible:** `csrf()`, `anonymous()`, `jwt()`, and `oauth2Login()` already handle specialized scenarios better than handwritten replacements.

An overly generic helper full of booleans like `admin=true`, `anonymous=false`, `csrf=true` is hard to read and invites invalid combinations. Prefer small factories whose names communicate the test's intent.

## 11. Scope and Limitations of Custom Post-Processors

A custom `RequestPostProcessor` only modifies `MockHttpServletRequest` while building a test request. It does not:

- Call `AuthenticationManager` or verify passwords.
- Create accounts in a database or invoke `UserDetailsService` unless the helper explicitly does so (usually discouraged).
- Save `SecurityContext` into a session for automatic restoration on the next request.
- Perform JWT signature validation, OAuth2 redirects/code exchange, or OIDC ID Token verification.
- Replace filters, authorization rules, CSRF protection, or controllers.
- Turn client-sent headers into trusted data.

To test real login/session flows, send credentials through the login filter, capture `MockHttpSession`, and resend it on the subsequent request. To test real JWTs, send a Bearer token through the filter chain with an appropriate decoder/validator. Custom post-processors excel at testing controllers and authorization once an identity has been prepared.

## 12. Servlet and Reactive Boundary

`RequestPostProcessor` and `MockHttpServletRequest` belong to Spring MVC Test/Servlet. In WebFlux, tests use `WebTestClient` and `SecurityMockServerConfigurers` mechanisms via `mutateWith(...)`. Do not pass custom `MockMvc` processors to `WebTestClient`.

Reactive example using built-in configurers:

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

If a Reactive application has custom tenant conventions, build helpers compatible with `WebTestClient` APIs or an `ExchangeFilterFunction`/configurer suited to that goal. Keep a clear boundary between preparing HTTP request inputs and populating the security context into the Reactor Context. Do not reuse code that mutates `MockHttpServletRequest` in a Reactive environment.

## 13. Exercise: Designing a Post-Processor for an API Convention

Suppose `GET /api/tenants/{tenantId}/invoices` requires the `invoice:read` authority and the `X-Tenant-ID` header must match the principal's tenant. Build a helper `invoiceReader(username, tenantId)` and write test cases where:

1. Principal Alice, tenant `north`, with `invoice:read` and header `north`: request is permitted.
2. Principal Alice with `invoice:write`: request is rejected by the filter chain.
3. Principal Alice belonging to tenant `south` while the URL asks for `north`: controller rejects it.
4. Principal with the right tenant but header overridden to `south`: controller rejects it.
5. Use `anonymous()` to confirm the tenant header does not by itself authenticate the request.
6. For a POST endpoint, pair the helper with `csrf()`; test missing/invalid tokens separately.
7. Reuse the same `RequestPostProcessor` instance across two requests and verify each request receives a fresh context per the helper's implementation.

Once finished, explain **which header**, **which principal type**, **which authorities**, **which context**, and **which request** the helper prepares. A well-designed custom post-processor lets tests express application conventions concisely and consistently, while still letting the Spring Security filter chain and business logic decide whether each request is permitted or denied.
