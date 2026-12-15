# GrantedAuthority in Spring Security: Client Permissions After HMAC Authentication

## 1. Context and Objectives

In an API integration between systems, the client sends an HTTP request accompanied by an HMAC signature computed from a shared secret and an agreed **canonical request**. The canonical request may include the HTTP method, URI, selected headers, body hash, timestamp, and nonce. The server verifies the signature and anti-replay mechanism to determine whether the request comes from a client possessing a valid key.

**Successful authentication does not mean the client is permitted to perform every operation.** For example, the client `partner-reporting` may be allowed to read orders, but not to create or cancel orders. Spring Security represents granted permissions with the `GrantedAuthority` interface, and then uses them to make authorization decisions at the HTTP or method layer.

This lesson belongs to the **Spring Security** chapter and focuses on the question: **What is `GrantedAuthority`, where are permissions obtained from, how are they attached to the `Authentication` object, and how are they used to protect an HMAC-authenticated API?**

After this lesson, the learner will be able to:

- Distinguish between authenticated identity (`principal`), authentication result (`Authentication`), permissions (`GrantedAuthority`), and access decisions.
- Use `SimpleGrantedAuthority`, `hasAuthority`, `hasRole`, and `@PreAuthorize` with the proper semantics.
- Design permission mapping from trusted server-side configuration for HMAC clients, including across multiple tenants or key rotations.
- Test cases for invalid signatures, replay, missing permissions, and cross-tenant access.

## 2. Where Does `GrantedAuthority` Sit in the Security Flow?

Spring Security defines the interface:

```java
public interface GrantedAuthority extends java.io.Serializable {
    String getAuthority();
}
```

A `GrantedAuthority` object represents **a permission or role granted by the system** to an identity. The common implementation is `SimpleGrantedAuthority`, which holds a permission string such as `ORDER_READ` or `ROLE_INTEGRATION`.

Different components have distinct responsibilities:

| Component | Question Answered | Example in an HMAC API |
| --- | --- | --- |
| HMAC verifier | Does the request have a valid signature, remain within the validity window, and avoid replay? | Verifies signature, timestamp, nonce, and canonical request |
| `Principal` | Who is calling the API? | `clientId=partner-reporting`, `tenantId=tenant-a` |
| `Authentication` | Which identity has been authenticated and what permissions does it currently hold? | `isAuthenticated() == true`, list of authorities |
| `GrantedAuthority` | What capabilities has the client been granted? | `ORDER_READ`, `REPORT_EXPORT` |
| Authorization rule | Does the requested operation satisfy the permissions and resource constraints? | `GET /integrations/orders/42` requires `ORDER_READ` |

An authenticated `Authentication` typically provides:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

Object principal = authentication.getPrincipal();
boolean authenticated = authentication.isAuthenticated();
Collection<? extends GrantedAuthority> permissions =
        authentication.getAuthorities();
```

Here, `getAuthorities()` returns **the set of permissions that the framework uses to check access**, not cryptographic proof that the request was signed properly. HMAC proof must be verified **before** creating a trusted `Authentication`.

```mermaid
flowchart TD
    A["HTTP request + key ID + HMAC signature"] --> B{"Valid signature and canonical request?"}
    B -- "No" --> X["401 Unauthorized"]
    B -- "Yes" --> C{"Valid timestamp / nonce?"}
    C -- "No" --> X
    C -- "Yes" --> D["Identify client from server-side registry"]
    D --> E["Look up client permissions / tenant policy"]
    E --> F["Create Authentication with GrantedAuthority"]
    F --> G{"Sufficient permissions and valid resource scope?"}
    G -- "No" --> Y["403 Forbidden or 404 per resource policy"]
    G -- "Yes" --> H["Controller / business service"]
```

> **Trust boundary:** Only place authorities into `SecurityContext` after authenticating the request and fetching the permission policy from a server-controlled source. Self-declared client headers such as `X-Role: ADMIN` or `X-Permissions: ORDER_WRITE` do not automatically become permissions, even when the request has a valid signature.

## 3. Specific Permissions vs. Roles: `hasAuthority` vs. `hasRole`

Spring Security does not assign special business meaning to the string inside `SimpleGrantedAuthority`. The application must agree on naming conventions and how permissions are matched.

```java
GrantedAuthority readOrder =
        new SimpleGrantedAuthority("ORDER_READ");
GrantedAuthority integrationRole =
        new SimpleGrantedAuthority("ROLE_INTEGRATION");

System.out.println(readOrder.getAuthority()); // ORDER_READ
```

| Rule Declaration | Matching Authority Required | Meaning |
| --- | --- | --- |
| `hasAuthority("ORDER_READ")` | `ORDER_READ` | Direct permission string match |
| `hasAuthority("ROLE_INTEGRATION")` | `ROLE_INTEGRATION` | Still a direct string match |
| `hasRole("INTEGRATION")` | `ROLE_INTEGRATION` | With the default `ROLE_` prefix configuration |
| `hasAnyAuthority("ORDER_READ", "REPORT_EXPORT")` | Has at least one of the two strings | **OR** condition |
| `hasAnyRole("INTEGRATION", "ADMIN")` | `ROLE_INTEGRATION` or `ROLE_ADMIN` | **OR** condition, using the default role prefix |

**Common mistake:** Creating `new SimpleGrantedAuthority("ADMIN")` while writing `hasRole("ADMIN")`. With the default role prefix, this rule looks for `ROLE_ADMIN` and fails to match. Similarly, `hasAuthority("ORDER_READ")` cannot be replaced interchangeably with `hasRole("ORDER_READ")`.

For service-to-service HMAC APIs, fine-grained permissions such as `ORDER_READ`, `ORDER_CREATE`, and `ORDER_CANCEL` are usually easier to align with the principle of least privilege than a broad role such as `ROLE_ADMIN`. Roles remain useful when grouping multiple permissions, but role-to-permission mappings must be explicitly defined in server policy.

## 4. Example: Granting Authorities to an HMAC Client from a Server Registry

Suppose an order management service allows two partners to call its API:

| Client Identified After HMAC | Allowed Tenant | Permissions from Server Configuration |
| --- | --- | --- |
| `partner-reporting` | `tenant-a` | `ORDER_READ`, `REPORT_EXPORT` |
| `partner-fulfillment` | `tenant-b` | `ORDER_READ`, `ORDER_WRITE` |

When client `partner-reporting` validly signs a `POST /integrations/orders` request, it must still be rejected because it lacks `ORDER_WRITE`. HMAC verifies **who sent the request and the integrity of the signed data**; `GrantedAuthority` serves the question **what the sender is allowed to do**.

A minimal data model:

```java
// Created only by the verifier after signature and anti-replay checks succeed.
public record VerifiedHmacClient(String clientId, String tenantId) {}

// Identity placed into SecurityContext.
public record HmacPrincipal(String clientId, String tenantId) {}

// Permission record loaded from a server-managed data store or configuration.
public record ClientAccess(
        String clientId,
        String tenantId,
        Set<String> permissions
) {}

public interface ClientAccessRepository {
    Optional<ClientAccess> findActive(String clientId, String tenantId);
}
```

The factory below takes a **verified** identity, checks whether the client is still active and granted permissions in the corresponding tenant, and converts those permissions into `GrantedAuthority` objects:

```java
public final class HmacAuthenticationFactory {
    private final ClientAccessRepository repository;

    public HmacAuthenticationFactory(ClientAccessRepository repository) {
        this.repository = repository;
    }

    public Authentication fromVerified(VerifiedHmacClient verified) {
        ClientAccess access = repository
                .findActive(verified.clientId(), verified.tenantId())
                .orElseThrow(() ->
                        new BadCredentialsException("HMAC client khong hop le"));

        List<GrantedAuthority> authorities = access.permissions()
                .stream()
                .map(permission ->
                        (GrantedAuthority) new SimpleGrantedAuthority(permission))
                .toList();

        HmacPrincipal principal =
                new HmacPrincipal(access.clientId(), access.tenantId());

        return UsernamePasswordAuthenticationToken.authenticated(
                principal, null, authorities);
    }
}
```

This snippet assumes the necessary Java and Spring Security imports have been added. `UsernamePasswordAuthenticationToken.authenticated(...)` is a way to use a built-in token to illustrate attaching the principal and authorities; larger systems may define a dedicated `Authentication` implementation for HMAC.

Mandatory conditions for this factory to be safe:

1. `VerifiedHmacClient` is issued only after the verifier has matched the signature using the right secret, validated the canonical request, enforced the timestamp skew limit, and blocked any previously used nonce.
2. `clientId` must be bound to a valid key ID/secret; `tenantId` is taken from signed data or from the registry and **must** be cross-checked against the server-managed record.
3. `ClientAccessRepository` returns the actual permissions of an active client. Do not take `permissions` directly from headers, query parameters, JSON body fields, or claims not controlled by the server.
4. Do not grant high-level default permissions if the client, tenant, or policy cannot be found. Invalid cases must fail closed (`fail closed`).

If a client uses multiple keys during a key rotation period, each key must still map to its exact identity and policy. Key revocation must block authentication immediately according to the designed revocation mechanism; permission changes must also invalidate stale policy caches within the required timeframe.

## 5. Placing `Authentication` into `SecurityContext` in the Filter Flow

After HMAC verification succeeds and the factory is called, the filter can set a dedicated `SecurityContext` for the request:

```java
VerifiedHmacClient verified = hmacVerifier.verify(request);
Authentication authentication = authenticationFactory.fromVerified(verified);

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);

filterChain.doFilter(request, response);
```

This is the core of the filter, not a complete filter class. Here, `hmacVerifier.verify(request)` is an application-implemented component following the signing contract; it must raise an authentication failure if the signature, timestamp, nonce, or payload fails validation. In particular, a body read for signature verification must remain readable by the controller (for example, by using a caching/replayable body request wrapper). Exact rules for normalizing URIs, queries, headers, and bodies across proxies/gateways must be specified so that client and server sign the same byte sequence.

A complete filter must catch `AuthenticationException` thrown during the **authentication phase**, clear the context, and return `401` or invoke an `AuthenticationEntryPoint`; it must never let a failed request continue as an authenticated client. After handling the request, the context must be cleared according to Spring Security's filter lifecycle to avoid affecting other requests on the same thread.

Never call `setAuthenticated(true)` on a token constructed from unverified data and treat it as a successful authentication. Only a trusted authentication component may construct an authenticated `Authentication` object.

## 6. Enforcing Authorities at the HTTP Layer

Example with Spring Security using `SecurityFilterChain` and `authorizeHttpRequests` (Spring Security 6.x style):

```java
@Bean
SecurityFilterChain integrationSecurity(
        HttpSecurity http,
        HmacAuthenticationFilter hmacFilter
) throws Exception {
    return http
            .securityMatcher("/integrations/**")
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers(HttpMethod.GET, "/integrations/orders/**")
                        .hasAuthority("ORDER_READ")
                    .requestMatchers(HttpMethod.POST, "/integrations/orders/**")
                        .hasAuthority("ORDER_WRITE")
                    .anyRequest().denyAll())
            .addFilterBefore(
                    hmacFilter, UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

Here `HmacAuthenticationFilter` is an application-implemented filter that runs the verifier, factory, and sets `Authentication` into `SecurityContext`. The filter must be registered once in the security chain; if using Spring Boot and the filter is also a servlet `Filter` bean, prevent it from being auto-registered a second time at the servlet container level. The example above applies only to requests under `/integrations/**`; remaining endpoints need appropriate security chain configuration.

Because this is a machine-to-machine API example that does not rely on browser session cookies, this chain uses `STATELESS` and disables CSRF **within the scope of this chain**. Do not apply that configuration mechanically to web applications using cookie sessions.

Expected outcomes:

- `GET /integrations/orders/42` with a valid signature and `ORDER_READ`: passes HTTP-level authorization checks.
- `POST /integrations/orders` with a valid signature but only `ORDER_READ`: `403 Forbidden`.
- Request with an invalid signature, out-of-window timestamp, or used nonce: `401 Unauthorized` from the authentication step.
- Path/method not granted in the chain: rejected due to `anyRequest().denyAll()`.

**Status code distinction:** `401` indicates the lack of valid authentication; `403` indicates the caller is authenticated but blocked by authorization policy. Resource lookup endpoints may intentionally return `404` to avoid disclosing the existence of another tenant's resources, provided the rule is consistent.

## 7. Method-Level Authorization and Tenant Constraints

Authorities typically only describe the **operation type**. For multi-tenant systems, having `ORDER_READ` alone is still not enough to read another tenant's orders. Method security can be combined with ownership checks in the service layer:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}

@Service
public class OrderService {
    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @PreAuthorize("hasAuthority('ORDER_READ')")
    public OrderDto getOrder(String orderId) {
        HmacPrincipal caller = (HmacPrincipal) SecurityContextHolder
                .getContext().getAuthentication().getPrincipal();

        Order order = orderRepository.findByIdAndTenantId(
                        orderId, caller.tenantId())
                .orElseThrow(OrderNotFoundException::new);

        return OrderDto.from(order);
    }
}
```

The types `OrderRepository`, `OrderDto`, and `OrderNotFoundException` are illustrative application types. The key point is that the query uses the tenant from the **server-verified principal**, not a tenant taken from an arbitrary client-supplied query parameter. Ownership checks should be placed at the service/repository layer for every entry point into business logic, even when the controller already has rules.

If `ORDER_READ` is only granted for a specific subset of resources, object-level checks or a custom `AuthorizationManager` / permission evaluator can be added depending on the design. `GrantedAuthority` is an input to authorization policy; it does not automatically enforce row-level data, tenant, time, or object state constraints.

## 8. Mistakes That Easily Create Vulnerabilities

| Mistake | Why It Is a Problem | Remediation |
| --- | --- | --- |
| Granting `ROLE_ADMIN` whenever a signature is valid | Equates authentication with full access rights | Look up permissions from trusted policy and apply least privilege |
| Using `hasRole("ORDER_READ")` with authority `ORDER_READ` | `hasRole` applies the `ROLE_` prefix by default | Use `hasAuthority("ORDER_READ")` |
| Reading `X-Authorities` from the request into the token | Clients can escalate their own privileges | Ignore client-claimed permissions or treat them only as requested scope narrowing with validation |
| Using a path/header tenant as the sole authorization source | Clients can access another tenant's resources | Bind the tenant to the verified identity and filter data by that tenant |
| Not blocking replay because "the signature is valid" | Old requests still carry valid signatures | Validate timestamp, nonce, and record nonces against reuse |
| Caching authorities indefinitely after client revocation or policy change | Old permissions remain effective | Design TTL/invalidation and policy version controls |
| Secrets or signatures appearing in logs | Increases risk of leaking authentication material | Redact sensitive data; log client ID and safe error codes |
| Proxy altering URI/headers/body before the verifier builds the canonical request | Both sides sign different data or unsigned regions appear | Define canonicalization in the contract; test the path through the gateway |
| Checking permissions only in the controller, skipping shared services | Other call paths may bypass checks | Protect sensitive business operations at the service layer |

In particular, **permissions cannot fix a broken HMAC contract**: if the method, URI, query, body, or critical headers are excluded from the signing scope, an attacker can alter unprotected parts depending on the threat model. Both request integrity and authorization checks must be solved.

## 9. Hands-On Exercise: Two Clients, Three Operations

Build an `/integrations/orders` API with three permissions: `ORDER_READ`, `ORDER_WRITE`, and `ORDER_CANCEL`. Server-side configuration:

- `partner-reporting` belongs to `tenant-a` and has only `ORDER_READ`.
- `partner-fulfillment` belongs to `tenant-b` and has `ORDER_READ` and `ORDER_WRITE`.
- No client is granted `ORDER_CANCEL`.

Implementation requirements:

1. Create policy data and map `Set<String>` to `List<GrantedAuthority>` using `SimpleGrantedAuthority`.
2. After the HMAC verifier validates the signature, canonical request, timestamp, and nonce, create an `Authentication` with the principal and authorities taken from policy.
3. Enforce `hasAuthority` for `GET`, `POST`, and `DELETE`; for cancellation, require `ORDER_CANCEL`.
4. Ensure the repository only reads/writes orders belonging to the principal's tenant.
5. Execute the test cases below, asserting both the HTTP status and whether business logic was invoked.

| Scenario | Expected Outcome |
| --- | --- |
| `partner-reporting` validly signs a `GET` for `tenant-a` | Allowed, if the order exists |
| `partner-reporting` validly signs a `POST` | `403`, no order created |
| `partner-fulfillment` validly signs a `POST` for `tenant-b` | Allowed, if the payload is valid |
| Any client validly signs a `DELETE` | `403` due to missing `ORDER_CANCEL` |
| Request with invalid HMAC | `401`, no valid authentication attached |
| Resending the same request with an already-used nonce | `401`, business logic not executed a second time |
| Client in `tenant-a` requests an order belonging to `tenant-b` | Denied or returns `404` per policy |
| Valid signature with extra `X-Role: ADMIN` header | Permissions still follow server policy |
| Revoking client/key or removing `ORDER_WRITE` from policy | Subsequent requests cannot use revoked permissions per the policy update mechanism |
| Request passes through a gateway that normalizes path/query/headers | Client and server agree on the canonical request or reject in a controlled way |

When debugging, you may log non-secret fields such as `clientId`, verified `tenantId`, endpoint, decision code, and missing authority name. Do not log shared secrets, raw `Authorization` headers, full signatures, sensitive bodies, or nonce details that could aid replay.

## 10. Self-Check Questions

**1. Why can a request with a valid HMAC still receive `403`?** Because authentication only proves identity/integrity under the signing contract. The request still needs the appropriate authority and must satisfy resource constraints.

**2. Is `GrantedAuthority` a role?** Not necessarily. It represents an authority; roles are commonly encoded by the `ROLE_*` string convention, while business permissions may be `ORDER_READ` or `REPORT_EXPORT`.

**3. Does `getAuthorities()` verify the HMAC signature itself?** No. It only returns the set of permissions inside the `Authentication` object. Signature verification and anti-replay are separate steps.

**4. Why shouldn't permissions be taken from a signed JSON request?** HMAC proves the request was sent by a holder of the secret and the signed data was not altered, but it does not prove that party has authority to **grant itself permissions**. Permission policy remains managed by the server.

**5. Does key rotation necessarily change authorities?** No. Keys are authentication credentials; authorities are bound to the client and active policy. If each key has its own scope, the registry must represent and enforce that scope explicitly.

**6. Does having `ORDER_READ` allow reading every order?** No. That permission authorizes the read operation type; tenant boundaries, ownership, and resource state must still be checked.

## 11. Key Takeaways

`GrantedAuthority` is how Spring Security carries **granted permissions** inside `Authentication` so that rules like `hasAuthority`, `hasRole`, and `@PreAuthorize` can make access decisions. In an HMAC request authentication design, the correct flow is: **verify signature and anti-replay → identify trusted client → look up server-side policy → build `Authentication` containing authorities → check permissions and resource scope**. This separation prevents a misused shared secret or a narrowly scoped client from automatically gaining access to every API.
