# Auditing Permission Changes: Auditing Every Access Control Modification

When a member is promoted from **reader** to **admin**, the system has just changed the scope of data and actions that person can access. If an incident occurs later, the question that needs to be answered is not only “Who currently has admin permissions?” but also **who granted those permissions, when, in which tenant, based on what authority, how the permissions differed before and after, and whether the operation was successfully applied**.

**Auditing permission changes** is the mechanism for recording permission change events in a structured, trustworthy, and reconcilable form. This is part of the **Audit** chapter in the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The lesson focuses on RBAC, ABAC, object-level permissions, tenant boundaries, server-side authorization checks, protecting audit history, and testing access flaws such as privilege escalation or cross-tenant permission changes.

## 1. Why Do Permission Changes Need Dedicated Auditing?

Suppose an enterprise has two independent organizations, **Tenant A** and **Tenant B**. In Tenant A, user An has the `owner` role, and Binh has the `reader` role.

An performs:

~~~http
PATCH /tenants/tenant-A/members/user-Binh
Content-Type: application/json

{
  "role": "admin",
  "expectedVersion": 7
}
~~~

A useful audit event needs to answer:

- **Who performed it?** `actor=user-An`, authenticated and authorized at the time of the change.
- **Whose permissions were changed?** `target=user-Binh`, never confused with the actor.
- **Within what scope?** `tenant=tenant-A`; permissions in Tenant B are unaffected.
- **What changed?** `role: reader → admin`, corresponding to the action `membership.role.update`.
- **Based on what?** Policy, policy version, active owner permissions, and the target resource data evaluated.
- **When and with what outcome?** Server timestamp, successful transaction, and request correlation ID.
- **Why was the change made?** Request/ticket ID or approval information if organizational process requires it.

An HTTP `PATCH 200` log does not fully answer those questions; a `current_role=admin` record in the database also does not show how that permission came to be.

### Distinguishing Audits from Operational Logs

| Record type | Primary purpose | Example |
|---|---|---|
| **Operational log** | Diagnosing application state, latency, errors | `PATCH /members took 82ms` |
| **Authorization decision log** | Explaining why a request was allowed/denied | `DENY: actor lacks membership.manage` |
| **Permission change audit** | Preserving the history of **permission changes that actually occurred** | `reader → admin`, actor/target/tenant, event and version |
| **Authentication log** | Recording sessions, logins, re-authentication | `step-up succeeded for actor` |

They can be correlated using `requestId`, `traceId`, `decisionId`, and `operationId`. An `authorization.ALLOW` event must not be treated as proof that permissions **actually** changed: the update operation can still fail or roll back.

## 2. Scope of Changes That Need Auditing

Changing permissions is not just updating a `role` column. It is necessary to identify all operations **capable of altering effective permissions** in the system's model.

| Category | Example | What needs to be recorded |
|---|---|---|
| **Role assignment (RBAC)** | Assigning, changing, revoking `reader/editor/admin` | Before/after role; actor, target, tenant |
| **Membership** | Inviting, activating, suspending, removing a member from a tenant | Before/after status; organization and target |
| **Object-level permission** | Sharing a file with a user/group; revoking edit access | Resource ID, permission type, granted subject, scope |
| **Policy / role definition** | Adding permission `billing.refund` to role `support` | Policy ID/version, changed rule/permission, approval |
| **Groups and relationships** | Adding a user to a group with report-viewing permissions | Group ID, before/after membership relation, approval source |
| **ABAC attribute** | Changing document classification from confidential to internal | Before/after security attribute, resource version |
| **Delegation / temporary grant** | Granting temporary access for 2 hours | Start/end validity, delegator, target, conditions |
| **Service account / API access** | Changing the scopes of a service principal | Permission scopes, responsible owner, expiration |

Operations involving a *permission boundary* such as changing the owner, disabling mandatory step-up enforcement, changing tenant isolation configuration, or activating privileged accounts also need to be audited according to their impact.

Some changes **indirectly** expand permissions for many people. For instance, adding `invoice.approve` to the `manager` role definition can affect every member holding that role. The audit needs to record the **policy version and rule change** clearly; it does not necessarily have to copy thousands of affected users into the same event. If impact analysis is needed, a separate report can be computed against a trustworthy snapshot/version.

## 3. Subject, Target, and Scope Must Be Separated

A permission-granting operation involves at least two identities:

- **Actor:** the user or service performing the operation (e.g., An).
- **Target / grantee:** the user, group, service account, or entity receiving or losing permissions (e.g., Binh).

If changing one's own role, the actor and target may be the same. Policy may forbid this or require independent approval, but the audit must preserve both roles so it is not misinterpreted.

The structure of an authorization decision before updating includes:

| Component | Example | Mandatory checks |
|---|---|---|
| **Subject** | An, `actorId=user-An` | Authenticated at the server; valid account status |
| **Action** | `membership.role.update` | Does policy grant permission for this operation? |
| **Resource** | Binh's membership | Which tenant does it belong to, is it active, what is the current role? |
| **Context** | Tenant A, recent authentication, policy version | Is the actor an owner of Tenant A itself; step-up/approval if required |

A `tenantId` in the URL or body is only the **requested tenant**. The server must verify that the actor has corresponding membership/permissions and that the target also belongs to the same tenant. Never let the client submit `actorId`, `actorRole`, or `approved: true` and treat them as trusted data.

### When Delegation, Impersonation, or Background Jobs Are Involved

If a support administrator acts **on behalf of** someone else, or an automated job modifies permissions:

- Record the **actual technical actor** (service principal, operation session).
- Record the **initiator** who triggered it if trustworthy evidence exists.
- Record the **delegation/impersonation context** and server-verified approval source.
- Avoid listing the end user as the actor when the command is executed by a system account without provable representation.

For example: `actor.type=service`, `actor.id=provisioning-worker`, `initiatedBy=user-HR-17`, `approvalId=approval-2026-42`. These attributes can be exploited if the system trusts an arbitrary client-supplied `X-User-Id` header; they must come from an authenticated and authorized channel.

## 4. Schema for a Permission Change Audit Event

Store events in append-only form with a versioned schema. The example below records a member promotion that has **committed** successfully:

~~~json
{
  "schemaVersion": "1",
  "eventId": "evt_95ad67",
  "eventType": "permission.changed",
  "occurredAt": "2026-11-28T12:20:00Z",
  "operationId": "op_6c21",
  "requestId": "req_240b",
  "traceId": "trace_889b",
  "sourceService": "identity-service",
  "actor": {
    "type": "user",
    "id": "user-An"
  },
  "action": "membership.role.update",
  "tenantId": "tenant-A",
  "target": {
    "type": "tenant_membership",
    "userId": "user-Binh"
  },
  "before": {
    "role": "reader",
    "status": "active",
    "version": 7
  },
  "after": {
    "role": "admin",
    "status": "active",
    "version": 8
  },
  "policyId": "tenant-membership-policy",
  "policyVersion": "2026-11-28.2",
  "authorizationDecisionId": "dec_911c",
  "approvalId": "change-REQ-482",
  "outcome": "committed"
}
~~~

The IDs and timestamps are illustrative only; they are not mandatory ID formats. An event must accurately reflect a **committed change**. If the API accepts the request at the handler layer but the database rolls back, an event with `outcome=committed` must not be emitted.

| Field | Meaning | Principle |
|---|---|---|
| `eventId`, `schemaVersion` | Event identification and schema compatibility | Unique, detects duplicate events |
| `occurredAt` | Server-recorded timestamp of the event | UTC, do not trust client time; do not assume exact commit time if captured before commit |
| `operationId`, `requestId`, `traceId` | Correlates requests, retries, traces | Choose trusted values, minimize PII |
| `actor` and `target` | Distinguishes who made the change from who received/lost access | Never swap, never omit technical actors |
| `tenantId`, `resource` | Scope where permissions actually changed | Use server-verified values |
| `action` | Business command | Stable name, do not rely solely on HTTP method |
| `before`, `after` | Effective state and direct permissions before/after | Record exact changed attributes; do not include secrets |
| `policyId`, `policyVersion` | Policy serving as basis | Tied to the policy version actually used for the decision |
| `authorizationDecisionId` | Links to the prior ALLOW decision | ALLOW does not replace the change event |
| `approvalId` | Approval evidence when required | Verifiable, do not trust client claims |
| `outcome` | Distinguishes commit from other outcomes | `permission.changed` is generally reserved for committed changes |

You can add `reason` or `ticketId` if the organization has a permission governance process. It is not required to store the requester's verbatim comment because it may contain personal data, customer names, or sensitive information. Prefer controlled reference codes.

**Before/after must capture the appropriate level of detail.** For role assignments, role and version suffice for direct change records. For policy definitions, you can store ID, version, added/removed permissions, or a secure reference to a protected diff. Deriving full effective permissions may depend on groups, role inheritance, ABAC, and other policies; do not claim that a `role: reader → admin` snapshot covers every effective permission.

## 5. Permission Change Flow with Reliable Auditing

~~~mermaid
sequenceDiagram
    participant U as Administrator
    participant API as API / PEP
    participant P as Policy / service
    participant DB as Database
    participant A as Audit pipeline

    U->>API: Send role change request
    API->>API: Authenticate, normalize parameters
    API->>DB: BEGIN transaction
    API->>P: Check actor/action/target/tenant
    P->>DB: Read and lock relevant memberships
    P-->>API: ALLOW or DENY
    alt DENY
        API->>DB: ROLLBACK / no update
        API->>A: Record separate denial event
        API-->>U: Appropriate 403 or 404
    else ALLOW
        API->>DB: UPDATE role with version precondition
        API->>DB: INSERT permission change audit + outbox
        API->>DB: COMMIT
        DB-->>API: Commit succeeded
        API-->>U: Result and operationId
        DB->>A: Consumer delivers committed event
    end
~~~

Core principles:

1. **Check before modifying:** accurately determine actor, tenant, action, target, and constraints such as owner role, tenant status, and mandatory approval/step-up.
2. **Read trusted before-values:** fetch from the database inside a transaction protected by row locks or versions, not from the request body or a stale snapshot.
3. **Apply conditional changes:** re-verify version and scope at write time to prevent TOCTOU.
4. **Persist audit in the same transaction:** update permissions and insert the audit event/outbox as one unit that commits or rolls back together.
5. **Publish after commit:** when events must be sent to external systems, use an outbox and consumer to avoid announcing a rolled-back change.
6. **Record DENY decisions separately:** a denied request **does not generate** `permission.changed`, though it may emit `authorization.decision=DENY` per audit policy.

No UI-only mechanism can guarantee these points. A UI can hide the edit button, yet users can still call the API directly; the backend must enforce policy on every permission-mutation path.

## 6. TypeScript Example: Updating a Role and Auditing in One Transaction

Suppose the `tenant_memberships` table has columns `tenant_id`, `user_id`, `role`, `status`, and `version`. This example policy allows an **active owner** of Tenant A to assign `reader/editor/admin` to **another active member**, while forbidding changing an `owner`'s role or changing one's own permissions.

This is **TypeScript pseudocode using business interfaces**; the `tx.*` methods represent contracts the project needs to implement on PostgreSQL or a suitable database.

~~~typescript
type Principal = {
  userId: string; // Obtained from the authenticated session
};

type Role = "reader" | "editor" | "admin" | "owner";

type ChangeRole = {
  tenantId: string;           // Requested tenant from URL
  targetUserId: string;
  newRole: "reader" | "editor" | "admin";
  expectedVersion: number;    // Target version seen by client
  operationId: string;        // Idempotency key for one intent
};

async function changeMemberRole(
  db: Database,
  actor: Principal,
  input: ChangeRole,
  ctx: { requestId: string; traceId?: string }
) {
  if (!isValidId(input.tenantId) || !isValidId(input.targetUserId) ||
      !Number.isSafeInteger(input.expectedVersion) ||
      input.expectedVersion < 0 ||
      !["reader", "editor", "admin"].includes(input.newRole)) {
    throw new BadRequestError();
  }

  return db.transaction(async (tx) => {
    // Lock memberships in a fixed order in real implementations
    // to reduce deadlocks between concurrent requests.
    const memberships = await tx.memberships.lockPair(
      input.tenantId,
      actor.userId,
      input.targetUserId
    );
    const actingMember = memberships.actor;
    const target = memberships.target;

    if (!actingMember || actingMember.status !== "active" ||
        actingMember.role !== "owner" ||
        !target || target.status !== "active" ||
        target.role === "owner" ||
        actor.userId === input.targetUserId) {
      throw new ForbiddenError();
    }

    if (target.version !== input.expectedVersion) {
      throw new ConflictError("STALE_MEMBERSHIP");
    }

    if (target.role === input.newRole) {
      // Depending on the API contract, this can be a controlled no-op.
      return { changed: false, version: target.version };
    }

    // Re-apply tenant, user, and role/version conditions on UPDATE.
    const result = await tx.memberships.updateRoleIfVersion({
      tenantId: input.tenantId,
      userId: input.targetUserId,
      expectedVersion: target.version,
      newRole: input.newRole
    });
    if (result.affectedRows !== 1) {
      throw new ConflictError("STALE_MEMBERSHIP");
    }

    await tx.permissionAudit.append({
      eventId: newUuid(),
      schemaVersion: "1",
      eventType: "permission.changed",
      occurredAt: tx.databaseTime(),
      operationId: input.operationId,
      requestId: ctx.requestId,
      traceId: ctx.traceId,
      actor: { type: "user", id: actor.userId },
      tenantId: input.tenantId,
      target: {
        type: "tenant_membership",
        userId: input.targetUserId
      },
      action: "membership.role.update",
      before: {
        role: target.role,
        status: target.status,
        version: target.version
      },
      after: {
        role: input.newRole,
        status: target.status,
        version: result.newVersion
      },
      policyId: "tenant-membership-policy",
      policyVersion: tx.activePolicyVersion(),
      outcome: "committed"
    });

    // If events must be exported to external systems, write to outbox
    // in this transaction and publish after commit.
    await tx.outbox.appendPermissionAuditReference(input.operationId);
    return { changed: true, version: result.newVersion };
  });
}
~~~

Functions such as `isValidId`, `newUuid`, `lockPair`, `updateRoleIfVersion`, `permissionAudit.append`, and `outbox.appendPermissionAuditReference` are examples that require concrete implementation. In production, you must also verify that `operationId` is a valid idempotency key and handle replays according to policy, rather than merely storing a client-supplied string.

### UPDATE Conditions and Versioning

Example SQL for `updateRoleIfVersion` (parameters bound by the server, never string-concatenated):

~~~sql
UPDATE tenant_memberships
SET role = $1,
    version = version + 1,
    updated_at = NOW()
WHERE tenant_id = $2
  AND user_id = $3
  AND version = $4
  AND status = 'active'
  AND role <> 'owner'
RETURNING version;
~~~

The parameters correspond respectively to `newRole`, `tenantId`, `targetUserId`, and `expectedVersion`. Returning zero rows indicates a conflict or policy violation; do not claim the update succeeded and do not emit a `permission.changed` event.

The `lockPair` function must lock the relevant memberships within the transaction while ensuring the condition that the actor is an owner **still holds at commit time**. If another code path modifies owners or roles while bypassing the same locking/policy mechanism, consistency is no longer guaranteed. All permission write paths must be unified, and database constraints applied wherever possible.

### Why Must Auditing Be in the Same Transaction?

If the update operation succeeds but writing the event fails, history will miss a real permission change. If the event is written beforehand and the UPDATE rolls back, history will falsely report a change that never committed.

For databases supporting transactions:

~~~sql
BEGIN;

-- 1. Check and lock subject/target records.
-- 2. UPDATE role with precondition, verify affected row count.
-- 3. INSERT audit event with before/after and operationId.
-- 4. INSERT outbox event if integration outside DB is needed.

COMMIT;
~~~

If the audit INSERT step fails, the transaction must **roll back the UPDATE as well** for change types requiring mandatory auditing. For flows with external side effects such as updating another provider's IAM, a single SQL transaction cannot roll back the external system. You must design a workflow/saga, `requested/applied/failed` state events, reconciliation mechanisms, idempotent retries, and a dedicated audit event for actual application; do not mark an external system change as `committed` before receiving proof of success.

## 7. Replays, Retries, and Concurrency

An administrator clicks “Save” twice, or a client retries a request after a timeout. If the system executes it twice, it may create two identical audit events, or execute a different action because state has changed.

Additional defenses:

- **Optimistic locking:** `expectedVersion` from the previously viewed record; when data has changed, return `409 Conflict` or `412 Precondition Failed` depending on HTTP convention.
- **Idempotency key:** `operationId` unique within the actor/tenant/action scope; the server stores a normalized payload fingerprint, status, and result. Retrying with the same key and same payload simply returns the processed result without creating further changes.
- **Data locking and preconditions:** when multiple admins edit the same membership concurrently, check role/version at UPDATE time.
- **Unique constraints:** e.g., a unique constraint on `(tenant_id, actor_id, operation_id)` in the command intake table, with events tied to that operation.
- **Duplicate outbox handling:** consumers use `eventId` to deduplicate because real-world delivery is typically *at-least-once*.

Note: the pseudocode in section 6 illustrates storing `operationId` in the audit record; it **does not implement the full idempotency mechanism**. Production implementations need a command intake table and a unique key claim mechanism **within the transaction**, comparing payload digests to reject the same key with different content and returning results consistently. Never use a client-supplied `operationId` as authorization grounds.

For role changes with no difference (reader → reader), define policy clearly: you may emit `permission.change_noop` in a separate event stream to record that the operation was requested; do not emit `permission.changed` if actual state did not change.

## 8. Audit Trails Must Be Tamper-Resistant, Reconcilable, and Access-Controlled

A history is only useful if the audited party **cannot easily alter or delete the trail**. Measures that can be combined:

| Measure | Purpose |
|---|---|
| **Append-only interface** | Only allows appending; API provides no edit/delete for audit events |
| **Database account separation** | Application role has appropriate INSERT privileges but no UPDATE/DELETE on audit tables |
| **Restricted audit store** | Only authorized personnel can read/export, separate from regular admin privileges |
| **Encryption and secure transport** | Reduces data exposure in transit and at rest |
| **Checksums/signatures/chaining** | Helps detect tampering or missing events when keys are properly implemented and protected |
| **WORM/retention policy** | Reduces ability to alter/delete during the required retention period |
| **Backups and reconciliation** | Recovery and gap detection when databases/pipelines fail |
| **Pipeline monitoring** | Alerts on lost, delayed, duplicated events, or append failures |

“Append-only” at the API or table-privilege level **does not automatically mean absolute immutability**: a superuser/DBA or infrastructure controller can still interfere without independent controls. Choose guarantees commensurate with risk: separating audit ownership, signed snapshots, write-only stores, or tamper-evident storage where needed.

An audit system must also protect **audit reads**. An admin of Tenant A does not automatically have permission to read Tenant B's history. Audits of role, group, and policy changes can leak internal permission structures; audit search, counts, and exports must also enforce tenant scoping and dedicated read policies.

**Do not log secrets:** raw access tokens, refresh tokens, OTPs, cookies, private keys, banking details, or unnecessary raw payloads. If hard-to-guess identifiers are needed while still correlating events, use surrogate tokens/tokenization or key-managed HMACs, and control re-identification risk. Free-text strings such as `reason`, User-Agent, or ticket titles must be escaped, length-bounded, and protected against log injection.

### Retention and Privacy

No single retention period fits every organization. Policy must define event types, retention duration, purpose, applicable legal/contractual requirements, evidentiary availability, and procedures for deletion or access restriction upon valid requests. Avoid putting unnecessary personal data into immutable records to reduce friction between audit preservation and data governance.

## 9. Reconciling Current Permissions Against Audit History

Audits are not only for post-incident investigation; they also help detect discrepancies between **current permissions** and **change history**.

Useful practices include:

1. **Periodic reconciliation:** compare current membership/role state against the chain of committed changes, accounting for initial state, migrations, and valid adjustments.
2. **Unusual high-privilege grants:** look for owner/admin grants outside normal workflows, outside business hours, or missing required approvals.
3. **Privilege churn:** granting and revoking high privileges within a short window; investigate causes before concluding a violation.
4. **Cross-tenant anomalies:** an actor attempting permission changes across multiple tenants outside assigned scope, or events with inconsistent `tenantId`s.
5. **Missing events:** permissions changed without a corresponding audit event; check bypass paths, migrations, background jobs, and the audit pipeline.
6. **Policy drift:** a role retains its name while underlying permissions changed; reconcile role/policy definition versions.

An illustrative query to fetch a user's role-change history within a tenant (run only in an authenticated audit tool with **tenant-level read authorization**):

~~~sql
SELECT occurred_at, actor_id, target_user_id,
       before_role, after_role, operation_id, approval_id
FROM permission_change_audit
WHERE tenant_id = $1
  AND target_user_id = $2
ORDER BY occurred_at DESC, event_id DESC
LIMIT 100;
~~~

In real applications, never grant end users raw query access to audit tables. Results must pass through an audit data protection policy. Data can be stored using the JSON schema in section 4 or normalized columns as in the sample query; both require appropriate indexes, retention, and access controls.

## 10. Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Storing only current role, omitting before/after | Cannot reconstruct grant/revocation history | `permission.changed` events with before/after states |
| Taking actor from body `changedBy` | Allows impersonating the granter | Derive actor from authenticated session/service principal |
| Omitting `tenantId` or trusting URL `tenantId` alone | Cannot trace actual scope, cross-tenant leakage | Verify actor/target/tenant server-side, store verified scope |
| Logging `ALLOW` as `permission.changed` | Reports a change even if UPDATE rolled back | Emit change event only inside a successful update transaction |
| UPDATE then write audit separately | UPDATE may succeed while audit is lost | Same transaction or reliable workflow for external systems |
| Write audit before UPDATE without rollback | False audit of a change that never happened | Control outcome and atomicity |
| Copying full user/profile into events | Duplicates sensitive data, complicates retention | Allowlist necessary fields |
| Emitting events repeatedly on operation retries | Inflates grant counts, breaks reconciliation | Idempotency + unique constraint + `eventId` |
| Recording new role without policy version | Cannot explain effective permissions at change time | Store appropriate policy/role definition version |
| Letting tenant admins view all system audits | Leaks other tenants' permission structures | Audit read authorization and tenant scoping |
| Allowing unmonitored audit edits/deletes | Destroys investigative trust | Append-only, write separation, independent store, integrity verification |
| Changing roles via direct scripts bypassing service | Unaudited, bypasses policy | Enforce audited mutation paths, restrict migration/DB privileges |

## 11. Permission Change Audit Test Matrix

Create at least two tenants, multiple users and roles, membership versions, and policies with/without approval or step-up requirements. Test both endpoints and database operations; compare **post-processing permissions** against **committed audit events**.

| Scenario | Operation outcome | Audit outcome |
|---|---|---|
| Owner A promotes Binh from reader to admin in A | Succeeds, version increments once | One `permission.changed` with accurate actor/target/tenant/before/after |
| Reader A tries to grant admin in A | 403, role unchanged | No `permission.changed`; may record `authorization.DENY` |
| Owner A tries to change role of Tenant B member | Denied / 404 masking target | No permission change event emitted for B |
| Unauthenticated caller sends request | 401 | `authentication.failed` if logged; never fabricate an actor |
| Owner A tries to self-promote or modify an owner | Denied per example policy | No successful change event emitted |
| Target's version changed since client read it | 409/412, stale update rejected | No committed change recorded |
| Two owners edit the same member concurrently | Only changes per concurrency rules | Audit matches commit order and real before/after |
| Client retries with same `operationId` and payload | No duplicate change applied | No duplicate `permission.changed` event |
| Same `operationId` with different payload | Rejected as conflict | Do not reuse prior event to validate new action |
| UPDATE succeeds in transaction but audit INSERT fails | Entire transaction rolls back | No new permission without history |
| Transaction rolls back after writing outbox | No permission change | Do not publish false `committed` event |
| Background job updates service account scope | Policy enforced | Service actor, initiator/approval if present and verifiable |
| Changing role definition affecting many users | Valid policy change | Record rule/permission diff and policy version |
| Audit reader in Tenant A queries Tenant B | Audit access denied | No leak of B's audits, including counts/exports |
| Submitting `reason` with newlines/JSON control chars | Operation handled safely | Event serializer escapes, no log injection |
| External audit collector disconnects | Transaction/outbox behaves per design | Retries/alerts, never reports applied externally without proof |

Additionally, verify:

- **Concurrency:** test DB isolation and row locking via integration tests; do not only mock policy functions.
- **Immutability:** application account lacks API/privileges to UPDATE/DELETE audits; unauthorized attempts must be denied.
- **Completeness:** reconcile committed role change counts against corresponding audit operations over a defined window; account for migrations with their own audit mechanism.
- **Source integrity:** actor, tenant, target, policy version, and approval come from server-verified data, never spoofable via client.
- **Data protection:** no exposure of raw tokens, OTPs, cookies, session secrets, or unnecessary PII payloads in audits, traces, dead-letter queues, or exports.
- **Durability:** test outbox retries, duplicate consumers, post-commit crashes, and recovery to ensure events remain reconcilable.

## 12. Implementation Checklist

- [ ] Enumerate actions **capable of changing effective permissions** (roles, memberships, groups, resource ACLs, policies, ABAC, service accounts).
- [ ] Authenticate actor, separate actor and target, and verify action/resource/tenant/context on the server.
- [ ] Evaluate RBAC/ABAC, object permissions, and high-risk conditions like step-up/approval at update time.
- [ ] Record **before and after** permissions along with policy/role version, action, scope, actor, target, timestamp, and `requestId`/`operationId`.
- [ ] Update permissions and insert audit/outbox atomically when in the same database; use workflows and real outcomes for external systems.
- [ ] Prevent races with locks/versions, prevent retries with idempotency, and never emit `permission.changed` for no-ops or rollbacks.
- [ ] Protect audits with append-only mode, restricted access controls, retention, and missing-event monitoring.
- [ ] Verify every permission write path from APIs, background jobs, migrations, and internal admin tools; perform reconciliation.
- [ ] Build a test matrix for insufficient roles, cross-tenant targets, stale data, audit failures, retries, PII, and log read permissions.

### Self-Check

1. In the event where An changes Binh's role, what values must `actor` and `target` have? Why can't we store just a single `userId`?
2. Why does an `authorization.ALLOW` or HTTP 200 at a handler not replace a `permission.changed` audit?
3. What happens if writing the audit and updating the role occur in two separate transactions?
4. Why must before/after and policy version be stored, especially when a `manager` role's permission set evolves over time?
5. When an operation completes but the response is lost, how do we answer a retry request without recording two permission grants?
6. What identities and delegation evidence must be recorded when a service runs on behalf of an administrator?
7. Does access to the audit table require its own tenant-scoped authorization? Why?

**Takeaway:** Auditing permission changes must serve as a trustworthy history of **permission changes that were actually applied**, complete with actor–action–target–tenant–before/after–policy and approval evidence when required. Writing events alongside updates, enforcing integrity, and controlling audit read access enable organizations to trace misconduct, detect privilege escalation, and prove that security decisions were properly enforced.
