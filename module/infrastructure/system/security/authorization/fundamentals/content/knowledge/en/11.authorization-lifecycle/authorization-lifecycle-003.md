# Provision Permission: Granting Permissions in the Authorization Lifecycle

A newly onboarded employee joining project P-17 needs to read reports for two days to complete a handover. Their manager wants to grant them `report.read` on **P-17**. If provisioning simply meant setting `role = "admin"`, the employee could read, edit, and export data across many other projects, far exceeding the original need.

**Provision permission** is the process of **creating and activating a permission grant** for a subject based on a valid request and policy. This is a critical stage in the *authorization lifecycle*: request, review, provision, use, review/recertify, renew, and revoke.

A secure system must verify **who is allowed to grant permissions, to whom, which action, on which resource, in which tenant, under what conditions and duration**. Granting permissions is itself **a sensitive action** that must be authorized server-side and recorded in audit logs.

## 1. Distinguishing Provisioning from Authorization Checks

Authorization answers the question:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

Provisioning, by contrast, mutates **permission data** so that future authorization decisions may permit a specific action.

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller? | Mai is authenticated with a valid session |
| **Authorization at use time** | Can Mai view R-17? | Check `report.read` on R-17 |
| **Authorization at grant time** | Can Mai grant Lan read access to R-17? | Check `permission.grant` on R-17, matching tenant and grant limits |
| **Provisioning** | What permission is recorded and activated? | Create grant `Lan → report.read → R-17` until expiration |
| **Revocation** | When must the permission cease to take effect? | Revoke grant or end membership |
| **Audit** | Who requested, approved, provisioned, used, and revoked? | Store events with actor, scope, timestamp, and reason |

Someone with `report.read` **does not automatically have `permission.grant`** to let others read. Similarly, someone permitted to approve an access request (**`access_request.approve`**) is not necessarily allowed to write grants directly (**`permission.provision`**) into the data store. These two actions can be separated to enforce separation of duties.

In this lesson, `permission.grant` represents **the decision allowing an actor to issue a grant**, while `permission.provision` represents **the operation that writes or activates the grant** in the system. These are illustrative conventions; actual action names depend on the product design.

## 2. Components of a Permission Grant

A grant must capture enough information to prevent turning a narrowly scoped permission into system-wide access.

| Attribute | Meaning | Example |
| --- | --- | --- |
| **Grantee** | Subject receiving the permission | User Lan / service `pdf-worker` |
| **Grantor / provisioning actor** | Person or service performing the provisioning | Mai, P-17-scoped administrator |
| **Action(s)** | Operations permitted to be requested | `report.read` |
| **Resource / scope** | Target resource and applicable scope | Report R-17 or entire project P-17 per policy |
| **Tenant** | Organization in which the grant is valid | `tenant-A` |
| **Validity window** | Start and end time of effectiveness | Effective immediately, expires after 48 hours |
| **Conditions** | Attribute/context constraints | Read only while the report is not access-locked |
| **Approval evidence** | Proof of approval, if required | Ticket AR-201, approver, request revision |
| **Status / version** | Grant state and consistency version | `active`, `version=3` |
| **Reason / provenance** | Why it was granted, which request it links to | "P-17 report handover" |

Illustrative record example:

```json
{
  "id": "grant-501",
  "tenantId": "tenant-A",
  "granteeType": "user",
  "granteeId": "user-lan",
  "resourceType": "report",
  "resourceId": "R-17",
  "actions": ["report.read"],
  "validFrom": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-11-30T03:00:00Z",
  "status": "active",
  "requestId": "AR-201",
  "approvedBy": "user-binh",
  "provisionedBy": "user-mai",
  "version": 1
}
```

The data above illustrates structure, not a mandatory schema. In real systems, explicitly identify the permission type: RBAC membership, direct object-level permission (ACL), role binding, or ABAC rule. Not every permission needs to be represented as a single grant record with the same schema.

**Basic rule:** grant only **necessary actions**, **exact resource**, **exact tenant**, and **sufficient lifetime**. A grant lacking resource scope, lacking an expiration for temporary access, or using unchecked wildcards can create permissions far broader than intended.

## 3. Lifecycle from Request to Revocation

Provisioning is one step in a workflow, not the entire lifecycle.

```mermaid
stateDiagram-v2
    [*] --> requested: submit request
    requested --> rejected: reviewer rejects
    requested --> approved: authorized reviewer approves
    approved --> active: provision + activate
    approved --> failed: provision fails
    failed --> approved: authorized retry
    active --> expired: validity ends
    active --> revoked: revoke
    active --> active: review / bounded renewal
    rejected --> [*]
    expired --> [*]
    revoked --> [*]
```

Depending on the application, permissions may be provisioned automatically by policy during onboarding or membership creation. That is still **a conditional decision**, enforced and recorded; not every grant has to wait for manual human approval.

| Stage | What Must Be Guaranteed |
| --- | --- |
| **Request** | Requester clearly specifies grantee, action, scope, duration, and justification |
| **Validate** | Data is valid, target exists, same tenant, action/resource is grantable |
| **Review / approve** | Authorized reviewer inspects the exact content and revision of the request |
| **Provision** | Server verifies actor's grant authority, approval validity, and permission limits |
| **Activate** | Persist grant with consistent state; update permission evaluation mechanisms |
| **Use** | Every subsequent request still checks action/resource/context and grant state |
| **Review / renew** | Verify permission is still needed, preventing indefinite automatic extension |
| **Expire / revoke** | Prevent expired/revoked grants from taking effect and handle caches, tokens, and pending jobs |
| **Audit** | Trace the complete request–approval–grant–use–revoke chain |

Distinguish **"approved"** from **"provisioned successfully"**. A ticket that is approved whose grant write fails still means **no active permission exists**; the system must never display `active` merely because someone clicked "Approve".

## 4. Who Is Allowed to Provision Permissions?

Granting permissions is itself an action requiring authorization:

```text
authorize(
  subject = Mai,
  action = "permission.grant",
  resource = targetGrant(Lan, "report.read", R-17),
  context = { tenant: A, approval: AR-201, expiry: 48h }
) -> ALLOW | DENY
```

A provisioning policy typically checks simultaneously:

1. **Grantor:** Is Mai authenticated, account active, and authorized to grant permissions in tenant A?
2. **Grantee:** Is Lan a valid subject with the required active membership/relationship in tenant A?
3. **Grantable action:** Is Mai allowed to **grant** `report.read`, or only to **perform** `report.read` herself?
4. **Resource scope:** Does Mai have authority to manage permissions on R-17 or P-17? Never use authority on one resource to grant access to another.
5. **Tenant:** The grant, resource, and related memberships must share a valid tenant scope.
6. **Approval / SoD:** Does the sensitive action require independent approval or forbid self-approval?
7. **Constraints:** Do lifetime, sensitivity, target role, quotas, sharing policies, and resource state conform?
8. **Version:** Does the provisioned content still match the approved content, unmodified and not previously consumed?

### Forbidding Grant Escalation Outside Authority

A common mistake is adopting **"anyone who holds a permission can grant it to others"** as a general rule. For instance, Mai can view contract C-20, which does not prove Mai may invite people outside the tenant to view C-20.

Distinguish two sets of rights:

- **Executable rights:** actions the actor may *perform themselves* on the resource.
- **Grantable rights:** actions the actor may *grant* to others on the resource, under specific constraints.

Depending on business rules, grantable rights may be a subset of executable rights or designed specifically for administrative roles. Under either model, **grantable permissions must be explicitly defined by policy**, never inferred from knowing a resource ID, having a role named "admin", or successfully logging in.

An administrator of tenant A cannot naturally grant roles in tenant B. A manager of project P-17 does not implicitly have authority to create a **global admin** or grant `member.role.change` across the entire organization.

### Object-Level, Group, and ABAC Permissions

RBAC fits role-bound privileges well; object-level ACLs and ABAC policies help when scope varies by project, owner, or classification.

| Need | Suitable Provisioning Model | Note |
| --- | --- | --- |
| Employee joins a project team | Assign membership with a role **in that project** | Do not grant a tenant-wide role |
| Sharing a single document | Grant `document.read` on the **document ID** | Do not expand into folder-wide rights |
| Auditor needs temporary access | Time-bounded grant with specific audit scope | Permission expires and is explicitly revoked |
| Service generating PDFs on demand | Scoped service/delegated grant with audience and expiry | Never use an all-powerful service account on behalf of users |
| Finance staff viewing sensitive data | Role + ABAC (tenant, clearance, state) | Holding a grant does not guarantee ALLOW in every context |

**Do not create a grant for every check if the condition is purely contextual.** For example, documents readable when belonging to a user's project can have relationships and policies evaluated dynamically. Group-based provisioning reduces grant volume, but group memberships also require lifecycle management, review, and revocation.

## 5. Separation of Duties and Preventing Self-Provisioning

Privileges such as `permission.grant`, `member.role.change`, `policy.update`, or `audit_log.delete` can enable privilege escalation if a single actor can grant themselves full control.

Common controls include:

- **Maker–checker:** the person requesting access and the approver are two independent people.
- **Separating approve from provision:** the approver does not write the grant directly; the provisioning service writes only with trustworthy approval evidence.
- **Forbidding self-granting sensitive permissions:** the grantee cannot submit a request and activate elevated access for themselves.
- **Capping grantable privileges:** even a tenant admin cannot grant cross-tenant permissions or roles above policy ceilings.
- **Periodic review:** long-lived grants must have an accountable reviewer to prevent privilege accumulation over time.

Never rely solely on `approverId !== requesterId` in the request payload. **Identities must come from verified server sessions/tokens and server-side approval records**; a client request claiming `approvedBy=security-admin` is worthless.

For separation of duties, distinguish **account IDs** from **real human actors** per the business model. One person holding two accounts or a service impersonating a manager account must not implicitly count as two independent approvers.

### When Permissions Are Provisioned Automatically

Automated onboarding provisioning can rely on pre-published policies: "members of the Support group are assigned ticket read permissions in their assigned queue." This remains a scoped least-privilege grant; when the user leaves the group, the relationship must cease per policy. Verify that automated provisioning cannot form a loop like "add oneself to a group that can grant admin".

## 6. TypeScript Example: Deciding Whether to Issue a Grant

Suppose a multi-tenant document sharing system has an access request that has passed approval and is awaiting provisioning. The example policy requires:

- The grantor has an `active` tenant membership with the `tenant_admin` role.
- The grantee is an active member of the same tenant.
- The actor has authority to **grant on this document**, and every requested action is in the server-verified `grantableActions` set.
- No self-granting; approval must be independent of the requester, grantee, and provisioner.
- Grant contents must match the **approved revision**.
- Temporary grants are valid for at most **24 hours** (an illustrative rule, not a universal standard).
- `restricted` documents may not be exported via standard permission grants.

```ts
type Action = "document.read" | "document.update" | "document.export";
type Role = "member" | "tenant_admin";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  classification: "internal" | "restricted";
};

type GrantRequest = {
  id: string;
  tenantId: string;
  requestedByUserId: string;
  granteeUserId: string;
  documentId: string;
  actions: readonly Action[];
  expiresAtMs: number;
  revision: number;
  state: "requested" | "approved" | "provisioned";
};

type VerifiedApproval = {
  requestId: string;
  approvedRevision: number;
  approvedByUserId: string;
  reviewerAuthorized: boolean;
  decision: "approved" | "rejected";
};

type VerifiedGrantAuthority = {
  documentId: string;
  canGrantOnDocument: boolean;
  grantableActions: ReadonlySet<Action>;
};

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

const MAX_DURATION_MS = 24 * 60 * 60 * 1000;

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeProvision(input: {
  actor: Membership | null;
  grantee: Membership | null;
  document: DocumentResource | null;
  request: GrantRequest;
  approval: VerifiedApproval | null;
  authority: VerifiedGrantAuthority | null;
  nowMs: number;
}): Decision {
  const { actor, grantee, document, request, approval, authority, nowMs } = input;

  if (!actor || !actor.active || actor.role !== "tenant_admin") {
    return deny("GRANTOR_NOT_AUTHORIZED");
  }
  if (!grantee || !grantee.active) return deny("INVALID_GRANTEE");
  if (!document) return deny("DOCUMENT_NOT_FOUND");

  // All scope relationships must match the real backend resource.
  if (request.tenantId !== document.tenantId ||
      actor.tenantId !== document.tenantId ||
      grantee.tenantId !== document.tenantId ||
      grantee.userId !== request.granteeUserId ||
      document.id !== request.documentId) {
    return deny("TENANT_OR_RESOURCE_MISMATCH");
  }

  if (actor.userId === grantee.userId) {
    return deny("SELF_PROVISION_FORBIDDEN");
  }

  if (request.state !== "approved" ||
      !approval ||
      approval.decision !== "approved" ||
      !approval.reviewerAuthorized ||
      approval.requestId !== request.id ||
      approval.approvedRevision !== request.revision) {
    return deny("APPROVAL_INVALID_OR_STALE");
  }

  // Maker, checker, and provisioner must be independent per example policy.
  const reviewer = approval.approvedByUserId;
  if (reviewer === request.requestedByUserId ||
      reviewer === actor.userId ||
      reviewer === grantee.userId) {
    return deny("SEPARATION_OF_DUTIES_VIOLATED");
  }

  if (!authority ||
      authority.documentId !== document.id ||
      !authority.canGrantOnDocument) {
    return deny("GRANT_SCOPE_NOT_AUTHORIZED");
  }

  if (!Number.isSafeInteger(request.expiresAtMs) ||
      !Number.isSafeInteger(nowMs) ||
      request.expiresAtMs <= nowMs ||
      request.expiresAtMs - nowMs > MAX_DURATION_MS) {
    return deny("INVALID_GRANT_LIFETIME");
  }

  if (request.actions.length === 0 ||
      new Set(request.actions).size !== request.actions.length) {
    return deny("EMPTY_OR_DUPLICATED_ACTIONS");
  }

  const allowedActions = new Set<Action>([
    "document.read", "document.update", "document.export",
  ]);
  for (const action of request.actions) {
    if (!allowedActions.has(action) ||
        !authority.grantableActions.has(action)) {
      return deny("ACTION_NOT_GRANTABLE");
    }
    if (action === "document.export" &&
        document.classification === "restricted") {
      return deny("RESTRICTED_EXPORT_FORBIDDEN");
    }
  }

  return { effect: "ALLOW" };
}
```

This is a **policy illustration, not complete production code**. The `actor`, `grantee`, `document`, `approval`, and `authority` objects must all be **loaded and verified by the server**, never accepted verbatim from client JSON. In particular, `reviewerAuthorized` must be computed by verifying the reviewer's role and scope **at approval time** and stored with trustworthy approval evidence; if the client can pass `reviewerAuthorized: true`, the check becomes meaningless.

The policy above intentionally enforces three-party SoD and a 24-hour cap to illustrate tightening privileges. Other systems might allow a tenant admin to self-grant low-sensitivity permissions or use automated approval workflows, but exceptions must be **explicit policies**, never skipped checks.

### Sample Outcomes

| Actor, Target, and Request | Outcome | Reason |
| --- | --- | --- |
| Mai (tenant admin A) grants `document.read` on D-10/A to Lan/A, valid approval | **ALLOW** if remaining conditions hold | Valid permission and scope |
| Mai grants `document.export` on D-10/A without export grant authority | **DENY** | Grantable action not allowed |
| Mai grants `document.read` on D-20/B | **DENY** | No authority in tenant B |
| Mai self-provisions a grant | **DENY** | Violates self-provision per example policy |
| Request changes from `read` to `export` after approval | **DENY** if revision changes | Approval no longer matches provisioned version |
| Grant has negative duration or exceeds 24 hours | **DENY** | Invalid lifetime constraint |
| Mai grants export on a `restricted` document | **DENY** | Classification protection policy |
| Unable to load approval or grantable scope | **Do not execute** | Lacks trusted data to Allow |

In a real system, **modifying request content must increment revision or store a snapshot/hash of the approved content**. Otherwise someone could alter actions/resource/expiry in the record while keeping the old revision. The policy above relies on that invariant, which must be enforced at the storage layer.

## 7. From ALLOW Decision to Real Grant: Transactions and State

The `authorizeProvision` function is only a **Policy Decision Point (PDP)**. A backend **Policy Enforcement Point (PEP)** must verify the decision **before writing the grant**.

```mermaid
flowchart TD
    A["Request to provision grant AR-201"] --> B["Authenticate provisioning actor"]
    B --> C["Load grant request, approval, grantee, resource from server"]
    C --> D{"Data and state complete?"}
    D -- "No" --> X["Do not execute: DENY / appropriate error"]
    D -- "Yes" --> E["Check grant authority, tenant, action, SoD, expiry"]
    E --> F{"ALLOW?"}
    F -- "No" --> X
    F -- "Yes" --> G["Transaction: verify revision and request.state"]
    G --> H["Insert grant + mark provisioned + write audit/outbox"]
    H --> I{"Commit succeeded?"}
    I -- "No" --> Y["Rollback / safe retry"]
    I -- "Yes" --> J["Grant active per contract; update evaluation path"]
```

An illustrative implementation:

```ts
async function provisionPermission(request: Request) {
  const principal = await authenticate(request); // 401 if invalid

  return db.transaction(async (tx) => {
    // Lock request to prevent two provisioners from processing concurrently.
    const grantRequest = await tx.grantRequests.findForUpdate(
      request.params.grantRequestId,
    );
    if (!grantRequest) return notFound();

    const [actor, grantee, document, approval, authority] =
      await loadTrustedProvisionContext(tx, principal.id, grantRequest);

    const decision = authorizeProvision({
      actor,
      grantee,
      document,
      request: grantRequest,
      approval,
      authority,
      nowMs: Date.now(),
    });
    if (decision.effect !== "ALLOW") return forbidden();

    // An approved grant request may only be provisioned once.
    const grant = await tx.grants.insertUnique({
      requestId: grantRequest.id,
      tenantId: grantRequest.tenantId,
      granteeId: grantRequest.granteeUserId,
      documentId: grantRequest.documentId,
      actions: grantRequest.actions,
      expiresAtMs: grantRequest.expiresAtMs,
      status: "active",
      provisionedByUserId: principal.id,
    });

    const transitioned = await tx.grantRequests.markProvisioned({
      id: grantRequest.id,
      expectedState: "approved",
      expectedRevision: grantRequest.revision,
    });
    if (!transitioned) {
      throw new Error("STALE_GRANT_REQUEST"); // Roll back the inserted grant as well.
    }

    await tx.audit.insert({
      actorId: principal.id,
      action: "permission.provision",
      grantId: grant.id,
      requestId: grantRequest.id,
      tenantId: grantRequest.tenantId,
    });

    await tx.outbox.insert({
      kind: "grant.provisioned",
      grantId: grant.id,
      tenantId: grantRequest.tenantId,
    });

    return ok({ grantId: grant.id });
  });
}
```

The functions `findForUpdate`, `insertUnique`, `markProvisioned`, and `loadTrustedProvisionContext` are **pseudocode**, not standard ORM APIs. In production, you must:

- Place a **unique constraint** on the grant source (such as `requestId`), verify the result of `markProvisioned`, and roll back if state or revision does not match. Never return success if the conditional update did not affect the exact record.
- Ensure actor privileges, grantee membership, approval, and grant authority are **consistent within the transaction**; if concurrent revocation is possible, use appropriate locks/versions/rechecks.
- Persist grant state, audit, and outbox in the same transaction when mandatory audit obligations must be atomic with the granted permission.
- For external systems requiring permission sync, use a `provisioning` state or equivalent until complete, never marking `active` before permissions actually take effect per contract.
- Design for **idempotency**: retrying after a timeout must not create duplicate grants or dispatch duplicate provisioning tasks.

**Never execute the grant first and check authorization afterward.** Also never expose an endpoint accepting arbitrary `role`, `tenantId`, or `actions` from the client and directly updating memberships.

### When Multiple Permission Stores or External Systems Exist

Some products provision permissions into external identity providers, cloud IAM, or SaaS apps. Writing a local row with `status=active` **does not necessarily mean the permission is active in the target system**.

Define states such as `approved` → `provisioning` → `active`, or `failed` / `pending_retry`. Retries must preserve the exact policy version and permission bounds; never switch to a broader-privilege account to "rescue" a failed task. If the outcome cannot be proven, do not falsely report that the permission was granted.

## 8. Provisioned Permissions Must Still Be Checked at Use Time

Provisioning does not replace per-request authorization evaluation. After creating the grant `Lan → document.read → D-10`, the server must still check:

1. Lan is authenticated and her membership remains valid.
2. The grant is `active`, within its validity window, and not revoked.
3. The requested action is in the granted `actions` set.
4. The document being read is **specifically D-10 in tenant A**, without an out-of-policy tenant or owner change.
5. ABAC conditions such as classification, state, purpose of use, or session restrictions still hold.
6. Mandatory obligations (audit, masking, watermarking) complete before releasing data if required by policy.

Example server-side filter:

```text
subject  = Lan, tenant A
action   = document.read
resource = D-10, tenant A
grant    = active, document.read, D-10, not expired
=> ALLOW if all other conditions are valid

subject  = Lan, tenant A
action   = document.export
resource = D-10, tenant A
grant    = active, document.read only
=> DENY

subject  = Lan, tenant A
action   = document.read
resource = D-20, tenant A
grant    = active, D-10 only
=> DENY
```

Distinguish **permissions the grantee holds** from **permissions usable in a given context**. A `document.read` grant does not prove the user may export, share, change classification, or access resources in another tenant.

For lists, searches, and bulk exports, constrain the dataset directly on the server; never rely on "just hiding buttons" or frontend filtering. For batches, evaluate each resource or run a query with equivalent authorization constraints.

## 9. Expiration, Renewal, and Revocation

**Time-bounded least privilege** is just as important as resource scoping. A permission granted for one day of support must not persist indefinitely.

### Just-in-Time and Temporary Access

In a **just-in-time (JIT)** model, permissions are granted right before the needed task and expire automatically after a short fixed duration. For example, support receives report-viewing access for 30 minutes tied to a support ticket ID.

Upon expiration, the PEP must **stop accepting** the grant even if the record has not been physically deleted. A cleanup job may run later, but authorization decisions must never depend on whether the cleanup job has run.

### Revocation and Stale Permission Issues

Suppose Lan's permission is revoked at 09:05, yet a token or cache still allows reading D-10 until 10:00. The system must define its required consistency guarantees upfront:

- **Near-real-time revocation:** evaluate permissions against the authoritative source, invalidate caches, or check permission version/epoch.
- **Short-lived tokens:** reduce the continued-use window; dedicated revocation mechanisms may be needed for sensitive permissions.
- **Pending background tasks:** re-verify grants at execution time if policy requires; never use service accounts to bypass stale user permissions.
- **Download links / exported files:** define validity, expiration limits, and how to stop serving data when a grant is revoked.

Never claim that "setting `status=revoked` immediately removes access everywhere" if permission data remains in caches, tokens, or integrated systems.

### Renewals Must Be Re-Evaluated

Renewal should not blindly push `expiresAt` far into the future without checks. For each renewal, verify whether the subject still needs the access, whether resource/role/tenant changed, whether the old approval still covers the new conditions, and whether a new request/revision is required.

Offboarding, team transfers, or project completion are events that should trigger **revoke** or grant review. Lingering permissions are a common cause of access beyond actual need.

## 10. Security Pitfalls When Provisioning Permissions

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Treating `permission.grant` as equivalent to `document.read` | Readers share documents with others on their own | Check dedicated grant authority |
| Allowing arbitrary edits to `role` or `actions` | Users self-grant `admin`, `export`, `policy.update` | Action/role allowlist and provisioning controls |
| Trusting `tenantId` in request | Tenant A grants permissions on B's resources | Cross-check membership, resource, and tenant on server |
| Checking only grantor's role | Admins grant across every project/tenant | Check exact object, scope, and ABAC policy |
| Approval not bound to revision | Approved for read, provisioned for export | Verified snapshot/revision/digest |
| Self-provision or self-approval | One person opens sensitive permissions for themselves | Maker–checker and SoD on real identities |
| Grants lacking expiration for temporary work | Permissions accumulate and outlive need | TTL/JIT and periodic review |
| Retries creating duplicate grants | Duplicate permissions, hard to revoke and audit | Idempotency, unique constraints, transactions |
| Marking `active` before target system confirms | UI reports granted while permissions are inconsistent | Provisioning state and reconciliation |
| Grant revoked yet cache retains old Permit | Continued unauthorized data reading | Appropriate validity and invalidation/epoch mechanisms |
| Provisioning running under global-admin service account | Worker skips grantor/approval checks | PEP in worker, restrict service authority |
| Grants lacking audit logs | Unknown who granted or for which request | Audit with request, approval, actor, and version |
| Bulk grant checking only the first element | Grants out-of-scope permissions | Check every grant and use transactions |
| Granting anyway on policy load failure to avoid downtime | Fail-open, permissions granted when system errors | Fail closed, bounded retry, return error |

### Never Turn Errors into Permit

When approvals, grantable scopes, memberships, or resource classifications cannot be loaded, the server **cannot prove ALLOW**. The system must refuse execution and return an appropriate error if it is an infrastructure failure, rather than assigning a default role or assuming every tenant admin can grant anything.

The **deny by default** principle applies at both grant time and use time. When a new action type is added without a provisioning policy yet, never accept it automatically just because a route or valid TypeScript type exists.

## 11. Testing and Auditing Provisioning

Test through **real APIs and persisted permission data**, not just the `authorizeProvision` function. When expecting DENY, verify no new grant is created, no membership/role is updated, and no unauthorized provisioning events are emitted.

| Case | Setup | Expectation |
| --- | --- | --- |
| 1 | Tenant admin A has authority to grant `read` on D-10/A, valid request and approval | **ALLOW** and creates the exact grant |
| 2 | Regular user requests to grant `read` to someone else | **DENY** if lacking grant authority |
| 3 | Tenant admin A grants access to document D-20 belonging to B | **DENY** |
| 4 | Grantor adds themselves as grantee | **DENY** per SoD policy |
| 5 | Approval self-approved by requester | **DENY** |
| 6 | Request modified from `read` to `export` after approval | **DENY** if revision/snapshot mismatches |
| 7 | Grant contains an action not in `grantableActions` | **DENY** |
| 8 | Grant exceeds maximum allowed duration | **DENY** |
| 9 | Exporting `restricted` document via forbidden flow | **DENY** |
| 10 | Grantee membership is disabled | **DENY** |
| 11 | DB/PDP/approval service unavailable | **Do not provision**, appropriate operational error |
| 12 | Two concurrent provision requests for the same AR-201 | **One valid grant**, no duplicates |
| 13 | Retry after commit when client lost response | **No extra grant or duplicate outbox** |
| 14 | Marking request provisioned fails inside transaction | **Rollback grant**, do not report success |
| 15 | Grant is `revoked` or expired | **Cannot be used** |
| 16 | Target's membership revoked between check and commit | **Do not create permission violating consistency policy** |
| 17 | Provisioning to external system fails | **Do not falsely mark active**; retry/reconcile |
| 18 | Bulk grant request contains a grant to another tenant | **Do not provision unauthorized items** |

### Audit Event

Grant creation logs can record metadata such as:

```json
{
  "actorId": "user-mai",
  "action": "permission.provision",
  "tenantId": "tenant-A",
  "granteeId": "user-lan",
  "resourceType": "document",
  "resourceId": "D-10",
  "grantedActions": ["document.read"],
  "requestId": "AR-201",
  "approvedBy": "user-binh",
  "grantId": "grant-501",
  "result": "SUCCESS",
  "policyVersion": "grants-v3",
  "correlationId": "req-714"
}
```

Record denied attempts and evaluation failures where appropriate; avoid logging access tokens, passwords, secret keys, or unnecessary document contents. Audit logs must also be protected by their own access policies. Monitor signals such as repeated self-provisioning attempts, cross-tenant grant requests, spikes in export grants, or unexpired grants with no accountable owner.

## 12. Practice Scenario

A contract management platform has two tenants A and B. Lan is an editor on project P-10 in tenant A. Mai is tenant admin for A, authorized to grant `contract.read` on contracts in P-10 but not authorized to grant `contract.export`. Binh is an independent approver in tenant A.

Lan requests read access to contract C-21 of P-10 for 2 days. Binh approves request AR-7, and Mai provisions the grant.

**Predict the outcomes:**

| Scenario | Outcome |
| --- | --- |
| Mai grants `contract.read` on C-21/A to Lan, valid approval | **ALLOW** if all additional conditions hold |
| Mai grants `contract.export` to Lan on C-21/A | **DENY**, because it exceeds grant authority scope |
| Mai grants `contract.read` on C-30 belonging to tenant B | **DENY**, because of cross-tenant mismatch |
| Lan changes AR-7 from `read` to `export` after Binh approved | **Must not provision** on the modified request |
| Lan calls the provision API for herself | **DENY** per provisioning policy |
| Mai grants read on C-21, but persisting the grant fails | **Not provisioned**; handle error and retry safely |
| Lan's grant expires after 2 days | **No longer ALLOW** based on that grant |
| Lan transfers to another project and loses P-10 access | **Must re-evaluate/revoke** per project membership policy |

**Open question:** If Mai needs to grant view access on C-21 to an external support specialist outside tenant A for 30 minutes, should she simply add that account to the `tenant_admin` role?

**Hint:** Design an external sharing or guest mechanism with **an approval workflow, verified identity, restricted resource and action, short expiry, audit, and revocation**. Never use an admin role as a substitute for a time-limited read grant; cross-tenant policies must be designed explicitly and never inferred from permissions in tenant A.

## Key Takeaways

**Provision permission** is the controlled step of granting and activating permissions in the authorization lifecycle. Verify **grantor authority**, **grantee**, **action**, **resource**, **tenant**, **approval**, **separation of duties**, **duration**, and **content revision**. Creating a grant does not mean every future request will receive Permit: the server must still enforce authorization at use time, manage validity and revocation, synchronize caches or target systems, and maintain audit trails. Granting least privilege, in the right scope and for the right duration, reduces the risks of self-escalation, cross-tenant access, and lingering entitlements.
