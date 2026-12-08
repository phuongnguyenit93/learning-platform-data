# Resource authorization — Checking permissions on the right resource

## 1. Access to a function does not mean access to every resource

**Resource authorization** is determining whether a subject is allowed to perform a specific action on a specific resource, in the current context.

For example, someone who can view purchase orders may not view orders from another department. Someone allowed to read an order may not edit prices or approve it. A reviewer with permissions in tenant A does not automatically have permissions on orders belonging to tenant B.

This lesson belongs to the **Authorization Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is protecting business rules against unauthorized operations, tampering with critical data, bypassing approvals, and duplicate requests. Resource-level authorization must coordinate with business invariants, state machines, transactions, and idempotency.

Consider the API:

```http
POST /projects/{projectId}/purchase-orders/{orderId}/approve
```

Checking `hasRole("REVIEWER")` only indicates that the caller may use a category of functionality. The backend must also verify:

- The order exists in the right tenant and actually belongs to the project in the path.
- The caller has a relationship or grant permitting `APPROVE` on that specific order.
- The permission/grant still complies with policy at decision time.
- Business conditions such as source state, independent approver, and limits still hold.
- The command is not executed again merely because the client retries.

OWASP calls manipulating out-of-scope objects via their IDs Broken Object Level Authorization, commonly abbreviated BOLA. UUID-formatted IDs can also be exploited; knowing or guessing an ID is not proof of access permission. [OWASP API1: Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

## 2. Subject, action, resource, and context model

A decision can be represented as a function:

```text
authorize(subject, action, resource, context)
    -> ALLOW or DENY, along with basis and constraints to enforce.
```

| Component | Example | Authoritative source |
| --- | --- | --- |
| Subject | Authenticated principal, authorized service | Verified authentication mechanism and trusted identity context |
| Action | `READ`, `EDIT_DRAFT`, `APPROVE`, `EXPORT` | Backend operation being processed; never accept an arbitrary permission flag from the client |
| Resource | Specific purchase order with tenant, project, requester, version | Authoritative server/database data |
| Relationship | Requester, assigned reviewer, shared recipient | System-managed relationship/grant data |
| Context | Active tenant, time, authentication level, policy version | Values verified per policy |

The client provides an ID to **select** the resource it wants to act on. The client has no authority to define which tenant owns that resource or whether the caller owns it.

For instance, a request body containing `owner_id`, `tenant_id`, `is_admin = true`, or `can_approve = true` does not make those attributes true. The backend must retrieve owner, tenant, and permissions from authoritative sources.

### 2.1. Combining roles with relationships and attributes

- RBAC supports functional permissions such as being allowed to use the approval feature.
- Object relationships determine which orders this person is the requester or reviewer for.
- Resource and context attributes add conditions such as tenant, sensitivity, amount, or grant expiration.

A practical policy can use all three. There is no need to pick a single model label and ignore the remaining business facts.

### 2.2. Deny by default and enforce consistently

If there is no explicit allow rule for the current action/resource, deny. New actions, new resource types, or insufficient permission data must never fall into a default-allow branch.

Rules must also apply across every entry path producing the same action: REST, GraphQL, admin UI, batch, jobs, and internal services. OWASP recommends deny by default and checking permissions on every request, rather than relying only on whether the UI displays a feature. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 3. Write per-action policies before writing endpoints

Suppose the system has tenants, projects, and purchase orders. Illustrative policy:

| Action | Resource permission/relationship | Additional conditions or limits |
| --- | --- | --- |
| `READ` | Active tenant member and requester, actively assigned reviewer, or direct read grant | Return only fields permitted to be viewed |
| `EDIT_DRAFT` | Active tenant member, permitted to edit own requests, and requester of the order | Order is in `DRAFT`; edit only allowed field set |
| `APPROVE` | Active tenant member with approval capability and reviewer assignment on the order | Check state, independence, content version, limit, and time if policy requires |
| `EXPORT` | Export permission with specific scope | Each resource must lie within permitted export/read scope; exported data uses appropriate projection |
| `SHARE` | Permission to manage sharing on the resource | Must not grant actions or durations exceeding delegable authority |
| `CREATE_ORDER` | Create permission in target project/collection | Server sets tenant and creator; validate referenced resources |

In this example, a `READ` grant does not imply an `APPROVE` grant. Draft-editing permission does not include editing `tenant_id`, requester, approval state, or authoritative total amount.

Another system's policy might allow auditors to read a broader set of resources. Even then, auditor permission must have clear scope—such as one tenant or project—rather than turning into system-wide read access from a generic role string.

### 3.1. Resource permission and business invariants must both hold

This can be expressed as:

```text
Accept a new approval
    = has APPROVE permission on the exact order
    AND state/version/content are valid
    AND business invariants are satisfied
    AND the write executes consistently under concurrency.
```

Some systems place state or limits in the authorization policy; others place them in domain rules. Code organization may vary, but there must be no gap where one layer assumes another checked it while in reality neither did.

Returning `ALLOW` does not mean bypassing the state machine or transactions. Likewise, a technically valid state transition must still be blocked if the caller lacks permission on the object.

## 4. Tenants, parent/child resources, and client-supplied IDs

### 4.1. Selected tenant must be verified

A user may belong to multiple tenants and choose an active tenant in the URL or header. The chosen value is still untrusted input requiring verification:

1. Authenticate principal from a trusted source.
2. Verify principal is allowed to operate in the selected tenant.
3. Query the resource within that tenant.
4. Check action permission on the resource itself.

Do not simply read `X-Tenant-Id` and treat it as an authenticated scope. Also do not assume a JWT containing user identity implies every tenant ID in a request is valid.

### 4.2. Path relationships must match real data

With a path like:

```text
/projects/P1/purchase-orders/O2/attachments/A3
```

The backend must check that O2 actually belongs to P1 and A3 actually belongs to O2 within the right tenant. Checking permission on P1 and then loading A3 by an independent ID can expose attachments belonging to other resources.

The query loading the order can constrain all of them together:

```sql
SELECT o.*
FROM purchase_order o
WHERE o.tenant_id = :verified_tenant_id
  AND o.project_id = :project_id
  AND o.id = :order_id;
```

This query verifies ID scope and hierarchy. It **does not by itself prove** the caller may read or approve the order if policy also requires owner, assignment, or grant.

At the schema level, composite foreign keys like `(tenant_id, project_id)` help prevent an order from referencing a project in another tenant. Data integrity constraints and principal authorization are complementary requirements.

### 4.3. Every referenced ID can be a point requiring authorization

Not only URL IDs matter. The body may contain `supplier_id`, `budget_account_id`, `attachment_id`, template IDs, or a list of orders to act on.

For instance, creating an order in a valid project while attaching a budget account from another department can still be business abuse. The backend must check permission to use the referenced resource and validity of the relationship, not merely whether the ID exists.

Similarly, cloning requires read permission on the source and create permission on the target. Moving a resource to another project requires appropriate permissions on both source and destination, plus assessing impacts on sharing permissions and history.

## 5. Authorization checks for single-item reads and lists

### 5.1. Two common organizational patterns

**Authorization-scoped queries:** the repository receives verified principal, action, and scope, returning only permitted resources. This fits list endpoints and many read paths.

**Load internally then check:** the application service fetches needed data within tenant scope, evaluates policy, and only then returns data or applies effects. This helps when policy is complex or locking for writes is needed.

In the second approach, the loaded entity remains internal data not yet cleared for release. Do not serialize it, dump it in full logs, or send it elsewhere before checking permissions. Function names like `findById` should never be implicitly assumed to mean “already authorized”.

### 5.2. Example of a permission-scoped list query

Suppose we have tables:

- `purchase_order`: orders with tenant, project, and requester.
- `tenant_membership`: whether the principal is still a tenant member.
- `reviewer_assignment`: active reviewer assignment on an order.
- `resource_grant`: direct grant for a principal, action, and resource, with expiration/revocation.

The query below expresses the example's `READ` policy:

```sql
SELECT o.id, o.project_id, o.state,
       o.total_minor_units, o.currency
FROM purchase_order o
WHERE o.tenant_id = :verified_tenant_id
  AND o.project_id = :project_id
  AND EXISTS (
      SELECT 1
      FROM tenant_membership tm
      WHERE tm.tenant_id = o.tenant_id
        AND tm.principal_id = :trusted_principal_id
        AND tm.state = 'ACTIVE'
  )
  AND (
      o.requester_principal_id = :trusted_principal_id
      OR EXISTS (
          SELECT 1
          FROM reviewer_assignment a
          WHERE a.tenant_id = o.tenant_id
            AND a.order_id = o.id
            AND a.principal_id = :trusted_principal_id
            AND a.active = true
      )
      OR EXISTS (
          SELECT 1
          FROM resource_grant g
          WHERE g.tenant_id = o.tenant_id
            AND g.resource_type = 'PURCHASE_ORDER'
            AND g.resource_id = o.id
            AND g.principal_id = :trusted_principal_id
            AND g.action = 'READ'
            AND g.revoked_at IS NULL
            AND g.valid_from <= :authorization_at
            AND (
                g.valid_until IS NULL
                OR :authorization_at < g.valid_until
            )
      )
  )
  AND (:after_id IS NULL OR o.id > :after_id)
ORDER BY o.id
LIMIT :page_size;
```

`:trusted_principal_id` comes from authentication; tenant has been selected/verified; `authorization_at` is authoritative server time per policy, not client-declared time. Page size is bounded. Parameters are bound, never concatenated into SQL strings from input.

In this policy, requesters or reviewers must still hold active tenant membership. `OR` branches are grouped inside mandatory tenant/membership conditions. Writing it wrongly as `tenant = T AND owner = U OR reviewer = U` lets the reviewer branch escape the tenant condition.

This is a query example, not a complete schema or program. Other grants, inherited permissions, explicit denies, and resource states—if supported—must be modeled consistently; do not add an unscoped `OR admin` branch.

### 5.3. Filter before pagination and aggregation

Do not load a page containing everyone's resources and filter permissions in Java. That breaks pagination, leaks totals, and causes user pages to appear short even when authorized records exist further ahead.

`COUNT`, search, dashboards, reports, and exports must apply corresponding permission scopes. Totals or counts of forbidden resources can still be sensitive data even without returning individual rows.

A cursor is only positional information, not an access permit. Each subsequent page fetch must still verify current subject, tenant, and permissions per policy. Do not let arbitrary cursor or sort/filter parameters open paths to read forbidden attributes.

If list queries and single-item checks use two separate policy implementations, mechanisms are needed to maintain equivalence and cross-test them. One path returning fewer items causes functional bugs; one path returning more causes vulnerabilities.

## 6. Property-level permissions and returned data

### 6.1. Reading an object does not mean reading every field

A reviewer may need to see the total amount but must not see internal investigation notes. A requester may edit draft content but must not set `approved_by`, `approval_state`, or `tenant_id`.

OWASP distinguishes permissions on object properties from permissions on the object itself; exposing sensitive fields or permitting unauthorized field updates are both risks requiring control. [OWASP API3: Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

Apply intentional DTOs and projections:

```java
public record EditDraftCommand(
    UUID orderId,
    long expectedVersion,
    List<RequestedLine> lines,
    String requesterComment
) {}
```

The command expresses only data allowed to be proposed for change. Authoritative unit prices, totals, tenant, creator, and approval state are determined by the server or changed through separate actions.

If business rules allow manual price overrides, that must be an explicitly defined permission/condition, not an accidental side effect of binding all JSON fields into an entity.

### 6.2. Constraints attached to decisions must be enforced

Policy may return `ALLOW` accompanied by requirements to hide certain fields, allow downloading only redacted copies, or cap export scope. Response-building services must enforce those constraints.

If a caller merely reads a boolean `allowed` and serializes the whole entity, returned constraints have no effect. Use projection-discriminated result types or mapping layers requiring the authorization decision to reduce omissions.

Do not share the same response cache between someone with full read rights and someone limited to a redacted view. Hiding a field name in the UI provides no protection if the API still returns that field.

## 7. Authorization checks on write paths and transaction boundaries

### 7.1. Avoid checking one snapshot and writing another

The following flow has a gap:

```java
authorization.requireApprove(actor, orderRepository.findById(id));

// Data or permissions may change between the two steps.
orderRepository.approveWithoutVersionCheck(id);
```

If tenant, assignment, amount, or data version changes, the write may rely on an authorization decision that no longer applies. Moreover, separating the authorization check from the state update easily causes audits to misrepresent what was actually approved.

In a single-database model, keep transactions short, lock the resource being modified, read authoritative facts, and perform conditional writes. Related permission tables need consistency guarantees matching the system's permission revocation policy.

### 7.2. Java skeleton for order approval

The example uses Spring `TransactionTemplate`; repositories, resolvers, and policies are illustrative contracts, not a complete runnable program ready to copy and execute.

```java
public ApprovalReceipt approve(ApproveOrderCommand cmd, TrustedActor actor) {
    return transactions.execute(tx -> {
        VerifiedTenant tenant = tenantAccess.requireActiveMembership(
            actor, cmd.selectedTenantId());

        PurchaseOrder order = orders.lockByTenantAndProject(
            tenant.id(), cmd.projectId(), cmd.orderId());

        ResourceRights rights = rightsResolver.currentRights(
            actor, tenant, order);

        // Allow reading historical outcomes only per current read permission.
        resourcePolicy.require(Action.READ, actor, order, rights);

        IdempotencyClaim claim = idempotency.claim(
            tenant.id(), actor.principalId(), "APPROVE_ORDER",
            cmd.idempotencyKey(), fingerprints.approveOrder(cmd));

        if (claim.isCompleted()) {
            return claim.originalReceipt();
        }

        resourcePolicy.require(Action.APPROVE, actor, order, rights);
        businessRules.requireApprovable(actor, order, rights);

        if (order.version() != cmd.expectedVersion()) {
            throw new StaleOrderException();
        }

        int changed = orders.approveIfPendingVersionMatches(
            tenant.id(), order.id(), order.version(), actor.principalId());

        if (changed != 1) {
            throw new ConcurrentOrderChangeException();
        }

        ApprovalReceipt receipt = audit.appendApproval(
            order, actor, rights.policyVersion(), rights.evidence());

        outbox.appendApprovalCommitted(receipt);
        idempotency.complete(claim, receipt);
        return receipt;
    });
}
```

Key points to get right:

- `selectedTenantId`, project ID, and order ID are selection requests, not proof of permission. `requireActiveMembership` and tenant/project queries must verify them.
- `lockByTenantAndProject` only loads an order with matching hierarchy internally. `resourcePolicy` must still check the specific action on the object; a tenant-scoped lookup alone does not do that.
- `currentRights` fetches assignments/grants/memberships and needed facts from authoritative sources. It never uses a body-supplied `canApprove`.
- `APPROVE` differs from `READ`. `businessRules` also checks source state, server content, limits, and maker–checker independence per policy.
- Idempotency binds tenant, principal, action, and a fingerprint of resource/version plus meaningful business data. Same key with a swapped order or payload must never return a wrong receipt.
- Audit, outbox, state, and idempotency result share the transaction. Return success only once the transaction finishes; persistence exceptions must not be swallowed.

In the example policy, the order's reviewer can read the order, so checking `READ` before replay fits. If a system has write-only actions where the actor cannot read the whole resource, define a separate receipt-reading permission rather than mechanically copying `READ`.

### 7.3. Update statements still need tenant, state, and version

```sql
UPDATE purchase_order
SET state = 'APPROVED',
    version = version + 1,
    approved_by = :trusted_principal_id
WHERE tenant_id = :verified_tenant_id
  AND id = :order_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version;
```

Checking the affected row count is mandatory. This SQL protects certain concurrency conditions; it does not check all assignments or resource permissions on its own; it belongs to the authorized protocol above.

Locking an order row does not automatically lock external grants or directories. If business requirements demand permission revocation take effect atomically with actions, shared serialization on permission data, version/fencing checked at write time, or an equivalent protocol is required. If delayed permission snapshots are accepted, define and test that window instead of promising instant revocation.

### 7.4. Never reuse an ALLOW decision beyond its scope

A decision for principal P, action `READ`, resource O1, tenant T1, and permission version V cannot be used for `APPROVE`, O2, or tenant T2.

If wrapping an authorized resource in an internal wrapper, the wrapper must preserve explicit action/context scope and lifecycle. A session-level boolean `authorized = true` cannot replace resource-level authorization.

## 8. Commonly missed access paths

### 8.1. Create, clone, ownership transfer, and sharing

Creation has no existing object to check an owner on, yet it has a target collection/project and referenced objects. Check create permission at the target; the server sets creator/tenant, and acting-on-behalf-of creation must be a controlled action.

Changing owner, moving tenant/project, or sharing can alter the entire scope of who is allowed access. They require dedicated actions, permissions on source/target, and proper atomic updates. Do not let a requester perform them through a mass-assigned field in a description-editing API.

### 8.2. Batch and bulk actions

Given a list of IDs, check every resource or run an equivalent scoped query. Do not take the permission from the first ID and apply it to the whole batch.

Pick an explicit contract:

- All valid means execute everything within a defined atomic scope.
- Or allow partial results, with independent authorization and outcome per item.

Do not commit effects on several items only to discover the last resource is unauthorized when the API promises all-or-nothing. For forbidden resources, partial responses must not leak information outside permitted visibility.

### 8.3. Files, thumbnails, and download URLs

Attachments, thumbnails, previews, metadata, and `HEAD` endpoints can carry sensitive information. Permission to read the order page is insufficient if the file download route fetches blobs by ID without verifying proper relationships/permissions.

If signed URLs are used, issuing a URL must verify permission on the exact file/action and bound duration/scope. Anyone holding the URL may gain access according to the chosen capability model. Links without online revocation checks usually do not invalidate immediately when account permissions change; pick a model matching the risk.

### 8.4. GraphQL, WebSockets, and resolver caches

A shared GraphQL endpoint does not automatically enforce permissions on every node or child field. Shared resolvers or business layers must preserve principal/tenant/action when fetching data.

For subscriptions or long-lived connections, permission at handshake time is not automatically sufficient for all data pushed later. Define policies to re-check when emitting data or when permissions change.

Caches used in resolvers, loaders, or responses must also maintain proper scoping. Data loaded for an authorized user must not be served to another user merely because the same resource ID is used as the cache key.

### 8.5. Background jobs and internal services

Checking permission when enqueueing a job is not automatically sufficient when the job runs later. Determine whether the job runs under its own service authority or on behalf of a user, its assigned scope, and required permission freshness.

Do not trust `requested_by` in an unauthenticated message as reliable identity. A broadly privileged service must not become an instrument executing arbitrary actions forwarded by clients through an intermediary endpoint. It must verify intent and delegation scope before exercising its authority.

## 9. Caching, permission revocation, and decision freshness

Permission caches reduce queries, yet a stale `ALLOW` cache can permit actions after a user is removed from a tenant or a grant is revoked.

Depending on policy, cache keys may need:

```text
principal + tenant + action + resource type/id
    + relevant attribute/permission versions
    + policy version + context affecting the outcome.
```

No single key structure fits all systems. If read permissions also depend on projection, authentication level, or time, those factors must be handled as well. TTL must not exceed the validity window allowed by policy; never put raw access tokens into cache keys or logs.

Invalidation and TTL help control staleness, but do not inherently provide atomic revocation guarantees. Sensitive flows may need to re-read authority sources or verify versions at write time. Data caches and authorization caches also have distinct lifecycles.

HTTP conditional requests like `If-None-Match` must still be authorized before returning resource-related responses. Do not return `304` or cached results as a shortcut bypassing current permissions.

When the policy engine or facts source is unavailable, operations must follow defined rules. For the sensitive actions in this lesson, lacking sufficient authorization evidence must result in denial or a non-executing error, never switching to `ALLOW` to “keep the system running”.

## 10. Row-Level Security and defense-in-depth layers

Database RLS can reinforce row isolation by tenant or principal. It helps when many queries touch the same table, though it does not automatically define every business action or field-level permission.

In PostgreSQL, when row security is enabled with no permissive policy, normal row access defaults to deny. However, superusers and roles with `BYPASSRLS` bypass RLS; table owners also bypass it unless mechanisms like `FORCE ROW LEVEL SECURITY` are applied. [PostgreSQL: Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

When deploying, verify that the application's runtime role is actually subject to policies and check how multiple policies combine. An overly broad permissive policy combined disjunctively can widen results beyond intent.

If the application uses a shared database account and passes tenant via a session setting, trusted code must set that context with clear transaction/connection lifecycles so it does not leak to the next request in a connection pool. It does not defend against all forms of SQL injection if the same account can alter the setting without control.

RLS also does not replace `APPROVE` checks, price-editing restrictions, maker–checker rules, audits, or idempotency. Use layered defenses with clear responsibilities, and test using the actual production database role rather than only an owner account.

## 11. Responses, audits, and investigability

### 11.1. Do not turn authorization errors into data-probing channels

API contracts may choose responses that do not distinguish nonexistent resources from unauthorized ones. Pick a consistent mapping aligned with business requirements; avoid messages like “this order belongs to tenant B, owner X” for unauthorized callers.

Not only response bodies can leak data. Counts, filenames, download redirects, foreign-key error messages, or user-accessible logs also need review.

### 11.2. Record authorization basis sufficient for investigation

An appropriate audit record may contain:

```text
acting principal/service and verified tenant
action, resource type/id, and relevant version
ALLOW/DENY outcome, reason code, and policy version
assignment/grant reference or permission evidence version
request/correlation/command ID and decision timestamp
```

Do not log full tokens, secrets, sensitive payloads, or every object field merely to explain a denial. Audit read access must also follow appropriate data scopes.

Distinguish denied events from committed business events. If a transaction rolls back, an appropriate mechanism is needed to persist attempt records; conversely, never let a success audit persist independently before the business transaction actually commits.

Monitor principals probing multiple out-of-scope resource IDs, multiple tenants, forbidden actions, or rarely used secondary endpoints. A single denial may just be an outdated client or user mistake; evaluate alongside frequency and context.

## 12. Testing permissions with a subject–resource–action matrix

Create test fixtures with distinct subjects:

- U1: requester of O1 in tenant T1, project P1.
- U2: reviewer assigned to O1 in T1.
- U3: member of T1 with no relationship/grant on O1.
- U4: reviewer in tenant T2.
- U5: holds direct `READ` grant on O1, no `APPROVE`.
- U6: admin scoped to T1, with no implicit rights in T2.

Baseline matrix per the example policy:

| Subject vs O1 | Read | Edit draft | Approve |
| --- | --- | --- | --- |
| U1 requester | Permit appropriate fields | Only if permitted to edit and in draft | Deny if violating independence rule |
| U2 assigned reviewer | Permit appropriate fields | Cannot edit on own | Only if holding capability and invariants pass |
| U3 same tenant, no relation | Deny | Deny | Deny |
| U4 different tenant | Deny | Deny | Deny |
| U5 read grant only | Permit fields per grant | Deny | Deny |
| U6 T1 admin | Per defined admin rights | Per defined action/scope | Does not implicitly bypass invariants |

Test scenarios to expand upon:

| Scenario | What must be verified |
| --- | --- |
| Replace order ID with another person's ID in same tenant | Shared role or membership does not grant object access |
| Replace tenant/project ID while keeping order ID | Parent/child relationships and scope are checked |
| Valid UUID without permission | Unpredictable IDs are not treated as authorization |
| Has read permission then invokes approve/delete action | Permissions are checked per action |
| Injects tenant, owner, state, approved-by, or authoritative price | No mass assignment or privilege escalation via fields |
| Reads attachment/thumbnail/metadata by direct ID | Cannot bypass resource permissions and relationships |
| List, count, search, and export | No rows, fields, or totals leaked outside scope |
| Batch mixing permitted and forbidden IDs | Matches atomic/partial contract with no unauthorized effects |
| Grant expired, revoked, or membership removed | Behavior matches freshness and cache guarantees |
| Assignment changes concurrently with write | Does not use facts outside chosen consistency level |
| Permission revoked before job executes | Checked per job identity/scope and execution policy |
| Retries another user/tenant's key | No receipt leakage or duplicate execution |
| Same key but swapped resource/action | Conflict rejected, never reuses ALLOW result |
| Cache, conditional GET, or resolver shared between two users | Never serves one user's data/projection to another |
| Policy engine fails or action undefined | No business effect from a default-allow branch |
| Runs queries under real database role with RLS | Isolation not bypassed by owner/BYPASSRLS or pool context |

For denied operations, check both the response and that the database, outbox, and external effects remain free of unauthorized mutations. For concurrency, use real transactions/connections to create contention rather than sequentially invoking a pure policy function.

The tables and code skeletons in this lesson are design documentation. They are not executed as a complete application and do not replace integration testing of the actual system.

## 13. Applied exercise

Design permissions for a feature that moves a purchase order with attachments from project A to project B while preserving some shared users.

1. Which actions/permissions does the subject need on the order, source project, and target project?
2. Which data verifies tenant, owner, and attachment relationships?
3. Which old grants remain valid, and which must be revoked or reviewed after the move?
4. How do list/count/export queries across both projects change after commit?
5. How do you prevent a user from moving an order into a scope they manage to unlock approval permission?
6. If membership or grants change mid-move, what consistency level does the system guarantee?
7. How are idempotency, audits, and caches bound to principal, action, resource, and version?

A sound design must specify who can do what on which resource, based on authoritative data and at what point in time. Resource authorization is effective when the same rules apply across read paths, write paths, child resources, and background tasks, while remaining consistent with the business state and content actually used.
