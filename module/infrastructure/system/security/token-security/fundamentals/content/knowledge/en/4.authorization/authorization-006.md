# Deny by Default When No Policy Matches

In **authorization**, a request may access a resource only when the system finds an **explicit allow rule** matching the subject, action, resource, and context. If no applicable policy exists, the safe outcome must be **deny** (*deny by default*, also called *default deny* or *fail secure*). One must never infer that "no deny rule found" means "allowed".

This is a core principle of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: understanding token trust models and lifecycles, distinguishing JWTs, opaque tokens, access tokens, and refresh tokens in OAuth 2.0/OIDC; validating issuer, audience, claims, and scope; and protecting access even when a valid token has already been issued. This lesson belongs to the **Authorization** section and focuses on behavior when a policy is missing, unmatched, erroneous, or not yet deployed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why successful authentication or possessing a valid access token **does not create access permissions by itself**.
2. Distinguish policy evaluation outcomes: **Permit**, **Deny**, **NotApplicable**, and **Indeterminate**.
3. Design a decision flow: only **Permit** when a matching policy exists and all conditions hold; otherwise deny or handle errors safely per policy.
4. Apply default deny at the API gateway, resource server, method/service layer, and data queries.
5. Write Spring Security configurations and resource-level controls to prevent endpoints from "slipping through" due to missing rules.
6. Build regression tests, observability, and rollout processes for new policies without inadvertently opening access.

## 2. What Problem Does Default Deny Solve?

Suppose an API has three endpoints:

| Endpoint | Intended Policy | Without Default Deny |
| --- | --- | --- |
| `GET /api/orders/{id}` | Only the order owner with scope `orders:read` may read | Could pass because only "signed in" was checked |
| `POST /api/orders/{id}/cancel` | Order owner or authorized staff, depending on order status | Could be open to all users with a token |
| `GET /api/internal/reports` | Only explicitly granted internal roles | Newly deployed endpoint might not have a policy attached yet |

Risk arises when a developer adds a route, renames a method, merges routers, changes a reverse proxy, or accidentally drops an authorization annotation. If the system allows access whenever "no deny rule is found", a configuration slip becomes a vulnerability. Default deny ensures such cases **stay blocked until someone explicitly declares permissions**.

Compare two mindsets side by side:

- **Allow by default**: check whether a reason to deny exists; if none is found, allow.
- **Deny by default**: check whether a basis to allow exists; if none is found, deny.

This principle is also called **complete mediation** when the system genuinely enforces permission checks on every resource access path. Default deny at a gateway alone is insufficient if services can be called directly or data can be accessed via another path.

### 2.1. Authentication Differs From Authorization

**Authentication** answers "who is the subject or which client do they belong to?". **Authorization** answers "is that subject allowed to perform this action on this resource, in this context?".

A JWT access token may:

- Be validly signed with a trusted issuer's key.
- Have valid `iss`, `aud`, `exp`, and scope `orders:read`.
- Still **not be permitted** to view order `order-900` if the order belongs to another user or tenant.
- Be denied if the endpoint has no policy yet or the policy does not declare permission for that action.

Similarly, an opaque token returning `active: true` from introspection only proves the token is active according to the issuer. The API still must decide authorization based on scopes and application policies.

**No matching policy = no basis to grant permission.** This conclusion holds independently of whether the user signed in successfully.

## 3. Decision Model: Who Asks, Who Decides, Who Blocks?

A clear authorization architecture can be separated into:

- **PEP — Policy Enforcement Point**: where requests are blocked or allowed, such as middleware, filter, API handler, service, or data access layer.
- **PDP — Policy Decision Point**: where policies are evaluated and an access decision is returned.
- **PAP — Policy Administration Point**: where policies are authored, reviewed, published, and versioned.
- **PIP — Policy Information Point**: source supplying attributes for the decision, such as order owner, tenant, contract state, or user attributes.

This is a conceptual model; smaller applications may place PEP and PDP inside the same service, provided the principle of **blocking before returning data or causing side effects** is upheld.

```mermaid
flowchart TD
    C[Client sends access token] --> PEP[PEP: API / service]
    PEP --> V[Validate token and context]
    V -->|Invalid| D[Deny access]
    V -->|Valid| PDP[PDP: evaluate policy]
    PAP[PAP: versioned policy store] --> PDP
    PIP[PIP: user / tenant / resource data] --> PDP
    PDP -->|Valid Permit| R[Execute operation]
    PDP -->|Deny, NotApplicable, Indeterminate| D
```

### 3.1. Four Outcomes to Distinguish

| PDP Outcome | Meaning | What Must the PEP Do? |
| --- | --- | --- |
| **Permit** | Policy applies, explicitly allows, and all conditions pass | Allow after completing all checks and associated obligations |
| **Deny** | An applicable policy evaluated and decided not to allow | Block |
| **NotApplicable** | No policy/rule applies to this request | **Block by default** |
| **Indeterminate** | Cannot conclude due to error, missing attribute, timeout, or broken config | **Block and log error**; never turn errors into Permit |

Example: an employee requests `POST /api/payments/approve`. Policies exist only for `GET /api/payments`. The outcome for the POST operation is **NotApplicable**; read permission cannot be stretched as a reason to grant approval permission.

Another scenario: a policy requires checking `resource.tenantId`, but the tenant lookup service times out. The outcome is **Indeterminate**; never skip the condition and allow access.

### 3.2. Ordering and Policy-Combining Strategies

When multiple policies may apply, the system must declare a **combining algorithm**. For example:

- **Deny-overrides**: an applicable deny rule overrides allow rules; useful for account lockouts or special data restrictions.
- **Permit-overrides**: an allow rule can override deny rules; use only when genuinely intended by the security contract, never by accident.
- **First-applicable**: the first matching rule determines the outcome; rule ordering must be carefully controlled.

Default deny handles the case of **no allow rule**, but does not automatically define how to resolve **conflicts** among policies. Both must be designed.

Pragmatic implementation principle: **accept only an explicit final Permit result returned by a trusted PDP**. Never let `null`, exceptions, unexpected strings, or parse errors be interpreted as `true`.

## 4. Structure of an Enforceable Policy

An authorization decision should address all of the following attributes:

| Component | Example | Verification Question |
| --- | --- | --- |
| **Subject** | `user-42`, `service-inventory` | Who is requesting? Is the subject verified from a trusted token/session? |
| **Action** | `orders:read`, `orders:cancel` | Which specific action is being performed? |
| **Resource** | `order-900` | Which resource is affected? |
| **Environment/context** | tenant, order status, timestamp, risk | Which contextual conditions must hold? |
| **Policy effect** | `Permit` or `Deny` | What is the declared conclusion? |

A policy expressed in business language:

> Allow **reading an order** when the token is verified, matches audience `orders-api`, has scope `orders:read`, and `subject` is the order owner in the right tenant. In all other cases, deny access.

This is an object-level control; a broad scope like `orders:read` **does not** replace the "order belongs to subject/tenant" condition.

### 4.1. Which Rules Are Public?

Truly public endpoints are **deliberately declared Permit exceptions**, for example:

```text
GET /health/liveness         -> PUBLIC: allow, return minimal health info only
GET /api/orders/{id}         -> policy order.read
POST /api/orders/{id}/cancel -> policy order.cancel
all other routes/actions     -> DENY
```

Do not apply `permitAll()` to all of `/api/**` expecting downstream layers to add authorization later. Do not equate "no login required" with "no policy needed"; public routes should also appear in an approved catalog and be tested.

### 4.2. Distinguishing Unmatched Rules From Explicit Deny Rules

For request `DELETE /api/orders/900`:

- If policy only defines `GET` and `POST`, the outcome is **NotApplicable**, and the PEP denies.
- If a `DELETE` policy exists requiring role `orders_admin` and the user lacks that role, the outcome is **Deny**, and the PEP denies.
- If policy needs to check order status but data fails to load, the outcome is **Indeterminate**, and the PEP blocks and logs the appropriate cause.

All three cases block the request, yet for **different reasons**, leading to different fixes: adding a valid policy, granting permissions through proper workflow, or fixing the attribute source.

## 5. Connecting to OAuth 2.0/OIDC and Token Types

Tokens support authorization decisions; they do not replace the decision itself.

### 5.1. Access Token: Delegated Rights Within a Specific Boundary

An access token can be JWT or opaque:

- **JWT access token**: resource server verifies signature, issuer, audience, timestamps, token type, and required claims. Signed JWT payloads are normally readable; never trust claims before verification.
- **Opaque access token**: resource server can call introspection over a trusted channel, checking `active`, issuer/audience, timestamps, and scopes per token contract.

**Scope** represents rights granted by the authorization server to the client, such as `orders:read`. Scope can be a **necessary condition**, but is rarely sufficient to decide access to a specific record. **Audience** prevents tokens issued for API A from being misused at API B.

Illustrative token example for an Orders API:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "illustrative-id-42"
}
```

This is solely a **simulated payload**, not a signed JWT. Even after all claims are verified, the API must still evaluate policy for `GET /api/orders/900`. If no applicable policy exists, **Deny**, even though the token is valid.

### 5.2. Refresh Tokens and ID Tokens Must Not Bypass Policies

- **Refresh tokens** are sent by clients to the token endpoint to obtain new access tokens. Business APIs must not use refresh tokens as proof of access.
- **ID tokens** in OIDC convey authentication information to the OIDC client. Business APIs must not accept ID tokens as access tokens simply because `sub` is present or the signature is valid.
- **Client credentials access tokens** may represent a service with no signed-in user. Policies must distinguish client rights from user rights, never inferring record ownership from a machine token.

**Successful login**, **token issuance**, **scope presence**, and **policy Permit** are distinct steps. Skipping any step can create unauthorized access.

### 5.3. Safe Decision Chain

```mermaid
flowchart TD
    A[Receive request and access token] --> B{Valid token, right type and audience?}
    B -->|No| C[Reject authentication]
    B -->|Yes| D[Normalize subject, action, resource, context]
    D --> E{Applicable policy found?}
    E -->|No| F[Default deny]
    E -->|Yes| G{Evaluation succeeded?}
    G -->|Error/missing data| H[Fail closed and log error]
    G -->|Yes| I{Final outcome is Permit?}
    I -->|No| F
    I -->|Yes| J[Execute permitted operation]
```

## 6. Designing the Authorization Algorithm: Permit Must Be Explicit

The pseudocode below emphasizes behavior when policies are empty, unmatched, or fail:

```text
authorize(request):
    token = authenticateAndValidateAccessToken(request)
    if token is invalid:
        return UNAUTHENTICATED

    subject = trustedIdentityFrom(token)
    action = canonicalAction(request.method, request.route)
    resource = loadAuthoritativeResourceMetadata(request.resourceId)
    context = trustedContext(request, token, resource)

    try:
        policies = policyStore.findApplicable(subject, action, resource, context)
        if policies is empty:
            audit("NOT_APPLICABLE", request)
            return FORBIDDEN

        decision = policyEngine.evaluate(policies, subject, action, resource, context)
        if decision is not exactly PERMIT:
            audit(decision, request)
            return FORBIDDEN

        return AUTHORIZED
    catch PolicyLoadError or AttributeLookupError or EvaluationError:
        audit("INDETERMINATE", request)
        return FORBIDDEN
```

Key takeaways:

1. **Only `PERMIT` is a success outcome**. Never treat empty values or errors as granted access.
2. Trusted attributes must come from a **verified token** and authoritative data sources. Never trust `ownerId`, `tenantId`, or `isAdmin` merely because the client sent them.
3. The resource should be identified prior to evaluating permissions; if it does not exist, return an appropriate code and avoid leaking the existence of sensitive resources.
4. Policy must be checked **before operations causing side effects** (updates, deletes, transfers, approvals...). For sensitive data, place controls closest to execution.
5. Obligations (*obligations*) may accompany a Permit, such as field filtering, masking, record caps, or audit logging. Until mandatory obligations succeed, processing is not complete.

**Note on HTTP responses:** typically return `401 Unauthorized` when authentication credentials are missing or invalid; return `403 Forbidden` when authenticated but lacking permission. Systems may intentionally return `404 Not Found` to avoid disclosing resource existence, provided no data is leaked. PDP/attribute-source errors can map to `403` or `503` per API contract, but **must never allow access**.

## 7. Java Example With Spring Security: Blocking Undeclared Routes

### 7.1. Sample Configuration at the HTTP Layer

This modern Spring Security example focuses on an API protected by JWT and an explicitly declared public health endpoint. The code illustrates authorization setup and omits full issuer/audience validator setup and complete business handling:

```java
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                // Explicitly allow a minimal liveness route.
                .requestMatchers(HttpMethod.GET, "/health/liveness").permitAll()

                // Match only explicitly declared routes.
                // Order ownership conditions are checked in method/service.
                .requestMatchers(HttpMethod.GET, "/api/orders/{orderId}")
                    .hasAuthority("SCOPE_orders:read")

                // No matching policy/route => deny.
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

**Key point:** `anyRequest().denyAll()` establishes a default lock at the HTTP layer. When adding `POST /api/orders` or `GET /api/internal/reports` without declaring a rule, the route does not open automatically. With multiple `SecurityFilterChain` beans, verify matcher ordering and coverage across **all** chains; a chain that misses a request leaves it unprotected.

In Spring Security, rules in `authorizeHttpRequests` are evaluated in order; a broad rule placed first can shadow narrower rules below it. Avoid matchers like `/api/**` with `permitAll()` or overly broad `authenticated()` rules that defeat restricting access to explicitly declared operations.

The configuration above is **not enough** to enforce per-order rights: it only checks scope at the HTTP layer. Object-level controls must be added where queries execute.

### 7.2. Resource-Level Policy in the Service Layer

A controller can enforce permission checks before calling business logic:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    @PreAuthorize("@orderPolicy.canRead(authentication, #orderId)")
    OrderDto getOrder(@PathVariable Long orderId) {
        return orderService.getOrder(orderId);
    }
}
```

Policy assuming orders may only be read by the order owner within the same tenant:

```java
@Component("orderPolicy")
class OrderPolicy {
    private final OrderRepository orders;

    OrderPolicy(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication authentication, Long orderId) {
        // Missing valid Authentication or wrong token type => deny.
        if (!(authentication instanceof JwtAuthenticationToken token)
                || !authentication.isAuthenticated() || orderId == null) {
            return false;
        }

        boolean hasScope = authentication.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority()));
        if (!hasScope) {
            return false;
        }

        Jwt jwt = token.getToken(); // Already verified by Resource Server.
        String subject = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (subject == null || tenantId == null) {
            return false; // Missing mandatory policy attributes.
        }

        // Data store verifies ownership and tenant.
        return orders.existsByIdAndTenantIdAndOwnerId(
            orderId, tenantId, subject
        );
    }
}
```

Classes, imports, and repository methods must be defined to suit the project; this illustrates **where and how to check policies**, not a complete implementation template. Configure `JwtDecoder` to validate issuer, audience, signature, expiration, and access token type per system profile. The `tenant_id` claim is trustworthy only after the token is verified and the issuer is authorized to assert that attribute.

In production systems, enforce permissions in the **service** or data access layer so every caller (HTTP, jobs, event handlers, RPC) crosses the same boundary; placing annotations solely on controllers can leave internal call paths exposed. To prevent gaps between check and write (*time-of-check/time-of-use*), use transactions or SQL updates with direct permission predicates.

### 7.3. Anti-Pattern: Default "Authenticated Is Enough"

```java
// INSUFFICIENT for APIs requiring per-operation authorization.
http.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated()
);
```

This snippet merely requires the caller to be authenticated. It **does not prove** the caller has permission to delete orders, view reports, or access another tenant's data. Without another policy layer, newly added routes become reachable by any signed-in user.

## 8. Common Places Where Default Deny Breaks Down

### 8.1. Unmatched Policies Due to Path or HTTP Method

Never infer that GET permission implies PUT/POST/DELETE permission. Test:

- `GET /api/orders/5` is granted under the read policy.
- `PATCH /api/orders/5` must be denied if no update policy exists.
- `GET /api/orders/5/export` must be denied if undeclared, despite sharing a path prefix.
- `GET /api/internal/../orders/5` and encoding/path normalization variants must be normalized and matched consistently by router and security layers.

Cases such as case sensitivity, trailing slashes, proxy rewrites, `HEAD`, `OPTIONS`, and API versioning need explicit policies. CORS preflight can be handled separately, yet **CORS is not an API access authorization mechanism**.

### 8.2. Missing Rules on an Alternate Access Path

An API gateway may protect `/orders/**`, while an internal job or message consumer calls the service directly, bypassing the gateway. If authorization logic lives only in the gateway, underlying data operations may lack protection. Place PEPs at the right boundaries, especially before sensitive actions and at service/data layers.

### 8.3. Wrong Tenant or Owner Context

Never use `tenantId` or `ownerId` from a request body as the sole basis to allow access. Attackers can alter those values. Policy must compare verified subject attributes against resource attributes loaded from a trusted data store.

For example, a user in `tenant-A` holds an `orders:read` token. Request `GET /api/orders/900` targets an order in `tenant-B`. Even with the right scope, the outcome is **Deny** due to tenant boundary mismatch.

### 8.4. Special Resource States

Permissions can depend on business status:

- Shipped orders can no longer be cancelled.
- Locked records cannot be edited.
- Transactions above a threshold require extra approval.

If policy requires a state and the data source returns null/empty, never default to "pass". Behavior when state is missing must be defined: deny, return error, or treat resource as nonexistent, never producing Permit.

### 8.5. Overbroad Permissions and Wildcards

`admin` roles or `*` scopes should not automatically bypass all controls. When business needs require special privileges, declare policies specifying resources, actions, boundaries, audits, and lifetimes. Avoid "superuser" fallbacks triggered whenever a specific policy is absent.

## 9. Policy System Failures: Fail Closed While Staying Operable

A severe bug is:

```text
try:
    return policyService.canAccess(request)
catch:
    return true   // WRONG: check failure turns into access grant
```

Design explicit handling for each situation:

| Scenario | Safe Behavior |
| --- | --- |
| No policy for route/action | Deny, log `NotApplicable` |
| Policy applies and returns Deny | Deny, log non-sensitive reason |
| Broken policy syntax during deployment | Do not activate broken policy version; or block operations depending on it |
| PDP timeout or unavailable | Never mint Permit from an indeterminate outcome; block protected access |
| Missing tenant/owner data | Deny or fail safely; never drop the condition |
| Stale policy cache | Honor TTL/invalidation and acceptable risk window |
| Valid JWT revoked under session policy | Apply the system's designed revocation checks |

**Fail closed does not mean every error returns HTTP 403**: the system can return 503 to reflect a broken dependency while still refusing to run unauthorized business logic. This helps operators distinguish attacks from infrastructure outages while maintaining security.

### 9.1. Caching Authorization Decisions

Caching reduces load, yet can prolong revoked permissions. If used, cache keys must include every attribute affecting the decision: subject, action, resource, tenant, policy version, and relevant context attributes. Never cache Permit keyed solely by `userId` when rights depend on individual orders.

An old Permit decision must not remain valid after:

- Policy has been modified or revoked.
- Account/session/token has been disabled.
- Resource changed owner, tenant, or business state.

Choose TTL and invalidation mechanisms per security requirements; high-risk operations may require immediate re-evaluation rather than trusting cached results.

### 9.2. Policy Versioning and Release Workflow

Store policies with versioning, reviews, and test environments. When adding a new endpoint:

1. Identify actions, resources, and authorized subjects.
2. Author explicit policies and verify default deny for all remaining cases.
3. Test Permit cases as well as Deny/NotApplicable/Indeterminate cases.
4. Roll out policy and application in a controlled sequence so no unintended access window opens.
5. Log policy versions in audits and monitor post-release default-deny counts.

If a policy is not ready when a route appears, the route must **remain blocked** until the policy is reviewed and activated.

## 10. Observability, Auditing, and Handling Denied Requests

Systems should record authorization decision events with minimal data:

| Audit Field | Purpose |
| --- | --- |
| `requestId` / trace ID | Correlate steps across a single request |
| `action`, canonical route | Identify which operations lack policies |
| Normalized subject/client | Investigate callers, subject to log access controls |
| Resource type and protected/masked ID | Establish context without leaking sensitive data |
| `policyId`, `policyVersion` | Know which policy version made the decision |
| `decision`, `reasonCode` | Distinguish Permit, Deny, NotApplicable, and Indeterminate |
| Evaluation latency, dependency status | Distinguish system errors from unauthorized access |

Never log raw access tokens, refresh tokens, sensitive JWT payloads, passwords, or signing keys. Token IDs processed per policy may be logged only when genuinely needed for event correlation. Enforce access controls on who can view audit logs as well.

Useful alerts:

- Sharp spike in `NotApplicable` right after a release: a new route may have shipped without a policy.
- Surge in `Deny` on resources not belonging to callers: possible scanning or client bug.
- `Indeterminate` from PDP/PIP timeouts: operational issue needing remediation, never bypass controls.
- Unexpected Permits on internal routes: review rules, matchers, and policy version changes.

To aid users, responses should disclose only necessary info; never expose internal policy details or the existence of sensitive resources.

## 11. Practical Scenario: New Endpoint Without a Policy

A sales application already has two APIs:

```text
GET /api/orders/{id}          -> order.read
POST /api/orders/{id}/cancel  -> order.cancel
```

A developer adds `GET /api/orders/{id}/invoice` calling a service that returns invoices, but forgets to create an `invoice.read` policy.

**With allow by default:** if the app only checks login or maintains a denylist of blocked routes, users with valid access tokens can access invoices before a policy is added.

**With deny by default:** the new call matches no rule and is denied. The system logs `NotApplicable`; developers see that a policy must be declared. Once the policy is added, only users with right tenant, invoice rights, and token type receive Permit.

Examine four additional requests:

| Request | Token and Policy State | Decision |
| --- | --- | --- |
| User A views A's order | Valid token, `orders:read`, policy allows matching owner/tenant | **Permit** |
| User A views B's order | Valid token, sufficient scope, wrong owner/tenant | **Deny** |
| User A views invoice via new route | Valid token, no `invoice.read` policy yet | **NotApplicable → deny** |
| User A views invoice during PDP outage | Unable to determine permissions | **Indeterminate → deny**, log error |

Separating root causes lets engineering fix the exact issue without lowering baseline protections.

## 12. Testing Default Deny

Do not test only authorized paths; test **every missing-permission path** and **decision-engine failure**.

### 12.1. Minimum Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Explicitly declared public route | Allowed per approved public policy |
| Business route with Permit policy and all conditions met | Allowed |
| Newly added route lacking a policy | Denied (`NotApplicable`) |
| HTTP method other than the defined method | Denied |
| Missing, badly signed, or expired token | Unauthenticated / access denied |
| JWT from different issuer or audience | Unauthenticated / access denied |
| ID token used instead of access token | API access denied |
| Opaque token with `active: false` | Unauthenticated / access denied |
| Valid token lacking required scope | Denied |
| Valid scope but wrong resource owner | Denied |
| Right subject but mismatched tenant | Denied |
| Policy condition missing or wrong type | Denied (`Indeterminate` or `Deny` per contract) |
| PDP timeout, corrupted policy store | Blocked, error logged; never fail open |
| Updated policy revoking previously granted rights | New decisions reflect revocation within designed cache bounds |
| Direct service access bypassing gateway | Still enforced at appropriate protection layer |

### 12.2. Testing With Spring MockMvc (Illustrative)

With the HTTP-layer setup above, verify that undeclared routes cannot be accessed. The sample below illustrates the test idea; test token setup and filter chains depend on the project environment:

```java
@Test
void newlyAddedRouteWithoutPolicyIsDenied() throws Exception {
    mockMvc.perform(get("/api/internal/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isForbidden());
}

@Test
void writeMethodCannotBorrowReadPermission() throws Exception {
    mockMvc.perform(post("/api/orders/900/cancel")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isForbidden());
}
```

These examples **assume routes/filters are configured as in Section 7**. If the route does not exist yet in the app, the framework may return `404` before/after security filters depending on setup; what matters in the test is that no data is returned, no side effects execute, and an **existing route lacking a policy** is still denied.

In integration tests, also assert: service/repository is never invoked when denied; no data leaks out; and decision audits accurately reflect `NotApplicable` or `Deny`. In particular, test matcher ordering, multiple security filter chains, proxied requests, and internal entry points.

### 12.3. Mutation Testing Inputs

Starting from a Permitted request, change **one** factor at a time:

1. `sub` to another user.
2. `aud` to another API.
3. `scope` removing a required privilege.
4. `resource.tenantId` to another tenant.
5. HTTP method from GET to DELETE.
6. Remove the corresponding policy or simulate PDP timeout.

Every single change that breaks a Permit precondition must result in **access denied**. This is a practical way to uncover authorization shortcuts that happy-path tests miss.

## 13. Implementation Checklist

- [ ] Every sensitive route/action has an explicit policy; public endpoints are also explicitly approved.
- [ ] At enforcement boundaries, only an explicit **Permit** after successful evaluation allows execution.
- [ ] **NotApplicable** and **Indeterminate** never lead to allowing access.
- [ ] Framework configuration locks down unmatched requests; verify filter chain ordering and coverage.
- [ ] Tokens are verified for issuer, audience, expiration, type, and scope; refresh tokens/ID tokens are never used in place of access tokens.
- [ ] Object policies check subject, action, resource, tenant, and business context.
- [ ] Never trust sensitive client-asserted subject/tenant attributes without verification.
- [ ] API gateway, services, background jobs, and data query paths are protected at appropriate boundaries.
- [ ] PDP/PIP, policy store, or missing-data errors never turn into Permit.
- [ ] Policies have versioning, review workflows, Permit/Deny/NotApplicable/Indeterminate tests, and rollout plans.
- [ ] Audits log reason codes, alerts catch policy-less routes, and cached revoked permissions are managed.
- [ ] Tests cover new routes, new methods, cross-tenant access, wrong-audience tokens, and authorization service failures.

## 14. Self-Check Knowledge Questions

**Q1. If a user is signed in and the token is valid, yet no policy matches the request, should access be allowed?** No. A valid token only proves authentication/granted rights within specific bounds. **Without an explicit Permit, deny.**

**Q2. How do `NotApplicable` and `Deny` differ?** `NotApplicable` means no policy applied; `Deny` means a policy applied and decided to deny. Neither allows the operation to proceed.

**Q3. If the PDP times out, is returning Permit to avoid service disruption reasonable?** No. When permissions cannot be verified, protected operations must be blocked. Return an appropriate service error code and raise operational alerts.

**Q4. Why is `anyRequest().authenticated()` not equivalent to business-level default deny?** Because that condition only requires the user to be authenticated; it does not establish rights for a specific **action and resource**.

**Q5. Does having `orders:read` allow a user to view every order?** No. Policy must still check owner, tenant, and business restrictions.

**Q6. Should `/health/liveness` remain public?** Yes, if explicitly declared, returning only minimal data, and aligned with deployment policy. Other endpoints do not inherit that public access.

**Q7. If a gateway already enforces default deny, do services still need permission checks?** Yes, when services have other entry paths or must check object-level permissions where the gateway lacks full context. Controls must exist at accessible enforcement boundaries.

**Q8. When a policy changes to revoke permissions, are old cached Permit results still safe?** Only within explicitly accepted bounds. Appropriate TTL/invalidation mechanisms are needed, especially for high-risk operations.

**Closing rule:** In authorization, **policy silence is never consent**. Only an **explicit Permit grounded in trusted data and enforced at the right boundary** grants access; everything else must fail safely.
