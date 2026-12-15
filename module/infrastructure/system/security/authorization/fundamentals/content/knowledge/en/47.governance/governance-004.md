# Access review: Reviewing and recertifying access permissions

**Access review** (also called *access recertification* in many governance programs) is the process of inspecting the permissions a subject currently holds, determining which remain necessary and valid, and then **retaining, modifying, or revoking** them through accountable decisions and verifiable evidence. Access reviews prevent permission accumulation over time as users change roles, projects end, resources change owners, or service accounts become unused.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, an authorization decision depends on **subject – action – resource – context**. Therefore, reviewing role names alone is insufficient. You must understand **effective access** after evaluating RBAC, ABAC, nested groups, direct object grants, deny policies, session state, tenant relationships, and contextual conditions. Access reviews belong to **Governance**: they establish the process governing who accounts for and corrects permissions; actually permitting or denying requests must still be enforced on the server.

For example, `user-42` used to be an `editor` in `tenant-a` with report export permissions. After moving to customer support, they only need `report:read` for an approved set of reports. If the old `editor` role is not revoked, the account can still modify documents or export data using old permissions. An effective access review must identify that grant, verify justification to retain or revoke it, execute the change, and prove that endpoints subsequently **deny** actions no longer permitted.

## 1. Distinguishing access reviews from related activities

| Activity | Primary question | Outcome |
| --- | --- | --- |
| **Authentication** | Who is sending the request? Are credentials/session valid? | Authenticated principal or authentication rejection |
| **Authorization** | May the principal perform this action on this resource in this tenant/context? | Allow/Deny at request time |
| **Access request/approval** | Should a new permission be granted to the subject? | Approval decision and appropriate grant |
| **Access review/recertification** | Are **existing** permissions still needed, accurate, and acceptable? | Keep/Modify/Revoke, remediation, and evidence |
| **Audit** | Who did what, when, based on what evidence? | Traceable records for inspection |
| **Access monitoring** | Are there signs of anomalous privilege usage or policy violations? | Alerts, investigation, incident, or off-cycle review |

Access reviews do not replace runtime authorization. A reviewer may confirm "this person may read reports," yet the backend must still authenticate the session, check `tenant_id`, action `report:read`, report status, ACLs, and ABAC conditions on every request. Conversely, a correct runtime policy without access reviews may keep permitting permissions that were once valid but are no longer needed.

Access reviews also do not mean "every permission must expire on a fixed schedule." Review frequency, which permissions require review, and expiration mechanisms depend on risk level, internal requirements, and resource sensitivity.

## 2. Governance objectives and principles

An access review campaign should prove:

1. **Right subject:** Who is the principal, are they active, which org/tenant do they belong to, and is there an accountable owner?
2. **Right action:** Does the permission grant `read`, `update`, `approve`, `export`, `delete`, or permission management? Are any actions broader than needed?
3. **Right resource:** What system, database, document, bucket, queue, data row, or environment is in scope?
4. **Right tenant and context:** Is the grant valid only in permitted tenants? Are there MFA, network, time, owner, or resource-state conditions?
5. **Still necessary:** Is there business justification, required duration, manager/data-owner confirmation, and no lower-privilege alternative?
6. **Actually remediated:** Unneeded permissions have been revoked or narrowed and verified at the authoritative source.
7. **Evidenced:** Traceable record of who reviewed, based on which snapshot/version, when the decision occurred, and whether execution was verified.

Overarching principles:

- **Least privilege:** Retain only permissions required for duties; do not keep spare rights "just in case."
- **Default deny:** Unverified permissions do not become Allow by default.
- **Need-to-know and tenant isolation:** Permissions in tenant A do not imply permissions in tenant B.
- **Separation of duties (SoD):** Requesters or holders of sensitive permissions should not self-certify their own access when policy requires independent evaluation.
- **Clear ownership:** Every sensitive permission, machine account, and exception requires an accountable owner.
- **Real effectiveness:** Review decisions must be applied and verified; writing "Revoke" on a tracking sheet does not remove the permission.
- **Appropriate evidence:** Never store credentials, access tokens, secrets, or unnecessary personal data in review records.

## 3. Scope of permissions requiring review

In multi-tenant applications, permissions can originate from multiple sources simultaneously:

| Permission source | Example | Risk if omitted |
| --- | --- | --- |
| Directly assigned roles | `user-42` holds `tenant-admin` in `tenant-a` | Old role remains effective after job change |
| Tenant memberships | `user-42` belongs to `tenant-a` and `tenant-b` | Permissions in departed tenant persist |
| Group/role inheritance | Group `finance-leads` inherits `invoice:approve` | Reviewer fails to see indirect permissions |
| Object ACL/ownership | User individually shared on `report-99` | Undetectable from role lists alone |
| ABAC attributes | `department=finance`, `clearance=restricted`, tags | Stale attributes keep policies Allowing |
| Delegation/JIT | Time-bounded temporary admin rights | Grants fail to expire or renew uncontrolled |
| API/service identities | Service accounts, workload roles, bots, machine tokens | Ownerless and persisting after app shutdown |
| Cloud/IAM | IAM roles, bucket policies, KMS key policies, federation trusts | Resource access outside app scope |
| Emergency/break-glass | High-privilege emergency accounts | Long-lived privileges without independent monitoring |
| External/cross-org sharing | Contractors, partners, external customers | Contract ends while account stays active |

Access reviews relying only on a "Users and Roles" UI screen miss indirect grants. Maintain an inventory or **effective entitlements** report drawn from authoritative grant sources while explicitly documenting uncollected sources.

### 3.1. Grants and effective permissions are not the same

A grant might state:

~~~text
subject=user-42
role=editor
tenant=tenant-a
source=group:project-x-editors
~~~

Yet effective permissions also depend on policy:

~~~text
role(editor) -> {document:read, document:update}
resource.tenant_id == tenant-a
document.status != locked
session.mfa_level >= required_level (if required by policy)
~~~

Reviewers need to know "`user-42` can update which document types, in which tenants, via which grants?"—not merely see the string `editor`.

Conversely, an existing grant might be **blocked by an explicit Deny** or apply only under unmet conditions. It still requires review because a later policy edit could activate the latent permission. Display source grant, derived permissions, conditions, and snapshot-time effectiveness; avoid claiming a permission set covers every possible context.

### 3.2. Example permission source graph

~~~mermaid
flowchart TD
    A["user-42"] --> B["Membership tenant-a"]
    B --> C["Group project-editors"]
    C --> D["Role editor"]
    D --> E["Action document:update"]
    E --> F["Policy: only tenant-a resources<br/>and unlocked documents"]
    A --> G["Direct ACL: report-99:read"]
    A --> H["Temporary grant: report:export<br/>expires on scheduled date"]
    F --> I["Effective access<br/>depends on resource/context"]
    G --> I
    H --> I
~~~

An appropriate reviewer must see `role editor`, direct ACLs, and temporary grants. Revoking only group membership while leaving a direct ACL allows the user to keep reading `report-99`. Deleting only the app ACL while a cloud role issued a long-lived signed URL may allow direct access for the lifetime of that URL.

## 4. Collecting data and generating review snapshots

Each campaign should define a clear **scope and snapshot timestamp**, for example:

~~~yaml
review:
  id: "access-review-2026-q4"
  scope:
    applications: ["document-service", "report-service"]
    tenants: ["tenant-a", "tenant-b"]
    included_access:
      - privileged_roles
      - direct_object_grants
      - tenant_memberships
      - service_accounts
  snapshot_at: "2026-11-28T00:00:00Z"
  policy_version: "policy-v12"
  action_registry_version: "actions-v7"
  owner: "access-governance-team"
  due_date: "2026-12-15"
~~~

This YAML illustrates the concept, not a mandatory schema for any specific tool.

Useful fields per review item:

| Field | Meaning |
| --- | --- |
| `review_item_id` | Stable identifier of the review item |
| `subject_id`, `subject_type` | User, workload, bot, or external principal |
| `subject_status` | Active, disabled, departed, unknown |
| `tenant_id` | Tenant scope; never taken from unverified client data |
| `grant_source` | Role assignment, membership, group, ACL, policy, delegation |
| `action_scope` | Permission like `report:export`, `document:update`, or action group |
| `resource_scope` | Resource, data label, project, environment |
| `constraints` | ABAC conditions, expiration, MFA, owner/approval |
| `policy_version` / `snapshot_at` | Basis for interpreting permissions at review time |
| `last_used_at` (if available) | Supporting signal; understand audit source coverage |
| `reviewer` / `business_justification` | Accountable reviewer and business reason |
| `decision` / `remediation_status` | Keep, Modify, Revoke, Investigate and execution state |

**"Last used" metrics are not sufficient proof to retain permissions.** Recently used permissions may still be unauthorized for current duties; rarely used permissions may be necessary for incident response. Audit logs may also miss APIs, batch jobs, or data-plane paths. Use activity history only as a supplementary signal alongside business need and risk.

### 4.1. Freshness and concurrent changes

A snapshot captures permissions at a single point in time. While reviewers respond, users may receive new roles, switch tenants, or lose membership. Specify:

- Which grant version does the item reflect at review time?
- If a grant was deleted before the reviewer acts, how is status synced?
- If a new grant appears post-snapshot, is it reviewed off-cycle or in the next campaign?
- When Revoke is chosen, does the system check the exact grant ID/version to avoid deleting a newly issued grant?
- When a critical invalid permission is found, should it be revoked immediately rather than waiting for the campaign to close?

For sensitive permissions, reviewers must not rely on stale extracts without reconciling against the authoritative source prior to execution.

## 5. Who must review permissions?

A campaign has value only if certifiers **understand both the subject and the resource**. Common roles:

| Role | Responsibility |
| --- | --- |
| **Access governance owner** | Define scope, criteria, frequency, deadlines, escalation, and evidence |
| **Line manager** | Confirm the user still performs the corresponding job duties |
| **Resource/data owner** | Confirm the user still needs operations on specific data/resources |
| **Delegated tenant owner/admin** | Confirm memberships and scope within their own tenant |
| **Security/IAM reviewer** | Inspect privileged rights, SoD, cross-account trusts, and exceptions |
| **System owner** | Ensure permission sources, enforcement, and revocation mechanisms work properly |
| **Remediation operator/automation** | Remove or modify grants at the source, record results, and verify |

Not every campaign requires every role for each item. Manager reviews may handle routine permissions while data-owner + security reviews handle exports or sensitive admin rights. Crucially, approval authority must be **explicitly delegated by tenant and resource**, with backups for absent reviewers and safeguards against self-certification.

If reviewers lack clarity on what actions a role includes, the UI should provide **permission expansion** and concrete behavior examples. Asking "Keep role `analyst`?" without explaining it permits `report:export` easily causes erroneous approvals.

## 6. Lifecycle of an access review campaign

~~~mermaid
flowchart TD
    A["Plan: scope, risk,<br/>owners, deadline"] --> B["Inventory + snapshot<br/>grants and effective access"]
    B --> C["Assign reviewers<br/>and explain permissions"]
    C --> D{"Reviewer decision"}
    D -->|Keep| E["Record rationale, owner,<br/>next review date"]
    D -->|Modify / Revoke| F["Create remediation with owner/SLA"]
    D -->|Investigate| G["Clarify source and purpose"]
    G --> D
    F --> H["Execute at permission source"]
    H --> I{"Verify effective access<br/>actually changed?"}
    I -->|No| J["Escalate / handle error"]
    J --> H
    I -->|Yes| K["Save evidence and complete item"]
    E --> K
    K --> L["Reconcile full campaign<br/>and report residual risk"]
~~~

### Step 1: Define scope, cadence, and risk priorities

Start with permissions whose misuse has high impact: tenant admin, sensitive data export, role modification, production grants, break-glass, external principals, and ownerless service identities.

Review schedules may be periodic and event-driven. For example, an organization may review admin access more frequently than standard read access, though **no universal frequency fits every system**. Cadences and SLAs must be set based on data classification, consequences of improper access, and applicable policy requirements.

### Step 2: Inventory and normalize permissions

Extract grants from authoritative sources: role assignments, memberships, group hierarchies, ACLs, policies, cloud IAM, API key/service account lists, and exceptions. Normalize principal ID, tenant, action/resource scope, owner, expiration, and source.

Deduplicate records **in the UI** while retaining provenance: someone may hold `document:read` through two distinct roles. Removing only one role can leave the permission active via the second path.

### Step 3: Provide information for reviewer decisions

Each item needs a specific question: "Does this user still need `report:export` on tenant A financial reports for their current role?" Display grant justification, owner, sensitivity, and last usage (when available and limitations are understood).

Reviewers should select structured decisions: **Keep, Modify, Revoke, Investigate**. For sensitive permissions, Keep requires rationale and expiration; Modify must specify new rights/scope. Never treat "no response" as evidence that a permission remains valid.

### Step 4: Execute remediation

Review decisions must trigger real updates at the permission source: removing memberships, narrowing roles/actions, deleting ACLs, updating ABAC attributes, invalidating tokens, rotating credentials, or deleting trusts where appropriate. Define execution permissions so reviewers do not arbitrarily edit production data directly.

For broad-impact changes or emergency permissions, assess dependencies and coordinate carefully; however, permissions found to create unauthorized access risk must be revoked per security playbook rather than waiting until campaign close.

### Step 5: Verify permissions actually changed

Do not rely solely on a ticket marked "Done." Re-read the permission source or run authorization tests in an appropriate environment/scope to verify:

- The target grant is genuinely gone or narrowed.
- No other grant unintentionally confers the same permission.
- Runtime PDP/PEP, membership caches, and policy bundles reflect the change.
- Active sessions, credentials, signed URLs, or time-bounded tokens obey the defined revocation policy.
- Other legitimate permissions still work; an entire tenant was not accidentally denied.

### Step 6: Close campaign and handle backlog

A campaign should be considered complete only when items have been decided, required actions verified, or unresolved exceptions explicitly disclosed with owners and deadlines. Overdue items, unclear owners, and failed remediations require escalation.

## 7. Practical review matrix for a multi-tenant system

Suppose a document management platform has three tenants and permissions `document:read`, `document:update`, `document:delete`, `report:export`, and `membership:assign-role`. Records below are hypothetical data:

| Principal / scope | Current access | Signal | Suggested decision | Verification action |
| --- | --- | --- | --- | --- |
| `user-42` / `tenant-a` | `editor`: read/update | Transferred from editing to support | Modify | Remove editor role, grant viewer if approved; test update Denies |
| `user-42` / `tenant-b` | ACL read `report-99` | Project ended | Revoke | Remove ACL for exact report/tenant; test read Denies if no other grant |
| `user-68` / `tenant-a` | `report:export` | Analytics duty ongoing, sensitive data | Conditional Keep | Data owner confirms scope and next review date |
| `svc-export` / production | Reads multiple buckets, ownerless machine account | Unclear if workload still runs | Investigate, high priority | Identify owner, dependencies, narrow IAM, or controlled disable |
| `emergency-admin` / production | Emergency admin rights | Usage occurred without ticket | Investigate and assess incident | Review activity, session limits, credentials, approver |
| `external-reviewer` / `tenant-c` | `document:read` | Contract expired | Revoke | Disable membership, check access tokens/sessions and sharing history |

These are **suggested actions**, not substitutes for an accountable owner's decision. When context is lacking, choose Investigate with clear deadlines and escalation; never self-grant new permissions.

A review item must carry enough granularity. "Keep `user-42`'s editor permission" does not state which tenant, which resources, or what role inheritance, ACLs, or ABAC conditions apply. In systems with millions of records, grants with uniform semantics may be grouped for review, provided grouping criteria and object-level outlier detection are defined.

## 8. Reviewing permissions across RBAC, ABAC, and object levels

### 8.1. RBAC and role hierarchy

Roles commonly map to multiple actions:

~~~text
viewer  -> document:read, document:list
editor  -> viewer + document:create, document:update
manager -> editor + document:approve, report:export
admin   -> manager + membership:assign-role, policy:update
~~~

If someone holds `manager`, the reviewer must see inherited permissions, not just the role name. When `editor` gains a new action, **everyone already holding `editor` may receive the new permission** without a new grant. Thus, role-definition/action-group changes are impact-assessment events that can trigger reviews.

A reviewer might approve `document:update` but reject `report:export`. In that case, split roles or issue narrower grants; keeping a broad `manager` role merely because the system is hard to customize is a risk decision that must be recorded and architecturally improved.

### 8.2. ABAC and attribute sources

ABAC may depend on `department`, `clearance`, `resource.classification`, `owner_id`, `time_window`, or `mfa_level`.

During access reviews, ask who owns and updates these attributes. If a user changes departments yet `department=finance` remains, they may still match policies granting access to financial reports even without a dedicated role. Grant reviews that ignore source attributes will miss this.

Some conditions such as working hours, device risk, or MFA vary per request; never declare a principal "always has access" merely because a review-time policy has one Allow branch. Document the **conditions required for access to take effect**.

### 8.3. Object-level and tenant-scoped permissions

With the same `editor` role, a user may edit `document-7` yet be barred from `document-8` due to different owners, ACLs, or lock states. Reviews must surface direct object grants and role scope so exceptional grants are not overlooked.

Being an admin of `tenant-a` does **not** make someone an admin of `tenant-b`. Tenant-scoped permissions must be reviewed per tenant; a reviewer from tenant A cannot certify permissions in tenant B without delegation.

## 9. Joiner – Mover – Leaver and event-driven reviews

Periodic access reviews must not be the sole mechanism handling improper access. The identity lifecycle must connect to key events:

| Event | Required check or operation |
| --- | --- |
| **Joiner** (new staff/account) | Grant minimum role-based permissions, owner, tenant, duration; keep approval evidence |
| **Mover** (team/role change) | Review all old and new rights; do not merely stack roles |
| **Leaver** (departure/contract end) | Disable identity and revoke sessions/credentials, delegations, ACLs, and shared access within SLA |
| **Tenant/project change** | Inspect memberships and resource access in both old and new tenants |
| **Policy/role definition change** | Identify principals indirectly expanded via roles/action groups |
| **Resource owner or classification change** | Inspect related ACLs, ABAC, and export/share permissions |
| **Anomalous behavior detected** | Trigger review or incident response based on severity |
| **JIT permission expires** | Auto-revoke; verify enforcement rather than assuming UI expiration suffices |
| **Service decommissioned** | Revoke roles, access keys, secrets, trusts, and resource access |

Permissions created mid-campaign may need supplemental event-driven review. If an organization discovers a departed employee's account is still active, act immediately per playbook rather than waiting for the quarterly review.

## 10. Separation of duties and conflicting permissions

Individual permissions may be reasonable alone yet **create risk when combined**. This is the problem of *toxic permission combinations*.

| Permission combination | Risk | Mitigation |
| --- | --- | --- |
| `invoice:create` + `invoice:approve` on same transaction | Self-create and self-approve invoices | Separate actors, enforce `creator != approver` |
| `policy:update` + `audit:delete` | Alter permissions and hide traces | Separate duties, immutable audit storage |
| `membership:assign-role` + ability to self-grant admin | Privilege self-escalation | Prohibit self-assignment, independent approval |
| `report:export` + broad public sharing | Leak sensitive data | Separate export and sharing policies, data owner review |
| Production deploy + unreviewed IAM guardrail edits | Open infra access via pipeline | Protected environments, independent review, scoped deploy identity |

SoD must be evaluated against **effective permissions and real context**, not merely two action strings existing. For example, someone creating invoices in tenant A and approving invoices in tenant B does not necessarily violate a rule prohibiting self-approval on *the same transaction*, provided policies enforce tenant and transaction boundaries accurately.

A break-glass permission may receive an SoD exception for emergencies; the exception requires an owner, usage conditions, expiration, monitoring, and post-use review. Never turn an exception into unchecked long-term privileges.

## 11. Systems supporting reviews: Automation and verification

Automation is valuable for collecting grants, routing reviewers, sending reminders, creating tickets, and executing revocations. However, sensitive steps need appropriate controls:

1. **Import from authoritative sources:** Never treat unverified claims or manually submitted CSVs as sole truth.
2. **Attach provenance and versions:** Know which table/role/group/policy each right stems from.
3. **Route reviewers:** Follow tenant, data, or system owners, handling departed owners cleanly.
4. **Never auto-Keep when overdue:** Escalate overdue items; high-risk rights may require temporary restriction per defined policy.
5. **Separate decision from execution:** Reviewers select Keep/Modify/Revoke; a narrowly scoped service performs mutations.
6. **Apply idempotently and check versions:** Revoke the exact reviewed grant without accidentally deleting a newly issued post-snapshot grant.
7. **Read back after changes:** Re-verify effective permissions at the source/runtime decision, especially where caches or group inheritance exist.
8. **Log evidence:** Include decision ID, reviewer, timestamp, rationale, and ticket/remediation ID.

Example decision record:

~~~json
{
  "review_id": "access-review-2026-q4",
  "item_id": "item-204",
  "subject_id": "user-42",
  "tenant_id": "tenant-a",
  "grant_id": "membership-role-318",
  "grant_version": 7,
  "current_role": "editor",
  "decision": "modify",
  "target_role": "viewer",
  "reason": "Transferred to support team; no longer needs update duties",
  "reviewer_id": "tenant-a-data-owner",
  "decided_at": "2026-11-28T10:30:00Z",
  "remediation_status": "pending"
}
~~~

Data is illustrative; a review record **does not alter permissions by itself** until remediation executes.

### 11.1. Pseudocode for executing a safe Revoke decision

~~~ts
type ReviewDecision = {
  itemId: string;
  tenantId: string;
  grantId: string;
  expectedGrantVersion: number;
  action: "revoke";
};

async function applyRevocation(decision: ReviewDecision) {
  // Verify: decision approved by authorized reviewer,
  // matching tenant and exact grant snapshot.
  await reviewWorkflow.assertApproved(decision.itemId);

  // Repository acts inside a transaction scoped by
  // grant ID + tenant ID + version to avoid deleting a newer grant.
  const removed = await grants.deleteIfVersionMatches({
    id: decision.grantId,
    tenantId: decision.tenantId,
    expectedVersion: decision.expectedGrantVersion,
  });

  if (!removed) {
    await reviewWorkflow.markNeedsReconciliation(decision.itemId);
    return; // Do not mark complete when underlying data changed.
  }

  // Invalidation/distribution per system contract.
  await authorizationCache.invalidateGrant(decision.grantId);

  // Post-change verification: check effective access at source
  // and how PDP/PEP decide; other grants may still confer access.
  const evidence = await authorizationVerifier.verify(decision);
  if (!evidence.passed) {
    await reviewWorkflow.markRemediationIncomplete(
      decision.itemId,
      evidence
    );
    return;
  }

  await reviewWorkflow.markVerified(decision.itemId, evidence);
}
~~~

These interfaces are illustrative pseudocode without a system-specific transaction mechanism. In production, deleting a grant, emitting outbox/invalidation events, and recording audit may require a single transaction or consistent recovery. If cache invalidation fails when policy demands immediate revocation, never report success. When permissions derive from multiple paths, the verifier must confirm **the target permission is truly inactive**, rather than merely checking "grant ID is gone," or transition the item for further handling.

## 12. Audit evidence and protecting review data

An evidence package may contain:

- **Scope and baseline:** Campaign ID, snapshot time, systems/tenants, grant sources, policy/action registry versions.
- **Permission sources and explanations:** Principal, role/ACL/group, effective permissions, resource scope, conditions.
- **Decisions:** Authorized reviewer, timestamp, Keep/Modify/Revoke, rationale, expiration/exceptions.
- **Remediation:** Grant ID, action taken, operator/automation, ticket, timestamp.
- **Verification:** Post-change grant state, test outcomes, cache/policy propagation, and verifier.
- **Backlog and exceptions:** Overdue/unresolved items, owners, risk levels, due dates, and remediation plans.
- **Summary report:** Total items, decisions, completion rates, and priority findings.

Store evidence with access control, appropriate retention, and tamper protection. Avoid exporting sensitive permission lists to publicly shared spreadsheets. Never log passwords, private keys, access tokens, signed URLs, or secrets in evidence; log reference IDs and safe metadata.

**Access reviews contain personal data** (staff, accounts, access history). Collect only fields needed for decisions, restrict viewer access, prevent cross-tenant sharing, and enforce deletion/retention per organizational policy.

## 13. Measuring program effectiveness

Never report only "100% of reviewers clicked Approve." These metrics reflect quality better:

| Metric | Meaning | Limitation |
| --- | --- | --- |
| **Review coverage** | Share of in-scope risky grants/principals included in campaigns | Bad scope inflates coverage while missing systems |
| **Decision completion rate** | Share of items with valid decisions from authorized reviewers | Does not prove remediation ran |
| **Remediation completion rate** | Share of Modify/Revoke items executed and verified | Closed ticket does not guarantee effective access vanished |
| **Time to revoke** | Time from revoke decision/trigger until access actually ceases | Must account for caches/tokens and residual paths |
| **Overdue critical access** | High-privilege items overdue for handling | More critical than low-privilege overdue counts |
| **Orphan account rate** | Ownerless service/user accounts, or departed staff | Depends on inventory quality |
| **Privilege reduction** | Number of grants/admin privileges narrowed or revoked | Revoking more is not always inherently better |
| **Reviewer quality** | Rate of justified, owner-accurate, verified decisions | Requires sampling; detects bulk rubber-stamping |
| **SoD conflicts** | Open permission conflicts and backlog age | Must account for transaction and tenant context |

Example metric summary:

~~~text
Review scope: 1,000 grants to review
Reviewer decisions completed: 920  -> completion 92%
Modify/Revoke decisions: 140
Executed and verified: 105         -> remediation completion 75%
Unverified Modify/Revoke: 35       -> remediation outstanding 25%
~~~

Reporting "920 grants reviewed" without highlighting **35 unexecuted revocations** misrepresents residual risk. Break metrics down by tenant, system, principal type, sensitivity, and overdue age to prioritize remediation.

## 14. Common pitfalls

| Pitfall | Why it is dangerous | Improvement |
| --- | --- | --- |
| Reviewing role names only, omitting ACLs/groups/service identities | Misses effective access | Collect all grant sources and explain permissions |
| One manager approves every permission across all tenants | Reviewer lacks resource understanding or authority | Route to proper data/tenant/system owners |
| Auto-Keep when reviewers stay silent | Unclear permissions persist indefinitely | Escalations, deadlines, and owner-backed exceptions |
| Relying solely on `last_used_at` | Audit may be incomplete or recent access invalid | Combine business need, risk level, and evidence |
| Marking Revoke without executing changes | Permissions remain active | Remediation workflow + readback |
| Deleting one grant without checking inheritance | Access persists through another source | Check effective permissions post-change |
| Reviewing human users only | Misses bots/service accounts and cloud IAM | Review both human and non-human principals |
| Ignoring role definitions/ABAC attributes | Access expands when policies/tags change | Trigger reviews on policy/attribute changes |
| Ignoring sessions/caches/tokens | Deleted grant still yields Allow | Define revocation semantics and propagation checks |
| Uncontrolled evidence spreadsheets | Exposes permission graphs and personal data | Access-controlled, retention-governed stores |
| Reviewer self-certifies own admin access | SoD fails | Independent review when policy requires |
| Marking campaign complete despite severe failures | Residual risk is hidden | Report residual risk, owners, deadlines, and escalation |

## 15. Case exercise: Reviewer certifies the wrong permissions

A multi-tenant platform has the following data:

~~~text
user-42:
  membership tenant-a:
    group: finance-editors
    role: editor
  membership tenant-b:
    role: viewer
  direct_grants:
    - tenant: tenant-b
      resource: report-99
      action: report:export
  attributes:
    department: finance

role editor:
  actions: [document:read, document:update]

policy report export:
  allow if
    principal.department == finance
    and active_membership(principal, report.tenant)
    and direct_grant(report:export, report)
~~~

`user-42` just transferred to customer support. Their manager runs the review, sees only the `editor` role in tenant A, and selects Revoke for that role. The decision is marked "Done." In reality, `department` remains `finance`, the `report:export` ACL in tenant B still exists, and an old session has not been handled per revocation policy.

**Questions:**

1. Is revoking the `editor` role in tenant A enough to remove all inappropriate permissions?
2. Why must `department`, the direct grant, and tenant B membership be inspected?
3. Who should certify the `report:export` permission in tenant B?
4. What constitutes evidence that remediation truly completed?
5. When a user holds multiple grants leading to the same action, what must be checked?

### Suggested answers

1. No. Tenant B's report export permission comes from a direct ACL and an ABAC condition; tenant A's `editor` role does not govern that permission.
2. `department=finance` continues to satisfy ABAC; tenant B membership and the direct grant create another Allow path. Attributes must be updated from a trusted HR source and unneeded ACLs revoked.
3. The resource/data owner or delegated tenant owner of **tenant B**, alongside an appropriate reviewer for sensitive data. The manager can confirm job duties but cannot unilaterally decide data rights in another tenant without authority.
4. The exact grant ID/tenant is revoked, related attributes are updated, runtime policy evaluation denies no-longer-permitted actions, caches/sessions obey revocation rules, and audit evidence exists.
5. Inspect **every grant path**: groups, inherited roles, ACLs, delegations, ABAC policies, and active credentials/capabilities. Never conclude Deny merely because one grant row was deleted.

## 16. Pre-closure access review checklist

- [ ] Does the inventory cover human, external, service/bot, and break-glass accounts?
- [ ] Does every principal have a clear owner, status, tenant, and provenance?
- [ ] Have role hierarchies, groups, ACLs, ABAC, object scopes, IAM, and inherited grants been accounted for?
- [ ] Do reviewers understand effective permissions, hold resource/tenant authority, and avoid SoD-violating self-certification?
- [ ] Does each Keep/Modify/Revoke have appropriate rationale, scope, and duration?
- [ ] Are high privileges, cross-tenant access, external access, and ownerless accounts prioritized?
- [ ] Have Modify/Revoke items been executed at the source, not merely closed as tickets?
- [ ] Does readback confirm effective permissions, cache/revocation state, and alternate access paths?
- [ ] Do missing-data decisions, overdue items, and failed remediations have owners/SLAs/escalation?
- [ ] Does audit evidence capture snapshots, policy versions, reviewers, decisions, and verification without storing secrets?
- [ ] Are new permissions created mid-campaign or via JML events governed?
- [ ] Does reporting include remediation completion rates and residual risk in addition to decision completion?

**Practical conclusion:** Access reviews are valuable when they connect **existing permissions → accountable evaluator → justified decision → source mutation → server-side effectiveness check → audit evidence**. Reviews must uphold **subject – action – resource – tenant – context** boundaries; only when unnecessary permissions are genuinely revoked does the governance program reduce unauthorized access risk.
