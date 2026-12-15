# @PostAuthorize: checking permissions after a method returns

## 1. The problem `@PostAuthorize` solves

In Spring Security, an HTTP request may pass **access token authentication** and yet the caller still lacks permission to view a specific object. For example, a JWT access token carries the `orders:read` scope, matching the Orders API's issuer (`iss`) and audience (`aud`); however, the requested order belongs to another customer.

A check like `hasAuthority('SCOPE_orders:read')` indicates the token has permission to read orders **functionally**, not that it has permission to read **order number 900**. When the decision depends on the data returned by the method, Spring Security provides the **`@PostAuthorize`** annotation to evaluate permissions **after the method executes successfully, but before the result is handed to the caller through the security proxy**.

Conceptual example:

```java
@PostAuthorize("returnObject.ownerSubject == authentication.name")
public OrderView getOrder(long id) {
    return repository.findViewById(id)
        .orElseThrow(() -> new OrderNotFoundException(id));
}
```

Note: this expression **only introduces the syntax** and should not be copied as a production policy when a system has multiple issuers/tenants or `Authentication.getName()` is not a verified `sub`. A later section builds a policy matching **issuer + subject + tenant** combined with scope checks.

Lesson objectives:

- Understand when `@PostAuthorize` executes and the special `returnObject` variable in SpEL.
- Distinguish `@PostAuthorize` from `@PreAuthorize`, `@PostFilter`, and URL-level permissions.
- Understand the relationship among `Authentication`, principal, `sub`, authorities, JWT/opaque tokens, and object ownership.
- Know when **not** to use post-authorization, especially on mutating methods or methods with side effects.
- Implement, test, and operate method security in Spring Security 6+ following the fail-closed principle.

## 2. Authentication and authorization flow in a Resource Server

`@PostAuthorize` **does not verify token signatures**. It operates on the `Authentication` that the security system created after validating the token or session per configuration.

In an OAuth 2.0 Resource Server:

1. The client sends an access token via `Authorization: Bearer ...` over HTTPS.
2. Spring Security Resource Server verifies the JWT using trusted public keys or validates an opaque token via introspection.
3. The RS must verify **`iss`, `aud`, expiration, token type/profile**, and sender constraints such as DPoP/mTLS if applied.
4. Spring creates `Authentication` and maps scopes/claims to `GrantedAuthority`.
5. When a service bean is invoked through a Spring AOP proxy, method security can check **before** execution (`@PreAuthorize`) and **after** return (`@PostAuthorize`).
6. If post-authorization denies access, method security throws an access exception rather than returning the result to a normal caller.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as Spring Security filter chain
    participant P as Method-security proxy
    participant S as OrderQueryService
    participant D as Database
    C->>F: GET /api/orders/900 + Bearer token
    F->>F: Verify token, iss, aud, exp, scope...
    F->>P: Verified Authentication
    P->>P: @PreAuthorize if present
    P->>S: Call getOrder(900)
    S->>D: Load order
    D-->>S: OrderView with owner/tenant
    S-->>P: OrderView
    P->>P: @PostAuthorize evaluates returnObject
    alt Authorized
        P-->>C: Result via controller/HTTP
    else Unauthorized
        P-->>C: Access denied (typically 403)
    end
```

**Distinguishing 401 and 403:** missing/invalid/expired access tokens typically result in **401 Unauthorized**; authenticated requests lacking sufficient permissions typically result in **403 Forbidden**. For ownership checks, an application may intentionally use **404 Not Found** to avoid disclosing resource existence, but this must be designed deliberately; `@PostAuthorize` does not turn denials into 404 by default.

## 3. Syntax and semantics of `@PostAuthorize`

`@PostAuthorize` accepts a **Spring Expression Language (SpEL)** expression. When the expression evaluates to true, the result is permitted to be returned; if false, access is denied via method security.

```java
import org.springframework.security.access.prepost.PostAuthorize;

@PostAuthorize("returnObject != null and returnObject.published")
public DocumentView readPublishedDocument(long documentId) {
    return documentService.load(documentId);
}
```

Here `returnObject` is the object returned by the method after execution. Properties referenced in the expression must match the actual object type and how Spring Expression accesses properties.

### Common variables and functions

| Expression / variable | Meaning | Pitfalls |
| --- | --- | --- |
| `returnObject` | Return value of the protected method | May be `null`; type could be DTO, entity, `Optional`, `ResponseEntity`… |
| `authentication` | Current `Authentication` in security context | `getName()` is not necessarily the canonical subject stored in DB |
| `principal` | Principal object of the authentication | With JWT usually `Jwt`, but opaque/session/OIDC logins have different types |
| `hasAuthority('SCOPE_orders:read')` | Checks for an exact authority | Only checks functional scope, not owner/tenant |
| `hasRole('ADMIN')` | By convention usually checks `ROLE_ADMIN` | `ROLE_ADMIN` is not automatically generated from arbitrary `roles` claims |
| `@beanName.method(...)` | Calls a policy bean in the Spring container | Bean must make trusted decisions, avoiding blindly accepting IDs from requests |
| `#orderId` | Method parameter if Spring can resolve parameter names | Parameter names must be retained via compiler metadata or `@P` |
| `hasPermission(...)` | Calls configured `PermissionEvaluator` or mechanism | Does not provide domain ACLs unless implemented |

SpEL allows combining conditions with `and`, `or`, `!`, comparisons, and property access. For complex authorization logic, **prefer a strongly typed Java policy bean** instead of writing a long SpEL string full of sensitive comparisons.

### Post-authorization with null values

If a service may return `null`, an expression like `returnObject.ownerId` can cause an expression error or unexpected behavior. Enforce a **fail-closed** rule:

```java
@PostAuthorize("returnObject != null and returnObject.ownerId == authentication.name")
public OrderView findOrder(long id) {
    // Syntax illustration only for a single-issuer system,
    // where authentication.name is clearly defined as the owner ID.
    return repository.findViewById(id).orElse(null);
}
```

In typical REST designs, missing records should be handled consistently (`404`) in the service/controller; do not arbitrarily return `null` to represent "unauthorized".

## 4. How does `@PostAuthorize` differ from `@PreAuthorize` and `@PostFilter`?

| Mechanism | Timing | Data available to inspect | Appropriate use case |
| --- | --- | --- | --- |
| `@PreAuthorize` | **Before** calling the method | Authentication and call arguments | Check scope, role, tenant/request ID before querying or updating |
| `@PostAuthorize` | **After** the method returns successfully | Authentication, arguments, and `returnObject` | Verify whether returned data belongs to the caller, on read methods without side effects |
| `@PreFilter` | Before call, filters a supported collection parameter | `filterObject` and filter target config | Niche cases needing to strip input elements, not a substitute for business validation |
| `@PostFilter` | After call, filters each element of a supported collection | `filterObject` | Suitable only for small collections, never a substitute for DB-level permission filtering |
| HTTP `authorizeHttpRequests` | In the security filter chain | URL, HTTP method, Authentication | Blocks API endpoints upfront, but cannot inspect DTOs returned by services |

Two-phase combination example:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@PostAuthorize("@orderAccess.canRead(authentication, returnObject)")
public OrderView getOrder(UUID id) {
    return orderRepository.findViewById(id)
        .orElseThrow(() -> new OrderNotFoundException(id));
}
```

- Lacking `SCOPE_orders:read` → method is **not called**.
- Has scope but lacks permission for the record → read method runs, **result is blocked** by `@PostAuthorize`.
- Has scope and valid owner/tenant → result is returned.

**Do not use `@PostFilter` to mask missing database checks:** filtering after loading thousands of records wastes resources and risks leaking information via total record counts, pagination, sorting, caches, or logs. For large lists, database queries must be constrained by principal/tenant **from the start**.

## 5. Enabling method security in Spring Security 6+

In Spring Security 6+, the standard configuration is `@EnableMethodSecurity`. This is a **separate** step from configuring `SecurityFilterChain`.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity(prePostEnabled = true)
public class MethodSecurityConfig {
}
```

In `@EnableMethodSecurity`, support for pre/post annotations is typically enabled by default; `prePostEnabled = true` is specified here for clarity.

Example JWT Resource Server filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurity {
    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}));

        return http.build();
    }
}
```

**What is missing from the example:** issuer/JWKS, audience, JWT access-token type/profile, token lifetime, and other API permissions must be fully configured on the decoder/validator. `@PostAuthorize` **cannot compensate** for flaws in token verification. In production, scope rules are commonly placed directly on `@PreAuthorize` methods or on both URLs and methods so internal call paths cannot bypass URL policies.

### Spring AOP proxy as an execution prerequisite

Method security is typically implemented via **AOP proxies**:

- The method must be called through a Spring-managed bean and security proxy for the annotation to be evaluated.
- Internal calls **`this.getOrder(...)`** from another method in the same object (**self-invocation**) typically bypass the proxy; `@PostAuthorize` may not run.
- Do not expect proxy protection on private/final/static methods or objects instantiated directly with `new` outside the container. Proxy details depend on JDK proxy/CGLIB configuration and Spring version.
- Service method annotations must be placed where Spring can detect and proxy them; do not place them only on a helper called directly.
- For asynchronous, reactive, or methods returning other wrappers, check the exact **return type** evaluated by the advice. Examples in this lesson assume **Spring MVC/Servlet and synchronous methods returning an object**.

For special execution flows, use the appropriate method-security integration rather than assuming an annotation always runs on every Java call.

## 6. Real-world scenario: reading an order by issuer, subject, and tenant

In a multi-tenant system, `sub` must not be treated as a global user ID. Two different Authorization Servers may issue the same `sub="123"` for two different subjects. Therefore, the decision to allow reading an order should check:

1. The token has been **authenticated by the RS** with `iss`, `aud`, and required JWT/opaque token checks.
2. The token's subject is a valid human user, not a misused machine token.
3. The caller has `SCOPE_orders:read`.
4. The record is associated with the right **issuer and subject**.
5. The tenant in the token conforms to AS/RS policy and matches the record's tenant, or a separately defined cross-tenant administrative permission applies.

The following example read model is built from trusted database data:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderView(
    UUID id,
    String ownerIssuer,
    String ownerSubject,
    String tenantId,
    BigDecimal total
) {}
```

This is an **internal read model for post-authorization**. Not all owner/tenant fields need to be serialized in the JSON response to clients. The controller can map the authorized `OrderView` to a narrower public DTO.

### 6.1. Object-level policy bean

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component("orderAccess")
public class OrderAccessPolicy {

    public boolean canRead(Authentication authentication, OrderView order) {
        if (order == null ||
            !(authentication instanceof JwtAuthenticationToken token) ||
            !token.isAuthenticated()) {
            return false;
        }

        var jwt = token.getToken();

        if (jwt.getIssuer() == null ||
            jwt.getSubject() == null ||
            jwt.getSubject().isBlank()) {
            return false;
        }

        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            return false;
        }

        // jwt has passed through a trusted JwtDecoder and validators.
        // ownerIssuer/ownerSubject/tenantId come from DB, not the request.
        return jwt.getIssuer().toString().equals(order.ownerIssuer())
            && jwt.getSubject().equals(order.ownerSubject())
            && tenant.equals(order.tenantId());
    }
}
```

Key points to note:

- This policy bean is an example for **JWT access tokens with a human subject**. If the system accepts opaque tokens or `OidcUser` sessions, a separate policy adapter is required to read the subject from the corresponding authentication source.
- `JwtAuthenticationToken` in the example is assumed to be produced by **Spring Resource Server after verifying issuer, audience, expiration, token type, and signature**; `canRead` itself does not re-verify the signature.
- The `tenant_id` claim may only be trusted when the AS has an issuance contract and the RS verifies valid issuer/tenant mappings. If this claim is absent, resolve the tenant from an internal **verified** subject mapping, not from client-supplied query/header values.
- For administrators permitted to view others' records, use a dedicated policy branch checking scope, role, tenant, and auditing. Never add an exception `return true` just because a client passes `admin=true`.
- Direct string comparisons can be replaced with an internal user key `(verified issuer, subject)` and database relationships to reflect disabled accounts or ownership transfers.

### 6.2. Query service protected by two annotations

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {

    private final OrderRepository orderRepository;

    public OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    @PostAuthorize("@orderAccess.canRead(authentication, returnObject)")
    @Transactional(readOnly = true)
    public OrderView getOrder(UUID id) {
        return orderRepository.findViewById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
    }
}
```

`OrderRepository` and `OrderNotFoundException` are application components, not default Spring Security types. URL rules and service beans must be deployed consistently; do not create alternate bypass paths calling the repository and returning data without going through the method-security proxy.

**Limitation:** here the method reads the record **before** post-authorization. Thus the query may still consume resources and affect logs/metrics. For multi-tenant APIs or sensitive data, the better pattern is filtering queries by tenant and owner **directly in the database**, using `@PostAuthorize` as *defense in depth* rather than the sole line of defense.

## 7. Why is comparing `authentication.name` with owner insufficient?

A familiar example:

```java
@PostAuthorize("returnObject.ownerId == authentication.name")
public OrderView getOrder(long id) {
    return service.load(id);
}
```

It is only accurate when a clear contract holds:

- `authentication.getName()` actually equals the **owner ID** in the same format as in the DB, not a display username or email;
- data belongs to **a single issuer/namespace** with no subject collisions;
- the method returns a non-null object with `ownerId` supplied by a trusted DB;
- there are no machine tokens, impersonation, or delegation scenarios.

In Spring Security, `JwtAuthenticationConverter.setPrincipalClaimName(...)` can cause `getName()` to derive from `preferred_username` instead of `sub`, while `getPrincipal()` remains a `Jwt`. Usernames or emails can change and are not unique across issuers.

**Recommendation:** put business identity logic in `@orderAccess.canRead(authentication, returnObject)`, map the verified `(iss, sub)` to an internal user/tenant, and enforce ownership in the repository or service.

Do not treat `client_id` as a user ID: an access token issued under the **Client Credentials Flow** may represent a service account with no human behind it. Do not accept an **ID Token** at an API merely because its `sub` claim looks like a user ID.

## 8. When is `@PostAuthorize` an appropriate choice?

Appropriate cases:

- **Single-record queries** returning a single loaded DTO or entity where owner/tenant can only be confirmed after reading the data.
- **Document reads** with visibility/publication attributes or document-attached ACLs.
- **Resource reads depending on dynamic relationships** where policy needs attributes of the result.
- **An extra defensive layer** around permission-filtered repository queries, catching bugs in the query layer.

Cases where alternatives should be considered:

| Case | Why `@PostAuthorize` may be unsuitable | Primary alternative |
| --- | --- | --- |
| `create/update/delete` | Action has already executed before post-condition check | `@PreAuthorize`, policy service before mutation, and transaction/database constraints |
| Sending emails, publishing events, calling external APIs | Side effects cannot be "recalled" with a 403 error after the method | Authorize **before** sending; outbox/transactions where applicable |
| Querying large collections | Post-checking a collection object does not provide per-element filtering; `@PostFilter` is memory-heavy | Queries constrained by tenant/owner in the DB |
| Streams, lazy results, pagination | Data may be generated/accessed after method return; counts or metadata may leak | Enforce controls at the data access layer; choose safe projections |
| `Optional` or `ResponseEntity` | `returnObject` is the wrapper, not the entity directly | Split read method returning domain object or write type-aware policy |
| `CompletableFuture`, `Mono`, `Flux` | Data resolution timing and method-security integration differ from synchronous flows | Use appropriate reactive/async method-security variants and test against the framework |
| Multiple callers bypassing Spring proxy | Self-invocation or manually instantiated objects skip advice | Refactor into proxied beans; test real call paths |

For single read methods, post-authorization can be an effective safety layer. For **mutations**, consider `@PostAuthorize` **insufficient**.

## 9. Critical warning: side effects occur before denial

Suppose:

```java
// UNSAFE: post-authorization does not stop write actions that already ran.
@PostAuthorize("@orderAccess.canEdit(authentication, returnObject)")
public OrderView transferOrder(UUID id, String newOwner) {
    Order order = repository.findById(id).orElseThrow();
    order.setOwner(newOwner);              // Side effect
    repository.save(order);                // May write to DB
    notificationService.sendChanged(id);  // May send notification
    return mapper.toView(order);
}
```

If `@PostAuthorize` subsequently denies access, the ownership change or notification dispatch **may have already occurred**. With `@Transactional`, rollback behavior depends on proxy advice/transaction boundary ordering and commit timing; you cannot assume every side effect will be undone. External services, emails, message brokers, and audit events in particular cannot be automatically rolled back by a Java exception.

Safer pattern:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:write') and " +
              "@orderMutationPolicy.canTransfer(authentication, #id, #newOwner)")
@Transactional
public void transferOrder(UUID id, String newOwner) {
    orderCommandService.performAuthorizedTransfer(id, newOwner);
}
```

**Preconditions in the example still require consistency re-checks when data changes**: if owner/tenant or record state can mutate between check and update (TOCTOU), use conditional update queries, locks/versions, or appropriate transactions. Do not treat `@PreAuthorize` as the sole solution to race conditions.

For sensitive commands, policies should be enforced at the business operation boundary prior to irreversible side effects; database constraints and transaction logic serve as complementary layers.

## 10. `returnObject` with different return types

### Returning an entity/DTO

```java
@PostAuthorize("returnObject != null and " +
               "@documentAccess.canRead(authentication, returnObject)")
public DocumentView getDocument(long id) {
    return repository.loadView(id);
}
```

The policy can access already-loaded properties. Avoid triggering lazy associations inside SpEL if the JPA session is closed or if extra queries are expensive. Instead, build a read model/projection containing sufficient fields for the check.

### Returning `Optional<T>`

```java
@PostAuthorize("@orderAccess.canReadOptional(authentication, returnObject)")
public Optional<OrderView> findOrder(UUID id) {
    return repository.findViewById(id);
}
```

Here `returnObject` is **`Optional<OrderView>`**, so the policy must properly handle `isPresent`/`get` (after verifying presence). Do not write `returnObject.ownerSubject`, as that property does not exist on `Optional`. For REST endpoints, it is usually simpler for the service to return `OrderView` or throw a not-found exception.

### Returning `ResponseEntity<T>`

If you annotate a method returning `ResponseEntity<OrderDto>`, `returnObject` is the response wrapper, not the body. Avoid placing authorization on transport wrappers; prefer service methods returning domain/read models and have the controller construct the HTTP response **after service authorization succeeds**.

### Returning a collection

`@PostAuthorize` decides for **the entire result**, not individual items:

```java
@PostAuthorize("@reportAccess.canReadFullReport(authentication, returnObject)")
public List<ReportRow> getReport() {
    return repository.readFullReport();
}
```

If only a subset of records may be viewed, filter in the database query instead of returning a list and expecting `@PostAuthorize` to handle elements individually. `@PostFilter` is a separate tool, but should not be the primary strategy for large or paginated datasets.

## 11. Exceptions, transactions, caches, and side channels

`@PostAuthorize` typically prevents a denied object **from being returned through the method proxy**, but does not erase all traces of method execution.

- **Queries/logs:** data may already appear in SQL logs, debug logs, traces, metrics, or exceptions. Avoid logging PII, raw JWTs, and sensitive objects before permission checks.
- **Caching:** `@Cacheable`, application caches, and HTTP caches are independent layers. Advice ordering and per-user/tenant cache keys must be tested; never place unauthorized results into a shared cache where they could be served to another user.
- **Transactions:** a method may finish a transaction before post-authorization runs. Do not rely on `AccessDeniedException` to roll back an already-committed write.
- **Method exceptions:** if the method throws an exception before producing a return value, post-authorization on `returnObject` does not run as in the success path. Handle not-found/permission errors consistently, avoiding leaking record existence via differing error messages.
- **Timing:** callers may measure timing differences between existing and non-existing records. For highly sensitive data, prefer permission-scoped database queries.
- **Serialization:** serialize the result only after the method proxy permits it; do not stream/flush partial response data before checking permissions.
- **Multi-tenancy:** cache keys and queries should include tenant/resource/user policy context where needed, not just an `id` that might collide across namespaces.

If a service has multiple entry points (REST, scheduler, message consumer), clearly define **which entry point establishes Authentication and service enforcement**. For system jobs, do not assume a user's `SecurityContext` automatically propagates across asynchronous threads.

## 12. Principal, subject, authorities, and JWT/opaque token differences

Post-method authorization must use **verified** information:

| Request type | Typical principal | Identifier to use | Additional controls |
| --- | --- | --- | --- |
| JWT access token with Spring Resource Server | `Jwt` in `JwtAuthenticationToken` | `(verified iss, sub)` + verified tenant | JWT signature/JWKS, `aud`, `exp`, token type, scopes |
| Opaque access token | `OAuth2AuthenticatedPrincipal` in `BearerTokenAuthentication` | Introspection `sub` per configured issuer/AS, or service client identity | `active`, audience/resource per contract, scopes, introspection cache |
| OAuth2 Login/OIDC web app | `OidcUser` in `OAuth2AuthenticationToken` | ID Token `sub` and verified issuer | Session, CSRF, OIDC login flow; do not use ID Token at APIs |
| Client Credentials | Principal/service identity per AS and grant profile | Service account/client ID and separate tenant policy | Do not assume `sub` represents a human |
| Bearer token with DPoP/mTLS | Same auth type or custom converter after verification | Subject + sender-constraint proof | Verify `cnf`, proof/key/mTLS binding at the appropriate layer |

**Never** place an unverified JWT into `SecurityContext` and use `@PostAuthorize` as if claims were trustworthy. The `sub`, `scope`, and `tenant_id` claims can all be forged by the sender without signature/issuer/audience verification.

**Never** use the request's `id` or owner field as the subject. `#id` may select a record, but it is not an authoritative source of who the caller is.

A Resource Server must still protect tokens against theft/replay with HTTPS, appropriate access token lifetimes, minimal scopes/audiences, refresh token rotation/reuse detection at the AS, and sender constraints where applicable. `@PostAuthorize` is only **an authorization layer**, not a measure to stop bearer token copying.

## 13. Testing method security properly

A meaningful test must verify both the **denial decision** and **no data leakage / no side effects**.

| Test case | Token/principal | Returned data | Expectation |
| --- | --- | --- | --- |
| Read user's own record | Issuer A, sub U1, tenant T1, read scope | Owner A/U1/T1 | Allowed |
| Right subject, **wrong issuer** | Issuer B, sub U1 | Owner A/U1/T1 | 403 |
| Right issuer/subject, wrong tenant | A/U1/T2 | Owner A/U1/T1 | 403 |
| Right owner but missing scope | A/U1/T1, no read scope | Owner A/U1/T1 | 403 **before querying** thanks to `@PreAuthorize` |
| No valid Authentication | Anonymous or unauthenticated | Any | Blocked per security policy, typically 401/403 depending on path |
| Machine token on human-only endpoint | Client credentials | User owner | Denied |
| Method returns `null` | Any auth | `null` | Fail closed, no unhandled NPE |
| Method returns `Optional.empty()` | Valid auth | No record | 404/empty per contract, no invalid field reads |
| Record does not exist | Valid auth | Throws not-found | Consistent 404, no metadata leakage |
| Two users with same `sub` but different issuers | A/U1 vs B/U1 | Record A/U1 | Only A/U1 allowed |
| GET with right scope but non-owner | Valid JWT | Different owner | 403/404, no DTO returned |
| Self-invocation in service | Call `this.getOrder()` | Any | Test must detect bypass and refactor |
| Write method with post-check denial | Insufficient auth | Has side effect | Must not rely on post-check; fix to pre-check |
| Decoder ignores audience | Valid signature, wrong aud | Any | 401 at token validation, never reaches service |
| Expired or wrongly signed JWT | Invalid token | Any | 401 before method |

### 13.1. Testing `@PostAuthorize` on a Spring-managed bean

With JUnit and Spring Test, obtain the **bean from the application context** so calls go through the proxy:

```java
@SpringBootTest
class OrderQueryMethodSecurityTest {

    @Autowired
    OrderQueryService orderQueryService; // Spring-managed, proxied

    @Test
    void rejectsOrderOwnedByAnotherSubject() {
        Jwt jwt = Jwt.withTokenValue("test-only")
            .header("alg", "RS256")
            .claim("iss", "https://id.example.com/realms/customers")
            .claim("sub", "usr-attacker")
            .claim("aud", "https://api.example.com/orders")
            .claim("tenant_id", "tenant-a")
            .build();

        var auth = new JwtAuthenticationToken(
            jwt,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );

        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(auth);
        SecurityContextHolder.setContext(context);

        try {
            // Test fixture: this Order ID belongs to usr-owner, not usr-attacker.
            assertThrows(
                AccessDeniedException.class,
                () -> orderQueryService.getOrder(ORDER_ID_OWNED_BY_OTHER)
            );
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

Imports, `ORDER_ID_OWNED_BY_OTHER`, and repository fixtures are omitted to highlight the test logic. `JwtAuthenticationToken` here is **manually constructed**, without signature verification. The test is valuable for evaluating `@PreAuthorize`/`@PostAuthorize` and policy beans, but **does not prove the real JwtDecoder verifies issuer/audience**.

Add integration tests sending test Bearer JWTs through the configured endpoint/decoder (or a trusted fake JWKS/introspection server in tests) to verify that tokens with invalid issuer/audience/signature/expiry are blocked.

### 13.2. When using `@WithMockUser` or MockMvc `jwt()`

- `@WithMockUser(username = "alice", authorities = {"SCOPE_orders:read"})` creates a user-style mock authentication; **it is not like `JwtAuthenticationToken`**. A JWT-only policy bean will deny it by design. Use this helper for policies independent of JWT claims, or populate a custom security context in tests.
- `SecurityMockMvcRequestPostProcessors.jwt()` injects a mock `Authentication` into MockMvc for request authorization testing; it typically **bypasses signature/issuer/audience verification of the real decoder**.
- Combine **service proxy tests**, **HTTP response/status tests**, **unchanged-DB assertions**, and **decoder/opaque introspector tests** to cover the boundaries thoroughly.
- Testing a bean instantiated with `new OrderQueryService(...)` will not trigger Spring method-security advice and can lead to false conclusions about `@PostAuthorize`.

## 14. Debugging and troubleshooting when post-authorization does not run

When an annotation appears "not to work", check in order:

1. Is `@EnableMethodSecurity` active in the actual application context?
2. Is the object whose method is called a proxied Spring-managed bean, or was it created with `new`?
3. Is there **self-invocation** (`this.method()`), a private/final method, or a call path bypassing the proxy?
4. Does the method return the exact type expected by the SpEL/policy? Is `returnObject` null or wrapped differently?
5. Is the `Authentication` in context JWT, opaque, OidcUser, or anonymous? Which claim does `authentication.name` derive from?
6. Have the JWT decoder/introspection checks verified `iss`/`aud`/expiration/token type? Never debug by disabling validation.
7. Is the authority actually `SCOPE_orders:read` or another string produced by the converter?
8. Does the bean name in SpEL (`@orderAccess`) match `@Component("orderAccess")`?
9. Are multiple security filter chains, proxy ordering, transaction/cache advice, or async boundaries altering the flow?
10. Does the test invoke the actual protected entry point and verify **403/401** plus no data leakage?

For investigation, log **non-sensitive** values: request ID, resource type, allow/deny outcome, reason code, verified issuer, and principal type. Never log raw JWTs, opaque tokens, refresh tokens, DPoP proofs, session cookies, or the entire `returnObject` if it contains user information.

## 15. Common design pitfalls

1. **Using `@PostAuthorize` for mutations.** Permission is denied after the action already occurred, with no guaranteed rollback.
2. **Treating `returnObject.ownerId == authentication.name` as a universal rule.** Name is not necessarily `sub`, and subjects can collide across issuers.
3. **Forgetting to enable `@EnableMethodSecurity`.** The annotation is present but no advice processes it.
4. **Calling methods internally via `this`.** Bypasses the AOP proxy, skipping post-authorization.
5. **Checking only role/scope while omitting owner/tenant.** Creates per-record IDOR/BOLA vulnerabilities.
6. **Assuming `@PostAuthorize` verifies JWTs.** Token validation must be performed by the RS before building Authentication.
7. **Trusting an ID Token as an access token.** Wrong intended `aud` and API purpose.
8. **Placing unauthorized objects into a shared cache before checking permissions.** Easily leaks through the cache or other code paths.
9. **Forgetting `null`, Optional, and wrapper cases.** SpEL receives an unexpected type or throws a runtime error.
10. **Using `@PostFilter` for large collections.** Wastes resources and can leak pagination metadata.
11. **Treating `@WithMockUser`/MockMvc `jwt()` as testing token signatures.** They are mock authentications for policy testing.
12. **Failing to check side effects and exception paths.** Results might be blocked while emails/events/DB changes already occurred.
13. **Hardcoding tenant from request or mapping roles from foreign issuers.** Ignores token trust domains.
14. **Manually setting SecurityContext on another thread without lifecycle management.** Leads to principal confusion or missing auth.
15. **Logging the full `returnObject` or bearer header on access denied.** Turns observability tooling into a data leak channel.

## 16. Review scenarios

**Scenario 1.** Orders API successfully validates a JWT with `iss=A`, `aud=orders`, `sub=U1`, scope `orders:read`. The service returns a record with owner `issuer=A, subject=U2`. How must `@PreAuthorize` and `@PostAuthorize` decide?

**Hint:** The scope can pass pre-authorization; post-authorization must deny because the owner differs. Do not send the DTO in the response.

**Scenario 2.** A service updates order status and sends an email; `@PostAuthorize` denies because the user does not own the order. Can you guarantee the transaction will automatically roll back every action?

**Hint:** No. Email/external side effects may already have occurred; transaction/proxy ordering also affects DB commits. Authorization must occur before mutating.

**Scenario 3.** Two issuers emit the same `sub=123`. A team uses `authentication.name == returnObject.ownerSub` to check access. What condition is missing?

**Hint:** You need the verified issuer, tenant mapping, and a trusted owner data source; furthermore, `name` might not equal `sub`.

**Scenario 4.** A test calls `new OrderQueryService(repository).getOrder(...)` and observes another user's record being returned. Should you conclude method security is broken?

**Hint:** The method was not invoked through a Spring proxy, so advice did not run. The test should obtain the bean from the context and verify the policy.

**Scenario 5.** An API receives an opaque token whose introspection returns a subject but no issuer in the JSON. May it take the issuer from query `?issuer=...` to match the owner?

**Hint:** No. The issuer/trust domain must come from the configured introspector/AS and trusted policy selection, never self-declared by the client.

## 17. Summary

- **`@PostAuthorize`** is Spring Security's post-check, evaluating an expression after a method returns and before handing the result to the caller through the method-security proxy; it can reference `returnObject`.
- Combine **`@PreAuthorize` for pre-execution scope/permissions** with **`@PostAuthorize` for ownership on the returned object** when the method is read-only and side-effect-free.
- **Do not use post-authorization as the sole protection for write methods**; side effects may have already happened and rollback cannot be assumed.
- For an OAuth 2.0 Resource Server, tokens must be verified for **signature or introspection, `iss`, `aud`, expiration, token type, and permissions** before claims become trusted principal/authorities.
- Use **verified issuer + subject + tenant** or internal user mappings to check per-record permissions, avoiding confusing `Authentication.getName()` with a global user ID.
- Database and service-layer business authorization remain essential; `@PostAuthorize` is a **defense-in-depth** layer, not a replacement for checks at the data-access boundary.
- Test the method-security proxy, denial cases, unchanged data, and real token validation; do not equate mock principals with verified JWTs.

**References:** Spring Security Reference — Method Security, Authorize HTTP Requests, OAuth2 Resource Server JWT and Opaque Token, Method Security Testing; Spring Framework Reference — AOP Proxies, Transaction Management; OAuth 2.0 (RFC 6749), Bearer Token Usage (RFC 6750), Token Introspection (RFC 7662), JWT (RFC 7519), JWT Access Token Profile (RFC 9068), OAuth 2.0 Security Best Current Practice (RFC 9700); OWASP API Security Top 10 — Broken Object Level Authorization.
