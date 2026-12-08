# Tenant scoped commands: constraining business commands by tenant

## 1. A business-valid command can still affect the wrong tenant

An expense management system serves multiple enterprises. An has approval rights in tenant A. An calls the approve API with a request ID belonging to tenant B. The application checks role `EXPENSE_APPROVER`, finds the record by ID, and updates its status to `APPROVED`.

An's role is valid in A, and record B's state machine also permits approval, yet those two facts do not create permission to approve record B.

A **tenant scoped command** is a business command whose tenant scope is verified and preserved consistently from intake through data updates, event emission, and related side effects.

A command such as `approveExpense`, `changePayee`, or `startPayment` must answer:

- Which tenant is the principal acting in, and is the principal permitted to use that context?
- Do the target object and dependent references belong to the permitted scope?
- Are action permissions fetched from the right tenant or merged from elsewhere?
- Do updates, idempotency, caches, and messages all preserve that same scope?
- If the tenant context is missing or mismatched, does the system stop before any side effects?

In business logic protection, the tenant is part of the authorization basis and data identity. It is not merely a UI filter or a field for reporting.

## 2. Tenant selection differs from tenant authorization

Users can select a tenant via URL, header, subdomain, or an organization switcher UI. The selected value only indicates where they want to operate; it does not prove they are permitted there.

| Datum | True meaning | What must not be inferred |
|---|---|---|
| `tenantId` on route | Tenant the request targets | Caller is a member or has action permission |
| Tenant in token | Claim authenticated per token mechanism | Membership is still valid if system requires live checks |
| Tenant displayed on UI | Client navigation context | Every request sent by client is permitted |
| Object's tenant in DB | Record's ownership/scope source | Someone knowing the object ID may use it |
| Tenant forwarded by service | Context declared by service | Declaring source and delegation rights are verified |

### 2.1. One person can hold different permissions across tenants

An may be an administrator in A and read-only in B. When handling a command in B, do not use the union of all roles An holds across the entire system.

```text
Wrong:
    An has APPROVER somewhere → An can approve in B.

Right:
    resolve tenant B
    → check membership/permissions within B
    → check permissions on the specific record of B.
```

Even when a user belongs to both A and B, each command still requires a clear scope. Multi-tenant membership does not allow data across tenants to be mixed interchangeably.

### 2.2. Tenant sources must not silently conflict

If the route says A, the header says B, and the body says C, there must be a clear contract on accepted sources and conflict handling. A simple design accepts the business tenant only from the route, omits tenant from DTOs, and rejects conflicting data when it appears.

Do not let each layer pick a different source: controller checks A, repository writes B, and event carries C. If a token is bound to a specific tenant, the route must conform to that binding per the authentication contract.

## 3. Model of a verified tenant context

The processing context should capture at minimum:

```text
acting principal
+ verified target tenant
+ action
+ delegation context if any
+ required authorization grounds
```

Applications can use a type like `AuthorizedTenantContext` to distinguish a checked context from a raw `tenantId` from the request.

A type name does not create a security guarantee by itself. Control where the context is built and never deserialize an object named “authorized” directly from the body and trust it.

### 3.1. Distinguish context checks from object-level permissions

Checking membership in a tenant is the foundational step. A user may still only be permitted to approve department A, edit their own records, or be forbidden from self-approval.

A decision for a new command can be expressed as:

```text
authenticated
AND permitted to use target tenant
AND holds action permission in that tenant
AND object belongs to permitted scope
AND relationships and business invariants pass
AND state, basis, and version match
```

Tenant isolation does not replace object-level authorization. Conversely, a broad role within a tenant must never cross boundaries into another tenant.

### 3.2. Missing tenant must stop, not widen queries

A dangerous flaw in query builders is:

```text
if tenantId present, add WHERE tenant_id = ...
if tenantId missing, query everything
```

For repositories serving tenant commands, a missing context must be an error, not a request to run in system-wide mode. Similarly, do not fall back to a default tenant or the first tenant the user ever accessed to complete an ambiguous command.

## 4. Designing the command contract at the API boundary

An approve command can take the form:

```http
POST /tenants/{tenantId}/expense-requests/{expenseId}/approve
Content-Type: application/json
Idempotency-Key: client-command-key

{
  "expectedVersion": 12,
  "basisPackageId": "basis-4",
  "note": "Verified supporting documents"
}
```

In this design:

- The target tenant comes from the route and is verified against the caller's identity.
- The body contains only inputs for the approval action.
- The approver, record tenant, target state, and recording timestamp are determined by the server.
- `expectedVersion` and `basisPackageId` represent the basis the caller intends to act upon; the server must still reconcile them with current data.

Do not let the body assign `actorId`, `approvedBy`, `state`, aggregate `tenantId`, or membership details to bypass checks.

### 4.1. Create commands must take tenant from trusted context

When creating a record, the server sets the tenant from the authorized context. Do not accept an entity with an arbitrary `tenantId` and persist it via a generic repository.

A new record must satisfy tenant constraints on related data from the moment of creation. Do not wait until approval or payout to discover it references a supplier or payee account from another tenant.

### 4.2. Aggregate tenant is not a routine editable field

Do not let `PATCH` change a record's tenant like editing a note. Transferring data between tenants, if supported by the business, is a dedicated command or workflow with permissions, constraints, and audits on both sides as needed.

Changing `tenant_id` in isolation can leave child rows, evidence, approvals, ledgers, and operations in conflicting scopes. Do not use it as a way to “fix the wrong tenant” while ignoring the consistency of the entire record.

### 4.3. Hard-to-guess IDs are not an authorization check

UUIDs or random IDs reduce guessability, but they do not prove permission over an object. An ID can appear in logs, links, emails, or a legitimate integration and then be used in the wrong context.

Commands must still be checked by tenant and object permissions, even when IDs are designed to be globally unique.

## 5. Queries and updates must preserve tenant scope

### 5.1. Load objects using scoped identifiers

A query fetching a record for approval can be:

```sql
SELECT id, tenant_id, state, version, basis_package_id,
       requester_id, department_id, amount, currency
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND id = :expense_id
FOR UPDATE;
```

Specific locking syntax and isolation levels must fit the deployed database. The point here is loading the right scope and protecting the snapshot per the command's concurrency design.

Loading globally and filtering by tenant in the application can be implemented safely if every path checks before disclosing or mutating. However, that approach is easily missed during refactors or entity reuse; repositories requiring tenant make the boundary explicit right at the query.

### 5.2. Updates must also include tenant, not just the read step

```sql
UPDATE expense_request
SET state = 'APPROVED',
    approved_by = :server_actor_id,
    approved_basis_package_id = basis_package_id,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :expense_id
  AND state = 'SUBMITTED'
  AND version = :expected_version
  AND basis_package_id = :checked_basis_package_id;
```

Check the affected row count. `0` is not success; the command must handle not found or conflict according to the context and response contract.

Do not run an extra global query and return details of a record in another tenant just to explain why `0` rows were updated.

The SQL above does not enforce all approval permissions on its own. Department, limit, non-self-approval, and evidence conditions must still be enforced against the protected data.

### 5.3. For child objects, check both parent and tenant

A command deleting an expense line must constrain the line to the right record being processed:

```text
tenant_id = authorized tenant
AND expense_id = target record
AND line_id = target line
```

Checking only the same tenant can still allow editing a line of another record within that tenant. Tenant isolation and parent–child relationships are two conditions that must both be upheld.

### 5.4. ORM filters are not the entire fence

If using tenant filters or row policies at the data tier, understand which paths can bypass them: native queries, bulk updates, privileged connections, or administrative tools.

A database-side defense can be a strong additional layer, but configuration, connection roles, and session contexts must be tested. Do not assume every query is protected just because one repository type has a filter.

## 6. Maintaining tenant consistency across business references

A command with the right tenant can still touch wrong-tenant data via secondary IDs:

- Suppliers or payee accounts.
- Quotes, contracts, budgets, or promo codes.
- Basis packages, approval rounds, evidence, or payment attempts.
- Assignees' memberships.

For instance, a caller creates a record in A while attaching B's payee account. If only the parent record's tenant is checked, the payout step may use an unauthorized reference.

### 6.1. Tenant-scoped foreign keys help protect relationships

For tenant-private data, references can be designed by pairs:

```text
expense_request: unique key (tenant_id, id)
expense_line:    references (tenant_id, expense_id)
                 to expense_request(tenant_id, id)
```

Illustrative constraint:

```sql
ALTER TABLE expense_request
ADD CONSTRAINT uq_expense_tenant_id UNIQUE (tenant_id, id);

ALTER TABLE expense_line
ADD CONSTRAINT fk_expense_line_parent
FOREIGN KEY (tenant_id, expense_id)
REFERENCES expense_request (tenant_id, id);
```

Mandatory columns must have appropriate NOT NULL constraints. The example illustrates relationships, not a complete migration for every schema.

This constraint helps prevent a line claiming tenant A from pointing to a parent existing only in B. It does not replace caller permissions, parent state, or other business invariants.

### 6.2. Global user accounts differ from per-tenant memberships

A person can exist globally and belong to multiple tenants. When assigning work, verify membership and scope in the target tenant, not merely that the global user ID exists.

If the model uses `membershipId`, assignments can be bound to the exact tenant membership. If using a global user ID, policy must still verify the corresponding tenant relationship when needed.

### 6.3. Shared data must be modeled explicitly

Not every reference must belong exclusively to one tenant. Currency catalogs or a shared resource may follow different rules.

Distinguish global data permitted for use from data belonging to another tenant. For controlled sharing, check share grants, action types, and scope. Do not treat “ID exists” or “same supplier name” as proof of cross-tenant usability.

## 7. Java illustration at the application layer

The snippet below illustrates a new approval command; dependencies are contracts implemented by the application. This is not a complete application. The idempotency branch has determined that the command has not previously succeeded.

```java
record ApproveExpenseCommand(
        long expectedVersion,
        UUID basisPackageId,
        String note) {}

ApprovalReceipt approve(
        UUID routeTenantId,
        UUID expenseId,
        ApproveExpenseCommand command) {

    Actor actor = identity.requireAuthenticatedActor();
    validateShape(command);

    AuthorizedTenantContext context = tenantAccess.requireContext(
            actor, routeTenantId, "APPROVE_EXPENSE");

    return transactions.required(() -> {
        tenantAccess.requireStillValidForCommand(context);

        ExpenseRequest expense = expenses
                .lockByTenantAndId(context.tenantId(), expenseId)
                .orElseThrow(NotFound::new);

        approvalPolicy.requireAllowed(context, expense);

        expense.requireExpectedVersion(command.expectedVersion());
        expense.requireState(ExpenseState.SUBMITTED);
        expense.requireBasis(command.basisPackageId());
        businessRules.requireApprovalReady(expense);

        decisions.appendApproval(
                context.tenantId(), expense,
                context.actualActorId(), command.note());

        int changed = expenses.markApproved(
                context.tenantId(), expense.id(), expense.version(),
                expense.basisPackageId(), context.actualActorId());

        if (changed != 1) {
            throw new Conflict("CONCURRENT_MODIFICATION");
        }

        ApprovalReceipt result = new ApprovalReceipt(
                expense.id(), expense.version() + 1, "APPROVED");

        audit.appendApproval(context, expense, result);
        outbox.appendExpenseApproved(context.tenantId(), expense, result);
        return result;
    });
}
```

Contracts that must be clearly implemented:

- `requireContext` verifies the route tenant and context authority; it does not accept a client-constructed context.
- `requireStillValidForCommand` checks mandatory live conditions per the system's commitment. A re-read does not automatically serialize against membership revocation transactions.
- Repositories require tenant and ID; basis/round/evidence references must belong to the right record and scope.
- `approvalPolicy` evaluates permissions in that tenant, not using another tenant's roles; it still checks non-self-approval and limits.
- `markApproved` keeps tenant, source state, version, and basis in the update condition.
- Decision, update, success audit, and outbox must share the same transaction if atomicity like the example is desired.
- Exceptions must cause rollback per transaction manager contract, not be caught and turned into a success branch.

Passing `context` explicitly makes boundaries easier to review, yet provides no guarantee if a dependency ignores it. Test SQL, side effects, and other execution paths.

## 8. Idempotency, caches, and business keys

### 8.1. Idempotency must have a tenant-appropriate namespace

Two tenants can send the same `Idempotency-Key` string. That must not cause A's request to receive B's result or block B's command contrary to contract.

A scope can include:

```text
tenant + principal + action + object + client key
```

Along with a fingerprint of meaningful content. This is one contract option, not the sole formula for every API.

Do not return an idempotency result before verifying the caller is allowed to receive the result in the corresponding tenant. Knowing a key does not grant permission to view a stored response.

The replay branch does not re-execute the transition and does not require the old source state to still hold as a new command would. Yet it still must check current permission to read the outcome per policy.

### 8.2. Business deduplication does not rely solely on client keys

Users can change keys or another service can resend the same intent. Source state, logical operations, and business constraints must still prevent duplicate approvals or payouts.

Unique keys on tenant data must reflect the right scope, such as tenant plus internal reference number. For an obligation designed to be global, key by that global semantics; do not blindly add tenant and lose a required uniqueness constraint.

### 8.3. Caches must not mix contexts

Entity, permission, or response caches need tenant-appropriate keys and validity conditions. Keying solely by `expenseId` can cause mix-ups if local IDs collide or a read path uses the wrong namespace.

Decision caches typically also depend on principal, action, resource version, and policy/authority version. A permit in A must not be reused in B merely because the user ID and action name match.

Clearing one tenant's cache is also not a system-wide permission revocation operation. Clear semantics are needed for change scope and remaining token/cache copies.

## 9. Events, queues, workers, and callbacks

### 9.1. Tenant must be preserved across asynchronous boundaries

An internal message may require:

```text
messageId
tenantId
commandType
aggregateId + aggregateVersion
operationId
originatingActorReference
delegation/accepted-command reference if any
correlationId
```

Tenant should come from server-verified context and data. Do not copy an untrusted tenant field from the body into an event and let consumers implicitly treat the event as authoritative.

Message channels, producers, and message types must have appropriate permissions. Merely having `tenantId` in the envelope does not prove the sending source is permitted to affect that tenant.

### 9.2. Multi-tenant consumers must still scope each command

A worker may use credentials accessing multiple tenants to process a queue. That does not mean an arbitrary message may pick any tenant and aggregate.

Consumers must verify source/contract, build the right context, load the aggregate by tenant and ID, and check operation, state, and version. Do not take a global `aggregateId` and skip tenant checks because “the worker is an internal service.”

Define whether permissions must remain valid at enqueue time or at execution time. If a job runs under an accepted delegation, store and verify the exact delegation basis; do not use a worker's broad role to silently compensate for a denied user.

### 9.3. External callbacks require server-side linkage

A payment callback with a valid signature can still belong to another tenant's integration account or operation.

Match the integration source, receiving account, created operation, and attributes such as amount/currency. The workflow's tenant must be inferred or confirmed via authoritative server-side linkage, not merely trusting a self-declared callback body or header.

```text
authenticated source
→ matching integration account
→ linked operation
→ matching tenant and aggregate
→ outcome valid for current state
→ deduplication recording
```

If an operation reference is only unique within an integration account, preserve that scope in the lookup. Do not assume all external reference numbers are globally unique.

### 9.4. Outbox and inbox must also carry the right tenant

An event valid in name but carrying the wrong tenant can cause downstream services to write data or send notifications to another organization. Outbox records should be bound to the source aggregate and transaction; consumers check required links.

Message deduplication must follow the defined namespace. Do not let a message ID from A cause the consumer to skip valid work for B if IDs are only guaranteed unique per tenant.

## 10. Ambient context, connection pools, and multiple tabs

### 10.1. Global current tenant easily causes request mix-ups

Do not use a shared process-wide variable to hold the current tenant for all requests. Concurrent requests can overwrite each other's context.

A “selected tenant” field on a user profile is also insufficient as the sole source for every command. Tab A is processing tenant A, tab B switches to B; commands from tab A must not silently apply to B just because session state changed.

The target tenant should be expressed explicitly in the request and verified for that specific request. Clients should send clear intent, and the server should reject conflicts rather than guess.

### 10.2. Thread-local is not automatically safe across executors or async

If a framework uses thread-bound context, set and restore/clear it properly across its lifecycle, even when exceptions occur. Thread pools can reuse threads for different tenants.

Async tasks should not implicitly inherit an accurate ambient tenant. Pass context explicitly in a controlled way or reconstruct it from a verified command envelope when the task begins.

If nested contexts exist, restore the prior context by design rather than just assigning a value and forgetting cleanup. The goal is ensuring subsequent tasks never use a prior task's tenant.

### 10.3. Context on database connections/sessions

A tenant filtering mechanism relying on connection session state must handle connection pools: set properly before queries, scope its lifecycle, and reset/restore appropriately before returning the connection for reuse.

Absence of a valid tenant must block tenant command queries; do not disable row policies or filters to “avoid errors.” Privileged connections may behave differently and must be restricted and tested separately.

### 10.4. Immutable context does not freeze all permissions

An immutable context object prevents switching tenants mid-flight, yet underlying memberships and permissions can still be revoked. Freshness commitments and transaction bindings must be designed separately.

Likewise, locking an aggregate row does not automatically lock memberships, policies, or external identity stores. Do not claim instant revocation merely because a command uses a transaction.

## 11. Batches, multi-tenant administration, and cross-tenant workflows

### 11.1. Batches within a single tenant

A simple design gives each batch a single tenant context. All elements must be loaded within that scope, with per-object permission checks.

`WHERE id IN (...)` missing a tenant condition is a common bug. Also do not check only the first element and apply broad permission to all remaining elements.

Choose clearly between all-or-nothing and partial modes. If all-or-nothing, do not commit early items and only then discover an out-of-scope ID. If partial, outcomes must be accurate and not disclose unauthorized data.

### 11.2. Multi-tenant administrative tools

Platform support staff may be granted the ability to operate across multiple tenants. Each command still requires a clear target tenant, corresponding admin permission, and a trace of the actual operator.

Do not turn missing tenant into wildcard mode. A platform-wide operational command must have its own contract and authority, not share a secret fallback in a tenant API.

If an orchestrator splits a job into multiple per-tenant commands, it needs permissions for each scope and appropriate idempotency. Multiple transactions or multiple databases do not automatically become one atomic transaction just because there is one external request.

### 11.3. Intentional cross-tenant workflows

Some business flows may involve two organizations. In those cases, model the parties, each party's read/write rights, and conditions for transferring data or value explicitly.

Do not model it by arbitrarily mutating the tenant in a command designed for one tenant. A dedicated aggregate/command type with source tenant, destination tenant, and corresponding authority grounds may be needed.

Authorization on the source side does not automatically grant authorization on the destination side. Sharing exceptions must be specific and tested; do not open broad cross-access just to support one valid scenario.

### 11.4. Data transfers must protect all links

If a tenant transfer workflow exists, account for child records, evidence, approvals, stored assets, cache keys, open operations, and history. Do not preserve old approvals without evaluating whether they remain meaningful in the target tenant.

For external operations with unresolved outcomes, resolve or manage them per process before transferring data in a way that breaks reconciliation. Changing tenant does not erase the fact that an action was sent.

## 12. Denial and auditing without leaking other tenants' data

For resources not existing in the scope the caller may use, `404` may be returned per existence-hiding policy. For callers aware of a resource who lack action permission, `403` may be appropriate.

Be consistent across status, body, and related endpoints. Do not return `404` while adding the record's tenant name, owner, or amount into the message.

### 12.1. Zero business side effects when blocked

The deny branch must write no approval, make no state change, create no payout operation, and emit no effect-enabling events. Rejection audits or security counters may be recorded per separate contract.

A local transaction cannot roll back a network command already sent. Therefore, tenant and permissions must be established before producing side effects; asynchronous steps require clear authority contracts as in section 9.

### 12.2. Audits retain sufficient context while limiting data

Useful information includes the actual principal, verified target tenant, action, aggregate/operation reference, version, and reason code. For admin or delegation, retain necessary delegation context as well.

Do not log raw tokens, secrets, sensitive documents, or entire responses of another tenant just to diagnose a blocked request. Log viewing permissions and log search tools must also match data scope.

If a denial audit sits inside a rolled-back transaction, it may be lost. An appropriate recording mechanism is needed; audit failure must not become a reason to skip tenant checks.

## 13. Testing tenant scoped commands

### 13.1. Fixtures must distinguish membership and permissions

Create at least two tenants, two users in separate tenants, and one user belonging to both with different permissions. Ensure someone holds the role in A without holding it in B.

If the model allows local IDs, intentionally use the same ID in both tenants to catch unscoped keys/queries. If IDs are constrained globally unique, keep fixtures valid and still test real IDs of another tenant alongside mixed secondary references.

### 13.2. Scenario matrix

| Scenario | Expectation |
| --- | --- |
| User A uses route A with record B's ID | Does not read or alter record B |
| User belongs to both A/B with approval rights only in A | Cannot use A's role to approve in B |
| Conflicting route, header, token binding, or body tenant | Handled per contract, without layers picking different scopes |
| Create command sends privileged tenant in body | Record tenant decided by authorized context |
| `PATCH` attempts to change aggregate tenant | Cannot transfer tenant via routine edit path |
| Record A references B's supplier/payee/basis | Cannot use out-of-scope references |
| Child line in same tenant belonging to another record | Cannot edit/delete via mismatched parent ID |
| Global or legitimately shared resource | Permitted flow works per specific sharing policy |
| Two tenants use same idempotency key | Does not return wrong result or block each other contrary to contract |
| Cache has same resource ID in different tenant/context | Does not use another tenant's entry |
| Message says tenant A while aggregate/operation belongs to B | Consumer does not mutate B per false declaration |
| Callback has valid source but wrong integration account/operation | Does not record result for another tenant |
| Worker processes A then B on same thread | Does not leak ambient context between tasks |
| Connection pool reuses database session | Filter/session context does not carry old tenant to new request |
| Batch contains out-of-tenant ID | Obeys atomic/partial mode without mutating out-of-scope data |
| Admin tool or import missing tenant | Does not fall back to system-wide query/write |
| Membership revoked while command runs | Behavior matches consistency and freshness commitments |
| Independent authorized user executes command in own tenant | Succeeds if other business conditions pass |

### 13.3. Inspect side effects, not just responses

After a rejected request, inspect state and basis of both tenants, decision sets, operations, outbox, and child data. An error response does not prove the repository did not update the wrong tenant.

For messages or callbacks, also check downstream data and external effects through appropriate fakes/observation points. Do not merely assert an event has a field named `tenantId`.

### 13.4. Testing interleaving and trust boundaries

Run two different-tenant requests in a controlled way sharing thread pools, caches, or connection pools. Inject failures to confirm context is cleaned/restored even when the earlier task fails.

Test through the application's real API for routes, tokens, and DTOs; run integration tests for queries, foreign keys, transactions, and data filters. Unit tests with pre-built contexts do not prove the context was properly verified at ingress.

## 14. Self-review for tenant scoped commands

Before completing a data-mutating command, you should be able to answer:

1. Where does the target tenant come from and how is it verified against the principal?
2. If tenant sources conflict or are missing, does the system stop instead of guessing?
3. Are action permissions fetched from the right tenant and still checked for the specific object?
4. Do read queries, updates, child data, and secondary references maintain the same scope?
5. Is the aggregate's tenant protected against arbitrary modification?
6. Are caches, idempotency, and business keys namespaced properly according to data semantics?
7. Do events, consumers, callbacks, and delegating services preserve the authority source and verified tenant?
8. Can thread pools, async execution, and connection pools carry stale context to other tasks?
9. Do batches, admin tools, and cross-tenant sharing have explicit dedicated contracts?
10. Do tests confirm that data and side effects in unauthorized tenants remain intact?

A truly tenant scoped command must preserve the same authorized scope across every step of execution. That boundary must exist in permissions, data, and side effects, even across retries, asynchronous processing, or a principal participating in multiple tenants.
