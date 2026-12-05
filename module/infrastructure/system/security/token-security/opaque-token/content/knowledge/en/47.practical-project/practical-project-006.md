# Mapping Scopes to Authorities

## 1. Project Problem

An opaque access token does not expose claims for the Resource Server to read on its own. The Resource Server (RS) sends the token to the Authorization Server (AS) via introspection; the AS returns the `active` status and permitted metadata, such as `scope`, `aud`, `client_id`, `sub`, and `exp`.

After verifying the token, the RS needs to turn the granted permissions into concrete access decisions. In Spring Security, this decision is typically based on `GrantedAuthority`. This project builds an explicit rule to map OAuth scopes to application authorities, then applies that rule to endpoints and service methods.

For example, the AS issues the scope `orders.read`. The RS verifies that the token is active and has the correct audience `orders-api`, then maps that scope to the authority `PERM_ORDER_READ`. The endpoint for reading orders requires this exact authority. A token with only `orders.write` does not automatically gain permission to read or approve orders.

**Scopes and authorities are related, but not synonymous:**

- **OAuth scope** is a permission granted by the AS to an access token within a resource context.
- **Spring authority** is the permission name the application uses to check authorization.
- **Application role** such as `ROLE_ADMIN` represents a role in the application model; a role should not be inferred from a similarly named scope.
- **Object-level permission** is permission on a specific resource, such as whether a user may view an order belonging to their tenant. Broad scopes do not replace this check.

### 1.1. Learning Objectives

After this project, learners can:

- Read scopes from the introspection response without decoding the opaque token.
- Distinguish scopes, authorities, roles, and permissions on individual resources.
- Design an allowlist-based scope-to-authority mapping table.
- Write a custom `OpaqueTokenIntrospector` to add application authorities.
- Validate audience before trusting a token's scopes.
- Apply `hasAuthority` and `@PreAuthorize` to endpoints/services.
- Preserve the deny-by-default principle when scopes are missing, unknown, or invalid.
- Write tests for valid scopes, missing scopes, unknown scopes, wrong audience, inactive tokens, and tenant boundaries.

### 1.2. Deliverables

| Component | Expected Outcome |
| --- | --- |
| Authorization Server | Issues opaque tokens with policy-governed scopes and the Orders API audience |
| Introspection | Returns `active`, `scope`, `aud`, expiry, and metadata per contract |
| Scope mapper | Maps only scopes present in the allowlist |
| Resource Server | Verifies active/audience before creating authorities |
| HTTP security | Endpoints require the minimum authority for each action |
| Service security | Sensitive permissions are checked at the service boundary |
| Domain layer | Tenant and per-order permissions are checked separately |
| Tests | Includes positive/negative tests and proves no privilege escalation |

## 2. Processing Flow from Token to Access Decision

### 2.1. Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders Resource Server
    participant A as Authorization Server
    participant M as Scope-to-authority mapper
    participant P as Authorization policy

    C->>R: Request + Bearer opaque token
    R->>A: Introspection request (authenticated RS)
    A-->>R: active, aud, scope, exp, sub
    R->>R: Validate active, audience and expiry
    R->>M: Trusted introspection principal
    M->>M: Allowlist scope -> GrantedAuthority
    M-->>R: Authenticated principal + authorities
    R->>P: Check required authority
    P-->>R: Permit or deny
```

Important ordering:

1. The RS receives the Bearer token from the Authorization header.
2. The RS authenticates itself to the introspection endpoint using client authentication or mTLS as configured.
3. The AS returns the introspection response.
4. The introspector verifies the token is active; the RS checks that the audience is intended for its own resource.
5. The mapper reads scopes from the introspection-authenticated principal.
6. The mapper adds only authorities declared in the allowlist.
7. Spring Security checks the authority required by the endpoint/service.
8. The domain service continues checking permissions on the specific tenant and object.

Do not create authorities before the token is successfully introspected. Do not take scopes from query parameters, request bodies, arbitrary headers, or client-supplied data.

### 2.2. Why Should Opaque Tokens Not Be Decoded?

An opaque token is an identifier/credential string managed by the AS. There is no guarantee that the token is a JWT or contains decodable JSON. Permission extraction must rely on a trusted introspection response:

```text
opaque token
  -- introspection -->
trusted metadata
  -- allowlist mapping -->
GrantedAuthority
```

If the token is inactive, introspection fails, or the audience does not match, the RS must not use scopes to grant permissions.

## 3. Designing the Scope and Authority Contract

### 3.1. Scope Matrix for the Orders API

The project uses independent scopes:

| OAuth scope | Meaning | Application authority |
| --- | --- | --- |
| `orders.read` | Read order lists/details within the permitted scope | `PERM_ORDER_READ` |
| `orders.write` | Create or update orders | `PERM_ORDER_WRITE` |
| `orders.approve` | Approve orders | `PERM_ORDER_APPROVE` |
| `orders.refund` | Initiate refunds per policy | `PERM_ORDER_REFUND` |

These scopes do not imply one another. Having `orders.write` does not mean having `orders.read`; having `orders.approve` does not automatically allow `orders.refund`. If business logic requires an encompassing permission, express it explicitly in policy and tests rather than inferring it from scope names.

### 3.2. Distinguishing Types of Permissions

| Concept | Example | Where Decided |
| --- | --- | --- |
| Scope | `orders.read` | Issued into the token by the AS |
| Authority | `PERM_ORDER_READ` | Created by the RS from verified scopes |
| Role | `ROLE_SUPPORT` | Separate trusted identity/role policy |
| Tenant context | `tenant_id=tenant-17` | Verified claim/identity and tenant policy |
| Object permission | Whether order `ord-123` can be read | Domain service/repository policy |

Do not map `orders.admin` to `ROLE_ADMIN` just because the name contains "admin". A role can unlock permissions across multiple modules; a scope usually has meaning only within a specific resource/API. If the application needs roles, define a separate role claim/authority, controlling its issuer and mapping separately.

### 3.3. Allowlist Instead of Arbitrary Authority Creation

Do not create authorities by prepending a prefix to every received scope string. That makes the application contract directly dependent on every value the AS might issue, including experimental scopes or scopes not meant for this RS.

Use a static or reviewed configuration allowlist:

```text
orders.read     -> PERM_ORDER_READ
orders.write    -> PERM_ORDER_WRITE
orders.approve  -> PERM_ORDER_APPROVE
orders.refund   -> PERM_ORDER_REFUND
unknown.scope   -> no application authority
```

Unknown scopes must not become application permissions. The standard `SCOPE_unknown.scope` authority provided by the Spring introspector may be kept for diagnostics, but no endpoint should grant access based on that authority.

### 3.4. Minimum Authority per Endpoint

| HTTP method | Route | Required Authority |
| --- | --- | --- |
| GET | `/orders`, `/orders/{id}` | `PERM_ORDER_READ` |
| POST | `/orders` | `PERM_ORDER_WRITE` |
| PUT/PATCH | `/orders/{id}` | `PERM_ORDER_WRITE` |
| POST | `/orders/{id}/approve` | `PERM_ORDER_APPROVE` |
| POST | `/orders/{id}/refund` | `PERM_ORDER_REFUND` |

Each route requires only the necessary permission. Do not use `authenticated()` as the final policy for sensitive business endpoints.

## 4. Introspection Response and Input Data

### 4.1. Example Response

A shortened RFC 7662 response example for the Orders API:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "client_id": "orders-bff",
  "aud": ["orders-api"],
  "scope": "orders.read orders.approve",
  "exp": 1796500000,
  "iat": 1796496400,
  "tenant_id": "tenant-17"
}
```

This is metadata from the AS, not content decoded from the opaque token. In production, expose only the fields the RS actually needs. `tenant_id` in the example is only trustworthy if the AS guarantees the provenance and semantics of the claim; the domain still must verify tenant/resource ownership.

### 4.2. How Can Scopes Be Represented?

RFC 7662 describes `scope` as a space-delimited string of scopes. Some ASs or adapters may return a collection for internal integration. The mapper must follow the agreed contract:

- String: split on whitespace and discard empty elements.
- Collection: accept only String elements.
- Null or unsupported data types: treat as no scopes; do not create authorities.
- Do not automatically read `scp`, `permissions`, `roles`, or other claims without a clear contract.

Do not use substring matching. For example, `orders.read.all` must not be treated as `orders.read`; matching must be exact.

### 4.3. Audience as the Scope Boundary

Scopes apply only within the appropriate resource context. A token with `orders.read` whose audience is only `billing-api` must not grant read access to the Orders API.

The RS must verify the expected audience, such as `orders-api`, according to the AS contract. `aud` may be a single string or a collection of strings. If the audience is missing, incorrect, or the claim has the wrong type, reject authentication for that resource.

## 5. Configuring Spring Security Resource Server

Example Servlet application configuration with opaque token introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
```

The credentials above are the RS's credentials for calling the introspection endpoint, not the user's access token. Place the secret in a secret manager or the environment's secret injection mechanism; never commit real values.

### 5.1. SecurityFilterChain

```java
@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("PERM_ORDER_READ")
                .requestMatchers(HttpMethod.POST, "/orders")
                    .hasAuthority("PERM_ORDER_WRITE")
                .requestMatchers(HttpMethod.PUT, "/orders/**")
                    .hasAuthority("PERM_ORDER_WRITE")
                .requestMatchers(HttpMethod.PATCH, "/orders/**")
                    .hasAuthority("PERM_ORDER_WRITE")
                .requestMatchers(HttpMethod.POST, "/orders/*/approve")
                    .hasAuthority("PERM_ORDER_APPROVE")
                .requestMatchers(HttpMethod.POST, "/orders/*/refund")
                    .hasAuthority("PERM_ORDER_REFUND")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(resourceServer ->
                resourceServer.opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
```

This is a skeleton for the Servlet stack. Verify the route matchers against your actual endpoint structure and place specific rules before general rules. If the application has public endpoints, declare `permitAll()` explicitly. `anyRequest().authenticated()` only requires authentication; business endpoints must still have appropriate authority rules.

### 5.2. Spring Default Authorities

Spring Security's default opaque token introspector typically converts scopes into authorities prefixed with `SCOPE_`:

| Scope in introspection | Default authority |
| --- | --- |
| `orders.read` | `SCOPE_orders.read` |
| `orders.write` | `SCOPE_orders.write` |

If you only need scope-based policies, you can use them directly:

```java
.requestMatchers(HttpMethod.GET, "/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

This project adds business-domain authorities (`PERM_ORDER_READ`) to illustrate custom mapping. Keep prefixes and conventions consistent; do not mix `ROLE_`, `SCOPE_`, and `PERM_` arbitrarily.

## 6. Writing a Custom OpaqueTokenIntrospector

### 6.1. Implementation Rules

The custom introspector will:

1. Delegate the introspection call to Spring's standard delegate.
2. Proceed only after the delegate has confirmed the token is active.
3. Verify the audience is intended for `orders-api`.
4. Read scopes from the returned principal.
5. Preserve authorities created by the delegate.
6. Add business authorities only for scopes present in the allowlist.
7. Return a new principal while preserving the necessary attributes.

Do not parse the introspection HTTP response manually inside a controller. Centralize verification and mapping logic at the security boundary.

### 6.2. Implementation

```java
package com.example.orders.security;

import java.util.Arrays;
import java.util.Collection;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ScopeMappingOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Map<String, String> authorityByScope;
    private final String expectedAudience;

    public ScopeMappingOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            Map<String, String> authorityByScope,
            String expectedAudience) {
        this.delegate = delegate;
        this.authorityByScope = Map.copyOf(authorityByScope);
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate performs the authenticated RFC 7662 introspection
        // and rejects inactive/invalid tokens.
        OAuth2AuthenticatedPrincipal principal = this.delegate.introspect(token);

        if (!hasAudience(principal.getAttribute("aud"), this.expectedAudience)) {
            throw new OAuth2IntrospectionException(
                    "Token is not intended for this resource server");
        }

        Set<GrantedAuthority> authorities =
                new HashSet<>(principal.getAuthorities());

        for (String scope : readScopes(principal.getAttribute("scope"))) {
            String mappedAuthority = this.authorityByScope.get(scope);
            if (mappedAuthority != null) {
                authorities.add(new SimpleGrantedAuthority(mappedAuthority));
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
                principal.getName(),
                principal.getAttributes(),
                authorities);
    }

    private static Set<String> readScopes(Object rawScope) {
        if (rawScope instanceof String value) {
            return Arrays.stream(value.trim().split(" +"))
                    .filter(scope -> !scope.isBlank())
                    .collect(Collectors.toUnmodifiableSet());
        }

        if (rawScope instanceof Collection<?> values) {
            return values.stream()
                    .filter(String.class::isInstance)
                    .map(String.class::cast)
                    .filter(scope -> !scope.isBlank())
                    .collect(Collectors.toUnmodifiableSet());
        }

        return Set.of();
    }

    private static boolean hasAudience(Object rawAudience, String expected) {
        if (rawAudience instanceof String value) {
            return expected.equals(value);
        }

        if (rawAudience instanceof Collection<?> values) {
            return values.stream()
                    .anyMatch(value -> expected.equals(value));
        }

        return false;
    }
}
```

Key points to note:

- The delegate must be a trusted introspector configured with the RS's endpoint and client authentication.
- Missing or wrong audience causes the token to be rejected for the Orders API.
- The mapper matches scopes strictly and does not create permissions from arbitrary strings.
- The mapper retains standard authorities created by the delegate, such as `SCOPE_orders.read`.
- `PERM_*` are business permissions defined by the RS's allowlist.
- The code assumes Java 17+ and Spring Security with the imported APIs; adjust packages/versions if the project uses another version.
- If the AS has a response contract different from RFC 7662, write an explicit adapter and test the schema; do not guess claim names.

### 6.3. Registering the Bean

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector delegate =
                new NimbusOpaqueTokenIntrospector(
                        introspectionUri, clientId, clientSecret);

        Map<String, String> mapping = Map.of(
                "orders.read", "PERM_ORDER_READ",
                "orders.write", "PERM_ORDER_WRITE",
                "orders.approve", "PERM_ORDER_APPROVE",
                "orders.refund", "PERM_ORDER_REFUND"
        );

        return new ScopeMappingOpaqueTokenIntrospector(
                delegate, mapping, "orders-api");
    }
}
```

When an application declares a custom `OpaqueTokenIntrospector` bean, the Resource Server uses that bean instead of the default auto-configured introspector. Check the wiring in the application context to avoid accidentally calling the wrong endpoint or creating two introspection paths.

In systems requiring mTLS, a custom HTTP client, timeout/retry, or a dedicated connection pool, configure the delegate according to the AS's requirements. Never disable TLS certificate validation just to make the lab run.

## 7. Using Authorities in Controllers and Services

### 7.1. Endpoint Authorization

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping
    public List<OrderSummary> listOrders() {
        return orderService.listVisibleOrders();
    }

    @PostMapping
    public OrderView createOrder(@RequestBody CreateOrderRequest request) {
        return orderService.create(request);
    }

    @PostMapping("/{orderId}/approve")
    public OrderView approve(@PathVariable String orderId) {
        return orderService.approve(orderId);
    }
}
```

Controllers do not need to read scopes or parse the Authorization header themselves. The filter chain has already authenticated the token and applied authority rules before invoking the handler.

### 7.2. Service-Level Authorization

Sensitive operations need to be protected right at the service boundary so they cannot be bypassed when the service is invoked from another controller or message handler.

```java
@Service
public class OrderApprovalService {

    @PreAuthorize("hasAuthority('PERM_ORDER_APPROVE')")
    public OrderView approve(String orderId) {
        // Load the order and perform domain-level authorization.
        return approveWithinAllowedTenant(orderId);
    }
}
```

`@EnableMethodSecurity` must be enabled. Ensure methods are called through the Spring proxy in a way supported by method security; self-invocation within the same bean can bypass proxy interception.

### 7.3. Scopes Do Not Replace Object-Level Authorization

Suppose a principal has `PERM_ORDER_READ`. That only says the principal is capable of reading orders within the granted API scope. It does not mean the principal can read every order across every tenant.

The domain service must check:

- Does the principal's tenant match the order's tenant?
- Does the user/client have a valid relationship to that order?
- Does the order's state allow the operation?
- Are there additional policies such as ownership, delegation, or separation of duties?

Pseudocode example:

```java
Order order = repository.findByIdAndTenantId(
        orderId, currentPrincipal.tenantId())
    .orElseThrow(OrderNotFoundException::new);
```

Prefer queries with a tenant predicate directly at the repository level instead of loading an arbitrary object and checking only in the UI. Do not trust a client-sent `tenant_id` to replace the verified tenant context.

## 8. Policies for Multiple Principal Types

### 8.1. User-Delegated Tokens and Client-Credentials Tokens

Two tokens can have identical scopes while having different principal semantics:

- A user-delegated token represents a client acting within the scope of a user/consent.
- A client-credentials token represents a workload/client, without necessarily having an end user.
- `sub` can be a user, client, or subject per AS conventions; do not infer it merely from the claim's presence.
- The API needs to distinguish actor/client/subject when auditing and enforcing policies.

If an endpoint is intended only for workloads, check client identity/authorized party per the introspection contract. If an endpoint requires user delegation, require the proper principal context. Do not turn `client_id` into `ROLE_ADMIN`.

### 8.2. Application Roles

If the AS issues a role claim, define a separate mapping, for example:

| Verified claim | Application authority |
| --- | --- |
| `app_roles: ["support"]` | `ROLE_SUPPORT` |
| `app_roles: ["auditor"]` | `ROLE_AUDITOR` |

Do this only if the claim has a clear contract, issuer, and semantics. Do not arbitrarily read a `roles` attribute from the token or allow the client to inject roles into the request. The scope-to-authority mapper in this project handles only scopes; a role mapper should be a separate component for easier review and testing.

## 9. Handling Missing, Unknown, and Invalid Scopes

| Case | Handling |
| --- | --- |
| Inactive token | Authentication fails |
| Introspection fails | Do not create an authenticated principal; handle dependency failure per policy |
| Wrong/missing audience | Reject token for Orders API |
| Missing scope claim | Principal has no application permissions from scopes |
| Empty scope | Grant no authorities |
| Unknown scope | Do not create business authorities |
| Scope with similar characters but not exact | Does not match |
| Has `orders.read` but endpoint requires approve | Deny authorization |
| Correct scope but wrong tenant | Domain authorization denies |
| Expired or revoked token | AS returns inactive; RS denies based on verified state |

Do not escalate permissions when metadata is missing. For endpoints requiring permissions, a missing authority typically leads to 403 after valid authentication; an invalid token typically leads to 401. Dependency outages should be observed and classified separately to avoid turning AS errors into a fake `active=false` result.

## 10. Caching and Mapping Updates

### 10.1. Scope Mapping Is Not Token Caching

A scope-to-authority mapping table is usually static configuration in an application release. An introspection cache stores token verification results. The two have different lifecycles:

- Mapping changes on deployment/configuration reload and requires review like an authorization policy.
- Introspection cache changes with token state, expiry, and revocation freshness.
- Do not cache a final authorization decision for too long if domain permissions change frequently.

If the authority mapping changes, deploy the relevant RSs in sync. Already-active tokens do not automatically gain new permissions unless the AS grants the corresponding scope and the mapper has an allowlist entry.

### 10.2. Revocation Timing

A positive introspection cache may keep a token active for a period after the AS revokes it. The TTL must fall within the revocation freshness SLO and must not exceed expiry. If the system needs near-instant revocation, an invalidation event or appropriate online check is required; do not claim a short cache is instantaneous.

### 10.3. Do Not Put Raw Tokens in Cache Keys

If introspection caching is needed, use an HMAC fingerprint of the token with a dedicated key and bind the cache key to the issuer/resource/policy context. Do not use request-supplied scope strings as cache keys. Do not allow a cache entry from the Orders API to be reused in the Billing API.

## 11. Testing Mapping and Authorization

### 11.1. Unit Test for the Mapper

The mapper can be tested with a fake delegate without calling a real AS:

```java
@Test
void mapsOnlyAllowlistedScopesAndChecksAudience() {
    OAuth2AuthenticatedPrincipal trustedPrincipal =
        new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "scope", "orders.read orders.approve unknown.scope",
                "aud", List.of("orders-api")
            ),
            List.of()
        );

    OpaqueTokenIntrospector delegate =
        token -> trustedPrincipal;

    OpaqueTokenIntrospector mapper =
        new ScopeMappingOpaqueTokenIntrospector(
            delegate,
            Map.of(
                "orders.read", "PERM_ORDER_READ",
                "orders.approve", "PERM_ORDER_APPROVE"
            ),
            "orders-api"
        );

    OAuth2AuthenticatedPrincipal result =
        mapper.introspect("synthetic-token");

    assertThat(result.getAuthorities())
        .extracting(GrantedAuthority::getAuthority)
        .contains("PERM_ORDER_READ", "PERM_ORDER_APPROVE")
        .doesNotContain("PERM_UNKNOWN_SCOPE");
}
```

This test verifies allowlist mapping using a principal returned by a fake delegate. It does not replace integration tests for HTTP introspection, client authentication, TLS, or AS response parsing.

### 11.2. Test Matrix

| ID | Input | Expected Result |
| --- | --- | --- |
| SC01 | Active token, aud Orders, scope `orders.read` | Has `PERM_ORDER_READ` |
| SC02 | Active token, scope `orders.write` | Has `PERM_ORDER_WRITE`, does not implicitly have READ |
| SC03 | Active token, scope `orders.approve` | Has `PERM_ORDER_APPROVE` |
| SC04 | Scope contains `unknown.scope` | Does not create application authority for unknown scope |
| SC05 | Null scope claim | No permissions from scopes |
| SC06 | Scope claim of unsupported type | No permissions from scopes |
| SC07 | Missing audience | Reject authentication for Orders API |
| SC08 | Audience has only Billing API | Reject authentication for Orders API |
| SC09 | Inactive token | Authentication fails |
| SC10 | Introspection timeout | Does not fail open |
| SC11 | `orders.read` calls approve endpoint | 403 |
| SC12 | `orders.approve` calls read endpoint | 403 if policy does not grant READ |
| SC13 | Valid authority but mismatched tenant | Domain access denied/not found per API contract |
| SC14 | Client-credentials token on user-only route | Rejected per principal policy |
| SC15 | Scope with similar characters | Does not match |
| SC16 | Revoke token while positive cache exists | Rejected within freshness SLO |
| SC17 | Unreviewed scope mapping added | Does not appear before policy deployment |
| SC18 | Unconfigured role claim | Does not create `ROLE_*` authority |
| SC19 | Duplicate scope | Resulting authorities are not duplicated |
| SC20 | Scope collection per provider contract | Correctly parses valid String elements |

### 11.3. Endpoint Integration Test

With Spring Security Test, you can create a synthetic opaque token authentication with authorities to test the filter chain:

```java
mvc.perform(get("/orders")
        .with(opaqueToken()
            .authorities(new SimpleGrantedAuthority("PERM_ORDER_READ"))))
    .andExpect(status().isOk());

mvc.perform(post("/orders")
        .with(opaqueToken()
            .authorities(new SimpleGrantedAuthority("PERM_ORDER_READ"))))
    .andExpect(status().isForbidden());
```

This tests the endpoint's authorization rules; it does not test the real introspector. Separate mapper tests and an integration test with a mock introspection endpoint or an AS test realm are needed to cover the full path.

## 12. Phased Hands-On Lab

Use an AS test realm, synthetic users/clients, fake order data, and test tokens. Never use production tokens.

### Phase 0 — Preparation

1. Create the Orders API with Spring Security Resource Server.
2. Configure the introspection URI and RS client authentication.
3. Register the `orders-api` audience.
4. Create scopes `orders.read`, `orders.write`, `orders.approve`, and `orders.refund`.
5. Issue test tokens with different scope combinations.
6. Prepare tenants `tenant-17` and `tenant-29` along with synthetic orders.

**Pass:** The RS can introspect an active token and read scope/audience per contract.

### Phase 1 — Using Default Authorities

1. Enable opaque token support.
2. Create an endpoint requiring only `SCOPE_orders.read`.
3. Call the endpoint with a token having `orders.read`.
4. Call with a token having only `orders.write`.
5. Call with an inactive token.

**Pass:** Valid scope is allowed; missing scope or inactive token is rejected.

### Phase 2 — Installing the Custom Mapper

1. Create `ScopeMappingOpaqueTokenIntrospector`.
2. Declare the scope-to-authority allowlist.
3. Keep standard authorities from the delegate.
4. Add the audience check for `orders-api`.
5. Register the custom bean in the application context.
6. Verify the custom bean is used by the Resource Server.
7. Test string, collection, null, and unknown scopes.

**Pass:** Only allowlisted scopes produce `PERM_*`; tokens with the wrong audience do not produce an authenticated principal for the Orders API.

### Phase 3 — Protecting Endpoints and Services

1. Configure HTTP routes according to the permission matrix.
2. Enable method security.
3. Add `@PreAuthorize` for approve/refund operations.
4. Add the tenant predicate to repository queries.
5. Test an authorized user with a mismatched tenant.
6. Test a workload token on a user-delegation-only endpoint.

**Pass:** API permissions and object permissions are checked independently.

### Phase 4 — Negative Testing

1. Send a token missing a scope.
2. Send a token with a similarly spelled scope.
3. Send a token with a different audience.
4. Send a revoked/expired token.
5. Simulate an introspection timeout.
6. Send an unknown scope or a wrongly typed claim.
7. Try adding a scope mapping outside the allowlist.
8. Confirm all cases deny according to policy.

**Pass:** No privilege escalation path from missing claims, unknown scopes, or dependency failures.

### Phase 5 — Observability and Operations

1. Log mapping outcome events without logging raw tokens.
2. Measure introspection latency and failure rate.
3. Track 401/403 responses separately.
4. Track the number of requests denied by audience/scope policy.
5. Verify cache TTL and revocation freshness.
6. Audit mapping changes as authorization policy changes.

**Pass:** It is possible to explain why a request was allowed/denied using safe metadata and correlation IDs.

## 13. Operations and Observability

### 13.1. Safe Logging

Event example:

```text
event=authorization_decision
resource=orders-api
route=POST /orders/{id}/approve
client_id=orders-bff
decision=deny
reason=missing_authority
required_authority=PERM_ORDER_APPROVE
request_id=...
```

Do not log raw opaque tokens, refresh tokens, Authorization headers, or full introspection responses. Restrict subject/tenant identifiers according to data classification. Do not use user IDs, token fingerprints, or scope combinations as high-cardinality metric labels.

### 13.2. Metrics to Monitor

- Introspection request count, latency, and error rate.
- Token inactive count.
- Audience mismatch count.
- Scope/authority denial count by route or policy code.
- AS dependency timeouts and circuit breaker state.
- Cache hit/miss and time from revoke to deny.
- Rate of clients using deprecated/unsupported scopes.
- Active mapping version running on each RS instance.

Metrics must be aggregated enough not to expose user information or credentials.

### 13.3. Scope Contract Changes

When adding or removing a scope:

1. Identify affected resource servers and clients.
2. Update AS grant policy and consent if applicable.
3. Review scope-to-authority mapping as security-sensitive code.
4. Add positive and negative tests.
5. Deploy compatible RSs before issuing tokens using the new scope.
6. Monitor mapping versions and authorization decisions.
7. Revoke or let old tokens expire per migration policy.

Do not add a mapping just to make a 403 request succeed. First verify that the AS granted the right scope to the right client/resource.

## 14. Common Design Mistakes

- **Decoding opaque tokens manually:** tokens do not follow a JWT contract; use introspection.
- **Creating authorities from every scope:** unreviewed scopes can become unintended application permissions.
- **Confusing scopes with roles:** `orders.admin` is not automatically `ROLE_ADMIN`.
- **Ignoring audience:** a Billing API token could be misused at the Orders API.
- **Using substring matching:** `orders.read.all` is not `orders.read`.
- **Implicitly nesting scopes:** write does not automatically include read/approve.
- **Protecting only controllers:** services can be called from other paths; sensitive operations need method/domain policies.
- **Skipping tenant/object checks:** scopes do not grant permission to read all records.
- **Relying on requests to pass permissions:** clients must never supply trusted authorities or scopes.
- **Mixing AS errors with inactive tokens:** dependency outages must be observed and handled separately; do not fail open.
- **Caching authorities for too long:** policies and revocations can change; keep a clear freshness boundary.

## 15. Acceptance Criteria

| Group | Pass Condition |
| --- | --- |
| Introspection | Active tokens are verified via AS; inactive tokens are rejected |
| Audience | Only tokens intended for `orders-api` are accepted at the RS |
| Scope parser | Correctly handles string/collection scopes per provider contract |
| Allowlist | Unknown scopes do not create application authorities |
| Mapping | Scopes map strictly one-to-one per the policy table |
| Spring Security | Routes require the minimum authority |
| Method security | Sensitive operations are protected at the service boundary |
| Domain authorization | Tenant and object ownership are checked |
| Failure handling | Introspection failures do not fail open |
| Tests | Unit, endpoint, and integration tests are present |
| Observability | Safe denial reasons are logged without raw tokens |
| Change management | Mapping changes have review, versioning, and a rollout plan |

## 16. Self-Assessment Questions

1. Why must opaque tokens be introspected instead of decoded?
2. How does a scope differ from an authority in Spring Security?
3. Why does `orders.write` not automatically include `orders.read`?
4. Why should unknown scopes not automatically generate authorities?
5. How does the `SCOPE_orders.read` authority differ from `PERM_ORDER_READ`?
6. Why should the `orders.admin` scope not be mapped to `ROLE_ADMIN`?
7. What boundary does audience protect?
8. If a token has the right scope but the wrong tenant, which layer must deny it?
9. How does a user-delegated token differ from a client-credentials token?
10. Why should scopes not be read from client-sent request headers?
11. Which default authorities should a custom introspector preserve?
12. When the AS times out, why must the RS not grant permissions on a scope cache miss?
13. How does testing the mapper differ from testing HTTP authorization?
14. When adding a new scope, how must changes between the AS and RS be coordinated?
15. How can denial decisions be audited without logging the token?

## 17. Conclusion

Mapping scopes to authorities is the boundary between permissions issued by the AS and policies enforced by the application. The RS needs to verify the token via introspection, validate the audience, and then convert only allowlisted scopes into meaningful application authorities. Spring Security can provide `SCOPE_*` authorities; a custom mapper enables using business-domain permission names like `PERM_ORDER_READ` while preserving their origin from verified scopes.

An authority only decides an API-level capability. Tenant, ownership, business state, and per-object permissions must still be checked at the domain layer. When scopes are missing, unknown, have the wrong audience, or introspection is unavailable, the system must preserve the deny-by-default principle.

Project verification flow:

```text
Receive opaque Bearer token
  -> Introspect with Authorization Server
  -> Require active token and expected audience
  -> Read trusted scope metadata
  -> Map allowlisted scopes to application authorities
  -> Enforce endpoint and service policy
  -> Enforce tenant/object-level authorization
  -> Record a safe decision event
```

## Standards and References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope syntax and authorization grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token use and security considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [Spring Security — OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and opaque token principal.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorities and authorization decisions.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` and method-level policy.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): security test support.
