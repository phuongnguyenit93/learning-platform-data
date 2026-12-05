# Checking Permissions and Accessing Token Attributes in Controllers

## 1. What does a controller receive after an opaque token is authenticated?

An opaque access token is typically just a string that does not contain directly readable claims. When the Resource Server authenticates the token via `OpaqueTokenIntrospector`, Spring Security receives an authenticated principal containing a principal name, attributes, and authorities. These components are placed into a `BearerTokenAuthentication` and stored in the `SecurityContext` for the current request.

Controllers can read the principal to obtain information verified by introspection, such as `sub`, `user_id`, `tenant_id`, or `client_id`. Authorization policies can use authorities like `SCOPE_invoice:read` to check the action, while also comparing `tenant_id` in the principal against the resource's tenant.

In the **SPRING_SECURITY_TESTING** module, we verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on two things in controllers: **reading token attributes from the principal** and **checking access permissions by scope and tenant**. Examples use `MockMvc` with `opaqueToken()` to supply a mocked principal with a deterministic structure.

After this lesson, you will be able to:

- Explain the relationship between `BearerTokenAuthentication`, `OAuth2AuthenticatedPrincipal`, attributes, and authorities.
- Read the principal in a controller using `@AuthenticationPrincipal`.
- Read attributes directly from `BearerTokenAuthentication#getTokenAttributes()` when needed.
- Combine `hasAuthority(...)` with a tenant-checking policy inside `@PreAuthorize`.
- Write `200`, `401`, and `403` cases for valid scope, missing scope, missing claim, and mismatched tenant.
- Distinguish data verified by introspection from data sent by the client in the URL, headers, or body.

## 2. Principal, attributes, and authorities are three distinct parts

When an opaque token is introspected successfully, `OpaqueTokenIntrospector` returns an `OAuth2AuthenticatedPrincipal`. The Resource Server uses this principal to create a `BearerTokenAuthentication`.

```mermaid
flowchart TD
    A[Opaque bearer token] --> B[OpaqueTokenIntrospector]
    B --> C[OAuth2AuthenticatedPrincipal]
    C --> D[Principal name]
    C --> E[Token attributes]
    C --> F[Granted authorities]
    D --> G[BearerTokenAuthentication]
    E --> G
    F --> G
    G --> H[SecurityContext]
    H --> I[Authorization policy]
    I --> J[Controller reads principal/attributes]
```

| Component | Common API | Meaning |
| --- | --- | --- |
| Principal name | `principal.getName()` or `authentication.getName()` | Identifier name provided by the introspector; often based on `sub`, depending on implementation |
| Token attributes | `principal.getAttribute("tenant_id")` or `authentication.getTokenAttributes().get("tenant_id")` | Claims/attributes returned by introspection |
| Authorities | `authentication.getAuthorities()` | Permissions used for `hasAuthority`, `hasRole`, and authorization rules |
| Opaque access token | `authentication.getToken()` | Access token object, not an attributes map |

Do not confuse `getToken()` with `getTokenAttributes()`. When a controller needs `tenant_id`, read it from the principal or token attributes. Do not attempt to parse an opaque token string like a JWT; an opaque token has no public claim structure for a controller to decode on its own.

### Principal name is not necessarily `sub`

Many introspection responses use `sub` as the subject, but `OAuth2AuthenticatedPrincipal#getName()` is a naming contract provided by the principal implementation. A custom `OpaqueTokenIntrospector` may pick `username`, `user_name`, or another identifier. Controllers should rely on the contract the application configures and tests, rather than assuming `getName()` always equals `sub`.

## 3. Reading token attributes in a controller

Suppose a profile endpoint needs to return the principal name along with the verified tenant. It can accept `OAuth2AuthenticatedPrincipal` via `@AuthenticationPrincipal`:

```java
package com.example.api;

import java.util.Map;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {

    @GetMapping("/api/profile")
    public Map<String, String> profile(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        Object tenantValue = principal.getAttribute("tenant_id");
        if (!(tenantValue instanceof String tenantId)) {
            throw new IllegalStateException(
                    "Principal does not have a verified string tenant_id");
        }

        return Map.of(
                "subject", principal.getName(),
                "tenantId", tenantId);
    }
}
```

`@AuthenticationPrincipal` extracts the principal from the current `Authentication`. For opaque tokens, the appropriate type is typically `OAuth2AuthenticatedPrincipal`. The code checks the attribute's type before using it to avoid blind casting. In a real API, a missing claim error can be mapped to an authentication/authorization error per application policy rather than throwing `IllegalStateException`; the example here highlights the required data contract.

### 3.1. Receiving `BearerTokenAuthentication` directly

If a controller needs to read multiple token attributes or verify a specific authentication type, it can accept `BearerTokenAuthentication`:

```java
package com.example.api;

import java.util.Map;

import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TokenInfoController {

    @GetMapping("/api/token-info")
    public Map<String, Object> tokenInfo(
            BearerTokenAuthentication authentication) {
        return Map.of(
                "name", authentication.getName(),
                "tenantId", authentication.getTokenAttributes().get("tenant_id"),
                "clientId", authentication.getTokenAttributes().get("client_id"));
    }
}
```

`BearerTokenAuthentication` implements `Authentication`/`Principal`, so Spring MVC can supply the corresponding principal object to the controller parameter. This approach couples the controller to the concrete opaque-bearer authentication type. If you prefer the controller to depend on the principal abstraction, `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` is generally more flexible.

Do not return all token attributes to the client as debug output. Introspection responses may contain internal data, user identifiers, or metadata that should not be exposed publicly. Return only the fields the API actually needs.

## 4. Authorizing by scope and tenant

Suppose an invoice-reading API has the following policy:

1. The request must be authenticated with an opaque bearer token.
2. The authentication must have the `SCOPE_invoice:read` authority.
3. The principal must have a string `tenant_id` attribute.
4. The verified `tenant_id` must match the tenant in the path.

We extract the tenant check into a dedicated component so the `@PreAuthorize` expression stays readable and can be unit-tested independently.

### 4.1. Policy checking tenant from the authenticated principal

```java
package com.example.security;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("opaqueTenantPolicy")
public class OpaqueTenantPolicy {

    public boolean matches(Authentication authentication, String requestedTenant) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        Object principalObject = authentication.getPrincipal();
        if (!(principalObject instanceof OAuth2AuthenticatedPrincipal principal)) {
            return false;
        }

        Object tenantValue = principal.getAttribute("tenant_id");
        return tenantValue instanceof String tenantId
                && tenantId.equals(requestedTenant);
    }
}
```

The policy checks the principal type and attribute before comparing. When the authentication is not an opaque-token principal or lacks `tenant_id`, the policy returns `false` and the request is denied. This check also prevents `ClassCastException` if a test accidentally uses `@WithMockUser` or `jwt()` against an endpoint expecting an opaque-token principal.

### 4.2. Controller applying both scope and tenant policy

```java
package com.example.api;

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

        String tokenTenant = principal.getAttribute("tenant_id");
        return Map.of(
                "subject", principal.getName(),
                "requestedTenant", tenantId,
                "tokenTenant", tokenTenant);
    }
}
```

`@EnableMethodSecurity` must be enabled for `@PreAuthorize` to take effect. `@P("tenantId")` names the parameter explicitly for SpEL; the expression uses `#tenantId` to read the tenant from the URL. The controller only executes after both the scope check and tenant policy permit access.

The example returns `tokenTenant` to illustrate reading the claim in the controller. In a production API, only return the tenant if the response contract needs it; do not echo sensitive claims just for debugging convenience.

### 4.3. Do not trust client-declared tenants

A tenant in the URL, query parameter, header, or request body is client-supplied data. It only tells you which tenant's resource the client is requesting; it does not prove that the caller has access to that tenant. The value used for verification must come from the introspection-verified principal or a trusted membership service.

Do not write a policy like:

```java
// Unsafe: both values are sent by the client.
return requestHeaderTenant.equals(requestedTenant);
```

Compare the requested tenant against the verified claim/membership, as `OpaqueTenantPolicy` does above. If a user is allowed to choose an active tenant, the server must verify membership before issuing the token or before establishing the principal for the request.

## 5. Configuring Resource Server and method security

An illustrative Servlet configuration:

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

`OpaqueTokenIntrospector` can be the default implementation configured from an introspection URI/client credentials or a custom implementation. The filter chain requires `/api/**` requests to be authenticated; method security checks detailed scopes and tenants. In tests using `opaqueToken()`, the helper sets authentication on the mock request and does not call the introspector; however, the application context still needs an introspector bean if the filter chain configuration requires that bean.

## 6. Testing the controller with `MockMvc` and `opaqueToken()`

Test dependencies in Gradle:

```gradle
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

A test configuration can provide a local introspector so the application context starts up. When using the `opaqueToken()` request post-processor, this introspector is not invoked:

```java
package com.example.security;

import java.util.List;
import java.util.Map;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@TestConfiguration
public class OpaqueTokenTestConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector() {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
                "alice",
                Map.of("sub", "alice", "tenant_id", "tenant-a"),
                List.of(new SimpleGrantedAuthority("SCOPE_invoice:read")));
    }
}
```

This is a test double bean for the context; it returns a fixed principal if the runtime introspector is called. The `opaqueToken()` tests below supply their own principal/authorities per request, so they do not rely on this fixed value.

### 6.1. Allowed case

```java
package com.example.api;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Import(OpaqueTokenTestConfiguration.class)
class InvoiceControllerSecurityTests {

    @Autowired
    MockMvc mvc;

    @Test
    void correctScopeAndTenantCanRead() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices")
                .with(opaqueToken()
                        .attributes(attrs -> {
                            attrs.put("sub", "alice");
                            attrs.put("tenant_id", "tenant-a");
                        })
                        .authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.subject").value("alice"))
                .andExpect(jsonPath("$.tokenTenant").value("tenant-a"));
    }
}
```

This test verifies that the controller reads the principal and claim while the policy permits the valid scope and tenant. `SimpleGrantedAuthority` must be imported; static imports for `opaqueToken`, `get`, `jsonPath`, and `status` are shown at the top of the class.

### 6.2. Missing scope is forbidden

```java
@Test
void authenticatedPrincipalWithoutInvoiceScopeIsForbidden() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/invoices")
            .with(opaqueToken()
                    .attributes(attrs -> {
                        attrs.put("sub", "alice");
                        attrs.put("tenant_id", "tenant-a");
                    })
                    .authorities()))
            .andExpect(status().isForbidden());
}
```

The authentication is still present, but it lacks `SCOPE_invoice:read`, so method security denies it with `403`. This is an authorization case; the fixture is not broken and the factory/helper still creates the principal successfully.

### 6.3. Valid scope but mismatched tenant

```java
@Test
void scopeDoesNotGrantAccessToAnotherTenant() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/invoices")
            .with(opaqueToken()
                    .attributes(attrs -> {
                        attrs.put("sub", "bob");
                        attrs.put("tenant_id", "tenant-b");
                    })
                    .authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))))
            .andExpect(status().isForbidden());
}
```

This case proves that a scope does not automatically grant access to every tenant. The user has permission to read invoices, but only for their verified tenant.

### 6.4. Missing tenant attribute is also forbidden

```java
@Test
void missingTenantClaimIsForbidden() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/invoices")
            .with(opaqueToken()
                    .attributes(attrs -> attrs.put("sub", "alice"))
                    .authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))))
            .andExpect(status().isForbidden());
}
```

The principal is authenticated and has the scope, but the policy cannot prove tenant membership, so it denies access. Never default a missing tenant to the tenant in the URL.

### 6.5. Anonymous request

```java
@Test
void requestWithoutBearerAuthenticationIsUnauthorized() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/invoices"))
            .andExpect(status().isUnauthorized());
}
```

Expecting `401` assumes the default Resource Server bearer entry point. If the application replaces `AuthenticationEntryPoint`, the status/response can be customized. Distinguish `401` when unauthenticated or when a token is rejected from `403` when authentication exists but lacks the scope/tenant.

## 7. Accessing claims directly in security expressions

The controller does not always need to accept the principal. You can use `@PreAuthorize` and a policy bean to check claims before invoking the controller/service. This is useful when multiple endpoints share the same tenant rule.

For example, the policy already accepts `Authentication`; if you need to check another claim such as `client_id`, you can extend it using the same pattern:

```java
public boolean isExpectedClient(Authentication authentication, String expectedClientId) {
    if (!(authentication.getPrincipal() instanceof OAuth2AuthenticatedPrincipal principal)) {
        return false;
    }
    Object clientId = principal.getAttribute("client_id");
    return clientId instanceof String value && value.equals(expectedClientId);
}
```

Then use the expression:

```java
@PreAuthorize("hasAuthority('SCOPE_invoice:read') and "
        + "@opaqueTenantPolicy.isExpectedClient(authentication, 'billing-api')")
```

Do not put complex database access logic or large business decisions into SpEL. When a policy needs to look up membership/resource ownership, keep that logic in a clearly named service bean and test it separately. Avoid calling the same expensive lookup multiple times in one authorization expression.

## 8. Using `@AuthenticationPrincipal` expression when only one attribute is needed

Spring Security supports expressions on `@AuthenticationPrincipal`. If a handler only needs the tenant ID, it can extract the attribute directly:

```java
@GetMapping("/api/my-tenant")
public Map<String, String> myTenant(
        @AuthenticationPrincipal(expression = "attributes['tenant_id']")
        String tenantId) {
    return Map.of("tenantId", tenantId);
}
```

This is concise, though the controller no longer receives the full principal. It works well when the attribute is always present and previously verified. If the claim may be missing or of the wrong type, receiving `OAuth2AuthenticatedPrincipal` and checking explicitly makes error handling cleaner. The expression only accesses principal data; it does not replace an authorization policy.

## 9. Introspected claims vs. client-sent data

A single request can contain all of the following at once:

- Bearer token in the `Authorization` header.
- Tenant ID in the URL path.
- Tenant ID in a query parameter or request body.
- Headers added by a proxy/gateway.

Only attributes returned by trusted introspection represent identity data verified by the Resource Server. URLs/headers/bodies are client inputs that must be checked by a policy before accessing resources. If the request body includes `tenantId`, do not use it to override `tenant_id` from the principal or decide which tenant the user belongs to.

| Data | Source | Used for |
| --- | --- | --- |
| `principal.getAttribute("tenant_id")` | Introspection result | Determining the authenticated tenant |
| `principal.getName()` | Principal created by the introspector | Identifying the caller per the principal contract |
| `SCOPE_invoice:read` | Authority on authentication | Checking the read action |
| `{tenantId}` in URL | Client request | Selecting the requested resource, to be compared with the verified tenant |
| `tenantId` in JSON body | Client request | Business data to validate; not proof of membership |

If the application lets users select an active tenant, switching tenants must go through a server-side membership verification step. Never just swap the URL value and treat it as the principal's new tenant.

## 10. Opaque token runtime: the introspector determines attributes and authorities

In MockMvc, `opaqueToken()` provides attributes and authorities directly to the mocked authentication. It does not call `OpaqueTokenIntrospector` and does not inspect a real token. To verify that the controller receives the right data **produced by runtime introspection**, test `OpaqueTokenIntrospector` or send a bearer header through the filter chain with an introspector test double.

An introspector test double can return a fixed principal:

```java
@Bean
OpaqueTokenIntrospector opaqueTokenIntrospector() {
    return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "alice",
            Map.of("sub", "alice", "tenant_id", "tenant-a"),
            AuthorityUtils.createAuthorityList("SCOPE_invoice:read"));
}
```

Then the request uses the `Authorization: Bearer test-token` header instead of `.with(opaqueToken())`. The request goes through the bearer filter and the introspector test double. This verifies the runtime wiring between the filter, introspector, principal, and policy; it still does not prove that a real authorization server works or that client credentials are valid.

## 11. Reactive/WebFlux

In WebFlux, Spring Security propagates authentication via the Reactor Context. Reactive controllers can receive the principal with `@AuthenticationPrincipal` just like in Servlet; policies can use `ReactiveAuthorizationManager` or reactive method security depending on the architecture. With `WebTestClient`, supply an appropriate opaque-token principal via `mockAuthentication(...)` to test the request pipeline.

Illustrative example using a constructed authentication principal:

```java
import java.time.Instant;
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;

OAuth2AuthenticatedPrincipal principal = new DefaultOAuth2AuthenticatedPrincipal(
        "alice",
        Map.of("sub", "alice", "tenant_id", "tenant-a"),
        AuthorityUtils.createAuthorityList("SCOPE_invoice:read"));

Authentication authentication = new BearerTokenAuthentication(
        principal,
        new OAuth2AccessToken(
                OAuth2AccessToken.TokenType.BEARER,
                "opaque-test-token",
                Instant.now(),
                Instant.now().plusSeconds(300)),
        principal.getAuthorities());

webTestClient.mutateWith(mockAuthentication(authentication))
        .get().uri("/api/reactive/tenants/tenant-a/invoices")
        .exchange()
        .expectStatus().isOk();
```

This illustrates how to place authentication on a Reactive request; the necessary imports are listed in the snippet, along with `WebTestClient` and static import `SecurityMockServerConfigurers.mockAuthentication`. If you only need to test opaque-token authorization, consider a helper/mock configurer appropriate for your Spring Security version. This test does not run runtime introspection; it injects a pre-built principal and authorities into the request's Reactor Context.

## 12. Common errors

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `principal.getAttribute("tenant_id")` returns `null` | Introspector does not return the claim or test did not provide the attribute | Check the introspection result and key name; fix the fixture |
| `principal.getName()` does not match `sub` | Principal implementation picks the name from a different attribute | Define the `getName()` contract in the introspector and assert explicitly |
| `hasAuthority('SCOPE_invoice:read')` is denied | Authority is missing the prefix or mapper uses a different convention | Assert the actual authorities and align the policy |
| Right scope still allows access to another tenant | Policy does not compare the tenant claim with the resource | Add a tenant policy based on the verified principal |
| Using `@WithMockUser` causes a principal type error | Controller expects `OAuth2AuthenticatedPrincipal` | Use `opaqueToken()` or an appropriate opaque-token authentication |
| Request missing a claim returns `500` | Controller casts or dereferences the claim before validating | Validate the claim in the policy/handler and handle missing data cleanly |
| `opaqueToken()` test passes, but real bearer token fails | Test helper bypasses the introspector | Test the introspector and bearer filter chain separately |
| `401` and `403` are confused | Not distinguishing authentication failure from authorization denial | Missing/invalid authentication: `401`; authenticated but denied by policy: `403` per configured entry point/handler |

When debugging, check in order: whether the authentication has the right type; what the principal name is; whether the attribute exists and has the right type; whether the authority matches the exact string; and whether the policy compares the tenant against the resource. Do not log raw access tokens or full sensitive attributes.

## 13. Practice exercises

Build the `GET /api/tenants/{tenantId}/invoices` endpoint with scope `SCOPE_invoice:read` and claim `tenant_id`:

1. Use `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` to read `sub`/principal name and `tenant_id`.
2. Create a policy verifying that `tenant_id` is a string and matches the tenant in the URL.
3. Write an `opaqueToken()` test with the right scope and tenant; expect `200`.
4. Omit the scope while keeping the principal; expect `403`.
5. Keep the scope while changing the tenant; expect `403`.
6. Omit `tenant_id`; expect the policy to deny access.
7. Send an anonymous request; verify the entry point returns `401` as configured.
8. Write an introspector test double test and send a bearer header through the filter chain to verify runtime attributes.
9. Port an endpoint to WebFlux and test the principal in the Reactor Context with `WebTestClient`.

### Self-assessment questions

- How does `OAuth2AuthenticatedPrincipal#getName()` differ from `getAttribute("sub")`?
- Why should a controller read the tenant from the introspected principal instead of the request body?
- What two distinct purposes do `BearerTokenAuthentication#getTokenAttributes()` and `getAuthorities()` serve?
- Why are both `hasAuthority(...)` and a tenant-comparison policy needed?
- What does an `opaqueToken()` test prove about a controller, and what does it not prove about runtime introspection?
- When should you accept `OAuth2AuthenticatedPrincipal`, and when should you accept `BearerTokenAuthentication` directly?

## References

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Testing Opaque Token Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — `OAuth2AuthenticatedPrincipal` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html)
- [Spring Security — `BearerTokenAuthentication` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/BearerTokenAuthentication.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)

Controllers should read required attributes from the Resource Server's authenticated principal, while policies should check authorities and resource scope before allowing operations. `opaqueToken()` helps build deterministic principals for authorization tests; testing the runtime introspector separately confirms that real claims and authorities are mapped onto the authentication properly.
