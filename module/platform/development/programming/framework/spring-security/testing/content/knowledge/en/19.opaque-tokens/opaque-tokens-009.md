# Mapping Attributes to Authorities According to Application Configuration

In the **Opaque token** chapter of the **SPRING_SECURITY_TESTING** module, learners verify real authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications. Tools such as `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC help verify allowed or denied requests. Specifically, opaque access tokens require understanding how an application converts **attributes returned from introspection** into `GrantedAuthority` instances to make access decisions.

Suppose the authorization server returns `app_roles: ["REPORT_VIEWER"]` and `scope: "reports.read"`. The application may specify that `REPORT_VIEWER` maps to `ROLE_REPORT_VIEWER`, while `reports.read` maps to `SCOPE_reports.read`. These two authorities are distinct: a user with a scope does not automatically have a role; nor does a role implicitly replace a scope.

The goal of this lesson is to define a testable mapping policy, implement a custom `OpaqueTokenIntrospector`, write accept/reject tests, and distinguish mocked authentication tests from real Bearer token tests going through the introspector.

## 1. Opaque tokens, introspection, and source data

Unlike a JWT that carries claims inside its payload, an opaque token is usually a string that the resource server cannot interpret on its own. When a client sends:

```http
GET /api/reports HTTP/1.1
Authorization: Bearer opaque-access-token
```

The resource server uses `OpaqueTokenIntrospector` to validate the token with the authorization server. An illustrative introspection response:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "reports-web",
  "scope": "reports.read profile.read",
  "app_roles": ["REPORT_VIEWER"],
  "tenant_id": "tenant-a",
  "aud": ["reports-api"],
  "exp": 1894701840
}
```

When introspection succeeds, `OAuth2AuthenticatedPrincipal` carries the attributes and authorities so Spring Security can create the authentication. If the token is inactive, fails validation, or is rejected, this flow must stop; the application must never fabricate a valid principal from client-supplied content.

```mermaid
flowchart LR
    A["HTTP Authorization: Bearer ..."] --> B["Security filter chain"]
    B --> C["OpaqueTokenIntrospector"]
    C --> D["Authorization server"]
    D --> E["OAuth2AuthenticatedPrincipal"]
    E --> F["Mapper attributes -> authorities"]
    F --> G{"Access rules"}
    G -->|Allowed| H["Controller / Service"]
    G -->|Denied| I["403 Forbidden"]
    C -->|Invalid token| J["401 Unauthorized"]
```

The two attributes `app_roles` and `tenant_id` are **conventions specific to this example system**; OAuth2 introspection does not require every issuer to return them. Before writing code, confirm the exact name, type, semantics, and trustworthiness of each field. Permissions must come only from trusted introspection results, never from headers, query strings, or JSON bodies supplied by the client.

## 2. Designing mapping rules before implementation

Let's define the contract:

| Attribute | Valid value | Corresponding authority | Rule |
| --- | --- | --- | --- |
| `scope` | Contains `reports.read` scope | `SCOPE_reports.read` | Technical permission from authorization server |
| `app_roles` | Element `REPORT_VIEWER` | `ROLE_REPORT_VIEWER` | Allowed to view reports |
| `app_roles` | Element `REPORT_ADMIN` | `ROLE_REPORT_ADMIN` | Allowed to administer reports |
| `app_roles` | Missing, empty, wrong type, unknown value | Grant no extra roles | Deny by default |
| `tenant_id` | `tenant-a` | Generates no role automatically | Used to enforce tenant scoping separately |

In this example, `app_roles` must be a `Collection` of exact, case-sensitive strings. If the authorization server returns roles as a single string, nested object, or different namespace, only change the mapper after agreeing on the contract; do not guess how to split strings.

Two key principles:

1. **Permission allowlist.** Accept only `REPORT_VIEWER` and `REPORT_ADMIN`. Never prepend `"ROLE_" + rawValue` to arbitrary values and grant unchecked permissions.
2. **Preserve authorities created by the original introspector.** If `SCOPE_reports.read` is already present, the mapper adds business roles without wiping out that scope. Endpoints must explicitly decide whether they need one permission or multiple simultaneously.

`getAuthorities()` and `getAttributes()` are two separate sources of information in `OAuth2AuthenticatedPrincipal`: the presence of an attribute **does not automatically mean** the corresponding authority exists.

## 3. Implementing a decorator for `OpaqueTokenIntrospector`

A testable design is to let the underlying introspector validate the token and gather attributes, then have a decorator perform role mapping:

```java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class RoleMappingIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public RoleMappingIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Set<GrantedAuthority> authorities =
                new LinkedHashSet<>(principal.getAuthorities());

        Object rawRoles = principal.getAttribute("app_roles");
        if (rawRoles instanceof Collection<?> roles) {
            for (Object role : roles) {
                if ("REPORT_VIEWER".equals(role)) {
                    authorities.add(new SimpleGrantedAuthority(
                            "ROLE_REPORT_VIEWER"));
                } else if ("REPORT_ADMIN".equals(role)) {
                    authorities.add(new SimpleGrantedAuthority(
                            "ROLE_REPORT_ADMIN"));
                }
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
                principal.getName(),
                principal.getAttributes(),
                authorities);
    }
}
```

This class has properties worth verifying:

- If `delegate.introspect(token)` rejects the token, the exception propagates; the mapper never builds a fallback principal.
- `LinkedHashSet` preserves scopes/authorities from the delegate and prevents duplicates.
- `app_roles` must be a collection. `null`, a single string, an integer, or elements not in the allowlist create no new permissions.
- Other attributes such as `sub` and `tenant_id` remain intact for business logic to use.
- The code does not automatically promote `REPORT_ADMIN` to `REPORT_VIEWER`. If policy dictates that admins can view reports, state that transparently in the authorization rules and write tests for it.

Note: `DefaultOAuth2AuthenticatedPrincipal` creates a new principal instance with the specified name, attributes, and authorities. Never arbitrarily overwrite `sub`, `client_id`, `exp`, or `active` during role mapping.

## 4. Wiring the mapper into the Servlet resource server

A `SecurityFilterChain` requiring the report-viewer role and authenticating via opaque tokens can be configured as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/reports/**")
                .hasAuthority("ROLE_REPORT_VIEWER")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                    oauth2.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

Declare an introspector bean wrapping the decorator:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector original =
                new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);
        return new RoleMappingIntrospector(original);
    }
}
```

The example uses `NimbusOpaqueTokenIntrospector` on Spring Security versions that still provide this API; check the introspector API of your target version when upgrading. Introspection parameters must come from application configuration/secret store—never hardcode real credentials.

If the application has multiple `SecurityFilterChain` or multiple introspector beans, ensure the chain protecting the endpoint actually receives the decorator. Unit tests on a mapper class passing does not prove Spring context wiring is right.

## 5. Testing the mapping function independently

Create a fake delegate returning an authenticated principal, then verify whether the mapper grants the right roles, preserves scopes, and rejects invalid values:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class RoleMappingIntrospectorTest {

    private OAuth2AuthenticatedPrincipal mapped(Object roles) {
        OpaqueTokenIntrospector delegate = token ->
                new DefaultOAuth2AuthenticatedPrincipal(
                        "user-42",
                        Map.of("sub", "user-42", "app_roles", roles),
                        List.of(new SimpleGrantedAuthority(
                                "SCOPE_reports.read")));
        return new RoleMappingIntrospector(delegate).introspect("valid");
    }

    @Test
    void viewer_duocCapRole_vaGiuScope() {
        var result = mapped(List.of("REPORT_VIEWER"));

        assertTrue(result.getAuthorities().contains(
                new SimpleGrantedAuthority("ROLE_REPORT_VIEWER")));
        assertTrue(result.getAuthorities().contains(
                new SimpleGrantedAuthority("SCOPE_reports.read")));
        assertFalse(result.getAuthorities().contains(
                new SimpleGrantedAuthority("ROLE_REPORT_ADMIN")));
    }

    @Test
    void unknownRole_khongDuocCap() {
        var result = mapped(List.of("SUPER_ADMIN"));

        assertFalse(result.getAuthorities().contains(
                new SimpleGrantedAuthority("ROLE_REPORT_VIEWER")));
        assertFalse(result.getAuthorities().contains(
                new SimpleGrantedAuthority("ROLE_REPORT_ADMIN")));
    }

    @Test
    void saiKieu_khongDuocCapRole() {
        var result = mapped("REPORT_VIEWER");

        assertFalse(result.getAuthorities().contains(
                new SimpleGrantedAuthority("ROLE_REPORT_VIEWER")));
    }
}
```

For a **missing `app_roles`** test, construct a `Map` without that key; do not pass `null` to `Map.of(...)` because `Map.of` forbids null values. Testing `mapped(List.of())` covers an empty collection. Testing a delegate throwing an exception is also useful to verify the decorator never turns a rejected token into a valid one.

This unit test verifies only mapping. It does not invoke real HTTP introspection and does not tell whether the resource server is actually using the mapper bean.

## 6. Difference between `opaqueToken()` and Bearer HTTP

Spring Security Test lets you attach a mocked opaque principal to `MockMvc`:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import java.util.List;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

mockMvc.perform(get("/api/reports")
        .with(opaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "user-42");
                attrs.put("app_roles", List.of("REPORT_VIEWER"));
            })
            .authorities(new SimpleGrantedAuthority("ROLE_REPORT_VIEWER"))))
    .andExpect(status().isOk());
```

The test above verifies that **a user already granted `ROLE_REPORT_VIEWER`** can access the endpoint, but `opaqueToken()` constructs a mocked authentication on its own. It **does not call `OpaqueTokenIntrospector`** and does not prove that `app_roles` was converted into an authority by the mapper.

If you only set attributes:

```java
mockMvc.perform(get("/api/reports")
        .with(opaqueToken()
            .attributes(attrs ->
                    attrs.put("app_roles", List.of("REPORT_VIEWER")))))
    .andExpect(status().isForbidden());
```

then the `403` may simply occur because the mocked authentication was not granted `ROLE_REPORT_VIEWER`. That reflects neither failure nor success of the mapper. To test that the mapper runs inside the filter chain, send an `Authorization: Bearer ...` header, configure a test introspector, and let the resource server process the request.

`@WithMockUser` also cannot verify introspection: it creates a different kind of mocked authentication for Spring Security tests that do not depend on tokens.

## 7. Testing real HTTP through a controlled introspector

The example below uses `@WebMvcTest`, the resource server filter chain, and a fake introspector responding differently per token string. The request passes through Bearer authentication, invokes `RoleMappingIntrospector`, and then decides `200`/`403`/`401`.

Assume the `RoleMappingIntrospector` class from section 3 is in the same package as the test:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@WebMvcTest(controllers = OpaqueRoleHttpTest.ReportController.class)
@Import(OpaqueRoleHttpTest.TestSecurity.class)
class OpaqueRoleHttpTest {

    @Autowired MockMvc mockMvc;

    @Test
    void tokenCoViewerRole_choPhep() throws Exception {
        mockMvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION, "Bearer reader-token"))
            .andExpect(status().isOk())
            .andExpect(content().string("visible"));
    }

    @Test
    void tokenHopLeNhungThieuRole_tuChoi() throws Exception {
        mockMvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION, "Bearer guest-token"))
            .andExpect(status().isForbidden());
    }

    @Test
    void tokenKhongHopLe_chuaXacThuc() throws Exception {
        mockMvc.perform(get("/api/reports")
                .header(HttpHeaders.AUTHORIZATION, "Bearer invalid-token"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void khongCoToken_chuaXacThuc() throws Exception {
        mockMvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized());
    }

    @RestController
    static class ReportController {
        @GetMapping("/api/reports")
        String reports() {
            return "visible";
        }
    }

    @TestConfiguration
    static class TestSecurity {

        @Bean
        SecurityFilterChain filterChain(HttpSecurity http)
                throws Exception {
            http.authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/reports")
                    .hasAuthority("ROLE_REPORT_VIEWER")
                    .anyRequest().denyAll())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.opaqueToken(Customizer.withDefaults()));
            return http.build();
        }

        @Bean
        OpaqueTokenIntrospector introspector() {
            OpaqueTokenIntrospector fake = token -> {
                if (!"reader-token".equals(token)
                        && !"guest-token".equals(token)) {
                    throw new BadOpaqueTokenException(
                            "Inactive or unknown token");
                }

                List<String> roles = "reader-token".equals(token)
                        ? List.of("REPORT_VIEWER")
                        : List.of("UNRECOGNIZED");

                return new DefaultOAuth2AuthenticatedPrincipal(
                        "user-42",
                        Map.of(
                                "sub", "user-42",
                                "app_roles", roles,
                                "active", true),
                        List.of(new SimpleGrantedAuthority(
                                "SCOPE_reports.read")));
            };
            return new RoleMappingIntrospector(fake);
        }
    }
}
```

In this example, `reader-token` is treated as active and has a valid role, so it receives `200`; `guest-token` is authenticated but lacks an accepted role, so it receives `403`; `invalid-token` causes introspection to throw `BadOpaqueTokenException` and returns `401`. No Bearer token at all is also denied with `401`.

This test exercises the filter chain, introspector bean, and mapper, **but fake introspection does not call an external authorization server**. To test real introspection requests, `active=false`, credentials, timeouts, unexpected HTTP statuses, and server payloads, add integration tests using an HTTP mock server or a test authorization server.

## 8. Combining role and scope in a single policy

For business logic requiring **both** a role and a scope, you can use method security:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_reports.read') and "
    + "hasAuthority('ROLE_REPORT_VIEWER')"
)
public Report readReport() {
    // Query reports within the permitted scope.
}
```

For the expression to take effect, the application must enable `@EnableMethodSecurity` and invoke the method through a Spring bean/proxy. If the application already enforces permissions in `authorizeHttpRequests`, do not add `@PreAuthorize` solely for testing; verify the policy where it is actually applied.

Matrix to cover:

| Scope | Role | Expected under AND policy |
| --- | --- | --- |
| `SCOPE_reports.read` | `ROLE_REPORT_VIEWER` | `200` if no other conditions fail |
| Has scope | Missing role | `403` |
| Missing scope | Has role | `403` |
| Missing both | Missing | `403` |
| Token rejected by introspection | Any | `401` |

If a rule allows admins to view all reports, do not assume that implicitly from the name `ROLE_REPORT_ADMIN`; write the policy explicitly and test both admin-with-scope and admin-without-scope scenarios.

## 9. Permissions by tenant and resource

Suppose a principal has `tenant_id="tenant-a"` and `ROLE_REPORT_VIEWER`. When requesting `GET /api/tenants/tenant-b/reports`, having the report-viewer role is **not enough** to read tenant B's data.

Example policy:

```java
@PreAuthorize(
    "hasAuthority('ROLE_REPORT_VIEWER') and "
    + "@tenantGuard.matches(authentication, #tenantId)"
)
@GetMapping("/api/tenants/{tenantId}/reports")
public List<Report> reports(@PathVariable String tenantId) {
    return reportService.findByTenantId(tenantId);
}
```

`tenantGuard.matches(...)` is an application-implemented business method comparing `tenant_id` from the authenticated principal with the tenant in the path. In Spring Security method security, ensure `#tenantId` resolves the right parameter name (for example using `@P("tenantId")` when needed). Services/repositories must also scope queries to the data's real tenant, not merely check an ID in the URL.

Include a pair of tests: matching role and tenant → allowed; matching role but different tenant → denied per application contract, typically `403` or `404` if the system hides resource existence. Turning `tenant_id` into a global authority is not sufficient to prove data isolation across tenants.

## 10. Reactive WebFlux: same policy, different interface

Reactive applications use `ReactiveOpaqueTokenIntrospector` and `SecurityWebFilterChain`. A decorator can reuse mapping logic extracted into a pure function:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import reactor.core.publisher.Mono;

class ReactiveRoleMappingIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;
    private final RolePrincipalMapper mapper;

    ReactiveRoleMappingIntrospector(
            ReactiveOpaqueTokenIntrospector delegate,
            RolePrincipalMapper mapper) {
        this.delegate = delegate;
        this.mapper = mapper;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return delegate.introspect(token).map(mapper::map);
    }
}
```

`RolePrincipalMapper` is an **application-defined** class/interface with method `OAuth2AuthenticatedPrincipal map(OAuth2AuthenticatedPrincipal)` containing the same allowlist logic as section 3; it is not a built-in Spring Security class. Wire the `ReactiveOpaqueTokenIntrospector` bean actually used by the WebFlux chain, rather than assuming a Servlet `OpaqueTokenIntrospector` bean automatically applies to Reactive.

`WebTestClient` test when the context configures a Reactive opaque-token resource server and test introspector:

```java
webTestClient.get()
    .uri("/api/reports")
    .headers(h -> h.setBearerAuth("reader-token"))
    .exchange()
    .expectStatus().isOk();

webTestClient.get()
    .uri("/api/reports")
    .headers(h -> h.setBearerAuth("guest-token"))
    .exchange()
    .expectStatus().isForbidden();
```

`SecurityMockServerConfigurers.mockOpaqueToken()` suits testing rules against mocked authentication in WebFlux; just like Servlet's `opaqueToken()`, it does not prove the introspector and mapper ran. Use a Bearer header when the goal is attribute mapping from introspection over the HTTP path.

## 11. Test matrix for anomalous data

Suppose the endpoint policy requires exact `ROLE_REPORT_VIEWER`:

| Introspection result | Mapping result | Expected status |
| --- | --- | --- |
| `active=true`, `app_roles=["REPORT_VIEWER"]` | Has `ROLE_REPORT_VIEWER` | `200` |
| `active=true`, `app_roles=["REPORT_ADMIN"]` | Only has `ROLE_REPORT_ADMIN` | `403` under viewer-only policy |
| `active=true`, `app_roles=["SUPER_ADMIN"]` | No roles added | `403` |
| `active=true`, `app_roles=[]` | No roles added | `403` |
| `active=true`, missing `app_roles` | No roles added | `403` |
| `active=true`, `app_roles="REPORT_VIEWER"` | Wrong type, no roles added | `403` |
| `active=true`, `app_roles=[123]` | No roles added from wrong-typed element | `403` |
| Inactive or revoked token | No valid principal created | `401` |
| No token sent | Unauthenticated | `401` |

These expectations apply to the sample filter chain without form login or custom entry point/access-denied handlers. If the application configures different error responses, verify status/body against the actual HTTP contract.

Do not check only HTTP status codes: when endpoints return data or cause side effects, assert the payload or verify that services/repositories are not called for unauthorized requests. For write APIs with CSRF enabled, provide a valid CSRF token in tests so CSRF errors are not mistaken for role errors.

## 12. Common mistakes and how to avoid them

**Assuming `opaqueToken().attributes(...)` automatically generates `GrantedAuthority`.** This post-processor builds a mocked authentication; it does not run the application mapper. Test mapping with unit tests and Bearer HTTP tests.

**Having only a `200` test after manually setting `authorities(...)`.** That test proves the rule allows an existing authority, not that source attributes are converted properly.

**Prepending a role prefix to every value.** An unexpected attribute can create unintended authorities outside policy. Maintain an explicit allowlist, validate data types, and enforce case sensitivity.

**Equating OAuth scopes with application roles.** `SCOPE_reports.read` is not `ROLE_REPORT_VIEWER`; `hasRole("REPORT_VIEWER")` checks `ROLE_REPORT_VIEWER` by default, while `hasAuthority("...")` matches the exact full string.

**Assuming a global role suffices for every tenant.** Verify `tenant_id` and data-access constraints when policy requires tenant isolation.

**Swallowing introspection errors and creating a fallback principal.** Revoked tokens, inactive introspection results, credential errors, or network errors must never be converted into valid permissions just to keep an endpoint running.

**Changing the introspector without verifying wiring.** When multiple filter chains or multiple beans exist, the mapper class might be right while HTTP still uses another bean. A Bearer HTTP test flowing through the security chain exposes the issue.

**Ignoring introspection caching.** If the application caches results, the delay before noticing a revoked token or role change depends on the cache TTL. Test caching policies separately if used.

**Relying solely on `@WithMockUser`.** It cannot prove an opaque token was introspected and its permissions mapped. Pick the right tool for the layer being tested.

## 13. Completion checklist

- Schema, data types, and trust source defined for each introspection attribute.
- Allowlist `app_roles` → `ROLE_*` and rule `scope` → `SCOPE_*` agreed upon.
- Decorator preserves authorities already accepted by the delegate and grants no unknown or wrong-typed roles.
- Invalid tokens return authentication errors; valid tokens lacking permissions return authorization errors per API contract.
- Unit tests cover valid role, unknown role, missing attribute, empty collection, wrong type, multiple roles, and preserved scopes.
- `opaqueToken()` tests are used to verify behavior with mocked authentication.
- At least one Bearer HTTP test flows through the introspector/decorator to verify mapping is actually applied.
- When multiple permissions are required simultaneously, all scope/role combinations are tested.
- For multi-tenant business rules, both matching-role-wrong-tenant and data-scoping constraints are tested.
- For WebFlux, the appropriate `ReactiveOpaqueTokenIntrospector` and `WebTestClient` are used.

**Expected outcome:** only valid attributes returned by trusted introspection produce authorities recognized by the application. Combining mapper unit tests, authorization tests with `opaqueToken()`, and Bearer HTTP tests catches both role-conversion bugs and wiring bugs, while cleanly separating unauthenticated requests (`401`) from authenticated but unauthorized requests (`403`).
