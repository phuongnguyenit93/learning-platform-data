# @Secured and role mapping

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, a security token serves as evidence for an API to determine **who is calling** and **what they are allowed to do**. This lesson focuses on how Spring Security protects Java methods with `@Secured`, how roles in an access token are mapped to `GrantedAuthority`, and what trust boundaries must be preserved when authenticating and authorizing with JWTs, opaque tokens, and OAuth 2.0/OIDC.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the role of `@Secured` in **method security** and distinguish it from access token validation.
- Distinguish `role`, `authority`, `scope`, and `claim`; understand why `ROLE_ADMIN` and `SCOPE_orders.read` are not automatically interchangeable.
- Configure `@EnableMethodSecurity(securedEnabled = true)`, protect a method, and map role claims from a verified access token into `GrantedAuthority`.
- Identify scenarios returning 401/403, risks of incorrect authority assignment, self-invocation issues, and the limitations of role-based authorization.

## 2. Placing `@Secured` in the right spot in the security flow

A system using bearer access tokens typically follows these steps:

```mermaid
flowchart LR
    A["Client sends access token"] --> B["Resource server validates token"]
    B --> C["Create Authentication and authorities"]
    C --> D["Invoke service via Spring proxy"]
    D --> E{"@Secured permits?"}
    E -->|Yes| F["Execute method"]
    E -->|No| G["Deny access"]
```

These are **two distinct decisions**:

1. **Authentication:** Is the token valid, unexpired, and intended for this API? For JWTs, the resource server verifies the signature and required claims such as `iss`, `exp`, `nbf`, and **must ensure `aud` is checked per the API's requirements**. For opaque tokens, the API typically asks the authorization server to introspect the token and checks the returned status/attributes.
2. **Authorization:** Does the post-authentication `Authentication` object have the required permissions for the method? `@Secured` primarily inspects the list of `GrantedAuthority` instances and does not itself read or verify tokens.

**Principle:** Never convert an arbitrary claim from a request into an authority before the token has been verified. Never trust client-sent headers like `X-Role: ADMIN`.

### Distinguishing key concepts

| Concept | Meaning | Example |
|---|---|---|
| **Claim** | Attribute included by the token issuer | `sub`, `aud`, `roles`, `scope` |
| **Scope** | Permission boundary granted to an access token/client in an OAuth 2.0 context | `orders.read` |
| **Role** | Business responsibility group of a user or service account | `ADMIN`, `SUPPORT` |
| **GrantedAuthority** | Permission string used by Spring Security when making decisions | `ROLE_ADMIN`, `SCOPE_orders.read` |
| **`@Secured`** | Method access constraint based on authority strings | `@Secured("ROLE_ADMIN")` |

Common Spring Security conventions: an internal role `ADMIN` is represented as the `ROLE_ADMIN` authority; an OAuth 2.0 scope `orders.read` typically becomes `SCOPE_orders.read`. These are **mapping conventions**, not a guarantee that every IdP issues tokens with those exact names.

An **access token** is the appropriate token type for a resource server to make API access decisions. A **refresh token** is used to request new access tokens, not as a credential to call business APIs. An **ID token** in OIDC describes an authentication session for a client and should not be used in place of an access token to authorize API calls. Although JWTs and opaque tokens differ in how they are verified, `@Secured` still looks at `Authentication.getAuthorities()` after the authentication step.

## 3. Enabling method security and using `@Secured`

In modern Spring Security using `@EnableMethodSecurity`, `@PreAuthorize` support is usually enabled by default, whereas **`@Secured` must be enabled explicitly**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity(securedEnabled = true)
public class MethodSecurityConfig {
}
```

Annotate the service with `org.springframework.security.access.annotation.Secured`:

```java
import org.springframework.security.access.annotation.Secured;
import org.springframework.stereotype.Service;

@Service
public class MaintenanceService {

    @Secured("ROLE_ADMIN")
    public String adminReport() {
        return "Báo cáo quản trị";
    }

    @Secured({"ROLE_ADMIN", "ROLE_AUDITOR"})
    public String auditSummary() {
        return "Tóm tắt kiểm toán";
    }
}
```

- `adminReport()` requires the **exact** authority `ROLE_ADMIN`.
- `auditSummary()` permits **either** `ROLE_ADMIN` **or** `ROLE_AUDITOR` (OR logic).
- `@Secured("ADMIN")` is not equivalent to `@Secured("ROLE_ADMIN")` if `Authentication` only holds `ROLE_ADMIN`. Keep authority naming conventions consistent.
- `@Secured` can be placed at the class level to apply to multiple methods, then overridden with specific annotations on methods needing distinct rules.
- `@Secured` support relies on Spring AOP/proxies under the default configuration. The method must be invoked **through a Spring-managed bean** for permission checks to run.

The `MaintenanceService` example only illustrates authorization boundaries; in a real project, business logic inside the method must properly handle errors, transactions, and data-level permissions.

### How does `@Secured` differ from `@PreAuthorize`?

| Requirement | `@Secured` | `@PreAuthorize` |
|---|---|---|
| Only ADMIN may call | `@Secured("ROLE_ADMIN")` | `@PreAuthorize("hasRole('ADMIN')")` |
| ADMIN **or** AUDITOR | `@Secured({"ROLE_ADMIN", "ROLE_AUDITOR"})` | `@PreAuthorize("hasAnyRole('ADMIN', 'AUDITOR')")` |
| ADMIN **and** a specific scope | Cannot directly express AND logic | `@PreAuthorize("hasRole('ADMIN') and hasAuthority('SCOPE_reports.export')")` |
| Record ownership check | Not suitable | `@PreAuthorize("@documentPolicy.canRead(authentication, #id)")` |

`@Secured` accepts a list of authority names and **does not parse SpEL expressions** like `@PreAuthorize`. When you need to combine roles, scopes, tenant, ownership, or parameter conditions, choose a richer expression or policy mechanism.

## 4. Role mapping from JWT to `GrantedAuthority`

Suppose the authorization server issues a verified **access token** with an illustrative payload:

```json
{
  "iss": "https://idp.example.test/realms/acme",
  "aud": ["orders-api"],
  "sub": "user-123",
  "scope": "orders.read orders.write",
  "roles": ["SUPPORT"]
}
```

The example shows only the relevant claims; a real JWT also has a header, signature, and required time claims. This token **does not automatically produce** `ROLE_SUPPORT` in Spring. The application must perform the mapping:

| Trusted input data | Mapping | Resulting authority |
|---|---|---|
| `scope: "orders.read orders.write"` | Default `JwtGrantedAuthoritiesConverter` | `SCOPE_orders.read`, `SCOPE_orders.write` |
| `roles: ["SUPPORT"]` | Application-defined converter | `ROLE_SUPPORT` |
| `roles: ["ADMIN"]` | Converter with allowed-role policy | `ROLE_ADMIN` |
| Missing `roles` | Do not infer a role | Only other granted authorities are present |

### Spring Resource Server configuration example

The following configuration preserves default scope mapping and maps only **roles allowed by the application**. The example assumes the `roles` claim is a string array in an access token issued by a **trusted issuer**, with an `aud` matching the resource server:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity(securedEnabled = true)
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            Converter<Jwt, ? extends AbstractAuthenticationToken> jwtConverter
    ) throws Exception {
        http.authorizeHttpRequests(requests -> requests
                .anyRequest().authenticated()
        ).oauth2ResourceServer(resourceServer -> resourceServer
                .jwt(jwt -> jwt.jwtAuthenticationConverter(jwtConverter))
        );
        return http.build();
    }

    @Bean
    Converter<Jwt, AbstractAuthenticationToken> jwtConverter() {
        JwtGrantedAuthoritiesConverter scopeConverter =
                new JwtGrantedAuthoritiesConverter();
        Set<String> supportedRoles = Set.of("ADMIN", "SUPPORT", "AUDITOR");

        return jwt -> {
            Set<GrantedAuthority> authorities =
                    new HashSet<>(scopeConverter.convert(jwt));

            List<String> roles = jwt.getClaimAsStringList("roles");
            if (roles != null) {
                roles.stream()
                        .filter(supportedRoles::contains)
                        .map(role -> new SimpleGrantedAuthority("ROLE_" + role))
                        .forEach(authorities::add);
            }

            return new JwtAuthenticationToken(jwt, authorities);
        };
    }
}
```

Decoder configuration can start with a trusted issuer:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.test/realms/acme
```

**One more mandatory step in a real system:** configure **audience validation** to accept only access tokens intended for this API, such as `orders-api`. Configuring `issuer-uri` alone should not be treated as sufficient audience binding. How audience is declared depends on the Spring Boot/Spring Security version; you can use built-in configuration properties or add an `OAuth2TokenValidator<Jwt>` for `aud`.

Notes on the example:

- `scopeConverter.convert(jwt)` preserves `SCOPE_*`; replacing the entire list with roles would accidentally drop scope-based controls.
- `supportedRoles` is the set of roles **accepted by the system**, not an authentication mechanism. The actual source of permissions must still be determined by the trusted issuer. Avoid turning arbitrary strings in the token into privileged roles without rules.
- Converting `SUPPORT` into `ROLE_SUPPORT` happens **once at the authentication boundary**, allowing all services to use consistent authority names.
- If the system has multiple issuers, tenants, or clients, define separate mapping policies per trust context; the same string `ADMIN` from two sources does not inherently carry the same permission scope.
- Before deploying, ensure the resource-server, JWT, and method-security dependencies match your Spring version.

### From token to method: a concrete scenario

Suppose a `GET /audits/summary` request is authenticated with a JWT having `roles: ["SUPPORT"]` and `scope: "orders.read"`. The converter produces:

```text
Authentication
  principal  = Jwt(sub=user-123)
  authorities:
    - ROLE_SUPPORT
    - SCOPE_orders.read
```

If the endpoint calls `MaintenanceService.auditSummary()`, `@Secured({"ROLE_ADMIN", "ROLE_AUDITOR"})` **denies** access because neither role matches. Having `SCOPE_orders.read` does not satisfy the `ROLE_ADMIN` or `ROLE_AUDITOR` requirement. Likewise, an administrative role does not automatically grant an order-writing scope if another layer also enforces scopes.

## 5. Role mapping with OAuth 2.0/OIDC and opaque tokens

**There is no universal standard requiring every provider to place roles in a `roles` claim.** In practice:

- An IdP may issue `roles`, `groups`, or `permissions` claims.
- Some providers use nested structures, such as `realm_access.roles` or `resource_access.<client>.roles`. Read the exact structure committed by the provider, validate data types, and identify whether the roles belong to the realm or a specific application.
- OIDC login in a client web application can produce an `OidcUser` and authorities from `OidcUserService`/`GrantedAuthoritiesMapper`. That is a different flow from a **resource server receiving a bearer JWT** and using `JwtAuthenticationConverter`; do not mistakenly apply one's converter to the other.
- With an **opaque access token**, the resource server receives an introspection result from the authorization server. If `ROLE_*` is needed, map trusted introspection attributes into authorities when building `Authentication` (for example, via `OpaqueTokenIntrospector` or an adapter appropriate to your version). `@Secured` does not need to know whether the original token was JWT or opaque.

Example mapping policy agreed upon by security and business teams:

| Attribute from trusted source | Application role | Service permission |
|---|---|---|
| `roles = ["support_agent"]` | `ROLE_SUPPORT` | View permitted support screens |
| `roles = ["security_auditor"]` | `ROLE_AUDITOR` | View audit reports |
| `roles = ["platform_admin"]` | `ROLE_ADMIN` | Perform designated administrative actions |

The claim names and mappings in the table are design examples. Avoid automatically uppercasing external group names and prepending `ROLE_` without an explicit transformation policy.

## 6. Combining method security with token and data protection

`@Secured` is a useful control layer, but the decision to allow a method call is meaningful **only after the token has passed the proper verification chain**.

**At the token/resource server layer:**

1. Use HTTPS and confirm the bearer token arrives over a supported channel.
2. For JWTs, verify the signature, allowed algorithms/keys, issuer, expiration, and audience; do not accept arbitrary algorithms or issuers from the token.
3. For opaque tokens, introspect over a trusted channel and accept only active tokens matching the intended purpose/API per policy.
4. Avoid storing access tokens in logs, URLs, exceptions, or unprotected storage; have a strategy for short lifetimes, revocation, and handling stolen tokens. Revoking a refresh token **does not automatically invalidate** unexpired JWT access tokens without additional mechanisms.

**At the method and data layer:**

1. Convert roles/scopes from trusted sources into authorities via explicit mapping.
2. Use `@Secured` for role-based gates, e.g., restricting report-generation methods to the audit role.
3. Enforce permissions on **specific resources** at the policy/domain layer: is the user allowed to view order `orderId` belonging to that tenant? `ROLE_SUPPORT` by itself does not prove permission for every record.
4. Keep authorization logic on the server; do not rely on hidden UI buttons or frontend-asserted roles.

### Why are tenant and ownership checks needed?

Suppose two users both have `ROLE_SUPPORT` but belong to tenants A and B. If the method only uses:

```java
@Secured("ROLE_SUPPORT")
public String getTicket(String ticketId) {
    // Read ticket data ...
    return ticketId;
}
```

then both pass the **role check**, even though one must not view tickets from the other tenant. You must add a tenant/ownership check policy inside the service or use `@PreAuthorize` with a policy bean:

```java
@PreAuthorize("hasRole('SUPPORT') and @ticketPolicy.canRead(authentication, #ticketId)")
public TicketDto readTicket(String ticketId) {
    return ticketService.read(ticketId);
}
```

`TicketPolicy` and `TicketService` in this example are hypothetical domain components; rules must be based on authoritative data and the authenticated subject.

## 7. Common mistakes

| Symptom | Common cause | Resolution |
|---|---|---|
| Claim `roles: ["ADMIN"]` is present, yet `@Secured("ROLE_ADMIN")` returns 403 | Claim was not converted into `GrantedAuthority("ROLE_ADMIN")` | Check the converter and `Authentication.getAuthorities()` |
| Used `@Secured("ADMIN")` while authorities are `ROLE_ADMIN` | Prefix mismatch | Use exact matching authority names |
| Annotation has no effect | `securedEnabled` not enabled or method does not run via Spring proxy | Enable configuration; call through a managed bean |
| `this.adminReport()` within the same service is not blocked as expected | **Self-invocation** bypasses the proxy under standard AOP configuration | Move protected functionality to a separate bean and invoke via that bean |
| Token has the right scope but lacks the role | Scope and role are distinct authorities | Review business requirements; do not automatically treat scopes as roles |
| User just had role removed, yet old JWT still grants access | Previously issued JWT retains old claims until expired/invalidated | Short-lived access tokens, revocation strategy, or current-permission checks for sensitive operations |
| Right role, wrong tenant accessed | Checked only role, omitted data-object check | Add ownership/tenant controls in domain policy |

**401 vs 403:** For bearer-token APIs, requests missing a token or carrying an invalid token typically receive **401 Unauthorized**. Authenticated requests lacking the required authority typically receive **403 Forbidden**. Final status codes also depend on entry point configuration, exception handling, and where access is denied.

**Proxy scope:** Do not rely on `@Secured` on `private` methods or internal calls that bypass the proxy; for `final` methods, understand proxy-mode limitations as well. Place controls at method boundaries that Spring can intercept and test actual call paths.

## 8. Testing both mapping and authorization decisions

A test that only injects `ROLE_ADMIN` via `@WithMockUser(roles = "ADMIN")` verifies method security, **but does not prove** the converter reads JWTs correctly. Test both layers independently and add integration tests when token flows are critical.

| Input/condition | Method | Expected outcome |
|---|---|---|
| Authorities contain `ROLE_ADMIN` | `adminReport()` | Allowed |
| Contains only `ROLE_AUDITOR` | `adminReport()` | Denied |
| Contains only `ROLE_AUDITOR` | `auditSummary()` | Allowed |
| Contains only `SCOPE_orders.read` | `auditSummary()` | Denied |
| Valid JWT with `roles: ["ADMIN"]` | Through converter then `adminReport()` | Authorities include `ROLE_ADMIN`, allowed |
| JWT with wrong `roles` type or unsupported role | Through converter | No privileged role generated |
| JWT with wrong issuer/audience/expired | Call protected API | Blocked at token authentication layer |

Service-level test example for method security (assuming test context loads `SecurityConfig` and `spring-security-test` dependency):

```java
@SpringBootTest
class MaintenanceSecurityTest {

    @Autowired
    MaintenanceService service;

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanViewAdminReport() {
        assertThat(service.adminReport()).isEqualTo("Báo cáo quản trị");
    }

    @Test
    @WithMockUser(roles = "AUDITOR")
    void auditorCannotViewAdminReport() {
        assertThatThrownBy(() -> service.adminReport())
                .isInstanceOf(AccessDeniedException.class);
    }
}
```

Corresponding test imports include `@Test` (JUnit Jupiter), `@Autowired`, `@SpringBootTest`, `@WithMockUser`, `AccessDeniedException`, and AssertJ assertions. This tests *method rules*, not the decoder or JWT signature/audience verification. When using MockMvc with mock tokens, distinguish test-supplied authorities from authorities produced by the **real converter**.

## 9. Design principles to remember

- **The issuer grants permissions**, while the resource server verifies the token and enforces policy. Clients must never determine roles via self-supplied input.
- **Consistent mapping:** Services sharing a role concept must agree on names, prefixes, and claim sources. Explicit mapping prevents a single claim from having ambiguous meanings.
- **Least privilege:** Do not turn every IdP group into `ROLE_ADMIN`; do not allow tokens from another API via loose audience checks; do not infer roles from scopes in ways that broaden permissions beyond policy.
- **Choose the right constraint type:** `@Secured` suits simple authority checks; `@PreAuthorize` or domain policies suit AND conditions, scopes, ownership, tenants, and dynamic data.
- **Enforce at the point of use:** Hiding UI elements and blocking URLs are helpful, but methods performing sensitive actions still need controls matching their call paths.
- **Account for token lifecycle:** When changing or revoking permissions, define when new permissions take effect against unexpired tokens, and mitigate stolen or replayed access tokens.

## 10. Self-practice

1. Given an access token with `scope: "reports.read"` and `roles: ["AUDITOR"]`, list the authorities produced by the converter in section 4 and determine whether the caller passes `@Secured("ROLE_ADMIN")` or `@Secured({"ROLE_ADMIN", "ROLE_AUDITOR"})`.
2. Change the payload to `roles: ["admin"]` (lowercase). Explain why the example converter does **not** automatically grant `ROLE_ADMIN` and how to build an explicit mapping policy if the real IdP uses `admin`.
3. A controller calls `ticketService.readTicket(ticketId)` and the user has `ROLE_SUPPORT`. Describe the additional policy needed to prevent reading another tenant's ticket.
4. Write tests proving: (a) a user with `ROLE_AUDITOR` can call `auditSummary()`; (b) a user with only `SCOPE_orders.read` is denied; (c) a JWT with the wrong audience cannot reach the service invocation step.

**Self-check:** If you can explain the path **verified access token → controlled claim mapping → `GrantedAuthority` → `@Secured` → data policy**, you understand where method security fits in the token trust model.
