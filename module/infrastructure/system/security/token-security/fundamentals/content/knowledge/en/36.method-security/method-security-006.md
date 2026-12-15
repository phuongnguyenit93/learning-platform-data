# Method security after authentication: authorizing down to each method and resource

## 1. Why is successful authentication still not enough?

In an OAuth 2.0/OpenID Connect (OIDC) system, the **Resource Server** receives an access token and validates it before executing business logic. Once a token is successfully authenticated, Spring Security may know who the token belongs to, who issued it, which scopes it carries, and whether it is still valid. Yet a valid access token **does not mean** the caller is permitted to perform every operation or read every record.

For example:

- User A's JWT access token is valid and contains `scope=orders.read`.
- User A calls `GET /api/orders/987`.
- Order 987 belongs to User B in another tenant.

Spring Security may allow User A past the **authentication** step, but the application must deny reading order 987 at the **authorization** step. **Method security** lets you place authorization rules directly on service/controller methods, close to where business logic executes.

In the **`SECURITY_TOKEN_SECURITY_FUNDAMENTALS`** module, this topic sits at the stage of **using and verifying access token permissions** in the token lifecycle: the Authorization Server issues tokens, the Resource Server validates JWT or opaque tokens, and method security uses the verified principal and authorities to decide which actions are permitted. Issuance mechanisms, `iss`/`aud`/`exp` validation, scopes, storage, revocation, and defenses against stolen/replayed tokens must all still work together.

> **Core principle:** Authentication answers "who is this or which client is calling?", whereas authorization answers "what is that subject permitted to do on which specific resource?". `@PreAuthorize`, `@PostAuthorize`, and method security mechanisms belong to the second group.

### Learning objectives

After this lesson, you will be able to:

1. Explain where method security sits **after** bearer token authentication.
2. Configure `@EnableMethodSecurity` and use `@PreAuthorize`, `@PostAuthorize`, `@Secured`, and `@RolesAllowed` when appropriate.
3. Distinguish token scopes, `GrantedAuthority`, roles, and per-object access permissions.
4. Write authorization checks using `authentication`, method parameters, and domain repositories.
5. Identify self-invocation, wrong-context principals, missing `SecurityContext`, 401/403 errors, race conditions, and token substitution.
6. Write standalone method security tests as well as JWT/opaque token integration tests.

## 2. Where does method security sit in the request pipeline?

A request protected by Spring Security Servlet typically passes through these steps:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as Spring Security Filter Chain
    participant V as JWT Decoder / Introspector
    participant SC as SecurityContext
    participant M as Method Security
    participant S as Service
    participant DB as Database

    C->>F: GET /api/orders/987 + Bearer access_token
    F->>V: Validate token
    V-->>F: Valid token + claims/attributes
    F->>SC: Attach verified Authentication
    F->>M: Invoke service via Spring proxy
    M->>M: @PreAuthorize checks scope, owner/tenant
    alt Authorized
        M->>S: Execute method
        S->>DB: Read order constrained by policy
        DB-->>S: Result
        S-->>C: 200 + permitted data
    else Insufficient permissions
        M-->>C: AccessDeniedException → typically HTTP 403
    end
```

In this chain, **method security does not verify JWT signatures or call the introspection endpoint itself**. It works with the `Authentication` object produced by prior authentication mechanisms. When calling a service from a background job or an entry point that does not pass through HTTP filters, the application must supply an appropriate security context; never assume a token was already checked.

### Components to distinguish

| Component | Role in the system | Example |
| --- | --- | --- |
| `SecurityFilterChain` | Authenticates requests and applies authorization at the HTTP layer. | `requestMatchers("/api/**").authenticated()` |
| `JwtDecoder` | Validates signature, issuer, timestamps, and validators of a JWT access token. | Used by `JwtAuthenticationProvider`. |
| `OpaqueTokenIntrospector` | Queries the Authorization Server for whether an access token is active and its attributes. | Used by `OpaqueTokenAuthenticationProvider`. |
| `Authentication` | Represents the verified principal and authorities. | `JwtAuthenticationToken` or `BearerTokenAuthentication`. |
| `SecurityContextHolder` | Holds the current execution flow's `SecurityContext` per configured strategy. | `getContext().getAuthentication()` |
| `GrantedAuthority` | A permission that authorization expressions can evaluate. | `SCOPE_orders.read`, `ROLE_ADMIN` |
| Method security interceptor | Runs policies before/after methods via Spring AOP. | `@PreAuthorize`, `@PostAuthorize` |
| Domain authorization policy | Evaluates owner, tenant, order state, and business conditions. | `orderAccess.canRead(authentication, orderId)` |

Do not treat `SecurityContextHolder` as a permanent source of authentication state: the context depends on how the request/thread is executed and may be absent outside standard paths.

### JWT and opaque token authentication outcomes

| Access token verified via | Common `Authentication` (Servlet) | Source of permissions |
| --- | --- | --- |
| JWT validation | `JwtAuthenticationToken`, principal is typically `Jwt`. | Claims verified by the decoder, converted into authorities. |
| Introspection | `BearerTokenAuthentication`, principal is typically `OAuth2AuthenticatedPrincipal`. | Attributes/`scope` from Authorization Server introspection. |

The two strategies differ at **authentication**, yet method security can inspect the same authority such as `SCOPE_orders.read`. The prerequisite is that the Resource Server maps authorities consistently and never trusts unverified claims.

## 3. Enabling method security in Spring Boot / Spring Security

### 3.1. Using `@EnableMethodSecurity`

With modern Spring Security on the Servlet stack:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

`@EnableMethodSecurity` activates method-protection interceptors in the Spring application context. By default, pre/post authorization via `@PreAuthorize` and `@PostAuthorize` is enabled. This is standard for Spring Security 6+; older projects may use `@EnableGlobalMethodSecurity`, so do not copy legacy configurations without checking your version.

### 3.2. HTTP authentication with a JWT Resource Server

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

This is the **HTTP configuration** for validating bearer access tokens. A real application must configure `JwtDecoder`/`issuer-uri` appropriately along with a validator for the **API's `audience`**, in addition to signature, issuer, validity window, and allowed algorithms. The `authenticated()` line only ensures requests pass through authentication; **service methods** will enforce scopes and per-order permissions.

If the system uses opaque access tokens, the authentication configuration can instead use:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.opaqueToken(Customizer.withDefaults())
)
```

In that case, configure the introspection URI and backend credentials, and verify `active`, audience/token type, and scopes according to your trust model. The two snippets are **separate implementation choices**, not meant to be enabled simultaneously without an appropriate manager selector.

For applications with cookies/sessions and browsers, CSRF/CORS/`SameSite` must be designed per flow; do not disable CSRF protection across all routes simply because another API uses bearer tokens.

### 3.3. First protected method example

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports.read')")
    public String getReport() {
        return "Nội dung báo cáo";
    }
}
```

The `Authentication` from the verified token must contain `SCOPE_reports.read` for a method call through the Spring proxy to execute. If permissions are insufficient, method security typically throws `AccessDeniedException` before entering the method. For HTTP requests, Spring Security usually translates this into **403 Forbidden** for an authenticated subject.

**Controller-independent:** A service can be invoked from a REST controller, GraphQL resolver, internal handler, or another flow; method security places the rules directly at the business boundary. However, the call must genuinely pass through the AOP mechanism applied by Spring Security.

## 4. Scope, authority, role, and claims after authentication

### 4.1. Access token scopes

Suppose an access token verified by the Resource Server has data equivalent to:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read orders.write",
  "exp": 1900000900
}
```

Through the default/configured converter, Spring Security typically creates:

```text
SCOPE_orders.read
SCOPE_orders.write
```

These are `GrantedAuthority` instances that method expressions can evaluate:

```java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public OrderDto findOrder(String id) { /* ... */ }
```

Only claims validated by the JWT decoder or returned by trusted introspection may be treated as suitable data for granting authorities. **Base64URL-decoding a JWT without verifying its signature is not authentication.**

### 4.2. Scopes differ from roles

| Term | Example | Meaning in method security |
| --- | --- | --- |
| OAuth scope | `orders.read` | Scope granted to the token by the Authorization Server. |
| Spring authority from scope | `SCOPE_orders.read` | `hasAuthority("SCOPE_orders.read")` |
| Business role | `ADMIN` | May be mapped to `ROLE_ADMIN` when policy permits. |
| Role-convention authority | `ROLE_ADMIN` | `hasRole("ADMIN")` under the default prefix. |
| Resource-level permission | Read only tenant A's orders | Must check owner/tenant/object state. |

Two expressions with different meanings:

```java
@PreAuthorize("hasAuthority('SCOPE_admin')")
public void performScopedOperation() { /* ... */ }

@PreAuthorize("hasRole('ADMIN')")
public void performRoleBasedOperation() { /* ... */ }
```

`hasRole("ADMIN")` typically corresponds to looking for the `ROLE_ADMIN` authority, and **does not automatically** match `SCOPE_admin`. If the project customizes the role prefix, follow the project's actual convention. Never map every scope containing the word "admin" into administrative privileges.

### 4.3. Checking `authentication` and `principal`

Method security expressions can access values such as:

```text
authentication             Authentication in SecurityContext
authentication.name        Configured principal name
authentication.authorities GrantedAuthority collection
principal                  Authentication's principal
hasAuthority('SCOPE_x')    Checks exact authority
hasAnyAuthority('A','B')   Has at least one listed authority
hasRole('ADMIN')           Checks role using default prefix
isAuthenticated()          Authenticated per matching rule
```

`authentication.name` may be the user's `sub`, a client ID, or another value depending on the converter/introspection. In multi-issuer systems, two issuers can emit the same `sub=user-42`. When enforcing permissions on data, identity should be bound by **issuer + subject + tenant/client** per architecture rather than using a bare subject as a global key.

Tokens of type `refresh_token` and OIDC `id_token` **should not be used in place of access tokens** to call APIs. The fact that such a token is formatted as a JWT or remains valid on the Authorization Server does not make it an appropriate credential for a Resource Server.

## 5. `@PreAuthorize`: checking before running business logic

`@PreAuthorize` is the primary tool when access must be blocked **before** reading, modifying, or sending data. It can combine scopes, roles, method parameters, and domain policy evaluation beans.

### 5.1. Checking scopes and parameters

```java
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize(
    "hasAuthority('SCOPE_orders.read') and #orderId != null"
)
public OrderDto getOrder(@P("orderId") String orderId) {
    // Data is read only if the expression permits.
    return repository.getRequired(orderId);
}
```

`#orderId` is the named method parameter in the expression. `@P("orderId")` ensures the parameter name is resolved explicitly even when builds do not retain `-parameters` metadata. Do not rely on bytecode-inferred names when build tools or proxies may behave differently.

The condition `orderId != null` here only illustrates parameter access; it does **not** prove the user owns the order. For sensitive data, ownership/tenant checks must be enforced at the domain layer.

### 5.2. Moving owner-check policies into a separate bean

A useful design keeps expressions concise and delegates data access checks to a dedicated bean:

```java
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("orderAccess")
public class OrderAccessPolicy {
    private final OrderOwnershipRepository ownershipRepository;

    public OrderAccessPolicy(OrderOwnershipRepository ownershipRepository) {
        this.ownershipRepository = ownershipRepository;
    }

    public boolean canRead(Authentication auth, String orderId) {
        if (auth == null || !auth.isAuthenticated()
                || auth instanceof AnonymousAuthenticationToken
                || orderId == null || orderId.isBlank()) {
            return false;
        }

        // Example applies only when subject is unique within this trust domain.
        return ownershipRepository.existsByIdAndOwnerSubject(
                orderId, auth.getName());
    }
}
```

Hypothetical data interface for the example:

```java
public interface OrderOwnershipRepository {
    boolean existsByIdAndOwnerSubject(String orderId, String ownerSubject);
}
```

Service combining both scope and domain policy:

```java
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') and " +
        "@orderAccess.canRead(authentication, #orderId)"
    )
    public OrderDto getOrder(@P("orderId") String orderId) {
        return orders.getRequired(orderId);
    }
}
```

`OrderRepository`, `OrderDto`, and `OrderOwnershipRepository` are **illustrative domain types**; real implementations must provide them. This example assumes **a single trust domain with unique subjects**. With multiple issuers/tenants, `auth.getName()` alone is not sufficient proof of ownership: extract the **verified** issuer, subject, and tenant and query using a composite key, or use a securely mapped internal identifier.

Never let clients send `X-User-Id`, `X-Tenant-Id`, or `ownerId` and treat them as proof of permission. Client-supplied values may serve as resource lookup selectors, but must be **compared against the verified identity**.

### 5.3. Why place domain policies in a bean?

- **Easier to test** ownership logic across realistic scenarios.
- Reuse the same rule across multiple services.
- Keeps expressions clean and separates OAuth `SCOPE_*` authorities from business policies.
- Avoids embedding SQL or complex rules inside annotations.
- Can inspect the full `Authentication` from a JWT or opaque token, provided data is read after authentication and from a trusted source.

However, checking permissions in a separate bean often performs **one check query followed by one data-load query**. If permissions or ownership change between those two queries, a race condition (**time-of-check/time-of-use**) can occur. For sensitive operations, prefer enforcing the policy inside the query or update operation itself using appropriate transactions/locking.

## 6. Data-layer authorization: preventing cross-tenant access

### 6.1. Enforcing in queries instead of only at the controller

Suppose the URL contains:

```http
GET /api/tenants/tenant-b/orders/987
Authorization: Bearer <ACCESS_TOKEN_CUA_TENANT_A>
```

Checking only `hasAuthority("SCOPE_orders.read")` will not stop a tenant-A user from reading a tenant-B order if the repository looks up by `id` without tenant constraints. A domain query should constrain both order ID and tenant:

```sql
SELECT id, tenant_id, owner_subject, summary
FROM orders
WHERE id = :orderId
  AND tenant_id = :authenticatedTenantId
  AND owner_subject = :authenticatedSubject;
```

`authenticatedTenantId` and `authenticatedSubject` must come from the **verified principal/claims** or a trusted internal identity mapping—**not** copied directly from the request's path/query/headers.

If serving multiple issuers, the same `sub` may exist across different trust domains; the data model must constrain `issuer` or map to a system-assigned global subject ID.

### 6.2. For data-mutating operations

Instead of:

```text
1. Check whether the order belongs to tenant A.
2. Another request moves the order to tenant B.
3. UPDATE the order by id without rechecking the tenant.
```

Consider an operation that enforces permission directly in the update predicate:

```sql
UPDATE orders
SET status = :newStatus
WHERE id = :orderId
  AND tenant_id = :authenticatedTenantId
  AND owner_subject = :authenticatedSubject;
```

The application must verify the affected row count and relevant state/transaction conditions. Method security is a fence at the service layer; tenant/owner-constrained queries are an essential complementary layer protecting the data.

### 6.3. Do not let scopes automatically become ownership

The `orders.write` scope should only mean "the token is permitted to invoke this type of write operation if all other conditions are satisfied." It is not sufficient to change the state of another tenant's order. Final authorization depends at minimum on **subject/client, tenant, operation type, object, business state**, and approved policies.

## 7. `@PostAuthorize`, `@PreFilter`, and `@PostFilter`

### 7.1. `@PostAuthorize`: checking after a method returns

`@PostAuthorize` evaluates `returnObject` **after the method executes**, before the result is returned through the proxy to the caller:

```java
import org.springframework.security.access.prepost.PostAuthorize;

@PostAuthorize(
    "returnObject != null and " +
    "returnObject.ownerSubject == authentication.name"
)
public OrderDto findForCurrentUser(String orderId) {
    return repository.getRequired(orderId);
}
```

This example assumes `OrderDto` has an `ownerSubject` property/getter and subjects are unique within the trust domain. `@PostAuthorize` is convenient when inspecting properties of the **result**; if the expression evaluates to false, method security rejects the return value.

**Important limitation:** The method has already completed when the expression is evaluated. Do not use `@PostAuthorize` to "protect" a method that transfers money, sends emails, updates the DB, or produces side effects, because denying the return value does not automatically undo side effects. For write operations and sensitive data, prefer `@PreAuthorize` alongside permission-constrained queries.

### 7.2. `@PreFilter`

`@PreFilter` can filter collections or framework-supported inputs before a method runs, using the `filterObject` variable:

```java
@PreFilter("filterObject.ownerSubject == authentication.name")
public void processOrders(List<OrderCommand> commands) {
    // Illustrative example of an input filtering condition.
}
```

**Warning:** Stripping unauthorized elements may leave the caller unaware that some requested items were dropped. For batch updates or operations requiring atomicity, it is usually better to **reject the entire request** if any element is unauthorized rather than silently discarding it. Supported input types, collection mutability, and `@PreFilter` semantics should be verified against your Spring version.

### 7.3. `@PostFilter`

`@PostFilter` can filter a returned collection based on `filterObject`:

```java
@PostFilter("filterObject.ownerSubject == authentication.name")
public List<OrderDto> findRecentOrders() {
    return repository.findRecent();
}
```

This is a functional illustration. In systems with substantial data, **do not load all orders from every tenant and then filter in memory**: it wastes resources, breaks pagination/counts, and increases the risk of data leakage in logs/caches prior to filtering. Better to enforce tenant/owner constraints directly in the database query.

### Which annotation to choose?

| Mechanism | Execution timing | Suitable for | Cautions |
| --- | --- | --- | --- |
| `@PreAuthorize` | Before the method runs. | Blocking access, mutations, operations with side effects. | Must capture correct parameters/identity and avoid data race conditions. |
| `@PostAuthorize` | After the method returns a result. | Checking permissions based on the returned object. | Method has already run; does not automatically roll back side effects. |
| `@PreFilter` | Before method, on input data. | Certain collection processing cases. | Avoid silently dropping unauthorized items. |
| `@PostFilter` | After method, on returned collection. | Small datasets with clear filtering rules. | Does not replace query-level tenant filtering/pagination. |

## 8. Other annotations: `@Secured` and `@RolesAllowed`

In Spring Security 6+, you can additionally enable:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity(
    prePostEnabled = true,
    securedEnabled = true,
    jsr250Enabled = true
)
public class ExtendedMethodSecurityConfig {
}
```

Examples:

```java
import jakarta.annotation.security.RolesAllowed;
import org.springframework.security.access.annotation.Secured;

@Secured("ROLE_ADMIN")
public void rotateSystemKeys() {
    // Executes only under the corresponding role policy.
}

@RolesAllowed("ADMIN")
public void viewAdminDashboard() {
    // Role interpreted per JSR-250/Spring Security configuration.
}
```

`@Secured` typically declares string authorities (such as `ROLE_ADMIN`), whereas `@RolesAllowed` expresses roles under the JSR-250 model. They are less flexible than `@PreAuthorize` when checking `#orderId`, tenants, or domain policy logic. **Do not enable multiple annotations with conflicting semantics in parallel** without checking exactly how interceptors apply; favor a consistent convention across your team.

If the project only needs `@PreAuthorize`/`@PostAuthorize`, default `@EnableMethodSecurity` is sufficient; there is no need to enable extra options.

## 9. Spring AOP proxies, self-invocation, and transactions

### 9.1. Self-invocation can bypass method security

In standard proxy mode, method security runs only when a method call is **routed through a Spring proxy**:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ExportService {

    public byte[] exportWithoutGuard() {
        // Internal call via `this` bypasses the target method's security proxy.
        return this.generateSensitiveExport();
    }

    @PreAuthorize("hasAuthority('SCOPE_exports.read')")
    public byte[] generateSensitiveExport() {
        return new byte[] {1, 2, 3};
    }
}
```

If `exportWithoutGuard()` is callable and internally calls `this.generateSensitiveExport()`, `@PreAuthorize` on the target method may **not execute**. This is a dangerous bug when developers assume a method is protected.

Solutions:

- Place guards on **public entry points** or move sensitive methods to a **separate Spring bean**, invoking them via an injected dependency.
- Avoid relying on method security for `private`/`final` methods or objects instantiated manually with `new` outside the Spring context, due to proxy limitations.
- Write integration tests exercising the actual call paths, including service-to-service calls.
- Consider AspectJ weaving only if the project genuinely requires it and can operate it; do not alter the AOP mode lightly for a single case.

### 9.2. `@Transactional` and interceptor ordering

Example method:

```java
@PreAuthorize("hasAuthority('SCOPE_orders.write') and " +
              "@orderAccess.canEdit(authentication, #orderId)")
@Transactional
public void updateOrder(String orderId, OrderCommand command) {
    // Execute protected mutation.
}
```

This is an **illustrative snippet**; `OrderCommand` and `canEdit` must be implemented in the domain. The ordering of security and transaction interceptors is configurable and affects whether the permission check runs inside the transaction. Do not assume every `@PreAuthorize` always executes in the same transaction as the update command.

For sensitive operations, ensure owner/tenant data and business state are checked consistently using appropriate **queries/transactions/locking**. A pre-transaction permission check is insufficient when permissions can change before commit.

## 10. SecurityContext in async, scheduled jobs, and non-HTTP calls

### 10.1. Thread-bound security context

`SecurityContextHolder` uses a thread-bound strategy by default. Tasks running on other threads (`@Async`, `ExecutorService`, schedulers, message queues) **do not automatically** carry the original request's `Authentication`.

An assumption not to make:

```java
@Async
public void asyncGenerateReport() {
    // Cannot assume the HTTP thread's SecurityContext is present here.
}
```

Wrappers like `DelegatingSecurityContextExecutor` or Spring Security-supported propagation mechanisms can be used **when security intent permits**. Never propagate raw bearer tokens/`SecurityContext` into long-running jobs unconditionally, as tokens may expire or be revoked before the job executes.

For scheduled jobs or service events, explicitly define a **service principal and dedicated permissions**, and enforce appropriate authorization for that workload. If a service is invoked from multiple entry-point types, method security must be tested across every real entry point.

### 10.2. Never "mark authenticated" using request data

The pseudo-code below is an **anti-pattern** and must never go to production:

```text
subject = request.header("X-User-Id")
authentication = "authenticated" with self-declared subject
callSecureMethod(authentication)
```

Method security trusts the `Authentication` supplied by the system. If an earlier layer constructs an authentication from unverified input, downstream `hasAuthority` checks cannot repair the broken trust boundary. Only place principals/authorities into the context after performing trusted authentication per your designed model.

## 11. Multi-issuer, JWT/opaque, and token lifecycle

### 11.1. Issuer and audience must be verified first

Suppose an API accepts JWTs from issuers A and B. Both tokens might contain:

```json
{
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["orders-api"]
}
```

Identical subjects are **not necessarily** the same user across two issuers. The Resource Server must verify `iss`, signature, `aud`, timestamps, and key source; method security/domain policies should then use a composite identity or trusted identity mapping.

A token with `scope=orders.read` but `aud=["billing-api"]` must be **rejected at authentication/validation**, even if method security has `@PreAuthorize("hasAuthority('SCOPE_orders.read')")`. Scopes never turn another API's token into a valid credential.

### 11.2. Opaque tokens and introspection

When a Resource Server uses opaque tokens:

1. Extract the bearer token from the request.
2. Call the Authorization Server introspection endpoint using the Resource Server's credentials.
3. Require `active=true` and compliance with policy on audience, token type, scope, and trust source.
4. Map scopes to `SCOPE_*`, and roles to `ROLE_*` if permitted.
5. Method security enforces existing authorities, and domain policy checks owner/tenant.

HTTP 200 from introspection **does not mean** `active=true`; a revoked token can return `{"active":false}` with HTTP 200 from the AS. Method security does not replace this step.

### 11.3. Refresh tokens and ID tokens are not for API method security

| Credential | Purpose | Usable to call Resource Server APIs? |
| --- | --- | --- |
| Access token | Grants access to a Resource Server per audience/scope. | Yes, if valid for that API. |
| Refresh token | Obtains new access tokens at the token endpoint. | No. |
| ID token (OIDC) | Lets an OIDC client verify an authentication session. | Not in place of an access token. |
| Authorization code | Single-use code exchanged for tokens per grant. | No. |

The fact that a refresh token is JWT-formatted or an ID token has a valid signature **does not** permit a Resource Server to treat them as access tokens. Enforce credential type, issuer, audience, and policy strictly.

### 11.4. Revocation and stolen tokens

`@PreAuthorize` cannot detect a copied bearer token on its own. If an attacker possesses a still-valid access token with sufficient scopes, method security sees the exact same principal/authorities as the real client.

Additional defensive layers include:

- Short TTLs, narrow `aud`, minimal scopes, and object/tenant controls.
- Abuse monitoring, anomaly detection, and revoking tokens/clients when necessary.
- Refresh-token rotation/reuse detection or sender constraints depending on architecture.
- Revocation/denylist checks for JWTs when early invalidation is required; `active` introspection for opaque tokens, accounting for cache latency.
- mTLS/DPoP for sender-constrained access tokens when supported by both parties and when the Resource Server properly verifies proofs.

**Method-level authorization is one defensive layer**, not a replacement for token lifecycle design and credential verification.

## 12. Diagnosing 401, 403, and AccessDeniedException

| Scenario | Layer typically handling it | Typical outcome |
| --- | --- | --- |
| Missing access token on an endpoint requiring authentication. | HTTP authentication/filter. | 401 Unauthorized. |
| JWT with invalid signature, wrong `iss`/`aud`, expired `exp`. | Decoder/validator. | 401 Unauthorized. |
| Opaque token with `active=false`. | Introspector/provider. | 401 Unauthorized. |
| Valid token lacking `SCOPE_orders.read`. | Method security. | 403 Forbidden. |
| Right scope, but order belongs to another tenant/owner. | Domain policy in `@PreAuthorize` or service. | 403 or 404 per API design. |
| `@PostAuthorize` rejects the result. | After-method authorization. | Propagates `AccessDeniedException`, HTTP typically 403. |
| Service invoked in a job without a valid SecurityContext. | Method security / dedicated entry point. | Access denied or other error per handling; does not automatically produce HTTP 401. |

**401** generally indicates authentication, while **403** generally indicates authorization. Final status codes also depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, anonymous authentication, and exception translation. A method invoked outside HTTP will not automatically emit an HTTP 403 response; it may throw an exception for the caller to handle.

### Troubleshooting checklist order

1. Did the client send an access token in `Authorization: Bearer ...`?
2. Did the Resource Server verify the issuer, signature/introspection, token type, expiry, and audience?
3. Which `GrantedAuthority` instances does `Authentication` actually contain? Are `SCOPE_`/`ROLE_` prefixes correct?
4. Is `@EnableMethodSecurity` active, and is the service invoked through a Spring proxy?
5. Does the expression resolve `#orderId`, `authentication`, and the domain policy bean properly?
6. Are domain owner/tenant checks comparing against the **verified** identity?
7. Is there self-invocation, lost async context, or missing data-layer filtering?

When investigating, never log raw access tokens, refresh tokens, HTTP `Authorization` headers, or full JWTs containing sensitive data. You can log request IDs, verified client IDs, policy names, required scopes, 401/403 statuses, and sanitized internal error codes.

## 13. Testing method security and real call paths

### 13.1. Quick tests with `@WithMockUser`

Spring Security Test lets you construct an `Authentication` with mocked authorities to test method interceptors:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class ReportServiceSecurityTest {
    @Autowired
    ReportService service;

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void userWithReadScopeCanRead() {
        assertEquals("Nội dung báo cáo", service.getReport());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_reports.write")
    void userWithoutReadScopeIsDenied() {
        assertThrows(
            AccessDeniedException.class,
            () -> service.getReport()
        );
    }
}
```

This test assumes the `ReportService` bean from section 3.3 is in the Spring context and method security is enabled. `@WithMockUser` **does not** verify JWT signatures or introspection; it only confirms that the method interceptor evaluates authorities properly.

### 13.2. MockMvc with JWT or opaque tokens

Spring Security Test also provides request post-processors:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Snippet inside a MockMvc test with matching endpoint and fixtures:
mvc.perform(get("/api/reports").with(
        jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")
        )
    ))
   .andExpect(status().isOk());
```

For opaque tokens, use `opaqueToken()` instead of `jwt()` in the corresponding test. Both test helpers construct mock authentications and **bypass real token verification**, so they cannot prove that the decoder/issuer/introspection setup is configured correctly.

### 13.3. Integration tests with a real Resource Server or stub AS

To verify end-to-end boundaries, add tests covering:

- Valid JWT with expected issuer and audience; JWT with invalid signature, wrong issuer, wrong audience, expired.
- Opaque token `active=true` and `active=false`; AS introspection failures or invalid Resource Server credentials.
- Sufficient/missing scopes, wrong authority prefix, wrong role mapping.
- Client with read scope sending an order ID belonging to another tenant.
- Self-invocation calling a sensitive method from an unprotected method.
- Method running in an async job without a valid `SecurityContext`.
- Token revocation and staleness windows when caching is enabled.

Some MockMvc tests only exercise HTTP controller request/response handling; for service-level permissions, ensure the controller **actually invokes the annotated bean** so the proxy/interceptor is tested.

### Minimum test matrix

| Test | Token / Authentication | Method/object permission | Expected outcome |
| --- | --- | --- | --- |
| Valid access token | `aud=orders-api`, scope `orders.read` | Owner in same user/tenant | Allowed. |
| Wrong issuer/audience | Token not intended for API | Method may require right scope | Blocked at authentication. |
| Expired or revoked | Token no longer valid | Any method | Blocked before business execution. |
| Missing scope | Authenticated token, only has `orders.write` | Needs `orders.read` | Access denied. |
| Wrong tenant | Token has `orders.read` | Order in another tenant | Access denied in domain policy. |
| Identical sub across two issuers | Same `sub`, different `iss` | Data belongs to other issuer | Does not misidentify owner. |
| Correct role mapping | Verified authority `ROLE_ADMIN` | `hasRole('ADMIN')` | Permitted per policy. |
| Spoofed scope from client | Client sends `X-Scope: admin` | Token lacks that authority | Grants no extra permissions. |
| Self-invocation | Valid authentication lacking permission | Sensitive method called internally | Test catches proxy bypass; fix design. |
| Background task | No valid context | Method requires authority | Not permitted automatically. |

## 14. Common implementation mistakes

**Mistake 1 — Checking only `authenticated()` at HTTP and assuming authorization is complete.** A valid token does not imply having the right scope or permission on an object.

**Mistake 2 — Adding `@PreAuthorize` while forgetting `@EnableMethodSecurity`.** Annotations will not be enforced if the interceptor infrastructure is not activated.

**Mistake 3 — Calling sensitive methods via `this.someMethod()`.** Self-invocation can bypass the Spring proxy, skipping permission checks on the target method.

**Mistake 4 — Using `@PostAuthorize` for operations with side effects.** The check happens after the method runs and does not undo data modifications or external calls.

**Mistake 5 — Treating `hasRole('ADMIN')` as equivalent to `SCOPE_admin`.** Scopes and roles belong to different namespaces; mappings must come from a trusted source.

**Mistake 6 — Using `authentication.name` as a global owner in multi-issuer setups.** Two issuers can emit identical subjects; identity keys must be bound to issuer/tenant.

**Mistake 7 — Trusting client-sent `X-Tenant-Id` or `X-Role`.** Unverified headers and request parameters are not proof of permissions.

**Mistake 8 — Filtering tenants only after loading all records.** `@PostFilter` does not replace database row-level policies and can leak data via logs/caches or distort pagination.

**Mistake 9 — Using refresh tokens or ID tokens as access tokens.** Credential purposes differ even when both are JWTs; the Resource Server must verify token type and audience.

**Mistake 10 — Assuming method security prevents token replay.** If a bearer token is stolen, it can still carry valid authorities. Combine TTLs, revocation, detection, and sender constraints.

## 15. Applied scenarios

### Scenario A — Right scope, wrong order owner

User A has a valid JWT containing `SCOPE_orders.read`. A calls `getOrder("order-b")`, which belongs to B. The method has `@PreAuthorize("hasAuthority('SCOPE_orders.read')")`.

**Analysis:** The token passes authentication and the scope check, yet the method can still load B's order. Owner/tenant domain checks or resource-scoped queries are needed. Scopes only identify the operation type.

### Scenario B — Method security "not working"

`ExportService.exportWithoutGuard()` calls `this.generateSensitiveExport()`; the target method has `@PreAuthorize`, yet runs without sufficient permissions.

**Analysis:** Internal calls do not go through the Spring proxy. Guard the entry point or extract the sensitive method into another bean, and add integration tests.

### Scenario C — Same sub across two issuers

Issuer A and Issuer B both issue `sub=user-42`. Order data is tied to an account from Issuer A; a token from B has a valid read scope.

**Analysis:** Never treat the two subjects as the same identity. Enforce and use `issuer + subject + tenant` or a trusted identity mapping at the domain layer.

### Scenario D — Background job calling a protected service

A scheduler invokes `ReportService.getReport()`, with no HTTP request and no `Authentication` in context.

**Analysis:** Do not disable `@PreAuthorize` just to let the job run. Define an authorized principal/service authority and how the job obtains context if required by architecture, verifying tokens/delegation accordingly.

### Scenario E — Valid JWT with wrong audience

A JWT is signed by a trusted Authorization Server with `scope=orders.read`, but `aud=["billing-api"]`. The orders API has `@PreAuthorize("hasAuthority('SCOPE_orders.read')")`.

**Analysis:** The orders API must reject it **before the method** because the access token is not intended for this Resource Server. Never let method annotations become the sole audience check.

### Scenario F — PostAuthorize hiding data after query

The repository loads thousands of orders across tenants; the method uses `@PostFilter` to remove orders not belonging to the user.

**Analysis:** Even though the final response only includes permitted orders, all records were loaded into the service. Push owner/tenant conditions down into SQL/queries to constrain data at the source and ensure proper pagination/caching.

## 16. Implementation checklist

1. The Resource Server must **validate access tokens first**: verify issuer, signature or introspection, audience, timestamps, and token status.
2. Enable `@EnableMethodSecurity` and ensure service calls pass through Spring proxies.
3. Map `scope` → `SCOPE_*` and roles → `ROLE_*` under controlled rules; avoid granting authorities from unverified claims.
4. Use `@PreAuthorize` for sensitive actions, especially those with mutations/side effects.
5. Enforce domain policies by **issuer + subject + tenant + object + action** when multi-tenant/multi-issuer models require it.
6. Constrain data directly in queries/transactions to reduce race conditions and cross-tenant leaks.
7. Use `@PostAuthorize`/`@PostFilter` only when understanding their evaluation timing and cost.
8. Test both method security with `@WithMockUser` and real HTTP paths with JWT/opaque validation, 401/403 responses, ownership, and async/self-invocation cases.
9. Protect the access/refresh token lifecycle, revocation, TTLs, replay detection, and sender constraints; method security handles **authorization** only.

### References

- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, proxies, and authorization customization.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request-level authorization before invoking controllers/services.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT access token validation, issuer checks, and authority mapping.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and `SCOPE_*`.
- [Spring Security — Test Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): testing `@WithMockUser` and method authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token transport and theft risk model.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): verifying opaque access token status.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): token lifecycle controls, replay protection, and OAuth 2.0 flows.
