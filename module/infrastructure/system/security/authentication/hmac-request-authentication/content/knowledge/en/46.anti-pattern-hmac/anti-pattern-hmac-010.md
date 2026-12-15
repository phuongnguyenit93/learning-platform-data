# Conflating Authentication and Authorization: A Dangerous Anti-Pattern in HMAC HTTP Request Authentication

## 1. Why Is This an Anti-Pattern?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients sign HTTP requests using **HMAC with a shared secret**. The server verifies the signature over a **canonical request** including HTTP method, URI, and headers or body per contract; checks timestamp/nonce against replay, key rotation, and credential state. Only after these steps succeed does the system have grounds to establish the **authenticated client/principal**.

**Authentication** answers: "Is this request's HMAC proof valid, fresh, un-replayed, and created with a currently permitted credential; which principal owns that credential?"

**Authorization** answers: "Is this authenticated principal allowed to perform **this specific action** on **this specific resource**, within **this specific tenant/scope**, at **this moment**?"

**The anti-pattern of conflating authentication and authorization** occurs when code treats a valid HMAC signature as sufficient permission, builds `Authentication` using self-asserted permission claims from the client, embeds business logic inside the HMAC verifier, or returns misleading `401`/`403` statuses that mask authorization vulnerabilities.

For example, suppose a client holds a valid HMAC key scoped to **read orders for tenant A**:

```http
GET /api/tenants/tenant-b/orders/42 HTTP/1.1
X-Key-Id: partner-a-key-v3
X-Request-Timestamp: <valid-timestamp>
X-Request-Nonce: <new-nonce>
X-HMAC-Signature: <valid-signature-for-this-exact-request>
```

The signature can be completely **valid**: the client owns a real key and validly signed the tenant B path. Yet that **does not prove** the client has permission to read tenant B's orders. If the server allows it solely because `signatureValid == true`, the application suffers from **Broken Object Level Authorization (BOLA)/IDOR**.

The goal of this lesson is to identify, test, and fix this anti-pattern **without sacrificing** HMAC guarantees: consistent canonical bytes, safe signature comparison, atomic freshness/nonces, key rotation, gateway/proxy trust boundaries, and fail-closed error handling.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish HMAC proof-of-possession, identity/principal, credential policy, and resource access permissions.
2. Spot "valid HMAC ⇒ admin/allowed" code patterns and their subtle variants.
3. Design an authenticate-first, authorize-later pipeline operating on a verified subject.
4. Clearly define HTTP `401`, `403`, and `5xx`; never let one layer's error mask another layer.
5. Configure Spring Security MVC/WebFlux, method security, and resource-level authorization.
6. Prevent spoofing of tenants, scopes, roles, key IDs, and forwarded identities across gateways.
7. Write a test matrix covering valid HMAC **without permission**, multi-tenancy, rotation, and replay.
8. Observe audits/metrics without exposing shared secrets, signatures, or sensitive data.

## 2. Five Concepts That Must Be Distinguished in an HMAC Request

An HMAC request contains multiple pieces of data that resemble "identity," yet carry very different trust statuses.

| Concept | Example | Who supplies it? | What it proves |
| --- | --- | --- | --- |
| **Claimed key ID** | `X-Key-Id: partner-a-v3` | HTTP client, **untrusted** | Only a *proposed* lookup key |
| **Shared secret/key record** | Secret version v3, key state `ACTIVE` | Server-controlled credential registry/secret store | Material for MAC verification and lifecycle |
| **Signed request evidence** | MAC, timestamp, nonce, canonical method/URI/headers/body | Client creates; server verifies itself | Request carries proof of using a valid key within contract bounds |
| **Verified principal** | `clientId=partner-a`, `tenantId=tenant-a` | Server maps from key record **post-authentication** | Authenticated client/application identity |
| **Authorization decision** | `ALLOW orders:read tenant-a/order-42` | Policy engine/service from trusted info | Permission for specific action and target object |

**A valid HMAC signature does not mint new permissions.** A signature binds client-submitted data to a trusted secret; if the client signs `role=admin`, that only proves the client signed a request containing that string—**not that the server granted the admin role**.

Nor does an HMAC key automatically represent an end-user identity. An integration client may act on behalf of many users, yet **delegated acting-on-behalf** requires a separate delegation/token contract and verification; never infer end-user identity solely from a key ID.

### 2.1. Questions Requiring Separate Answers

- **Authentication:** Does the signature match the secret version, algorithm, and canonical request? Is the timestamp unexpired? Nonce unused? Key unrevoked?
- **Identity resolution:** Which client/tenant owns the verified key record? Is it disabled? Are there mapping policies?
- **Authorization:** Does the client hold `orders:read`? Which tenant owns this order? May this client read this order? Do quotas, states, or business policies block it?
- **Business execution:** Is the request valid per business rules? Does the order exist? Are transactions recorded with idempotency?

A later question cannot be skipped simply because an earlier question succeeded.

## 3. Correct Pipeline: Authenticate, Resolve Identity, Authorize, Then Execute Business Logic

```mermaid
flowchart TD
    A["Request from client/gateway"] --> B["Parse/validate headers, method,\nURI, body size per contract"]
    B --> C["Lookup key/version from\ntrusted credential registry"]
    C -->|Infra error| U["5xx / fail closed"]
    C -->|Invalid| X["401 / authn rejected"]
    C --> D["Build canonical bytes from\nactual request"]
    D --> E["Verify HMAC and\nkey lifecycle/policy"]
    E -->|Invalid| X
    E --> F["Timestamp + nonce\natomic reserve"]
    F -->|Expired/replay| X
    F -->|Nonce store error| U
    F --> G["Create verified principal\n(from trusted key record)"]
    G --> H["Authorization:\naction + resource + tenant"]
    H -->|Deny| Y["403 / authz denied"]
    H -->|Allow| I["Controller/service\nbusiness validation"]
    I --> J["HTTP business result"]
```

This sequence is **illustrative**. Certain syntactic/window timestamp validations can run early to save work, but must never skip MAC verification. Core rule: **no authenticated principal before sufficient proof**, and **no authorization decision based solely on a valid signature**.

Architecturally, separate responsibilities:

| Component | Primary responsibility | Must not do |
| --- | --- | --- |
| `HmacRequestParser` | Parse/validate headers, algorithm ID, size bounds, duplicates | Grant roles from client headers |
| `HmacRequestVerifier` | Construct canonical bytes, verify MAC and freshness/nonce | Decide individual order ownership |
| `CredentialRegistry` | Trusted key state/version, client identity, policy references | Trust client-asserted `X-Tenant-Id` |
| `AuthenticationProvider/Manager` | Return `Authentication` from verified evidence | Return admin authentication upon MAC match |
| `AuthorizationManager`/policy service | Check authorities, tenant, resource ownership | Recompute HMAC to "grant access" |
| Controller/service | Execute after checks pass, enforce business invariants | Use raw key ID instead of resource policy |
| Audit logger | Log authn/authz decisions separately | Dump secrets, MACs, canonical strings |

## 4. Anti-Pattern #1: "Valid Signature ⇒ Allow Any Operation"

This is the most obvious form, easily slipping in when an API initially exposes only a single route.

### 4.1. Flawed Code

```java
// WRONG: cryptographic verification success mistaken for full permission.
if (hmacVerifier.isValid(request)) {
    orderService.deleteOrder(request.getParameter("orderId"));
    response.setStatus(200);
} else {
    response.setStatus(401);
}
```

If the shared secret belongs to a read-only integration, the key holder can still call the delete route if they know how to sign the right method/path/body. Being able to sign a request **does not mean** being permitted to perform that action.

A variant:

```java
// WRONG: every client with a valid HMAC becomes admin.
new UsernamePasswordAuthenticationToken(
        clientId,
        null,
        List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));
```

Constructing an authenticated token with `ROLE_ADMIN` straight inside the HMAC filter causes every `hasRole("ADMIN")` policy to pass. That is a privilege-escalation flaw in identity mapping.

### 4.2. Proper Design

The verifier returns a minimal **verified identity** object; authorities come from server-side policy for that credential/client, never arbitrary HTTP inputs:

```java
public record VerifiedHmacClient(
        String clientId,
        String tenantId,
        String storedKeyId,
        long credentialRevision,
        Set<String> allowedAuthorityNames) {
}
```

In a straightforward architecture, once the verifier finishes **MAC + timestamp + nonce + key-state**, you can construct `Authentication`:

```java
VerifiedHmacClient verified = verifier.verify(request);

List<GrantedAuthority> authorities =
        trustedPolicy.lookupAuthorities(
                verified.clientId(),
                verified.credentialRevision()).stream()
                .map(SimpleGrantedAuthority::new)
                .toList();

Authentication authentication =
        UsernamePasswordAuthenticationToken.authenticated(
                verified, null, authorities);
```

This is an **illustrative snippet**; `verifier` and `trustedPolicy` are application-defined. The factory method `authenticated(...)` **does not verify HMAC itself**: calling it ahead of the verifier still leaves the app vulnerable. When policy lookup is unavailable, fail closed rather than granting broad default authorities.

Even when the token carries `orders:read`, you must still check **resource ownership** inside the specific `tenantId`.

## 5. Anti-Pattern #2: Reading Roles/Scopes/Tenants from Signed Headers or Bodies

A subtler mistake:

```http
POST /api/orders HTTP/1.1
X-Key-Id: partner-a-v3
X-Tenant-Id: tenant-b
X-Role: admin
X-Request-Timestamp: ...
X-Request-Nonce: ...
X-HMAC-Signature: <valid-signature-over-all-signed-fields>
```

Developers reason that because `X-Tenant-Id` and `X-Role` are **signed headers**, their values are "trusted." In reality, a client holding the shared secret can sign **any value** inside fields the contract lets them supply. HMAC prevents modification by outsiders without the secret; it **does not force clients to submit only values they are authorized for**.

### 5.1. Flawed Code

```java
// WRONG: client-controlled claims, even when signed, do not grant permissions.
if (hmacIsValid(request)) {
    String role = request.getHeader("X-Role");
    String tenant = request.getHeader("X-Tenant-Id");
    return createAuthentication(clientKeyId, role, tenant);
}
```

Similarly, reading `role=admin` from a signed JSON body and turning it into `GrantedAuthority("ROLE_ADMIN")` is wrong. Signed data remains a **client request**, never a policy server decision.

### 5.2. Correct Rules

- `tenantId` in URL/header/body is the **requested tenant**, not the verified tenant.
- `scopes` in an HMAC request are **requested operations**, not granted scopes.
- `keyId` is a **lookup hint** pre-verification, not an authenticated client.
- Principal/authorities come from the trusted credential record and policy.
- If a client requests a different tenant, evaluate cross-tenant permission **post-authentication** and deny when conditions are unmet.

Client-supplied claims may serve as **inputs to authorization**: "Client A wants to modify tenant B," while the decision still comes from server policy.

## 6. Anti-Pattern #3: Using Key ID as Identity Before HMAC Passes

Example:

```java
// WRONG: principal built from a self-asserted client string.
String keyId = request.getHeader("X-Key-Id");
SecurityContextHolder.getContext().setAuthentication(
        UsernamePasswordAuthenticationToken.authenticated(
                keyId, null, List.of(
                        new SimpleGrantedAuthority("orders:write"))));

// HMAC verified afterward, or a branch forgets to verify.
hmacVerifier.verify(request);
```

Because `X-Key-Id` is unproven, an attacker can send another client's ID and gain permissions if code consumes `Authentication` early, mishandles exceptions, or runs downstream work before the verifier.

**Requirement:** build the authenticated token **only after**:
1. Key ID is parsed/validated and matched to a trusted record.
2. Key version/algorithm/protocol are permitted by the server.
3. Canonical request is built by the server from actual method/path/query/headers/body per contract.
4. HMAC is verified.
5. Timestamp is valid and nonce is atomically reserved.
6. Key state is not revoked/expired and client identity is confirmed.

If the nonce store times out, never "temporarily" attach a principal and proceed; that is **authentication unavailable** and must fail closed.

### 6.1. Lookup Success Is Not Authentication Success

A request claiming an existing key ID with an invalid signature remains **unauthenticated**. In logs, distinguish `claimed_key_id_present` from `verified_client_tag`. Never bind a client-asserted key ID into `Authentication#getName()` before verification succeeds.

## 7. Anti-Pattern #4: Stuffing Resource Authorization into the HMAC Verifier

A team might try making the verifier return `true/false` for both signature and permission:

```java
// DESIGN FLAW: mixes MAC verification with business ownership.
boolean verifyHmacAndPermission(HttpServletRequest request) {
    if (!verifySignature(request)) return false;

    String orderId = parseOrderIdFromUri(request);
    return orderRepository.belongsToClient(
            orderId, request.getHeader("X-Key-Id"));
}
```

Problems:

- The verifier must understand route/resource schemas; every new API adds coupling.
- `false` fails to distinguish invalid signature (`401`) from missing permission (`403`).
- Permission queries use a raw key ID that may not match a verified identity.
- Complex policies like tenant membership, delegated access, and order states become hard to manage.
- Verifier caching or key rotation can accidentally cache resource permissions.
- On repository outages, code may map errors to bad credentials or silently skip checks.

### 7.1. Proper Layering

```text
HmacRequestVerifier.verify(request)
    -> VerifiedHmacClient

TrustedPrincipalMapper.map(verified)
    -> Authentication (authenticated, bounded authorities)

AuthorizationManager / application policy
    -> ALLOW or DENY(action, resource, tenant, context)

Business service
    -> data access / mutation with proper invariants
```

Example resource policy:

```java
public boolean canReadOrder(
        VerifiedHmacClient principal,
        String requestedTenantId,
        String orderId) {

    if (!principal.allowedAuthorityNames()
            .contains("orders:read")) {
        return false;
    }

    if (!principal.tenantId().equals(requestedTenantId)) {
        return delegatedTenantPolicy.isAllowed(
                principal.clientId(), requestedTenantId, "orders:read")
            && orderRepository.belongsToTenant(
                orderId, requestedTenantId);
    }

    return orderRepository.belongsToTenant(
            orderId, principal.tenantId());
}
```

This is **domain policy pseudocode**: implement delegated access, query scoping, ownership checks, and repository error handling accurately. Never treat `equals(tenantId)` as sufficient if entities follow other sharing/ownership rules. When the repository/policy engine is unreachable, **deny/fail closed**, never default to `true`.

### 7.2. Authorization Can Span Multiple Layers

Route-level authorization checks coarse authorities (`orders:read`), while service/repository layers enforce tenant/resource ownership. This is not "layer mixing"; it is **defense-in-depth multi-level authorization** with clean separation of concerns. Never move resource ownership into the signer or parser merely to reduce class counts.

## 8. Anti-Pattern #5: Conflating HTTP 401, 403, and 5xx

An endpoint returning `401` for every "security" failure misleads clients into thinking their secret is wrong even when HMAC authenticated cleanly, or when the system lost its nonce store.

| Scenario | Stage | Typical appropriate response | Why |
| --- | --- | --- | --- |
| Missing HMAC credentials | Authentication | `401` | Unauthenticated |
| Invalid signature or revoked key | Authentication | `401` | Invalid proof/credential |
| Timestamp out-of-window / nonce replay | Authentication/freshness | `401` per contract | Fresh request authentication incomplete |
| Duplicate/malformed auth headers | Input/authentication | `400` or `401` per contract | Malformed input grammar, should not `500` |
| Valid HMAC, missing `orders:read` | Authorization | `403` | Valid principal lacking permission |
| Valid HMAC, accessing another tenant's order | Resource authorization | `403` or `404` per resource-hiding policy | Not granted access to resource |
| Key/nonce store timeout | Authentication dependency | Appropriate `503`/`5xx` | **Unable to verify safely** |
| Policy engine outage | Authorization dependency | Appropriate `5xx` and **do not execute** | No trusted `ALLOW` decision |
| Both HMAC + authz valid yet invalid business body | Business validation | `400`/`422` per contract | Not an HMAC failure |
| Both HMAC + authz valid yet business DB fails | Business processing | Appropriate `5xx` | Do not convert to invalid signature |

### 8.1. Spring Security `ExceptionTranslationFilter` Does Not Replace the Verifier

In Servlet, `ExceptionTranslationFilter` handles `AuthenticationException` via `AuthenticationEntryPoint`; for `AccessDeniedException`, it may call the entry point if the request is anonymous/remember-me or invoke `AccessDeniedHandler` for authenticated principals.

Therefore, never assume mechanically that "every `AccessDeniedException` always returns 403." What matters is **the actual authentication state** and route policy.

Example explicitly configured error paths:

```java
http.exceptionHandling(errors -> errors
    .authenticationEntryPoint((request, response, ex) -> {
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setContentType("application/problem+json");
        response.getWriter().write(
            "{\"title\":\"Unauthorized\",\"status\":401}");
    })
    .accessDeniedHandler((request, response, ex) -> {
        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setContentType("application/problem+json");
        response.getWriter().write(
            "{\"title\":\"Forbidden\",\"status\":403}");
    }));
```

This is a static example illustrating semantics; production needs proper HTTP problem details, scheme-matched `WWW-Authenticate` if required by contract, encoding, and centralized response handling. Never expose `ex.getMessage()`, expected MACs, or key statuses in responses.

**An HMAC filter running before `ExceptionTranslationFilter` may have to invoke the entry point itself**, because the downstream filter has not yet entered the try/catch to intercept exceptions. Never assume exceptions thrown from custom filters automatically turn into `401`.

## 9. Spring Security MVC: Filter Authenticates Only, Route/Method Policies Authorize

In Spring MVC, you can combine `OncePerRequestFilter` with `SecurityFilterChain`. The key is preventing the HMAC verifier from checking order ownership or granting admin permissions.

### 9.1. Separated-Responsibility Filter Design

```java
public final class HmacAuthenticationFilter
        extends OncePerRequestFilter {

    private final HmacRequestVerifier verifier;
    private final VerifiedClientAuthorities authorities;
    private final AuthenticationEntryPoint entryPoint;

    public HmacAuthenticationFilter(
            HmacRequestVerifier verifier,
            VerifiedClientAuthorities authorities,
            AuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.authorities = authorities;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        final VerifiedHmacClient verified;
        final Authentication authentication;
        try {
            verified = verifier.verify(request);
            var granted = authorities.forVerifiedClient(verified);
            authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                    verified, null, granted);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return;
        }

        SecurityContext context =
                SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            // If verifier consumed the body, it must replay exact bytes
            // via a verifier-supplied wrapper down the filter chain.
            chain.doFilter(request, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

This is an **illustrative skeleton**: `HmacRequestVerifier`, `VerifiedClientAuthorities`, and `VerifiedHmacClient` are hypothetical application APIs. Real code must separate key/nonce store errors from `AuthenticationException`, add route matchers, wrap requests to replay bodies, and handle async dispatches appropriately.

Core points:

- Catch authentication errors **only around the verify/map-principal steps**, never wrapping `chain.doFilter(...)` so authorization/controller errors do not turn into `401`.
- Never build an authenticated token merely after parsing `X-Key-Id`.
- Derive authorities exclusively from trusted policy; if the policy store is unavailable, fail closed.
- In Servlet, `SecurityContextHolder` requires proper cleanup across dispatch/async lifecycles; in real projects, use Spring Security's context strategy and persistence mechanisms.
- Register `OncePerRequestFilter` strictly inside the intended chain, avoiding double registration as a global container filter.

### 9.2. `SecurityFilterChain` Expresses Coarse Policy Only

```java
@Bean
SecurityFilterChain hmacApi(
        HttpSecurity http,
        HmacAuthenticationFilter hmacFilter) throws Exception {

    return http
        .securityMatcher("/api/**")
        .csrf(csrf -> csrf.disable()) // Only for stateless APIs without cookie auth.
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(
                HttpMethod.GET, "/api/tenants/*/orders/**")
                .hasAuthority("orders:read")
            .requestMatchers(
                HttpMethod.POST, "/api/tenants/*/orders")
                .hasAuthority("orders:create")
            .anyRequest().denyAll())
        .addFilterBefore(
            hmacFilter, UsernamePasswordAuthenticationFilter.class)
        .build();
}
```

This snippet does not represent an entire application. If `/actuator/**` or public endpoints exist, configure separate security chains **with explicit matchers**, default deny, and proper filter ordering. Regexes/wildcards in `requestMatchers` must be tested against the exact matcher implementation/version.

**Important:** `hasAuthority("orders:read")` only confirms operation-type permission; it **does not prove** the client can read every `orderId` across all tenants. Method/service-layer policies are required.

### 9.3. Method-Level + Resource-Level Authorization

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfig {
}

@Service
public class OrderQueryService {

    private final OrderAccessPolicy orderAccess;
    private final OrderRepository repository;

    public OrderQueryService(
            OrderAccessPolicy orderAccess,
            OrderRepository repository) {
        this.orderAccess = orderAccess;
        this.repository = repository;
    }

    @PreAuthorize("@orderAccess.canRead(authentication,"
            + " #tenantId, #orderId)")
    public OrderDto getOrder(
            String tenantId, String orderId) {

        // Repository should still scope query by tenant to mitigate BOLA/races.
        return repository.findByTenantIdAndOrderId(
                tenantId, orderId).orElseThrow(NotFoundException::new);
    }
}
```

`OrderAccessPolicy` checks the verified principal, authority, and ownership from a trusted store; repository/DTO types are application code. `@PreAuthorize` takes effect only when method security is enabled and invocations pass **through the Spring proxy**; self-invocations inside the same bean can bypass the interceptor. Write integration tests covering the full controller → service path, not just private helpers.

If tenant/resource attributes can change between the authorization check and mutation, **time-of-check/time-of-use (TOCTOU)** risk arises. For sensitive operations, enforce tenant filtering inside the query/transaction/conditional update rather than merely "check first, then update an arbitrary ID."

## 10. Spring WebFlux: Authentication in the Reactive Chain, Authorization via Reactor Context

In WebFlux, authentication can use `AuthenticationWebFilter`, `ServerAuthenticationConverter`, and `ReactiveAuthenticationManager`. Authorization can use `SecurityWebFilterChain`, reactive method security, or asynchronous policy services.

### 10.1. Never Confuse Converter with Authenticator

`ServerAuthenticationConverter` is responsible for **reading the request and producing an unverified authentication candidate**. It must never turn `X-Key-Id` into `authenticated=true`.

```java
// PSEUDOCODE: creates unauthenticated candidate from request.
Mono<Authentication> convert(ServerWebExchange exchange) {
    HmacEvidence evidence = extractHeadersAndRequest(exchange);
    return Mono.just(
        new HmacAuthenticationCandidate(evidence)); // authenticated=false
}
```

`HmacAuthenticationCandidate` is a custom application class. The manager constructs canonical bytes, verifies MAC, timestamp/nonce, and key state, and returns the real authentication. Never call `UsernamePasswordAuthenticationToken.authenticated(...)` inside the converter.

### 10.2. Separate Authorization

Reactive policy example in a service:

```java
public Mono<OrderDto> readOrder(
        String tenantId,
        String orderId) {

    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .switchIfEmpty(Mono.error(
            new AccessDeniedException("Access denied")))
        .flatMap(authentication ->
            orderAccess.canReadReactive(
                authentication, tenantId, orderId))
        .flatMap(allowed -> {
            if (!allowed) {
                return Mono.error(
                    new AccessDeniedException("Access denied"));
            }
            return repository.findByTenantAndId(
                tenantId, orderId);
        });
}
```

This is an **illustrative logic sample**, not complete method security; `orderAccess` and `repository` are reactive application APIs. The policy returns **`Mono<Boolean>`** based on the trusted principal and resource. If the policy call errors, never use `onErrorReturn(true)`. Never manually `subscribe()` or `block()` on the Netty event loop.

In real apps, choose `@EnableReactiveMethodSecurity` with `@PreAuthorize`, or `ReactiveAuthorizationManager`. Whatever tool you choose, enforce **one trusted policy source** and write multi-tenant tests.

### 10.3. Context Propagation and Principal Creation Timing

`ReactiveSecurityContextHolder` uses Reactor Context; never rely on `ThreadLocal` or MDC as identity sources across schedulers. Checklist items:

- Authenticated principal is emitted only after HMAC + freshness/nonce pass.
- On `Mono` error/cancel/retry, never trigger business operations before the authz decision.
- When the request body is `Flux<DataBuffer>`, manage size limits, pooled buffer release, and exact-byte replay.
- Remote key/nonce/policy lookups never block the event loop; enforce bounded timeouts/concurrency.
- Never push sensitive data like secrets, supplied signatures, or canonical strings into Reactor Context or trace baggage.
- Never reuse mutable authentication objects across requests.

## 11. A Valid HMAC Signature Can Still Be an Unauthorized Request: BOLA/IDOR

Consider the API:

```text
GET /api/tenants/{tenantId}/orders/{orderId}
```

Client A authenticates as `tenant-a` with `orders:read` for tenant A. A request to:

```text
GET /api/tenants/tenant-b/orders/42
```

can still be validly signed using A's secret. If the server checks only `hasAuthority("orders:read")`, it can disclose tenant B's order.

### 11.1. Layered Defense

1. **Authentication:** verified client A with active key, valid MAC, fresh timestamp/nonce.
2. **Coarse authorization:** holds `orders:read`.
3. **Tenant authorization:** is the client allowed to access requested `tenant-b`? If not → deny.
4. **Object authorization:** does `order-42` actually belong to tenant B and is the client permitted to read it?
5. **Data access scope:** queries are bound by tenant/owner, never fetching arbitrary records by global ID alone.
6. **Response shaping:** return only attributes the principal is authorized to receive.

If policy deliberately hides resource existence, the API may return `404` instead of `403` at the resource layer. Still, internal tests must verify **authorization denied**—never treat a missing-route `404` as proof.

### 11.2. Data Access Scoping Matters More Than Standalone Boolean Checks

```sql
-- Example tenant-scoped query.
SELECT id, tenant_id, status
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
```

`:authorized_tenant_id` must come from a **verified policy decision**, never directly from the path. When a principal holds delegated cross-tenant access, the policy engine must explicitly compute the authorized scope prior to building the query.

For writes:

```sql
UPDATE orders
SET status = :new_status
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND status = :expected_old_status;
```

Verify affected row counts and business invariants inside the transaction. This reduces TOCTOU risks and "checked one object yet updated another" flaws.

## 12. Key Rotation and Authorization Policies Are Separate Lifecycles

HMAC key rotation can transition from key v3 to v4, keeping `v3` in `previous_allowed` during overlap. That **does not change the client's permissions**.

| Scenario | Authentication | Authorization |
| --- | --- | --- |
| Key v4 active, valid signature | Accepted | Still checks scopes/tenant/resource |
| Key v3 within valid overlap | Accepted per policy | **Does not** automatically grant higher permissions |
| Key v3 revoked past cutoff | Rejected | Not evaluated as authenticated principal |
| Key v4 active yet `orders:create` revoked | Accepted | `403` on create |
| Key leaked, attacker signs validly | May pass HMAC until revoked | Policy must still constrain permission scope |
| Credential registry unreachable | Fail closed/`5xx` | Never fall back to stale superuser policy |
| Policy store unreachable | HMAC may verify | Never execute operations lacking an `ALLOW` decision |

### 12.1. Never Permanently Bind Permissions to the Key Cache

If permission records are cached on key v3 for 30 minutes, and an admin revokes `orders:write` yet the verifier keeps granting old authorities until TTL expires, that is stale authorization. Separate:

- **Key material cache:** aligned with key lifecycle, revocation latency, and secret manager policy.
- **Identity mapping cache:** client/tenant identity from trusted registry.
- **Authorization policy cache:** separate versioning, invalidation, TTL, and consistency requirements.

If policy requires near-instant revocation, the permission cache must support appropriate invalidation/fencing. Never treat key rotation as the sole mechanism to revoke permissions; permissions are a distinct policy domain that can change without replacing the shared secret.

### 12.2. Never Treat Signed Scopes as Server-Issued Scopes

Some clients may send `X-Requested-Scope: orders:write` inside signed headers to describe intent. The server must intersect against **granted scopes** from the registry; signed fields are merely "requested" and can never elevate privileges.

## 13. Gateway/Proxy: Edge Authentication Does Not Replace Resource Authorization

A gateway may verify HMAC prior to rewriting URLs, or simply forward requests for the service to verify. Both architectures require explicit trust boundaries.

```mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Gateway
    participant S as Spring Service
    participant P as Authorization Policy
    participant D as Resource DB
    C->>G: Signed request: tenant-B / order-42
    G->>G: Route/sanitize headers
    G->>S: Signed request or trusted auth assertion
    S->>S: Verify HMAC / verify edge assertion
    S->>P: Can verified Client A read order-42?
    P->>D: Check tenant/resource ownership
    D-->>P: Belongs to tenant B
    P-->>S: DENY
    S-->>G: 403 (or policy-defined resource hiding)
    G-->>C: Denied
```

### 13.1. Verify-at-Service

The service builds the canonical request from method, URI, headers/body per contract. If the gateway rewrites a public path to an internal path:

```text
Client signs:       /public/v2/tenants/tenant-b/orders/42
Gateway upstream:   /internal/tenants/tenant-b/orders/42
```

The verifier must know **the exact target signed at the trust boundary**, never trying both public and internal paths until one matches. `Forwarded` carries info like `for`, `by`, `host`, `proto`, yet does not standardize original path/query; `X-Original-URI` or `X-Forwarded-Prefix` must be sanitized/overwritten by the gateway, with the service trusting only configured ingresses.

Once HMAC passes, the service must still enforce tenant/resource authorization.

### 13.2. Verify-at-Edge

If the edge is the sole HMAC verification point, the backend must receive a **protected identity assertion** (mTLS/network isolation, overwritten trusted headers, or signed internal assertions with proper audience/expiry). The service must prevent clients from calling the backend directly with:

```http
X-Verified-Client: admin
X-Verified-Tenant: tenant-b
X-Verified-Roles: ROLE_ADMIN
```

A header named "Verified" **does not make it trustworthy**. Even when the assertion is authenticated, the edge may only supply coarse identity/roles; the service still needs resource-level authorization per tenant/order.

### 13.3. Never Authorize Based on URL Before Resolving the Exact Route

A gateway may enforce coarse policies like "route requires HMAC," yet rarely knows order → tenant mappings. Allowing purely on prefix `/api/tenants/tenant-a/**` exposes route confusion via encoded paths, duplicate slashes, path traversal, or rewrites. Tests must guarantee **the final handled resource** falls within authorized scope.

## 14. Anti-Pattern #6: Misusing HMAC to Bypass Authorization or Vice Versa

Several less obvious anti-patterns:

### 14.1. Invalid Signature Yet Another Access Token Accepted

```java
// WRONG: HMAC fails -> falls back to weaker scheme.
try {
    return verifyHmac(request);
} catch (BadCredentialsException ex) {
    return verifyLegacyApiKey(request);
}
```

If a route is designated HMAC-only, this fallback creates a bypass around HMAC/anti-replay. Every route must define **allowed authentication schemes** explicitly. A request carrying a bad HMAC must never be "rescued" by a legacy key simply to lower `401` counts.

### 14.2. Authorization Denies Yet Code Requests Re-Authentication

```text
HMAC valid -> principal=client-A -> lacks orders:delete
Server returns 401 "invalid HMAC"
Client retries with new secret or another scheme
```

This violates semantics, triggers retries, and obscures policy causes. Authenticated principals lacking permissions normally receive `403`. When hiding resources via `404`, keep internal audits clearly showing an authz denial.

### 14.3. Authorization Timeout Treated as ALLOW

```java
// WRONG: operationally convenient yet fails open on permissions.
try {
    return policyService.isAllowed(principal, resource);
} catch (Exception ex) {
    return true;
}
```

If the policy engine cannot reach a decision, never execute the protected operation. Return an appropriate infrastructure error (e.g., `503`) rather than mapping every outage to `401` or defaulting to `ALLOW`.

### 14.4. "Admin Role" Derived from Key Version or Algorithm

`HMAC-SHA512` does not mean higher privileges than `HMAC-SHA256`. A newer key version does not imply admin privileges. Crypto strength, signing protocol version, and key lifecycle **are not permission sources**.

### 14.5. Authentication Passes and Controller Executes Before Policy

In asynchronous/reactive pipelines, side effects can fire early if developers manually `subscribe()` or invoke services without awaiting authorization. Tests must assert handler/repository invocations stay zero on policy denial, not merely inspect the final HTTP status.

## 15. Signed Data Can Carry Permission Requests, Not Permission Decisions

Sometimes applications must sign `tenant-id` or `resource-id` to prevent intermediaries from altering targets. That is **valid and necessary** for integrity. The mistake is jumping from "it was signed" to "it is authorized."

Example:

```text
Canonical request:
HMAC-REQ-V2
GET
/api/tenants/tenant-b/orders/42
x-requested-tenant:tenant-b
<BASE64_SHA256_OF_EMPTY_BODY>
1795834800
nonce-fresh-test
```

If client A validly signs this, HMAC can pass. Authorization must still ask: does client A belong to tenant B or hold delegation to read order 42?

A policy may treat signed `x-requested-tenant` as **tamper-protected input from the client**, yet must still validate it against server-issued entitlements. If policy disallows it, deny even when the signature matches.

### 15.1. Post-Signing Path Modification Is an Authentication Integrity Error

Suppose the client signs:

```text
GET /api/tenants/tenant-a/orders/42
```

and a gateway/attacker changes it to:

```text
GET /api/tenants/tenant-b/orders/42
```

while keeping the signature; the server must reject HMAC if the canonical path differs. That is a **signature mismatch/`401`**, not a `403` resource-level decision. To test `403` authorization properly, **re-sign the exact tenant B path** using client A's valid key with a fresh timestamp/nonce. Otherwise, a `403` test could pass falsely or fail on signature mismatch.

### 15.2. Query and Body Work the Same Way

Changing `quantity=1` to `quantity=100` after signing is a message integrity failure when the field is signed. Yet sending `quantity=100` and signing **validly from the start** still requires business/policy limit checks. HMAC does not provide business authorization automatically.

## 16. Audit and Metrics: Preserving the Authn/Authz Boundary in Telemetry

If audits log only `security_failed`, operators cannot tell whether to inspect MACs, nonces, key stores, or IAM policies.

Illustrative event sequence:

```text
request_id=req-1001, hmac.authentication.accepted,
    verified_client_tag=c-7, route=orders_read
request_id=req-1001, authorization.denied,
    reason=tenant_mismatch, route=orders_read
request_id=req-1001, http_status=403
```

Another request:

```text
request_id=req-1002, hmac.authentication.rejected,
    reason=signature_mismatch, route=orders_read
request_id=req-1002, http_status=401
```

And an outage:

```text
request_id=req-1003, hmac.authentication.unavailable,
    dependency=nonce_store, route=orders_read
request_id=req-1003, http_status=503
```

**Never emit** `hmac.authentication.accepted` solely because MAC bytes matched if the nonce was a replay or the key was revoked. Accepted must signify the entire HMAC authentication policy succeeded.

### 16.1. Safe Structured Logs

```json
{
  "event_type": "authorization.denied",
  "request_id": "req-1001",
  "route_template": "/api/tenants/{tenantId}/orders/{orderId}",
  "verified_client_tag": "client-tag-07",
  "action": "orders:read",
  "reason_code": "tenant_mismatch",
  "http_status": 403
}
```

`verified_client_tag` must come from the **verified credential** and be pseudonymized per policy. Never log raw shared secrets, supplied/expected signatures, full canonical requests, nonces, or URLs/bodies holding PII.

Never put an **unverified raw key ID** into `authenticated_client` on failure logs. Before a principal exists, log `key_id_present=true` or outcome classes rather than attributing a key owner.

### 16.2. Bounded Metrics

| Suggested meter | Bounded outcomes/tags | Purpose |
| --- | --- | --- |
| `hmac.authentication.outcomes` | `accepted`/`rejected`/`unavailable` | Diagnose MAC/freshness/store |
| `hmac.authentication.rejected` | `signature_mismatch`/`replay`/`timestamp` | Classify authn failures |
| `api.authorization.outcomes` | `allowed`/`denied`/`unavailable` | Monitor permissions |
| `api.authorization.denied` | `missing_authority`/`tenant_mismatch`/`resource_policy` | Investigate BOLA and policies |
| `http.server.requests` | route template, status | Cross-reference HTTP results |
| `credential.lifecycle.events` | `rotated`/`revoked`/`expired` | Track key changes |

Meter names in this table are **suggested custom meters**, not Spring Boot defaults. Never use key IDs, raw tenant IDs, nonces, signatures, order IDs, or raw URIs/queries as metric labels. For sensitive records, manage sampling/retention/log access per audit policy.

### 16.3. Production Indicators of the Anti-Pattern

- Many `200`s on sensitive routes with zero corresponding `authorization.allowed` events.
- `401` spikes immediately after IAM changes while HMAC verifier metrics remain normal.
- Clients holding read-only keys getting accepted on `orders:delete`.
- Cross-tenant order reads following path/query or gateway config changes.
- Authorities unexpectedly shifting after key rotation despite unchanged policies.
- Services continuing to process requests during authorization store outages.

These are **investigative signals**, not automatic proof of an exploit. Follow up with correlation, code/config review, resource-level tests, and log completeness checks.

## 17. Test Matrix to Detect Conflation of Authentication and Authorization

Testing only "valid HMAC → 200" and "invalid HMAC → 401" **is insufficient**. You must include **valid HMAC without permission**.

| Case | HMAC + nonce/key state | Permission/policy | Expected result |
| --- | --- | --- | --- |
| Read tenant A order by client A | Valid, fresh nonce | Has `orders:read`, right tenant | Succeeds per endpoint |
| Read tenant B order by client A | **Valid for exact path B**, fresh nonce | No tenant B permission | `403` or `404` per hiding policy, no data |
| Delete order by read-only client | Valid, fresh nonce | Lacks `orders:delete` | `403` |
| Create order by writer client | Valid | Has `orders:create`, right tenant | `201` if business valid |
| Bad signature, highly privileged client | **Invalid** | Regardless of permissions | `401`, never authorized as verified |
| Path altered post-signing | **Invalid** | Never reaches authz | `401` |
| Body altered post-signing | **Invalid** | Never reaches authz | `401` |
| Expired timestamp | Fails freshness | Regardless of permissions | Rejected per authn policy |
| Nonce replay | Fails atomic replay check | Regardless of permissions | Rejected; zero side effects |
| Revoked key with valid MAC bytes | Ineligible | Regardless of permissions | `401` |
| Previous key allowed in rotation | Valid within overlap | Follows current policy | Allow/deny independently |
| Key v4 active, scope revoked | Valid | No longer holds `orders:write` | `403` |
| Policy store outage | Valid | Cannot decide | Appropriate `5xx`, fail closed |
| Nonce store outage | Cannot verify safely | Never evaluates `ALLOW` | Appropriate `5xx`, fail closed |
| Self-asserted `X-Role: admin` header | Valid even if header is signed | Server policy grants no admin | `403` on admin operation |
| Another client's `X-Key-Id`, bad signature | Invalid | Claimed identity unused | `401`, no forged principal |
| Direct backend with spoofed `X-Verified-Client` | No trusted edge proof | Insufficient trust | Reject |
| Two-node same nonce | At most one authenticated request | Only accepted request checks authz | No double execution |
| Gateway rewrites public path per contract | Valid | Permissions still checked at service | Per policy |
| User-supplied encoded tenant/path | Valid under one canonical target | Resource policy checks actual target | No BOLA/traversal |

**Mandatory control:** To prove authorization denial, tests must construct a **valid HMAC signature over the exact forbidden target**, never reusing a signature from an old path. Use a fresh nonce for every case except the replay case so duplicate-nonce `401`s never mask the behavior under test.

## 18. MockMvc Integration Tests: Verifying 401 Differs from 403

With Spring Boot 3 and Spring Security 6, use `@SpringBootTest` + `@AutoConfigureMockMvc` to run the real HMAC filter. Use dedicated test credentials, an independent signer, an atomic fake/staging nonce store, and seeded tenant resources.

### 18.1. Valid HMAC Yet Insufficient Permissions

```java
@SpringBootTest
@AutoConfigureMockMvc
class HmacAuthnAuthzMvcIT {

    @Autowired MockMvc mvc;
    @Autowired HmacTestSigner signer;

    @Test
    void validHmacWithoutDeleteAuthorityReturns403()
            throws Exception {

        SignedFixtureRequest signed = signer.sign(
                "DELETE",
                "/api/tenants/tenant-a/orders/42",
                new byte[0],
                freshTimestamp(),
                freshNonce(),
                "read-only-client-key");

        mvc.perform(delete("/api/tenants/tenant-a/orders/42")
                .header("X-Key-Id", signed.keyId())
                .header("X-Request-Timestamp", signed.timestamp())
                .header("X-Request-Nonce", signed.nonce())
                .header("X-HMAC-Signature", signed.signature()))
            .andExpect(status().isForbidden());
    }
}
```

`HmacTestSigner`, `SignedFixtureRequest`, `freshTimestamp()`, and `freshNonce()` are project-provided test fixtures; header names, signed headers, body hash, and timestamp format must follow the real contract. The read-only credential must be **active and validly signing the DELETE request**, not blocked due to key/nonce.

Add a Mockito spy or test audit sink to verify:
- `hmac.authentication.accepted` appears for the request.
- `authorization.denied` indicates `missing_authority`.
- `orderService.delete(...)` is never invoked.
- Neither `signature_mismatch` nor `replay_detected` appears.

### 18.2. Invalid Signature Must Stop Before Authorization

```java
@Test
void badSignatureReturns401WithoutEnteringBusiness() throws Exception {
    SignedFixtureRequest signed = signer.sign(
            "DELETE", "/api/tenants/tenant-a/orders/42",
            new byte[0], freshTimestamp(), freshNonce(),
            "read-only-client-key");

    mvc.perform(delete("/api/tenants/tenant-a/orders/42")
            .header("X-Key-Id", signed.keyId())
            .header("X-Request-Timestamp", signed.timestamp())
            .header("X-Request-Nonce", signed.nonce())
            .header("X-HMAC-Signature", "invalid-signature"))
       .andExpect(status().isUnauthorized());

    verifyNoInteractions(orderMutationService);
}
```

This is an illustrative pattern; in real tests, `orderMutationService` is a test spy whose interaction history is reset between cases. Asserting `401` is insufficient if the request missed the security chain or failed at a different gateway; confirm the verifier actually executed.

### 18.3. Cross-Tenant Test with Valid HMAC

```java
@Test
void signedRequestForOtherTenantStillHasNoAccess()
        throws Exception {

    String forbiddenTarget =
        "/api/tenants/tenant-b/orders/99";

    // Sign the EXACT tenant-b path, do not sign tenant-a and mutate.
    SignedFixtureRequest signed = signer.sign(
        "GET", forbiddenTarget, new byte[0],
        freshTimestamp(), freshNonce(), "tenant-a-client-key");

    mvc.perform(get(forbiddenTarget)
        .header("X-Key-Id", signed.keyId())
        .header("X-Request-Timestamp", signed.timestamp())
        .header("X-Request-Nonce", signed.nonce())
        .header("X-HMAC-Signature", signed.signature()))
      .andExpect(status().isForbidden());
}
```

If the API intentionally returns `404` when resource visibility is denied, update the expected status per policy and assert **internal authorization denied**; never treat a missing-route `404` as complete coverage. Seed real tenant B/order 99 in the test database alongside a positive control proving the route/resource exists.

## 19. WebFlux and Testing That Side Effects Are Not Subscribed on Deny

WebFlux example using `WebTestClient` through `SecurityWebFilterChain`:

```java
@Test
void validHmacButWrongScopeReturns403() {
    SignedFixtureRequest signed =
            signer.signForWriterRestrictedToTenantA(
                "POST",
                "/api/tenants/tenant-b/orders",
                jsonBytes,
                freshTimestamp(),
                freshNonce());

    webTestClient.post()
        .uri("/api/tenants/tenant-b/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .headers(headers -> addSignedHeaders(headers, signed))
        .bodyValue(jsonBytes)
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(orderWriteGateway);
}
```

`signForWriterRestrictedToTenantA`, `addSignedHeaders`, and `orderWriteGateway` are test fixtures. Tests must prove HMAC validity over **exact body bytes**; `bodyValue(jsonBytes)` and the signed body must match the transport's serialization/encoding.

In reactive chains, checking only the response is insufficient if a downstream `Mono` triggers side effects eagerly at assembly time or via a manual `subscribe()`. Using a service spy, verify reactive publishers never execute DB writes when authorization denies. Never use blocking drivers on the Netty event loop for convenience when evaluating policies.

### 19.1. Testing When the Policy Dependency Fails

Simulate a policy store timeout:
- HMAC still verifies with a valid test credential.
- Service **never returns `200`** and never skips tenant checks.
- Returns an outage-appropriate error (typically `5xx`) and audits `authorization.unavailable`.
- Never marks the principal "authorized" merely because the checker threw an exception.
- After recovery, a fresh request with a fresh nonce is processed; never reuse the nonce of an uncertain-outcome request as an unconditional retry.

## 20. Review Checklist and Anti-Pattern Refactoring Plan

When reviewing an existing HMAC module, walk through these questions:

### 20.1. Source of Authority

- Is `ROLE_ADMIN` or `orders:write` hard-coded in the filter when the signature passes?
- Are signed `X-Role`, `X-Tenant-Id`, `X-Scope`, or JSON fields treated **as granted permissions**?
- Is claimed `X-Key-Id` mapped into a principal before verification?
- Does key rotation or HMAC algorithm upgrade accidentally elevate privileges?
- Are granted authorities cached without invalidation when scopes are revoked?

### 20.2. Pipeline Boundaries

- Does the HMAC verifier call controllers/repositories to decide ownership?
- Does resource authorization run **before a verified principal exists**?
- When HMAC fails or a nonce replays, can any branch still run downstream?
- When authorization denies, can any side effect occur before the decision?
- Does any filter/exception handler turn `403` into `401`, causing SDKs to retry credentials?
- Are key/nonce/policy store outages converted to allow or 401 instead of failing closed?

### 20.3. Spring Security Configuration

- How many `SecurityFilterChain`/`SecurityWebFilterChain` beans exist, and what is their precedence?
- Is the custom HMAC filter accidentally registered twice as a global Servlet filter?
- Are there overly broad `permitAll` matchers or legacy scheme fallbacks?
- Is method security enabled and genuinely invoked through Spring proxies?
- Do GET/POST/DELETE routes all have appropriate policies?
- Are tenant/object-level policies enforced inside services/repositories?
- In WebFlux, are there any `block()`, manual `subscribe()`, or context leaks?

### 20.4. Canonical and Security Invariants

- Do method, URI/path/query, and signed headers/body match the client/gateway/server contract?
- Does HMAC comparison use byte comparison, algorithm allowlists, and proper key state?
- Do timestamp/nonce prevent multi-instance replay via atomic operations?
- Are revoked/expired keys rejected even when MACs match?
- Does the gateway sanitize identity/forwarded headers and block bypasses?
- Have you tested a **valid signature for a forbidden target** to prove authorization?
- Do logs/metrics separate authentication accepted, authorization denied, and dependency unavailable?

### 20.5. Verified Refactoring Plan

A remediation plan should:

1. Define an HMAC verifier returning `VerifiedHmacClient` only after all authentication conditions pass.
2. Remove hard-coded admin/scopes and all client-asserted authorities.
3. Build trusted identity mappings from the key registry.
4. Configure coarse route permissions in `SecurityFilterChain`/`SecurityWebFilterChain`.
5. Enforce tenant/resource ownership in the policy service and data access layer.
6. Standardize `401`/`403`/`5xx` with fail-closed handling.
7. Add integration tests covering **valid HMAC + denied resource** with zero side effects.
8. Test proxy/public targets, key rotation, nonce replay, and legacy fallbacks.
9. Monitor post-rollout authn/authz events, authorization denial rates, and accidental `200`s.
10. Run regression tests across multiple clients/tenants and policy-cache invalidations.

Never "fix" this anti-pattern by calling `hmacVerifier.verify(...)` a second time inside the authorization policy. Doing so can trigger nonce replay on the same request or waste compute while leaving permissions broken.

## 21. Hands-on Exercise: Valid HMAC Must Not Delete Another Tenant's Order

### 21.1. Problem Statement

Build a Spring Boot API protected by HMAC-SHA256 with a signing contract comprising:

```text
HMAC-REQ-V2
METHOD
CANONICAL_PATH_AND_QUERY
content-type:VALUE_OR_EMPTY
BASE64(SHA256(EXACT_REQUEST_BODY_BYTES))
TIMESTAMP
NONCE
```

Clients hold credential key IDs/versions resolved from a registry; the server uses shared secrets, key rotation, a timestamp window, and an atomic Redis nonce store. The API runs behind a gateway rewriting public `/v2/tenants/...` to internal `/api/tenants/...`. Resources belong to tenants, and permissions are `orders:read`, `orders:create`, and `orders:delete`.

Test data:

| Authenticated client | Belongs to tenant | Authorities | Allowed examples |
| --- | --- | --- | --- |
| `client-reader-A` | `tenant-a` | `orders:read` | GET tenant A orders |
| `client-writer-A` | `tenant-a` | `orders:read`, `orders:create` | GET/POST in tenant A |
| `client-admin-B` | `tenant-b` | `orders:read`, `orders:delete` | GET/DELETE in tenant B |
| `unknown-key` | None | None | Unauthenticated |

### 21.2. Implementation Requirements

1. **Build independent signer:** HMAC over canonical method, URI/path/query, headers, raw body, timestamp, and nonce; golden vectors with test secrets.
2. **Build registry:** key version/status, trusted client ID, tenant mapping, and authority policy references; never store permissions in raw HTTP input.
3. **Isolate verifier:** return verified client after MAC, timestamp, atomic nonce, and key state; never call order repositories inside the verifier.
4. **Create `Authentication`:** principal from verified record; authorities from current policy.
5. **Implement authorization:** route-level scopes and object-level tenant/order ownership; tenant-scoped repository queries.
6. **Test 401:** bad signature, missing credentials, expired timestamp, replay, revoked key; controller never runs.
7. **Test 403:** `client-reader-A` validly signs `DELETE tenant-a/order-42` yet lacks permission; `client-reader-A` validly signs `GET tenant-b/order-99` yet lacks tenant permission.
8. **Test positive:** `client-reader-A` reads tenant A order; `client-admin-B` deletes tenant B order; fresh nonce per request.
9. **Test signed tampering:** sign tenant A, alter path to tenant B post-signing → signature mismatch (`401`), distinct from authorization denial.
10. **Test outages:** nonce store and policy store unavailable → fail closed, zero side effects.
11. **Test rotation:** old key allowed during overlap and revoked key rejected; rotating keys never alters permissions.
12. **Test gateway:** URI rewrite preserves HMAC contract; clients cannot spoof `X-Verified-Client`/`X-Original-URI` to access another tenant.
13. **Observability:** audits emit independent `authn.accepted`/`authz.denied`; metrics omit raw key IDs, nonces, signatures, and order IDs.
14. **Review caching:** when an authority is revoked, a client with a valid HMAC cannot continue operating on policy-expired cached grants.

### 21.3. Self-Check Questions

- If HMAC signs `X-Role: admin`, why must the server not use that header to grant `ROLE_ADMIN`?
- When client A validly signs a request to read order B, is the error authentication or authorization?
- Why doesn't path-tampering testing replace cross-tenant testing with a valid HMAC?
- Why can returning `401` to an authenticated principal lacking permissions make clients auto-retry or downgrade?
- If key v4 is active yet the client loses `orders:delete`, does rotating keys solve the authorization requirement?
- If the nonce store times out, may we construct the principal first and return permissions from a stale cache?
- Does an edge gateway verifying HMAC eliminate the need for resource-level authorization in the service?
- Why is asserting HTTP `403` insufficient if the controller already wrote to the DB beforehand?
- When `policyService.isAllowed(...)` throws an exception, should the system fail open or fail closed?
- Why must `SecurityContextHolder`/Reactor Context never receive identity from an unverified raw key ID?

### 21.4. Completion Criteria

An implementation successfully eliminates the anti-pattern when it simultaneously demonstrates:

- **Authentication** verifies only credential/key state, canonical HMAC, and timestamp/nonce; never assigns client-asserted permissions.
- **Authorization** relies on the verified principal and current policy, distinguishing action-type authorities from per-tenant/resource permissions.
- Valid HMAC lacking permissions is denied prior to any business side effect, typically `403` or `404` per resource-hiding policy.
- Signature mismatches, replays, and expired/revoked keys create no authenticated principal and return `401`; dependency outages fail closed with appropriate `5xx`.
- Key rotation, algorithm upgrades, and signed metadata never grant permissions.
- Gateway/proxy trust boundaries and public/internal canonical URIs are verified with exact raw-byte tests.
- No fallbacks to legacy auth, and no trusting Internet-supplied identity/role headers.
- Audits/logs/metrics separate authn and authz, containing no shared secrets, signatures, raw nonces, or sensitive data.
- Integration tests cover **valid HMAC + forbidden action/resource**, cross-tenant access, retry/replay, multi-instance execution, and policy-cache invalidation.

**Conclusion:** HMAC proves the right **to use a credential to sign a specific HTTP request** within freshness and key-policy limits; it **does not** prove the client is permitted to perform every action on every resource. Conflating authentication with authorization turns valid cryptographic proof into unauthorized access. Separating the boundaries of authentication–identity resolution–authorization–business execution, enforcing tenant/resource checks via trusted policies, and writing negative tests with **valid signatures yet invalid permissions** protects systems against privilege escalation, BOLA, and operational confusion.
