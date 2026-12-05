# Customizing the Principal, Attributes, and Authorities

## 1. Why customize the opaque token principal?

An opaque token typically does not contain claims that can be read directly from the token string. After successful introspection, the Resource Server receives a principal with a name, attributes, and authorities. In an application, a controller or policy may need data such as `user_id`, `tenant_id`, `client_id`, user groups, or specific scopes.

When testing with MockMvc, `opaqueToken()` creates a ready-made `BearerTokenAuthentication` and an `OAuth2AuthenticatedPrincipal`. The default values are useful for simple cases, but they do not represent every principal structure an application might receive. Spring Security Test allows customizing three separate parts:

- `attributes(...)`: adds or modifies attributes on the default principal.
- `authorities(...)`: replaces the authority list of the mocked authentication.
- `principal(...)`: supplies an entire `OAuth2AuthenticatedPrincipal` created by the test, including its name, attributes, and authorities.

In the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to verify real authentication, authorization, and HTTP protection in Servlet and Reactive applications. This lesson focuses on the opaque-token principal in `MockMvc`, how to choose between modifying attributes and replacing the entire principal, and how to verify that the controller/policy consumes the data properly.

After this lesson, you will be able to:

1. Distinguish `BearerTokenAuthentication`, `OAuth2AuthenticatedPrincipal`, token attributes, and authorities.
2. Customize attributes using `opaqueToken().attributes(...)`.
3. Grant authorities explicitly using `opaqueToken().authorities(...)`.
4. Build a custom principal with `DefaultOAuth2AuthenticatedPrincipal` and `opaqueToken().principal(...)`.
5. Test a principal name other than `sub`, tenant values, and permissions in controllers or method security.
6. Understand what is mocked in MockMvc and what needs to be tested in the runtime `OpaqueTokenIntrospector`.

## 2. Structure of the authentication created by `opaqueToken()`

`opaqueToken()` is a Spring Security Test request post-processor. It attaches a `BearerTokenAuthentication` to the mock request. The authentication's principal implements `OAuth2AuthenticatedPrincipal`; this interface provides the principal name, an attributes map, and a list of `GrantedAuthority` instances.

```mermaid
flowchart TD
    A[MockMvc request] --> B[opaqueToken()]
    B --> C[BearerTokenAuthentication]
    C --> D[OAuth2AuthenticatedPrincipal]
    D --> E[getName()]
    D --> F[getAttributes()]
    D --> G[getAuthorities()]
    C --> H[getTokenAttributes()]
    E --> I[Controller / authorization]
    F --> I
    G --> I
```

By default, a request using `opaqueToken()` has:

- Attribute `sub` with value `user`.
- One authority `SCOPE_read`.
- A simple `OAuth2AuthenticatedPrincipal` used as the principal.

These values are enough to test an endpoint protected by `SCOPE_read`, but real applications may use a different principal name, claims like `user_id` or `tenant_id`, and permissions like `SCOPE_invoice:read`. We need to customize the fixture to match the contract that the controller and policy actually use.

### APIs to remember

| API | What does it change? | When to use |
| --- | --- | --- |
| `opaqueToken()` | Creates a default opaque-token authentication | Need a basic bearer authentication |
| `.attributes(consumer)` | Modifies the attributes map of the default principal | Need to add `user_id`, `tenant_id`, `client_id`, or other claims |
| `.authorities(...)` | Supplies the `GrantedAuthority` list | Need to test specific scopes/permissions |
| `.principal(principal)` | Replaces the entire principal | Need a custom principal name or custom implementation |
| `BearerTokenAuthentication#getTokenAttributes()` | Reads principal attributes from the authentication | Controller receives `BearerTokenAuthentication` directly |
| `Authentication#getAuthorities()` | Reads permissions used for authorization | Checking `hasAuthority`/`hasAnyAuthority` |

`attributes(...)` and `authorities(...)` are two independent parts. Putting `scope=invoice:read` into attributes does not mean the helper will automatically run the production mapper to produce `SCOPE_invoice:read`; when testing authorization, grant authorities explicitly.

## 3. Using attributes to supply business data

Suppose a controller receives `BearerTokenAuthentication` and reads `user_id` and `tenant_id` from token attributes:

```java
package com.example.api;

import java.util.Map;

import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {

    @GetMapping("/api/profile")
    public Map<String, Object> profile(BearerTokenAuthentication authentication) {
        return Map.of(
                "subject", authentication.getName(),
                "userId", authentication.getTokenAttributes().get("user_id"),
                "tenantId", authentication.getTokenAttributes().get("tenant_id"));
    }
}
```

The test can modify the default principal's attributes:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void customAttributesAreVisibleToController() throws Exception {
    mvc.perform(get("/api/profile")
            .with(opaqueToken().attributes(attrs -> {
                attrs.put("sub", "alice");
                attrs.put("user_id", "u-42");
                attrs.put("tenant_id", "tenant-a");
            })))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"))
            .andExpect(jsonPath("$.userId").value("u-42"))
            .andExpect(jsonPath("$.tenantId").value("tenant-a"));
}
```

The consumer receives the attributes map to modify directly. In this example, `sub` is also changed so the default principal has the name `alice`; `user_id` and `tenant_id` are additional attributes. If the application uses another attribute as the principal name, consider using `principal(...)` to specify the name explicitly.

### 3.1. Checking attribute data types

Attributes are a map from `String` to `Object`, so values can be strings, numbers, booleans, lists, or nested structures depending on the introspection contract. Tests should provide the exact data types expected by production code.

```java
.with(opaqueToken().attributes(attrs -> {
    attrs.put("sub", "alice");
    attrs.put("tenant_id", "tenant-a");
    attrs.put("account_active", true);
    attrs.put("region_ids", List.of("north", "south"));
}))
```

If production calls `getAttribute("account_active")` and casts it to `Boolean`, do not pass the string `"true"` in the test. If a claim is a list, use a collection with elements of the right type. Data type mismatches often cause mocked tests not to reflect the real introspection response accurately.

## 4. Assigning authorities explicitly

Resource Servers commonly convert scopes into authorities prefixed with `SCOPE_`. For example, the `invoice:read` scope may be represented as `SCOPE_invoice:read`, depending on the configured mapper. When a controller or method security requires that permission, the test must provide the exact string:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void invoiceReadScopeAllowsRequest() throws Exception {
    mvc.perform(get("/api/invoices")
            .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_invoice:read"))))
            .andExpect(status().isOk());
}
```

`authorities(...)` has overloads accepting a `Collection<GrantedAuthority>` or one or more `GrantedAuthority` arguments. Calling this method replaces the principal's authority list with the list supplied for the test. Therefore, you can call `authorities()` with no arguments to create an authenticated identity with no permissions, or pass a small set of permissions to test the principle of least privilege.

Example granting multiple permissions:

```java
.with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_invoice:read"),
        new SimpleGrantedAuthority("invoice:export")))
```

Do not confuse scopes with roles:

| Policy | Required Authority |
| --- | --- |
| `hasAuthority('SCOPE_invoice:read')` | `SCOPE_invoice:read` |
| `hasAuthority('invoice:export')` | `invoice:export` |
| `hasRole('FINANCE')` with default prefix | `ROLE_FINANCE` |
| `hasAnyAuthority('SCOPE_invoice:read', 'SCOPE_invoice:write')` | Either of the listed authorities |

A test only verifies permissions if the fixture grants the exact authority. If you want to verify that scopes in an introspection response are mapped to authorities, test the mapper or `OpaqueTokenIntrospector` separately; `.authorities(...)` does not invoke the production mapper on its own.

## 5. Replacing the entire principal with `principal(...)`

Sometimes adjusting `sub` and adding attributes is not enough. An application may use `user_name` as the principal name, have a custom `OAuth2AuthenticatedPrincipal` implementation, or need a set of attributes/authorities built from another fixture. `OpaqueTokenRequestPostProcessor` provides `principal(OAuth2AuthenticatedPrincipal)` to set the entire principal.

Spring includes `DefaultOAuth2AuthenticatedPrincipal`, which fits most tests:

```java
import java.util.Map;

import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal principal = new DefaultOAuth2AuthenticatedPrincipal(
        "alice",
        Map.of(
                "user_name", "alice",
                "user_id", "u-42",
                "tenant_id", "tenant-a"),
        AuthorityUtils.createAuthorityList("SCOPE_invoice:read"));

mvc.perform(get("/api/profile")
        .with(opaqueToken().principal(principal)))
        .andExpect(status().isOk());
```

The constructor takes the principal name, attributes, and authorities. `getName()` will return `alice`, even if the map has no `sub` attribute. This is the right approach when the authorization server uses `user_name` or a custom field as the username. If the controller reads `authentication.getName()`, it will receive the passed principal name; if the controller reads `getTokenAttributes()`, the attributes from the custom principal will be exposed through the authentication.

### 5.1. When to choose `attributes(...)` vs. `principal(...)`

| Need | Choice | Reason |
| --- | --- | --- |
| Only adding `tenant_id` or `user_id`, still using default principal name from `sub` | `attributes(...)` | Keeps the default principal and updates the map |
| Changing `sub` so the default principal has a different name | `attributes(...)` may suffice | If the default rule takes the name from `sub` |
| Principal name comes from `user_name`, not `sub` | `principal(...)` | Explicitly defines `getName()` |
| Need a custom `OAuth2AuthenticatedPrincipal` implementation | `principal(...)` | Supplies the complete principal object to the request |
| Need fixed attributes and authorities reused across many tests | Create a `DefaultOAuth2AuthenticatedPrincipal`, then `principal(...)` | Encapsulates the principal contract in a reusable fixture |

There is no need to create a custom class just to change the principal name. `DefaultOAuth2AuthenticatedPrincipal` already supports a custom name, attributes, and authorities. Only implement a custom `OAuth2AuthenticatedPrincipal` when the application genuinely depends on specific behavior or structure.

## 6. Controllers can receive the principal directly

In addition to receiving `BearerTokenAuthentication`, a controller can also receive `OAuth2AuthenticatedPrincipal` via `@AuthenticationPrincipal`:

```java
package com.example.api;

import java.util.Map;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CurrentUserController {

    @GetMapping("/api/current-user")
    public Map<String, Object> currentUser(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Map.of(
                "name", principal.getName(),
                "userId", principal.getAttribute("user_id"),
                "tenantId", principal.getAttribute("tenant_id"));
    }
}
```

Test combining a custom principal and authorities:

```java
@Test
void controllerReceivesCustomPrincipalNameAndAttributes() throws Exception {
    Map<String, Object> attributes = Map.of(
            "user_name", "alice",
            "user_id", "u-42",
            "tenant_id", "tenant-a");

    OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                    "alice", attributes,
                    AuthorityUtils.createAuthorityList("SCOPE_profile:read"));

    mvc.perform(get("/api/current-user")
            .with(opaqueToken().principal(principal)))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("alice"))
            .andExpect(jsonPath("$.userId").value("u-42"))
            .andExpect(jsonPath("$.tenantId").value("tenant-a"));
}
```

In this test, the authorities live on the passed principal. You do not need to call `.authorities(...)` additionally; if you want to change permissions, create a new principal with the desired authority list. This ensures the principal name, attributes, and authorities are controlled in a single fixture.

## 7. Testing authorization with attributes and authorities

Suppose an endpoint for reading invoices requires the `SCOPE_invoice:read` scope and the tenant in the principal must match the tenant in the URL. Policy:

```java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.stereotype.Component;

@Component("opaqueTenantPolicy")
public class OpaqueTenantPolicy {

    public boolean matches(BearerTokenAuthentication authentication,
                           String requestedTenant) {
        Object value = authentication.getTokenAttributes().get("tenant_id");
        return value instanceof String tenantId
                && tenantId.equals(requestedTenant);
    }
}
```

Method security on the controller:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping("/api/tenants/{tenantId}/invoices")
@PreAuthorize("hasAuthority('SCOPE_invoice:read') and "
        + "@opaqueTenantPolicy.matches(authentication, #tenantId)")
public Map<String, String> invoices(@PathVariable("tenantId") @P("tenantId") String tenantId,
        BearerTokenAuthentication authentication) {
    return Map.of("tenantId", tenantId, "subject", authentication.getName());
}
```

Ensure the application enables `@EnableMethodSecurity` and configures the Resource Server security filter chain. In this example, the tenant is principal data; the authority is permission to perform the action. The two conditions are evaluated independently.

Test matrix:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

@Test
void rightPrincipalAndAuthorityAreAllowed() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/invoices")
            .with(opaqueToken()
                    .attributes(attrs -> attrs.put("tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))))
            .andExpect(status().isOk());
}

@Test
void missingAuthorityIsForbidden() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/invoices")
            .with(opaqueToken()
                    .attributes(attrs -> attrs.put("tenant_id", "tenant-a"))
                    .authorities()))
            .andExpect(status().isForbidden());
}

@Test
void wrongTenantIsForbidden() throws Exception {
    mvc.perform(get("/api/tenants/tenant-a/invoices")
            .with(opaqueToken()
                    .attributes(attrs -> attrs.put("tenant_id", "tenant-b"))
                    .authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))))
            .andExpect(status().isForbidden());
}
```

These cases distinguish three states: sufficient permission and matching tenant; authentication present but missing permission; sufficient permission but mismatched tenant. A request without `opaqueToken()` goes through the Resource Server's authentication entry point and typically returns `401` if there is no valid bearer token.

## 8. Reusing a principal fixture across multiple tests

If multiple tests need the same principal structure, create a helper that returns a fresh `OAuth2AuthenticatedPrincipal` on each call:

```java
static OAuth2AuthenticatedPrincipal invoiceReader(
        String username, String userId, String tenantId) {

    Map<String, Object> attributes = Map.of(
            "user_name", username,
            "user_id", userId,
            "tenant_id", tenantId);

    return new DefaultOAuth2AuthenticatedPrincipal(
            username,
            attributes,
            AuthorityUtils.createAuthorityList("SCOPE_invoice:read"));
}
```

Usage:

```java
mvc.perform(get("/api/tenants/tenant-a/invoices")
        .with(opaqueToken().principal(
                invoiceReader("alice", "u-42", "tenant-a"))))
    .andExpect(status().isOk());
```

The helper only assembles a fixture; it does not call an introspection server or store a mutable principal in a static variable. You can also pass an authority list if individual tests need to check least privilege. Avoid sharing a single principal whose attributes might be mutated across multiple requests or parallel tests.

## 9. Distinguishing attributes, principal, and authorities at runtime

When introspection succeeds, `OpaqueTokenIntrospector` returns an `OAuth2AuthenticatedPrincipal`. `BearerTokenAuthentication` uses this principal and its authorities. Therefore, the principal structure in tests should match the introspection result expected by the application.

| Runtime component | Where it is accessed | Example |
| --- | --- | --- |
| Principal name | `authentication.getName()` or `principal.getName()` | `alice` |
| Attributes | `principal.getAttribute("tenant_id")` or `authentication.getTokenAttributes().get("tenant_id")` | `tenant-a` |
| Authorities | `authentication.getAuthorities()` or `principal.getAuthorities()` | `SCOPE_invoice:read` |
| Opaque access token | `authentication.getToken()` | Access token object, not an attributes map |

Do not confuse `getToken()` with `getTokenAttributes()`. The token is the object representing the bearer access token; attributes are the principal data received from introspection. If a controller needs `tenant_id`, read it from the principal/token attributes using the appropriate API rather than casting the token to a map.

## 10. `opaqueToken()` does not run the production mapper/introspector

The customizations `attributes(...)`, `authorities(...)`, and `principal(...)` supply data directly to the mocked authentication. They do not call `OpaqueTokenIntrospector`, do not send a token to the authorization server, and do not automatically run the production mapper.

Therefore:

- Use `opaqueToken()` to test controllers, method security, and authorization with a known principal/authorities.
- Test the mapper or introspector separately if you want to verify that attributes from the introspection response are converted into the right principal/authorities.
- Send `Authorization: Bearer ...` through `MockMvc` with an `OpaqueTokenIntrospector` test double if you want to prove that the bearer filter chain invokes the introspector.
- Use a dedicated test server/identity provider if you need to verify real introspection communication, client credentials, active/inactive tokens, or revocation.

A test using `.authorities(new SimpleGrantedAuthority("SCOPE_invoice:read"))` does not prove that the scope claim in an introspection response is mapped properly. It only proves that the endpoint allows an authentication that has been granted that authority.

## 11. Common errors

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `authentication.getName()` is not the expected username | Default principal name comes from the default attribute or the test only added `user_name` | Use `principal(...)` with an explicit name |
| Controller reads `tenant_id` as `null` | Test did not add the attribute or used the wrong key | Use `attributes(attrs -> attrs.put("tenant_id", ...))` or a custom principal |
| `scope` attribute is present, but `hasAuthority` is denied | Attributes do not automatically become authorities in the helper | Grant `authorities(...)` or test the runtime mapper separately |
| `hasRole('FINANCE')` does not match `SCOPE_invoice:read` | Roles and scopes are different authorities | Grant `ROLE_FINANCE` or update the policy to match the actual requirement |
| Custom principal has authorities, but endpoint is still denied | Principal was created with the wrong authority string or the policy has additional conditions | Assert `principal.getAuthorities()` and check the policy |
| Controller fails when casting principal | Used a helper that creates a different authentication or principal type | Use `opaqueToken()`/`principal(...)` with `OAuth2AuthenticatedPrincipal` |
| Helper test passes, but real tokens are rejected | The helper does not invoke introspection | Test `OpaqueTokenIntrospector` and the runtime bearer filter chain separately |
| Test runs without a security context | MockMvc is missing security filter/context integration | Use `@AutoConfigureMockMvc` or `.apply(springSecurity())` |

When debugging, check in turn: `authentication.getClass()`, `authentication.getName()`, `authentication.getPrincipal().getClass()`, attributes, and authorities. These assertions confirm that the test built the right identity type before evaluating authorization outcomes.

## 12. Practice exercises

For the multi-tenant invoice API, complete the following cases:

1. Use `attributes(...)` to add `user_id=u-42` and `tenant_id=tenant-a`; verify the controller reads the exact values.
2. Use `authorities(...)` to grant `SCOPE_invoice:read`; requests for the matching tenant are allowed.
3. Omit the authority while keeping the attributes; the request returns `403`.
4. Keep the authority while changing `tenant_id` to `tenant-b`; requests to `tenant-a` return `403`.
5. Use `DefaultOAuth2AuthenticatedPrincipal` with principal name `alice` and attribute `user_name`; verify `authentication.getName()` returns `alice` even without `sub`.
6. Create a principal fixture helper and verify each test receives an independent principal/attributes instance.
7. Write a separate test for `OpaqueTokenIntrospector` to verify the introspection response is mapped to a principal and authorities.
8. Send a bearer header via MockMvc with an introspector test double to distinguish runtime authentication from authentication set directly by `opaqueToken()`.

### Self-assessment questions

- What data does `attributes(...)` modify in the default principal?
- Does `authorities(...)` automatically read the `scope` attribute and run the production converter?
- When should you use `principal(...)` instead of `attributes(...)`?
- How does `BearerTokenAuthentication#getTokenAttributes()` differ from `getToken()`?
- Why can the principal name differ from the `sub` value?
- What can an `opaqueToken()` test prove about authorization, and what requires testing the introspector separately?

## References

- [Spring Security — Testing Opaque Token Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — `OpaqueTokenRequestPostProcessor` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.OpaqueTokenRequestPostProcessor.html)
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html)

`attributes(...)` is suitable when you need to add data to the default principal; `authorities(...)` is suitable when you need to test specific permissions; `principal(...)` is suitable when you need control over the entire principal, especially the principal name and implementation. Choose the API that matches the part of the contract your endpoint consumes, and test the runtime introspector separately when your goal is to verify how real tokens are turned into identities.
