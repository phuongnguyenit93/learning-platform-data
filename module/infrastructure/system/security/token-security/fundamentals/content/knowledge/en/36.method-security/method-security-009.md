# Deny by default in method security

**Deny by default** is a design principle in which an operation is allowed only when the system finds an explicit granting policy and verifies all required conditions. If no matching rule exists, identity is unauthenticated, permissions are missing, required verification data is absent, or the policy decision component fails, the result must be denial.

In Java applications, method security applies this principle at the business method boundary. An API may be protected at the HTTP layer, yet the same service can also be called from another controller, a message listener, a background job, or an internal component. Protecting the method enforces permission checks right where the critical action executes, regardless of where the call originated.

This topic connects directly to the security token lifecycle. Access tokens provide verified identity and granted permissions; method security uses that verified information to decide whether the caller may perform a specific action. A valid token does not imply the token holder is permitted to invoke every method.

## 1. Why is deny by default necessary?

Authentication answers the question **who is the caller**. Authorization answers the question **what is the caller permitted to do**. These two steps are related but do not replace each other.

For example, an access token with a valid signature, unexpired lifetime, and trusted issuer may identify the caller as `user-42`. That does not prove `user-42` may view all orders, change payment states, or access data belonging to another tenant. Those decisions require authorization policies aligned with the action and resource.

If a system allows by default, a new method can accidentally become an unprotected access path. This commonly happens when:

- A developer adds a business method and forgets to declare permissions.
- A new controller invokes a service that previously had only been called from a path with permission checks.
- A method is used by both HTTP requests and a message consumer while only the HTTP layer has protection rules.
- A permission or claim is absent from the token, yet handler code treats the missing value as a default grant.
- An authorization check service fails and the application continues processing as if permission had been granted.

With deny by default, cases without an explicit policy do not automatically open access. Developers must intentionally specify which actions are allowed and which conditions must be satisfied.

## 2. Authorization decision model at the method boundary

An authorization decision typically combines the following elements:

| Element | Question to answer | Example |
| --- | --- | --- |
| Principal | Who is calling? | `user-42`, a service account, or a logged-in user |
| Action | What does the caller want to do? | `orders.read`, `orders.update`, `payments.refund` |
| Resource | Which data does the action target? | Order `order-91` |
| Authority | Which permissions does the token or identity hold? | `SCOPE_orders.read`, `ROLE_SUPPORT` |
| Context | Are additional conditions satisfied? | Matching tenant, is owner, order is in an eligible state |
| Default | How to handle insufficient evidence? | Deny |

General processing flow:

```mermaid
flowchart TD
    A[Request or internal call] --> B[Authenticate identity]
    B -->|Invalid| D[Deny]
    B -->|Valid| C[Verify token and create Authentication]
    C --> E[Method security intercepts method call]
    E --> F{Explicit allowing policy exists?}
    F -->|Yes, all conditions true| G[Execute method]
    F -->|No, missing permission or error| D
```

At the web layer, unauthenticated requests typically receive `401 Unauthorized`. Authenticated callers lacking sufficient permissions typically receive `403 Forbidden`. At the method security layer, the framework may throw an authorization exception; the application's security exception handling translates that exception into the appropriate response if the call came over HTTP.

The core point is that decisions must **fail closed**: without proof of authorization, do not execute the action. Never turn a missing claim, an indeterminate check result, or a policy-service connection error into a grant.

## 3. Method security in Spring Security

Spring Security supports protecting method calls with annotations such as `@PreAuthorize` and `@PostAuthorize`. `@EnableMethodSecurity` enables method security; pre/post authorization is enabled by default.

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

`@PreAuthorize` evaluates an expression before the method body runs. It is typically the right choice for reading, updating, deleting, or executing business operations that affect data.

The following example sets a class-level deny policy as the default. Every method permitted to be called must declare a specific `@PreAuthorize` policy:

```java
@Service
@PreAuthorize("denyAll()")
public class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public Order getOrder(UUID orderId) {
        return orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
    }

    @PreAuthorize("@orderAuthorization.canUpdate(authentication, #orderId)")
    public Order updateOrder(UUID orderId, UpdateOrderCommand command) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.update(command);
        return orderRepository.save(order);
    }

    // No method-specific grant policy, so it inherits the class-level denyAll().
    public void rebuildInternalProjection() {
        // Internal task must be explicitly authorized before opening to callers.
    }
}
```

In this example, methods with their own `@PreAuthorize` are evaluated using their own expression. Methods without a method-specific policy remain subject to the class-level `denyAll()` rule. This structure ensures adding a new method does not implicitly create new access paths.

`hasAuthority('SCOPE_orders.read')` checks for an exact authority name. With an OAuth 2.0 resource server, Spring Security typically maps scopes to authorities prefixed with `SCOPE_`, so scope `orders.read` is checked as `SCOPE_orders.read`. If the application maps claims manually or uses a different convention, the expression must match the actual authority in `Authentication`.

`#orderId` references a method parameter. For Spring to resolve parameter names, configure appropriate compilation settings and parameter metadata, or use a parameter-naming annotation supported by Spring Security. Do not write expressions relying on a parameter name that cannot be resolved at runtime.

### 3.1. Class-level and method-level rules

Class-level rules are useful for establishing a default across an entire service. Method-level rules describe the exact permitted action. Each opened method should use the narrowest condition that satisfies business requirements.

Principles when organizing annotations:

- Place a default `denyAll()` on services containing sensitive operations.
- Add `@PreAuthorize` to each method that genuinely needs to be invoked.
- Avoid overly broad expressions such as letting every logged-in user perform every action.
- Never rely on method names, URLs, or the UI in place of an authorization policy.
- When modifying or writing data, check permissions before performing side effects.

Spring method security works via a proxy/interceptor mechanism. Calls must pass through the security proxy so the interceptor can evaluate permissions. Therefore, internal calls from one method to another on the same object (`this.someMethod()`) can bypass the proxy and fail to trigger checks as expected. Organize protected methods into beans with clear call boundaries, or structure call flows to pass through the proxy.

## 4. Distinguishing roles, scopes, and resource permissions

Roles, scopes, and resource access permissions address different questions. Do not use a broad role to replace all authorization conditions.

| Permission type | Purpose | Example |
| --- | --- | --- |
| Role | Functional group or user responsibility | `ROLE_SUPPORT`, `ROLE_ADMIN` |
| OAuth scope | Scope granted to a client for calling a resource server | `orders.read`, `orders.write` |
| Resource permission | Checks whether the caller can operate on a specific object | Order owner, matching tenant, assigned case handler |

A support agent may hold `ROLE_SUPPORT`, yet that does not inherently allow them to read all customer data. An access token with `orders.read` scope may permit invoking the order-reading capability, yet you must still verify the order belongs to a tenant or scope the principal is permitted to access.

Resource check logic can be placed in a dedicated bean:

```java
@Component("orderAuthorization")
public class OrderAuthorization {

    private final OrderRepository orderRepository;

    public OrderAuthorization(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    public boolean canUpdate(Authentication authentication, UUID orderId) {
        if (authentication == null
            || !authentication.isAuthenticated()
            || authentication instanceof AnonymousAuthenticationToken) {
            return false;
        }

        return orderRepository.findById(orderId)
            .filter(order -> order.getTenantId().equals(currentTenant(authentication)))
            .filter(order -> order.getOwnerId().equals(authentication.getName())
                || hasSupportAuthority(authentication))
            .isPresent();
    }

    private String currentTenant(Authentication authentication) {
        // Obtain tenant from the application's verified, controlled context.
        // Do not take an arbitrary tenant from the request body to decide permissions.
        return TenantContext.requireTenantId();
    }

    private boolean hasSupportAuthority(Authentication authentication) {
        return authentication.getAuthorities().stream()
            .anyMatch(authority -> authority.getAuthority().equals("ROLE_SUPPORT"));
    }
}
```

This illustrates separating policy from the service. In a real system, standardize the tenant source, principal representation, and support access rules. If the resource is missing, tenant cannot be determined, or ownership cannot be proved, the method must return `false` to deny access.

Do not rely solely on `@PostAuthorize` to protect operations with side effects. `@PostAuthorize` runs after the method executes; if the method body already wrote data or dispatched commands to external systems, denying afterward cannot automatically undo those effects. Use `@PreAuthorize` for checks that must complete before the action. `@PostAuthorize` can be useful for inspecting return values, not as a substitute for pre-mutation checks.

## 5. Connecting method security to access tokens

Method security does not verify JWT signatures or call introspection endpoints itself. It relies on the `Authentication` produced by the application's authentication layer. Thus, authorization decision quality depends on properly verifying and mapping tokens beforehand.

### 5.1. JWT access tokens

For JWTs, the resource server must verify the signature per trusted configuration and check required properties, typically including:

- `iss` (issuer): the token was issued by a trusted authorization server.
- `aud` (audience): the token was issued for the resource server or API handling the request.
- `exp` and `nbf`: the token is within its validity window.
- Signing algorithm: accept only algorithms matching trusted configuration; never let token-supplied headers dictate weak or out-of-policy algorithms.
- Claims used to map authorities: consume only after the token passes verification steps.

After verification, the resource server maps scopes or permission claims into authorities in `Authentication`. Method security inspects these authorities and can combine them with resource attributes retrieved from the data layer.

A valid JWT only proves the token satisfies configured authentication checks. It does not prove the caller has permission on every object. For instance, `SCOPE_orders.read` may allow calling the order-reading capability, while `OrderAuthorization` must still check the `orderId`'s tenant and ownership.

### 5.2. Opaque access tokens

Opaque tokens do not contain self-describing claims that a resource server can verify offline like JWTs. Resource servers typically verify them via an introspection endpoint or equivalent centralized verification mechanism. The verification result supplies token status and metadata such as subject, scope, audience, or expiration per the authorization server's contract.

Once trusted `Authentication` and authorities are constructed, method security usage remains the same. Differences lie in token verification and revocation status updates, not in method-level authorization principles.

### 5.3. Access tokens and refresh tokens

Access tokens are sent to resource servers to access APIs within granted scopes. Refresh tokens are sent to authorization servers to request new access tokens under token-issuance flows. Refresh tokens should not be accepted as access tokens at business APIs.

Method security must operate on the identity and authorities of a verified access token. Never treat the presence of a refresh token, an arbitrary token string, or client-supplied data as proof of authorization.

### 5.4. Token revocation and permission lifetime

With self-contained JWT access tokens, revocation at the authorization server does not necessarily cause all resource servers to stop accepting issued tokens immediately. Tokens may remain valid until expiration if the system lacks additional state checks. Opaque token introspection can reflect revocation status subject to introspection timing and caching policy.

Method security decides whether a call is allowed based on the current `Authentication`; it does not automatically invalidate a still-valid JWT. For business requirements needing rapid revocation, design appropriate mechanisms such as short-lived access tokens, introspection, `jti` denylists, permission versioning, or centralized state checks. The chosen mechanism must balance latency, availability, and maximum acceptable revocation delay.

## 6. Combining protection at the HTTP and method layers

The two protection layers address distinct boundaries:

- HTTP authorization controls requests entering the application by endpoint, HTTP method, or route group.
- Method security controls invocation of business methods, even when the caller does not arrive via an HTTP endpoint.

You can configure deny by default at the HTTP layer using `anyRequest().denyAll()` after explicitly declaring permitted routes:

```java
@Bean
SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/actuator/health").permitAll()
            .requestMatchers("/api/orders/**").authenticated()
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(resourceServer -> resourceServer.jwt(Customizer.withDefaults()))
        .build();
}
```

In this example, the health endpoint is public, order routes require an authenticated identity, and undeclared routes are denied. Fine-grained operation and resource permissions are then enforced inside the service via method security.

Do not assume that requiring authentication on a route makes all downstream operations permitted. For example, `GET /api/orders/{id}` and `DELETE /api/orders/{id}` may require different scopes; reading an order may also require tenant or ownership checks. Those conditions belong to the business method's policy.

## 7. Fail-closed error handling

A deny-by-default system must maintain denial behavior even in abnormal cases:

1. **Missing `Authentication`:** deny. Never synthesize a default privileged principal.
2. **Missing required authority:** deny. Never substitute an admin role or broad scope when an authority is absent.
3. **Missing resource or ownership relationship:** deny per policy. Avoid returning data before checks complete.
4. **Undetermined tenant:** deny. Never infer a tenant from untrusted data.
5. **Authorization service unavailable:** deny or return an appropriate operational error; never skip the check.
6. **Exception during policy evaluation:** never catch exceptions and default to returning `true`.

For background tasks or message consumers without an interactive user, use a least-privilege service identity or technical principal. Do not disable method security simply because the caller is not an HTTP request. If a job is permitted to perform an administrative operation, represent that permission with an auditable machine identity and dedicated authority.

Security logs should record the principal, action, appropriate resource details, allow/deny outcome, and correlation ID. Never log access tokens, refresh tokens, secrets, or full `Authorization` headers. Logs should also avoid disclosing sensitive data or confirming resource existence to unauthorized callers.

## 8. Common implementation mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Assuming `@EnableMethodSecurity` automatically denies all unannotated methods | Methods without policies may not be checked by method interceptors | Set class-level `denyAll()` fallback or equivalent default; test new methods |
| Protecting only the controller | Services can be invoked by message listeners, schedulers, or other beans | Protect services containing business actions |
| Checking only role or scope | Users with functional permissions can access cross-tenant or unowned data | Add per-resource permission checks |
| Trusting claims before verifying tokens | Attackers can forge identities or authorities | Verify signature, issuer, audience, expiration, and algorithm policy before mapping claims |
| Using `@PostAuthorize` as the sole check for writes | Side effects may occur before denial is decided | Use pre-action checks with `@PreAuthorize` or equivalent domain checks |
| Calling a protected method via `this` in the same bean | Calls can bypass the proxy/interceptor | Structure beans and call flows to go through the security proxy |
| Allowing access when the authorization service fails | Infrastructure failures become authorization bypasses | Fail closed and observe errors for operations |
| Calling business APIs with a refresh token | Violates the purpose and boundary of the two token types | Accept only access tokens at resource servers; use refresh tokens solely with authorization servers under permitted flows |

## 9. Testing deny by default

Tests must verify both permitted cases and denied cases. A test confirming only that a valid user can call a method is not enough to prove a policy is safe.

For a service with a `denyAll()` default, include these test groups:

- Unauthenticated caller invokes protected method: denied.
- Authenticated caller lacks required scope: denied.
- Caller with matching scope and valid tenant/owner: allowed.
- Caller with matching scope but wrong tenant or non-owner: denied.
- New method or method without a dedicated annotation: denied by fallback.
- Authorization check service throws an error or data is indeterminate: never turns into allow.
- Calls pass through the proper security proxy; specifically test internal call paths at risk of self-invocation.
- Message listeners or background tasks use a service identity with explicitly granted least privilege.

Illustrative example with Spring Security Test:

```java
@Test
@WithMockUser(authorities = "SCOPE_orders.read")
void getOrder_allowsCallerWithReadScope() {
    assertThat(orderService.getOrder(existingOrderId)).isNotNull();
}

@Test
@WithMockUser(authorities = "SCOPE_profile.read")
void getOrder_deniesCallerWithoutReadScope() {
    assertThatThrownBy(() -> orderService.getOrder(existingOrderId))
        .isInstanceOf(AccessDeniedException.class);
}

@Test
@WithMockUser(authorities = "SCOPE_orders.read")
void unannotatedMethodIsDeniedByClassFallback() {
    assertThatThrownBy(orderService::rebuildInternalProjection)
        .isInstanceOf(AccessDeniedException.class);
}
```

This is a structural example; real tests must obtain the service from the Spring context so the method-security proxy is applied. If instantiating manually with `new OrderService(...)`, tests may bypass the proxy and fail to verify interceptor behavior. When testing expressions using beans or data lookups, configure matching fixtures and mocks to verify policy outcomes.

Beyond unit tests, include resource server integration tests confirming tokens with invalid signatures, wrong issuers, wrong audiences, expired lifetimes, or missing scopes cannot invoke the corresponding operations. These tests validate the entire path from token authentication to method-level decisions.

## 10. Design checklist

Before putting a service handling sensitive data or actions into production, confirm:

- The service has a deny-by-default policy for methods without explicit authorization.
- Each opened method has specific authorization conditions and an accountable business owner.
- Tokens are verified before claims are mapped into authorities.
- Scopes restrict the API/action appropriately; roles do not replace tenant or resource permission checks.
- Access tokens and refresh tokens are used strictly for their intended purposes.
- HTTP calls, messages, schedulers, and internal calls all pass through appropriate inspection boundaries.
- Identity verification or permission-check errors never result in an allow state.
- Tests cover missing permissions, wrong tenants, unannotated methods, and policy-service failures.
- Logs suffice for investigating decisions without exposing tokens or secrets.

Deny by default makes granting permission a deliberate act: a method executes only when identity is authenticated, appropriate permissions are present, and resource conditions are proven. When combining proper access token verification with method security at service boundaries, an application maintains consistent policies across diverse callers and reduces the risk of a new method inadvertently widening access.
