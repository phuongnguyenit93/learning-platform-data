# Object, property, and function authorization in services

An API can successfully authenticate a caller yet still allow the caller to invoke the wrong function, access another person's object, or read/modify properties beyond granted permissions. For example, an employee can call an administrative endpoint due to missing function authorization; a user can swap `{orderId}` to view another tenant's order due to missing object authorization; or a user allowed to view a profile receives `internalRiskScore` in the response, or an update request can self-assign `role=ADMIN` due to missing property authorization.

**Function authorization** decides whether the caller is allowed to perform an action. **Object authorization** decides whether the caller is allowed to perform that action on a specific object. **Property authorization** decides whether the caller is allowed to read or modify individual attributes of the object. These three layers must be enforced in the service with business context, rather than relying solely on being logged in, HTTPS, gateway routes, or frontend roles.

The reference architecture in this guide places the service layer as the policy enforcement point close to data and business rules. The gateway can validate tokens and block invalid traffic; controllers can perform coarse-grained endpoint checks; however, the service must verify action, object, property, tenant, and business state before reading or modifying data. Repositories/queries must constrain data to the verified scope, mappers must return only permitted fields, and transactions must ensure authorization decisions and side effects are not separated by race conditions.

## 1. Three required authorization layers

Authentication answers "who is the caller?". Authorization answers "what is the caller allowed to do, on which resources, and with which data?". A syntactically valid request with a valid token can still be rejected for insufficient permissions.

| Layer | Question | Example |
| --- | --- | --- |
| Function authorization | Is the caller allowed to invoke this function? | Only actors with `orders:cancel` may request order cancellation. |
| Object authorization | Is the caller allowed to act on this specific object? | A user may cancel only orders belonging to their tenant and assigned to them. |
| Property authorization | Is the caller allowed to read/write this specific field? | A user may change `displayName`, not self-assign `ownerId`, `role`, or `paymentStatus`. |

A decision for a `PATCH /api/orders/{id}` request can be modeled as follows:

```text
subject  = user-123, tenant-A, role=ORDER_OPERATOR
action   = order.update
resource = order-789, tenant-A, owner=user-123, state=OPEN
property = deliveryAddress
context  = channel=web, time=..., risk=normal
decision = ALLOW
```

If the caller sends the same request with `resource.tenantId=tenant-B`, the object authorization decision must be `DENY`. If the caller only has permission to update the delivery address but sends `paymentStatus=PAID`, property authorization must reject that field. If the caller lacks the `order.update` function, the request is rejected even if the caller owns the object.

### 1.1. Do not equate "logged in" with "permitted"

The following checks are insufficient on their own:

- Token has a valid signature: proves the token was issued by a trusted issuer, not permission on an object.
- User has role `USER`: a role does not indicate which objects the user has relationships with.
- Request passed through the API gateway: the gateway can authenticate the caller, but usually lacks full business state and field-level permission context.
- Unpredictable resource ID: UUIDs or random IDs do not replace authorization.
- Frontend hides buttons or fields: an attacker can call the API directly.
- Service runs in a private network: network location does not prove a request is authorized.

### 1.2. Default deny

Every action/object/property must be denied unless an explicit policy permits it. Missing rules, PDP errors, missing context, or inability to verify a relationship must never be inferred as allow. If a fallback is required to preserve availability, it must be designed for a low-risk action with explicit bounds; never open default permissions when an authorization dependency fails.

## 2. Reference architecture: PEP, PDP, and service layer

An authorization architecture typically has two roles:

- **Policy Enforcement Point (PEP):** the point that executes checks and forces the request to comply with the decision. A PEP may reside at the gateway, controller, service, repository, or mapper depending on the policy type.
- **Policy Decision Point (PDP):** the component that evaluates policies and returns an `ALLOW`/`DENY` decision along with reasons/obligations. The PDP can be an in-process library, a separate policy service, or a dedicated engine.

The service is the right place to coordinate all three authorization layers because it knows the use case, actor, object, and business state. A controller is only one entry point; the same service can be called from REST, GraphQL, a message consumer, a scheduled job, or another service. Placing checks only in controllers lets other call paths bypass them.

```mermaid
flowchart TD
    C[Client / upstream service] --> G[API Gateway / Ingress]
    G -->|TLS, token validation, coarse limits| W[Web controller / adapter]
    W --> I[Build trusted Actor context]
    I --> S[Application service]
    S --> F[Function PEP]
    F --> P[PDP / policy evaluator]
    P --> O[Object PEP]
    O --> R[Scoped repository query]
    R --> D[Domain object + business state]
    D --> Q[Property read/write PEP]
    Q --> M[DTO mapper / command handler]
    M --> T[(Database transaction)]
    T --> A[Audit / outbox]
```

Enforcement points do not need to be separate processes. A service can invoke an internal policy library; what matters is that decisions are enforced at the proper layer and every entry point goes through the same policy.

### 2.1. Responsibilities by layer

| Layer | Authorization responsibility | Should not handle alone |
| --- | --- | --- |
| Edge/API gateway | TLS, basic token validation, route/method allowlist, coarse scopes, rate limits, request size | Object ownership, tenant relationships, field-level business rules. |
| Controller/adapter | Translate HTTP request to command, extract trusted actor, coarse check if useful | Final permission decisions based on unloaded objects or client-asserted data. |
| Application service | Function, object, property policies; coordinate business use cases and transactions | Trusting role/tenant/object IDs sent by the client without verification. |
| Domain model | Protect invariants and state transitions; reject invalid states | Replacing identity/policy checks outside the domain. |
| Repository/data access | Scope queries by tenant/owner/relationship; load only needed data | Allowing callers to pass arbitrary filters to widen scope. |
| Mapper/serializer | Produce representations containing only readable fields | Serializing entire entities and hoping the client ignores fields. |
| Audit/telemetry | Record decisions, reason codes, and traceable actions | Logging raw tokens, secrets, or full sensitive data. |

## 3. Building a trustworthy authorization context

Policies are accurate only when subject/context is built from verified sources. `Actor` should be an immutable object created from a verified security context or identity propagation; never bind it directly from JSON requests.

An actor context can look like:

```java
public record Actor(
    String subjectId,
    String tenantId,
    Set<String> authorities,
    String clientId,
    String authenticationMethod,
    Instant authenticatedAt
) {
    public Actor {
        authorities = Set.copyOf(authorities);
    }
}
```

Fields must be taken from a validated JWT, opaque-token introspection, session, or verified workload identity. `tenantId`, `role`, `ownerId`, `clientId`, and `subjectId` sent by the caller in body/query/header must never be used as the source of truth. If the API supports multi-tenant administration, the target tenant must be checked against explicit cross-tenant permissions rather than silently overwriting the actor's tenant context.

### 3.1. Verify tokens before creating Actor

For JWTs, the resource server must check at least signature, issuer, audience, expiry, and contract claims. Authorities/scopes must be mapped from trusted claims. Never decode a token and use its claims as if verified. For opaque tokens, introspection must establish active status and required metadata.

Do not place raw tokens or sensitive claims into `Actor`. Retain only attributes needed for policies. When additional context such as region, device assurance, or risk level is required, establish the source and trustworthiness of each attribute.

### 3.2. Distinguish user identity from workload identity

Service-to-service requests may carry the caller's workload identity and a delegated user identity:

- Workload identity identifies which service is connecting, e.g., `orders-api`.
- User/delegated identity identifies the user who initiated the business action, if acting on a user's behalf.
- Authorization checks both: the service is permitted to invoke the operation, and the user is permitted to perform the action on the resource.

Never use workload identity to bypass user authorization. Conversely, do not trust user claims alone if the calling service is outside the trust policy. When a gateway propagates identity via headers, strip same-named headers sent by clients, verify the peer, and secure gateway-to-backend traffic; the backend must reject bypass paths if those headers serve as the identity source.

## 4. Function authorization

Function authorization checks whether the caller has permission to perform a specific operation. Actions should be named after business operations rather than relying solely on HTTP methods.

Examples:

| Endpoint | Business action | Example authority/scope |
| --- | --- | --- |
| `GET /api/orders/{id}` | `order.read` | `orders:read` |
| `POST /api/orders` | `order.create` | `orders:create` |
| `POST /api/orders/{id}/cancel` | `order.cancel` | `orders:cancel` |
| `POST /api/payments/{id}/refund` | `payment.refund` | `payments:refund` |
| `POST /api/admin/users/{id}/role` | `user.role.change` | `users:role:manage` |

A `POST` route can represent many different business actions. Never infer permissions solely from HTTP method or path; map endpoints to explicit actions and review when contracts change.

### 4.1. RBAC, scopes, and permissions

RBAC assigns roles to actors and permissions to roles. OAuth scopes typically describe permissions granted to a client/token. The two concepts are related but not identical:

- A role is a group of permissions aligned with an organizational function or duty.
- A permission is a concrete action permitted by policy.
- A scope is a permission delegated to a token/client within an API/resource server.
- An object policy determines which resources that permission applies to.

For example, `orders:cancel` can serve as a function-level gate, while an object policy is still required to determine whether the user may cancel order `123`. A scope does not automatically grant permission on every order.

### 4.2. Spring Security method authorization

Method security helps express function-level rules on service methods:

```java
@Service
public class OrderService {

    @PreAuthorize("hasAuthority('orders:cancel')")
    @Transactional
    public OrderView cancel(UUID orderId, Actor actor) {
        // Object/property/business checks still run below.
        // ...
        return null;
    }
}
```

This example assumes `@EnableMethodSecurity` is enabled and authorities are mapped from a verified token. `@PreAuthorize` is a function gate; it does not replace object authorization, tenant scoping, or state checks. For internal calls within the same bean, note that self-invocation bypasses the Spring proxy, so method security may not trigger as expected. Keep enforcement in directly invoked service/policy APIs and test through real entry points.

### 4.3. Function permission is not a business invariant

Even an actor with `orders:cancel` cannot cancel a shipped or settled order if business rules forbid it. Authorization answers "is the actor permitted to request this action?"; domain invariants answer "is the action valid in the current state?". Both are required and should be checked before side effects.

## 5. Object authorization

Object authorization determines whether an actor is permitted to perform an action on a specific resource. This is the layer that prevents Broken Object Level Authorization (BOLA/IDOR).

Attributes commonly involved in policy:

- Object owner/creator.
- Tenant/organization/project containing the object.
- Relationship between actor and resource, such as member, assignee, manager, or collaborator.
- Object state and workflow stage.
- Data sensitivity/classification.
- Action being performed and context such as channel or approval.

### 5.1. Query within the actor's scope

For multi-tenant APIs, constrain queries using the tenant from the verified actor:

```java
Optional<Order> findByIdAndTenantId(UUID id, UUID tenantId);
```

Service call:

```java
Order order = orderRepository
    .findByIdAndTenantId(orderId, UUID.fromString(actor.tenantId()))
    .orElseThrow(NotFoundException::new);
```

Scoped queries prevent out-of-tenant objects from being loaded along normal access paths. They do not replace finer-grained relationships such as assigned users or delegated access; the service still needs appropriate policies. If business operations permit cross-tenant support, use a separate use case with dedicated permissions, auditing, and clear scope limits.

### 5.2. Check before operating

A common pattern:

1. Authenticate the actor.
2. Check function permission.
3. Load the resource within tenant/owner scope.
4. Evaluate object policy using actor and resource.
5. Check business state.
6. Apply the command and commit within a transaction.

Object policy can be enforced before querying via query predicates to reduce existence leakage, or after loading when object attributes are needed. Choose 403/404 semantics per contract and threat model; ensure responses do not reveal cross-tenant resource existence if policy requires concealment.

### 5.3. Relationship-based authorization

In systems with sharing or delegation, simple ownership is insufficient. For example, a user may access a document if they are the owner, a member of the project containing the document, or granted a time-bounded direct share. Policies must verify server-stored, verified relationships.

Never accept `sharedWith`, `ownerId`, `memberRole`, or a relationship graph from the client as proof. All relationship changes must go through membership/share management use cases with dedicated function authorization.

## 6. Property authorization

Property authorization controls which fields may be read and which fields may be written. An actor may be permitted to access an object yet only read a subset of fields or modify a different subset.

### 6.1. Read authorization via response allowlist

Never return JPA entities or internal models directly. Create dedicated DTOs per use case:

```java
public record OrderResponse(
    UUID id,
    String orderNumber,
    String status,
    BigDecimal total,
    Instant createdAt
) {}
```

If support agents are allowed to view additional fields like `customerEmail` or `fraudReviewStatus`, use a separate DTO or a policy-aware mapper. Never return a broad entity and rely solely on `@JsonIgnore` for authorization. Newly added entity fields should not automatically appear in API responses.

For actor/resource-dependent fields, the mapper must accept the actor and evaluate policy before populating fields in the DTO. Distinguish between nonexistent fields, null fields, and permission-hidden fields; response contracts should document semantics clearly.

### 6.2. Write authorization via request allowlist

Never bind request JSON directly to entities with setters for `role`, `tenantId`, `ownerId`, `paymentStatus`, `creditLimit`, or `verifiedAt`. Use dedicated command request DTOs:

```java
public record UpdateOrderAddressRequest(
    @NotBlank @Size(max = 200) String addressLine,
    @NotBlank @Size(max = 80) String city,
    @NotBlank @Size(max = 2) String countryCode
) {}
```

The service applies only declared fields:

```java
order.changeDeliveryAddress(
    request.addressLine(),
    request.city(),
    request.countryCode()
);
```

Do not use `BeanUtils.copyProperties`, reflection, or generic maps to copy arbitrary fields from request to entity. If an API supports JSON Patch, allowlist individual JSON Pointer paths and check permissions before applying; never allow arbitrary patching of `/role`, `/tenantId`, or nested properties.

### 6.3. Field policies by use case

For example, a user may update `displayName` but not `emailVerified`. A support agent may read a masked email but not change the email. HR may update `employmentStatus` for employees within their assigned scope but not modify system roles.

Do not infer field permissions solely from broad roles. Consider actor, object, tenant, relationship, field, and action. Permission to read a field does not imply permission to write it; permission to write a field in one workflow does not mean it may be written across every endpoint.

## 7. Choosing a policy model: RBAC, ABAC, and ReBAC

No single authorization model fits every problem. Systems commonly combine models:

| Model | Based on | Best suited for | Limitations to watch |
| --- | --- | --- | --- |
| RBAC | Roles and permissions | Coarse function-level gates, stable duties | Roles can proliferate and cannot express fine-grained object relationships. |
| ABAC | Attributes of subject, resource, action, and environment | Tenant, sensitivity, time, region, risk, state | Requires managing attribute sources, freshness, and policy complexity. |
| ReBAC | Relationships between subject and resource | Project membership, ownership, sharing, delegation | Requires accurate modeling and updates of the relationship graph. |

Combined policy example:

```text
ALLOW order.cancel IF
  subject.permission contains "orders:cancel"
  AND subject.tenantId == resource.tenantId
  AND (resource.ownerId == subject.id OR relationship(subject, resource, "ORDER_OPERATOR"))
  AND resource.status IN ["DRAFT", "OPEN"]
  AND environment.riskLevel != "HIGH"
```

This is an illustrative policy. Define the exact semantics of relationships, risk signals, and states in your real system. If an attribute is missing or untrusted, the decision must deny or require step-up per policy; never treat a missing attribute as a match.

### 7.1. Avoid creating a role for every combination

If every tenant, department, object state, and field gets a new role, the role catalog explodes and becomes hard to review. Use RBAC for stable functions; use ABAC/ReBAC for data-dependent attributes and relationships. Roles can still serve as a subject attribute within policies.

### 7.2. Policies must have versions and owners

Every critical policy needs an owner, purpose, version, test cases, and a review process. Policy changes can expand permissions without modifying endpoint code. Therefore, require versioning, change auditing, and regression testing before rollout.

## 8. Designing the PDP and PEP inside services

A PDP can be deployed in two primary ways:

| Model | Advantages | Risks / points to control |
| --- | --- | --- |
| Embedded/local policy engine | Low latency, no added network dependency in the request path | Policy bundles and attribute caches must stay synchronized; requires safe updates. |
| Central authorization service | Centralized policies, unified audit/management | Availability/latency dependency, timeouts, network partitions, and cache consistency. |

A hybrid model is often effective: policies are centrally managed, signed bundles are distributed to services, and the PEP evaluates locally with verified attributes. For decisions requiring very fresh relationship data or centralized approvals, the service can call a remote PDP with timeouts and fail-closed fallback.

### 8.1. Authorization decision contract

A decision should carry more information than a boolean:

```java
public enum DecisionEffect {
    ALLOW, DENY
}

public record AuthorizationDecision(
    DecisionEffect effect,
    String reasonCode,
    String policyVersion,
    Set<String> obligations
) {}
```

`obligations` may require masking fields, writing audit records, applying watermarks, limiting exports, or requiring step-up authentication. The PEP must enforce obligations before returning a response or committing side effects. Never return raw policy internals to the client; public reason codes should be constrained while full policy details stay in role-restricted audits.

### 8.2. Handling PDP errors

If the PDP times out or cannot verify policy:

- For sensitive actions such as refunds, role changes, exports, or privileged data reads: fail closed.
- Never use expired `ALLOW` caches to bypass new policies or revocations.
- Cached decisions may be used within a short TTL if policy allows, context remains valid, and resource version has not changed.
- Record metrics for `PDP_TIMEOUT`, `POLICY_UNAVAILABLE`, `ATTRIBUTE_MISSING`, and `DENY`.
- Return stable errors per API contract; never let internal exceptions leak policy or dependency details.

Never turn "PDP unavailable" into "allow to preserve availability". If emergency break-glass access is needed, design a separate workflow with approval, MFA, expiry, narrow scope, and mandatory auditing.

## 9. Transaction boundaries and TOCTOU

Authorization is evaluated against a resource state. If the resource changes between the check and the commit, the decision may no longer hold. This is the time-of-check to time-of-use (TOCTOU) problem.

For example, the service checks that an order is `OPEN`, after which another worker transitions it to `PAID`; the old request still cancels it if concurrency controls are absent. Or a membership is revoked after the PDP returned `ALLOW` but before the data is read.

Mitigations:

- Place resource loading, necessary authorization checks, invariant checks, and updates within the same transaction whenever possible.
- Use optimistic locking/versioning (`@Version`) or row locks for critical state transitions.
- Include state predicates in conditional updates, e.g., `WHERE status='OPEN' AND tenant_id=?`.
- For revocable relationships/permissions, define consistency windows and stale-decision handling.
- Never call external providers or emit side effects before committing authorization/domain state; use a transactional outbox after commit when appropriate.
- If policy decisions depend on external attributes outside the DB, attach versions/timestamps and bound acceptable staleness.

### 9.1. More complete service example

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final AuthorizationService authorization;
    private final OrderMapper mapper;
    private final ApplicationEventPublisher events;

    public OrderService(
            OrderRepository orders,
            AuthorizationService authorization,
            OrderMapper mapper,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.authorization = authorization;
        this.mapper = mapper;
        this.events = events;
    }

    @Transactional
    public OrderResponse cancel(UUID orderId, Actor actor) {
        authorization.requireFunction(actor, "order.cancel");

        Order order = orders
            .findByIdAndTenantId(orderId, UUID.fromString(actor.tenantId()))
            .orElseThrow(NotFoundException::new);

        authorization.requireObject(actor, "order.cancel", order);
        order.cancel(actor.subjectId()); // Domain invariant + state transition

        events.publishEvent(new OrderCancelled(order.getId(), actor.subjectId()));
        return mapper.toResponse(order, actor);
    }
}
```

This is a conceptual example; ID types must align with the real domain, and events should be persisted via a transactional outbox if post-commit delivery guarantees are needed. `AuthorizationService` must fail closed; `requireObject` enforces tenant/relationship checks and never trusts `tenantId` from the request. `Order.cancel` protects domain invariants such as disallowing cancellation of settled orders. If the mapper returns permission-dependent fields, `toResponse` must enforce property read policies.

### 9.2. Do not rely solely on `@PreAuthorize` at controllers

Controller annotations can protect HTTP routes, but they do not protect services invoked by message consumers, schedulers, or other adapters. Critical function policies should be enforced in the service/application layer; annotations may supplement for early rejection, not serve as the sole enforcement point.

## 10. Property authorization within transactions

For multi-field updates, evaluate the entire set of requested field changes before applying them. Do not partially apply updates before discovering another field is forbidden, unless the API defines explicit partial-success semantics.

A command handler should:

1. Validate request schema and field types/ranges.
2. Identify the actor and resource within scope.
3. Check function and object authorization.
4. Check write permissions for every requested field.
5. Apply domain methods and business invariants.
6. Write audit/outbox records and commit the transaction.

For server-managed fields such as `tenantId`, `ownerId`, `createdAt`, `approvedAt`, `role`, or `paymentStatus`, do not accept client values in regular requests. Use dedicated use cases with stronger permissions if business requirements genuinely call for changing them.

## 11. Authorization in list, search, and bulk operations

List/search endpoints carry high risk because a single query can return thousands of objects. Never fetch all records and filter permissions in memory when filtering can be enforced at the data access layer.

- Bind tenant/owner/relationship scopes into the query.
- Apply property projection to every item.
- Validate filter/sort fields; never let callers infer sensitive data through sorting or counts.
- Cap page size, export size, and query duration.
- For bulk actions, evaluate permissions on every object or via a proven equivalent query scope.
- Define clear semantics when some items are forbidden: atomic reject, per-item partial result reporting, or contract-defined skip.
- Audit item counts and outcomes; avoid logging all IDs/payloads unnecessarily.

Bulk APIs must never check permissions only on the first object and apply the result to all objects. Objects in a batch can belong to different tenants or owners.

## 12. Authorization across multiple services

In a microservice architecture, a service receiving a request may call downstream services to read or modify data. Each service must establish:

- The calling service's identity.
- User/delegated context if acting on behalf of a user.
- The action and resource the service needs to access.
- Scope/audience of the downstream credential.
- Delegated permissions and delegation limits.

Never pass client-supplied `X-User-Id` or `X-Tenant-Id` headers and trust them downstream. Use signed tokens/identity propagation, token exchange, or verified gateway/service mesh identities; backends must also protect direct call paths. When a downstream service can be called from multiple sources, it must verify credentials and policies independently rather than trusting upstream allow results.

### 12.1. User delegation and workload identity

Workload identity proves `orders-api` is the caller; a user token or delegated token proves the user initiated the request. Token exchange can issue downstream credentials with narrow audiences and scopes. Avoid forwarding access tokens whose audience belongs to another API or whose scopes are unnecessarily broad.

If downstream only needs confirmation that upstream authorized a task, use a signed command/event containing actor reference, action, resource, policy context/version, and integrity protection. The consumer must still verify issuer/workload and check invariants it owns; never treat a message queue as an authentication boundary.

### 12.2. Async jobs and queues

Authorization at enqueue time may no longer hold when a worker processes the job. For example, a user's permissions might be revoked after creating an export job. Define the policy explicitly:

- Permissions are snapshotted at submission time and the job acts as a time-bounded delegated operation; or
- The worker re-evaluates permissions at execution time; or
- A combination: check permissions at submission, store minimal authorization context, and re-check sensitive permissions at execution.

Job records should store the verified actor, tenant, action, resource scope, `submittedAt`, expiry, policy version, and correlation ID. Never store raw bearer tokens in queues. Workers use their own workload identity, verify job integrity, and enforce scope. For sensitive data exports, re-check permissions and ensure download links have a short TTL.

## 13. GraphQL, webhooks, files, and secondary APIs

Authorization must be consistent across every adapter, not just REST controllers:

- **GraphQL:** enforce object and field permissions at resolvers/services; limit depth/complexity; never treat hiding fields in the schema as sufficient.
- **Webhooks:** verify sender signature/workload; check tenant/event ownership and send only fields allowed for the partner.
- **File downloads:** enforce object authorization before generating signed URLs; restrict object, method, and expiry; ensure URL capabilities never exceed actor permissions.
- **Exports/reports:** apply the same property policies as read APIs; re-check when creating and downloading files if permissions may change.
- **WebSockets/event streams:** authenticate on connect and authorize each subscription/topic/resource; handle revocation on active connections.
- **Admin/support APIs:** use dedicated function permissions, object scope, reason/ticket references, and audits; never use one blanket admin role for all operations.
- **Internal endpoints:** still require workload identity and authorization; private networks do not replace policies.

## 14. Caching and decision consistency

Authorization can depend on roles, relationships, tenants, resource state, and property policies. Wrong cache keys or overly long TTLs can expose data after permissions are revoked.

When caching authorization decisions or responses:

- Keys must include all decision-affecting dimensions: subject/workload, action, resource, tenant, property, and policy version where relevant.
- Never use a bare resource ID as the cache key for actor-specific decisions.
- TTLs must match permission change rates and revocation requirements.
- Invalidate when roles, memberships, ownership, policies, or resource states change.
- Never cache `ALLOW` indefinitely; when the PDP is unavailable, do not use stale decisions beyond defined limits.
- Responses varying by actor/tenant need proper cache partitioning or `private/no-store`.
- Never let CDNs/shared caches serve an admin representation to a regular user.

For systems requiring rapid revocation, use event-driven invalidation, version counters, or online introspection/checks for sensitive operations. Cache consistency is part of authorization design, not merely a performance optimization.

## 15. Audit and monitoring

Logging authorization decisions supports investigations and abuse detection. An audit event can include:

| Field | Meaning |
| --- | --- |
| `actor_ref` | Verified subject/workload reference in a protected format. |
| `action` | Normalized function/business action. |
| `resource_type` / `resource_ref` | Object type and internal traceable reference. |
| `tenant_ref` | Verified tenant where applicable. |
| `decision` | `ALLOW` or `DENY`. |
| `reason_code` | `MISSING_PERMISSION`, `TENANT_MISMATCH`, `RELATIONSHIP_DENIED`, `PROPERTY_DENIED`, `INVALID_STATE`. |
| `policy_version` | Policy version used to make the decision. |
| `correlation_id` | Links request/trace. |
| `timestamp` | UTC timestamp. |

Never log access tokens, cookies, secrets, raw payloads, or sensitive field values. Audit stores need access control, retention, integrity protection, and access procedures. Metric labels should be low-cardinality route/action/reason/outcome values; never use user IDs or resource IDs as metric labels.

Useful signals:

- Spikes in `403` responses or object/property denials on a route.
- One actor probing multiple resource IDs or tenants.
- Repeated requests containing server-managed fields or forbidden JSON Patch paths.
- Workloads invoking out-of-baseline actions or using invalid audiences.
- PDP timeouts, policy version mismatches, or missing attributes.
- Unusual spikes in response sizes or export volumes.
- Cached decisions still referencing an old version after role/membership revocation.

## 16. Testing authorization across all three layers

Tests must verify both responses and side effects. A request returning 403 while mutating the database is still a severe vulnerability.

### 16.1. Function authorization tests

- Actor with permission and valid token: action proceeds.
- Actor missing permission: rejected before side effects.
- Token with wrong issuer/audience/expiry: authentication fails before entering policy as a valid actor.
- Role/scope changes: decisions reflect new claims/policies per contract.
- Invoking the same service from REST, queues, and schedulers: every entry point enforces function policy.

### 16.2. Object authorization tests

- Owner acts on their own object.
- Same-tenant user without relationship.
- User belonging to a different tenant.
- Manager accessing an object outside their managed scope.
- Resource state changes between check and update.
- Relationship revoked or ownership transferred.
- Bulk requests containing objects across multiple tenants.

### 16.3. Property authorization tests

- Responses omit unreadable fields, including nested fields.
- Requests sending `role`, `tenantId`, `ownerId`, `verifiedAt` cannot modify those fields.
- Valid fields that the actor lacks write permission for are rejected.
- Requests mixing allowed and denied fields do not cause unintended partial updates.
- JSON Patch paths outside the allowlist are rejected.
- Exports, GraphQL, webhooks, and cached representations obey the same policies.

### 16.4. Integration test example

```java
@Test
void userCannotCancelAnotherTenantsOrder() throws Exception {
    Order order = orderRepository.save(
        Order.open(tenantB, userBob, new BigDecimal("125.00"))
    );

    mockMvc.perform(post("/api/orders/{id}/cancel", order.getId())
            .with(jwt().jwt(jwt -> jwt
                .subject("alice")
                .claim("tenant_id", tenantA.toString()))
                .authorities(new SimpleGrantedAuthority("orders:cancel"))))
        .andExpect(status().isNotFound());

    Order persisted = orderRepository.findById(order.getId()).orElseThrow();
    assertThat(persisted.getStatus()).isEqualTo(OrderStatus.OPEN);
}
```

This illustrative test assumes tenant B objects are concealed, so the contract returns 404; other systems may return 403, provided behavior is consistent. Test JWT configuration must pass through the application's actual actor converter/policy path. Database assertions after the request verify no side effects occurred.

### 16.5. Property-based and mutation tests

Generate combinations of actors, resources, and tenants to assert invariants: a tenant A actor never reads or writes tenant B objects without cross-tenant permission. Mutation tests can alter policy conditions or omit a check to verify whether the test suite catches the regression. This measures test sensitivity rather than replacing policy reviews.

## 17. Designing authorization for a new endpoint

For each endpoint/use case, follow this sequence:

1. Identify the actor: user, service, admin, support, or delegated client.
2. Identify the business action: read, create, update, cancel, approve, refund, export.
3. Identify the resource/object and tenant boundary.
4. List readable properties and writable properties.
5. Choose the policy model: RBAC for functions, ABAC/ReBAC for context/relationships where needed.
6. Identify trusted attribute sources and handling for missing/stale attributes.
7. Place the PEP in the service; use a PDP/local policy evaluator with a clear contract.
8. Query resources within scope; enforce domain invariants inside transactions.
9. Build request/response DTO allowlists and obligations such as masking/auditing.
10. Define caching, async, downstream, and revocation semantics.
11. Write positive/negative tests covering function, object, property, and side effects.
12. Audit policy versions, decisions, and reason codes; monitor denials/anomalies.

### 17.1. Example authorization matrix

| Actor | Action | Resource scope | Read properties | Write properties |
| --- | --- | --- | --- | --- |
| Customer | `order.read` | Own orders within tenant | `id`, `items`, `status`, `total`, `createdAt` | Not applicable. |
| Customer | `order.update` | Own orders in `DRAFT` state | Customer response fields | `deliveryAddress`, `note` per contract. |
| Customer | `order.cancel` | Own orders in `OPEN` state | Summary | Never write state directly; invoke domain command. |
| Support agent | `order.read` | Assigned tickets/tenants | Needed support fields, masked email | Not applicable. |
| Support agent | `order.refund` | Only per approval/ticket and limits | Transaction summary | Execute refund command; never set `paymentStatus` arbitrarily. |
| Payment service | `payment.authorize` | Delegated orders with valid audience | Amount/currency/reference | Payment result via service contract. |
| Security admin | `user.role.change` | Administered tenant/scope | Roles and audit metadata | Roles via workflow with approval/audit. |

The matrix is a starting contract for review. Add state, time, approval, delegation, and domain-specific field conditions for the real system.

## 18. Safe policy rollout and migration

Adding authorization to a live system can break compatibility or unexpectedly deny legitimate consumers. A controlled rollout plan:

- Inventory endpoints, actor types, objects, properties, and existing checks.
- Build an authorization matrix with business owners.
- Add telemetry for current decisions and new policies in shadow mode without logging sensitive data.
- Compare allow/deny differences and review false positives/false negatives.
- Enforce first on internal endpoints or small cohorts.
- Enable enforcement by route/tenant/consumer with a controlled kill switch.
- Monitor denials, PDP latency, policy versions, and side effects.
- Expand rollout once tests and support readiness pass.
- Retire legacy bypasses and update API documentation/contracts.

Shadow mode provides observability only and does not protect data; never treat it as a completed security fix. If an active vulnerability is being exploited, prioritize immediate containment/restriction per incident policy rather than a slow rollout.

## 19. Common architectural mistakes

- **Checking roles only at the gateway:** lacks object ownership or field permissions.
- **Checking only in controllers:** queue workers, schedulers, or internal callers can bypass checks.
- **Using UUIDs instead of authorization:** hard-to-guess IDs do not prevent unauthorized access.
- **Trusting tenant/owner from requests:** attackers can swap context to access other data.
- **Using one DTO for all roles:** responses easily leak fields and requests invite mass assignment.
- **Overly broad roles:** role catalogs explode or grant uncontrollable broad permissions.
- **PDP fail-open:** when the policy service fails, the system defaults to allowing sensitive actions.
- **Caching ALLOW too long:** revoked permissions still allow requests.
- **Checking before updating outside a transaction:** creates TOCTOU race conditions.
- **Arbitrarily forwarding user tokens:** tokens with wrong audiences/scopes are accepted downstream.
- **Trusting internal identity headers:** callers can spoof headers or bypass the gateway.
- **Testing only status codes:** fails to check databases, events, payments, or file side effects.
- **Forgetting async/exports/GraphQL:** secondary data paths fail to enforce the same policy.

## 20. Object, property, and function authorization architecture checklist

- [ ] Function actions are named by business capability with explicit permissions.
- [ ] Object policies verify tenant, owner, relationship, state, and delegation.
- [ ] Property read/write permissions are defined independently, not inferred from object access.
- [ ] Actor context is built from verified identity, immutable, and never populated from request bodies.
- [ ] Workload identity and delegated user identity are distinguished.
- [ ] PEPs are placed in the service/application layer across all entry points.
- [ ] PDPs return decisions/reasons/policy versions; missing context and errors never default to allow.
- [ ] Repository queries are scoped by actor/tenant and load only needed data.
- [ ] Domain invariants and state transitions are enforced inside transactions.
- [ ] Request/response DTOs use allowlists; entities are never bound or serialized directly.
- [ ] JSON Patch, nested objects, lists, bulk actions, exports, and GraphQL enforce matching policies.
- [ ] Async workers verify job identity, scope, and permissions per defined semantics.
- [ ] Downstream services verify caller, audience, and delegated context.
- [ ] Cache keys/TTLs/invalidations reflect subject, resource, action, and policy version.
- [ ] Audits log actor/action/resource/decision/reason/policy version without recording secrets.
- [ ] Positive/negative tests cover function, object, property, and side-effect verification.
- [ ] Policy changes have owners, reviews, versions, regression tests, and rollout plans.

Function authorization determines whether the caller may use a capability; object authorization determines which resources that capability applies to; property authorization determines which data may be read or modified. When these layers are enforced inside services using trustworthy actor contexts, scoped queries, DTO allowlists, versioned policies, and transactions protecting state transitions, an API can maintain a consistent permission model across REST, queues, GraphQL, and service-to-service calls. Authentication establishes identity; service authorization decides which actions are permitted on real data.
