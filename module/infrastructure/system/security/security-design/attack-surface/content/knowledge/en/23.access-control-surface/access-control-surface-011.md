# Batch authorization: controlling permissions for operations across multiple objects

**Batch authorization** is the determination of whether an actor is permitted to perform an action across a set of multiple objects within the same request or job. Batch operations appear in bulk APIs, administrative tools, imports/exports, transaction processing, status updates, data deletions, synchronization, and background jobs. A single request may carry dozens or thousands of IDs; a seemingly simple operation can span multiple tenants, multiple owners, or multiple sensitivity levels.

The primary risk is when a system checks permissions only at the endpoint or batch level without checking each individual resource. For example, an employee authorized to update assigned tickets submits a list of ticket IDs that includes another team's ticket. If the backend verifies only the Support Agent role and then updates the entire list, valid permission on some tickets inadvertently expands to the rest. Similarly, an export API might check that the caller has export permission without verifying which tenant each record belongs to.

In managing the access-control attack surface, batch authorization must ensure every object and every action lies within granted scope, results do not disclose the existence of unauthorized resources, and execution has clear semantics when an item is denied. Authorization must be designed alongside tenant isolation, transactions, concurrency, idempotency, pagination, background workers, auditing, and resource limits. The goal is for bulk operations to perform efficiently without turning a single request into a broad privilege-bypass path.

## Where does batch authorization sit in the architecture?

Batch requests typically pass through API gateways, service authorization, data queries, workers, and storage systems. Permissions may be checked across multiple layers, yet the backend holds final accountability before reading or modifying each resource.

~~~mermaid
flowchart TD
    ACTOR[Authenticated actor] --> API[Batch API request]
    API --> LIMIT[Validate count, shape and size]
    LIMIT --> CONTEXT[Resolve actor, tenant and purpose]
    CONTEXT --> POLICY[Batch policy decision]
    POLICY --> ITEMS[Resolve each requested resource]
    ITEMS --> CHECK[Authorize each resource and action]
    CHECK --> MODE{Execution semantics}
    MODE -->|All or nothing| ATOMIC[Validate all, then commit transaction]
    MODE -->|Partial success| PARTIAL[Process only authorized items]
    ATOMIC --> EFFECT[Database / downstream effects]
    PARTIAL --> EFFECT
    EFFECT --> AUDIT[Audit per item and batch]
    EFFECT --> RESULT[Bounded result response]
    CHECK --> DENY[Reject or mark denied safely]
    DENY --> AUDIT
~~~

The diagram is a generalized model. Some systems use a centralized policy engine, while others verify permissions directly in database queries or domain services. Regardless of implementation, the final decision must rely on the authenticated actor, specific action, and actual resource at execution time.

### Permission layers to distinguish

- **Endpoint authorization:** whether the actor is allowed to call the batch function.
- **Batch-level authorization:** whether the actor is permitted to perform this operation type over the overall scope, e.g., exporting data for an assigned tenant.
- **Object-level authorization:** whether the actor has permission on each individual resource in the requested set.
- **Field-level authorization:** whether the actor is allowed to read or modify individual sensitive fields.
- **Tenant/ownership authorization:** whether the resource belongs to the tenant, organization, project, or owner the actor is permitted to access.
- **Action authorization:** whether read, update, delete, approve, refund, export, or impersonate permissions are separated.
- **Workflow/state authorization:** whether the current state permits the action, e.g., only approvers may approve and creators cannot self-approve.

An endpoint-level role cannot substitute for object-level authorization. Permission on one resource also does not implicitly grant permission on other resources appearing in the same request.

## Why do batch operations expand the attack surface?

Batch operations multiply the impact of a single permission-check flaw. If one request processes 500 resources and even one item crosses a tenant boundary, the system can leak or alter out-of-scope data at scale.

Common attack paths:

- **Broken object-level authorization (BOLA/IDOR):** actor swaps IDs in a list to access others' resources.
- **Cross-tenant batch:** request contains resources from multiple tenants while the service checks tenant only at the request level.
- **Authorization by count:** system checks item count or generic role and trusts all elements.
- **Mixed permission set:** some resources are permitted and others are not; code treats all as having equal privilege.
- **Mass assignment:** batch updates allow clients to edit internal fields such as owner, tenant, role, approval state, or billing status.
- **Enumeration:** differing responses allow attackers to infer that a resource exists even when unauthorized.
- **Race/TOCTOU:** permissions or ownership change after checking but before updating.
- **Partial side effects:** some operations succeed before discovering an unauthorized item.
- **Async authorization gap:** API checks at enqueue time while worker executes after permissions were revoked or resource ownership changed.
- **Bulk export leakage:** actor is permitted to export certain records, yet query fails to filter per row.
- **Abuse through retries:** batch retries duplicate side effects or skip updated authorization state.
- **Resource exhaustion:** very large lists overload policy engines, databases, or workers.

Batch APIs often accept many parameters such as IDs, filters, tenant, action, fields, sort, cursor, and options. All client-supplied parameters must be validated and must never replace trusted context from the session or server.

## Authenticating the actor and building authorization context

Authorization must begin from a verified identity. Never trust actor ID, role, tenant ID, owner ID, or permission lists sent by the client in the request body.

Context should be constructed from:

- Verified subject/employee/service identity.
- Organization, tenant, or project from trusted session/identity mappings.
- Current roles and permissions from an authoritative source.
- Resource assignment or ownership verified by the backend.
- Purpose, ticket/case, or approval reference when actions require justification.
- Applicable environment and policy version.
- Expiration, delegation, and revocation state of grants.

For example, a request may include a tenant ID to choose a tenant in the UI, yet the backend must verify the actor holds permissions in that tenant. If an actor may work across multiple tenants, verify permissions per tenant/resource; never take the first tenant in the request and apply it to the entire batch.

### Distinguishing roles from resource scope

A role describes the types of actions an actor can perform in a context. It does not necessarily identify specific objects. An employee with a `billing specialist` role may view transactions within assigned tenants without being allowed to access every customer's transactions.

A permission decision should evaluate at a minimum:

| Component | Question |
|---|---|
| Actor | Who is requesting? |
| Action | Read, modify, delete, export, or approve? |
| Resource | What is each specific object? |
| Scope | Which tenant/project/owner does the resource belong to? |
| Context | What are the ticket, purpose, environment, and state? |
| Policy | Which rules allow or deny? |
| Time | Is the permission still valid at execution time? |

## Checking permissions on each individual resource

The most important rule is never extrapolating permission from one element to the entire batch. Every resource must be resolved from a trusted data source and checked within the actor/action context.

### Safe processing sequence

1. Authenticate the actor and build context on the server.
2. Validate schema, action, fields, and batch size limits.
3. Normalize IDs, reject invalid formats, and detect duplicates.
4. Load resources within the scope the actor is permitted to query.
5. Check permissions on each individual resource and action.
6. Apply field-level authorization to read/write data.
7. Apply all-or-nothing or partial-success semantics per API contract.
8. Execute within an appropriate transaction or idempotent workflow.
9. Audit per batch and per resource.
10. Return bounded results without disclosing out-of-scope data.

Avoid fetching all resources with an unscoped query and filtering only in the frontend. Where possible, push tenant/ownership scoping into the database query to reduce the risk of out-of-scope data entering memory, logs, or responses.

### Example tenant-scoped query

~~~sql
SELECT id, status, updated_at
FROM support_cases
WHERE tenant_id = :trusted_tenant_id
  AND id = ANY(:requested_ids);
~~~

In this example, `trusted_tenant_id` must come from an authorization context verified by the backend. Never take that value directly from the request body. If a batch can span multiple tenants, group by verified tenant or use a policy checking each resource; never substitute a single client-declared tenant.

Scoped queries restrict the set of loaded resources. The backend must still verify action, assignment, state, and field permissions per policy. A resource belonging to the right tenant may still be inaccessible to the actor due to ticket assignment or business state.

## All-or-nothing and partial success

Batch APIs must state clearly what happens when one or more items are invalid or unauthorized. The two common models involve different trade-offs.

### All-or-nothing

The entire batch executes only if every item is valid and authorized. If any item is denied, no side effects are committed.

Appropriate when:

- Operations are interdependent or require whole-set consistency.
- Actions carry financial impact, access-permission changes, or approval workflows.
- Clients need the entire set processed as a single unit.
- Transactions or appropriate prepare/commit mechanisms can be used.

Requirements:

- Validate all items before committing.
- Do not emit side effects to external systems before confirming the batch is authorized.
- Use transactions or outbox/saga patterns when spanning multiple systems.
- Return generic errors or safe results without disclosing unauthorized resources.
- Ensure mid-flight failures do not leave unrecognizable partial mutations.

### Partial success

Each item is processed independently; authorized items can succeed while others are denied or fail.

Appropriate when:

- Items are independent and clients need valid items to proceed.
- Batches are imports/updates fixable row by row.
- The system can return per-item statuses without leaking unauthorized resources.

Requirements:

- Enforce authorization individually for every item.
- Return status per item or result group with a clear schema.
- Never return sensitive data for denied items.
- Define explicit idempotency and retry semantics.
- Audit on a per-item basis.
- Limit item count and total side effects.

### Comparing the two models

| Criterion | All-or-nothing | Partial success |
|---|---|---|
| Consistency | All or no changes if transactions cover properly | Each item can have its own outcome |
| Retryability | Simpler with batch-level idempotency | Requires per-item idempotency |
| Client experience | Easy to reason about when the batch is one unit | Easy to recover individual items |
| Complexity | Cross-system transactions and side effects are harder | Result mapping and auditing are more complex |
| Leakage risk | Overall failure may leak unauthorized item presence | Item-by-item responses can aid enumeration |
| Use cases | Linked transactions, permission changes, approvals | Independent imports, unlinked status updates |

Neither option fits every batch by default. The API contract must specify atomicity, retries, per-item results, and authorization failure handling. Never allow an implementation to silently degrade from all-or-nothing to partial success on error.

## Preventing responses from becoming an enumeration channel

If an attacker submits arbitrary IDs and receives distinct responses such as "does not exist," "exists but unauthorized," or "belongs to another tenant," they can infer which resources exist.

Options:

- For APIs not needing distinction, return the same response for non-existent resources and out-of-scope resources.
- Never include names, owners, tenants, states, or metadata of denied resources in responses.
- Do not return counts of unauthorized resources found.
- Bound error detail by caller and use case.
- Record specific reasons in internal audit logs rather than public responses.
- Use rate limiting, anomaly detection, and batch size limits to curb enumeration.

Not every error needs to be hidden in all scenarios. A controlled administrative tool may need detailed results for resources the actor is permitted to manage. Policies must balance operability against the risk of leaking out-of-scope resource existence.

## Tenant isolation and cross-tenant batches

Multi-tenant batches carry high risk because one request can contain resources from multiple customers. A tenant ID in a request is not proof of permission. The backend must determine each resource's tenant from authoritative data and verify the actor has permission in that tenant.

Principles:

- Derive tenant context from verified identity/session or server-side mappings.
- If an actor holds permissions in multiple tenants, verify each resource against its respective tenant.
- Never mix data across tenants in the same response unless explicitly permitted by policy.
- Use tenant-scoped queries and database constraints/RLS as an additional layer.
- Never let cache keys or batch deduplication omit the tenant dimension.
- Bind idempotency keys to actor, tenant, action, and payload digest.
- Verify tenant both when enqueuing jobs and when workers execute.
- Audit by tenant/resource while avoiding logging sensitive data.

### Cross-tenant flaw example

~~~json
{
  "tenant_id": "tenant-a",
  "case_ids": ["case-101", "case-202"]
}
~~~

If `case-101` belongs to `tenant-a` while `case-202` belongs to `tenant-b`, the backend must not rely on `tenant_id` in the body to update both. It must query resources under the trusted tenant context and verify ownership of each ID. If the contract supports only one tenant per request, `case-202` must be rejected without revealing its actual tenant or details.

## Field-level authorization and mass assignment

Batch updates often accept a single object applied across multiple resources. If the server binds that object directly to models/databases, clients can edit disallowed internal fields.

Sensitive field examples:

- `tenant_id`, `owner_id`, `organization_id`.
- `role`, `permission`, `is_admin`, privilege level.
- Internal `status`, `approval_state`, `reviewed_by`.
- `billing_account`, `balance`, `refund_state`.
- `created_at`, audit metadata, or security flags.
- `data_classification`, retention, and access policies.

Controls:

- Use dedicated DTOs per operation containing only allowed fields.
- Allowlist fields instead of denylisting fields.
- Check permissions per field when resources contain sensitive data.
- Separate privileged endpoints/actions from ordinary batch updates.
- Never let clients assign tenant/owner/actor.
- Validate state transitions and domain invariants at the service layer.
- Audit modified values per policy without logging secrets.

### Safe DTO example

~~~typescript
type UpdateCaseInput = {
  caseId: string;
  status?: "open" | "pending" | "resolved";
  internalNote?: string;
};

function toUpdateCommand(input: UpdateCaseInput) {
  return {
    status: input.status,
    internalNote: input.internalNote
  };
}
~~~

This illustrative DTO permits only two business fields. The service must still verify that the actor holds permission to edit the case, that the current state allows the transition, and which roles may write `internalNote`. Never bind arbitrary payloads directly into entities.

## Race conditions and TOCTOU

TOCTOU (time-of-check to time-of-use) occurs when permissions or resource state change between check time and execution time. For instance, an agent is assigned a case when batch authorization runs; immediately afterward, the case is reassigned to another team, yet a worker still updates it based on the stale check.

Scenarios:

- Ownership/tenant changes after query but before update.
- Role is revoked after job is enqueued.
- Resource changes state and no longer permits the action.
- Approval expires between check and commit.
- Two concurrent batches modify the same resource.
- Policies or group memberships update mid-processing.

Controls:

- Perform authorization and updates within the same transaction where possible.
- Use conditional updates bound to tenant, owner, version, or state.
- Use optimistic concurrency/version checks.
- For time-bound permissions, verify expiration at execution time.
- For long-running jobs, re-authorize before sensitive side effects.
- Do not cache permission decisions longer than allowed by expirations or policy versions.
- Use locking/serialization when business logic must prevent concurrent updates.

Conditional update example:

~~~sql
UPDATE support_cases
SET status = :new_status,
    version = version + 1
WHERE id = :case_id
  AND tenant_id = :trusted_tenant_id
  AND assigned_team_id = :trusted_team_id
  AND version = :expected_version
  AND status = :expected_status;
~~~

The backend must inspect the updated row count. If zero, the resource may not exist in scope, the assignment changed, the version is stale, or the state is no longer eligible. External responses must follow anti-enumeration policies; internal audit logs can record safe reason codes. This illustrative query does not replace complete authorization or transactions for other side effects.

## Transactions, side effects, and atomicity

Database transactions ensure changes within one database commit or roll back together. They do not automatically cover emails, webhooks, payment gateways, queues, or external systems.

For all-or-nothing:

- Verify all items before executing side effects.
- Use transactions for related database changes.
- Use a transactional outbox to emit events after commit.
- Use sagas/compensation when workflows span multiple services.
- Avoid calling external APIs inside long transactions when possible.
- Track batch and item states for failure recovery.

For partial success:

- Process each item in a small transaction or independent unit.
- Record item state and idempotency records in the same transaction.
- Acknowledge only committed items.
- Retry failed items per policy without duplicating completed side effects.
- Aggregate results without leaking unauthorized resource details.

Do not return HTTP 200 for an entire batch while silently ignoring item failures unless defined in the contract. Maintain consistent overall and per-item states.

## Async batch jobs and execution-time permissions

Large batches are commonly queued for background workers. This introduces a new boundary: the requesting actor may no longer hold permissions when the worker runs, and jobs may stay queued long, retry, or move across workers.

### At enqueue time

- Verify actor, action, scope, and batch size.
- Generate a random job ID bound to actor/tenant/purpose and required policy context.
- Store resource lists or query filters with integrity protection.
- Never store long-lived bearer tokens in queue payloads.
- Record approval/consent references and expiration if needed.
- Return job ID only to actors authorized to track it.

### At worker execution time

- Verify the job record and issuing source.
- Identify the worker's service identity and the job's initiating actor.
- Confirm the job has not been cancelled/expired.
- Re-authorize resources/actions against current policies when required by business rules.
- Verify approval, assignment, tenant, and resource state.
- Enforce per-item idempotency and retry limits.
- Audit actor, worker, job ID, and each resource.
- Never trust queue payloads carrying client-declared tenant/role/permissions.

### Permission revocation and job cancellation

If an employee leaves, changes teams, or loses a grant, queued jobs need clear policies. Jobs may be cancelled, re-authorized at runtime, or require re-approval. Never assume an enqueue-time authorization decision remains valid indefinitely.

## Bulk exports and sensitive data

Exports are batch reads with high leakage risk. A caller may be authorized to view individual records yet prohibited from downloading entire datasets or sensitive fields.

Controls:

- Separate search, view, export, and bulk export permissions.
- Constrain tenant, row count, date range, fields, and classification.
- Verify row permissions or enforce row-level policies in queries.
- Check field-level permissions before serialization.
- Mask or strip secrets, tokens, payment data, and unneeded fields.
- Require tickets/purposes/approvals for sensitive or large exports.
- Write files to private storage with encryption and narrow ACLs.
- Download links require expirations, re-authentication, and download count limits.
- Audit record count, field classes, tenant, actor, and destination.
- Enforce retention and delete files per policy.

Pagination does not create authorization by itself. Every page and cursor must bind to the actor, tenant, filters, policy context, and current permissions. Never allow cursors to be altered to query another tenant.

## Batch permission changes and separation of duties

Batch permission grants/revocations can affect many users, groups, or service accounts. These are high-impact actions requiring tighter controls than routine batch updates.

Principles:

- Separate request creation permissions from approval and execution permissions.
- Verify recipient, resource, role, scope, and duration for each grant.
- Disallow self-approval or self-granting privileges above one's own level.
- Check for privilege escalation: actors cannot grant permissions they are not authorized to delegate.
- Require dual control for admin roles, production access, or large batches.
- Cap the number of principals/resources per batch.
- Use JIT grants and expirations instead of standing privileges where suitable.
- Revoke per individual grant and record actor/approver/reason.
- Assess impact if partial revocations fail.
- Maintain separate break-glass procedures with auditing and review.

For batch role assignments, do not verify only that the actor can manage users; check each granted role, each target user, scope, and whether recipients can use that role to escalate further.

## Size limits, pagination, and anti-abuse

Batch authorization incurs CPU, database, and policy evaluation costs scaling with item count. Attackers can submit massive lists, duplicate IDs, broad filters, or many concurrent requests to exhaust resources.

Controls:

- Cap ID count, body size, depth, and field count.
- Cap concurrency, request rate, and total jobs per actor/tenant.
- Deduplicate or reject duplicate IDs per contract.
- Use integrity-protected pagination/cursors.
- Bound query and policy evaluation timeouts.
- Apply bulkheads/queue quotas so one tenant cannot starve all workers.
- Apply backpressure and jittered retries.
- Cap export bytes and file retention durations.
- Monitor batch sizes, authorization denial rates, and latency.

Do not silently truncate lists if the client assumes the full batch was processed. If limits apply, return explicit errors or split jobs into chunks with distinct IDs and statuses.

## Caching and authorization decisions

Caching speeds up batches but can let stale permissions persist after revocation. Cache keys must reflect actor, action, resource, tenant, and policy context.

Principles:

- Never cache allow decisions solely by resource ID.
- Include actor/role/scope and policy version in cache keys where appropriate.
- Set short TTLs matching sensitivity and revocation needs.
- Invalidate when roles, assignments, tenant memberships, or resource ownership change.
- Never use caches to skip real-time state/approval checks.
- Within a batch, never reuse one item's allow decision for another item.
- Ensure caches never share data across tenants.

For privileged rights or financial actions, re-check at execution time instead of relying on long-lived caches.

## Auditing and investigability

Batch audits must establish who requested the batch, which action was requested, which resources were touched, and the outcome for each item. Logging only a single "batch completed" event is insufficient when one item was accessed without authorization or a side effect duplicated.

Fields to log:

- Batch ID and request/correlation ID.
- Verified actor identity, role, and tenant context.
- Action, purpose, and ticket/approval reference.
- Start/end timestamps and worker identity if asynchronous.
- Permitted resource IDs or references; tenant scope.
- Authorization decision and policy version.
- Per-item result: allowed, denied, failed, skipped, or retried.
- Counts of requested, authorized, processed, and failed items.
- Idempotency key reference and retry count.
- Export destination/reference and data classification, if applicable.
- Internal reason codes for denials/failures.

Never log access tokens, secrets, passwords, or full sensitive payloads. Audit logs need separated write/read permissions, retention, and integrity protection. Responses can mask detailed reasons to prevent enumeration while internal audits retain required policy codes.

### Abuse indicators

- Batches containing many IDs outside the actor's tenant or assignments.
- Unusual spikes in denied item rates.
- Sudden spikes in batch size or frequency from an actor.
- Repeated requests probing sequential or random resource IDs.
- Batch exports exceeding job-role volume/field baselines.
- One actor issuing bulk role grants, MFA resets, or refunds.
- Workers processing jobs after actor/grant revocation.
- Retries duplicating side effects or producing inconsistent item states.
- One tenant consuming abnormal shared quota.

Alerts should incorporate role, tickets, tenant, work schedules, approvals, and action types to avoid flagging legitimate batch workflows as attacks.

## Designing a batch authorization inventory

Every batch endpoint, job, or workflow needs a record describing actor, action, resource scope, and semantics.

| Field | Information to record |
|---|---|
| Batch operation ID | Endpoint/job/workflow identifier |
| Owner | Accountable team |
| Entry point | API route, admin console, queue, or scheduled job |
| Actor types | User, employee, service identity, or delegated actor |
| Actions | Read, update, delete, export, approve, grant/revoke |
| Resource types | Case, order, invoice, account, role, file, or record |
| Tenant/ownership scope | How tenant, owner, assignment, and project are resolved |
| Policy | RBAC/ABAC, object-level, and field-level rules |
| Execution semantics | All-or-nothing or partial success |
| Transaction model | DB transaction, outbox, saga, or per-item commit |
| Async behavior | Queue, worker identity, expiry, cancellation, and re-authorization |
| Idempotency | Batch/item key, deduplication scope, and retention |
| Limits | Max items, payload, concurrency, rate, and export size |
| Response policy | Error granularity, enumeration protection, and result schema |
| Audit | Per-batch/per-item fields, retention, and monitoring |
| Approval/consent | Threshold, approver, ticket, and expiry |
| Evidence/lifecycle | Test cases, owner, status, and review date |

Never store raw tokens or sensitive data in the inventory. Reference policies, API specs, and audit schemas instead. Note explicitly whether the batch supports cross-tenant operations; if so, document how each tenant and its corresponding permissions are verified.

## Batch authorization discovery and assessment process

### 1. List batch entry points

Locate APIs accepting multiple IDs, bulk updates/deletes, exports, imports, admin operations, role assignments, scheduled jobs, and queue consumers. Identify owners, actor types, resource types, and environments.

### 2. Trace authorization context

Determine where actor, tenant, role, assignment, purpose, and approval originate. Check whether context is built server-side or taken from client-controlled bodies/headers/queries.

### 3. Verify object and field authorization

Trace every resource ID through queries, policy decisions, and mutations. Check tenant/owner, action, state transitions, and field allowlists. Look for code checking only endpoint roles or applying one tenant ID across the whole batch.

### 4. Determine execution semantics

Read API contracts to see whether all-or-nothing or partial success applies. Inspect transactions, external side effects, retries, duplicates, and mid-flight failure states.

### 5. Check async, cache, and concurrency

Verify workers re-authorize at runtime, jobs support expiry/cancellation, caches invalidate properly, version checks prevent TOCTOU, and idempotency scopes by actor/tenant/action.

### 6. Evaluate responses, limits, and data protection

Inspect enumeration resistance, error granularity, pagination cursors, export fields, row-level filters, batch size, rate limits, concurrency, auditing, and log redaction.

### 7. Conduct scoped testing

Use test actors, simulated tenants, and synthetic resources. Test valid/invalid IDs, cross-tenant resources, mixed permissions, duplicates, stale grants, concurrent updates, partial failures, replays, and exports. Never use real customer accounts or data out of scope.

### 8. Document, prioritize, and update inventory

Record endpoint/job, actor, action, resource scope, policy, semantics, transactions, async behavior, limits, auditing, owner, and evidence. Track remediation and update when adding actions, fields, resources, or workers.

## Example: batch ticket status update

A support API allows agents to update up to 50 assigned tickets. The agent submits a list of IDs and a new status. The API contract selects all-or-nothing: if any ticket is out of scope or disallows the transition, the entire batch is rejected and no tickets change status.

~~~typescript
type BatchUpdateRequest = {
  ticketIds: string[];
  newStatus: "pending" | "resolved";
};

async function batchUpdateTickets(ctx, request: BatchUpdateRequest) {
  const actor = requireAuthenticatedEmployee(ctx);
  const ids = validateUniqueIds(request.ticketIds, { maxItems: 50 });
  const action = "ticket.status.update";

  return database.transaction(async (tx) => {
    const tickets = await tx.tickets.findForUpdate({
      ids,
      tenantIds: actor.authorizedTenantIds
    });

    if (tickets.length !== ids.length) {
      throw new GenericNotFoundOrDeniedError();
    }

    for (const ticket of tickets) {
      await authorization.require({
        actor,
        action,
        resource: ticket,
        context: {
          assignedTeamId: ticket.assignedTeamId,
          currentStatus: ticket.status
        }
      });

      requireAllowedTransition(ticket.status, request.newStatus);
    }

    for (const ticket of tickets) {
      await tx.tickets.update({
        id: ticket.id,
        tenantId: ticket.tenantId,
        expectedVersion: ticket.version,
        changes: { status: request.newStatus }
      });
    }

    await tx.auditOutbox.insert({
      actorId: actor.id,
      action,
      resourceIds: tickets.map((ticket) => ticket.id),
      result: "allowed",
      requestId: ctx.requestId
    });
  });
}
~~~

This is pseudocode, not a library-specific API. Ensure `findForUpdate` locks or checks versions appropriately, tenant scope comes from server-side context, and updates check affected row counts/versions. The policy engine must evaluate the actor on each ticket. If any update fails, the transaction rolls back all database changes; the audit outbox commits in the same transaction so false successes are never recorded. External side effects should emit post-commit via the outbox. If the batch is denied and the transaction rolls back, record security denial audits via an external audit sink or separate transaction post-rollback; never place denial events solely inside a transaction about to abort.

### Points to verify in the example

- `authorizedTenantIds` comes from verified memberships, not the request body.
- Queries load only tickets within tenant scopes the actor can access.
- ID counts are capped and duplicates handled per contract.
- Each ticket is checked for assignment, action, and state transitions.
- No information is returned about non-existent or out-of-scope tickets.
- Transactions/row locks/version checks mitigate TOCTOU.
- Audit outbox records success only when the transaction commits.
- Retries need idempotency keys bound to actor, tenant, action, and ID list.

## Example: bulk export with partial success

A reporting tool lets analysts export up to 500 invoices within their assigned tenant. Each invoice is checked for row-level and field-level permissions. Out-of-scope invoices are excluded per contract without revealing their names or states. Files contain only permitted fields, reside in private storage, and carry expiring download links.

| Scenario | Expected result |
|---|---|
| Invoice belongs to tenant and actor holds export permission | Included in file per field allowlist |
| Invoice belongs to another tenant | Excluded from file; response discloses neither tenant nor owner |
| Actor has view permission but lacks bulk export | Export function denied |
| A sensitive field is disallowed | Masked or omitted |
| Batch exceeds 500 items | Rejected or requires chunked jobs per contract |
| Job runs after grant is revoked | Worker re-authorizes and stops/excludes items per policy |
| Download link expires | Cannot redownload without re-authenticating and issuing a new link |
| Job retried after file already created | Idempotency prevents duplicate files/side effects beyond policy |

Partial success works well when invoices are independent. If an export must guarantee a consistent snapshot, define when data, versions, and permissions are evaluated; never assemble a single file from inconsistent snapshots without notifying the client.

## Batch authorization risk prioritization

Factors to evaluate:

- Can the batch touch multiple tenants or multiple owners?
- Does object-level authorization run for every single resource?
- Can the actor supply tenant/owner/role/action in the payload?
- Does the endpoint suffer from mass assignment or expose internal fields?
- Do responses leak ID existence, tenant, or state for unauthorized items?
- Can partial success produce inconsistent side effects?
- Do async workers re-authorize after permission changes?
- Do caches/cursors/idempotency ignore actor or tenant?
- Are batch size, rate, and concurrency bounded?
- Do exports enforce row/field authorization and file protection?
- Do audits provide sufficient per-item evidence for investigation?

| Priority | Indicative signs | Action |
|---|---|---|
| Urgent | Batch can read/modify/delete cross-tenant data or grant unauthorized admin rights | Block function or narrow scope per incident process, investigate side effects, and revoke permissions |
| High | Checks only endpoint role, workers skip re-authorization, exports lack row filters, or responses enable enumeration | Add object/field authorization, tenant scoping, worker checks, and response policies |
| Medium | Unclear partial-success semantics, idempotency, auditing, or concurrency | Standardize contract, add per-item results, and test failures |
| Low | Clear scope, per-item policy, limits, and complete auditing | Maintain change-driven reviews |

Actual priority depends on data types, actions, resource volume, actor privileges, and recoverability. A batch role-assignment bug can carry a far larger blast radius than a batch read bug of equal item count.

## Testing and post-remediation verification

Testing must prove each resource is processed strictly within valid scope:

- Actors lacking endpoint permission are denied.
- Actors holding endpoint permission without permission on a specific resource are denied per policy.
- Batches containing items from another tenant cause no out-of-scope reads or mutations.
- Mixed permissions follow documented all-or-nothing or partial-success behavior.
- Altering tenant/owner/role/action in payloads does not expand privileges.
- Disallowed fields cannot be mass-assigned.
- Responses do not leak out-of-scope resources via messages, counts, or unnecessary timing differences.
- Duplicate IDs and request replays cause no duplicate side effects.
- Ownership/role changes between check and use are caught.
- Job workers check execution-time permissions per policy.
- Expired or revoked grants lose validity for queued jobs.
- Cursors/pagination cannot be tampered with to swap tenants or filters.
- Exports enforce row-level and field-level authorization.
- Batch size, concurrency, rate, and export bytes are bounded.
- Audits record batch IDs and per-item outcomes without secrets.
- Transaction rollbacks or partial results accurately reflect committed state.

Use synthetic data, test tenants, and test actors. Test cross-tenant behavior with simulated accounts in an approved environment; never test IDOR on real customer data or submit destructive batches out of scope.

## Maintaining the batch authorization inventory across the lifecycle

Batch authorization evolves when adding endpoints, resources, fields, workers, or permissions. Re-review when:

- Adding bulk read/update/delete/export/import or admin actions.
- Adding resource types, tenant dimensions, or ownership rules.
- Changing RBAC/ABAC policies, role mappings, or delegations.
- Changing all-or-nothing/partial-success semantics.
- Moving processing from synchronous to queue/worker flows.
- Changing transactions, retries, idempotency, or concurrency models.
- Adding fields to batch DTOs or responses.
- Changing pagination/cursors, filters, or sorting.
- Changing cache keys, TTLs, or invalidation.
- Changing approval, ticket, consent, or audit requirements.
- Discovering BOLA, cross-tenant access, enumeration, or duplicate side effects.

Include object-level authorization tests, tenant isolation tests, and contract tests in CI. Review batch endpoints when API versions change; ensure docs state limits, result semantics, and retries. When retiring endpoints, revoke related route/service permissions, worker subscriptions, tokens, and scheduled jobs.

Useful metrics include percentage of batch endpoints with owners, percentage with per-item authorization, cross-tenant finding count, denied item rate, batches exceeding quotas, percentage of async jobs re-authorizing, duplicate side-effect count, exports missing field policies, and completeness rate of per-item audits.

## Common misconceptions

- **Permission to call an endpoint means permission on all IDs.** Endpoint permission does not replace object-level authorization.
- **Checking tenant once is enough.** Batches may contain resources from other tenants; verify each resource's scope.
- **The client sent a tenant ID so the backend can trust it.** Tenant context must be resolved or verified server-side.
- **Filtering results in the frontend is sufficient.** The backend and data queries must enforce authorization.
- **Partial success is merely a response format.** It impacts transactions, side effects, retries, and per-item auditing.
- **HTTP 200 means the whole batch succeeded.** Contracts need explicit overall and per-item statuses.
- **Once a job is authorized at enqueue time, the worker can run forever.** Permissions, assignments, approvals, and resource states can change before execution.
- **Cached allow decisions can be shared across all items.** Decisions must bind actor, action, resource, tenant, and policy context.
- **Random IDs are hard to guess so authorization isn't needed.** IDs are not access control mechanisms.
- **Exports are just ordinary batch reads.** Exports create data copies requiring dedicated permissions, masking, storage, expiry, and auditing.
- **Database transactions guarantee all side effects.** Emails, webhooks, payments, and queues require outbox/saga/idempotency patterns.
- **Auditing one summary event is enough.** Batch investigations require per-item outcomes and actor/resource scopes.

## Self-check

1. How does batch authorization differ from endpoint authorization?
2. Why must permissions be verified on every individual resource and action?
3. Distinguish all-or-nothing from partial success; when is each appropriate?
4. How can cross-tenant batches cause data leakage?
5. How can item-by-item responses become an enumeration channel?
6. How does TOCTOU arise in synchronous and asynchronous batches?
7. Why must workers re-check permissions when executing jobs?
8. How does field-level authorization prevent mass assignment?
9. Which row, field, file, and link controls do exports require?
10. What must per-item audits store for investigation without leaking secrets?

## Conclusion

Batch authorization controls permissions over a set of resources where each item may differ in tenant, owner, state, and allowed actions. Secure design requires server-side actor verification, per-resource object/field/action checks, explicit all-or-nothing or partial-success semantics, tenant boundary protection, and handling of TOCTOU, transactions, retries, caches, and async workers. Bounding batch sizes, protecting responses from enumeration, governing bulk exports, and recording per-item audits prevent a bulk request from becoming a high-blast-radius privilege bypass.
