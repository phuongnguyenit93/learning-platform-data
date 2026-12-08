# Cross tenant denial — Denying access outside tenant scope

## 1. Denying the wrong tenant is a system invariant

**Cross tenant denial** is the system's rejection of operations that step outside the tenant scope a principal has been permitted to use for the current operation. Denial must protect data reads, data writes, and business side effects, not merely return an error code on the main API.

A tenant here is a domain of data ownership and management, such as a customer organization. A person may be permitted to participate in multiple tenants, yet that does not let requests freely mix resources across tenants.

This lesson belongs to the **Tenant Isolation** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The focus is preserving exact organizational boundaries when enforcing business rules: never misreading orders, altering prices, linking data, approving, or returning retry results from another tenant.

Example:

- U1 is a reviewer in tenant A.
- Order O-B belongs to tenant B.
- U1 learns O-B's ID through some channel and calls the approve API in context A.
- The backend must not expose O-B on read, change state, record an approval decision, or emit a business outbox record for O-B.

A denied request may generate an appropriate security attempt record for investigation. What must be prevented is data or business side effects crossing the boundary, not forbidding all technical traces of the attempt.

For typical tenant-scoped paths in the example:

```text
Tenant of the resource being used
    must equal the server-verified tenant context.

Right tenant
    still requires checking action permissions on the exact object.
```

OWASP considers a verified tenant context and enforced isolation boundaries foundational to multi-tenant application protection; a client-supplied tenant ID is merely a selection requiring verification, not proof of authorization. [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

## 2. Distinguishing wrong-tenant access from valid multi-tenant access

### 2.1. Multi-tenant users still need explicit context selection

Suppose U2 holds valid memberships in both A and B. In a request that selected A, the repository must not fail to find an ID in A and then automatically search B.

If U2 needs to work in B, they must execute the operation in a verified context B, with the corresponding permissions in B. The system must not infer that all memberships of the same principal form an unrestricted global scope.

If a token is issued for a fixed tenant, a client-sent header must not override that tenant. If the system allows flexible tenant selection, the resolver must verify the selection against identity and appropriate membership/service authorization.

### 2.2. Tenant administrator differs from platform administrator

Tenant A's administrator role does not automatically grant permission to read or edit tenant B. The word `ADMIN` alone is insufficient to define scope.

Platform support operations genuinely requiring multiple tenants must have their own execution path, separate identity/permissions, allowed tenant set, and separate audits. Do not add `OR isAdmin` to every tenant-scoped query and call it an administrative exception.

### 2.3. Resources do not always belong to a single tenant

| Resource type | Example | How to handle |
| --- | --- | --- |
| Tenant-owned | Orders, approval decisions, customer attachments | Bound to owning tenant and authorized context |
| Global/public by design | Public currency code catalog | Dedicated policy, do not invent a fake tenant just to pass middleware |
| Controlled sharing | Documents for guests or partners | Grant/capability and access context with clear semantics |
| Platform control plane | Authorized support or migration tasks | Privileged operation with specific scope, not used as ordinary path |

Guests may be granted access to a tenant-owned resource under a designed workflow. That is no reason to omit tenant checks for all resources. The SQL/Java examples in this lesson apply to tenant-owned data in a shared-table model.

## 3. Establishing tenant context from authoritative evidence

### 3.1. Selectors and verified contexts have different responsibilities

A tenant ID may appear in a subdomain, URL, header, or selection field. Those values merely ask the system to select a context unless already verified and bound properly by a trusted mechanism.

A sound flow:

```mermaid
flowchart TD
    A[Authenticate principal or service] --> B[Read tenant selector]
    B --> C[Verify membership or authorization scope]
    C --> D[Create verified tenant context]
    D --> E[Query and write within tenant scope]
    E --> F[Check action permissions and business invariants]
    C -->|Insufficient evidence| G[Deny, do not fall back scope]
```

If multiple selector sources exist, the contract must define how they are reconciled. For instance, if the URL selects A while the body declares B, reject the conflicting input instead of letting each layer choose a different value.

Business commands typically do not need to let clients edit an entity's `tenant_id`. The tenant is set from the verified context, while the DTO contains only fields permitted for proposed changes.

### 3.2. Use an immutable context and propagate lifecycle properly

An internal type such as `VerifiedTenantContext` can be used, constructed only by a trusted resolver. It holds the selected tenant, principal, and needed evidence references, and must not be bound directly from JSON.

Passing the context explicitly into repositories/services avoids confusion with arbitrary UUIDs. If using a thread/request-bound context, set and clean it up properly across exceptions, retries, and transitions to async processing.

A worker handling message A then message B on the same thread must not retain context A. Likewise, a connection pool returning a connection must not let the next request inherit the previous request's tenant.

### 3.3. Missing context must lead to non-execution

Cases requiring safe handling:

- No selector on an endpoint requiring a tenant context.
- Invalid selector or conflict with bound evidence.
- Principal lacks permission to operate in the selected tenant.
- Membership/authorization source is untrusted or fails the freshness required by policy.

Do not fall back to a default tenant, the user's first tenant, or unscoped queries when the resolver fails. Valid global endpoints have their own operation class; they are not created by treating a missing context as “system-wide.”

## 4. Denying at query boundaries and data relationships

### 4.1. Full identity can be tenant plus local ID

If IDs are only unique within each tenant, a resource is identified by the `(tenant_id, id)` pair. Two tenants can both have local ID `order-42` representing two distinct orders.

Even when the system uses globally unique UUIDs, queries still require a tenant boundary or equivalent isolation mechanism. Hard-to-guess UUIDs do not replace authorization; BOLA still happens when a client swaps an ID and the backend fails to check object permissions. [OWASP API1: Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

```sql
SELECT o.*
FROM purchase_order o
WHERE o.tenant_id = :verified_tenant_id
  AND o.project_id = :project_id
  AND o.id = :order_id;
```

If there is no result in scope, handle it as resource unavailable per API contract. Do not additionally call `findByIdGlobally()` to look it up in another tenant for the client.

### 4.2. All joins and parent/child relationships must preserve tenant

With a URL containing project, order, and attachment, the entire chain must match:

```sql
SELECT a.id, a.storage_key
FROM order_attachment a
JOIN purchase_order o
  ON o.tenant_id = a.tenant_id
 AND o.id = a.order_id
WHERE a.tenant_id = :verified_tenant_id
  AND a.id = :attachment_id
  AND o.id = :order_id
  AND o.project_id = :project_id;
```

Checking only project A and then loading the attachment by independent ID can still fetch a file from the wrong tenant or wrong parent. Only the query above protects the relationship; read permissions on the file/order and projections must still be checked per policy.

### 4.3. Schema support for preventing cross-links

```sql
CREATE TABLE tenant_project (
    tenant_id  uuid NOT NULL,
    id         uuid NOT NULL,
    name       text NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE purchase_order (
    tenant_id               uuid NOT NULL,
    id                      uuid NOT NULL,
    project_id              uuid NOT NULL,
    requester_principal_id  uuid NOT NULL,
    state                   varchar(32) NOT NULL,
    version                 bigint NOT NULL DEFAULT 0,
    total_minor_units       bigint NOT NULL,
    currency                char(3) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES tenant_project (tenant_id, id),
    CHECK (version >= 0 AND total_minor_units >= 0)
);

CREATE TABLE order_attachment (
    tenant_id    uuid NOT NULL,
    id           uuid NOT NULL,
    order_id     uuid NOT NULL,
    storage_key  text NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id)
);
```

This is an illustrative core; memberships, assignments, audits, and detailed state machines are separate components. Composite foreign keys prevent a row claiming tenant A from referencing a parent existing only in B using the same key group.

Constraints do not prove the caller has permission on A. The `storage_key` field must also be server-managed and bound to the right-tenant object locator; foreign keys do not know the actual contents in object storage.

### 4.4. Creations and reference IDs also need boundaries

The backend sets the new order's tenant from context, checks creation permission on the target project, and verifies references such as suppliers, budgets, or attachments according to resource classification.

Tenant-owned references must lie within the valid scope. References to global catalogs have dedicated policies. Do not accept another `tenant_id` in the body and create a row that is schema-valid yet outside the caller's authority.

Transferring tenants is a special operation that can affect history, grants, files, and relationships. Do not allow editing tenant via routine order-info patch APIs.

## 5. Java skeleton for denying before producing business side effects

The example uses Spring's `TransactionTemplate` and a shared-table database. Repositories/policies are illustrative contracts, not a complete program ready to copy and run.

```java
public ApprovalReceipt approve(
        TrustedActor actor,
        UUID selectedTenantId,
        ApproveOrderCommand cmd) {

    return transactions.execute(tx -> {
        VerifiedTenantContext tenant = tenantContexts.resolveForAction(
            actor, selectedTenantId, Action.APPROVE_ORDER);

        // If using setting-based RLS, context is bound to this exact transaction.
        tenantDatabase.bindToCurrentTransaction(tenant);

        PurchaseOrder order = orders.lockByTenantAndProject(
            tenant, cmd.projectId(), cmd.orderId())
            .orElseThrow(ResourceUnavailableException::new);

        tenant.requireOwns(order.tenantId());
        resourceAuthorization.require(
            actor, tenant, Action.READ_ORDER, order);

        IdempotencyClaim claim = idempotency.claim(
            tenant.id(), actor.principalId(), "APPROVE_ORDER",
            cmd.idempotencyKey(), fingerprints.approveOrder(cmd));

        if (claim.isCompleted()) {
            return claim.originalReceipt();
        }

        resourceAuthorization.require(
            actor, tenant, Action.APPROVE_ORDER, order);
        approvalRules.requireIndependentAndApprovable(actor, order, cmd);

        int changed = orders.approveIfPendingVersionMatches(
            tenant, cmd.projectId(), order.id(),
            cmd.expectedVersion(), actor.principalId());

        if (changed != 1) {
            throw new ConcurrentOrderChangeException();
        }

        ApprovalReceipt receipt = audit.appendApproved(
            tenant, order, actor);
        outbox.appendApprovalCommitted(tenant, receipt);
        idempotency.complete(claim, receipt);
        return receipt;
    });
}
```

Required contracts:

- `resolveForAction` verifies the tenant selection against authoritative identity, membership, or service authorization. It does not make `selectedTenantId` trustworthy just because it has type UUID.
- Repositories always include tenant in queries/writes; never drop filters when nothing is found. `requireOwns` is a defensive check to catch lower-layer discrepancies before using data.
- Object permissions are still evaluated within the selected tenant. Being in the right tenant does not let every member approve every order.
- The example assumes reviewers can read orders; replay checks current read permission before returning the old receipt. Other systems may define separate receipt-read permissions.
- Idempotency is scoped by tenant, principal, and action; the fingerprint includes resource/version and meaningful business data. The same key must not return another tenant's outcome.
- The update command keeps tenant, project, ID, source state, and version in its conditions, while requiring affected row count to equal one.
- State, audit, outbox, and idempotency result share the same transaction. Any save failure must roll back; do not report approval succeeded before commit.

Update SQL example:

```sql
UPDATE purchase_order
SET state = 'APPROVED',
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND project_id = :project_id
  AND id = :order_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version;
```

This SQL does not enforce maker–checker or limits by itself. It protects specific boundaries and write conditions within the protocol whose policies were checked above.

Locking the order also does not make membership or external permission sources atomic with the write. If strict revocation effectiveness is needed, a corresponding freshness/locking/version protocol is required; do not rely merely on holding an arbitrary transaction.

## 6. Denying without leaking other tenants or resources

### 6.1. No need to probe system-wide to know whether to deny

When a query in context A does not find an ID, the backend may not know whether that ID belongs to B or does not exist at all. Neither permits using the resource in A.

Do not add a global query just to return a message “this order belongs to tenant B.” That opens an out-of-scope read path while helping the client enumerate data.

A common contract responds with resource unavailable or not found within the permitted scope. The choice of specific HTTP status must be consistent across the API; messages should not leak the tenant name, owner, state, or amount of an out-of-scope object.

### 6.2. Recording reason codes at the right level of evidence

| Situation | Usable internal reason | What to avoid |
| --- | --- | --- |
| Principal cannot enter selected tenant | `TENANT_ACCESS_DENIED` | Attaching unverified selector as trusted tenant context |
| Resource not found in current scope | `RESOURCE_UNAVAILABLE_IN_SCOPE` | Asserting resource was confirmed in another tenant when unknown |
| A layer returns an object with different tenant from context | `TENANT_BOUNDARY_VIOLATION` | Serializing that object to “explain the error” |
| Message lacks source/authorization matching declared tenant | `UNTRUSTED_TENANT_CONTEXT` | Trusting payload just because message came from internal queue |

Audits may store principal, verified tenant, action, requested ID to the extent needed, correlation ID, and reason code. Unverified selector data must be tagged as its proper type, length-bounded, and handled as untrusted input.

A security audit of an attempt may persist even if the business transaction rolls back, but it must not be recorded as a committed approval event. Log readers on tenant A's side must not automatically see B's detailed data either.

### 6.3. Not only the response body can leak information

Filenames, redirects, metadata, constraint errors, counts, cached responses, and user-readable logs can all create data leak channels. Design and test denial behavior across the entire representation, not just a `message` field.

Absence of all side channels cannot be inferred merely from having the same error code. Prioritize blocking direct data/effects and inspect actual system observation channels according to risk.

## 7. Caches, idempotency, and secondary data stores

### 7.1. Tenant must be part of the namespace when data depends on tenant

Data key example:

```text
(tenant_id, resource_type, resource_id, representation)
```

If content also depends on principal or policy fields, caches must include those factors as well. Adding only tenant while omitting principal does not solve two users in the same tenant having different projections.

Do not share `order:{id}` across two tenants that may have colliding local IDs. Cache hits must still preserve permission boundaries; data whose tenant differs from context must be blocked and investigated, not treated as a valid record because the key matched.

### 7.2. Idempotency must not return receipts cross-tenant

Suppose both A and B use key `approve-001`. B's result must not appear in A or cause A's valid command to be treated as already executed in B.

Idempotency stores require an appropriate namespace, usually including tenant, principal, and action, along with a fingerprint of command contents. Result records, lookups, and replay branches must all keep the right scope.

Changing the resource or tenant while keeping the key must not become a way to retrieve an unauthorized stored receipt. Current permission to read the outcome must still be checked per replay policy.

### 7.3. Search, reports, and exports are also tenant-owned read paths

Tenant filters must be applied at the appropriate query boundary before results are exposed via rows, snippets, facets, counts, or total amounts. Do not fetch global results and merely hide tenant names in the UI.

An export job must carry a verified scope and produce a file belonging to the right tenant; the export download path must also check permissions. A filename free of B's info is insufficient if the content still contains B's rows.

### 7.4. Storage locators are not ownership

Server-managed bucket/keys or blob paths must correspond to verified tenant-owned objects. Clients must not be able to pick B's storage key and attach it to order A.

When issuing signed URLs, check the right tenant, object, action, and scope/expiration. Signatures protect the link under the chosen model, yet do not turn a link issued for the wrong object into a business-valid one.

Namespaces help segregate data; they do not replace authorization. Distributed locks, retry state, and dead-letter stores also require proper scoping when keys or data carry per-tenant meaning.

## 8. Background processing and propagating context across service boundaries

### 8.1. The tenant field in a message is data requiring verification

Payload example:

```json
{
  "tenant_id": "tenant-a",
  "order_id": "order-42",
  "action": "APPROVE_ORDER"
}
```

Looking only at the payload does not tell whether the producer is permitted to request that action in A. The consumer must trust the producer/broker path or integrity protection mechanism, then verify the operation and resource scope.

A shared queue is not automatically a tenant boundary. An internal service with broad database privileges must not become a vehicle executing arbitrary caller-declared tenants/actions.

### 8.2. Each execution must reconstruct context

A worker must:

1. Verify message identity/delivery path and permitted purpose.
2. Establish a valid tenant context for the operation.
3. Start a transaction and set context on the right connection if needed.
4. Read/write resources in that tenant and verify permissions or delegation evidence per policy.
5. Scope deduplication, audit, and output to the same tenant.
6. End the transaction and release context before the next message, even on error.

Permissions at enqueue time may differ from permissions at delayed execution time. Define whether jobs run under dedicated service permissions or user delegation, and which conditions must be re-checked. Do not simply keep an old role label and skip all live checks.

### 8.3. Retries and duplicate messages do not open a path across boundaries

Duplicate events for A must not be deduplicated against a colliding key from B and return B's data. Retries must not switch tenants to “find where the record lives.”

If an event for tenant A references a resource existing only in B, treat it as a scope-invalid message or data error requiring investigation. Do not automatically switch context to B to make the task succeed.

## 9. RLS and connection lifecycle in the shared-table model

### 9.1. Database tenant policies are an additional layer of defense

PostgreSQL example for the orders table:

```sql
ALTER TABLE purchase_order ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_order FORCE ROW LEVEL SECURITY;

CREATE POLICY purchase_order_tenant_scope
ON purchase_order
USING (
    tenant_id = current_setting('app.current_tenant', true)::uuid
)
WITH CHECK (
    tenant_id = current_setting('app.current_tenant', true)::uuid
);
```

In this example, an absent context returns `NULL` and lets zero rows satisfy the condition; a malformed UUID context raises an error. Neither may be handled by retrying an unscoped query.

The policy only illustrates the `purchase_order` table; it does not automatically protect all other tables. Attachments, decisions, outbox, join tables, and other direct query paths need appropriate separate boundaries.

PostgreSQL allows superusers and roles with `BYPASSRLS` to bypass RLS; table owners also normally bypass unless constrained by mechanisms like `FORCE ROW LEVEL SECURITY`. Therefore, verify the exact role running live requests and the deployed policies. [PostgreSQL: Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

Do not run ordinary tenant requests under a privileged account capable of bypassing policies. Multiple policies can combine to widen scope beyond intent; check cumulative effective policies rather than reading a single DDL snippet.

### 9.2. Context must belong to the right transaction

After starting a transaction, a bound parameter can be used:

```sql
SELECT set_config('app.current_tenant', :verified_tenant_id_text, true);
```

The `true` argument makes the value apply only to the current transaction. Per PostgreSQL documentation, `set_config` with `false` uses session scope; `current_setting` with `missing_ok = true` returns `NULL` when the setting does not yet exist. [PostgreSQL: Configuration Settings Functions](https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-ADMIN-SET).

Set the context per transaction, on the same connection queries will use. Commit or roll back before returning the connection to the pool. Test connection reuse after both success and error, not just on a single request.

Context settings are only trustworthy if the code setting them is authoritative and cannot be manipulated by clients outside policy. This is not a guarantee against all SQL injection when the same database role can be abused to change the context. RLS does not replace parameter binding, least-privilege database roles, or membership/object checks.

## 10. Shortcuts that commonly break denial behavior

| Shortcut | Consequence | Design direction |
| --- | --- | --- |
| Not found in A so search globally | Exposes or mutates B's object | Do not fall back outside scope |
| Missing `tenant_id` means “all” | Malformed request becomes platform access | Classify global operations separately |
| Client edits entity's tenant | Creates or moves data without authority | Tenant from verified context, dedicated transfer action |
| Only root query has filter | Join/lazy load/attachment reads cross-tenant | Keep tenant on all tenant-owned access paths |
| Admin role skips filter | Tenant admin becomes platform admin | Platform admin has dedicated path and scope |
| Return entity then frontend filters | Data already crossed boundary | Block before serialization/output |
| Session or worker keeps old tenant | Next request/message uses wrong context | Context has clear lifecycle and cleanup |
| Cache/idempotency keyed only by local ID/key | Returns another tenant's data or receipt | Namespace by tenant and required context |
| Internal producer declares any tenant | Broad-privilege service used to bypass scope | Verify source and authorization scope at consumer |
| FK or RLS error retried with privileged account | Automatically turns off security boundary on error | Do not execute, investigate root cause |

If the business genuinely requires cross-tenant copying or processing, design an operation with source tenant, destination tenant, source/target permissions, permitted dataset, and specific audit. Do not put hidden exceptions in ordinary repositories.

## 11. Designing tests with two tenants and colliding IDs

### 11.1. Fixtures need intentional similarity

Create at least:

- Tenants A and B with different content yet identical shape.
- U-A with permissions only in A; U-B with permissions only in B.
- U-AB with permissions in both, selecting one context per request.
- Admin-A administering only A.
- Some resources with IDs existing only in B.
- Some resources in A and B intentionally sharing the same local ID if schema supports it.
- Attachments, decisions, caches, idempotency, and messages having cases with identical local keys between the two tenants.

For colliding local ID pairs, a request in A must read/write only object A; object B remains untouched. Do not call that accessing B just because the client sent the same ID string: full identity in this model is tenant plus ID.

For IDs existing only in B, a request in A must fail to retrieve the object and produce no business effect on B.

### 11.2. Negative test matrix

| Scenario | Result to guarantee |
| --- | --- |
| U-A selects tenant B in URL/header | Does not create verified context B |
| U-A selects A but sends ID existing only in B | Does not return data or mutate B; no fallback |
| U-AB in context A sends B-only ID | Does not automatically use membership B to switch scope |
| U-AB validly selects B proactively | Evaluates action permission in B, not blocked for also holding A membership |
| Admin-A calls B's resource | Not treated as platform admin |
| URL, header, and body declare conflicting tenants | Handled per contract, without layers using different tenants |
| Same local order ID in A and B | Reads/writes A properly in context A; B unchanged |
| Parent A combined with child B | Does not download file or link out of scope |
| Create order A referencing tenant-owned budget/supplier in B | Blocked before commit |
| PATCH adds `tenant_id`, requester, or permission field | Does not transfer ownership/scope via mass assignment |
| List, count, search, facet, and export | Does not leak B's data or totals |
| Cache warmed beforehand by B | A does not receive B's payload/projection |
| Two tenants use same idempotency key | Does not return cross receipts, does not wrongly deduplicate operations |
| Download attachment, thumbnail, metadata, signed URL | Verifies right tenant, parent, and corresponding permissions |
| Worker processes B then A, with error mid-way | Does not leak context or connection state |
| Message declares A while resource exists only in B | Does not switch to B; logs error per actual evidence |
| Consumer runs under broad-privilege service identity | Still restricts operation to authorized scope |
| Missing/malformed RLS context | Zero out-of-scope rows, no privileged fallback |
| Pool reuses A's connection for B after commit/rollback | Context B is reset properly and does not read A |
| Queries run under real production role | Not invalidated by owner/`BYPASSRLS` |
| Tenant permission revoked while request/job queued | Handled per system consistency/freshness commitment |
| API returns denial error | Does not leak target tenant, state, filename, receipt, or unauthorized error details |

### 11.3. Observe more than HTTP status codes

After a blocked request, check state/version, decisions, totals, relationship tables, idempotency, outbox, and related side effects. B's business data must remain unchanged; only security attempt logs may be written per design.

For atomic writes, inject faults after key persistence steps and read back via another connection. For pools/workers, run alternating A–B sequences including retries/exceptions to catch context retention bugs.

Code skeletons, schemas, and test tables in this lesson are design-oriented; they have not been executed as a complete application.

## 12. Observing, investigating, and recovering within scope

Track rejected selectors, objects returned with wrong tenant, requests probing many out-of-scope IDs, and messages lacking trusted context. Distinguish integration bugs from abuse indicators; a single `RESOURCE_UNAVAILABLE_IN_SCOPE` does not prove a cross-tenant attack.

When a boundary violation is detected, halt further output/effects and preserve necessary evidence. Do not load extra cross-tenant data just to embellish error reports on normal request paths.

Reconcile affected write paths if wrong-tenant mutations are suspected. Data remediation must also go through a specifically scoped privileged operation with source/destination permissions and its own audit trail; a fix-up script must not become the next boundary violation.

If supporting platform audits or multi-tenant data recovery, separate those permissions from tenant audit readers and ordinary functions. Incident evidence must not itself become data another tenant can download.

## 13. Practice exercise

An API in tenant A context allows creating orders, attaching files, submitting for approval, and retrieving idempotency results. A shared worker processes outboxes for A and B; the system also has caches and connection-setting-based RLS.

Design:

1. Which source turns a tenant selector into a verified context and how are conflicting selector sources handled?
2. How do repositories and schemas protect tenant on orders, projects, attachments, and budget references?
3. If a query finds no ID in A, what response and internal reason code are appropriate without probing B?
4. What namespaces do caches, idempotency, message deduplication, and file exports use?
5. How do workers and connection pools set/clean context when processing two tenants interleaved with rollbacks?
6. Which legitimate cross-tenant operations need a dedicated path instead of a bypass branch in ordinary APIs?
7. What distinct things do colliding local ID fixtures and B-only ID fixtures prove?

Cross tenant denial is only trustworthy when every path using tenant-owned resources preserves an authoritative context, from queries through outputs and business side effects. Proper denial also includes never falling back outside scope, never leaking data through errors or secondary stores, and never letting background processing or retries alter verified boundaries.
