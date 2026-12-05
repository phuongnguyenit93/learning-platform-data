# `opaqueToken()` Creates `BearerTokenAuthentication` for `MockMvc`

## 1. When an endpoint receives an opaque bearer token

A Spring Security Resource Server application can receive access tokens in either JWT or opaque token format. With JWT, the resource server typically verifies the signature and claims using a `JwtDecoder`. With an opaque token, the token is usually a string that does not carry directly readable claims; the resource server queries an **introspection endpoint** or an `OpaqueTokenIntrospector` to determine whether the token is still valid and obtain the corresponding principal/attributes/authorities.

When testing a controller or authorization rule, we usually already know the identity and permissions to simulate. There is no need to call an introspection server for every test just to check whether an endpoint allows `SCOPE_message:read`. Spring Security Test provides the `opaqueToken()` request post-processor for `MockMvc`; it prepares a `BearerTokenAuthentication` along with a mocked principal and authorities for the request.

In the **SPRING_SECURITY_TESTING** module, the goal is to verify real authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. This lesson focuses on `opaqueToken()` in MockMvc: how to create an opaque-token principal, customize attributes/authorities, test allowed/denied requests, and distinguish authorization tests from runtime introspection testing.

After this lesson, you will be able to:

- Explain how `opaqueToken()` creates a `BearerTokenAuthentication` for a mock request.
- Use `attributes(...)` to provide the subject, tenant, or claims that a controller needs to read.
- Use `authorities(...)` to test `SCOPE_*` permissions or custom authorities.
- Distinguish `opaqueToken()` from `jwt()`, `@WithMockUser`, and `authentication(...)`.
- Test `200`, `401`, and `403` through `MockMvc` and the security filter chain.
- Write dedicated tests for `OpaqueTokenIntrospector` and the bearer-token runtime flow when you need to verify that a token is actually introspected.

## 2. Which authentication does `opaqueToken()` place on the request?

`SecurityMockMvcRequestPostProcessors.opaqueToken()` creates an authentication suitable for Resource Server opaque-token support: `BearerTokenAuthentication`. Its principal implements `OAuth2AuthenticatedPrincipal`, which holds attributes and authorities. Therefore, a controller can read the principal via `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`, or security code can inspect `Authentication`/authorities just as when receiving an authenticated opaque token.

```mermaid
flowchart TD
    A[MockMvc request] --> B[.with(opaqueToken())]
    B --> C[Mocked OAuth2AuthenticatedPrincipal]
    C --> D[Attributes + authorities]
    D --> E[BearerTokenAuthentication]
    E --> F[Request SecurityContext]
    F --> G[Authorization rules]
    G --> H[Controller / service]
```

This helper is used to **pre-supply an authentication result** for a mock request. It does not call an introspection endpoint and does not verify a real opaque token string. This is an important point when interpreting results: a test can prove that an endpoint correctly handles a `BearerTokenAuthentication` with the chosen attributes/authorities, but it does not prove that the introspection server works.

### Data types to distinguish

| Component | Role | Example |
| --- | --- | --- |
| Opaque access token | Bearer token string sent by the client in the HTTP header | `Authorization: Bearer opaque-value` |
| `OpaqueTokenIntrospector` | Validates the token and returns an authenticated principal | `OAuth2AuthenticatedPrincipal` |
| `OAuth2AuthenticatedPrincipal` | Principal with name, attributes, and authorities | `sub=alice`, `tenant_id=tenant-a` |
| `BearerTokenAuthentication` | Authentication created by the Resource Server after introspection | Principal + access token + authorities |
| `opaqueToken()` | Helper that creates a mocked authentication in MockMvc | Does not call the introspection server |

## 3. Setting up dependencies and the security filter chain

In a Spring Boot Servlet application using an opaque-token Resource Server, the dependencies are typically:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

A minimal `SecurityFilterChain` can configure opaque-token support as follows:

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            OpaqueTokenIntrospector introspector) throws Exception {

        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().permitAll())
                .oauth2ResourceServer(resourceServer -> resourceServer
                        .opaqueToken(opaque -> opaque.introspector(introspector)))
                .build();
    }
}
```

In production, `OpaqueTokenIntrospector` can be configured from an issuer/introspection URI and client credentials. In runtime integration tests, we can replace this bean with a test double. When using `opaqueToken()` to test authorization, the request post-processor prepares the authentication directly; token introspection is not needed just to supply a principal for the mock request.

## 4. Using `opaqueToken()` for a simple request

For an endpoint that only requires a bearer authentication and the helper's default authority, the test can be written concisely:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void opaqueBearerCanAccessProtectedEndpoint() throws Exception {
    mvc.perform(get("/api/messages").with(opaqueToken()))
            .andExpect(status().isOk());
}
```

This is how you test an endpoint that requires an authenticated user. If the endpoint also requires a specific scope, provide the corresponding authority explicitly so the test does not depend on the helper's default value.

`opaqueToken()` is statically imported from `SecurityMockMvcRequestPostProcessors`. It is a `RequestPostProcessor`, so it is passed into `.with(...)` on the MockMvc request builder.

## 5. Customizing principal attributes

Opaque token introspection typically returns attributes such as `sub`, `client_id`, `tenant_id`, `scope`, or claims defined by the authorization server. When a controller reads those attributes, use `attributes(...)` to build the appropriate principal.

For example, an endpoint that reads the subject and tenant:

```java
package com.example.security;

import java.util.Map;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class MessageController {

    @GetMapping("/api/messages")
    public Map<String, String> messages(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Map.of(
                "subject", principal.getAttribute("sub"),
                "tenant", principal.getAttribute("tenant_id"));
    }
}
```

Test providing attributes:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void principalAttributesAreAvailableToController() throws Exception {
    mvc.perform(get("/api/messages")
            .with(opaqueToken().attributes(attributes -> {
                attributes.put("sub", "alice");
                attributes.put("tenant_id", "tenant-a");
                attributes.put("client_id", "billing-client");
            })))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"))
            .andExpect(jsonPath("$.tenant").value("tenant-a"));
}
```

`attributes(...)` accepts a consumer that operates on the principal's attributes map. Be sure to provide the exact names and data types that the controller, converter, or policy reads. If production expects `tenant_id` to be a string but the test passes an object of a different type, the test may fail to represent the runtime contract accurately.

## 6. Customizing authorities for authorization

With an opaque-token Resource Server, authorities are typically created from introspection attributes or a custom mapper. A common convention is that the `message:read` scope is represented as the `SCOPE_message:read` authority.

If an endpoint uses:

```java
@PreAuthorize("hasAuthority('SCOPE_message:read')")
public List<Message> readMessages() {
    // ...
}
```

then the test should grant the corresponding authority:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void scopeMessageReadAllowsAccess() throws Exception {
    mvc.perform(get("/api/messages")
            .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_message:read"))))
            .andExpect(status().isOk());
}
```

When a test needs multiple authorities, pass a collection or multiple `GrantedAuthority` instances according to the overload provided by the API. For example:

```java
.with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_message:read"),
        new SimpleGrantedAuthority("invoice:read")))
```

Authorities are compared by exact string match. `SCOPE_message:read`, `message:read`, and `ROLE_MESSAGE_READER` are different authorities. `hasRole('MESSAGE_READER')` checks `ROLE_MESSAGE_READER` by default and does not automatically match a scope.

### Attributes and authorities are two separate parts

`attributes(...)` describes the principal data; `authorities(...)` determines the permissions that the `Authentication` carries. Setting the `scope` attribute to `message:read` should not be assumed to make every test helper automatically run the production converter to derive `SCOPE_message:read`. When the goal is to test authorization, grant the authority explicitly. When the goal is to test mapping attributes to authorities, test the mapper/converter separately or go through the runtime introspector/provider flow.

## 7. Complete example: checking scope and tenant

Suppose an endpoint only allows a principal that has the `SCOPE_invoice:read` scope and a `tenant_id` matching the tenant in the URL. The tenant-checking component:

```java
package com.example.security;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.stereotype.Component;

@Component("opaqueTenantPolicy")
public class OpaqueTenantPolicy {

    public boolean matches(Authentication authentication, String requestedTenant) {
        if (!(authentication instanceof BearerTokenAuthentication bearer)) {
            return false;
        }
        String tenantId = bearer.getTokenAttributes().get("tenant_id") instanceof String value
                ? value : null;
        return tenantId != null && tenantId.equals(requestedTenant);
    }
}
```

Controller:

```java
package com.example.security;

import java.util.Map;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.parameters.P;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tenants")
public class InvoiceController {

    @GetMapping("/{tenantId}/invoices")
    @PreAuthorize("hasAuthority('SCOPE_invoice:read') and "
            + "@opaqueTenantPolicy.matches(authentication, #tenantId)")
    public Map<String, String> invoices(
            @PathVariable("tenantId") @P("tenantId") String tenantId,
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Map.of("tenantId", tenantId,
                "subject", principal.getAttribute("sub"));
    }
}
```

Tests for the allowed, missing-scope, and wrong-tenant cases:

```java
package com.example.security;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OpaqueInvoiceAuthorizationTests {

    @Autowired
    MockMvc mvc;

    @Test
    void validScopeAndTenantAreAllowed() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices")
                .with(opaqueToken()
                        .attributes(attrs -> {
                            attrs.put("sub", "alice");
                            attrs.put("tenant_id", "tenant-a");
                        })
                        .authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.subject").value("alice"));
    }

    @Test
    void missingScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices")
                .with(opaqueToken()
                        .attributes(attrs -> {
                            attrs.put("sub", "alice");
                            attrs.put("tenant_id", "tenant-a");
                        })
                        .authorities()))
                .andExpect(status().isForbidden());
    }

    @Test
    void wrongTenantIsForbidden() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices")
                .with(opaqueToken()
                        .attributes(attrs -> {
                            attrs.put("sub", "bob");
                            attrs.put("tenant_id", "tenant-b");
                        })
                        .authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))))
                .andExpect(status().isForbidden());
    }
}
```

The tests above assume `@EnableMethodSecurity`, `SecurityFilterChain`, and the controller/policy are loaded. `SimpleGrantedAuthority` needs to be imported. The missing-scope case uses an already-created authentication without the authority, so it returns `403`; the wrong-tenant case has the right scope, but the policy denies access. If a request has no bearer authentication, the Resource Server's entry point typically returns `401`.

## 8. Comparing `opaqueToken()`, `jwt()`, `@WithMockUser`, and `authentication()`

| Tool | Simulated Authentication | Typical Principal | When to use |
| --- | --- | --- | --- |
| `opaqueToken()` | `BearerTokenAuthentication` | `OAuth2AuthenticatedPrincipal` | Application receives opaque bearer tokens and code reads token attributes/principal |
| `jwt()` | `JwtAuthenticationToken` | `Jwt` | Application uses a JWT Resource Server and reads JWT claims |
| `@WithMockUser` | `UsernamePasswordAuthenticationToken` | Mock `UserDetails` | Only a simple username and roles/authorities are needed |
| `.with(authentication(auth))` | The exact authentication passed by the test | Depends on the created token | Need to test a specific subtype or custom principal |

Do not replace `opaqueToken()` with `jwt()` just because both are bearer tokens. An opaque-token Resource Server typically provides `BearerTokenAuthentication`; a JWT Resource Server typically provides `JwtAuthenticationToken`. If a controller casts to `Jwt` while production uses opaque tokens, the code can fail in production even though the `jwt()` test passes. Conversely, if the code needs `OAuth2AuthenticatedPrincipal` or `BearerTokenAuthentication`, use the matching helper.

## 9. `opaqueToken()` does not test runtime introspection

This is the most important limitation in this lesson. The `opaqueToken()` request post-processor creates an authentication for the mock request; it does not send an HTTP `Authorization: Bearer ...` header through `BearerTokenAuthenticationFilter` to call `OpaqueTokenIntrospector`. Therefore, it does not verify:

- Whether the token is active.
- Whether the introspection endpoint responds properly or is reachable.
- Whether the client credentials used to call introspection are valid.
- Whether claims returned from introspection are mapped properly by the production introspector/mapper.
- Whether expired, revoked, or under-scoped tokens are rejected in the runtime flow.

If you want to test `OpaqueTokenIntrospector`, write a direct unit test for the implementation/mapper. If you want to verify that the filter chain invokes the introspector, send a bearer header in `MockMvc` and provide an introspector test double.

### 9.1. Testing `OpaqueTokenIntrospector` separately

A custom introspector implementation can be tested like a regular bean/service:

```java
@Test
void introspectorMapsActiveTokenToPrincipal() {
    OAuth2AuthenticatedPrincipal principal = introspector.introspect("opaque-test-token");

    assertThat(principal.getName()).isEqualTo("alice");
    assertThat(principal.getAttribute("tenant_id")).isEqualTo("tenant-a");
    assertThat(principal.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("SCOPE_invoice:read");
}
```

This test requires importing `OAuth2AuthenticatedPrincipal`, `GrantedAuthority`, and AssertJ. It verifies the introspector's output without necessarily calling an HTTP endpoint. Add cases for inactive/unknown tokens and verify that the implementation throws `BadOpaqueTokenException` per Spring Security's contract.

### 9.2. Testing a bearer token through the filter chain with an introspector test double

To verify the runtime path, configure an `OpaqueTokenIntrospector` test double that returns a fixed principal:

```java
@TestConfiguration
class OpaqueTokenTestConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector() {
        return token -> {
            if (!token.equals("opaque-test-token")) {
                throw new BadOpaqueTokenException("Invalid token");
            }

            Map<String, Object> attributes = Map.of(
                    "sub", "alice",
                    "tenant_id", "tenant-a");
            Collection<GrantedAuthority> authorities = List.of(
                    new SimpleGrantedAuthority("SCOPE_invoice:read"));

            return new DefaultOAuth2AuthenticatedPrincipal(
                    "alice", attributes, authorities);
        };
    }
}
```

When `SecurityFilterChain` receives this introspector bean, the test sends a real bearer token header through MockMvc:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(OpaqueTokenTestConfiguration.class)
class OpaqueTokenRuntimeTests {

    @Autowired
    MockMvc mvc;

    @Test
    void bearerHeaderUsesIntrospector() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-test-token"))
                .andExpect(status().isOk());
    }

    @Test
    void invalidTokenIsUnauthorized() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices")
                .header(HttpHeaders.AUTHORIZATION, "Bearer invalid-token"))
                .andExpect(status().isUnauthorized());
    }
}
```

This snippet requires importing `OpaqueTokenIntrospector`, `BadOpaqueTokenException`, `DefaultOAuth2AuthenticatedPrincipal`, `OAuth2AuthenticatedPrincipal`, `GrantedAuthority`, `Collection`, `List`, `Map`, `HttpHeaders`, `@TestConfiguration`, `@Bean`, `@Import`, `MockMvc`, and the matchers. The `SecurityFilterChain` configuration must use `.opaqueToken(opaque -> opaque.introspector(introspector))` or automatically pick up the introspector bean per the application's configuration. This test goes through the bearer filter, authentication provider, and introspector test double; it verifies runtime wiring, though it does not call a real authorization server.

To test real introspection communication, use a test server or a dedicated identity provider environment with test credentials. Never put production client secrets into tests or logs.

## 10. Common errors

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Controller does not receive `OAuth2AuthenticatedPrincipal` | Test uses `@WithMockUser` or `jwt()`, creating the wrong principal type | Use `opaqueToken()` or an appropriate `BearerTokenAuthentication` |
| `hasAuthority('SCOPE_invoice:read')` is denied | Authorities were not granted or have the wrong prefix/string | Use `.authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))` |
| `tenant_id` attribute returns `null` | Test did not configure the attribute or used the wrong claim name | Use `.attributes(attrs -> attrs.put("tenant_id", ...))` |
| `opaqueToken()` test passes, but real token returns `401` | The helper bypasses runtime introspection | Test `OpaqueTokenIntrospector` and the bearer filter chain separately |
| Wrong token is still accepted in test helper | `opaqueToken()` does not receive/validate a real token value | Use a bearer header with an introspector test double to test runtime |
| `jwt()` test passes, but production opaque token fails with principal type error | The two helpers create different authentication subtypes | Use `opaqueToken()` for an opaque-token resource server |
| Request returns `403` | Token is simulated/authenticated, but lacks permission or has wrong tenant | Check authorities, attributes, and policy |
| Request returns `401` | Missing authentication or introspector rejected the token | Check the bearer header and introspection result |

When debugging, check in order: which helper the request uses; whether `Authentication` is a `BearerTokenAuthentication`; whether the principal has the required attributes; whether the authorities match the exact strings; and whether the policy compares a different tenant or scope. Do not infer that introspection works based solely on a test using `opaqueToken()`.

## 11. Practice exercises

For the `GET /api/tenants/{tenantId}/invoices` endpoint, complete the following cases:

1. Use `opaqueToken()` with `sub=alice`, `tenant_id=tenant-a`, and `SCOPE_invoice:read`; requests to `tenant-a` are allowed.
2. Keep the principal but omit the authority; the request returns `403`.
3. Keep the authority but change `tenant_id` to `tenant-b`; requests to `tenant-a` return `403`.
4. Add an assertion verifying that the controller receives an `OAuth2AuthenticatedPrincipal` and reads `sub` properly.
5. Write a unit test for an introspector mapping attributes to authorities.
6. Replace the introspector with a test double and send `Authorization: Bearer opaque-test-token` via MockMvc; verify that the runtime filter chain invokes the introspector.
7. Have the introspector reject an invalid token and verify that the entry point returns `401`.
8. Compare the result when using `jwt()` or `@WithMockUser` to observe the difference in authentication/principal type.

### Self-assessment questions

- Which `Authentication` type does `opaqueToken()` create, and which interface does its principal implement?
- Why are `attributes(...)` and `authorities(...)` two separate configurations?
- What does a test using `opaqueToken()` prove about authorization, and what does it not prove about introspection?
- When should you use `opaqueToken()` instead of `jwt()`?
- How do you verify that `BearerTokenAuthenticationFilter` and `OpaqueTokenIntrospector` are called in the runtime path?
- Why is a token missing from a fixture different from an existing token that lacks an authority?

## References

- [Spring Security — Testing OAuth 2.0 Opaque Token](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — MockMvc Request Post Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html)
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)

`opaqueToken()` is the right choice when you need to test a request as if the Resource Server had introspected an opaque token and created a `BearerTokenAuthentication`. Configure attributes and authorities to match the contract used by your endpoint. When you need to prove that a token is actually introspected, test `OpaqueTokenIntrospector` and send a bearer header through the filter chain; these two test layers complement each other.
