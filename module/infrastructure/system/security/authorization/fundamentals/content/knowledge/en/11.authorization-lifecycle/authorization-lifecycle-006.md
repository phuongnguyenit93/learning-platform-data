# Review Permission: Reviewing and Recertifying Access Permissions

An employee transfers from the finance team to the product team. Their account remains active and they can log in normally, yet permissions to view payroll reports, export billing data, or administer an old workspace may no longer be needed. Without a re-verification process, permissions accumulate over time and create **privilege creep** risks.

**Review permission** is the activity of inspecting granted access permissions to determine which ones are still needed, which need adjustment, and which must be revoked. This is part of the **authorization lifecycle**: permission request → approval → provisioning → usage → **review/recertification** → modification or revocation. Review is not merely emailing a manager "do you approve?"; it must rely on real permission inventories, business context, accountable owners, justified decisions, and post-review enforcement evidence.

This lesson belongs to the **Authorization lifecycle** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Learners will apply the **subject – action – resource – context** model, RBAC, ABAC, object-level and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing to build a secure review workflow.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **permission review** from per-request authorization evaluation and approving a new access request.
- Inventory **assigned** and **effective** permissions, covering roles, groups, object grants, tenant memberships, service principals, and inherited permissions.
- Determine who is allowed to review whose permissions, within which resource/tenant scope, while enforcing **separation of duties (SoD)**.
- Build the campaign and review item lifecycle from scoping and snapshotting to decisions and revocation execution/verification.
- Design APIs and audit records for **KEEP**, **REVOKE**, **ADJUST**, and **ESCALATE** outcomes without confusing review decisions with enforcement.
- Handle permissions changing mid-review, cross-system drift, active sessions, and emergency exceptions.
- Test for cross-tenant access, IDOR/BOLA, privilege escalation, self-approved reviews, race conditions, and failed remediation tasks.

## 2. What Permission Review Is — and Is Not

In access governance practice, these activities are related but not equivalent:

| Activity | Primary Question | Timing |
| --- | --- | --- |
| **Authentication** | Who is the subject; is the session/token trustworthy? | At login and request handling |
| **Authorization evaluation** | Can the subject perform the action on the resource in the current context? | When a protected request executes |
| **Permission request** | Should a **new** permission be granted to the subject? | Before granting |
| **Permission review / access recertification** | Is an **existing** permission still needed, accurate, and safe? | Periodically, event-driven, or on risk change |
| **Revocation / remediation** | Was a permission marked for revocation actually removed? | After review decision or revocation event |
| **Audit** | Who granted, reviewed, modified, used permissions, and what happened? | Throughout the lifecycle |

For example, someone holds the `admin` role in tenant A and `viewer` in tenant B:

- **Evaluation:** May they call `member:invite` in tenant B? The system returns `DENY` because the role in B does not allow it.
- **Review:** Why do they still hold `admin` in tenant A? Who is accountable for confirming it? Should it be downgraded to `editor` or revoked entirely?
- **Remediation:** After the reviewer selects `REVOKE`, did the system actually remove the admin role from the source of truth and invalidate related access paths?

**A review decision is not a per-request authorization decision.** A reviewer clicking "keep" does not make APIs bypass PEP/PDP; likewise, a reviewer clicking "revoke" does not yet prove the permission was removed from databases, IAM, caches, and active sessions.

### "Review Permission" Is Itself an Action Requiring Authorization

The permission review feature itself may use actions such as `permission:review` or `access_review:decide`. Someone allowed to **view review lists** is not automatically allowed to **approve**, **execute revocations**, or **modify policies**. Distinguish:

- `access_review:read`: view review items within assigned scope.
- `access_review:decide`: confirm keep/revoke/adjust per campaign policy.
- `access_review:reassign`: transfer items to another valid reviewer.
- `permission:revoke` or `access_review:remediate`: actually modify grants in the source system.
- `policy:publish`: alter policies affecting many subjects, usually a higher administrative privilege.

These action names are **examples**, not a mandatory standard set. The principle is that **review** permission does not automatically allow modifying arbitrary permissions or changing tenant policies.

## 3. Identifying Exactly Which Permissions Need Review

Looking only at a single `role` column misses many effective access paths. A complete model should examine:

| Review Target | Example | What Must Be Verified |
| --- | --- | --- |
| **Identity and principal** | `(issuer, sub)`, `user-17`, service account | Identity still valid, no issuer confusion, ongoing need |
| **Tenant membership** | Member in tenant A/B | Still belongs to tenant; active/suspended status |
| **Role assignment (RBAC)** | `billing_admin` in tenant A | Role still needed; which actions it includes |
| **Group membership** | `finance-operators` | Indirect access via group still valid |
| **Direct object grant/ACL** | `document-42:read` | Exact object, right owner, expiration set |
| **Policy/ABAC attributes** | `department=finance`, `clearance=restricted` | Attributes match reality, still eligible |
| **Service principal/workload** | `export-worker` granted access to tenant A | Workload still exists, scope/credentials minimal |
| **Delegation/temporary access** | Acting on behalf of user, break-glass | Who delegated; reason, duration, revocation conditions |
| **Artifacts/access tokens** | Signed URLs, API keys, sessions | Can old permissions continue via issued credentials or artifacts |

A grant can be represented as:

```text
grant = {
  principal: "tp-A-17",
  tenant: "tenant-A",
  action: "document:export",
  resourceScope: "project-7",
  source: "role:analyst",
  status: "ACTIVE",
  expiresAt: null
}
```

A crucial piece of data is the **permission source**. If a user receives `document:export` via role `analyst`, deleting a non-existent direct grant row will not revoke the permission. If a user holds permission via both a group and an ACL, removing the role while forgetting the group leaves the permission **still effective**.

### Assigned Permissions Differ from Effective Permissions

- **Assigned permission:** permission granted directly or indirectly via membership/role/group/policy.
- **Effective permission:** action that can actually be allowed by PDP/PEP after applying all tenant, object, ABAC, deny-rule, and context conditions.

For example, role `editor` includes `document:update`, yet the document is `PUBLISHED`: the role remains assigned, while policy denies updates on that document. During review, display both the **grant source** and relevant **restricting conditions**; never assume a role grants absolute access across all objects.

A `DENY` in one evaluation does not prove a grant is redundant; it might stem from resource state or another context. Conversely, a seemingly harmless role row can generate broad effective access in other contexts.

## 4. When Should Reviews Occur?

Organizations typically combine **periodic reviews** with **event-driven reviews**:

| Trigger Type | Example | Reason |
| --- | --- | --- |
| Periodic/risk-based | Review admin, finance, export, and sensitive data permissions on an approved cadence | Detect privilege creep |
| Role/team transfer | Employee changes team or project | Old permissions may no longer be needed |
| Offboarding | Employee leaves organization | Revoke permissions and credentials appropriately |
| Tenant change | Workspace transfer, customer contract termination | Prevent cross-tenant access |
| Owner change | Document or project transfers to another owning unit | Confirm ACLs and ownership |
| Classification change | Project elevated to `CONFIDENTIAL` | Previously granted permissions may now be too broad |
| Role/policy change | Role `analyst` gains `data:export` | Effective permissions of all members may change |
| Anomaly detection | Dormant accounts, leaked credentials, abnormal exports | Risk-based review and emergency action |
| Expiring temporary access | `expiresAt` approaching | Revoke or re-request with justification |

No single fixed schedule fits every system. Cadence should depend on data sensitivity, privilege level, organizational requirements, grant lifetimes, and change-detection capability. **Periodic reviews do not replace immediate revocation on security incidents or offboarding.**

## 5. Roles in a Review Campaign

| Role | Responsibility | Boundary to Protect |
| --- | --- | --- |
| **Campaign owner** | Defines scope, deadline, methodology, and evidence | Does not automatically hold permission to modify all grants |
| **Reviewer** | Confirms ongoing need, records decision and justification | Only reviews assigned items; prevent self-approval |
| **Resource/data owner** | Understands business context and resource sensitivity | Can review access on managed resources, never cross-tenant |
| **Manager** | Verifies grantee still performs matching job duties | May lack policy details on a specific resource |
| **Security/compliance** | Defines risks, SoD, tracks exceptions and evidence | Must not become a default review bypass path |
| **Remediation executor** | Modifies roles, grants, groups, or credentials in source systems | Must hold dedicated action and execution permissions |
| **PAP / policy owner** | Governs and publishes policies used for evaluation | Policy-wide changes require independent review/approval |
| **PDP/PEP** | Evaluates and enforces permissions at request time | Must not grant access merely because an item says "KEEP" |

### Separation of Duties (SoD)

Example rules:

1. The subject under review **must not self-approve** their own privileged permissions.
2. Someone able to edit grants directly must not fabricate unverified "reviewed" evidence for themselves.
3. Reviewers may only decide items within the right tenant and delegated scope.
4. If the target's manager lacks sufficient knowledge of sensitive permissions, require a resource owner or security reviewer.
5. Campaign admin permissions do not implicitly override reviewer decisions.

SoD depends on risk: low-sensitivity read permissions may follow a different workflow than admin role changes or payment approval rights. If a substitute reviewer or exception handling is needed, record **justification, authorizing approver, and expiration**.

## 6. End-to-End Review Flow

```mermaid
flowchart TD
    A["Trigger campaign by schedule/event"] --> B["Define tenant, scope, permission types, risk level"]
    B --> C["Collect grants + memberships + roles + ACLs + policy version"]
    C --> D["Normalize inventory and capture snapshot"]
    D --> E["Assign valid reviewer per tenant/resource"]
    E --> F{"Reviewer authorized to view and decide item?"}
    F -- "No" --> X["Block operation; audit"]
    F -- "Yes" --> G["Inspect evidence, need, and risk"]
    G --> H{"Decision"}
    H -- "KEEP" --> K["Record evidence, next review date"]
    H -- "REVOKE / ADJUST" --> I["Create controlled remediation task"]
    H -- "ESCALATE" --> J["Route to authorized reviewer/approver"]
    J --> F
    I --> L["Executor verifies current state, applies change"]
    L --> M{"Permission changed with no unintended residual effect?"}
    M -- "No" --> N["FAILED/PENDING; retry, investigate, do not close item"]
    M -- "Yes" --> O["Reconcile effective permissions; store evidence"]
    O --> P["Close item and campaign when criteria met"]
    K --> P
```

### Step 1 — Selecting Review Scope

Scope can be an entire tenant, a project, sensitive privilege sets, dormant accounts, or service principals with export access. Avoid overly broad campaigns where reviewers lack context to evaluate. Every item should clearly identify:

- **Who** holds access: identity with issuer, tenant principal, or workload identity.
- **What permission:** role, action, action group, or specific grant.
- **On what:** tenant, project, object, or resource type.
- **From where:** direct grant, group, role, policy, delegation, or external system.
- **Validity and risk:** expiration, status, classification, and privacy-bounded usage data.

### Step 2 — Capturing a Traceable Snapshot

A snapshot shows reviewers permissions and evidence **as of campaign creation time**. Store collection timestamp, role/policy version, source ID, and grant status. A snapshot is not an immutable truth about **current** permissions: between review and remediation, a grant may have already changed or been revoked.

### Step 3 — Assigning Reviewers

Reviewers must have **permission on the item**, not just a generic `manager` role. For private objects or other scopes, they may only see **minimal metadata** needed to evaluate, without gaining full read access to resource contents.

### Step 4 — Making Justified Decisions

| Review Outcome | Meaning | Next Action |
| --- | --- | --- |
| **KEEP** | Permission is still needed and fits scope | Record decider, reason, evidence, next review date |
| **REVOKE** | Permission is no longer needed or risk is unacceptable | Create revocation task on exact **grant source**, verify effect |
| **ADJUST** | Need to narrow role/scope or duration | Propose least-privilege replacement grant, apply per policy, verify |
| **ESCALATE** | Reviewer lacks authority or information | Route to appropriate reviewer, preserve history |
| **EXCEPTION** (if supported) | Temporarily retain under approved exception | Requires dedicated approver, expiration, compensating controls, audit |

Never treat **no response** as `KEEP` by default. When a review deadline expires, organizational policy must clearly define escalation, temporary suspension, controlled revocation, or another action. For high-risk permissions, silence is not proof of continued need; however, auto-revoking critical operational permissions also requires risk assessment and recovery plans.

### Step 5 — Remediate and Verify

A `REVOKE` decision is only an **intent to change**. Remediation must remove or narrow the grant at the source system, then verify no equivalent access path remains. Mark `COMPLETED` only when the operation is confirmed per contract, never merely upon enqueueing a message.

## 7. Permission Review Through the PEP – PDP – PAP – PIP Lens

- **PIP** provides the inventory and actual attributes: role assignments, groups, object ACLs, member statuses, grant sources, and related documents. Attributes must be fresh and tenant-scoped.
- **PDP** decides whether a reviewer can view/decide an item and whether an executor can modify a grant. It still evaluates application permissions when users call APIs post-review.
- **PEP** in the review API blocks unauthorized item access and forwards only valid decisions to the workflow. PEPs in admin/permission services block unauthorized grant edits.
- **PAP** governs general policies, including review rules or authorization policies; changing a policy has broader impact than revoking an individual grant.

Reviews introduce new **resources** such as `campaign`, `reviewItem`, and `remediationTask`. They also require authorization:

```text
subject  = reviewer-28 (tenant-A, assignedReviewerOf=item-73)
action   = access_review:decide
resource = item-73 (tenant-A, targetPrincipal=tp-A-17)
context  = {campaignStatus: OPEN, deadline, reviewMethod}

ALLOW only when:
  reviewer is authenticated with active membership in tenant-A;
  reviewer is assigned to item-73 or has valid delegation;
  item and campaign share the same tenant, in reviewable state;
  reviewer is not target when policy forbids self-review;
  no SoD conflict or unapproved exception exists.
Otherwise DENY.
```

Holding `access_review:decide` **does not automatically grant `permission:revoke`**. Revocation must be executed by a separate principal/service with explicit permissions per an approved workflow.

## 8. Data Model for Campaigns and Review Items

A reference design:

```text
access_review_campaigns
  id, tenant_id, scope, status, opened_at, due_at, snapshot_at,
  policy_version, created_by

access_review_items
  id, tenant_id, campaign_id, target_principal_id,
  source_grant_id, source_system, resource_scope, permission,
  assigned_reviewer_id, status, snapshot_version, item_version

access_review_decisions
  id, tenant_id, item_id, reviewer_id, decision, reason,
  decided_at, observed_snapshot_version

access_review_remediations
  id, tenant_id, item_id, requested_action, status,
  source_system, execution_attempts, verified_at

access_review_events
  id, tenant_id, campaign_id, item_id, actor_id,
  event_type, timestamp, correlation_id
```

These tables represent **business concepts**, not a mandatory schema. Real systems may separate grants, role assignments, ACLs, service credentials, and approvals into distinct stores; in multi-system campaigns, review items must reference the exact **grant source** rather than just storing a `permission` string.

### Tenant Constraints at the Database Layer

Simplified PostgreSQL example:

```sql
CREATE TABLE access_review_campaigns (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('DRAFT', 'OPEN', 'CLOSED', 'CANCELLED')),
    opened_at TIMESTAMPTZ,
    due_at TIMESTAMPTZ,
    snapshot_at TIMESTAMPTZ NOT NULL,
    policy_version TEXT NOT NULL,
    UNIQUE (tenant_id, id)
);

CREATE TABLE access_review_items (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    campaign_id UUID NOT NULL,
    target_principal_id UUID NOT NULL,
    source_grant_id TEXT NOT NULL,
    assigned_reviewer_id UUID NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('PENDING', 'DECIDED', 'REMEDIATING',
                        'VERIFIED', 'ESCALATED', 'FAILED')),
    item_version BIGINT NOT NULL DEFAULT 1,
    snapshot_version TEXT NOT NULL,
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, campaign_id)
      REFERENCES access_review_campaigns (tenant_id, id)
);

CREATE TABLE access_review_decisions (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    item_id UUID NOT NULL,
    reviewer_id UUID NOT NULL,
    decision TEXT NOT NULL
      CHECK (decision IN ('KEEP', 'REVOKE', 'ADJUST', 'ESCALATE')),
    reason TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, item_id)
      REFERENCES access_review_items (tenant_id, id)
);
```

**Composite foreign keys** force items and campaigns to share a tenant, and decisions and items to share a tenant. For production, add tenant-scoped keys to principals and reviewers, indexes, state versioning, uniqueness of final decisions, retention controls, and handling for multi-round reviews. Foreign keys alone do not replace application-level authorization checks.

## 9. Building an Inventory That Explains Effective Permissions

A query listing only direct grants misses permissions inherited via roles/groups. Start with a tenant-scoped query:

```sql
SELECT
    g.tenant_id,
    g.principal_id,
    g.grant_id,
    g.action,
    g.resource_scope,
    g.source_type,
    g.source_id,
    g.expires_at
FROM permission_grants AS g
JOIN tenant_principals AS p
  ON p.tenant_id = g.tenant_id
 AND p.principal_id = g.principal_id
WHERE g.tenant_id = :tenant_id
  AND g.status = 'ACTIVE'
  AND p.status = 'ACTIVE';
```

This query **only illustrates a grant inventory** on an assumed schema. It does not fully compute role expansion, group nesting, deny rules, owner-based access, ABAC, or dynamic delegations. To determine effective permissions:

1. Gather direct assignments and group/role relationships.
2. Expand inherited permissions per policy engine semantics, with cycle protection if groups nest.
3. Combine restrictive rules, ABAC conditions, and tenant/resource scopes.
4. Display **explanation/provenance**: which membership/role/grant confers this permission.
5. If querying the PDP to measure effective access, interpret results strictly for the **queried context**, without generalizing from a single `PERMIT`.

### Example of Overlapping Permission Sources

Lan holds `document:read` through both the `analyst` role and the `project-readers` group. If a reviewer decides to revoke `analyst` because analysis work ended yet forgets the group, Lan still has `document:read`. In multi-source permission systems, reviews must identify **which source to revoke** and verify final outcomes, avoiding falsely reporting "access removed".

Each item should carry `sourceGrantId` or an equivalent identifier; for effective permissions backed by multiple sources, workflows may create multiple remediation tasks or ask reviewers to evaluate the full related permission group.

## 10. API Example: Reviewer Submitting a Decision

Suppose the endpoint is:

```http
POST /api/tenants/tenant-A/access-reviews/campaign-5/items/item-73/decide
Authorization: Bearer <valid-token>
Content-Type: application/json
If-Match: "3"

{
  "decision": "REVOKE",
  "reason": "Transferred projects; data export permission no longer needed"
}
```

The server cannot merely check `user.role === "manager"` or trust a client-sent `assignedReviewerId`. It must verify tenant, campaign, item, reviewer assignment, SoD, status, and version.

### Illustrative TypeScript Code

```ts
type ReviewChoice = "KEEP" | "REVOKE" | "ADJUST" | "ESCALATE";

type ReviewItem = {
  id: string;
  tenantId: string;
  campaignId: string;
  assignedReviewerId: string;
  targetPrincipalId: string;
  sourceGrantId: string;
  snapshotVersion: string;
  itemVersion: number;
  status: "PENDING" | "DECIDED" | "REMEDIATING" |
          "VERIFIED" | "ESCALATED" | "FAILED";
};

type ReviewInput = {
  decision: ReviewChoice;
  reason: string;
  // ADJUST requires a separately validated change request.
  replacementGrant?: {
    action: string;
    resourceScope: string;
    expiresAt: string | null;
  };
};

async function decideReviewItem(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const campaignId = parseCampaignId(req.params.campaignId);
  const itemId = parseItemId(req.params.itemId);
  const input: ReviewInput = validateReviewInput(req.body);
  const expectedVersion = parseRequiredIfMatch(req.headers["if-match"]);

  const result = await db.transaction(async tx => {
    const reviewer = await tx.principals.findActiveInTenant({
      actorId: actor.id,
      tenantId
    });
    if (!reviewer) throw new ForbiddenError();

    const campaign = await tx.reviewCampaigns.findOneForUpdate({
      id: campaignId, tenantId
    });
    const item: ReviewItem | null = await tx.reviewItems.findOneForUpdate({
      id: itemId, tenantId, campaignId
    });
    if (!campaign || !item) throw new NotFoundError();

    // Never take decision authority from request body.
    const canDecide = policy.can(reviewer, "access_review:decide", {
      tenantId, campaign, item
    });
    const isAssigned =
      item.assignedReviewerId === reviewer.id;
    const isSelfReview =
      item.targetPrincipalId === reviewer.id;

    if (!canDecide || !isAssigned || isSelfReview) {
      throw new ForbiddenError();
    }
    if (campaign.status !== "OPEN" || item.status !== "PENDING") {
      throw new ConflictError();
    }
    if (item.itemVersion !== expectedVersion) {
      throw new PreconditionFailedError();
    }

    // Verify ADJUST does not exceed reviewer's decision scope.
    validateReplacementGrantForScope(input, reviewer, item);

    // Review decision does not directly mutate permissions in the same handler.
    const decision = await tx.reviewDecisions.insert({
      tenantId,
      itemId: item.id,
      reviewerId: reviewer.id,
      choice: input.decision,
      reason: input.reason,
      observedSnapshotVersion: item.snapshotVersion
    });

    const nextStatus = input.decision === "ESCALATE"
      ? "ESCALATED"
      : input.decision === "KEEP" ? "DECIDED" : "REMEDIATING";

    await tx.reviewItems.updateIfVersion({
      id: item.id,
      tenantId,
      expectedVersion,
      status: nextStatus
    });

    // Outbox in the same transaction for durable remediation dispatch.
    if (input.decision === "REVOKE" || input.decision === "ADJUST") {
      await tx.outbox.insert({
        eventType: "access_review_remediation_requested",
        tenantId,
        campaignId,
        itemId,
        decisionId: decision.id
      });
    }
    return { itemId, decisionId: decision.id, status: nextStatus };
  });

  return res.status(200).json(result);
}
```

This is **illustrative code**; `Request`, `Response`, repositories, `policy.can`, validation, transactions, and errors depend on the framework. Real systems must handle deadlines, valid delegations, multi-level SoD, and re-review of escalated items. The snippet states **self-review is always forbidden** in this example; other business workflows may permit exceptions only with explicit authorization and clear audit evidence.

### Why Separate Review Decisions from Permission Revocation?

A reviewer may be authorized to **make a decision** without holding direct write access to IAM/ACLs. Separating the two steps helps:

- Ensure review decisions are controlled and cannot accidentally grant additional access.
- Accurately record who decided and which service executed the change.
- Retry/remediate safely when connectors to source systems are unavailable.
- Verify outcomes instead of assuming issuing a grant deletion command means completion.

For policies requiring **emergency revocation**, there is no need to wait for periodic campaigns; a direct workflow with proper authentication/approval can exist. Separation of responsibilities remains crucial.

## 11. Remediation: Actually Revoking or Adjusting Permissions

A remediation task should execute against **current** state, never blindly against the snapshot. For instance, `item-73` was created when Lan held `admin`, yet between review and execution security already revoked that role. The worker must:

1. Load the task, item, and grant source within the **exact tenant**.
2. Verify the task/decision was validly created and not canceled or superseded.
3. Compare `sourceGrantId` and version/current state; if the grant is already gone, mark **already satisfied** after verification without recreating it.
4. If the grant was modified to a different permission after the snapshot, handle **conflict/re-review** rather than mistakenly deleting a newer grant.
5. Send the revoke or narrow operation to the authoritative system using a least-privilege service principal.
6. Re-read permissions at the source and, when needed, verify **effective access** to confirm the targeted access path is gone.
7. Set status to `VERIFIED` only when verification evidence satisfies the contract.

### Illustrative Worker Code

```ts
async function remediateReviewItem(taskId: string, tenantId: string) {
  // Lease/fencing prevents two workers from processing the same task concurrently.
  const task = await remediationTasks.claim({ id: taskId, tenantId });
  if (!task) return;

  const item = await reviewItems.findOne({
    id: task.itemId, tenantId
  });
  if (!item || item.status !== "REMEDIATING") {
    await remediationTasks.markConflict(taskId);
    return;
  }

  const current = await grantSources.getGrant({
    tenantId,
    grantId: item.sourceGrantId,
    sourceSystem: task.sourceSystem
  });

  if (!current) {
    // Grant disappeared: still verify effective permissions per policy.
    await verifyAndCloseIfSatisfied(task, item);
    return;
  }

  if (current.version !== task.expectedGrantVersion) {
    await remediationTasks.markConflict(taskId);
    return; // Do not accidentally delete a newly adjusted grant.
  }

  if (task.action === "REVOKE") {
    await grantSources.revokeIfVersion({
      tenantId,
      grantId: item.sourceGrantId,
      expectedVersion: current.version,
      idempotencyKey: task.id
    });
  } else {
    await grantSources.replaceWithNarrowGrant(task);
  }

  await verifyAndCloseIfSatisfied(task, item);
}
```

Assuming `task` originated from an approved review decision and the service holds `permission:revoke`/`permission:adjust` in the tenant. Production implementations must verify **task validity** at trusted boundaries and handle connector errors, retries, credential security, race conditions, issued sessions, and audits/outboxes. `replaceWithNarrowGrant` needs appropriate transactional/compensation behavior to avoid granting the new permission while failing to revoke the old one.

### Revoking a Grant Does Not Necessarily Revoke Every Access Path

| Permission Source | Must Verify After Remediation |
| --- | --- |
| Direct role assignment | Role assignment deleted/narrowed |
| Group membership | Whether group membership still re-grants the action |
| Object ACL | Direct grant or sharing link revoked |
| ABAC policy | Whether `department`/`clearance` attributes still permit access in another context |
| Service principal | Whether credentials, tokens, tenant rights, and workload scope remain valid |
| Session/token | Whether old tokens, entitlement caches, and sessions invalidate per SLA |
| Issued artifacts | Whether issued signed URLs/exported files remain accessible per TTL |

You cannot "take back" data a user downloaded prior to revocation. Therefore, reviewing sensitive permissions must pair upfront with export limits, link lifetimes, and sharing channel controls.

## 12. Snapshots, Concurrency, and Policy Changes

Reviews often span days while permissions change minute by minute. Each item must distinguish:

```text
snapshot:
  role = billing_admin
  grantVersion = 12
  policyVersion = finance-v7

current:
  role = billing_viewer
  grantVersion = 14
  policyVersion = finance-v8
```

If a reviewer decided `REVOKE billing_admin` from the snapshot, the worker must not unconditionally delete the current `billing_viewer`. It must inspect **grant source**, version, mapping rules, and current effect.

Techniques:

- **Optimistic concurrency:** `If-Match`/`item_version` to prevent two reviewers from overwriting each other's decisions.
- **Conditional update / compare-and-swap:** modify only the exact grant if version/ID still matches.
- **Event-driven reconciliation:** when a grant changes, flag the item `STALE`/`NEEDS_REVIEW` or generate a fresh snapshot.
- **Policy/version awareness:** re-evaluate impact if role definitions or underlying policies change.
- **Idempotency:** replaying events or retrying must not double-revoke into errors or accidentally re-grant access.

A campaign may close once all items have decisions, yet to declare **remediation complete**, separate the count of decided items from items whose permissions are verified changed. Never merge both progress metrics into one "100% complete" number.

## 13. Reviewing Permissions in Multi-Tenant Systems

In multi-tenant SaaS, Lan may be `admin` in tenant A and `viewer` in tenant B. A reviewer from A must never view, decide, or revoke Lan's permissions in B.

Example request:

```http
POST /api/tenants/tenant-A/access-reviews/campaign-5/items/item-B-9/decide
```

The PEP must load the item by **tenantId AND campaignId AND itemId**. If the item actually belongs to B, never return B's owner/resource metadata; responses may use `404` per existence-hiding policy.

```sql
SELECT i.id, i.target_principal_id, i.assigned_reviewer_id,
       i.status, i.item_version
FROM access_review_items AS i
JOIN access_review_campaigns AS c
  ON c.tenant_id = i.tenant_id
 AND c.id = i.campaign_id
WHERE i.id = :item_id
  AND i.tenant_id = :tenant_id
  AND i.campaign_id = :campaign_id
  AND c.status = 'OPEN';
```

Rules to preserve:

1. Reviewers hold active memberships or explicit authorization in the tenant.
2. Reviewers are assigned to the item or hold properly scoped delegate permissions.
3. Item, campaign, target principal, grant, and resource scope bind to the **same tenant**, unless cross-tenant access is explicitly designed/controlled.
4. Caches, audits, events, object storage, and batch APIs must all bind to the tenant.
5. Executor services follow least privilege; internal services are never implicitly super-admins across all tenants.

**Tenant isolation is mandatory for reviews**, not just for business data-reading APIs.

## 14. Auditing and Review Evidence

A review is valuable when later it can answer: *Who saw what set of permissions? Who decided to keep/revoke? On what basis? Where did the revocation execute and was it verified?*

Example event:

```json
{
  "eventType": "access_review_decision_recorded",
  "tenantId": "tenant-A",
  "campaignId": "campaign-5",
  "itemId": "item-73",
  "targetPrincipalId": "tp-A-17",
  "sourceGrantId": "grant-A-98",
  "reviewerPrincipalId": "tp-A-28",
  "decision": "REVOKE",
  "reasonCode": "ROLE_NO_LONGER_REQUIRED",
  "snapshotVersion": "grants-snapshot-2026-11",
  "itemVersion": 3,
  "correlationId": "req-a351"
}
```

### Evidence to Retain

| Type | Content |
| --- | --- |
| **Scope evidence** | Campaign selection criteria, tenant, permission types, timestamp |
| **Snapshot/provenance** | Data sources, grant ID, role/group, policy version, collection timestamp |
| **Reviewer evidence** | Assigned reviewer, assignment basis, delegate authorization if any |
| **Decision evidence** | Decider, outcome, reason, timestamp, item version |
| **Remediation evidence** | Executor, task ID, connector result, pre/post grant version |
| **Verification evidence** | Post-change effective permissions, evaluation or source query results |
| **Exception evidence** | Approver, reason, expiration, compensating controls |

Audits and snapshots may contain personal/sensitive data. Enforce access limits, retention periods, tamper protection, and data minimization. Never log passwords, tokens, API keys, secrets, private document contents, or full sensitive permission lists into uncontrolled locations.

**Auditing does not replace enforcement.** Even if logs record `REVOKE`, the PEP must actually block permissions based on current grants/policies.

## 15. Common Risks and Design Mistakes

| Flaw | Scenario | Prevention |
| --- | --- | --- |
| **Reviewing by role name only** | Reviewer approves "viewer" while missing export permission via group | Inventory effective access and grant sources |
| **Self-reviewing privileged rights** | Admin keeps their own admin role | SoD, independent reviewer, escalation |
| **BOLA on review items** | Swapping `itemId` to approve another user's rights | PEP filters tenant, campaign, assigned reviewer |
| **Cross-tenant review** | Reviewer A accesses item B | Tenant-bound lookup and authorization |
| **Marking complete before revoke** | Queue fails yet item displays "revoked" | Separate remediation state, verify actual state |
| **Inherited permissions missed** | Removing role while group still re-grants access | Recompute effective access, provenance |
| **Stale snapshot** | Accidentally deleting a grant that was legitimately changed | CAS/versioning, conflict, and re-review |
| **KEEP on non-response** | User keeps permissions because reviewer missed deadline | Policy-driven escalation/expiry, no auto-approval |
| **Review lacking context** | Reviewer clicks keep-all for not knowing the resource | Resource owner, explain action/scope/risk |
| **Creating new grants via ADJUST** | Reviewer widens rights with custom payload | Validate replacement stays within scope and separate approval |
| **Global-privilege review service** | Buggy workload crosses tenant and wipes permissions | Least privilege, tenant scoping, audit |
| **Credentials remain active** | Grant deleted while old tokens/sessions/API keys still work | Revocation strategy and post-revocation verification |
| **Metadata leakage in reports** | Reviewer views secret document rights outside scope | Field-level visibility and export authorization |
| **Policy drift** | PAP changes rule post-review, re-opening effective rights | Reviews triggered by policy changes, versioning |
| **Unclosed investigation loops** | `FAILED` remediations linger with no owner | SLAs, alerts, escalation, and reconciliation |

### Do Not Equate "Unused" with "Unneeded"

Access logs help prioritize dormant permissions, yet do not justify automatic revocation in all cases: a permission used only during rare incidents may still be needed. Conversely, "used last week" does not prove the permission is legitimate. Reviews must consider current duties, separation of duties, sensitivity, grant source, and organizational policy.

## 16. Permission Review Test Matrix

Setup:

- Tenant A has Lan (`editor` and export permission on project A1), Minh (reviewer assigned Lan's items), Hoa (review manager).
- Tenant B has independent users and items; Minh has no permissions in B.
- Lan holds `document:read` via both role `analyst` and group `project-readers`.
- Service principal `exporter-A` holds temporary permissions in tenant A.
- Campaign `C-A` is `OPEN`, item `I-A` has `itemVersion=3`.

| Test Case | Scenario | Expectation |
| --- | --- | --- |
| Valid reviewer | Minh submits `KEEP` for I-A in A | Record decision/evidence, do not directly alter grant |
| Wrong reviewer | Another unassigned user POSTs decide | `DENY`; no new decision |
| Self-review | Lan attempts to review her own item when policy forbids | `DENY`; no side effects |
| Cross-tenant | Minh changes URL to tenant B item | Cannot see/modify item or B metadata |
| Wrong campaign | Valid `itemId` with wrong `campaignId` | Cannot decide |
| Closed campaign | Reviewer decides when `C-A=CLOSED` | Deny/conflict; no remediation created |
| Concurrent review | Two requests with same `If-Match: "3"` | Only one wins version, other gets conflict |
| Valid REVOKE | Minh chooses to revoke role `analyst` | Creates remediation task, full audit |
| Worker error | IAM connector timeout | Item not `VERIFIED`, retry/escalate per policy |
| Grant vanished before worker runs | Source grant no longer exists | Do not recreate; verify effective access then close properly |
| Grant changed between review/execute | Source grant version differs from snapshot | Do not blindly delete; conflict/re-review |
| Permission via group remains | Removing role leaves group still granting read | Verification detects remaining effective permission |
| ADJUST escalates rights | Replacement grant broader than reviewer's decision scope | Deny or require dedicated provisioning flow |
| Expired permission | Grant already expired before review | Reflect current state; do not keep as active |
| Service principal | Review workload `exporter-A` | Check owner, scope, tenant, credentials |
| Offboarded user | Membership already disabled | Do not rely on review schedule to delay revocation |
| Reviewer loses permission | Minh loses reviewer role mid-campaign | New requests cannot decide |
| Private metadata | Reviewer inspects item outside resource scope | Do not leak secret doc names, owners, or sensitive roles |
| Duplicate queue message | Worker receives remediation event multiple times | Idempotent; no wrong grants or side effects |
| Audit | KEEP/REVOKE/ADJUST/FAILED | Log actor, item, tenant, version, decision, and actual outcome |

### Invariant-Based Testing

A test suite can be built from invariants:

```text
Invariant 1:
  Reviewer lacks permission on item
  => cannot alter the item's decision.

Invariant 2:
  Item.tenantId != request.tenantId
  => do not return details or perform mutations.

Invariant 3:
  decision = REVOKE and remediation not yet verified
  => MUST NOT mark "permission revoked".

Invariant 4:
  sourceGrant.version changed after snapshot
  => do not blindly mutate source based on stale snapshot intent.

Invariant 5:
  effectivePermission is still granted by another source
  => do not claim all access has been revoked.
```

Beyond HTTP status, inspect **decision records, source-system grants, effective access via PDP/PEP, caches/sessions per contract, queues/outbox, and audits**. An API returning `403` after already persisting a decision is still unsafe.

## 17. Measurement and Operations

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Reviewed items / total items | Reviewer decision progress |
| Ratio of `KEEP / REVOKE / ADJUST / ESCALATE` | Permission churn and support demand |
| Overdue items | Risk of missing periodic recertification |
| Remediations `PENDING/FAILED/VERIFIED` | Distinguishes decisions from execution |
| Time from `REVOKE` decision to verification | Access cleanup latency |
| Grants lacking valid owner/reviewer | Governance gap |
| Permissions remaining effective post-remediation | Indicator of inherited access or unrevoked caches/credentials |
| Ratio of privileged rights with expired exceptions | Risk of retaining unjustified access |

Avoid optimizing for "100% review completion" by letting reviewers bulk-approve without understanding the permissions. An effective review program tracks **decision quality and risk reduction**, not just item closure speed.

## 18. Implementation Checklist

- Are reviewing existing grants, evaluating request-time authorization, and approving new grants clearly separated?
- Does the inventory include **tenant, direct grants, roles, groups, ACLs, service principals, delegations**, and permission sources?
- Is there an **assigned vs. effective permissions** model avoiding claiming full revocation from removing just one source?
- Are reviewers scoped to the exact tenant/resource, prevented from self-reviewing privileged access, and properly authorized?
- Do campaigns/items have snapshots/versions, deadlines, clear statuses, and escalation workflows?
- Do KEEP/REVOKE/ADJUST decisions include justifications, evidence, and valid scopes?
- Is `access_review:decide` separated from `permission:revoke` and `policy:publish`?
- Does remediation use source grant IDs, conditional updates, idempotency, retries, and post-change verification?
- Are permissions changing between snapshot and remediation handled, including new role/policy versions?
- Are tokens/caches/sessions and artifacts revoked per security commitments?
- Do item/list/export/audit APIs protect **tenant, object, field, and reviewer assignment**?
- Do audits log decider, grant source, executor, and **actual outcome**?
- Are BOLA, cross-tenant, self-review, race conditions, stale grants, inherited permissions, and remediation failures tested?

## Summary

**Review permission** is the step that inspects and recertifies **existing** access rights in the authorization lifecycle. For a review to be meaningful, the system must know **who holds what permission, on which tenant/resource, from which source, and whether it remains valid in the current context**. Reviewers need dedicated permissions and **separation of duties**; **KEEP/REVOKE/ADJUST** decisions require justification, while revocations must be executed and **effective access verified after changes**. Combining reliable inventories, RBAC/ABAC policies, object/tenant authorization, race-safe transactions, auditing, and testing keeps **least privilege** intact over time without mistaking a "marked reviewed" click for real access control.
