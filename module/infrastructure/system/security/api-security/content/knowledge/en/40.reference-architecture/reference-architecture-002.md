# Authentication, authorization, and policy decision point

A secure API architecture must answer two independent questions: **who is the caller, and is the credential valid?**; **is that caller allowed to perform the specific action on the specific resource in the current context?** The first question belongs to authentication. The second question belongs to authorization.

Authentication typically relies on an identity provider, access token, session, or workload identity. Authorization additionally requires the action, resource, tenant, relationship between actor and object, business state, and environmental attributes. If an API only checks a valid JWT or a role at the gateway, it can still suffer from BOLA, broken function-level authorization, or cross-tenant data exposure.

Reference architectures commonly separate where decisions are enforced from where decisions are made. The **Policy Enforcement Point (PEP)** blocks or allows the request to proceed; the **Policy Decision Point (PDP)** evaluates policies and returns a decision; the **Policy Information Point (PIP)** supplies trustworthy attributes; and the **Policy Administration Point (PAP)** manages and publishes policies. The service that owns the data remains responsible for enforcing the decision immediately before reading or modifying objects.

## 1. Authentication and authorization solve two different problems

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is the caller? | JWT with a valid signature, active session, workload with mTLS identity |
| Function authorization | Is the caller allowed to invoke this function? | Holding `orders:refund` permission to invoke the refund operation |
| Object authorization | Does the caller have permission on this object? | User may read order `ORD-1001` as owner or via an active READ grant |
| Tenant isolation | Are the object and operation within the permitted tenant? | Query returns only orders belonging to the verified tenant |
| Business authorization | Does business state permit the action? | Refund only when payment has been captured and not yet refunded |

A valid JWT only proves the token was issued by a trusted issuer and meets verification conditions. It does not prove the user has access to every object, tenant, or operation. Likewise, a role such as `FINANCE` does not necessarily mean a user can refund every payment.

Keep these decisions as explicit steps in the processing flow. Do not use a single `authenticated` boolean to represent all permissions.

## 2. Overall reference architecture

A typical API flow can be organized as follows:

```mermaid
flowchart LR
    C[Browser / Mobile / Service] --> G[API Gateway / Edge PEP]
    G --> S[Resource Service]
    S --> PEP[Service PEP]
    PEP --> PDP[Policy Decision Point]
    PDP --> PIP[Policy Information Point]
    PDP --> POL[(Versioned Policy Store)]
    PIP --> ID[(Identity / Membership / Relationship data)]
    PIP --> DOM[(Domain attributes / Resource state)]
    S --> DB[(Domain database)]
    PAP[Policy Administration Point] --> POL
    PAP --> AUD[Policy change audit]
    PEP --> LOG[Decision audit / telemetry]
```

Components can be deployed as separate services, in-process libraries, sidecars, or application modules. The diagram represents logical responsibilities; creating a separate microservice for every point is not mandatory.

| Component | Responsibility | Example |
|---|---|---|
| Identity Provider (IdP) | Authenticate users/clients and issue credentials | OAuth 2.0/OIDC authorization server |
| API Gateway / Edge PEP | Reject invalid credentials, route, coarse scope, rate limit | Gateway checks `orders:read` before forwarding |
| Resource Server | Verify tokens or identity assertions intended for the service | Spring Security OAuth2 Resource Server |
| Service PEP | Invoke authorization policy and enforce results close to data | Controller/service authorization interceptor |
| PDP | Evaluate subject-action-resource-context against policy | OPA, Cedar-compatible service, or self-managed policy module |
| PIP | Supply attributes from trusted sources | Tenant membership, object owner, approval state |
| PAP | Author, review, version, and publish policies | Policy repository + approval pipeline |
| Audit/Observability | Record decisions, policy versions, and side effects | Authorization audit events, metrics, and traces |

The gateway can act as an edge PEP, but it does not replace the PEP inside the service. The service knows the specific resource and must protect it whether the request arrives from the gateway, an internal service, a GraphQL resolver, or a worker.

## 3. PEP, PDP, PIP, and PAP

### Policy Enforcement Point (PEP)

The PEP sits on the request execution path. It gathers required context, requests a decision, and enforces the outcome. The PEP should not duplicate full business policies across individual controllers, as rules will diverge and drift.

The PEP can:

- Reject requests missing an identity or function permission.
- Load the resource from an authoritative source and build the authorization input.
- Call the PDP or a versioned in-process policy library.
- Block the request when the PDP returns DENY or fails to provide a valid decision.
- Enforce obligations such as field masking, export limits, or approval requirements.
- Log the audit decision and correlation ID.

### Policy Decision Point (PDP)

The PDP evaluates policies and returns decisions based on structured inputs. The PDP must not trust attributes asserted by the client. It can make accurate decisions only when subject, resource, and context come from verified sources.

Basic decisions typically include:

- `PERMIT`: allow the action within a defined scope and validity period.
- `DENY`: reject.
- `NOT_APPLICABLE`: no matching policy applies; usually treated as deny by the PEP.
- `INDETERMINATE`: unable to decide due to error or unknown data; sensitive operations must fail closed.

The PDP may also return policy ID/version, reason code, obligations, and maximum cache validity. Do not return internal policy details to clients if doing so could reveal rules or data structures.

### Policy Information Point (PIP)

The PIP retrieves attributes from trustworthy sources:

- Identity/IdP: subject, client ID, authentication strength.
- Membership service: which tenant/workspace the user belongs to and membership status.
- Relationship store: owner, member, delegated actor, share grant.
- Domain service/database: order/payment state, classification, region.
- Context provider: time, network trust zone, or verified device posture.

The PIP must define the authoritative source and freshness requirements for each attribute. For instance, `tenant_id` inside a JWT is a snapshot from token issuance time; if a user was just removed from a tenant, the old claim may no longer reflect current membership.

### Policy Administration Point (PAP)

The PAP manages the policy lifecycle:

- Authoring and reviewing policies.
- Versioning and maintaining change history.
- Running static validation and policy tests.
- Requiring appropriate approvals for sensitive policies.
- Publishing signed or checksummed policy bundles.
- Rolling out, rolling back, and auditing who changed what.

Never allow clients or regular users to modify the policies governing their own permissions. Policy administration is a separate control plane requiring strong authentication, separation of duties, and auditing.

## 4. Authorization input must be built from trustworthy data

A decision typically takes the form:

```text
authorize(subject, action, resource, context) -> decision
```

Where:

| Input | Recommended source | Example |
|---|---|---|
| Subject | Verified principal or workload identity | `user-123`, `billing-service` |
| Action | Server-determined route/handler | `orders:cancel` |
| Resource | Object loaded from repository by ID and tenant context | Order `ORD-1001` |
| Tenant | Verified membership/tenant context | `tenant-A` |
| Relationship | PIP/relationship store | owner, assigned agent, share grant |
| Environment | Verified server/network/platform context | authentication assurance, trusted workload |
| Business state | Domain source of truth | `PAID`, `SHIPPED`, `REFUNDED` |

Never use `ownerId`, `tenantId`, `role`, `isAdmin`, `approved`, or `status` from the request body as decision attributes when the server owns those values. The client may supply an object ID to request an operation; the service must load the object and obtain attributes from authoritative sources.

## 5. RBAC, ABAC, and ReBAC can work together

Choosing a single authorization model is not necessary. API systems often combine multiple approaches:

| Model | Based on | Best suited for |
|---|---|---|
| RBAC | Roles assigned to users/services | Relatively stable functional permissions such as `SUPPORT_AGENT` |
| ABAC | Attributes of subject, resource, action, and environment | Conditions based on tenant, classification, amount, region, or state |
| ReBAC | Relationships between subject and resource | Owner, member, assigned user, shared document, project collaborator |
| ACL | List of principals and permissions on an object | Specific sharing permissions on a file or record |

Example invoice read policy:

```text
PERMIT invoices:read if:
  subject has permission invoices:read
  AND subject has active membership in resource.tenant
  AND (subject is owner OR has valid READ grant)
  AND resource.classification does not exceed permitted level
```

RBAC helps manage functional permissions; ABAC/ReBAC constrain objects and context. Checking only the `FINANCE` role is insufficient if a user may only view invoices in their own tenant or shared invoices.

## 6. Decision flow for an API request

A typical processing flow:

1. The gateway applies TLS, routing, rate limits, and edge credential checks.
2. The resource service verifies the token/assertion/workload identity against issuer, audience, signature, and expiry.
3. The PEP determines the action from the endpoint/handler rather than taking an arbitrary action from the body.
4. The service loads the resource by ID and trusted tenant context; do not query globally and return the object before checking permissions.
5. The PIP supplies required membership, relationship, and business attributes.
6. The PDP evaluates the active policy version.
7. The PEP enforces the decision; DENY, NOT_APPLICABLE, or INDETERMINATE must never be treated as PERMIT.
8. If PERMIT includes obligations, the service executes them, such as field masking or approval checks.
9. The service performs side effects under appropriate transactions/locking and records audit logs.
10. Responses contain only permitted data; caches and event propagation preserve the correct tenant/security context.

Do not leave a wide gap between the permission check and the side effect if object state can change. For refunds, transfers, or role changes, re-verify policy and business invariants close to commit time.

## 7. Example policies for reading and canceling orders

An illustrative policy:

```text
POLICY order-read:
  PERMIT subject, action, order IF
    action == "orders:read"
    AND subject.hasPermission("orders:read")
    AND subject.isActiveMember(order.tenantId)
    AND (
      order.ownerSubject == subject.id
      OR relationshipStore.hasGrant(
           subject.id, order.id, "READ")
    )

POLICY order-cancel:
  PERMIT subject, action, order IF
    action == "orders:cancel"
    AND subject.hasPermission("orders:cancel")
    AND subject.isActiveMember(order.tenantId)
    AND order.status IN ["PENDING", "CONFIRMED"]
    AND order.cancelDeadline > now
```

This is pseudocode to illustrate the concept, not the exact syntax of OPA, Cedar, or any specific policy engine. In real implementations, explicitly define how multiple matching policies are combined, deny precedence, missing attributes, and policy versions.

## 8. Fail-closed behavior and combining multiple policies

For sensitive APIs, when the system cannot prove the caller is permitted, the action must not be performed. Common cases include:

- PDP timeout or unreachability.
- PIP unable to fetch required membership/ACL data.
- Missing or indeterminate resource attributes.
- Invalid policy bundle or unloaded policy version.
- Invalid policy bundle signature/checksum.
- Decision expired before the service executes side effects.

`NOT_APPLICABLE` and `INDETERMINATE` states must never automatically convert into allow. Separate fallbacks may be defined for public data or low-risk operations, but never fall back to broader permissions. Reading invoices, exports, refunds, admin actions, and cross-tenant operations should fail closed if policy cannot be verified.

When multiple policies apply, define a combining algorithm. For example, deny-overrides: a single valid DENY rejects the request; PERMIT requires at least one allow and zero denies. For complex policies, document explicit precedence among explicit denies, grants, exceptions, and obligations; never rely on accidental evaluation order.

## 9. Where to place the PDP: embedded, sidecar, or centralized service?

No single deployment model fits every system:

| Deployment model | Advantages | Risks / trade-offs |
|---|---|---|
| Embedded library in service | Low latency, no per-request network call | Requires consistent policy distribution/versioning; different processes may load different policy versions |
| Sidecar/agent near service | Separates policy runtime from business code, local network hop | Extra operational component and bundle/cache synchronization |
| Centralized PDP service | Single evaluation point, easy centralized governance | Network latency, availability bottleneck, and dependency when PDP fails |
| Hybrid | Local policy bundle for stable rules, centralized lookup for high-freshness data | Must clearly define which rules are local vs. online and how consistency is handled |

In high-throughput systems, calling a centralized PDP and multiple PIPs on every API request can introduce latency and new failure modes. Policy bundles can be cached at the service/sidecar, while rapidly changing authorization attributes such as membership or revocation need appropriate freshness. Do not cache allow decisions too long merely to reduce latency.

## 10. Policy decision responses and obligations

The PDP should return structured, auditable results. Example:

```json
{
  "decision": "PERMIT",
  "policyId": "invoice-read-v4",
  "policyVersion": "authz-2026-11-18.2",
  "reasonCode": "OWNER_OR_ACTIVE_GRANT",
  "obligations": [
    {"type": "MASK_FIELDS", "fields": ["internalNotes"]}
  ],
  "validUntil": "2026-11-18T13:55:00Z",
  "decisionId": "dec-8f31"
}
```

The PEP must enforce obligations. If the PDP returns `MASK_FIELDS` and the service ignores it, the allow decision has not been fully enforced. Never silently ignore unknown obligations; deny or handle them according to a safe contract.

`validUntil` is the maximum validity limit for caching a decision, not a guarantee that all business attributes remain valid until that timestamp. For sensitive side effects, resource state may need to be rechecked immediately before commit.

Do not include detailed internal reasons in public responses. The client may receive `403` or `404` per contract; internal audits retain the policy ID/reason code for investigation.

## 11. Spring example: separating PEP and authorization service

In Spring, method security can serve as a convenient PEP for function-level permissions. Object authorization should invoke a dedicated component that receives the verified principal and the resource loaded from the domain repository.

```java
@Service
@RequiredArgsConstructor
class OrderAuthorizationService {
    private final PolicyDecisionClient policyDecisionClient;
    private final OrderAttributeProvider attributeProvider;

    AuthorizationDecision canRead(Jwt principal, Order order) {
        AuthorizationInput input = new AuthorizationInput(
                principal.getSubject(),
                "orders:read",
                ResourceRef.of("order", order.getPublicId()),
                attributeProvider.attributesFor(principal, order));

        PolicyDecision result = policyDecisionClient.evaluate(input);
        return new AuthorizationDecision(
                result.decision() == Decision.PERMIT);
    }
}
```

Controller/service:

```java
@RestController
@RequestMapping("/api/orders")
@RequiredArgsConstructor
class OrderController {
    private final OrderRepository orderRepository;
    private final OrderAuthorizationService authorizationService;

    @GetMapping("/{orderId}")
    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    OrderResponse get(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal Jwt principal) {

        String tenantId = principal.getClaimAsString("tenant_id");
        Order order = orderRepository
                .findByTenantAndPublicId(tenantId, orderId)
                .orElseThrow(OrderNotFoundException::new);

        AuthorizationDecision decision =
                authorizationService.canRead(principal, order);
        if (!decision.isGranted()) {
            throw new AccessDeniedException("Access denied");
        }

        return OrderResponse.from(order);
    }
}
```

This is skeleton code illustrating responsibility boundaries. `PolicyDecisionClient` must implement timeouts, authentication to the PDP, schema validation, decision mapping, and fail-closed behavior. `attributeProvider` must fetch data from trusted sources and never copy sensitive attributes from the request body. The repository should constrain queries by tenant to reduce the chance of loading the wrong object in the first place. `@PreAuthorize` requires method security enabled via `@EnableMethodSecurity`.

If the PDP returns an error or an invalid response, `PolicyDecisionClient` must throw an exception mapped to deny/503 per contract, never defaulting to `granted=true`. If the endpoint performs side effects, recheck business state and permissions per consistency requirements before transaction commit.

## 12. Spring AuthorizationManager and service-layer policy

Spring Security provides `AuthorizationManager` to encapsulate authorization decisions in filters or method security. It can be used for functional rules or to call a policy service when appropriate.

Conceptual example:

```java
@Bean
AuthorizationManager<RequestAuthorizationContext> orderReadPolicy(
        OrderPolicyAuthorizationManager manager) {
    return manager;
}
```

Do not try to cram every object rule into URL matchers if loading objects and checking relationships is required. URL-level rules fit coarse-grained route/method/scope checks. Object-level policies should be invoked in the application service where resource context and appropriate transactions are available.

Avoid calling the PDP multiple times for the same action within a single request when inputs and decisions do not change. At the same time, never reuse a decision for object A on object B or across tenants. Decision cache keys must include every attribute that affects the policy.

## 13. Tenant isolation is a mandatory condition in resource lookups

A common mistake is loading an object by global ID first and hoping the PDP will filter it properly afterward. Constrain the query from the start using the verified tenant context:

```sql
SELECT o.*
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND o.public_id = :requested_order_id;
```

Only then evaluate owner/grant/action. `verified_tenant_id` must come from a trusted principal/membership context and may require checking current membership. Never use a client-sent `tenantId` as an authoritative source.

For list/search/export endpoints, apply tenant/object predicates before pagination and aggregation. Do not return `totalCount`, facets, or autocomplete values that could reveal out-of-scope objects. Across caches, queues, file storage, and signed URLs, preserve tenant namespaces and security context end-to-end.

## 14. Authorization for service-to-service and on-behalf-of

Service identity and user identity are two different actors. When Billing Service calls Order Service, the system must know:

- Which workload is calling?
- Which operations does that service have permission to call?
- Is it acting on behalf of an end user?
- What are the audience, scope, tenant, and lifetime of the delegation?
- Is the resource within the scope authorized for the service/user?

Use mTLS/workload identity or short-lived service tokens to verify the calling service. When user context is required, use token exchange/delegation tokens with dedicated audiences and scopes. Never trust self-asserted `X-User-Id` or `X-Tenant-Id` headers sent by a service unless protected and verified.

Do not grant a service account system-wide permissions simply because it needs to invoke one downstream operation. Scope permissions by service, action, tenant/resource scope, and environment.

## 15. Authorization for queues and background workers

A worker does not pass through the API Gateway at execution time. It needs a trust context with verifiable provenance and its own policies:

- Verify producer/broker workload identity and topic/queue ACLs.
- Validate message schema, version, and event ID.
- Derive actor, tenant, and delegation from trustworthy data.
- Decide whether permissions are snapshotted at enqueue time or rechecked at execution time.
- For sensitive actions, prefer checking current entitlements or using signed authorization grants with explicit scope and expiry.
- Enforce idempotency and audit side effects.

Do not treat messages inside a private queue as automatically trustworthy. Messages can be produced by a compromised producer or replayed from a dead-letter queue. Workers must validate object/tenant scope and business state before side effects.

## 16. Cache, revocation, and policy freshness

Authorization decisions may depend on frequently changing data: a user removed from a tenant, a grant revoked, an account locked, or an object changing owners. Caching allow decisions too long can preserve revoked permissions.

Cache design must define:

- Which subject, action, resource, tenant, environment, and policy version form the cache key.
- Maximum TTL aligned with risk and PIP attribute freshness.
- Invalidation when roles, memberships, grants, owners, or tenant state change.
- Propagation SLA and handling of lost invalidation events.
- Whether workers/async jobs use longer cache lifetimes than synchronous requests.
- Which decisions require online re-checks before side effects.

For refunds, role management, secret access, sensitive data exports, and cross-tenant operations, do not rely on long-lived allow caches. When PIP/PDP is unavailable, sensitive operations must fail closed. Local policy bundles can avoid network dependency for stable rules, but dynamic attributes require separate freshness guarantees.

## 17. Audit and observability for authorization

Authentication logs show how credentials were verified. Authorization audits must record access decisions and side effects.

Useful fields:

| Field | Purpose |
|---|---|
| decision ID | Links PEP, PDP, and audit event |
| subject/service reference | Who performed the action |
| action | `orders:cancel`, `invoices:export` |
| resource reference | Object type and appropriate ID/reference |
| tenant reference | Data scope |
| decision | PERMIT/DENY/INDETERMINATE |
| policy ID/version | Which rule was evaluated |
| reason code | Reason category for investigation |
| obligations applied | Masking, approval, or constraints enforced |
| correlation/trace ID | Connects steps within a request |
| outcome | Success/failure of side effects |

Never log access tokens, refresh tokens, cookies, secrets, or full payloads. Minimize PII in logs and metric labels; use references or pseudonymous identifiers where appropriate. The audit store needs access control, integrity protection, retention, and controlled querying.

Monitor metrics such as authorization allow/deny rates by policy version/action, PDP latency/errors, PIP lookup latency, cache hit/invalidation lag, revocation propagation, and indeterminate decision counts. Do not put high-cardinality raw user/object IDs into metric labels.

## 18. Testing policy as code

Policies require standalone unit tests and integration tests at the PEP:

| Test case | Expected result |
|---|---|
| Owner reads object in active tenant | PERMIT |
| Same-tenant user without ownership/grant | DENY |
| Tenant A user reads tenant B object | DENY |
| User with `orders:read` calls cancel | DENY function permission |
| User with `orders:cancel` but order already shipped | DENY business state |
| Revoked or expired grant | DENY |
| Inactive membership while old JWT claim still unexpired | DENY per freshness policy |
| PDP timeout/invalid response | Fail closed for sensitive operations |
| Invalid policy bundle signature | Refuse to load policy bundle |
| Unknown obligation | Never silently ignore |
| Cached decision from tenant A queried for tenant B | Cache miss/deny; never reuse |
| Queue worker runs after entitlement revoked | Re-check or use valid snapshot per policy |
| Service account with wrong audience | DENY |
| Client sends fake `tenantId`/`ownerId` | Does not alter authoritative authorization input |

Policy unit tests should cover both allow and deny matrices, boundary conditions, missing attributes, expired grants, and conflicts. Integration tests must prove the PEP actually enforces the decision, not merely that the PDP returns the right boolean.

## 19. Policy rollout and controlled changes

New policies can be run in shadow mode before enforcement:

1. Version the policy bundle.
2. Run test matrices against fixture data.
3. Shadow-evaluate requests with verified context; the old policy still governs the response.
4. Analyze allow/deny deltas and fix incorrect data or policies.
5. Canary on a narrow scope of tenants/actions/services.
6. Monitor decisions, latency, revocation, and audits.
7. Enforce broadly after approval.
8. Roll back only to a reviewed policy version; never resurrect revoked grants.

Do not automatically turn shadow ALLOW results into new permissions. Differences must undergo owner/security review. For cross-tenant allow bugs, halt rollout and contain immediately; do not wait for the canary window to finish.

## 20. Anti-patterns in PDP architecture

- **PDP only receives user ID and action:** lacks resource/tenant/context and therefore cannot decide object permissions.
- **PIP trusts the request body:** attackers can assert arbitrary owners, tenants, or classifications.
- **Gateway as the sole PEP:** services, workers, or direct paths can bypass it.
- **Allow on PDP error:** turns an availability failure into an authorization bypass.
- **Context-less policy cache:** decisions for one user/object/tenant get reused for another.
- **Duplicated policy across multiple services:** implementations diverge and become hard to audit.
- **One overly broad role:** functional permissions get confused with access to all objects.
- **PDP performs side effects:** mixes decision logic with business transactions, making consistency hard to control.
- **Unversioned policies:** impossible to determine which rules evaluated a historical request.
- **Workers trust messages blindly:** unverified queue metadata treated as identity/delegation.

The PDP should decide based on clear inputs; the PEP enforces; the domain service executes business logic. Policies should not send emails, issue refunds, or write to databases as side effects outside controlled transactions.

## 21. Architecture checklist

- [ ] Authentication and authorization are modeled as two distinct steps.
- [ ] Gateway acts as a coarse-grained PEP; services have PEPs close to data and business logic.
- [ ] Services verify tokens/assertions/workload identities against issuer, audience, expiry, and trust contracts.
- [ ] Authorization inputs include subject, action, resource, and context from trustworthy sources.
- [ ] PIP has authoritative sources and freshness policies for membership, relationships, and domain attributes.
- [ ] PDP returns decisions with explicit policy ID/version, reason code, and obligations.
- [ ] PAP versions, reviews, tests, signs, and audits policy changes.
- [ ] RBAC is combined with ABAC/ReBAC/ACL when object and tenant scoping is required.
- [ ] NOT_APPLICABLE/INDETERMINATE/PDP errors are never converted to allow for sensitive operations.
- [ ] Combining algorithms and deny precedence are explicitly defined.
- [ ] Decision cache keys include all policy-affecting attributes; TTL/invalidation is appropriate.
- [ ] Revocations and membership changes have propagation SLAs; sensitive side effects re-check as needed.
- [ ] Service-to-service calls and async workers verify workload/delegation context.
- [ ] Audits log decisions and policy versions without storing credentials or sensitive payloads.
- [ ] Policies have allow/deny matrices, PEP integration tests, shadow evaluation, and canary rollouts.
- [ ] Rollbacks never revive revoked grants or tokens.

## Conclusion

Authentication, authorization, and PDP architecture must cleanly separate identity verification, policy decision-making, and decision enforcement. The gateway serves as an edge PEP; each service must maintain a PEP close to its resources and business logic. The PDP evaluates subject-action-resource-context, the PIP supplies trustworthy attributes, and the PAP manages versioned, audited policies. Combining RBAC with ABAC/ReBAC, tenant-scoped lookups, fail-closed decision handling, freshness-aware caching/revocation, and policy-as-code testing ensures access control is enforced consistently across REST, service-to-service calls, and workers. A PERMIT decision is meaningful only when the PEP enforces all obligations and the service re-verifies business invariants before side effects.
