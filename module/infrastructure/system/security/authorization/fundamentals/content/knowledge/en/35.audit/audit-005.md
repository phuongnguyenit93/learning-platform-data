# Auditing Admin Actions: Auditing Privileged Administrative Operations

## 1. Why Audit Administrative Actions?

In the **Audit** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, **auditing admin actions** is the process of creating and protecting traceable evidence for administrative actions: **who** requested or performed them, **under which policy they were permitted**, **which resource was modified**, **when**, **with what actual outcome**, and **who approved them if required**.

Administrative actions often directly affect security: granting an Admin role, modifying access policies, creating API keys, enabling impersonation, disabling protections, exporting sensitive data, deleting a tenant, or recovering accounts. A legitimately executed change can still carry major consequences, so logging only **DENY** events is not enough. Both **permitted and executed** actions must be preserved for investigations, compliance audits, and change reconciliation.

**Example:** Administrator Alice of tenant A grants the Billing Admin role to Bob. The audit must clearly identify Alice as the actor, Bob as the grantee target, the added role, the relevant tenant, the policy/conditions permitting the grant, the approver if any, and whether the update succeeded or failed. A log entry like “Admin updated user” is insufficient to determine which privileged change occurred.

Aligned with the module's objectives, every decision must sit within the **subject – action – resource – context** model: authentication establishes identity, while authorization determines whether the subject is permitted to perform a specific action. RBAC, ABAC, object-level permissions, and tenant boundaries all constrain administrative authority. Auditing records evidence; **auditing never replaces server-side authorization enforcement**.

After this lesson, learners can:

1. Identify administrative actions requiring auditing at the system, tenant, and resource levels.
2. Distinguish **admin requests**, **authorization decisions**, **approvals**, and **committed changes**.
3. Design audit events with actor, effective subject, tenant, action, resource, policy version, and minimal before/after summaries.
4. Combine permission checks, step-up authentication, separation of duties, and durable auditing in mutation flows.
5. Mitigate audit tampering/deletion, data leaks, and identity confusion across impersonation, delegation, and background jobs.
6. Test audit coverage and consistency across errors, retries, concurrency, and cross-tenant access attempts.

## 2. Which Actions Count as Admin Actions?

Not every request to an admin console creates a privileged change. Classify actions by **actual impact**.

| Action category | Examples | Risks to observe |
| --- | --- | --- |
| **Identity & account** | Lock/unlock account, reset MFA, change user status | Account takeover, unauthorized lockout |
| **Role & permission** | Grant/revoke Admin, edit ACL, create temporary grant | Privilege escalation or out-of-scope access |
| **Policy configuration** | Edit RBAC/ABAC, tenant conditions, approval rules | Weakening access controls |
| **Secrets & integrations** | Create/revoke API keys, rotate connection secrets, change webhooks | Opening new access paths or exposing secrets |
| **Security settings** | Disable mandatory MFA, alter log/audit config, change trust boundaries | Reducing defensive and investigative capability |
| **Data management** | Bulk export, delete/restore records, change ownership | Exfiltration or modification of critical data |
| **Tenant & organization** | Add tenant admins, transfer ownership, delete tenant | Loss of tenant isolation, broad blast radius |
| **Break-glass / JIT** | Activate emergency access, temporary elevated access | Abuse of special privileges that are hard to observe |
| **Delegation & impersonation** | Support staff acting on behalf of a customer | Confusion over who acted, abuse of delegated rights |

Read operations such as **view security settings** may also require auditing if they expose secrets or sensitive data. Recording frequency and fields vary by risk, policy, and regulatory needs. Never identify admin actions solely by a role named “Admin”: anyone authorized to perform a **privileged action** falls within audit scope.

### Three Frequently Overlooked Resource Layers

1. **Organization/tenant-level resources:** tenant settings, member lists, policies, SSO bindings.
2. **Object-level resources:** specific users, projects, invoices, datasets, API keys, or ACL versions.
3. **Audit system resources themselves:** retention policies, log read/export permissions, log forwarding config, or event signing keys.

Modifying audit policies and audit access permissions is often just as sensitive as modifying data access permissions. Those actions must leave detectable trails as well.

## 3. Distinguishing Authorization Decisions from Execution Outcomes

An admin action typically passes through multiple states; each state answers a distinct question.

| Event | Question | Example |
| --- | --- | --- |
| **ADMIN_ACTION_REQUESTED** | Who requested what change? | Alice requests granting Billing Admin to Bob |
| **AUTHORIZATION_DECISION** | Does policy let Alice propose/execute it? | PERMIT under policy v17 |
| **STEP_UP_VERIFIED** | Was required authentication assurance met? | Passkey verified for this request |
| **ADMIN_ACTION_APPROVED** | Who approved what exact content and scope? | Carol approves request R42 |
| **ADMIN_ACTION_COMMITTED** | Was the change durably persisted? | Billing Admin role added to Bob |
| **ADMIN_ACTION_FAILED** | At which step did it fail? | Conflict: permissions changed while waiting |
| **ADMIN_ACTION_REVOKED / ROLLED_BACK** | Was the change or temporary access revoked? | JIT grant expired or revoked |

**PERMIT differs from SUCCEEDED.** Alice might have permission to edit ACLs, yet a database failure before commit leaves no ACL changed. Logging only “Alice got PERMIT” does not let an investigator conclude Bob received permissions. Conversely, logging only success without the policy decision makes it difficult to prove the change passed valid authorization checks.

~~~mermaid
sequenceDiagram
    participant A as Admin client
    participant API as Admin API / PEP
    participant PDP as Policy engine
    participant DB as Resource DB + Outbox
    participant AUD as Audit store

    A->>API: Request grant role
    API->>API: Authenticate actor and tenant
    API->>PDP: Evaluate subject/action/resource/context
    PDP-->>API: PERMIT or DENY + obligations
    alt DENY
        API->>AUD: Record denied attempt (safe fields)
        API-->>A: Access denied
    else PERMIT
        API->>API: Verify step-up and approvals if required
        API->>DB: Transaction: recheck, mutate role, append audit outbox
        DB-->>API: Commit / conflict / failure
        API-->>A: Result
        DB->>AUD: Deliver durable audit event (retry + dedupe)
    end
~~~

At execution time, the backend must re-verify conditions that may have changed: Alice's permissions, tenant, target version, valid approval, and grant scope. The diagram illustrates the conceptual sequence; how denied events are saved outside the transaction and how durable audit delivery is acknowledged must fit system requirements.

## 4. Subject, Action, Resource, Context Model for Auditing

Example of Alice granting permissions to Bob:

| Component | Illustrative value | Audit logging notes |
| --- | --- | --- |
| **Actor** | Alice, session S7 | Actual acting principal; derived from authenticated principal |
| **Action** | user:grant-role | Standardized via server-defined enum |
| **Resource** | User Bob in tenant A | Separate the actor from the modified target |
| **Context** | Tenant A, Billing Admin role, policy v17, request R42 | Store only necessary, trusted attributes |
| **Decision** | PERMIT, requires step-up/approval | PDP decision and obligations to fulfill |
| **Effect** | Added Billing Admin role version 12 → 13 | Must have evidence from a committed transaction |

When policies use **RBAC**, the reason may show Alice holds **user:grant-role**. With **ABAC**, you need tenant scope, role sensitivity, resource type, and context conditions. With **object-level authorization**, permission to manage one user does not imply permission to manage all users. If Bob belongs to tenant B and Alice only administers tenant A, the operation must be denied; audits must not confuse knowing Bob's ID with having authority to edit the object.

### Actor, Subject, and Target Are Not Always Identical

For standard operations:

~~~text
actorId            = alice
effectiveSubjectId = alice
targetUserId       = bob
~~~

When a support agent impersonates a user:

~~~text
actorId            = support-agent-3
effectiveSubjectId = customer-user-8
targetUserId       = customer-user-9
delegationId       = delegate-71
~~~

Audits must distinguish **actual initiator**, **identity/authority being exercised**, and **affected target**. Recording only `effectiveSubjectId` may cause investigators to misattribute the action to the impersonated user. Recording `delegationId` alone does not grant authority: the server must also verify scope, expiration, and permissions of the delegation relationship.

## 5. Designing the Admin Audit Event Schema

Fields should be strongly typed and versioned; the names below are reference examples, not a rigid standard:

| Field | Role |
| --- | --- |
| **eventType, schemaVersion** | Event category and structural version |
| **eventId, occurredAt** | Event identifier and server-originated timestamp |
| **requestId, traceId, operationId** | Correlates request, services, and business intent |
| **actorId, effectiveSubjectId, principalType** | Who actually acted and whose permissions were evaluated |
| **tenantId, resourceTenantId** | Acting tenant and resource-owning tenant |
| **action, resourceType, resourceId** | Specific action and target object |
| **decision, reasonCode** | PERMIT/DENY/INDETERMINATE and standardized reason |
| **policyId, policyVersion** | Policy actually used for evaluation |
| **approvalId, stepUpEvidenceRef** | References to supplementary evidence; never log OTPs or secrets |
| **beforeSummary, afterSummary** | Minimized mutation data, free of secrets |
| **resourceVersionBefore/After** | Object versions to detect concurrent updates |
| **result, failureStage** | COMMITTED/FAILED/REJECTED and where failure occurred |
| **sourceService, channel, runAsId** | Origin service, API/CLI/job, executing workload identity |

An event may omit inapplicable fields. For example, a **DENY** before loading a tenant resource might have only a caller-requested resource ID, unverified and recorded as a restricted reference. Never query another tenant's data solely to enrich an audit record.

### JSON Example: Successful Role Grant

~~~json
{
  "eventType": "ADMIN_ACTION_COMMITTED",
  "schemaVersion": 1,
  "eventId": "evt-5028",
  "operationId": "op-1041",
  "requestId": "req-9321",
  "occurredAt": "2026-11-28T10:10:00Z",
  "sourceService": "admin-api",
  "channel": "api",
  "actorId": "user-alice",
  "effectiveSubjectId": "user-alice",
  "principalType": "user",
  "tenantId": "tenant-a",
  "action": "user:grant-role",
  "resourceType": "user",
  "resourceId": "user-bob",
  "decision": "PERMIT",
  "reasonCode": "AUTHORIZED_ROLE_ADMIN",
  "policyId": "role-management",
  "policyVersion": "v17",
  "stepUpEvidenceRef": "step-up-check-41",
  "approvalId": "approval-72",
  "beforeSummary": {
    "roles": ["Viewer"]
  },
  "afterSummary": {
    "roles": ["Viewer", "BillingAdmin"]
  },
  "resourceVersionBefore": 12,
  "resourceVersionAfter": 13,
  "result": "COMMITTED"
}
~~~

IDs are illustrative examples. In production, role lists can be sensitive and require restricting who can read the event. When auditing API key changes, password resets, secret rotations, or payment details, never store **before/after secret values**. Instead store non-secret attributes like status, version, or change type; when stronger evidence is needed, reference separately protected data.

### Denial Event Example

~~~json
{
  "eventType": "ADMIN_ACTION_REJECTED",
  "schemaVersion": 1,
  "eventId": "evt-5029",
  "requestId": "req-9322",
  "occurredAt": "2026-11-28T10:12:00Z",
  "actorId": "user-dave",
  "tenantId": "tenant-b",
  "action": "user:grant-role",
  "resourceType": "user",
  "resourceRef": "requested-id-masked",
  "decision": "DENY",
  "reasonCode": "RESOURCE_NOT_VISIBLE",
  "result": "REJECTED"
}
~~~

This event does not confirm that the target user actually exists in tenant A. If the API intentionally hides existence, the public response can be a generic 404; internal reason codes and audit access remain controlled.

## 6. Recording Before/After: Audit Sufficiency and Data Minimization

For admin operations, auditors usually need to know **what changed**, not just the action name. However, logging entire before/after objects risks exposing personal data or secrets.

| Action | Should record | Avoid recording |
| --- | --- | --- |
| Grant role | User ID, added role, tenant, before/after version | Passwords, full HR profile |
| Revoke role | Removed role, grant ID, revoker, business reason | Full token/session lists |
| Change policy | Policy ID, before/after version, filtered diff, approval | Secrets or expressions with unnecessary sensitive info |
| Reset MFA | User ID, reset factor type, status, approver | Recovery codes, TOTP seeds, OTPs |
| Create API key | Key ID, scopes, TTL, owner, creation time | API key value, exploitable hashes |
| Change SSO config | Provider ID, modified config attributes, version | Client secrets, private keys, tokens |
| Export data | Dataset, scope, count/format if permitted, export ID | Actual exported file contents |
| Delete resource | Resource ID, type, version, request/approval, outcome | Snapshots containing secrets unless separately protected |

Use an **allowlist of auditable fields** rather than automatically serializing the entire request body or database row. If a field lacks clear classification, do not log it by default. For personally identifiable data, use reference IDs, tokenization, or specific access controls as required.

### Caller-Controlled Data

Admins may enter descriptions, change reasons, or resource names containing newlines, log-forging strings, or secret values. The system requires **structured logging**, length limits, character normalization, and sanitization. Never use user-entered reason text verbatim as a policy `reasonCode`; store `businessJustificationRef` separately with restricted read access.

## 7. Authorization and Obligations Protecting Admin Actions

Admin permissions are not “omnipotent” across every tenant. Before changing roles, locking accounts, or editing policies, the server must:

1. Authenticate the principal and active tenant from trusted sources.
2. Load the target within the correct tenant; never accept tenant/role from the body as proof of authority.
3. Check **action permissions**, ACL/ownership, the scope of roles the admin is allowed to grant, and ABAC attributes.
4. Determine whether **step-up authentication**, two-person approval, or temporary elevation is needed.
5. Bind step-up/approval evidence to the **specific transaction**, including target role, target user, tenant, and resource version.
6. Re-check conditions immediately before commit to handle permission revocations or concurrent data changes.
7. Commit the mutation and audit evidence according to the system's durability policy.

Example: Alice can modify Viewer and Analyst roles but cannot grant Tenant Owner. The server must evaluate the **granted role** as an attribute of the action/resource, not merely check whether Alice has general **user:edit** permission. If unauthorized, even after completing MFA, Alice must receive DENY.

### Step-Up and Separation of Duties

Sensitive actions may require strong authentication or independent approval. Audits must record references to **who verified, who approved, and what exact content was approved**, timestamps, and status; never log secret proofs. Proposer and approver must not be the same person when policy requires separation of duties.

Approvals must bind to the specific change. If while awaiting approval the target role changes from Viewer to Tenant Owner, the old approval is no longer valid basis for execution. Modifying content post-approval requires re-evaluation and potentially fresh approval.

## 8. Writing Audits Consistently with Business Transactions

A common bug is changing the role first and then calling an external logger:

~~~typescript
await users.grantRole(targetUserId, "BillingAdmin");
await auditService.sendEvent(event); // May fail after the role has already changed.
~~~

If `auditService` times out, the role was granted without durable evidence. For admin actions requiring mandatory auditing, the architecture must bind **data mutation and evidence recording** within the same consistency boundary.

### Transactional Outbox

When business data and the outbox share one database, you can write the mutation and the audit event to publish within the **same transaction**:

~~~mermaid
flowchart TD
    A[Receive admin command] --> B[Authenticate, check tenant and policy]
    B --> C{Permissions/obligations satisfied?}
    C -- No --> D[Deny and safely record attempt event]
    C -- Yes --> E[Database transaction]
    E --> F[Lock/version check + re-verify]
    F --> G{Conditions still valid?}
    G -- No --> H[Rollback]
    G -- Yes --> I[Update resource]
    I --> J[Insert immutable audit outbox event]
    J --> K{Commit succeeded?}
    K -- No --> H
    K -- Yes --> L[Operation committed, event queued for delivery]
    L --> M[Outbox publisher sends audit]
    M --> N[Audit store persists + dedupes]
~~~

An outbox guarantees a **durable audit intent record within the transaction**, not immediate receipt by the audit store. You still need retries, deduplication by `eventId`, backlog monitoring, and alerts if the publisher fails. If regulations require **audit store acknowledgment before an effect takes place**, the system must build a dedicated mechanism satisfying that stronger requirement.

### TypeScript Pattern (Service-Layer Pseudocode)

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type GrantRoleCommand = {
  targetUserId: string;
  role: "Viewer" | "Analyst" | "BillingAdmin";
  expectedVersion: number;
  operationId: string;
};

async function grantRoleWithAudit(
  actor: Principal,
  command: GrantRoleCommand,
  requestId: string
) {
  // Command shape and operationId are verified; operationId has a
  // unique constraint so retries do not grant permissions twice.
  validateGrantRoleCommand(command);

  return database.transaction(async (tx) => {
    const target = await tx.users.findForUpdate(
      command.targetUserId,
      actor.tenantId
    );
    if (!target) throw new Error("NOT_FOUND");
    if (target.version !== command.expectedVersion) {
      throw new Error("RESOURCE_CONFLICT");
    }

    // Must verify policy and step-up/approval obligations
    // from trusted sources close to write time.
    const grant = await authorization.assertCanGrantRole({
      actor,
      tenantId: actor.tenantId,
      target,
      role: command.role,
      transaction: tx
    });
    await stepUpAndApproval.assertBoundAndSatisfied({
      actor,
      target,
      role: command.role,
      operationId: command.operationId,
      policyVersion: grant.policyVersion,
      transaction: tx
    });

    // updateRoleVersionChecked must update exactly one target,
    // or throw a conflict to roll back the entire transaction.
    const before = auditSafeRoleSummary(target);
    const updated = await tx.users.updateRoleVersionChecked({
      targetUserId: target.id,
      tenantId: actor.tenantId,
      expectedVersion: target.version,
      grantRole: command.role
    });
    const after = auditSafeRoleSummary(updated);

    // Unique operationId + eventId supports retry deduplication.
    await tx.auditOutbox.insertUnique({
      eventType: "ADMIN_ACTION_COMMITTED",
      schemaVersion: 1,
      eventId: secureRandomId(),
      operationId: command.operationId,
      requestId,
      actorId: actor.userId,
      tenantId: actor.tenantId,
      action: "user:grant-role",
      resourceType: "user",
      resourceId: target.id,
      decision: "PERMIT",
      policyVersion: grant.policyVersion,
      approvalId: grant.approvalId,
      beforeSummary: before,
      afterSummary: after,
      resourceVersionBefore: target.version,
      resourceVersionAfter: updated.version,
      result: "COMMITTED"
    });

    return { operationId: command.operationId, version: updated.version };
  });
}
~~~

These functions illustrate the **contracts to implement**, not standalone runnable code. To stay safe against concurrent permission changes, policy evaluation inside the transaction must read authorization data at an appropriate consistency level, locking or checking versions of dependent grants/policies; locking only the target user row does not guarantee the actor's permissions were not revoked between evaluation and commit.

**Never use an audit event in place of real authorization.** Recording `decision: PERMIT` is valid only when the service actually obtained an allow decision and verified all obligations. The example assumes `auditSafeRoleSummary` extracts only allowlisted fields, and `insertUnique` uses database constraints without emitting duplicate events for the same operation on retry.

## 9. Recording Failures, Denials, and Indeterminate Outcomes

Admin actions can stop before or after opening a transaction. A unified event model is needed:

| Scenario | Decision / result | Expected trail |
| --- | --- | --- |
| No valid session | Authentication failure / REJECTED | Channel, timestamp, requestId, sanitized reason |
| Missing admin privilege | DENY / REJECTED | Actor, tenant, action, valid resource ref, policy, and reason |
| Resource outside tenant | DENY or not visible / REJECTED | Do not disclose out-of-scope resources |
| Policy engine error or missing context | INDETERMINATE / NOT_EXECUTED | Infrastructure error, correlation, no commit |
| Step-up incomplete | REQUIRE_STEP_UP / PENDING | Challenge/request ref, never log “COMMITTED” |
| Approval declined | DENY or CANCELLED per state machine | Approver, request, reason, timestamp |
| Execution conflict | Prior PERMIT / FAILED | Conflict reason, no fake `afterSummary` |
| Commit succeeded | PERMIT / COMMITTED | Minimal before/after, version, actor, approval |
| External side effect unclear | PERMIT / UNKNOWN_OUTCOME | Operation ID, reconciliation state, never assert success |

**DENY** and **INDETERMINATE** events typically sit outside a successful mutation transaction because that transaction does not commit. Therefore, you need a dedicated attempt-audit path, such as an audit service or independent durable store. This path must also enforce access controls, data sanitization, and lost-event monitoring.

If the denial logging pipeline fails, never turn a DENY into a PERMIT. Policy may mandate halting sensitive operations whenever auditing cannot be guaranteed. Such infrastructure failures must be surfaced through dedicated telemetry.

## 10. Auditing in Multi-Tenant Systems

Merely holding a “Tenant Admin” role does not permit modifying users in another tenant. Every admin action must be bounded by the principal's tenant and the resource's owning tenant.

Example:

~~~text
Actor:     alice, TenantAdmin of tenant-a
Action:    user:disable
Resource:  user-bob, belonging to tenant-b
Decision:  DENY
Result:    REJECTED
~~~

Audits should record only attributes the server validly knows. When the API queries only within tenant-a and finds nothing, it must not conclude user-bob belongs to tenant-b without authorized lookup data. A reason code like `RESOURCE_NOT_VISIBLE` can be more accurate and less leaky than `CROSS_TENANT_RESOURCE_FOUND`.

Protective rules:

- Role/ACL mutation APIs, bulk admin actions, imports, and background jobs all enforce tenant isolation server-side.
- Logging pipelines never accidentally route Tenant B's activity into Tenant A's activity feed.
- APIs to **view, search, export, or delete audits** must also check RBAC/ABAC, object permissions, and tenant boundaries.
- Application administrators generally must not delete/alter audit history of actions they just performed.
- If a **global administrator** is permitted to act across tenants, enforce clear policies, task scoping, record actor/target tenant, and apply heightened monitoring.

## 11. Impersonation, Delegation, Break-Glass, and Service Accounts

### Impersonation and Delegation

For operations performed by support staff on behalf of customers, record **initiating actor**, **effective subject**, tenant, delegation/grant ID, and delegation boundaries. Avoid attributing all changes solely to the impersonated customer account or a generic service account. Starting and ending each impersonation session are also auditable events.

### Break-Glass and Temporary Elevation

Emergency permissions should have a request/grant ID, granter, business justification, scope, TTL, start/end timestamps, and accountable owner. Audits must capture both **activating the privilege** and **every action performed while it is active**. Expiration or revocation requires a distinct event linked to the original grant.

### Service Accounts and Automation

Background jobs often run under service identities with broad database privileges, yet audits still need to identify **who initiated**, tenant, action, delegated scope, and **run-as identity**. A command scheduled last month is not automatically valid at execution time; policy may require re-evaluating permissions when the job executes.

| Scenario | Actor to record | Additional context |
| --- | --- | --- |
| Admin calls API directly | Admin user | Session, requestId, action/resource |
| Support impersonates user | Support agent | Effective subject and delegation ID |
| Admin-scheduled job | Initiating admin | JobId, runAs service, policy at execution |
| System automation | Service/workload identity | Target, approval system, policy, operationId |
| Break-glass | Grant activator | Grant/approval, TTL, rationale, scope, monitoring |

A service account with infrastructure privileges must never be used to bypass business authorization for the initiating actor or tenant.

## 12. Protecting Integrity and Preventing Audit Tampering/Deletion

Audits are valuable when events can be trusted to be **complete within the committed scope**, resistant to unauthorized tampering, and retrievable during investigations.

Risk-appropriate measures:

1. **Append-only or immutable storage:** restrict arbitrary edits/deletes, assign separate privileges to audit administrators.
2. **Separation of duties:** someone granting roles cannot simultaneously alter or disable audit evidence of their own actions.
3. **Audit access control:** RBAC/ABAC, tenant isolation, least privilege, and export controls.
4. **Integrity verification:** hash chains, digital signatures, versioning, or WORM storage to detect tampering according to the threat model.
5. **Reliable delivery:** transactional outbox/inbox, deduplication, retries, backlog alerts, and dead-letter queues.
6. **Time synchronization:** trusted server time, detection of late events, storing both `occurredAt` and `ingestedAt` where needed.
7. **Retention & legal hold:** define retention periods, deletion policies, and investigation holds; never promise indefinite retention unthinkingly.

**Hash chains alone do not guarantee event completeness.** If an action never produced an event, hashes over remaining events can still validate cleanly. Monitor entry-point coverage and reconcile against actual data changes.

### Reconciling Data Against Audits

Periodically or during investigations, compare current role grants against **GRANTED/REVOKED** events by operation ID and version, checking for changes lacking valid trails. Reconciliation must account for migrations, backfills, recovery, or authorized jobs; those paths also need dedicated events.

## 13. Retention, Privacy, and Sensitive Data

Audits contain human action histories and resource metadata; sometimes audit records themselves can reveal confidential organizational activity. Classify data before deciding which fields to store.

**Keep:** normalized identifiers, action codes, policy versions, decisions, `reasonCode`, approval references, execution status, safe before/after summaries, and correlation IDs.

**Avoid keeping:** passwords, OTPs, recovery codes, bearer tokens, cookies, private keys, API key values, raw payloads with unnecessary personal data, full account numbers, and sensitive SQL parameters.

For data needed during investigations, use **references to separately protected stores** with strict access control, encryption, and appropriate retention. Unkeyed hashes of guessable data should not be assumed anonymized. Privacy deletion/correction requests and evidence preservation obligations must be balanced under applicable policies and regulations; no single retention period fits every enterprise.

## 14. Correlation, Replay, Retries, and Cross-Service Execution

One admin action can emit multiple events, all linked to the **same business intent**:

~~~text
operationId = op-1041
  requestId=req-9321  ADMIN_ACTION_REQUESTED
  decisionId=dec-77   AUTHORIZATION_DECISION PERMIT
  stepUpId=s-41       STEP_UP_VERIFIED
  approvalId=a-72     ADMIN_ACTION_APPROVED
  eventId=evt-5028    ADMIN_ACTION_COMMITTED
  auditStoreId=aud-88 EVENT_INGESTED
~~~

`eventId` identifies an audit record. `decisionId` identifies one policy evaluation. `requestId` ties to one HTTP request. `operationId` links one business intent across retries or workers. Never count every `PERMIT` event as a successful role grant.

Idempotency and retries must guarantee:

- A client resending the same `operationId`/idempotency key does not execute the role change twice.
- Same key with different payload (switching from Billing Admin to Tenant Owner) is rejected as a conflict.
- Two parallel requests cannot reuse the same one-time challenge or approval to apply two mutations.
- Workers distinguish **PENDING, PROCESSING, COMMITTED, FAILED, UNKNOWN_OUTCOME** and reconcile before resending external commands.
- When outbox events are redelivered, the audit sink deduplicates by `eventId` within the trusted source scope without dropping distinct events sharing the same `operationId`.

When an admin command invokes an external system, a local database transaction cannot undo effects already sent over the network. You need **provider idempotency, state reconciliation**, and intermediate-state auditing rather than recording `COMMITTED` as soon as the HTTP request is sent.

## 15. Handling Audit Subsystem Unavailability

The system must explicitly define **which actions require mandatory auditing** and the required acknowledgment level.

| Failure | Suggested handling |
| --- | --- |
| Cannot write audit outbox alongside role change | Roll back the privileged change |
| Audit sink is slow, but event committed in outbox | Per policy, may proceed with backlog monitoring and retries |
| Policy requires audit sink confirmation before commit | Do not report success until satisfied or follow designed protocol |
| Denial audit channel fails | Still DENY unauthorized requests; alert on logging outage |
| Clock sources out of sync | Record skew and recover; never trust client timestamps |
| Cannot read policy or approval | Fail closed, do not grant roles or modify ACLs |
| Restoring database from backup | Emit dedicated recovery/migration event and reconcile change logs |

Never treat asynchronous `logger.info()` as reliable proof that an event was durably persisted. If an action truly requires an audit trail, storage must meet transaction/acknowledgment guarantees. Likewise, never permit a role change to succeed simply because the audit subsystem is broken.

## 16. Investigation and Anomaly Detection

From admin audits, security teams can ask:

- Who granted Tenant Owner in the last 24 hours? Were corresponding approvals and step-up checks present?
- Were any grants performed where the actor lacked a valid role/permission at commit time?
- Did any user self-approve their own operation when policy forbids it?
- Was audit logging disabled or a policy altered without a versioned change trail?
- Did break-glass privileges expire on schedule and get fully revoked?
- Were admin actions executed by service accounts outside normal schedules?
- Are there `ADMIN_ACTION_COMMITTED` events missing corresponding authorization decisions or outbox records?
- After deploying a new policy, did role grants or permission-denied errors spike unusually?

Metrics may include: role grant/revoke counts by tenant and role tier, sensitive actions missing approvals, `ADMIN_ACTION_FAILED` rate, break-glass invocations, outbox → audit store lag, duplicate/missing events, and changes lacking correlation IDs. These signals support **investigation** rather than proving abuse on their own; business context and reconciliation are required.

## 17. Case Study Exercise: Managing Roles in a Multi-Tenant SaaS

A system has two tenants, **T-A** and **T-B**:

| Entity | Details |
| --- | --- |
| Alice | Tenant Admin of T-A; permitted to grant Billing Admin, not Tenant Owner |
| Bob | User in T-A, currently holding Viewer |
| Carol | Security Approver of T-A, authorized to approve sensitive role changes |
| Dave | Tenant Admin of T-B, has no permissions in T-A |
| Policy | Granting Billing Admin requires step-up and independent approval; granting Tenant Owner is restricted to Global Security Admin |
| Audit | Every successful role change must have an outbox event in the same transaction |

Alice initiates a Billing Admin grant for Bob under request R100. The server issues challenge C100, Alice completes passkey verification, and Carol approves the exact command; the transaction updates Bob's role and inserts event E100 into the outbox.

### Questions

1. Alice completes the passkey check, but Carol has not yet approved: can `ADMIN_ACTION_COMMITTED` be recorded?
2. Carol approves R100, then Alice changes the target role to Tenant Owner while reusing the old approval: what happens?
3. Dave knows Bob's ID and sends a revoke command for Bob's role via T-A's API: how must it be handled and audited?
4. The database updated the role, but the outbox insert fails before COMMIT: what is the correct final state?
5. The outbox publishes E100 twice due to a publisher retry: how should the audit store handle it?
6. A support operator impersonates Alice to change permissions: whom must the audit record?
7. Alice's admin permissions are revoked after receiving approval but before commit: should the role be granted?
8. A migration script alters roles for many users: does it need auditing?

### Explanatory Answers

1. **No.** The approval obligation is unmet; record a pending request state, never claim the change committed.
2. **Denied.** Approval and step-up are bound to the previous content; furthermore, Alice lacks authority to grant Tenant Owner.
3. **DENY** due to cross-tenant/unauthorized target. Log the attempt with sanitized fields; do not leak T-A user details to Dave.
4. **Roll back the entire transaction.** Roles must not change if mandatory outbox writing fails.
5. **Deduplicate by `eventId`** within the trusted source scope, storing one audit record for E100 while still monitoring publisher retries.
6. Record the **actual support actor**, effective subject Alice, delegation/impersonation ID, authorized scope, and target resource.
7. **No.** Re-verify permissions right before mutating; prior approval does not restore revoked authority.
8. **Yes.** Migrations are a privileged administrative path; record service identity, change ticket/run ID, tenant/scope, resource list or reconcilable summary per security requirements.

## 18. Admin Audit Test Matrix

| Test | Expectation |
| --- | --- |
| Authorized role grant committed | Authorization evidence + `ADMIN_ACTION_COMMITTED`, accurate actor/target/tenant |
| Request lacking action permission | Denied, no fake `COMMITTED` event |
| T-B Admin edits T-A user | No change, attempt audit leaks no cross-tenant data |
| Granting role above admin's allowed tier | DENY even if actor holds Admin role |
| Step-up incomplete or proof expired | Not executed; audit records accurate state |
| Proposer self-approves when forbidden | DENY approval, no commit |
| Payload altered after approval | Approval mismatch, denied |
| Actor permissions revoked before commit | Does not commit upon policy re-evaluation |
| Two concurrent commits for same operation | Only one change takes effect, audit does not duplicate effect |
| Outbox insert fails | Transaction rolls back change |
| Publisher resends same `eventId` | Sink dedupes without dropping other events |
| Audit sink slow after commit | Backlog/alert and retries per policy |
| Data mutation fails after PERMIT | No `COMMITTED` event; appropriate `FAILED` outcome |
| Admin creates/rotates API key | Audit stores only `keyId`/scopes/version, no secret |
| Impersonation/delegation | Records real actor, effective subject, and delegation scope |
| Background job run by service account | Records initiating actor, runAs, tenant, policy, and outcome |
| T-A user reads T-B audits | Denied at the audit API |
| Payload contains newlines or log-forging text | Structured event prevents log injection |
| Role changes via script/bulk endpoint | Retains administrative evidence and reconcilability |
| Database restore/migration | Process trail and post-recovery state reconciliation |

### Integration Test Example

~~~typescript
it("commits role change and durable audit together", async () => {
  const grant = await fixture.approvedRoleGrant({
    tenantId: "tenant-a",
    actorId: "alice",
    targetId: "bob",
    role: "BillingAdmin"
  });

  const result = await api.commitGrantAs("alice", grant.id);
  expect(result.status).toBe(200);

  const target = await fixture.loadUser("bob");
  expect(target.roles).toContain("BillingAdmin");

  // Verify the outbox committed alongside the change, not merely
  // checking whether a mock logger was invoked.
  const events = await fixture.auditOutboxByOperation(grant.operationId);
  const committed = events.filter(
    (e: any) => e.eventType === "ADMIN_ACTION_COMMITTED"
  );
  expect(committed).toHaveLength(1);
  expect(committed[0]).toMatchObject({
    actorId: "alice",
    tenantId: "tenant-a",
    resourceId: "bob",
    action: "user:grant-role",
    result: "COMMITTED"
  });
});

it("rolls back a role grant if mandatory audit cannot be written", async () => {
  const grant = await fixture.approvedRoleGrant({
    tenantId: "tenant-a",
    actorId: "alice",
    targetId: "bob",
    role: "BillingAdmin"
  });
  await fixture.failNextAuditOutboxInsert();

  await expect(api.commitGrantAs("alice", grant.id)).rejects.toBeDefined();
  const target = await fixture.loadUser("bob");
  expect(target.roles).not.toContain("BillingAdmin");
});
~~~

These tests are illustrative examples assuming test helpers and APIs are implemented. Also verify proper HTTP error codes, cross-tenant protection, and audit event reconciliation on worker redeliveries. For idempotent commands, retries may return the prior result without applying new changes; tests must assert **actual side effects**, not just success response counts.

## 19. Implementation Checklist

- [ ] Clearly classify administrative actions requiring auditing, including role/ACL, policy, secret, tenant, break-glass, and audit config changes.
- [ ] Authenticate actors; check action, resource, tenant, RBAC/ABAC, and object-level authorization server-side.
- [ ] Distinguish actual actor, effective subject, target resource, and service run-as identity.
- [ ] Before commit, verify step-up obligations, independent approvals, and current policies/versions.
- [ ] Explicitly record `REQUESTED`, `DECISION`, `APPROVED`, `COMMITTED`, `FAILED`, or `REVOKED`, never equating `PERMIT` with business success.
- [ ] Audit events carry schema version, `eventId`, `operationId`, policy version, actor, tenant, action, resource, and outcome.
- [ ] Before/after summaries contain only allowlisted fields; never passwords, tokens, API keys, or excess sensitive data.
- [ ] For changes requiring mandatory auditing, mutate data and write durable events in the same transaction or an equivalent consistency protocol.
- [ ] Outbox/inbox implements retries, deduplication, backlog alerts, and missing/duplicate event reconciliation.
- [ ] Audit logs are protected from tampering/deletion, restricted for read/export, and tenant-isolated.
- [ ] Retention, timestamps, identifiers, recovery, and investigation procedures are explicitly defined.
- [ ] Every admin path—including APIs, CLIs, bulk operations, migrations, jobs, support tools, and microservices—is audited consistently.
- [ ] Test DENYs, cross-tenant attempts, step-up, approvals, permission revocations, transaction rollbacks, race conditions, and audit sink failures.

**Takeaway:** Auditing admin actions must record **the right person, right authority, right target, right change, and right execution outcome**. A reliable history combines server-side authorization, approval evidence, durable transactions or outboxes, protection of sensitive data, and reconcilability; logging a single line like “admin changed something” is never enough to audit access privileges.
