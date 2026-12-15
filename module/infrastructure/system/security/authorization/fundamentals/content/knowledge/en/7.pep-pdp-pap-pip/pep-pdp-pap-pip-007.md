# PAP Managing Policies in Authorization Architecture

## 1. What Is PAP?

**Policy Administration Point (PAP)** is the component or capability that **manages the authorization policy lifecycle**: authoring, validating, reviewing, approving, versioning, publishing, and revoking or rolling back policy versions. PAP ensures the rules governing access decisions are administered in a controlled manner.

In a SaaS document management system, a rule might state:

> Users with the `editor` role may edit document contents in `draft` state when the document belongs to the active tenant; users with the `viewer` role may only view documents permitted by policy.

When the business wants to add view permissions for the `reviewer` role, the questions for **PAP** are: *Who may edit rules? Who reviews risks? Which version is approved, published, and currently effective? How do we revert to an older version if an error is found?* The question for **PDP** when a user accesses data is: *Should this specific request receive `PERMIT` or `DENY`?*

Within the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, PAP connects building policies around **subject – action – resource – context** with RBAC, ABAC, object permissions, tenant boundaries, server-side enforcement, auditing, and testing access vulnerabilities.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain PAP's role relative to **PEP**, **PDP**, and **PIP**.
2. Describe the steps bringing a policy from draft to active version, including testing, approval, and release.
3. Design a policy storage model with ID, applicability scope, version, status, change history, and accountable owners.
4. Protect policy administration features from self-privilege escalation, unauthorized publication, and unaudited edits.
5. Design deployment, monitoring, rollback, and policy testing mechanisms in multi-tenant environments.

## 2. Where Does PAP Fit Among PEP, PDP, and PIP?

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| **PAP – Policy Administration Point** | Create, review, approve, version, and deliver approved policies to evaluation environments | Policy repository, admin console, review workflow, and release pipeline |
| **PDP – Policy Decision Point** | Evaluate requests against active policies and relevant facts, returning a decision | Authorization service or policy evaluator |
| **PEP – Policy Enforcement Point** | Block/allow operations at access points per final decision | API middleware, service method, file gateway |
| **PIP – Policy Information Point** | Supply trustworthy attributes about subject, resource, and context | IAM, membership store, document database, MFA status source |

```mermaid
flowchart LR
    Owner["Author / Approver"] --> PAP["PAP: manage policies"]
    PAP --> Repo["Published version store"]
    Repo --> PDP["PDP: evaluate policy"]
    PIP["PIP: role, membership, resource, context"] --> PDP
    Client["Client"] --> PEP["Server-side PEP"]
    PEP -->|Authorization check request| PDP
    PDP -->|PERMIT / DENY / evaluation error| PEP
    PEP -->|Only when permitted| Resource["Resource / business operation"]
```

The diagram depicts **two separate flows**:

- **Administration flow:** authorized individuals edit and approve policies via PAP, then the system distributes releases to where PDPs consume them.
- **Access flow:** PEP intercepts requests, PDP evaluates against effective policies and PIP facts, and PEP enforces the decision on the server.

PAP **does not need to participate directly in every request**. A system may distribute policies as configuration bundles to local PDPs, or have PDPs read from a central store. This is an architectural choice; administration and evaluation duties must still remain distinct.

**Important distinction:** PAP manages *rules* stating who may do what; IAM or membership databases typically manage *who actually holds which roles/permissions*. An admin UI may permit changing both, yet the two kinds of changes must be controlled and logged separately. Assigning role `admin` to An is an entitlement change; changing the rule "admins may export confidential reports when MFA is valid" is a policy change.

## 3. What Does PAP Manage?

A policy may be stored as source code, YAML/JSON, configuration tables, or engine-specific expressions. Depending on tooling, PAP must manage several attributes:

| Management Field | Meaning | Example |
| --- | --- | --- |
| **Policy ID** | Stable identifier for a policy | `document-access` |
| **Version** | Distinguishes policy revisions | `v3`, `v4` |
| **Scope** | Restricts where it applies | `documents` service, tenant `T1`, global |
| **Actions / resources** | Classifies covered operations and objects | `document:read`, `document:update` |
| **Rules / effects** | Conditions leading to `PERMIT` or `DENY` | Editor edits drafts in same tenant |
| **Default / combining** | Behavior when no rule permits or rules conflict | Default deny; `deny-overrides` |
| **Schema / dependencies** | Mandatory attributes and data sources | `membership.active`, `document.tenantId` |
| **Owner / approvers** | Accountable team and reviewers | Security team, business owning team |
| **Lifecycle status** | Governance state | `draft`, `approved`, `published`, `retired` |
| **Audit metadata** | Who changed, when, why, linked change request | Author, reviewer, change ticket, timestamp |
| **Integrity / digest** | Confirms exact content approved/published | Hash of immutable policy revision |

Each system may use different field names and states. **The names and structures above are illustrative designs**, not a mandatory schema for XACML or any specific policy engine.

### Illustrative Policy Example

Suppose a tenant uses a document management app. Policy `document-access` states:

```yaml
# Illustrative schema; not a directly runnable config for a specific engine.
policyId: document-access
version: 4
scope: documents-service
status: draft
defaultEffect: DENY
combiningAlgorithm: deny-overrides

rules:
  - id: deny-cross-tenant
    effect: DENY
    when: resource.tenantId != context.activeTenantId
  - id: deny-inactive-membership
    effect: DENY
    when: subject.membership.active != true
  - id: allow-reviewer-read
    effect: PERMIT
    action: document:read
    when: >-
      subject.membership.tenantId == context.activeTenantId
      and subject.membership.role == reviewer
      and resource.status != deleted
      and resource.classification == internal
```

Here PAP can store and present draft `v4` for review; only **approved and published active versions** may be used by PDP. The `status: draft` field highlights that saving a draft **does not automatically grant permissions**.

Tenant guardrails must be built robustly: if tenant cannot be verified or mandatory attributes are missing, the system must never infer `resource.tenantId != context.activeTenantId` is false to grant access. Evaluators can return `INDETERMINATE` when data is missing; PEP still **does not execute without a valid `PERMIT` decision**.

## 4. Policy Lifecycle Managed by PAP

Policy management is a continuous feedback lifecycle, not ending at a "Save" button.

```mermaid
flowchart TD
    A["Business / security change request"] --> B["Author policy draft"]
    B --> C["Validate schema, syntax, scope"]
    C --> D["Test decisions and differential analysis"]
    D --> E{"Review and approve?"}
    E -->|No| B
    E -->|Yes| F["Package immutable version"]
    F --> G["Publish via controlled workflow"]
    G --> H["PDP loads/syncs version"]
    H --> I["Monitor decisions and errors"]
    I --> J{"Severe issue detected?"}
    J -->|Yes| K["Roll back to approved version"]
    J -->|No| L["Maintain; update when new needs arise"]
    K --> I
    L --> A
```

### Step 1. Intake and Requirement Specification

Inputs should be **testable business rules**, e.g.: "Reviewers may read `internal` documents of their tenant, cannot export, and cannot view `restricted` documents." Explicitly specify subject, action, resource, context, tenant boundaries, and default behavior.

Vague requests like "give reviewers more permissions" must be clarified before implementation; implementing them literally risks unintended privilege expansion.

### Step 2. Drafting and Structural Validation

PAP accepts drafts, verifies the author has permission to edit policies in the **exact scope**, and checks schema, syntax, existing actions, resource types, condition expressions, and attributes PIP can supply. Distinguish **policy errors** from **legitimately denied requests**.

Prevent an admin of tenant `T1` from creating rules targeting `T2` or editing global guardrails if they are only authorized to configure `T1`.

### Step 3. Testing and Impact Assessment

Before approval, PAP or its accompanying pipeline must run decision tests covering `PERMIT`, `DENY`, `NOT_APPLICABLE`, and data errors yielding `INDETERMINATE` if supported by the engine. When upgrading `v3` to `v4`, compare requests whose outcomes changed, especially **`DENY → PERMIT`** because that represents newly opened access.

Testing only a few happy-path examples is insufficient. Test BOLA/IDOR, other tenants, unowned objects, missing attributes, revoked roles, and non-UI download/export paths.

### Step 4. Review and Approval

For sensitive policies, separate **author**, **tester/reviewer**, and **release approver**. Apply *separation of duties* and require approval from people who understand security/business impacts. Grant approval rights only within necessary scopes.

A change expanding read access to personal data may require stricter approval than editing descriptions or notifications. Organizations define these tiers by risk rather than requiring identical approval counts for every edit.

### Step 5. Release and Distribution

PAP builds an **immutable artifact** tied to the approved version/hash, then publishes it to authorized environments. **Approved**, **published**, and **active on each PDP** can be distinct states.

For instance, `v4` may be published while a PDP in another region still runs `v3` due to sync lag. PAP and distribution tooling must track **which PDP runs which version**, enforce sync SLAs, and manage inconsistencies per risk level.

### Step 6. Observation and Incident Response

After release, track `PERMIT`/`DENY` volumes, policy errors, `INDETERMINATE` counts, PDP latency, blocked cross-tenant attempts, and anomalies. If bugs appear, **halt rollout**, revert to a prior approved version, or fix and release a new version.

Rollbacks must follow explicit procedures and permissions; never hot-edit a live file without leaving an audit trail. If the previous version also holds a flaw, select a safe fallback or disable the sensitive operation.

## 5. Distinguishing Draft, Approved, Published, and Effective

| Status | Operational Meaning | Should PDP Use It Yet? |
| --- | --- | --- |
| **Draft** | Being authored and editable | **No** |
| **Validated** | Passes defined schema/test checks | **Not yet**; still awaits approval |
| **Approved** | Content accepted by authorized reviewer | Only after actual release via deployment process |
| **Published** | Artifact pushed to store/distribution channel | Might not be loaded by all PDPs yet |
| **Effective / Active** | Actively used by PDPs in a specific environment/scope | **Yes**, when version and scope match |
| **Retired** | No longer selected for new deployments | Not used for new decisions once version transition completes |

These labels are design suggestions. A system may include `scheduled`, `paused`, `rolled-back`, or manage state in a deployment platform rather than inside the policy artifact itself. What matters is **never confusing administrative state with runtime execution state**.

Approved versions should be **immutable**: if contents change after review, create a new revision and require re-approval. This ensures evaluation logs and approval records match exact policy content.

## 6. Deployment Models for PAP

| Model | How It Works | What Must Be Controlled |
| --- | --- | --- |
| **Policy as Code / Git** | Policies stored in a repo, edited via pull requests, reviewed, tested, and deployed by pipelines | Merge/publish rights, CI checks, versioning, rollback, and deployment secrets |
| **UI-managed PAP** | Admins edit rules in a UI; system tracks revisions and publishes | Admin RBAC, complete auditing, preventing direct edits bypassing approval |
| **Policy management API** | Internal tools/services call APIs to create/approve/publish | Strong authentication, scoped permissions, concurrency guards, idempotency, and auditing |
| **Hybrid** | Core policies via Git; tenant policies configured via UI/API within strict limits | Inheritance and precedence rules; prevent tenants from overriding shared security guardrails |

No single choice fits every product. What matters is that every policy-modification path enforces the **same authorization, review, validation, and audit standards**, including emergency helper scripts.

### Global Policies vs. Tenant-Scoped Policies

A multi-tenant app may let tenant admins write narrow rules, e.g., "Within `T1`, group `auditor` may read summary reports." However:

1. Global guardrails such as **no cross-tenant access** must be protected at a higher-authority scope.
2. PAP must verify the admin only edits policies for **tenants they actually administer**.
3. Precedence between global and tenant policies must be explicit; a tenant `PERMIT` must never silently override a mandatory global `DENY`.
4. Tenant policies must not reference arbitrary attributes lacking trustworthy PIP sources.
5. Sensitive actions like policy administration, sharing changes, ownership transfers, or confidential exports may need tighter restrictions and strong authentication.

If tenants can write custom policy expressions, guard against expressions leaking data, exhausting compute, or calling out-of-scope sources. An *allowlist* of templates or a constrained policy language is often easier to govern safely.

## 7. Securing PAP Itself: Who May Change Permissions?

**PAP is a high-value attack surface:** if an attacker can edit policies, they can grant themselves access without exploiting individual endpoints. Policy management functions must therefore carry their own **authorization policy** enforced on the server.

| Risk | Consequence | Required Controls |
| --- | --- | --- |
| Regular user edits policy | Self-grants access or disables checks | Block admin APIs on server, dedicated roles/permissions, default deny |
| Tenant A admin edits Tenant B policy | Cross-tenant access or grant injection | Verify scope from trusted membership and target policy ID |
| Author self-approves sensitive change | Missing independent oversight | Separation of duties, risk-tiered approvals |
| Policy modified after approval | Unreviewed content deployed | Immutable artifacts, hash/signature, or equivalent integrity verification |
| Publish API skips testing | Broken rules or unintended privilege widening | Gates enforcing schema, tests, diff, and approval |
| Revoked staff retains old admin rights | Continued policy tampering | Check current entitlements, short sessions/revocation, appropriate MFA |
| Leaked publish token or signing key | Attacker publishes forged policies | Secret management, service scoping, rotation, and access logging |
| Uncontrolled rollback action | Reverts to a vulnerable version | Roll back only to verified artifacts; audit decisions |

Depending on sensitivity, PAP paths may require **MFA, multi-party approval, isolated environments, artifact signing, change rate limits**, and anomaly monitoring. Controls should reflect the threat model rather than relying solely on hiding edit buttons.

## 8. Example: Updating Reviewer Role from v3 to v4

Suppose `document-access/v3` allows `viewer` to read `internal` documents and `editor` to edit drafts. New requirement: allow role `reviewer` to read `internal` documents in their own tenant; forbid editing, exporting confidential files, or accessing other tenants' documents.

### Step 1. Create an Explicit Change Request

```text
Change ID: AUTHZ-142
Policy: document-access
From: v3
To: v4
Scope: documents-service

Change:
  PERMIT document:read when:
    membership.active == true
    AND membership.role == reviewer
    AND membership.tenantId == activeTenantId
    AND resource.tenantId == activeTenantId
    AND resource.classification == internal
    AND resource.status != deleted

Unchanged:
  DENY cross-tenant access;
  DENY when membership is inactive;
  DENY update/export for reviewer absent an explicit rule.
```

### Step 2. Compare Before/After Behavior

| Sample Request | v3 | v4 | What to Verify |
| --- | --- | --- | --- |
| Reviewer in T1 reads T1 `internal` doc | `DENY` | `PERMIT` | Intended access opened |
| Reviewer in T1 reads T1 `restricted` doc | `DENY` | `DENY` | Confidential data not opened |
| Reviewer in T1 reads T2 doc | `DENY` | `DENY` | Tenant guardrail intact |
| Reviewer in T1 edits T1 draft doc | `DENY` | `DENY` | New rule covers read only |
| Reviewer with inactive membership | `DENY` | `DENY` | Revocation remains effective |
| Editor in T1 edits valid draft doc | `PERMIT` | `PERMIT` | No regression to existing rights |

When inspecting **`DENY` to `PERMIT` transitions**, reviewers must confirm each transition is genuinely intended. A new policy can still be buggy even when every legacy `PERMIT` test continues passing.

### Step 3. Approve, Publish, and Confirm Effective Version

Suppose `v4` passes tests. An authorized operator submits an approval request; an authorized reviewer approves; the pipeline publishes the artifact with version and digest; PDPs load and report status. Only after verifying the version is loaded does operations conclude `v4` is effective across target services.

```mermaid
sequenceDiagram
    actor Author as Author
    actor Approver as Approver
    participant PAP as PAP / Policy store
    participant CI as Validation and testing
    participant PDP as PDP
    participant PEP as API / PEP
    Author->>PAP: Submit draft v4
    PAP->>CI: Validate and test v4
    CI-->>PAP: PASS + diff report
    PAP->>Approver: Request review
    Approver->>PAP: Approve v4 digest
    PAP->>PDP: Publish v4 artifact
    PDP-->>PAP: Loaded v4 / status
    PEP->>PDP: Check access permission
    PDP-->>PEP: Decision + policyVersion=v4
```

This example describes the general steps; in practice a PDP may *pull* policies from a store rather than PAP directly pushing releases. Approval may also occur via pull requests, internal workflows, or dedicated governance tools.

## 9. Pseudocode Controlling Policy Release

The TypeScript below illustrates **PAP checkpoints**. External functions are hypothetical interfaces; applications must implement them backed by databases, access control, transactions, and distribution mechanisms:

```ts
type PolicyRevision = {
  policyId: string;
  version: number;
  scope: { kind: "global" } | { kind: "tenant"; tenantId: string };
  authorId: string;
  digest: string;
  state: "draft" | "validated" | "approved" | "published";
};

type Actor = {
  id: string;
  mfaVerified: boolean;
};

async function approvePolicyRevision(
  actor: Actor,
  policyId: string,
  version: number,
  expectedDigest: string,
) {
  // Obtain actor from authenticated session, never client-claimed body fields.
  if (!actor.mfaVerified) throw new ForbiddenError();

  return withPolicyTransaction(async (tx) => {
    const revision: PolicyRevision = await tx.lockRevision(policyId, version);
    if (!(await tx.canApprovePolicy(actor.id, revision.scope))) {
      throw new ForbiddenError();
    }
    if (revision.authorId === actor.id) {
      throw new ForbiddenError("Separate reviewer required");
    }
    if (revision.state !== "validated" || revision.digest !== expectedDigest) {
      throw new ConflictError("Revision changed or not validated");
    }
    if (!(await tx.validationPassed(revision.policyId, version, revision.digest))) {
      throw new ConflictError("Validation evidence missing");
    }

    await tx.markApproved({
      policyId,
      version,
      digest: revision.digest,
      approvedBy: actor.id,
    });
    await tx.appendAudit({
      event: "policy.approved",
      policyId,
      version,
      actorId: actor.id,
      digest: revision.digest,
    });
  });
}
```

This snippet focuses on **approval**. A separate **publish** step must verify the revision is approved, matches the exact artifact/digest, the actor holds publish rights, environment/scope and rollout plans are valid, while recording complete traces. When publishing asynchronously to multiple PDPs, track per-instance adoption; never declare completion just because a publish command was dispatched.

Locking, audit writing, and state transitions must preserve consistency under the storage design. In production, ensure modifying content after validation cannot reuse test evidence or approvals tied to an old digest.

## 10. Managing Deployment, Synchronization, and Recovery

PAP manages policies, while **PDP evaluates them**. This introduces operational concerns:

### Distribution and Consistency

- **Pin version:** PDP requests or logs should identify which policy version was used. Avoid evaluating one request against a half-updated mix of `v3` and `v4`.
- **Atomic activation:** load and verify a complete policy bundle before activating the new version; never serve half-old, half-new configurations.
- **Observable rollout:** use staging, canary, or staged PDP groups; monitor error/decision rates and verify loaded versions.
- **Timeouts or policy load failure:** PDP/PEP must not default to permitting requests; report errors and fail safely per system contract.
- **Policy and PIP schema:** if `v4` relies on `resource.classification`, verify every target PDP/PIP supplies and understands that attribute before publishing.

### Safe Rollback

If `v4` accidentally opens access to confidential documents, PAP must be able to revert to an approved artifact, verify PDPs adopt the restored state, and record who triggered it, why, and when. If immediate safety cannot be guaranteed, temporarily disable the sensitive action via a pre-designed control.

Rollback **does not un-read already accessed or exfiltrated data**, so incident response must also audit decisions and accesses made while the faulty version was live.

### Caching

Policies may be cached at PDPs to lower latency, but need clear lifetimes, update/invalidation mechanisms, and versions. **Policy caching** (rule sets) differs from **decision caching** (`PERMIT`/`DENY` per request); the two carry different risks. Permission or resource state changes in PIP can also invalidate cached decisions.

## 11. Auditing Policy Changes

Policy edits affect access across many subjects. Separate:

1. **Administrative audit:** who created/edited/approved/published/rolled back policies, which version and digest, which scope, reason, and outcome.
2. **Access decision audit:** subject, action, resource, tenant, decision, policy version used by PDP, and appropriate reason code.

Illustrative policy admin log:

```json
{
  "event": "policy.published",
  "policyId": "document-access",
  "version": 4,
  "scope": "documents-service",
  "artifactDigest": "sha256:<digest>",
  "actorId": "policy-publisher-7",
  "approvedBy": "security-reviewer-2",
  "changeId": "AUTHZ-142",
  "result": "SUCCESS"
}
```

The digest above is a placeholder for a real hash, not a usable hash string. Real logs must link to the authoritative publish event with timestamps and correlation IDs.

Avoid logging access tokens, signing keys, connection secrets, or unnecessary sensitive data. Protect logs so unauthorized parties cannot alter or delete records. Both **policy change history** and the **exact policy version evaluated** may be needed to investigate an anomalous `PERMIT`.

## 12. Testing PAP and Policy Governance Controls

Test not only policy expression correctness, but also **administrative and distribution paths**.

| Test Case | Operation | Expected Result |
| --- | --- | --- |
| Regular user tries creating policy | Calls admin API directly | Rejected on server, no draft saved |
| T1 tenant admin edits T2 policy | Swaps `tenantId` / `policyId` in request | Rejected, stays within scope |
| Author self-approves sensitive draft | Same actor acts as author and approver | Blocked by separation-of-duties enforcement |
| Draft used for live decision | Create unpublished draft `v4` | PDP keeps using valid active version |
| Malformed policy structure | Invalid action/resource field or expression | Validation fails; cannot publish |
| Adding cross-tenant `PERMIT` | Rule broader than baseline policy | Invariant test fails, publish blocked |
| Modifying policy after approval | Content changes, digest differs | Old approval invalidated |
| Publish without approval | Bypass approve API | Publish denied |
| PDP fails to load new version | Incompatible schema, distribution error | Reports error; never uses broken policy to grant access |
| Partial rollout | One PDP on v3, another on v4 | Per-PDP version observable; remediation workflow runs |
| Sensitive decision shifts | Compare `DENY → PERMIT` between v3/v4 | Diff report surfaced for reviewer check |
| Rollback | Restore approved artifact | Active version updates properly; logged and verified |
| Revoked membership | Role referenced by policy loses validity | PIP/PDP/PEP stops granting access within approved revocation window |
| PAP outage during user access | PAP down while PDP holds reliable active policy | PDP continues evaluating per design; never auto-grants new permissions |

An essential **security invariant** to test across all versions:

```text
For every user holding membership only in tenant T1,
for every resource belonging only to tenant T2,
no tenant policy may turn an access request into PERMIT
absent an explicitly authorized cross-tenant sharing mechanism.
```

Decision-table tests, property-based tests, and integration tests against real APIs can all be used. **PAP can test policies via simulation**, though simulated decisions never replace runtime enforcement checks at PEP.

## 13. Application Exercise

An expense management app has policy `expense-approval/v2`:

- `employee` can only view their own expenses within the tenant.
- `manager` can approve employee expenses within the tenant when the amount does not exceed `approvalLimit`.
- `finance_admin` can view and export tenant expense reports with valid MFA.
- No role may access expenses of another tenant.

New requirement: add an `auditor` role permitted to view summary reports without exporting detailed data.

Design a PAP workflow for `v3`:

1. Identify **policy ID, scope, owner, author, approver**, and required administrative permissions.
2. Write `PERMIT` conditions specific to `auditor`, ensuring no `export`, `approve`, or cross-tenant access is opened.
3. Build a before/after comparison table for at least eight cases, including `DENY → PERMIT`, cross-tenant data, inactive roles, sensitivity tiers, and MFA.
4. Trace `draft → validation → approval → publish → effective`; explain why PDPs must not use drafts.
5. Specify at least three audit fields to store upon publishing and when a PDP computes a decision.
6. Propose how to detect and roll back if `v3` accidentally lets `auditor` export detailed data.

**Self-check hints:** if the new permission is strictly `report:read-summary`, adding `PERMIT` for `auditor` must not bleed into `report:export-detail`. Tenant guardrails must remain intact. Reviewers should see all decision diffs between v2 and v3; the active version at PDPs must have explicit versioning and approval evidence.

## 14. Key Takeaways

**PAP is responsible for policy governance**, from proposal and authoring through approval, release, monitoring, and recovery. **PDP evaluates**, **PEP enforces**, and **PIP provides trustworthy facts** for evaluation. Policy edits can reshape permissions system-wide, so PAP requires scoped admin permissions, denial testing, immutable versioning, separated approval duties, protected distribution channels, and complete audit trails. Only properly published and active policies may govern access requests on the server.
