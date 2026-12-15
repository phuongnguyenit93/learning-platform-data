# Testing Method Security

> **Chapter:** Testing token security  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Testing authentication and authorization across the secure token lifecycle; JWTs, opaque tokens, access tokens, refresh tokens, claims, scopes, audiences, storage, revocation, and defenses against token theft or replay in OAuth 2.0/OIDC.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain method security and identify permission enforcement at the service/business method layer.
2. Test annotations including **@PreAuthorize**, **@PostAuthorize**, **@PreFilter**, **@PostFilter**, **@Secured**, and **@RolesAllowed**.
3. Distinguish roles, authorities, OAuth scopes, and tenant claims in authorization expressions.
4. Construct test `SecurityContext` instances with appropriate users, JWT principals, scopes, and tenant contexts.
5. Test allowed cases, denied cases, unauthenticated access, wrong tenants, and invocation through proxies.
6. Combine method security tests with API integration tests, JWT decoder/introspection tests, and real resource permission checks.

## 1. What Is Method Security?

**Method security** is a mechanism that enforces authorization directly on application methods, typically at the service layer. Rather than checking permissions solely at controllers or the API gateway, the application attaches policies to methods so every call passing through a Spring-managed bean must comply.

For instance, an order-reading endpoint might be protected by a URL rule, yet the same service is also invoked from scheduled jobs, message consumers, or other services. If permissions are enforced only at the controller, those remaining call paths can bypass the policy. Method security places access control closer to business logic.

~~~mermaid
flowchart TD
    A["HTTP Controller"] --> S["OrderService method"]
    B["Message Consumer"] --> S
    C["Scheduled Job"] --> S
    D["Other Spring Service"] --> S
    S --> M["Method Security Interceptor"]
    M -->|Allowed| R["Business logic + Repository"]
    M -->|Denied| X["Access denied"]
~~~

Method security is commonly implemented using Spring AOP proxies and authorization interceptors. When a caller invokes a method through the proxy, Spring evaluates the Authentication, authorities, and authorization expression before or after the method executes, depending on the annotation.

**Method security does not replace token validation.** An access token must be authenticated at the security filter/resource server layer or equivalent before a trusted `Authentication` enters the `SecurityContext`. Method security uses that `Authentication` to make business permission decisions.

## 2. Enabling and Configuring Method Security

In modern Spring Security, method security can be enabled via:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
~~~

By default, pre/post authorization annotations are enabled. If using legacy or JSR-250 annotations, enable them explicitly:

~~~java
@Configuration
@EnableMethodSecurity(
    securedEnabled = true,
    jsr250Enabled = true
)
public class MethodSecurityConfiguration {
}
~~~

| Annotation | Required Configuration | Evaluation Timing |
|---|---|---|
| **@PreAuthorize** | Default method security | Before method runs |
| **@PostAuthorize** | Default method security | After method returns a result |
| **@PreFilter** | Default method security | Filters collection parameters before method runs |
| **@PostFilter** | Default method security | Filters returned collection after method runs |
| **@Secured** | securedEnabled = true | Checks authorities before method |
| **@RolesAllowed** | jsr250Enabled = true | Checks roles before method |

Do not assume adding an annotation alone suffices. Verify that the method security configuration is actually loaded in the Spring context, the bean is managed by Spring, and callers go through the protected proxy.

## 3. Roles, Authorities, and OAuth Scopes

In Spring Security, method security expressions typically check `GrantedAuthority` values.

- **Roles** are commonly represented as authorities prefixed with **ROLE_**, e.g., **ROLE_ADMIN**.
- **Authorities** are specific permission strings, e.g., **orders:approve**.
- **OAuth scopes** are commonly mapped to authorities prefixed with **SCOPE_**, e.g., **SCOPE_orders.read**.

~~~java
@PreAuthorize("hasRole('ADMIN')")
public void reconcileAllOrders() {
    // Only role ROLE_ADMIN
}

@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public Order getOrder(String orderId) {
    // Only authority SCOPE_orders.read
}
~~~

**hasRole('ADMIN')** usually checks **ROLE_ADMIN** under the default role prefix. **hasAuthority('SCOPE_orders.read')** matches the authority string exactly. Never pass **hasRole('ROLE_ADMIN')** when the role prefix automatically prepends **ROLE_**, as that produces an unintended check.

### Tests Must Reflect Real Token Mapping

Suppose a JWT carries the claims:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "alice",
  "aud": "orders-api",
  "scope": "orders.read orders.write",
  "tenant_id": "tenant-a",
  "exp": 1893456000
}
~~~

The Resource Server may use `JwtGrantedAuthoritiesConverter` to map scopes into **SCOPE_orders.read** and **SCOPE_orders.write**. If the application uses a custom converter, tests must verify that converter. A test pre-constructing authority **SCOPE_orders.read** tests only method authorization; it does not prove scope claims from a real JWT are mapped accurately.

## 4. Annotations to Test

### 4.1. @PreAuthorize

Evaluates an expression before method execution. This is the most common annotation for checking roles, scopes, subjects, tenants, or resource permissions.

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public Order findOrder(String orderId) {
    return repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);
}
~~~

Tests must cover:

- Principal with matching scope: method is invoked.
- Principal missing scope: method is rejected.
- Principal holding only unrelated roles: rejected.
- Missing Authentication: rejected.
- Misspelled or wrongly prefixed scope: rejected.

### 4.2. @PostAuthorize

Evaluates an expression after the method returns a result. Useful for checking ownership of the returned object.

~~~java
@PostAuthorize("@tenantPolicy.canRead(authentication, returnObject)")
public Order findOrder(String orderId) {
    return repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);
}
~~~

Tests must confirm data belonging to the current tenant is returned while data from another tenant is denied. Note that the method has already executed and queried data before post-authorization runs. Never rely on `@PostAuthorize` alone for methods with side effects such as transferring funds, deleting, or updating data.

### 4.3. @PreFilter and @PostFilter

**@PreFilter** filters input collection elements before the method runs. **@PostFilter** filters returned collection elements after the method runs.

~~~java
@PreFilter("filterObject.tenantId == authentication.tokenAttributes['tenant_id']")
public void updateOrders(List<OrderCommand> commands) {
    // Processes collection after filtering
}

@PostFilter("filterObject.tenantId == authentication.tokenAttributes['tenant_id']")
public List<Order> findVisibleOrders() {
    return repository.findAll();
}
~~~

Claim-access syntax depends on the `Authentication` type and application configuration. In practice, prefer dedicated policy beans over repeating complex SpEL expressions.

Never use `@PostFilter` to replace database-level tenant predicates: the method may load all data before filtering, wasting resources and risking leaks via counts, timing, or logs. For bulk updates, specify clearly whether atomic rejection or per-item authorization applies.

### 4.4. @Secured and @RolesAllowed

These two annotations may appear in legacy codebases:

~~~java
@Secured("ROLE_FINANCE")
public void closeSettlement() {
}

@RolesAllowed({"ADMIN", "AUDITOR"})
public AuditReport readAuditReport() {
    return reportService.create();
}
~~~

Tests must confirm **securedEnabled** or **jsr250Enabled** is turned on. **@RolesAllowed** uses role names per JSR-250 semantics, and role mapping conventions must stay consistent across the application.

## 5. Placing Authorization on Business Methods

A service method should state its required permissions explicitly:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @tenantPolicy.canRead(authentication, #orderId)"
    )
    public Order getOrder(@P("orderId") String orderId) {
        return repository.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.write') " +
        "and @tenantPolicy.canModify(authentication, #orderId)"
    )
    public void cancelOrder(@P("orderId") String orderId) {
        repository.markCancelled(orderId);
    }
}
~~~

This example combines scopes with tenant/resource policies. **@tenantPolicy** is a Spring bean invoked from SpEL; it must read tenant context from the verified `Authentication` and check resource relationships server-side.

Conceptual policy example:

~~~java
@Component("tenantPolicy")
public class TenantPolicy {

    private final OrderRepository repository;

    public TenantPolicy(OrderRepository repository) {
        this.repository = repository;
    }

    public boolean canRead(Authentication authentication, String orderId) {
        String tenantId = verifiedTenant(authentication);
        return tenantId != null
            && repository.findTenantId(orderId)
                .filter(tenantId::equals)
                .isPresent();
    }

    private String verifiedTenant(Authentication authentication) {
        if (authentication instanceof JwtAuthenticationToken jwtAuth) {
            return jwtAuth.getToken().getClaimAsString("tenant_id");
        }
        return null;
    }
}
~~~

This is an illustrative example. If users can belong to multiple tenants, the policy must also verify membership and the active tenant. Never read tenant IDs from request headers and treat them as verified claims.

### Method Parameters in SpEL

The **#orderId** expression requires Spring Security to resolve parameter names. Compile with **-parameters** or use Spring Security's **@P("orderId")** annotation. If parameter names are not resolved, the expression may fail at runtime or misbehave.

## 6. Testing Method Security Directly with Spring Test

To test annotations, invoke **Spring-managed beans through their proxy**. Never instantiate the service directly with **new**, as that instance is unprotected by method-security interceptors.

Scope test example:

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.context.SecurityContextHolder;

@SpringBootTest
class OrderMethodSecurityTest {

    @Autowired
    OrderService orderService;

    @AfterEach
    void clearSecurityContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void userWithReadScopeCanRead() {
        authenticateAs("alice", "tenant-a", "SCOPE_orders.read");
        assertDoesNotThrow(() -> orderService.getOrder("order-a1"));
    }

    @Test
    void readOnlyUserCannotCancelOrder() {
        authenticateAs("alice", "tenant-a", "SCOPE_orders.read");
        assertThrows(
            AccessDeniedException.class,
            () -> orderService.cancelOrder("order-a1")
        );
    }

    @Test
    void unrelatedScopeCannotReadOrder() {
        authenticateAs("alice", "tenant-a", "SCOPE_profile.read");
        assertThrows(
            AccessDeniedException.class,
            () -> orderService.getOrder("order-a1")
        );
    }
}
~~~

These tests assume the test database contains fixture **order-a1** belonging to tenant A and **tenantPolicy** can verify tenant context. Helper **authenticateAs** is declared in the next section and builds a synthetic JWT Authentication with the tenant claim and authorities.

For methods checking only roles/authorities without reading JWT claims, **@WithMockUser** provides a concise way to set Authentication. That annotation does not test whether the JWT decoder verifies signatures, issuers, audiences, or real claim mapping.

## 7. Building a Test SecurityContext with JWT and Tenant Claims

When a method policy reads tenant claims, tests can build a synthetic **JwtAuthenticationToken**. This helps test method-level authorization, yet tokens created directly in tests **bypass the JWT decoder and signature verification**.

~~~java
import java.time.Instant;
import java.util.Arrays;
import java.util.List;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

private static void authenticateAs(
        String subject,
        String tenantId,
        String... authorities
) {
    Instant now = Instant.now();

    Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "none")
        .subject(subject)
        .issuedAt(now)
        .expiresAt(now.plusSeconds(300))
        .claim("tenant_id", tenantId)
        .build();

    List<GrantedAuthority> granted = Arrays.stream(authorities)
        .map(SimpleGrantedAuthority::new)
        .map(authority -> (GrantedAuthority) authority)
        .toList();

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(new JwtAuthenticationToken(jwt, granted));
    SecurityContextHolder.setContext(context);
}
~~~

Place this helper inside the **OrderMethodSecurityTest** class above. You can then add:

~~~java
@Test
void tenantACannotReadTenantBOrder() {
    authenticateAs(
        "alice",
        "tenant-a",
        "SCOPE_orders.read"
    );

    assertThrows(
        AccessDeniedException.class,
        () -> orderService.getOrder("order-b1")
    );
}
~~~

The test requires fixture data **order-b1** genuinely owned by tenant B. Also test the reverse direction: a tenant B subject cannot read tenant A's resource. Testing only one direction can miss mapping bugs or fixture flaws.

Never use **alg=none** JWTs in application environments. That header appears here solely when building an in-memory `Jwt` object directly for method policy tests; it is never an acceptable way to issue or verify production tokens.

## 8. Testing via MockMvc and the JWT Request Post-Processor

Method security often combines with request-level security. MockMvc tests controllers, filter chains, and method security within one HTTP request.

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void jwtWithReadScopeCanReadOrder() throws Exception {
    mvc.perform(get("/api/orders/order-a1")
            .with(jwt()
                .jwt(token -> token
                    .subject("alice")
                    .claim("tenant_id", "tenant-a")
                    .claim("scope", "orders.read"))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
        .andExpect(status().isOk());
}

@Test
void jwtTenantACannotReadTenantBOrder() throws Exception {
    mvc.perform(get("/api/orders/order-b1")
            .with(jwt()
                .jwt(token -> token
                    .subject("alice")
                    .claim("tenant_id", "tenant-a"))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )))
        .andExpect(status().isForbidden());
}
~~~

**jwt()** is a Spring Security Test request post-processor attaching a synthetic JWT Authentication to the request. It tests authorization and controller flow, yet **does not check real JWT signatures, JWKS retrieval, or issuer validation**. If the endpoint returns 404 by policy to hide resources, adjust assertions per API contract.

### When to Use Each Approach

| Testing Approach | Verification Scope | Limitation |
|---|---|---|
| **@WithMockUser** | Method roles/authorities | Does not simulate JWT claims |
| Direct **JwtAuthenticationToken** | Method policies needing subject/tenant claims | Bypasses JWT decoder and signatures |
| MockMvc **jwt()** | Request filters/controllers/method authorization with mock JWT | Does not verify real signatures/issuer |
| Integration test with real signed JWT | Decoder, issuer, audience, signature, and authorization | Requires test key/issuer fixtures |
| Opaque token introspection test | Introspection client, active state, and metadata | Requires mock or test Authorization Server |

## 9. Testing @PostAuthorize, Ownership, and Object-Level Authorization

A test checking only scope can miss cross-tenant object access bugs. Test both subject/tenant and resource.

Example matrix:

| Principal | Scope | Resource | Result |
|---|---|---|---|
| Alice, tenant A | orders.read | order-a1 | Allow |
| Alice, tenant A | orders.read | order-b1 | Deny |
| Alice, tenant A | orders.write | order-a1 | Allow if policy permits modification |
| Alex, tenant A | orders.read | order-a1 | Allow read |
| Alex, tenant A | orders.write | order-a1 | Deny |
| Bob, tenant B | orders.read | order-a1 | Deny |
| No Authentication | any | order-a1 | Deny |

### Checking Ownership After Fetching the Object

~~~java
@PostAuthorize(
    "returnObject.tenantId == authentication.tokenAttributes['tenant_id']"
)
public Order loadForDisplay(String orderId) {
    return repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);
}
~~~

This expression illustrates an Authentication carrying token attributes. If the application uses another principal type, use a policy bean reading tenant context appropriately.

Tests should cover:

- Objects belonging to the current tenant.
- Objects belonging to another tenant.
- Nonexistent objects.
- Principals missing a tenant claim.
- Tokens with invalid tenant claims or revoked memberships.
- Policy beans throwing errors when permission data cannot be verified.

When membership stores or policy services are unavailable, security decisions should **fail closed** on operations requiring tenant verification rather than defaulting to allow.

## 10. Testing Pre-Filter, Post-Filter, and Bulk Operations

For methods accepting collections, tests must specify precisely which items may be processed.

~~~java
@PreFilter(
    filterTarget = "commands",
    value = "@tenantPolicy.canModify(authentication, filterObject.orderId)"
)
public void cancelOrders(List<OrderCommand> commands) {
    // Runs after filtering
}
~~~

Test cases to verify:

- Lists containing only the current tenant's resources.
- Lists mixing resources from tenants A and B.
- Empty lists.
- A nonexistent item.
- One item lacking permission while others have permission.
- Whether outcomes and side effects match atomic vs. partial-success policies.

**@PreFilter** can mutate the collection before the method runs, yet does not define bulk-operation contracts by itself. When atomic rejection is required, validate the entire list and reject before writing any changes. If partial success is permitted, return per-item results per an explicit contract.

**@PostFilter** filters results only after the method queries data. For sensitive data or large collections, prefer queries that already enforce tenant predicates in the repository/database.

## 11. Mistakes That Cause Method Security Tests to Miss Vulnerabilities

### 11.1. Instantiating Objects Directly with `new`

~~~java
OrderService service = new OrderService(repository);
service.cancelOrder("order-a1");
~~~

Manually constructed objects do not pass through Spring proxies, so method security annotations may not execute. Tests must obtain beans from the Spring context or use test configurations producing production-equivalent proxies.

### 11.2. Self-Invocation

~~~java
@Service
public class ReportService {

    public Report readForCurrentUser(String id) {
        return this.readInternal(id);
    }

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public Report readInternal(String id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

When **readForCurrentUser** calls **this.readInternal**, the internal call does not pass through the proxy like a call from another bean. Annotations on **readInternal** may be bypassed.

Usually the cleaner fix is moving the protected method into a separate Spring bean so callers invoke it through the proxy. Never design tests that only call the annotated method directly and conclude internal call paths are safe.

### 11.3. Methods/Classes Unproxiable as Expected

Spring AOP proxies have limitations with `final` classes/methods and JDK/CGLIB proxy rules. Ensure protected methods can actually be intercepted under the application's proxy strategy. Test real beans in the Spring context rather than merely checking that annotations exist in source code.

### 11.4. Tests That Only Mock the Service

If controller tests mock the entire `OrderService`, method security inside the service never runs. Those controller tests prove only routing/responses. Add integration tests invoking real service beans through proxies.

### 11.5. Not Enabling Method Security in Test Profiles

A test configuration may accidentally omit **@EnableMethodSecurity** or import the wrong application config. Include a test confirming that an unauthorized call to a bean in the test context is actually rejected.

### 11.6. Using Unrealistic Mock Principals

Production uses **JwtAuthenticationToken** with scope and tenant claims, yet tests use only **@WithMockUser** with roles. Tests can stay green while claim mapping or tenant policies are broken. Keep one test suite using realistic Authentication types and another integration suite verifying the decoder.

## 12. Testing Method Security with JWTs and Opaque Tokens

Method security sees only the Authentication and authorities created earlier. Therefore, split test responsibilities:

### JWT Access Tokens

Test separately:

- Valid and invalid signatures.
- Matching/wrong issuer.
- Matching/wrong audience.
- Expired and not-yet-valid tokens.
- Disallowed algorithms.
- JWKS key rotation and unknown `kid`.
- Accurate mapping of scope claims into authorities.
- Resolving tenant claims and verifying membership.
- Wrong token types, e.g., ID tokens used in place of access tokens.

Method security tests then verify mapped authorities/claims yield the right allow/deny decisions.

### Opaque Access Tokens

Test separately:

- Introspection returning `active=true` and `active=false`.
- Introspection endpoint timeouts or errors.
- Expired/revoked tokens.
- Client authentication against the introspection endpoint.
- Mapping of scope, subject, audience, and tenant metadata.
- Introspection caches not retaining active states longer than policy permits.

Once the resource server constructs the Authentication, method security tests verify the same business permissions as for JWTs.

### Do Not Collapse Every Error into 403

At the HTTP boundary, missing/invalid/expired tokens typically yield **401 Unauthorized**; authenticated principals lacking permissions typically yield **403 Forbidden**. When calling service methods directly in tests, Spring may throw **AccessDeniedException** or authentication-related exceptions. Assert exceptions at the method layer and HTTP status codes at the MockMvc layer per contract.

## 13. Testing Async and SecurityContext Propagation

In traditional servlet applications, `SecurityContext` is typically bound to the current thread. When a method spawns tasks on another executor, never assume `Authentication` automatically propagates to the new thread.

Cases to test:

- **@Async** calling protected services.
- Scheduled tasks running without user context.
- Message consumers receiving events and using dedicated workload identities.
- Executors configured with **DelegatingSecurityContextExecutor** or equivalent propagation.
- Clearing contexts after tasks finish so principals never leak across requests.
- Reactive pipelines using Reactor Context rather than assuming ThreadLocal works like servlet threads.

For background jobs, prefer **workload identities/service principals** with narrow permissions rather than copying user bearer tokens into queues. If business logic requires preserving user context, use policy-governed token exchange/delegation with bounded audience, scope, and lifetime.

## 14. Multi-Layered Method Security Testing

A solid suite uses more than one test type:

| Test Layer | Goal | Example |
|---|---|---|
| Policy bean unit test | Tenant/ownership rules | Tenant A cannot read order B |
| Method security integration | Annotations are actually intercepted | Missing SCOPE_orders.write is denied |
| Controller/MockMvc | Filter chain, endpoints, and method security | Synthetic JWT with valid/wrong scopes |
| JWT decoder integration | Signature and claim verification | Wrong issuer/audience/exp rejected |
| Opaque token integration | Introspection and token state | `active=false` rejected |
| Database integration | Tenant predicates/RLS and object ownership | Queries return no cross-tenant data |
| Async/concurrency test | Context propagation and isolation | Parallel requests do not mix principals |
| End-to-end test | Gateway/service/authorization server chain | Token exchange preserves proper audience/scope |

### Negative Tests Are Mandatory

These tests usually uncover vulnerabilities better than checking only an allowed admin user:

- Logged-in user with no scopes.
- Read scope without write scope.
- Admin role in tenant A accessing tenant B's resource.
- Valid-signature JWT with wrong audience.
- Revoked opaque token.
- Token expiring mid-processing or after caching.
- Principal missing tenant claim.
- Valid actor/service where subject lacks permission.
- Method called via self-invocation or unproxied bean.
- Background thread missing SecurityContext.
- Policy service error or inability to verify membership.

## 15. Table-Driven Permission Testing Example

A test matrix can be expressed as data:

| Subject | Tenant Claim | Authorities | Method | Resource Tenant | Result |
|---|---|---|---|---|---|
| Alice | tenant-a | SCOPE_orders.read | getOrder | tenant-a | Allow |
| Alice | tenant-a | SCOPE_orders.read | getOrder | tenant-b | Deny |
| Alice | tenant-a | SCOPE_orders.read | cancelOrder | tenant-a | Deny |
| Alice | tenant-a | SCOPE_orders.write | cancelOrder | tenant-a | Allow |
| Bob | tenant-b | SCOPE_orders.read | getOrder | tenant-b | Allow |
| Bob | tenant-b | SCOPE_orders.read | getOrder | tenant-a | Deny |
| Service A | tenant-a | SCOPE_inventory.read | readInventory | tenant-a | Allow |
| Service A | tenant-a | SCOPE_inventory.read | updateInventory | tenant-a | Deny |
| Alice | missing | SCOPE_orders.read | getOrder | tenant-a | Deny |
| Unauthenticated | none | none | getOrder | tenant-a | Deny |

Expand this table with roles, memberships, resource states, token issuers/audiences, and system-specific policies. Never let a single super-admin test represent every principal.

## 16. Auditing and Observing Authorization Outcomes

Method security denials need enough detail for diagnostics without exposing tokens or other tenants' data.

Audit events may include:

- Timestamp, correlation ID/trace ID.
- Verified subject ID and actor/workload identity.
- Server-side resolved tenant context.
- Method name or action code.
- Resource ID per data classification policy.
- Policy decision and denial reason code.
- Client ID, issuer, or token ID if permitted to log.

Never log raw access tokens, refresh tokens, client secrets, or private keys. Never dump full claims into logs just for debugging convenience; claims may contain personal or sensitive data.

Audit tests should verify:

- Events exist for both allow and deny as required.
- Tenant and subject in events come from verified context.
- No tokens appear in messages/logs.
- Denials do not leak resources from other tenants.
- Retries or duplicate events cause no unintended side effects.

## 17. Pre-Confirmation Method Security Checklist

- Is **@EnableMethodSecurity** loaded in both production and test contexts?
- Are protected beans Spring-managed proxies?
- Do all callers go through proxies, with no self-invocation or direct instantiation?
- Are roles and scopes mapped to the exact expected authorities?
- Does the JWT decoder validate issuer, audience, signature, expiration, and token type?
- Does opaque token introspection validate active state and metadata?
- Does tenant context come from trusted claims/memberships rather than unverified headers?
- Do policies enforce both method permissions and object-level ownership?
- Is **@PostAuthorize** avoided on methods with side effects?
- Does **@PostFilter** dangerously replace database tenant filtering?
- Do async executors propagate and clear SecurityContexts properly?
- Do negative tests cover missing scopes, wrong tenants, wrong audiences, revoked tokens, and cache/context leakage?
- Do integration tests call real beans and check real HTTP responses?
- Do audit logs record accurate subjects/actors/tenants without leaking credentials?

## 18. Summary

**Testing method security** verifies that authorization rules are enforced directly on service methods regardless of whether calls arrive from controllers, other services, jobs, or consumers. In Spring Security, enable method security, invoke beans through proxies, and test pre/post authorization annotations using the exact `Authentication` types produced in production.

In token security architectures, method authorization works alongside token validation: JWTs or opaque tokens must be verified first; claims such as subject, audience, scope, and tenant must be mapped properly; services then check business and per-resource permissions. A test using a mocked admin user alone cannot prove this full chain is secure.

A thorough test suite covers allowed and denied cases, cross-tenant attempts, missing scopes, wrong audiences, expired/revoked tokens, proxy/self-invocation pitfalls, async context, database isolation, and auditing. **The objective is ensuring every path into business logic enforces the policy and no principal bypasses authorization simply by calling a service from another path.**
