# Object, property, function, and tenant authorization checklist

In the `SECURITY_API_SECURITY` module, authorization must be enforced per operation, object, field, and tenant. A user logging in successfully only confirms the principal; it does not prove the principal may invoke every function, read every resource, or view every field. An endpoint may check roles correctly yet still suffer from BOLA/IDOR by failing to check ownership; query the right object yet still expose internal fields; or check tenant scope in the controller while missing exports, caches, or background workers.

Use this checklist before deploying an API or modifying policies. It helps development and operations teams verify that authorization layers are designed, enforced, tested, and observed throughout the entire request lifecycle. Apply this checklist per operation and actual data flow, not solely by controller name or HTTP route.

## 1. Distinguish the four authorization layers

| Layer | Question | Example check |
|---|---|---|
| Function authorization | Can the principal perform this action? | Customer cannot issue refunds or grant roles |
| Object authorization | Does the principal have access to this specific object? | User A cannot read User B's order |
| Property authorization | Which fields can the principal read/write? | Customer cannot modify `tenantId`, `ownerId`, `role` |
| Tenant authorization | Is the request within a verified tenant scope? | Tenant A cannot access Tenant B's data |

These layers complement each other. `hasAuthority("orders:read")` may prove a principal can invoke the order-reading function, but it does not prove a specific order belongs to them. Correct object authorization is still insufficient if the response serializes `internalNote` or a mutation binds `isAdmin`.

### 1.1. Function authorization

Function authorization checks the action or operation. Policies may depend on roles, scopes, permissions, relationships, resource state, or a combination of conditions. Role names should not substitute for granular policies: `ADMIN` within one tenant is not automatically a platform administrator or authorized to access other tenants.

### 1.2. Object authorization

Object authorization checks the relationship between the principal and the resource being accessed. The relationship may be owner, member, assignee, project collaborator, delegated support scope, or a specific sharing rule. Do not rely on hard-to-guess IDs; UUIDs do not replace authorization.

### 1.3. Property authorization

Property authorization controls which fields may be read or written. For writes, use per-operation DTO/command allowlists and guard server-managed fields. For reads, use permission-scoped response projections/DTOs rather than returning persistence entities and hoping the client hides sensitive fields.

### 1.4. Tenant authorization

Tenant authorization binds every query and side effect to a verified tenant context. Tenant context is typically derived from the principal/token or server-controlled workload mapping. A `tenantId` in the path, query, header, or body is merely input to validate against, never proof of access rights.

## 2. Pre-deployment checklist

### 2.1. Operation inventory and classification

- [ ] Each operation has a stable `operationId` or function name, method/path/version, and owner.
- [ ] All REST endpoints, GraphQL queries/mutations/resolvers, RPCs, webhooks, exports/downloads, async commands, and internal adapters capable of invoking the same business logic are listed.
- [ ] Principal types are identified: user, partner client, service workload, operator, or anonymous.
- [ ] Exposure is defined: public, partner, internal, admin plane, and deployment environment.
- [ ] Returned and modified data are classified: public, internal, confidential, or restricted.
- [ ] Object types, parent/child relationships, and tenant ownership are listed.
- [ ] Side effects are listed: database writes, queue publishes, payments, email/SMS, exports, file access, or outbound HTTP.
- [ ] Legacy versions, route aliases, and alternate entry points invoking the same logic are identified.

Do not conclude an operation is safe simply because it lacks a public controller. A worker, GraphQL resolver, or internal endpoint may access the same objects and must enforce matching policies.

### 2.2. Write clear policies before writing code

For each operation, answer:

1. Which principals are allowed to invoke the action?
2. Which permissions/scopes does the principal need?
3. Which resources fall within the principal's scope?
4. Which fields are readable and which are writable?
5. Where is the tenant derived from and how is the tenant-resource relationship verified?
6. Are there exceptions such as shared resources, delegated access, or support access?
7. Are permissions checked at enqueue time or execution time?
8. How does the system behave when context is missing, the policy store fails, or relationships cannot be established?

Document policies in a reviewable format, for example:

```text
Operation: orders.refund
Principal: authenticated user with orders:refund
Tenant: derived from verified principal context
Object: order must belong to an account the principal may manage
State: order must be paid and refundable
Property: amount/currency are derived from stored order; caller cannot override
Side effect: one refund per idempotency key; audit event required
Default: deny when permission, tenant or ownership cannot be established
```

Policies must state both allow and deny conditions. Avoid vague statements like "admin only" without specifying which tenant the admin belongs to, which object types they govern, and which actions they may perform.

## 3. Function authorization checklist

### 3.1. Permissions bound to specific operations

- [ ] Each operation has a dedicated permission/action or documented mapping.
- [ ] Read, create, update, delete, export, approve, refund, and admin permissions are separated by risk.
- [ ] Mutation rights are never inferred from read rights.
- [ ] Broad roles are not reused across all endpoints where business logic demands fine-grained separation.
- [ ] Permissions are enforced server-side; hiding UI buttons on the frontend is UX only.
- [ ] Default is deny when no explicit rule matches.
- [ ] Public endpoints are explicitly declared and return only intended data.
- [ ] Platform/admin privileges are separated from per-tenant admin privileges.
- [ ] Service-to-service operations verify workload identity, audience, and scopes.

### 3.2. Business state and separation of duties

Having a permission does not mean the action is always valid. For instance, the creator of a payment cannot approve their own payment under dual-control rules; a user with `orders:write` still cannot transition an order from `CANCELLED` to `SHIPPED`.

- [ ] Actions are validated against the current state of the resource.
- [ ] Approvals, maker-checker, and separation of duties are enforced server-side.
- [ ] `approvedBy`, `createdBy`, or roles in request bodies are never trusted.
- [ ] Race conditions between authorization checks and updates are prevented via transactions, version checks, or atomic conditional updates.
- [ ] Permission revocation takes effect per defined semantics; permission caches have explicit TTLs/invalidation.

### 3.3. Protect alternate invocation paths

- [ ] Both controller and service entry points enforce appropriate policies; internal callers do not bypass policies simply by skipping HTTP controllers.
- [ ] GraphQL resolvers check permissions on fields/mutations exposing sensitive data.
- [ ] RPC/gRPC methods enforce matching authentication and authorization.
- [ ] Webhook consumers verify signatures/producer identities and integration permissions.
- [ ] Background jobs verify actor/delegation context or service permissions per business semantics.
- [ ] Admin/Actuator/diagnostic endpoints have dedicated policies and are never left open solely because they sit on an internal network.

## 4. Object authorization checklist

### 4.1. Load objects within principal scope

- [ ] Object queries include owner/tenant/relationship predicates rather than fetching by ID and risking missed permission checks.
- [ ] Repository methods express scope explicitly, such as `findByIdAndTenantId` or membership-based queries.
- [ ] Object authorization applies to GET, PATCH, DELETE, export, download, search, list, and bulk operations.
- [ ] Nested resources validate parent-to-child relationships rather than merely verifying the child ID exists.
- [ ] Shared resources have clear policies for sharers, recipients, expiration, and allowed actions.
- [ ] Archived/soft-deleted or special-state resources still obey policy.
- [ ] When concealing object existence, responses for out-of-scope and nonexistent objects do not create unnecessary oracles.

Example scoped query:

```java
public Optional<Order> findVisibleOrder(UUID orderId, UUID tenantId) {
    return orderRepository.findByIdAndTenantId(orderId, tenantId);
}
```

This pattern reduces the risk of forgetting the tenant predicate. If access depends on more complex membership or delegated rules, queries/repositories must encode those relationships rather than relying solely on tenant ID.

### 4.2. IDs are not authorization

- [ ] UUIDs, ULIDs, or unpredictable IDs are never treated as authorization controls.
- [ ] Knowing an object ID never grants access by itself.
- [ ] IDs in paths, queries, bodies, and nested arrays are all scope-checked.
- [ ] Owner/tenant are never inferred from ID prefixes or formats unless it is a verified and documented mechanism.
- [ ] Lists of IDs/resources are not returned in ways that allow out-of-scope enumeration.

### 4.3. Bulk, search, pagination, and export

These paths easily miss object authorization because one request spans multiple objects or dynamic queries.

- [ ] Every object in a bulk request is authorized; not just the first item.
- [ ] Atomic behavior is clearly defined: reject the entire batch on any unauthorized item, or return partial results per a clear contract without leaking out-of-scope objects.
- [ ] Search/list queries apply tenant/relationship predicates before pagination and aggregation.
- [ ] Counts, facets, sorting, and filters do not disclose the existence of out-of-scope objects.
- [ ] Exports/reports are authorized across both the dataset and exported fields.
- [ ] Download/file endpoints verify owner/tenant on both metadata and object storage keys.
- [ ] Signed URLs are scoped to a specific method, object, and expiry; pre-signed URLs do not replace authorization across arbitrary objects.
- [ ] Pagination cursors cannot be manipulated to cross into another tenant or query scope.

### 4.4. Race conditions and time-of-check/time-of-use (TOCTOU)

- [ ] Ownership/membership relationships are checked in the same transaction or guarded via versioning/conditional updates where necessary.
- [ ] Never authorize against a stale object snapshot and then update a different object using a caller-supplied ID.
- [ ] For concurrently revocable permissions, define semantics and required linearization points.
- [ ] Side effects are triggered only after policy and business state are verified; never enqueue first and check permissions later.

## 5. Property authorization checklist

### 5.1. Write allowlists

- [ ] Request DTOs contain only fields the caller is permitted to modify.
- [ ] Server-managed fields such as `id`, `tenantId`, `ownerId`, `createdBy`, `role`, `status`, `isVerified`, and `riskScore` cannot be freely bound.
- [ ] DTO-to-entity mapping uses an explicit allowlist; requests are never bound directly onto persistence entities.
- [ ] Unknown fields are rejected or handled per a clear contract; sensitive fields are never silently accepted.
- [ ] Fields editable only in specific states or by specific roles have explicit rules.
- [ ] Nested DTOs/lists also enforce allowlists and object authorization.
- [ ] PATCH semantics distinguish absent fields, `null`, and new values.
- [ ] Read-only fields cannot be altered via JSON Merge Patch, form binding, or alternate content types.

Example safe DTO:

```java
public record UpdateProfileRequest(
    @NotBlank @Size(max = 80) String displayName,
    @Size(max = 300) String biography
) {}
```

The service updates only permitted fields:

```java
profile.changeDisplayName(request.displayName());
profile.changeBiography(request.biography());
```

Do not use `BeanUtils.copyProperties(request, entity)` or unallowlisted auto-mappers if DTOs could carry fields beyond the caller's privileges.

### 5.2. Read allowlists

- [ ] Response DTOs/projections include only fields permitted for the principal and operation.
- [ ] JPA entities or default object graphs are never serialized directly.
- [ ] Internal fields such as `internalNote`, credential metadata, fraud signals, private contacts, or admin flags are stripped per policy.
- [ ] Nested fields and relationship collections are filtered according to their own permissions.
- [ ] GraphQL field resolvers check property access when schemas expose sensitive fields.
- [ ] Errors, debug info, and metadata headers do not disclose hidden fields.
- [ ] Field visibility does not rely on hiding UI components on the frontend.

### 5.3. State-dependent field permissions

A principal may be allowed to read a field during one workflow stage but not after a state transition, or allowed to update `shippingAddress` but not `paymentStatus`. Policies must specify field/action/state rules rather than relying purely on generic roles.

## 6. Tenant isolation checklist

### 6.1. Trusted source of tenant context

- [ ] Tenant context is derived from the verified principal/token or server-side workload mapping.
- [ ] `tenantId` in body, query, path, or headers is never trusted as proof of authorization.
- [ ] If a request includes a tenant ID to select a workspace, the server verifies the principal is a member or delegated into that tenant.
- [ ] Client identity is verified before mapping to a tenant; self-asserted `X-Client-Id` or `X-Tenant-Id` headers are never trusted.
- [ ] Platform operators/cross-tenant support hold dedicated permissions with clear scope, reason, and auditing.
- [ ] Tenant context is propagated explicitly across application boundaries, transactions, and async messages.

### 6.2. All data access is tenant-scoped

- [ ] Read/write/delete queries enforce tenant predicates or relationship policies.
- [ ] Unique constraints/indexes include tenant keys when uniqueness is per-tenant.
- [ ] Foreign keys/relationships prevent linking to another tenant's resources outside sharing rules.
- [ ] Search indexes, analytics, data warehouses, and read replicas preserve tenant scoping.
- [ ] Cache keys include tenant scope and every dimension affecting authorization.
- [ ] Object storage paths/keys and signed URLs are bound to tenant/resource.
- [ ] Exports, reports, bulk imports, and background jobs preserve tenant scope from creation to completion.
- [ ] Database migrations/backfills never misassign tenants or leave rows un-tenanted outside policy.

### 6.3. Tenant context in caches

Caches can leak data even when database queries are right. If Tenant A's response is cached under a key containing only `/orders/123`, Tenant B could receive Tenant A's response due to key collision.

- [ ] Cache keys include tenant and all permission dimensions affecting the output.
- [ ] Caches never key on unverified user-supplied tenant IDs.
- [ ] Cache invalidation handles changes to membership, roles, ownership, and field visibility.
- [ ] Shared caches never mix public/private responses or principals with different scopes.
- [ ] CDNs/reverse proxies never cache responses containing private data as public content.
- [ ] Negative/authorization decision caches have appropriate TTLs and invalidation; stale allow/deny decisions are not retained after policy updates.

### 6.4. Tenant context in async processing

- [ ] Messages/commands have clear schemas and tenant references, yet consumers do not trust tenant fields solely because they appear in payloads.
- [ ] Producer identity/ACLs are verified and authorized to publish for that tenant.
- [ ] Consumers verify tenant-resource relationships before reading/writing.
- [ ] Sensitive commands re-check permissions/state at execution time per contract.
- [ ] Retries, DLQs, and redrives preserve original tenant/message references and prevent operators from altering them to bypass policy.
- [ ] Scheduled jobs/service accounts carry specific tenant scopes rather than broad platform rights unless required.

## 7. Authorization enforcement architectures

No single mechanism fits every application. Combine method security, policy services, query scoping, and database defense in depth.

### 7.1. Spring Security method authorization

Example function permission:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderView getOrder(UUID orderId) {
    // Object/tenant authorization must still be enforced.
}
```

This annotation only checks authorities on the principal. It does not automatically verify whether the object belongs to the principal's tenant or which fields may be returned.

### 7.2. Object and tenant scope in services/repositories

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderView getOrder(UUID orderId, CurrentPrincipal principal) {
    Order order = orderRepository
        .findByIdAndTenantId(orderId, principal.tenantId())
        .orElseThrow(ResourceNotFoundException::new);

    orderAuthorization.requireCanRead(principal, order);
    return orderMapper.toView(order, principal);
}
```

This example shows function permission, tenant-scoped lookup, object policy, and response mapping as distinct steps. `CurrentPrincipal` must originate from the verified security context, never constructed from a request DTO.

### 7.3. Centralized policy service

When policies grow complex, create services with explicit methods such as `requireCanReadOrder`, `requireCanRefundInvoice`, or `visibleDocumentsFor`. Avoid generic helpers taking `String action`, `Object resource` that rely on reflection or default-allow unrecognized actions.

A policy service should have:

- Typed inputs and verified principals.
- Deny-by-default outcomes.
- Stable error/decision codes.
- A test matrix across principals, actions, resources, and tenants.
- No reading of tenant from request bodies.
- No side effects.

### 7.4. Database row-level security (RLS)

Row-level security (RLS) provides defense in depth so the database rejects queries lacking proper tenant context. However, RLS does not replace application-level function/property authorization and requires careful connection-pool management.

- [ ] Session/transaction context is set from verified principals, never unchecked input.
- [ ] Context is safely reset/cleared when connections return to the pool.
- [ ] Application roles cannot bypass RLS outside design intent.
- [ ] Migrations, background workers, and admin jobs have dedicated policies and tight scopes.
- [ ] Cross-tenant queries are tested using the exact database role deployed in production.

Do not enable RLS and assume every access path is safe. Superusers, table owners, or roles with `BYPASSRLS` can bypass policies depending on the database and configuration.

## 8. Special data and flow checklists

### 8.1. GraphQL and nested resolvers

- [ ] Every query/mutation enforces function authorization.
- [ ] Resolvers check object scope at every relationship edge, not just the root query.
- [ ] DataLoader/cache keys include tenant/principal scope when results depend on permissions.
- [ ] Sensitive fields enforce property authorization.
- [ ] Depth/complexity/batch limits are enforced alongside authorization.
- [ ] Introspection/schema does not leak information beyond policy if the endpoint needs restriction.

### 8.2. File upload, download, and signed URLs

- [ ] Upload targets and metadata belong to the verified tenant/resource.
- [ ] Downloads check object authorization before issuing URLs or streaming files.
- [ ] Signed URLs bind specific objects, methods, content types, and short expirations.
- [ ] URLs cannot be reused to access other objects or persist beyond policy limits after revocation.
- [ ] File scanning/processing workers preserve tenant context and do not trust caller-modified object keys.

### 8.3. Search, reports, and exports

- [ ] Filter/sort/search fields cannot query outside tenant scope.
- [ ] Aggregates/counts/facets do not disclose other tenants' data.
- [ ] Report snapshots have explicit tenant and permission scopes.
- [ ] Exports contain only permitted fields; generated files have proper ACLs and retention.
- [ ] Result downloads re-verify user/tenant or use short-lived signed URLs per policy.

### 8.4. Webhooks and service-to-service

- [ ] Webhook signatures are verified against the raw body per provider contract.
- [ ] Events map to registered tenants/integrations; self-reported tenant fields are not trusted.
- [ ] Replay/deduplication and event ordering are controlled.
- [ ] Service-to-service calls use mTLS/workload identity or specific token audiences/scopes.
- [ ] Services do not receive broad platform permissions merely by sharing a network.
- [ ] Delegated user context is verified and cannot escalate roles via messages/headers.

## 9. Authorization testing checklist

Security tests must prioritize negative cases and verify both responses and side effects.

### 9.1. Principal × action × object matrix

Prepare fixtures with at least two tenants, two users, one support principal, and one service principal. For each operation, verify:

- [ ] Anonymous callers are rejected on authenticated operations.
- [ ] Authenticated principals lacking function permissions are rejected.
- [ ] User A accessing User B's object is rejected.
- [ ] Tenant A accessing Tenant B's object is rejected.
- [ ] Users with read permission but without update/delete/export permission are rejected.
- [ ] Tenant-scoped admin roles do not grant platform privileges.
- [ ] Support/delegated access works only within granted scope, duration, and reason.
- [ ] Service principals can only invoke granted operations and tenants.

### 9.2. Property matrix

- [ ] Permitted writable fields update properly.
- [ ] Server-managed fields cannot be mass assigned.
- [ ] Sensitive fields never appear in responses for unprivileged principals.
- [ ] Nested objects/arrays cannot bypass allowlists.
- [ ] PATCH distinguishes absent/null/value per contract.
- [ ] Error messages do not echo rejected values.

### 9.3. Bypass path testing

- [ ] Swap object IDs in path, query, body, and nested lists.
- [ ] Invoke the same action through legacy API versions, aliases, GraphQL, RPC, and internal routes.
- [ ] Call bulk operations containing one out-of-scope ID mixed among valid IDs.
- [ ] Test cache hits after switching tenant/principal/permissions.
- [ ] Replay messages/webhooks and redrive DLQs.
- [ ] Call direct service routes when architecture mandates a gateway-only network path.

### 9.4. Verify zero side effects

When a request is rejected:

- [ ] Database rows remain unchanged.
- [ ] No unauthorized outbox/business events or queue messages are created.
- [ ] No payment/email/SMS/provider calls are made.
- [ ] No exports/files/signed URLs are generated.
- [ ] Caches are not updated with out-of-scope data.
- [ ] Security audit events are logged per policy without containing secrets.

Never assert only `403` or `404`. An endpoint might return an error after already enqueuing a job or calling an external provider.

### 9.5. Summary test matrix

| Layer | Positive test | Negative test |
|---|---|---|
| Function | Correct permission invokes action | Missing scope/role is rejected |
| Object | Owner/member reads permitted object | Swapped ID to out-of-scope object is rejected |
| Property write | Allowlisted fields update | `tenantId`, `role`, `ownerId` remain unchanged |
| Property read | Authorized fields appear | Internal/restricted fields are hidden |
| Tenant | Tenant member accesses own tenant data | Forged tenant ID or other tenant's resource is rejected |
| Cache | Cache hit within same scope | Responses are not reused across tenants/principals |
| Async | Worker processes valid command | Invalid producer/tenant/actor is rejected |
| Version | Active version enforces policy | Legacy routes cannot bypass controls |
| Side effect | Valid action produces exact outcome | Denied/duplicate requests cause no unauthorized side effects |

## 10. Spring Boot Test example for object and tenant authorization

The example below illustrates testing across two tenants. Fixtures, JWT converters, and repositories belong to the actual application.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationTest {
    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;
    @Autowired OrderFixtures fixtures;

    @Test
    void userCannotReadAnotherTenantsOrder() throws Exception {
        UUID tenantA = UUID.randomUUID();
        UUID tenantB = UUID.randomUUID();
        Order orderB = fixtures.createOrder(tenantB);

        mvc.perform(get("/v1/orders/{id}", orderB.getId())
                .with(jwt()
                    .jwt(token -> token.claim("tenant_id", tenantA.toString()))
                    .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isNotFound());
    }

    @Test
    void deniedMutationDoesNotChangeOrder() throws Exception {
        UUID tenantA = UUID.randomUUID();
        UUID tenantB = UUID.randomUUID();
        Order orderB = fixtures.createOrder(tenantB);
        String originalStatus = orderB.getStatus();

        mvc.perform(patch("/v1/orders/{id}", orderB.getId())
                .with(jwt()
                    .jwt(token -> token.claim("tenant_id", tenantA.toString()))
                    .authorities(new SimpleGrantedAuthority("SCOPE_orders:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""{"status":"CANCELLED"}"""))
            .andExpect(status().isNotFound());

        assertThat(orders.findById(orderB.getId()).orElseThrow().getStatus())
            .isEqualTo(originalStatus);
    }
}
```

In this example, Spring Security Test's `jwt()` creates a mocked authentication context; it does not verify JWT signatures, issuer, audience, or JWKS. Separate integration tests are required for token verification. Returning `404` assumes the API conceals cross-tenant object existence; if the contract uses `403`, what matters is that no data or side effects leak.

## 11. Production deployment and configuration checklist

### 11.1. Spring Security and route coverage

- [ ] Every `SecurityFilterChain` has explicit matchers, chain ordering is verified, and no route falls into an unintended permissive chain.
- [ ] Requests matching no explicit policy are denied or require authentication by design.
- [ ] Method security is enabled when using `@PreAuthorize`/`@PostAuthorize`.
- [ ] Proxies/gateways do not rewrite paths in ways that bypass security matchers.
- [ ] CORS is never treated as authentication or authorization.
- [ ] CSRF remains enabled for cookie/session-based flows per the threat model.
- [ ] Management/Actuator/admin endpoints have dedicated filter chains and network exposure.

### 11.2. Identity and permission configuration

- [ ] JWT issuer, audience, signature algorithms, expiry, and key rotation are properly configured.
- [ ] Scope/role mapping does not inadvertently escalate privileges via claim-name collisions or default converters.
- [ ] Clients/service accounts hold only necessary grants.
- [ ] Credential revocation/rotation has clear semantics and propagation times.
- [ ] Permission caches have TTLs/invalidation and do not hold stale privileges indefinitely.
- [ ] Emergency deny/disable policies have owners, auditing, and expiry/review.

### 11.3. Database and cache

- [ ] Application DB roles use least privilege; APIs never run as superuser.
- [ ] Tenant predicates are appropriately indexed so performance workarounds never skip scoping.
- [ ] Unique constraints/foreign keys reflect tenant relationships.
- [ ] RLS (if used) is tested with production-like roles and connection pools.
- [ ] Cache keys and invalidation preserve tenant/principal permission scope.
- [ ] Search indexes, replicas, report stores, and object storage maintain equivalent isolation.

### 11.4. Async and service-to-service

- [ ] Broker ACLs restrict producers/consumers by topic/queue.
- [ ] Message schemas and tenant/actor context are verified.
- [ ] Workers enforce policy authorization at the appropriate execution boundary.
- [ ] Retries/DLQs/redrives never bypass authorization or expiry.
- [ ] Workload identity/mTLS/token audience are verified at service boundaries.
- [ ] Network policies block unauthorized direct access; network location never replaces identity.

### 11.5. Deployment artifacts and rollout

- [ ] Security configs are packaged/versioned alongside artifacts or config digests.
- [ ] No debug profiles, permissive matchers, or test credentials exist in production.
- [ ] Route inventory matches gateway, application, GraphQL/RPC, and deployed listeners.
- [ ] Canary tests cover both valid and invalid principals per high-risk tenant/operation.
- [ ] Batched rollout monitors 401/403/404, cross-tenant denials, error rates, and side effects.
- [ ] Rollback does not reintroduce versions/configs missing authorization checks.
- [ ] Exceptions/temporary bypasses have owners, scope, compensating controls, and expiry.

## 12. Post-deployment monitoring and auditing

Authorization must be observable without logging secrets or leaking data.

- [ ] Emit events for permission changes, role grants/revocations, cross-tenant denials, support access, and privileged operations.
- [ ] Log operation ID, policy decision code, principal category, and resource type per data classification.
- [ ] Never log access tokens, cookies, raw payloads, or sensitive fields.
- [ ] Track spikes in `401/403/404` by operation/client category and verified tenant scope.
- [ ] Monitor access denials on cross-tenant objects, bulk/exports, and legacy versions.
- [ ] Track cache hits and authorization policy versions when investigating stale permissions.
- [ ] Alert when legacy API versions or uninventoried routes continue receiving traffic.
- [ ] Audit support/admin access with actor, reason, scope, and timestamp.
- [ ] Metrics use bounded-cardinality dimensions; never use raw user/resource IDs as labels.
- [ ] Log/audit stores enforce access control, retention, integrity, and review.

Not every `403` is an incident; legitimate users occasionally try out-of-bounds actions. Alerts should rely on baselines, operation sensitivity, frequency, enumeration patterns, and correlated signals.

## 13. Release gate: non-negotiable criteria

A release may proceed when tests/evidence prove the following conditions:

1. No protected operation allows anonymous or under-privileged access.
2. Zero cross-user/cross-tenant reads or writes exist in the test matrix.
3. Server-managed fields cannot be mass assigned; sensitive fields are never returned to unauthorized principals.
4. Search, bulk, export, cache, file, and async paths uphold identical authorization invariants.
5. Rejected requests produce zero business side effects.
6. Active API versions/aliases do not bypass newer policies.
7. Database/cache/broker/workload identities follow least privilege.
8. Monitoring/auditing can detect privilege changes and anomalous access.
9. Zero unresolved critical/high findings or unapproved exceptions lacking owners/expiries remain.
10. Evidence ties directly to the exact commit, artifact digest, and deployed configuration.

If an invariant cannot be verified, do not mark the release gate passed simply because unit tests or scanners are green. Explicitly document unverified scope, risk, and the decision of the authorized approver.

## 14. Common implementation mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Checking only roles in controllers | Other objects/tenants remain accessible | Function + object + tenant policies |
| Trusting hard-to-guess UUIDs | BOLA/IDOR still exists | Verify principal-resource relationship |
| Taking tenant from body/headers | Callers choose arbitrary tenants | Use verified tenant context |
| Using entities as request/response models | Mass assignment and excessive data exposure | DTO/projection allowlists |
| Checking objects only on GET | PATCH/DELETE/export/bulk are missed | Enforce policies across all operations and adapters |
| Checking permissions then updating non-atomically | TOCTOU/race conditions | Transactions/conditional updates |
| Cache keys missing tenant | Cross-tenant data leakage | Scope cache keys/invalidation |
| Workers trusting tenant inside messages | Cross-tenant background actions | Producer identity + consumer policy |
| Gateway as sole authorization layer | Direct route bypasses | Service boundaries and network policies |
| Testing only HTTP status codes | Side effects still happen | Assert database, queues, and providers |
| Overly broad admin roles | Privilege escalation and large blast radius | Granular permission/action scopes |
| Ignoring legacy versions | Legacy endpoints become bypasses | Security parity and sunset |

## 15. Final checklist before enabling traffic

### Function

- [ ] Operations have explicit permissions/actions and default deny.
- [ ] Read/write/delete/export/approve/refund/admin permissions are properly separated.
- [ ] Business state, approvals, and separation of duties are checked.
- [ ] All adapters (REST, GraphQL, RPC, webhooks, workers) enforce matching policies.

### Object

- [ ] Objects are queried within owner/tenant/relationship scope.
- [ ] IDs are never treated as permissions.
- [ ] Nested, bulk, list/search, pagination, export, and download paths are checked.
- [ ] Race/TOCTOU conditions and resource states are handled.

### Property

- [ ] Write DTOs are allowlists; server-managed fields cannot be modified.
- [ ] Read DTOs/projections return only permitted fields.
- [ ] Nested fields and PATCH semantics are verified.
- [ ] Errors/logs never echo rejected values or sensitive fields.

### Tenant

- [ ] Tenant context comes from verified principals/workloads.
- [ ] All data stores, caches, searches, files, exports, and async paths preserve tenant scope.
- [ ] Shared/delegated access has clear rules and auditing.
- [ ] Caller-supplied tenant IDs cannot expand access.

### Testing and deployment

- [ ] Negative tests cover principal/action/object/field/tenant.
- [ ] Tests prove denied requests produce zero side effects.
- [ ] Security parity holds across active versions/aliases.
- [ ] Spring Security chains, gateway, database, cache, and broker configs are verified.
- [ ] Canary and monitoring have guardrails/alerts.
- [ ] Release evidence ties to deployed artifacts/configs.

## Conclusion

Secure authorization requires simultaneously controlling functions, objects, properties, and tenants. Function permissions govern whether a principal can invoke an action; object policies govern which resources are in scope; property policies govern which fields can be read or written; tenant isolation binds every data path to a verified tenant context. Apply these rules across REST, GraphQL, RPC, caches, exports, files, queues, and workers; test negative cases alongside side effects; and verify actual runtime configurations before enabling traffic. A release meets standards only when no secondary path bypasses these invariants.
