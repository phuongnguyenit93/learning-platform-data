# Auditing Role Assignments: Auditing the Granting and Revocation of Roles

In an authorization system, a **role assignment** is a relationship binding a role to a subject within a defined scope. For example, user `u_42` is assigned the `project_editor` role for project `p_17` belonging to tenant `t_acme`. Because this binding typically enables a subject to perform multiple actions across many resources, a single small change can significantly expand or narrow access.

**Auditing role assignments** is the process of creating and protecting evidence of requests, approvals, executions, denials, or revocations of role assignments. The goal is to answer: *Who did what, for whom, with which role, in which tenant and scope, at what time, under which authorization decision, with what actual outcome, and why?*

This lesson belongs to the **Audit** topic of `SECURITY_AUTHORIZATION_FUNDAMENTALS`. The concepts are grounded in authorization by **subject – action – resource – context**, covering RBAC, ABAC, object-level permissions, tenants, server-side enforcement, policy management, auditing, and testing access control vulnerabilities.

## Learning Objectives

After this lesson, learners can:

1. Distinguish role grant/revocation history from authentication logs, authorization decision logs, and resource access logs.
2. Design audit events with sufficient information to investigate permission changes in multi-tenant and multi-resource-scope systems.
3. Record audits consistently with role assignment data, even when transactions fail, requests are denied, or messages are reprocessed.
4. Establish control, monitoring, and testing rules to detect improper grants, privilege escalation, and lost change trails.

## 1. What Needs to Be Audited

A role assignment relationship can be modeled as:

```text
RoleAssignment = (tenant, subject, role, scope, effective time, status)

Example:
  tenant   = t_acme
  subject  = user:u_42
  role     = project_editor
  scope    = project:p_17
  status   = active
```

For a permission-granting action, the system must evaluate at least:

- **Acting subject (actor):** the administrator, service account, or automated process requesting the change. The actor differs from the **receiving subject (target subject)**.
- **Action:** `role_assignment.grant`, `role_assignment.revoke`, or an action with equivalent effect.
- **Resource:** the role assignment relationship itself being created/revoked, along with the role, receiving subject, and resources within the applicable scope.
- **Context:** tenant, scope, timestamp, access method, authentication session, approval requirements, active policy, and the relationship between actor and target.

**Authentication** answers who the actor is. **Authorization** answers whether the actor is allowed to grant/revoke this role. **Auditing** records evidence of the request, decision, and outcome of the operation. All three steps must work together, each with its own responsibility.

| Event | Example | Audit purpose |
| --- | --- | --- |
| Successful role grant request | Admin A grants `project_editor` to B on `p_17` | Proves who granted it, what access was granted, and that state changed |
| Successful role revocation | Admin A revokes `project_editor` from B | Determines when and why the permission ceased to be effective |
| Denied request | B requests `tenant_admin` for themselves | Detects privilege escalation attempts, even though data did not change |
| Valid request that does not alter state | Retry of granting an already-existing role | Distinguishes repeated operations from new grants |
| Technical failure | DB write error during role grant | Prevents falsely recording a successful grant |

Changes to **role definitions** (adding new permissions to a role), **policies**, **tenant memberships**, or **scope hierarchies** can also alter effective permissions. They require separate audits linked to assignment history; looking at role assignment history alone is insufficient to reconstruct full permissions at a past point in time.

## 2. What Must an Audit Event Capture?

Key fields for each record:

| Group | Suggested fields | Meaning |
| --- | --- | --- |
| Event identification | `event_id`, `event_type`, `occurred_at` | Distinguishes events, change type, UTC timestamp |
| Tenant and scope | `tenant_id`, `scope.type`, `scope.id` | Specifies tenant boundary and permission scope, avoiding confusion between tenant-wide and project access |
| Acting principal | `actor.type`, `actor.id` | Identifies the user or service identity performing the action |
| Affected principal | `target.type`, `target.id` | Distinguishes who grants from who receives/loses access |
| Changed privilege | `role.id`, `role.version`, `assignment_id` | Ties the event to a specific role and role assignment |
| Result | `outcome`, `reason_code` | `succeeded`, `denied`, `failed`, or `no_op`, with standardized reason |
| State | `before`, `after` | Shows the relationship before and after the operation; for new grants, `before` is typically `null` |
| Investigative context | `request_id`, `trace_id`, `source` | Correlates API requests, cross-service execution chains, and change sources |
| Policy evidence | `policy_version`, `decision`, `approval_id` | Reconciles server decisions against the policy/approval at execution time |
| Justification | `reason`, `ticket_id` | States business rationale, support request, or onboarding batch |

For processes running on behalf of a user, separate the **technical actor** (e.g., `service:identity-sync`) from the **initiator** (e.g., `user:u_admin_9`). Never log every service-executed operation under a generic actor like `system` when specific identity information is available.

Example of a **successfully committed grant** record (IDs are illustrative):

```json
{
  "event_id": "evt_83a1",
  "event_type": "role_assignment.granted",
  "occurred_at": "2026-11-28T10:20:31Z",
  "tenant_id": "t_acme",
  "actor": { "type": "user", "id": "u_admin_9" },
  "target": { "type": "user", "id": "u_42" },
  "role": { "id": "project_editor", "version": "v3" },
  "scope": { "type": "project", "id": "p_17" },
  "assignment_id": "ra_205",
  "outcome": "succeeded",
  "before": null,
  "after": { "status": "active", "role_id": "project_editor" },
  "reason": { "code": "project_onboarding", "ticket_id": "IAM-193" },
  "authorization": { "decision": "allow", "policy_version": "v12" },
  "request_id": "req_8f2",
  "trace_id": "trace_907",
  "source": "admin_api"
}
```

Upon revocation, the corresponding event uses `event_type: "role_assignment.revoked"`, `before.status: "active"`, `after.status: "revoked"`, and the same `assignment_id`. When changing scope from project A to B, a transparent approach is to record a **revoke** of the old binding followed by a **grant** of the new binding, sharing a `change_set_id` so investigators can link both events.

For denied requests, use a type like `role_assignment.grant_denied`, `outcome: "denied"`, `reason_code: "insufficient_privilege"`, and **do not fabricate an `after` state for a non-existent binding**. There is no need to log the entire error response body; stable reason codes aid monitoring and limit information leakage.

## 3. Role Granting Flow with Auditing

A typical flow takes place on the **server**:

```mermaid
flowchart TD
    A[Receive role grant request] --> B[Authenticate actor and resolve trusted tenant]
    B --> C[Check target, role, scope, and policy]
    C --> D{Allowed?}
    D -- No --> E[Record denied event]
    E --> F[Return 403 or appropriate error code]
    D -- Yes --> G[Transaction: write assignment + audit + outbox]
    G --> H{Commit succeeded?}
    H -- No --> I[Rollback, record failure appropriately]
    H -- Yes --> J[Return saved status]
    J --> K[Worker publishes outbox to audit/SIEM store]
```

### 3.1. Checks Before Granting a Role

The server must determine `tenant_id` from the authenticated identity and trusted context; never treat a tenant or role sent from a browser as proof that the user is authorized to act. The authorization decision must evaluate simultaneously:

1. Does the actor have `role_assignment.grant` permission in the corresponding tenant and scope?
2. Is the actor authorized to **delegate this specific role**? A `project_admin` might be permitted to grant `project_viewer` but not `tenant_owner`.
3. Does the target belong to the tenant and qualify to receive the role at the chosen scope?
4. Does the role exist, remain active, and apply to the right scope type?
5. Are ABAC rules, separation of duties, self-grant restrictions, multi-level approvals, or privileged policies satisfied?

These questions are especially critical in multi-tenant systems: the same `project_editor` role with `scope=project:p_17` is completely different from `scope=tenant:t_acme`. DB queries, caches, background APIs, and batch jobs must all preserve tenant boundaries.

### 3.2. Writing Changes and Audits in the Same Transaction

For successful operations, the practical principle is to **consider a role grant/revocation successful only when both the role state and the audit evidence commit together**. If the role is written first and the log is written afterward in an unguaranteed step, network errors or crashes can produce untracked permissions.

Simplified PostgreSQL data model example:

```sql
CREATE TABLE role_assignments (
    id             uuid PRIMARY KEY,
    tenant_id      text NOT NULL,
    principal_id   text NOT NULL,
    role_id        text NOT NULL,
    scope_type     text NOT NULL,
    scope_id       text NOT NULL,
    granted_at     timestamptz NOT NULL DEFAULT now(),
    revoked_at     timestamptz
);

-- Only one active assignment of the same role per principal/scope.
CREATE UNIQUE INDEX uq_active_role_assignment
    ON role_assignments
       (tenant_id, principal_id, role_id, scope_type, scope_id)
    WHERE revoked_at IS NULL;

CREATE TABLE authorization_audit_events (
    event_id      uuid PRIMARY KEY,
    tenant_id     text NOT NULL,
    occurred_at   timestamptz NOT NULL DEFAULT now(),
    event_type    text NOT NULL,
    actor_id      text NOT NULL,
    target_id     text,
    assignment_id uuid,
    outcome       text NOT NULL,
    request_id    text,
    payload       jsonb NOT NULL
);
```

In real environments, add foreign-key constraints, query indexes, data partitioning, retention policies, and business-required fields. The example above illustrates the distinction between the **current state table** and the **event evidence table**.

The TypeScript pseudocode below emphasizes transaction boundaries and duplicate handling:

```ts
async function grantRole(input: GrantInput, context: AuthContext) {
  try {
    return await db.transaction(async (tx) => {
      const tenantId = context.tenantId; // Taken from server-verified context.
      const target = await tx.principals.requireInTenant(input.targetId, tenantId);
      const role = await tx.roles.requireAvailable(input.roleId, tenantId);
      const scope = await tx.scopes.requireInTenant(input.scope, tenantId);

      // Evaluate policy on the server against currently active data.
      const decision = await policy.canGrantRole({
        tx, actor: context.actor, tenantId, target, role, scope,
      });
      if (!decision.allowed) {
        throw new AuthorizationDenied(decision.reasonCode);
      }

      // insertIfAbsent leverages the UNIQUE index to handle concurrent requests.
      const { assignment, created } = await tx.roleAssignments.insertIfAbsent({
        tenantId, targetId: target.id, roleId: role.id, scope,
      });
      if (!created) return { assignment, changed: false };

      const event = buildAuditEvent({
        type: "role_assignment.granted",
        actor: context.actor, tenantId, target, role, scope,
        assignment, decision, before: null,
        after: { status: "active" },
        requestId: context.requestId,
      });

      await tx.authorizationAuditEvents.insert(event);
      await tx.outbox.insert({ id: event.event_id, payload: event });
      return { assignment, changed: true };
    });
  } catch (error) {
    if (error instanceof AuthorizationDenied) {
      // Record denied attempts outside the rolled-back transaction using a protected sink.
      await deniedAuditSink.append({
        action: "role_assignment.grant", actor: context.actor,
        tenantId: context.tenantId, targetId: input.targetId,
        reasonCode: error.reasonCode, requestId: context.requestId,
      });
    }
    throw error;
  }
}
```

`insertIfAbsent`, `requireInTenant`, `canGrantRole`, and `deniedAuditSink` are **illustrative** interfaces that must be implemented according to your DB, policy engine, and error design. In systems requiring strict consistency, policy checks and policy version reads must be resilient against the actor's permissions being revoked **between evaluation and commit** (TOCTOU)—for instance, using appropriate transactions, locks, or version checks before writing.

Writing to an **outbox** in the same transaction enables workers to deliver events to a queue, SIEM, or separate audit store after commit. If a worker resends due to a lost ACK, consumers must be **idempotent on `event_id`**. Never assume a message broker guarantees exactly-once delivery. Per-`assignment_id` sequence numbers can be added to preserve grant/revoke ordering; you do not need to assume global total ordering across every event in the system.

If a role grant request is denied, there is no assignment change to commit; a **denied** event should be recorded via a protected path separate from the rolled-back transaction. For high-privilege systems, clearly specify how to handle audit write unavailability; a common policy is to deny sensitive operations so new permissions are never created without evidence. Never report `granted` simply because an endpoint returned HTTP 200 or a task was queued.

### 3.3. Revocation, Retries, and Special Cases

When **revoking**, the audit must pinpoint the exact assignment and its actual before/after states. Updates should include a condition like `revoked_at IS NULL` to distinguish a real revocation from a repeated request. If two revoke requests arrive concurrently, only the request that actually changes state is recorded as `role_assignment.revoked`; the other can be recorded as `no_op` or return an idempotent result per the API contract.

Scenarios requiring explicit design decisions:

- **Self-granting:** the actor is also the target. May be forbidden outright for privileged roles or require separate approval; the audit must preserve both identities.
- **Service accounts:** record the executing service identity, the initiator, and workflow/ticket links if present.
- **Identity provider sync:** record source `identity_sync`, sync session, input entity, and reconciliation mechanism; never automatically treat synced changes as administrator-approved.
- **Temporary grants:** store `valid_from`/`expires_at`, record grant and expiration/revocation events, and define how expiration is enforced.
- **Bulk changes:** each assignment needs an individual trail and a shared `batch_id`; a summary line like “updated 5,000 users” is insufficient to investigate who received which role.
- **Inherited roles:** record the directly assigned scope; when investigating effective permissions, account for hierarchy and the role/policy versions at that time.

## 4. Protecting Integrity and Privacy of Audit Logs

Audit logs are security evidence and require stricter controls than regular application logs:

| Threat | Mitigation |
| --- | --- |
| Someone authorized to grant roles can also edit/delete logs | Separate event writing from admin privileges, restrict or forbid direct UPDATE/DELETE, ship copies to append-only/WORM storage if required |
| Compromised service alters history | Use dedicated access controls, encrypt data in transit, monitor audit store access, and use tamper-detection like signatures/hash chains where needed |
| Logs lack details for investigation | Standardize schema; require tenant, scope, actor, target, role, outcome, and correlation IDs for appropriate event types |
| Logs contain sensitive data | Never log passwords, session cookies, JWTs, API keys, tokens, secrets, or full personal profiles; store only IDs and minimal information |
| Events lost during queue failures | Transactional outbox, backoff retries, dead-letter queue, backlog alerts, and idempotent consumers |
| High log volume or slow retrieval | Index by tenant, actor, target, role, timestamp; partition, retain, and archive per organizational policy |

Event timestamps should use UTC with synchronized clocks. Capturing both the business operation time (`occurred_at`) and audit ingestion time (`ingested_at`) helps analyze latency. Never rely on IP addresses as primary identity; IP and user agent are contextual metadata and must be evaluated under personal data policies before storing.

A multi-tenant audit store must also block cross-tenant read queries. A user with audit permissions for Tenant A must not read events from Tenant B, even if events share a `request_id` or service. Log accesses or exports of especially sensitive audit data should themselves be audited.

## 5. Investigating Incidents Using Role Assignment Audits

Suppose on November 28 user `u_42` unexpectedly has permission to edit data in `p_17`. The investigation team can:

1. Identify active roles/scopes from the assignment table, then query events matching `tenant=t_acme`, `target=u_42`, `scope=p_17` prior to discovery.
2. Locate `role_assignment.granted`, checking actor, API/service source, approval ticket, `request_id`, and `trace_id`.
3. Inspect the policy version and the **actor's permissions at grant time**, rather than inferring the past from current permissions.
4. Check whether the role definition changed, scope parent-child hierarchy changed, or the user was added to a group/tenant after the grant.
5. Correlate resource access events after grant time; if an improper grant is confirmed, revoke the permission, record the revoke event, and initiate incident response.

If a query only returns `2026-11-28 admin updated user`, that evidence cannot establish which role, scope, or target was affected. Standardizing audit events up front is essential for reproducible investigations.

Example query to find successful changes by target:

```sql
SELECT occurred_at, event_type, actor_id, target_id,
       assignment_id, payload
FROM authorization_audit_events
WHERE tenant_id = 't_acme'
  AND target_id = 'u_42'
  AND outcome = 'succeeded'
  AND event_type IN ('role_assignment.granted', 'role_assignment.revoked')
ORDER BY occurred_at, event_id;
```

**Important limitation:** role assignment audits prove how an assignment changed, but reconstructing past **effective permissions** may also require role version history, policies, group memberships, scope relationships, and ABAC decisions. Audit events must never be used as an authorization enforcement mechanism in place of request-time checks.

## 6. Monitoring and Alerting

Audit logs provide operational value only when security teams can detect anomalous changes and query the evidence. Useful monitoring rules include:

- Granting or revoking privileged roles such as `tenant_owner`, `security_admin`, or `billing_admin`.
- An actor self-granting permissions, granting to inactive accounts, or acting outside normal administrative scope.
- Repeated `grant_denied` events for privileged roles or across multiple tenants within a short period.
- One actor granting roles in bulk, or a rapid `grant` → sensitive data access → `revoke` sequence.
- Privileged role changes outside normal operating hours or lacking an `approval_id`/ticket when policy mandates one.
- Unusual spikes in audit delivery latency, outbox backlog, or large discrepancies between event counts and committed assignment changes.

Alerts should include tenant context, privilege level, actor, target, and request source to reduce false positives. Permissions to view alerts and audit data must also be restricted so the monitoring system does not become a cross-tenant sensitive-data leak path.

## 7. Testing Role Assignment Auditing

Beyond testing API `allow/deny` results, test the **correspondence between permission state and audit evidence**:

| Scenario | Authorization expectation | Audit expectation |
| --- | --- | --- |
| Valid admin grants role to target in same tenant/scope | Creates one active assignment | Exactly one `granted` event with actor, target, tenant, role, scope, and post-commit state |
| Unauthorized user requests role grant | Returns 403, no data change | `grant_denied` event with standardized reason; no `granted` |
| Cross-tenant role grant request | Denied on the server | Attempt trace recorded without leaking target tenant data to caller |
| Retrying a successful request | No duplicate assignment created | No second `granted` event recorded for the same actual change |
| Audit write transaction fails | Assignment must not commit if auditing is mandatory | No phantom `granted` or divergent state |
| Two concurrent requests grant same role/scope | No two active assignments | Audit reflects exactly one actual creation; the other is retry/no-op |
| Revoking an existing role | Permissions expire per enforcement mechanism | `revoked` event with same `assignment_id` and accurate before/after |
| Outbox worker delivers duplicate | Permission data unchanged | SIEM/consumer deduplicates by `event_id` |
| Role definition modified after grant | Effective permissions may change | Separate audit for role/policy change with version link for investigation |

For integration tests, verify outcomes by querying **both the assignment table and the audit table** after the transaction finishes, rather than only checking the HTTP response or asserting that a mock was called. Essential security tests include IDOR (swapping `targetId`), role escalation, cross-tenant attempts, cross-scope attempts, self-granting, and direct API calls bypassing the admin UI.

## 8. Hands-on Exercise

A SaaS application has tenant `t_red`, project `p_alpha`, manager `u_mgr`, and developer `u_dev`. `u_mgr` is permitted to manage roles in `p_alpha` but is **not** permitted to grant `tenant_owner` or alter roles in `t_blue`.

Design the handling and audit flow for three requests:

1. `u_mgr` grants `project_viewer` to `u_dev` in `p_alpha`.
2. `u_mgr` grants `tenant_owner` to themselves in `t_red`.
3. `u_mgr` grants `project_viewer` to a user belonging only to `t_blue`.

**Reference solution:** Request 1 can succeed if target, role, and policy are valid; write one `granted` event after commit, including tenant `t_red` and scope `p_alpha`. Request 2 must be denied by grantable-role checks and self-elevation rules; record `grant_denied` and create no assignment. Request 3 is blocked at the membership/tenant check and logs a denied attempt per logging policy, avoiding returning internal details about another tenant's user. Retry Request 1 and run two concurrent Request 1 calls: only one active assignment and one real change event are created.

When implementing this yourself, also answer: *What happens if the audit DB or outbox fails? What if a worker resends the same event? Who is authorized to read and delete audits? When `project_viewer`'s definition changes, how do you prove `u_dev`'s permissions at an earlier point in time?*

## 9. Key Principles to Remember

A trustworthy role assignment audit mechanism must clearly record **actor, target, role, scope, tenant, decision, outcome, timestamp, and investigative context**. Audits are generated along the server execution path, bound to committed assignment state, protected against duplicate writes, and guarded against unauthorized modification or deletion. The system must also capture denied attempts and related role/policy history so auditors can prove not only *that permissions changed*, but also *why that change was permitted*.
