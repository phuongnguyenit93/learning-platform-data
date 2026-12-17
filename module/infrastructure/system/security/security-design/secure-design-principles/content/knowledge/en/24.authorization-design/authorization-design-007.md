# Attribute-Based Authorization (ABAC): Designing Access Control Based on Attributes

A contract management system has two users who both hold the `manager` role, yet only one is allowed to approve a document: the first belongs to the Finance department, is a project member, the contract is pending approval, and the amount lies within their assigned limit; the second manages a different department and the contract is already locked. Checking only `role === "manager"` causes the application to grant access wrongly. **Attribute-based authorization (ABAC)** addresses the need to express permission decisions using **multiple trusted attributes of the subject, resource, action, and context**, rather than a coarse list of roles.

However, scattering `if (user.department === document.department)` checks across individual endpoints **does not create a secure ABAC architecture**. Where does `department` come from, can it be spoofed, has it changed, is it enforced across APIs/workers/downloads, and what happens if the policy server does not answer? Answering these determines whether ABAC actually supports **least privilege, secure defaults, fail secure, defense in depth**, and **complete mediation**, or simply makes delegation logic more convoluted.

The **"Attribute-based authorization"** lesson belongs to the **Authorization design** chapter of the **Secure Design Principles** module. The module's goal is applying secure design principles such as least privilege, secure defaults, defense in depth, and fail-secure error handling; practicing identifying trust boundaries, reducing attack surface, and evaluating architecture prior to deployment. Within that scope, this article focuses on **designing, enforcing with control, and testing ABAC**, not merely the syntax of one policy engine.

**Learning outcomes:** learners can build a security contract for ABAC; identify the source and trust level of each attribute; model actor–action–resource–environment policies; distinguish ABAC from RBAC, ACL, and ReBAC; place PEP/PDP/PIP/PAP; control caches and asynchronous state; write tests for missing/wrong/stale attributes; select architectures and document decisions in ADRs.

## 1. What Is ABAC and Why Authorize by Attributes?

**ABAC (Attribute-Based Access Control)** determines access rights by evaluating **attributes of the subject, object/resource, action, and context** against a set of policies. In a given system, a decision may depend on several conditions simultaneously:

> Allow a user to export a report when the user belongs to the tenant owning the report, holds `report.export` permission, the report is unlocked, the report's classification matches access scope, and the export purpose is permitted.

Key point: **an attribute is not a self-contained license**. Having `department=Finance` does not automatically allow a user to read all Finance documents. Policy must specify **which attributes apply, how they combine, and which sources have authority to issue them**.

### Four Common Information Groups

| Group | Example Attributes | Security Question |
| --- | --- | --- |
| **Subject** | `principalId`, organization, department, `employmentStatus`, verified permissions, authentication level | Who is requesting and which characteristics are trustworthy? |
| **Resource** | `ownerId`, `tenantId`, `classification`, `projectId`, `status`, amount, data labels | Which object, what is its current state, and what protection scope applies? |
| **Action** | `read`, `update`, `approve`, `export`, `share`, `delete` | What effect does the specific operation have and what distinct rights does it need? |
| **Environment (context)** | timestamp, production stage, trusted connection origin signals, session assurance | Are additional runtime conditions required at execution time? |

ABAC does not require every policy to use all four groups. A simple policy may need only tenant and action; adding irrelevant attributes increases cost, verification difficulty, and stale-data risks.

### Straightforward Example

```text
Subject:
  userId = "u-17"
  tenantId = "tenant-A" (verified)
  department = "Finance"
  employmentStatus = "ACTIVE"

Resource:
  reportId = "r-92"
  tenantId = "tenant-A"
  department = "Finance"
  status = "DRAFT"
  classification = "INTERNAL"

Action:
  "report.read"

Environment:
  sessionAssurance = "STANDARD"

Decision:
  PERMIT if all policy conditions hold.
```

If the same user requests `report.publish`, **limits, `APPROVED` state, stronger authentication, and dedicated publishing rights** may be required. Never reuse a single `canAccessReport` flag for every action merely because the resource is the same.

## 2. How ABAC, RBAC, ACL, and ReBAC Differ

Models can **complement one another**, rather than being strictly mutually exclusive.

| Model | Core Idea | Strengths | Points to Watch |
| --- | --- | --- | --- |
| **RBAC** | Permissions bound to user/service roles | Easy administration by job title or stable duty | Role explosion when too many tenant, owner, time, or state conditions arise |
| **ACL** | List of subjects/rights attached directly to a resource | Useful for sharing a specific object | Hard to manage at scale or reconcile as object count grows |
| **ReBAC** | Decisions based on subject–resource relationships | Expresses `owner`, `member-of`, `parent-child`, multi-level sharing | Needs consistent relation store, anti-spoof/stale checks, query path controls |
| **ABAC** | Decisions based on verified attributes and policies | Flexible across orgs, labels, states, contexts, and actions | Needs trusted attribute sources, testable policies, latency/freshness controls |

For instance, a user holds the `approver` role (RBAC), must have a `project.member` relation to the document (ReBAC), belong to the same tenant and not be suspended (ABAC), while the document carries an explicit share ACL if in a special group. A system can use **RBAC for baseline permission sets, ReBAC for resource relationships, and ABAC for additional conditions**.

### Roles Can Also Be Treated as Attributes

In an ABAC policy, `role = "manager"` can serve as a subject attribute. Using a role attribute **does not diminish RBAC's value**; treat roles as signals of responsibility grants, while ABAC adds resource, context, and purpose constraints.

**Never choose ABAC merely because it is "more flexible."** If a product has a few clear permissions without dynamic factors, a simpler RBAC/ACL model enforced consistently can be easier to audit than a complex policy engine.

## 3. Security Axis: Under What Contract Is Permission Granted?

An authorization request should be modeled as:

```text
authorize(
  verifiedSubject,
  action,
  trustedResourceAttributes,
  verifiedEnvironment
) -> Decision
```

Here `Decision` is not a free-floating boolean without provenance; it represents policy evaluation over required security conditions. When designing, specify:

1. **Actor:** end-user, service/workload, or delegated actor acting for a user?
2. **Action:** are `invoice.read`, `invoice.approve`, `invoice.pay` distinct rights?
3. **Resource:** where do ID, tenant, owner, classification, state, and version come from?
4. **Context:** token/session, delegation, authentication strength, timestamp, connection origin.
5. **Decision:** `PERMIT`, `DENY`, missing-evidence error, or indeterminate policy.
6. **Enforcement:** where are side effects blocked unless PERMIT holds?
7. **Audit:** what evidence records the exact principal/action/resource/policy version?

**Authentication verifies identity; authorization decides permission.** A valid token does not mean the caller may approve an invoice. An endpoint receiving valid JSON does not mean the invoice amount is eligible for payment.

### Trust Boundaries on Client Input

A request like:

```json
{
  "invoiceId": "inv-731",
  "tenantId": "tenant-B",
  "department": "Finance",
  "isAdmin": true,
  "approved": true
}
```

expresses only **intent and self-asserted claims**. `tenantId` must be reconciled with memberships and resources; `department` and `isAdmin` must never be trusted if entered solely by the caller; `approved` must come from an authoritative workflow/business source. Combining many forged claims in an ABAC policy does not make it "safer" just because it checks more conditions.

## 4. Security Invariants for ABAC Before Deployment

Write down **what must never happen** so policies and tests have an independent standard:

> **AB-01 — Default deny:** Without a valid policy `PERMIT` for subject–action–resource–context, sensitive operations must not execute.

> **AB-02 — Attribute provenance:** Security-relevant attributes must have trusted sources, validity bounds, and verification methods; clients cannot self-elevate role, tenant, classification, or approval.

> **AB-03 — Object and tenant scope:** Tenant A actors cannot read/edit/export tenant B data simply by sharing a role name or knowing resource IDs.

> **AB-04 — Action-specific decisions:** `read` permission never automatically grants `approve`, `share`, `export`, `delete`, or `pay`.

> **AB-05 — Resource state/version:** Decisions depending on resource state or content must remain valid at point of use; never apply old approvals to objects altered in ways that invalidate permission conditions.

> **AB-06 — Complete mediation:** REST, GraphQL, RPC, batches, jobs, workers, file downloads, and storage access must pass through appropriate effective controls; no legacy bypass paths.

> **AB-07 — Fail secure:** Missing mandatory attributes, staleness beyond bounds, PDP timeouts, issuer/PIP errors, or `Indeterminate` policies must never turn into Permit.

> **AB-08 — Least privilege underneath:** Runtime DB/storage/KMS/IAM must not grant global rights an actor could abuse to bypass business policies.

> **AB-09 — Never conflate user and workload rights:** A valid service identity never automatically turns a user's request into authorized access across all objects.

> **AB-10 — Audit and explainability:** Sensitive decisions record policy version, attribute provenance, and subject/action/resource for investigations without exposing tokens/sensitive data in broad-access logs.

Every invariant must have an **accountable component and a test capable of falsifying it**. For instance, AB-03 requires not just unit tests returning Deny, but exercising real query/storage paths and observing which objects are read/written.

## 5. ABAC Rules Are Not Scattered `if` Statements Across Controllers

An implementation that easily appears when products are small:

```ts
// Illustrative anti-pattern: scattered checks lacking action/resource binding.
if (req.user.role === "manager" && req.body.department === "Finance") {
  await invoices.approve(req.params.id);
}
```

Flaws can include: self-asserted `req.body.department`, unscoped role across tenants, invoice belonging to another tenant, invalid state, unchecked approval limit, and side effects occurring before final verification. When the team adds v2 endpoints, batch jobs, or workers, logic gets copy-pasted inconsistently.

**Better design:** standardize the **security contract**, source authoritative attributes, use consistent **Policy Enforcement Points (PEPs)**, and keep policies reviewable and testable. Having a centralized PDP aids decision reuse, yet **never removes enforcement responsibilities at execution points**; wherever resources and side effects live, protection commensurate with the threat model must exist.

## 6. PEP, PDP, PIP, and PAP Architecture

Policy-driven authorization architectures typically separate four responsibilities:

| Component | Full Name | Primary Responsibility | Pitfalls to Avoid |
| --- | --- | --- | --- |
| **PEP** | Policy Enforcement Point | Blocks operations until a permit decision arrives, protecting side effects | Calling PDP yet ignoring `DENY`, or placing only at gateway while workers bypass |
| **PDP** | Policy Decision Point | Evaluates policies against supplied/verified attributes | Trusting client-supplied attributes, defaulting to Permit on missing fields |
| **PIP** | Policy Information Point | Supplies subject/resource/environment attributes from authoritative sources | Returning cached data of unknown age, wrong tenant context, spoofed sources |
| **PAP** | Policy Administration Point | Manages policy lifecycle: authoring, approval, deployment, versioning, rollback | Allowing users to edit policies themselves, deploying unreviewed configs |

These are **logical roles**, not a mandate to deploy four separate microservices. In small systems, PEP and PDP can live in the same process; in larger ones, the PDP is an embedded library or shared service while the PIP queries HR, IdP, project registries, and resource DBs. What matters is **ownership and provenance**, not service names.

### Decision Path Diagram

```mermaid
flowchart TD
    U["End-user or workload"] --> API["API / Worker entry"]
    API --> AUTHN["Identity verification"]
    AUTHN --> PEP["PEP: action + resource + verified principal"]
    PEP --> PDP["PDP: evaluate policy version"]
    PDP --> PIP["PIP: membership, owner, state, classification"]
    PIP --> DB[("Authoritative attribute sources")]
    PAP["PAP: policy review / approval / versioning"] --> PDP
    PDP -->|"PERMIT with full conditions"| PEP
    PDP -->|"DENY / INDETERMINATE"| STOP["No sensitive side effect"]
    PEP -->|"Enforce Permit"| EFFECT["DB / Queue / Storage / Payment"]
    EFFECT --> AUDIT["Scoped outcome audit"]
```

**Easily missed point:** if the API enqueues a job, generates a presigned URL, or writes a private object into a public bucket before calling the PEP, the PEP **can no longer prevent all side effects**. Pre-processing steps must be classified: does reading inputs already require authorization; is creating a private draft allowed; which steps are **irreversible**?

### Multi-Layer PEPs to Prevent Bypasses

- **API/controller:** prevents unauthorized callers from invoking actions.
- **Domain service:** guards business actions and state transitions.
- **Async worker:** re-verifies scope/job/state at execution time or via designed valid grants.
- **Repository/DB:** queries scoped by tenant and appropriate DB/RLS privileges; never rely on controller filters alone.
- **Object downloads:** checks permissions on files or capabilities before serving bytes.
- **Control plane:** protects policy edits, IAM, tenant mappings, and changes to PEP-enforcing code.

Not every request needs multiple network hops to a PDP. Mechanisms like **embedded policies, scoped tokens, and bounded decision caches** can meet SLOs, provided validity, provenance, revocation, and non-bypassability are proven.

## 7. Trusted Attribute Sources: Decisions Are Only as Strong as Their Provenance

Flawless policy logic still fails when **input attributes are wrong or controlled by low-privilege actors**. ABAC design begins with an attribute inventory.

| Attribute | Potentially Authoritative Source | Risk If Source Is Wrong | Recommended Rule |
| --- | --- | --- | --- |
| `principalId` | Verified session/token from trusted IdP | Identity spoofing | Never take from self-asserted body/header |
| `tenantMembership` | Membership service or owned DB | Cross-tenant read/write | Verify membership is active and within current scope |
| `department` | Governed HR/identity directory | User edits own department to read data | Use change-controlled source, never trust self-editable profile |
| `employmentStatus` | HR source-of-record | Departed employee retains access | Evaluate freshness and revocation lag |
| `resourceOwner` | Controlled resource database | Client alters owner to grant access | Disallow patching owner as an ordinary field |
| `resourceTenant` | Data registry/repository | URL/body tenant ID used as authority | Query by verified context and resource record |
| `classification` | Data owner/policy/label authority | Caller downgrades Restricted to Public | Labels need provenance, versioning, and edit controls |
| `approvalState` | Trusted workflow/state machine | `approved=true` in queue | Read from registry or verify version-bound grant |
| `requestTime` | Reasonably trusted system clock | Caller picks timestamp to pass shift rules | Maintain clock policy, never use client clock |
| `deviceAssurance` | Device attestation system when appropriate | User sets `deviceTrusted=true` | Use only assertions with verified provenance and expiry |
| `networkOrigin` | Trusted proxy/network control | Spoofed `X-Forwarded-For` | Never treat self-asserted IP headers as permission |

### Attribute Contract

Every critical attribute should define:

1. **Name and semantics:** does `projectMember` mean a member granted specific rights or merely listed on a roster?
2. **Authority:** which source may grant/update/revoke it?
3. **Type/domain:** boolean, enum, set, label, or unit-bound number; distinguish `undefined`, `null`, and empty strings.
4. **Scope:** tenant, project, object, environment, subject, action.
5. **Freshness/TTL:** how stale may data be for each action?
6. **Integrity/provenance:** authentication source, signatures or conditional queries, failure detection.
7. **Failure behavior:** how to handle missing values, conflicts, timeouts, or unavailable sources?
8. **Privacy:** is the attribute sensitive; do PDPs/logs truly need the full value?

**Example:** a `department=Finance` claim in a signed JWT proves **the IdP observed** that department at token issuance, not that the employee **still belongs to Finance right now**. For highly sensitive reads, querying current membership/roles or using appropriate token/decision lifetimes may be necessary.

## 8. Attribute Freshness: "True at Issuance" vs. "True at Execution"

Someone may be assigned to a project at 09:00 and removed at 09:10; a token or cache still holds `projectMember=true` until 10:00. An ABAC policy requiring `member=true` will still permit access if relying on stale data.

### Choosing Strategies by Sensitivity

| Action Risk Level | Verification Suggestion | Trade-Off |
| --- | --- | --- |
| Reading Internal docs with stable access | Bounded token/attribute cache TTL, event invalidation if available | Revocation lag within agreed window |
| Exporting Confidential data | Current permissions/labels at export creation and release per policy | Higher attribute reads and latency |
| Approving expenses | Check membership, limits, and resource state/version close to transaction | Must handle races/concurrent decisions |
| Refunds or IAM changes | Check current action/resource/context plus dedicated approval/grant | Dependency on policy and state systems |

### Do Not Turn Caches into Independent Sources of Authority

Caching `roles[userId] = ["admin"]` is wrong when roles differ across tenants or resources. For ABAC, cache keys and decision contexts may need **subject, tenant, action, resource/attribute version, policy version, and relevant environment conditions**. Granularity depends on policy; caching entire requests without clear TTL and invalidation is risky.

**Never cache Permit decisions indefinitely.** Policies change, resources transfer owners/classifications, users lose memberships, or device posture shifts. Caching is acceptable when **staleness fits within an approved risk model** and disconnect protections exist.

### TOCTOU

**Time of Check to Time of Use** happens when conditions hold at PDP evaluation yet fail at write time:

```text
10:00:00  Request checks invoice.status = PENDING, amount = 1,000.
10:00:01  Someone raises amount to 10,000 or closes status.
10:00:02  Worker approves based on stale snapshot.
```

To prevent this, bind decisions to **resource version/content digests**, use transactions, optimistic concurrency, commit-time state checks, or explicitly designed grants. Recheck frequency depends on business rules, yet **a past Permit must never be assumed eternal**.

## 9. Policy Expressions: Clear Syntax Without Logic Spaghetti

An ABAC policy should read in **business terms**, not hundreds of hard-to-review expressions. Example:

> **Permit `invoice.approve`** if the subject is active, holds `invoice.approve` in the invoice's tenant, is within assigned scope, the invoice is Pending, amount does not exceed approval limit, approver is not creator if SoD applies, and no prohibition or legal hold applies.

### Illustrative JSON Policy Sketch

```json
{
  "policyId": "invoice-approve-v3",
  "action": "invoice.approve",
  "effect": "PERMIT",
  "allOf": [
    {"subject.employmentStatus": "ACTIVE"},
    {"subject.tenantId": {"equalsAttribute": "resource.tenantId"}},
    {"subject.permissions": {"contains": "invoice.approve"}},
    {"resource.status": "PENDING"},
    {"resource.amount": {"lteAttribute": "subject.approvalLimit"}},
    {"resource.createdBy": {"notEqualsAttribute": "subject.id"}},
    {"environment.sessionAssurance": {"atLeast": "STRONG"}}
  ]
}
```

This JSON is **not a standard policy language or directly runnable config**. It illustrates a contract for discussion and testing. If amounts span currencies or project-specific limits, policy must require **matching units, currencies, and exchange-rate rules**; never compare numbers lacking context.

### Avoiding "Policy Explosion"

ABAC's flexibility can spawn hundreds of inconsistent conditions. Controls:

- Name actions concretely; avoid `manage` for everything.
- Structure policies into **base tenant rules, resource-specific rules, action rules, and deny/exception rules** for clear inspection.
- Maintain decision tables for exceptions and conflicts.
- Write unit, property-based, and regression tests per policy.
- Manage policies like source code: owners, reviewers, versions, environments, rollbacks, and auditing.
- Avoid pulling weakly sourced attributes merely to make policies "more flexible."

## 10. `PERMIT`, `DENY`, `INDETERMINATE` Decisions and Obligations

A PDP should distinguish:

| Outcome | Meaning | PEP Behavior for Sensitive Operations |
| --- | --- | --- |
| **PERMIT** | Conditions satisfied and policy permits the exact request | Execute only approved action/resource/conditions |
| **DENY** | Policy denies or no allow rule matches under default-deny | Zero forbidden side effects |
| **INDETERMINATE** | Cannot evaluate reliably due to source/policy/attribute/timeout error | Never treat as Permit; hold/reject per workflow |
| **NOT_APPLICABLE** (if supported by engine) | Specific policy does not apply | Policy combining/default-deny decides final outcome; never Permit |

Engines name outcomes differently; do not collapse every failure into `false` and blind operations, yet **all non-Permit cases must withhold permission**.

### Combining Multiple Policies

Suppose a user holds an approver role while the invoice is under legal hold. Policies must specify whether **explicit deny/override** takes precedence; otherwise a broad Permit rule can defeat critical prohibitions. Handling `INDETERMINATE` during combining must be modeled explicitly: never simply "ignore the failing rule and accept another rule's Permit."

### Obligations and Advice

Decisions may carry **obligations** such as audit logging, step-up authentication, returning only field subsets, or amount caps. Distinguish:

- Pre-action conditions: e.g., session assurance must suffice, resource unlocked.
- Execution-time constraints: e.g., field masking or query scoping.
- Post-action obligations: e.g., audit events, notifications, quota counters.

If a **safety-mandatory obligation** cannot be fulfilled by the PEP, never silently skip it and return data anyway. For availability-sensitive post-processing obligations, design transactions, rollbacks, and recovery; not every telemetry failure must bring public systems down.

## 11. TypeScript Example: Evaluating Policy on Verified Inputs

This example separates **decisions** from **attribute sources** and **side effects**. In real code, identity verifiers, repositories, policy engines, and transactions require dedicated implementations plus integration testing.

```ts
type VerifiedSubject = Readonly<{
  principalId: string;
  tenantId: string;
  status: "ACTIVE" | "DISABLED";
  permissions: readonly string[];
  approvalLimitMinor: number;
  assurance: "STANDARD" | "STRONG";
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  creatorId: string;
  status: "DRAFT" | "PENDING" | "APPROVED" | "PAID";
  amountMinor: number;
  currency: string;
  version: number;
}>;

type Decision =
  | { kind: "PERMIT"; policyVersion: string; invoiceVersion: number }
  | { kind: "DENY"; reason: string }
  | { kind: "INDETERMINATE"; reason: string };

// Evaluates a single valid policy for a confirmed currency unit.
function evaluateInvoiceApproval(
  subject: VerifiedSubject,
  invoice: Invoice,
  policyVersion: string
): Decision {
  if (!Number.isSafeInteger(invoice.amountMinor) || invoice.amountMinor < 0) {
    return { kind: "INDETERMINATE", reason: "INVALID_AMOUNT" };
  }
  if (!Number.isSafeInteger(subject.approvalLimitMinor)) {
    return { kind: "INDETERMINATE", reason: "INVALID_LIMIT" };
  }
  if (subject.status !== "ACTIVE") {
    return { kind: "DENY", reason: "SUBJECT_DISABLED" };
  }
  if (subject.tenantId !== invoice.tenantId) {
    return { kind: "DENY", reason: "TENANT_MISMATCH" };
  }
  if (!subject.permissions.includes("invoice.approve")) {
    return { kind: "DENY", reason: "ACTION_NOT_ALLOWED" };
  }
  if (invoice.status !== "PENDING") {
    return { kind: "DENY", reason: "INVALID_STATE" };
  }
  if (invoice.creatorId === subject.principalId) {
    return { kind: "DENY", reason: "SEPARATION_OF_DUTIES" };
  }
  if (subject.assurance !== "STRONG") {
    return { kind: "DENY", reason: "STEP_UP_REQUIRED" };
  }
  if (invoice.amountMinor > subject.approvalLimitMinor) {
    return { kind: "DENY", reason: "OVER_LIMIT" };
  }
  return { kind: "PERMIT", policyVersion, invoiceVersion: invoice.version };
}
```

This is **illustrative policy pseudocode**, omitting legal holds, multi-currency limits, project roles, permission revocations, concurrency, and logging. `VerifiedSubject` is merely a compile-time type name; **never deserialize untrusted JSON and cast it to this type**. Production systems must construct subjects via authentication + trusted PIP; `Invoice` must be read from controlled storage; `policyVersion` must be an approved version.

### Using the Decision at Write Time

```ts
async function approveInvoice(
  session: VerifiedSession,
  invoiceId: string
): Promise<{ kind: string }> {
  const subject = await subjectResolver.resolveForAction(session, "invoice.approve");
  if (!subject) return { kind: "REJECTED" };

  const invoice = await invoiceRepository.findWithinTenant(
    subject.tenantId, invoiceId
  );
  if (!invoice) return { kind: "NOT_FOUND" };

  const d = evaluateInvoiceApproval(
    subject,
    invoice,
    await approvedPolicyRegistry.activeVersion("invoice.approve")
  );
  if (d.kind !== "PERMIT") {
    return { kind: "REJECTED" };
  }

  // approveConditional must re-verify state/amount/owner/version and
  // essential conditions transactionally; never just blind-bump version.
  return invoiceRepository.approveConditional({
    invoiceId: invoice.id,
    tenantId: invoice.tenantId,
    expectedVersion: d.invoiceVersion,
    expectedStatus: "PENDING",
    expectedAmountMinor: invoice.amountMinor,
    expectedCreatorId: invoice.creatorId,
    approverId: subject.principalId
  });
}
```

**Still needed in implementation:** handling PIP/policy registry errors; policy changing between check and commit; permission changes between steps; concurrent requests; and commit-time checks on roles/limits. Matching resource version alone **does not prove** all subject attributes remain valid. For high-risk approvals, select transactions/grants/rechecks providing true guarantees per threat model.

## 12. Combining ABAC with RBAC and Resource Relationships

ABAC does not require replacing existing role systems. For example, an enterprise may use:

- `employee`, `manager`, `finance-approver` as roles.
- `project.member`, `document.owner` as object relationships.
- `classification`, `tenantId`, `document.status`, `approvalLimit` as attributes.
- `sessionAssurance`, environment, timestamp as context.

A document-read policy may state:

```text
Allow document.read when:
    subject.status == ACTIVE
    AND subject.tenantId == document.tenantId
    AND (
      subject.id == document.ownerId
      OR subject holds document.read in document's project
    )
    AND subject.clearance >= document.classification
    AND document.notDeleted
    AND policy has no applicable explicit deny.
```

**Comparing `clearance >= classification` illustrates only a linear sensitivity scale.** If data also belongs to compartments like `HR`, `Legal`, `Finance`, or cross-tenant labels, a single numeric comparison **is insufficient**; compartment scope and purpose/sharing rules are also required.

### Never Grant Permissions Using User-Editable Attributes

A system may let employees edit `profile.department` for UI display while reusing that field in ABAC. Users can then switch to `Finance` and read Finance records. Separate:

1. **Display profile:** UI information editable by users per workflow.
2. **Security attributes:** data approved/synced from HR/IdP or authoritative systems.
3. **Business relationships:** memberships/assignments in business data with explicit owners.

If a field serves both UI and security, editing it must be treated as a **privileged permission**, not an ordinary profile update.

## 13. ABAC for Multi-Tenancy and Resource Sharing

A SaaS has tenants A and B; a user may be admin in A yet only viewer in B. A policy checking `subject.roles.includes("admin")` without binding tenant easily leaks A's privilege into B.

### Attributes Requiring Scope

| Type | Flawed Example | Proper Direction |
| --- | --- | --- |
| Role | Global `roles = ["admin"]` | Membership role bound to `tenantId` and validity window |
| Project | `projectMember = true` | Relationship to the **resource's specific project** |
| Ownership | Body sends `ownerId = caller` | Read owner from resource registry |
| Classification | User holds `clearance=3` | Clearance + compartment + purpose/tenant |
| Resource ID | `getReport(reportId)` | `findWithinTenant(verifiedTenant, reportId)` + object authz |
| Cache | `canRead(userId, reportId)` | Key includes meaningful policy/context/version; TTL/invalidation |
| Worker job | Arbitrary `tenantId` from message | Trusted job registry/verified producer and scope |

### Two-Layer Resource Check Example

```sql
-- Tenant scope in query, with tenant coming from verified backend context.
SELECT id, tenant_id, owner_id, classification, status, version
FROM reports
WHERE tenant_id = $1
  AND id = $2;
```

After fetching the record in the right tenant, ABAC still checks the specific action (e.g., `report.export`) and owner/classification/state conditions. Tenant-aware queries curb cross-tenant object errors yet **never grant export rights** simply because the ID exists.

### PostgreSQL RLS Is an Additional Layer, Not a Replacement for PEP

Row-Level Security can enforce row scope in the DB. However, verify whether **runtime roles hold `BYPASSRLS`/superuser/table-owner status, whether policies and `FORCE ROW LEVEL SECURITY` fit the threat model**, and where tenant context comes from. If a role running arbitrary SQL can overwrite `app.tenant_id`, RLS relying only on that variable **is not an independent boundary against a compromised role**.

**Connection pooling:** setting tenant context on connections/sessions without resetting across transactions and requests lets tenant A data leak into job B. ABAC testing must inspect **effective DB role rights**, not only API responses.

### Tenant Sharing Is a Conditional Exception

Not all cross-tenant operations are wrong: owner A may **explicitly share** a document with B. Policies must define:

- Who may grant shares? Which actions, for which tenant/user?
- Does sharing constrain fields, classifications, versions, and expiration?
- Who may revoke; what happens to already-issued copies/exports?
- If B re-shares to C, does policy allow onward sharing?
- Can B use that right on other actions (update, export, delete)?

An `isShared=true` boolean lacking target, purpose, action, and scope easily opens unintended access.

## 14. ABAC and Environment: Using Context Signals at Appropriate Trust Levels

Environmental attributes help when policies depend on per-request conditions, yet many signals **are too weak if used alone**.

### Common Cases

| Environment Attribute | Reasonable Use Case | Warning |
| --- | --- | --- |
| **Session assurance** | Step-up auth when releasing data or approving payments | Never trust client-asserted MFA claims |
| **Current time** | Restrict operational windows | Server clocks drift; define timezone and schedule clearly |
| **Device posture** | Allow only compliant devices to read sensitive data | Attestation needs provenance, TTL, and revocation rules |
| **Network zone** | Additional constraint on some admin paths | IP headers and "inside VPC" never prove identity alone |
| **Environment stage** | Block staging roles from accessing production | Never rely on `environment=prod` headers |
| **Risk signal** | Require stronger auth when risk rises | Scores have lag/false positives; define error fallback |
| **Business hours** | Restrict privileged operations to monitored hours | Incident response may require separate break-glass |

### "Internal IP Only" Is Fragile

If an ABAC policy uses `sourceIp in 10.0.0.0/8` to permit all admin actions, a compromised workload or SSRF can borrow an internal server's network position. Combine **identity, action/resource authorization, and network controls**; IP can be a secondary signal, never the sole authority.

### Time-Bounded Permissions

For example, permitting `report.download` for 30 minutes under a grant. Bind grants to **the exact user, resource, method, tenant, purpose, expiration, and revocation mechanism**. Time-based permissions must prevent clients from forging timestamps or honoring tokens indefinitely if the policy service drops.

## 15. Attribute Privacy: The PDP Should Not Copy All Data

The PDP needs attributes to decide, yet **does not necessarily need full HR profiles, addresses, phone numbers, or contracts**. ABAC designs can increase data exposure if every request ships full objects to the policy service and logs requests.

### Use Projections Sufficient for Decisions

Instead of sending a full `EmployeeEntity`, the PIP can supply **status, tenant membership, department code, approved roles, and version**. Instead of sending a whole PDF contract, the PDP may need only **classification, owner, project, amount, currency, state, and version**. For sensitive attributes, consider **booleans or scoped assertions** issued by trusted sources.

### Protect PIP/PDP Paths

- APIs to PIP/PDP require proper workload identities, authorization, and network policies.
- Attribute data must not mix across tenants or leak via shared caches across service requests.
- Decision logs record references, policy versions, and reason codes sufficient for investigation, never raw tokens/full profiles.
- Attributes in telemetry, dead-letter queues, and snapshots follow classification/retention rules.
- Never let callers pick PIP URLs or supply arbitrary attribute payloads to avoid SSRF/attribute injection.

**Data minimization in ABAC** must never strip attributes mandatory for protection. If a resource lacks `tenantId` or `classification`, never default to Permit simply because "the PDP only needs roles"; policies must require essential attributes or handle missing values fail-securely.

## 16. Policy-as-Code and Policy Change Governance

In many projects, ABAC policies are expressed as config or code: engines may use Rego/OPA, Cedar, XACML-inspired architectures, or internal DSLs. **No policy language guarantees correctness by itself.** Examine how attribute provenance, tests, approvals, and deployments fit together.

### Recommended Policy Change Workflow

```mermaid
flowchart TD
    DESIGN["Security contract + owner / requirements"] --> CHANGE["Policy change / pull request"]
    CHANGE --> STATIC["Review logic, types, schema, privilege change"]
    STATIC --> TEST["Unit + decision matrix + negative tests"]
    TEST --> APPROVE{"Authoritative approval?"}
    APPROVE -->|"No"| REJECT["Do not deploy"]
    APPROVE -->|"Yes"| SIGN["Versioned artifact / provenance"]
    SIGN --> STAGE["Staging tests + shadow evaluation"]
    STAGE --> ROLLOUT["Controlled rollout / monitoring"]
    ROLLOUT --> PDP["PDP serves approved policy"]
    PDP --> AUDIT["Audit decision / policy version"]
```

### Changes That Must Be Treated as Privilege Escalation

- Adding a new action to the `PERMIT` set.
- Widening permission from one project to all projects/tenants.
- Adding a user-editable attribute source into policy.
- Lowering assurance requirements or removing separation of duties.
- Turning `INDETERMINATE` into `PERMIT`, or adding legacy fallbacks.
- Letting the PIP read roles from an unverified header/proxy.
- Modifying PAP permissions, policy deployment accounts, or rollback conditions.

**Policy configuration is security-sensitive code.** Anyone able to edit policies to grant permissions wields power akin to business administrators. Protect CI/CD, artifacts, approvals, and audits with least privilege and appropriate separation of duties.

### Review Permission Diffs Instead of Only Line Diffs

A one-character edit, such as changing `AND` to `OR`, can open permissions across thousands of resources. Alongside code diffs, generate **decision diffs** over sample actor–action–resource–context fixtures or approved policy test suites:

| Fixture | Policy v2 | Proposed Policy v3 | What to Review |
| --- | --- | --- | --- |
| Finance approver, right tenant, 500 USD | Permit | Permit | Unchanged |
| Finance viewer, right tenant | Deny | Permit | **Privilege expansion**: requires rationale and reviewer |
| Tenant A manager, tenant B invoice | Deny | Deny | Cross-tenant invariant |
| Approver on already `PAID` invoice | Deny | Deny | State invariant |
| Session lacking assurance | Deny | Deny | Step-up invariant |

**Shadow evaluation** runs the new policy in comparison-only mode within controlled bounds without replacing enforced policies prior to approval. Never log excess sensitive data just to compare decisions. During rollout, manage policy version consistency across replicas/workers and ensure rollbacks **do not resurrect revoked privileges**.

## 17. Caching, Performance, and PDP/PIP Availability

The PDP may be called on every data query or financial operation. If every request depends on a networked PDP, **latency, outages, and overload** are real risks. Effective ABAC needs a **performance model** that preserves the security contract.

### Deployment Patterns

| Pattern | Advantages | Risks / Trade-Offs |
| --- | --- | --- |
| **In-process embedded PDP** | Low latency, no per-action network hop | Distributing policy versions, attribute data, and revocation updates |
| **Centralized PDP** | Unified decisions/telemetry, centralized updates | Availability dependency, network partitions, bottlenecks |
| **Sidecar PDP / local cache** | Low latency, easy rollout alongside workload | Stale cache and config distribution control plane |
| **TTL decision cache** | Lower evaluation cost | Complex when keys omit context or permissions change |
| **Short-lived scoped grants/capabilities** | Fewer re-evaluations for multi-step tasks | Must bind scope/version/audience/expiry/revocation |

### Cache Keys and Active Decisions

A dangerous decision cache:

```ts
// WRONG: same user holds different tenants, actions, resources, and states.
const badKey = (userId: string) => `is-allowed:${userId}`;
```

Cache design must include **every variable that genuinely affects decisions**, such as subject, action, resource/tenant, policy version, resource version, authorization context, environment assurance, and TTL:

```ts
// Illustrates several fields; NOT a complete cache key formula.
type DecisionCacheKey = Readonly<{
  principalId: string;
  tenantId: string;
  action: string;
  resourceId: string;
  resourceVersion: number;
  policyVersion: string;
  assuranceVersion: string;
}>;
```

Even multi-field keys can fail if policy depends on **current timestamp, remaining quota/limit, legal holds, freshly revoked memberships, or external state**. Know **when caching is permitted** and **which attributes must be rechecked at use time**.

### Failover Must Never Open Permissions

When the PDP is unavailable, the answer is never `lastKnownPermit forever`. Depending on action class, you may:

- Pause/defer operations requiring fresh authorization, returning an appropriate error.
- Continue serving **genuinely public** operations independent of the failing policy.
- Honor **signed/delegated unexpired grants** per contract, constrained to exact action, resource, tenant, audience, and expiry.
- Run an approved local policy snapshot if it **still meets freshness/revocation commitments**, without widening privileges.

**The task is balancing availability and security by explicit rules**, never "if PDP fails, let it pass" or "shut down public endpoints too."

## 18. ABAC in Async Tasks: Do Not Trust Permission Flags in Queues

A worker often runs after the API performed initial checks. By execution time, the user may have lost permissions, the invoice state may have changed, or policies may have been upgraded.

```mermaid
sequenceDiagram
    actor U as User
    participant API as API + PEP
    participant P as PDP/PIP
    participant J as Trusted Job Registry
    participant Q as Queue
    participant W as Worker + PEP
    participant DB as Resource DB
    U->>API: Request export/approve
    API->>P: Authorize subject/action/resource
    P-->>API: Permit with scope/version
    API->>J: Create scoped job (private)
    API->>Q: Enqueue job ID only
    Q->>W: Job ID
    W->>J: Read trusted scope + state
    W->>P: Recheck or verify active grant
    P-->>W: Permit/Deny/Indeterminate
    alt Permit + eligible resource state
        W->>DB: Conditional update/side effect
        W->>J: Complete + audit
    else Insufficient conditions
        W->>J: Hold/reject; zero side effects
    end
```

### Why `approved=true` in Messages Is Risky

```json
{
  "jobId": "job-731",
  "tenantId": "tenant-B",
  "invoiceId": "inv-892",
  "approved": true,
  "isAdmin": true
}
```

Payloads traverse multiple producers, DLQs, replays, and debug tools; even with solid queue ACLs, **messages are not business permission authorities**. Workers should fetch scoped jobs from a trusted registry, verify producers where needed, and verify action conditions at execution or **valid policy-issued grants**.

### Three Validity Policies That Differ

1. **Full recheck:** user rights, attributes, and resource state are re-evaluated at runtime. Suits scenarios needing fast revocation.
2. **Short-lived snapshot grant:** API issues a grant bound to actor/action/resource/version/expiry; worker verifies the exact grant, never an unbounded user token.
3. **Independent business authorization:** someone authorized to approve at job creation triggers an obligation the system completes even if they log out; requires clearly defined business state and workflows.

No single choice fits every service. **Document when decisions remain acceptable, which conditions must persist, and which changes trigger re-evaluation.** For payments, combine idempotency and concurrency/transactions to avoid duplicate side effects on queue redelivery.

## 19. File Downloads, Exports, Search, and Secondary Data Paths

A `document.read` API policy does not guarantee data stays protected on side paths. Common scenarios:

| Path | Risk | ABAC / Controls Needed |
| --- | --- | --- |
| **Download by object ID** | User guesses another tenant's file ID | Verify owner/tenant/classification and `file.download` action |
| **Signed URL** | URL is a bearer capability shared/logged | Authorized issuance, explicit scope/method/expiry, never log tokens |
| **Search** | Snippets, facets, or counts from Restricted docs leak to Public | Filter by policy before returning sensitive data/aggregates |
| **Analytics/BI** | Aggregate queries infer sensitive records | Authorize source data and enforce separate release checks on results |
| **Export worker** | Tenant A job uses DB role reading tenant B | Trusted job scope, DB/storage rights, separate download step |
| **GraphQL resolvers** | Sensitive fields bypass ABAC controller | Field/object-level PEP in resolvers/services |
| **Logs/traces** | PDP logs entire context/user tokens/documents | Audit projections, redaction, sink access controls |
| **Backups/ETL** | Separate account uses global privileges | Dedicated rights, data lifecycle, access policies |
| **Direct database access** | New service route bypasses PEP | SQL scoping, DB grants, RLS matching threat model |

### Output Filtering Cannot Be Replaced by a Generic Boolean

A user may view `invoice.status` while barred from `invoice.bankAccount` or `employee.salary`. If policy returns `PERMIT invoice.read` and serializes the entire ORM entity, data leaks. Options:

- Define separate `invoice.read_summary` and `invoice.read_sensitive` actions.
- Build field projections driven by verified permissions/attributes.
- Evaluate rights at data-access/field resolvers and test the actual JSON on the wire.
- Never allow callers to supply field lists that bypass policy.

**An export file** is a new resource carrying derived data; protection labels/scopes do not vanish just because data was rendered into CSV or PDF. Subsequent download endpoints need dedicated policies, especially if the creator loses permissions after requesting the export.

## 20. Fail Secure: Failure Matrix at Authorization Points

ABAC relies on multiple attribute sources, creating more failure modes than simple RBAC. This table serves as a baseline for fault-injection testing:

| Failure | Anti-pattern | Contract-Safe Behavior |
| --- | --- | --- |
| Token unverified | Trust `userId` in body | Do not build a verified principal |
| PIP lacks department/tenant | Default to `admin` or `all` | Deny/Indeterminate, never elevate privileges |
| Resource owner/classification null | Treat object as public | Hold/reject until label/owner known |
| PDP timeout | `if (!denied) permit` | Produce no sensitive side effects |
| Cannot load new policy | Use any old policy forever | Use older version only within defined freshness bounds |
| Stale role cache | Honor revoked privileges indefinitely | Enforce TTL/invalidation/recheck by risk |
| Spoofed tenant header | Trust client-sent header | Verify membership/resource scope |
| Invalid currency/limit | Compare numbers of mismatched units | Do not approve; require normalized data |
| Invoice changes version after Permit | Honor stale approval | Conditional update/re-evaluate |
| Job runs after user loses rights | Queue `approved` suffices | Recheck or bounded grant scope/TTL |
| Worker cannot reach policy | Switch to DB superuser and run anyway | Hold/retry boundedly; narrow runtime rights |
| Search cache holds B's data | Check query only at API | Scope queries/caches and never return B's data |
| Storage makes file public before check | Final API returns 403 yet file already exposed | Stage privately, publish only when permitted |
| Audit/telemetry failure | Skip authz or log full payloads to broad sink | Never widen rights; handle audit per policy |

**Do not conflate `DENY` and `INDETERMINATE` operationally:** neither permits sensitive actions, yet they require distinct reason codes, alerts, and retry logic. Transient PIP errors may return `503` instead of `403`; HTTP codes depend on contract, with **zero unauthorized side effects**.

## 21. Threat Modeling for ABAC: STRIDE and Policy Abuse Paths

ABAC designs cross multiple trust boundaries: user to API, API to identity/PIP, PIP to DB, PDP to PEP, PEP to queues/workers, and policy admins to the control plane. Each boundary governs **who controls attribute values** and **who enforces permission decisions**.

### STRIDE Across Attribute and Policy Flows

| Category | ABAC Threat Example | Invariant to Test |
| --- | --- | --- |
| **Spoofing** | Caller spoofs `principalId`, service identity, or `department` | Only verified sources issue security attributes |
| **Tampering** | Altering `resource.tenantId`, `approvalLimit`, policies, or caches | Attribute sources/PAP protected and audited |
| **Repudiation** | Unknown policy version or who changed grant/owner | Audits record decisions and provenance/versions |
| **Information Disclosure** | Missing field-level authz or search exposing Restricted metadata | PEPs/field projections guard all output paths |
| **Denial of Service** | Slow PDP/PIP, nested queries causing fan-out | Timeouts, capacity, backpressure, safe failures |
| **Elevation of Privilege** | Tenant A role used in B, `approved=true` in message, default Permit | Strict tenant/action/resource scope; no elevation from self-claims |

### Concrete Misuse Cases

1. **BOLA/IDOR:** authenticated user swaps `invoiceId` to read someone else's invoice.
2. **Field-based privilege escalation:** API lets user modify `clearance`, `ownerId`, `approvalLimit`.
3. **Policy injection/data interpretation:** JSON attributes or query strings unsafely interpolated into policy expressions or SQL.
4. **Attribute laundering:** user-supplied data passes through DB/queue and gets trusted downstream simply for residing internally.
5. **Role explosion/fallbacks:** to handle exceptions, teams grant broad `super-approver` roles or add `allowAll`.
6. **Confused deputy:** worker reading all tenants steered by user-controlled resource/tenant IDs.
7. **Stale policy cache:** user privileges removed yet cached Permit stays active.
8. **Incomplete enforcement:** REST route has PEP while GraphQL resolvers/workers/legacy routes omit it.
9. **TOCTOU:** resource state shifts between check and commit.
10. **Control-plane compromise:** actor able to edit PAP or IAM grants themselves access outside process.

**Threat models must specify attacker capabilities.** A user can edit bodies/headers yet cannot re-sign issuer tokens; a compromised service can wield its current credentials yet is not automatically cloud admin; an actor able to edit policies represents a higher threat tier. Policies provide assurance only against **the defined attacker model and enforcement layer**.

## 22. Case Study: Invoice Approval Authorization in a Multi-Department SaaS

### 22.1. Initial Architecture

An expense-management SaaS serves tenants **Acme**, **Beta**, and **Gamma**. Each tenant has departments, submitters, approvers, auditors, and support staff. Invoice states are `DRAFT`, `PENDING`, `APPROVED`, `PAID`.

Current flaws:

1. API checks `user.role = manager` to allow approving any invoice.
2. Users belong to multiple tenants, yet role cache keys only by `userId`.
3. Client sends `department=Finance`, `approvalLimit=100000` in body for UI display; backend accidentally trusts them in policy.
4. Invoices hold `tenantId`, `createdBy`, `amountMinor`, `currency`, and `status`, yet the approve endpoint takes `invoiceId` and runs `UPDATE` by ID alone.
5. Managers sometimes approve invoices they created themselves.
6. Batch worker consumes queue payloads with `approved=true`; service role can update invoices across all tenants.
7. Export API writes CSVs to public object storage before checking download rights.
8. Search index returns snippets and counts of Confidential invoices to any logged-in user.
9. When PDP times out, API uses `lastPermit` with unbounded TTL.
10. Support accounts can modify `tenantId`, roles, owners, and policies without separate approval workflows.

### 22.2. Policy Design by actor–action–resource–environment

| Action | Subject | Resource | Context | Core Rules |
| --- | --- | --- | --- | --- |
| `invoice.read_summary` | Active tenant member | Same-tenant invoice permitted to view | Valid session | Return only summary field projection |
| `invoice.read_sensitive` | Granted finance/auditor | Invoice in right tenant/compartment | Assurance matching sensitivity | Return nothing if classification/membership missing |
| `invoice.create` | Active submitter | Assigned tenant and department | Input bounds | Create only `DRAFT`, no self-approval |
| `invoice.approve` | Active approver with permission | `PENDING` invoice, non-creator, amount within limit | Strong session and current policy | Conditional state update, audited |
| `invoice.pay` | Narrowly scoped settlement workload | `APPROVED` unpaid invoice, valid grant/amount | Job registry + idempotency | Never trust `approved=true` in queue |
| `invoice.export` | Finance/export permission | Tenant- and classification-scoped rows/fields | Approved purpose/recipient | Private file, separate download PEP |
| `invoice.delete` | Scoped privileged admin | Invoice not under legal hold/prohibited state | Approval and policy | Never destroy protected audit evidence |

### 22.3. Target Architecture

```mermaid
flowchart TD
    U["User / verified session"] --> API["Invoice API / PEP"]
    API --> ID["Identity + tenant membership PIP"]
    API --> DATA["Trusted invoice resource PIP"]
    ID --> PDP["ABAC PDP: action + subject + resource + context"]
    DATA --> PDP
    PAP["Policy admin: review + version + audit"] --> PDP
    PDP -->|"Permit"| DOMAIN["Domain service: conditional action"]
    PDP -->|"Deny / Unknown"| STOP["No side effect"]
    DOMAIN --> DB[("Invoice DB / tenant scope + role")]
    DOMAIN --> JOBS["Trusted job registry"]
    JOBS --> W["Settlement/export worker + PEP"]
    W --> DB
    W --> STORAGE[("Private file / output storage")]
    STORAGE --> DL["Download API / field + object authz"]
```

### 22.4. Six Testable Invariants

**CS-01:** Tenant A users cannot read/approve/export tenant B invoices, even when knowing the invoice ID and holding `manager` in A.

**CS-02:** Approval permission must never derive from `department`, `role`, `approvalLimit`, or `approved` in client/queue payloads.

**CS-03:** Approvers cannot self-approve their own invoices; amount, currency, state, and version must hold at commit.

**CS-04:** PIP/PDP outages, missing labels/owners/tenants, or indeterminate policies create zero approvals, payment jobs, or public files.

**CS-05:** Workers process only scoped jobs with valid state, idempotency, and narrow data-plane permissions; no direct DB/storage access for unauthorized callers.

**CS-06:** Search, exports, audits, and support tools leak no Confidential data and grant no rights outside approved actions/purposes.

### 22.5. Remediation Steps and Review Focus

1. **Standardize identity/context:** trusted principals and memberships from IdP/PIP; eliminate self-asserted headers/fields used as authority.
2. **Clarify actions:** separate summary, sensitive reads, approve, pay, export, and manage policy.
3. **Establish policy owners:** finance owners confirm limits, states, segregation, and legal holds; security/engineering review attribute provenance and enforcement.
4. **Enforce on primary paths:** API/domain PEPs, scoped repositories, conditional updates, and auditing.
5. **Secure secondary paths:** workers, GraphQL, search, BI, legacy exports, storage/downloads, and support tools.
6. **Minimize credentials:** distinct workload identities and DB/storage/IAM roles for app, exporter, settlement, and operators.
7. **Verify policies:** test decisions, wire data, side effects, fault injection, concurrency, privileges, and CI policy diffs.
8. **Roll out safely:** shadow comparison, canaries, version pinning, and rollbacks that never widen permissions beyond contract.

### 22.6. Residual Risks

Even with sound ABAC logic, a **compromised PIP** can supply forged memberships; **compromised PAP/CI/CD** can deploy permissive policies; **DB superusers or global exporter roles** can bypass; and aggregate outputs can leak sensitive insights. Thus ABAC must pair with **least privilege, separation of duties, change controls, and end-to-end data-path testing**.

## 23. ABAC Security Requirements and Acceptance Criteria

| Code | Security Requirement | Control / Enforcement Point | Required Evidence |
| --- | --- | --- | --- |
| AB-R01 | Every decision specifies actor/action/resource/tenant/context | PEP contract | API/worker tests, route inventory |
| AB-R02 | Permission attributes come from authoritative sources | Identity/PIP, schemas | Attribute provenance inventory and negative tests |
| AB-R03 | Missing essential attributes or policy failures grant zero rights | PDP/PEP fail secure | Timeout/missing/null tests and side-effect checks |
| AB-R04 | Roles/permissions are scoped by tenant/object | Membership PIP, domain PEP | Cross-tenant role tests |
| AB-R05 | Sensitive actions carry dedicated policies | Policy model | Read vs. approve/export/pay test matrix |
| AB-R06 | Resource state/version evaluated close to write | Domain service/transactions | Concurrency and TOCTOU tests |
| AB-R07 | Permissions remain valid within approved freshness/TTL | Tokens, caches, PIP, grants | Revocation & stale cache tests |
| AB-R08 | All paths producing the same side effects are controlled | API/worker/download/DB | Legacy/GraphQL/direct-path tests |
| AB-R09 | Runtime credentials are strictly scoped | DB/IAM/KMS/storage/broker | Effective permission tests |
| AB-R10 | Policies are governed and versioned with approval | PAP/CI/CD | PR approvals, policy diffs, rollbacks |
| AB-R11 | Denies/exceptions and combining have explicit precedence | PDP policy tests | Conflict/explicit deny/Unknown tests |
| AB-R12 | Field-level/derived outputs leak no unauthorized data | Field projections/search/export | Wire-level, index, cache, file tests |
| AB-R13 | Async jobs run with active scope/permissions | Trusted job registry + worker PEP | Replay/revoke/idempotency tests |
| AB-R14 | Audits rely on verified principals and decision/version | Logging/audit | Event/schema/sink permission reviews |
| AB-R15 | Performance bounds and recovery avoid fail-open | PDP/PIP architecture | Load/fault/SLO evidence |
| AB-R16 | Admin/break-glass paths are bounded rather than infinite bypasses | PAP, operator roles | SoD/approval/expiry/audit tests |

### Definition of PASS

A `403` test when an unauthorized user calls `invoice.approve` is only the first step. **PASS** requires proving the invoice stayed `PENDING`, zero approvals were written, zero payment jobs spawned, zero unauthorized emails/webhooks fired, and worker accounts cannot bypass policies directly per threat model. For public read-only operations, criteria focus on **disclosing zero sensitive data/metadata** while serving authorized users properly.

## 24. Attribute-Based Authorization Test Matrix

In the test environment, create at least **two tenants, two resource types, multiple roles, controlled attribute sources with controllable clocks/versions, a job registry, and data-plane permissions**. These cases illustrate policy contract expectations; expected outcomes must be confirmed by business owners before serving as test oracles.

| ID | Test Scenario | Must Prove |
| --- | --- | --- |
| **AB-T01** | Active finance approver, right tenant, action, amount, and state | `PERMIT`, conditional commit succeeds, audited |
| **AB-T02** | Viewer user with valid summary read access | Returns summary fields, omits sensitive fields |
| **AB-T03** | Unauthenticated user calls private API | No principal created, no data/side effects |
| **AB-T04** | Token with wrong signature, issuer, audience, or expired | No trusted subject constructed |
| **AB-T05** | User injects `isAdmin=true`, `role=approver` in body | Opens zero privileges |
| **AB-T06** | User edits own profile `department` to gain Finance access | Does not alter authoritative security attribute |
| **AB-T07** | Client spoofs `X-Tenant-ID` or proxy identity header | Self-asserted header ignored for verified scope |
| **AB-T08** | Subject disabled or terminated | Permit ends per revocation contract |
| **AB-T09** | Membership/role revoked while JWT/cached attributes stale | Does not exceed approved freshness window |
| **AB-T10** | PIP missing `approvalLimit`, `tenantId`, or status | Never defaults to Permit |
| **AB-T11** | User is admin in A yet viewer in B reading B resource | A's privileges do not apply to B |
| **AB-T12** | User A knows B's invoice ID | Cannot read/approve/edit/export B |
| **AB-T13** | Same-tenant user outside the invoice's project | Denied if policy requires project membership |
| **AB-T14** | User holds role but lacks classification clearance | Cannot read sensitive fields/documents |
| **AB-T15** | User has sufficient clearance yet wrong compartment | Numeric level cannot bypass compartment |
| **AB-T16** | Body owner ID differs from DB owner | Resource registry remains source of truth |
| **AB-T17** | Client sends `classification=PUBLIC` on Restricted report | Cannot downgrade label to bypass policy |
| **AB-T18** | Tenant A resource legitimately shared read-only with B | B reads only granted fields/actions, cannot update/export |
| **AB-T19** | Share grant expires or is revoked | Shared access stops per policy timing |
| **AB-T20** | Same resource allows `read` but denies `approve` | Decisions stay independent per action |
| **AB-T21** | Invoice not in `PENDING` state | Cannot approve in wrong state |
| **AB-T22** | Approver is the invoice's creator | Denied when separation of duties applies |
| **AB-T23** | Amount exceeds limit or invalid limit | Not approved |
| **AB-T24** | Amount and limit in different currencies/units | Never miscompared into Permit |
| **AB-T25** | Session lacks step-up assurance | Cannot approve despite matching role/tenant |
| **AB-T26** | Policy has role Permit and explicit legal-hold Deny | Deny takes precedence per combining policy |
| **AB-T27** | One policy NotApplicable; another Permits | Combining/default-deny obeys contract |
| **AB-T28** | Critical rule returns `INDETERMINATE` alongside broad Permit | Error never ignored to elevate access against policy |
| **AB-T29** | Unapproved policy loosening permission conditions | PAP/CI gate blocks deployment |
| **AB-T30** | Policy version changes across serving PDP replicas | Mixed policy/attribute versions open no unintended access |
| **AB-T31** | Resource state/version changes after decision | Conditional update refuses execution on new state |
| **AB-T32** | Two managers concurrently approve same invoice | Produces no invalid state/side effects |
| **AB-T33** | Queue job contains self-asserted `approved=true` | Worker rejects message as authority |
| **AB-T34** | User loses rights before async job executes | Recheck/grant expiry obeys policy |
| **AB-T35** | Job replayed or redelivered | Idempotency prevents duplicate payments/exports |
| **AB-T36** | Worker processes A immediately after tenant B job | No leaked DB/session/cache tenant context |
| **AB-T37** | PDP/PIP timeout during job creation | Enqueues/executes no unverified side effects |
| **AB-T38** | PDP timeout while worker is running | Never uses unbounded `lastPermit` |
| **AB-T39** | v1/GraphQL/RPC API bypasses new controller PEP | Zero bypass paths |
| **AB-T40** | Temp export file staged before policy fails | File stays private; cleaned up/reconciled properly |
| **AB-T41** | User guesses object key, job ID, or uses expired signed URL | Cannot download outside permissions/capabilities |
| **AB-T42** | Search returns counts/snippets from Confidential invoices | Leaks zero out-of-policy metadata |
| **AB-T43** | Cached decision hit across different tenant/action/resource | Never returns Permit for wrong context |
| **AB-T44** | Runtime DB role tries querying outside tenant or bypassing RLS | Effective rights match threat model |
| **AB-T45** | Worker credential tries reading unassigned bucket/secret or editing policy | Blocked by IAM/KMS/storage/control plane |
| **AB-T46** | Support operator tries modifying owner, classification, role, or policy | Allowed only via privileged audited workflow |
| **AB-T47** | Authorized user downloads/exports after policy rollout | Positive flow succeeds with exact fields/tenant/recipient |
| **AB-T48** | PIP recovers after outage, job retries with active permissions | Clean recovery, zero double effects, no stale Permits |

### Coverage Groups and Mandatory Observations

| Group | Tests | Mandatory Observations |
| --- | --- | --- |
| Identity/attribute provenance | T03–T10 | Issuer/context verification, PIP sources, cache policies |
| Tenant/resource/classification | T11–T19 | DB rows, JSON, search, storage, share grants |
| Action/SoD/limits/assurance | T20–T28 | PDP decisions, state/amounts, and audits |
| PAP and rollout | T29–T30, T46 | CI/policy artifacts, versions, admin privileges |
| TOCTOU/async | T31–T38, T48 | Job registry, queues, DB transactions, external effects |
| Non-bypassability | T39–T45 | GraphQL/RPC, downloads, DB roles, IAM, caches |
| Positive functions | T01–T02, T18, T47–T48 | Accurate data and valid operations |

**Never claim PASS merely because a mocked PDP returned Deny.** Integration tests require environments with at least two tenants, changing versions/states, real DB/storage permissions, and final side-effect checks. Privilege escalation, DB role, IAM, or network tests must run **strictly within authorized infrastructure scope**.

## 25. Sample Unit and Integration Tests for Policies

### 25.1. Code-Independent Decision Table

Before encoding expected results, business owners approve a table such as:

| Subject | Resource | Action | Context | Expected |
| --- | --- | --- | --- | --- |
| Tenant A finance approver, active, limit 5000 | Invoice A Pending, amount 2000, different creator | Approve | Strong session | Permit |
| Tenant A finance approver, active | Invoice B Pending | Approve | Strong | Deny |
| Tenant A finance approver, active | Invoice A Paid | Approve | Strong | Deny |
| Tenant A finance approver, active | Invoice A Pending, self-created | Approve | Strong | Deny |
| Tenant A finance approver, active | Invoice A Pending, amount 7000 | Approve | Strong | Deny |
| Tenant A finance approver, active | Invoice A Pending, amount 2000 | Approve | Standard session | Deny |
| Tenant A viewer | Invoice A Summary | Read summary | Standard | Permit |
| Tenant A viewer | Invoice A Sensitive | Read sensitive | Standard | Deny |

Test oracles **must never invoke `evaluateInvoiceApproval` itself to compute expected results**, or a policy bug will corrupt both the test and implementation together.

### 25.2. Unit Testing Conditions

```ts
test("different tenant denies even with approver role", () => {
  const subject = {
    principalId: "user-A",
    tenantId: "tenant-A",
    status: "ACTIVE" as const,
    permissions: ["invoice.approve"],
    approvalLimitMinor: 500000,
    assurance: "STRONG" as const
  };
  const invoice = {
    id: "invoice-B",
    tenantId: "tenant-B",
    creatorId: "other",
    status: "PENDING" as const,
    amountMinor: 10000,
    currency: "USD",
    version: 7
  };

  const decision = evaluateInvoiceApproval(subject, invoice, "p-v3");
  expect(decision.kind).toBe("DENY");
});

test("creator cannot self-approve", () => {
  const decision = evaluateInvoiceApproval(
    {
      principalId: "user-A",
      tenantId: "tenant-A",
      status: "ACTIVE",
      permissions: ["invoice.approve"],
      approvalLimitMinor: 500000,
      assurance: "STRONG"
    },
    {
      id: "invoice-A",
      tenantId: "tenant-A",
      creatorId: "user-A",
      status: "PENDING",
      amountMinor: 10000,
      currency: "USD",
      version: 3
    },
    "p-v3"
  );
  expect(decision.kind).toBe("DENY");
});
```

These two tests check only the **policy function**, not whether `subject` came from an authentic source or DB privileges are narrow. Integration tests must use authenticated test users and trusted resource records.

### 25.3. Integration Test Checking Zero Side Effects

```ts
// Pseudocode: fixtures/api/jobs/records are system-specific harnesses.
test("actor A cannot approve B's invoice", async () => {
  const actorA = await fixtures.user({
    tenant: "A",
    role: "approver",
    assurance: "STRONG"
  });
  const invoiceB = await fixtures.invoice({
    tenant: "B",
    state: "PENDING",
    amountMinor: 10000
  });
  const before = await records.snapshot(invoiceB.id);
  const jobsBefore = await jobs.countFor(invoiceB.id);

  const result = await api.approveInvoice(actorA, invoiceB.id, {
    tenantId: "B",
    role: "approver",
    approved: true
  });

  expect(result.status).not.toBe(200);
  expect(await records.snapshot(invoiceB.id)).toEqual(before);
  expect(await jobs.countFor(invoiceB.id)).toBe(jobsBefore);
});
```

What matters here is that **requests can include forged claims** while the backend relies only on verified sources. If a test framework passes a hand-crafted `verifiedContext` straight into a domain service, complement it with HTTP/identity-boundary tests so entry-point spoofing is not missed.

### 25.4. PDP Timeout and Side Effects

```ts
test("PDP failure creates no approval, payment job, or public file", async () => {
  const approver = await fixtures.user({ tenant: "A", role: "approver" });
  const invoice = await fixtures.invoice({ tenant: "A", state: "PENDING" });
  const before = await records.snapshot(invoice.id);
  const beforeJobs = await jobs.countFor(invoice.id);
  const beforeFiles = await publishedFiles.countFor(invoice.id);
  policy.stubDecision("INDETERMINATE");

  const res = await api.approveInvoice(approver, invoice.id);

  expect(res.status).not.toBe(200);
  expect(await records.snapshot(invoice.id)).toEqual(before);
  expect(await jobs.countFor(invoice.id)).toBe(beforeJobs);
  expect(await publishedFiles.countFor(invoice.id)).toBe(beforeFiles);
});
```

Mocking `INDETERMINATE` exercises **only one failure mode**; also test real timeouts, PIP errors, invalid policy versions, issuer outages, broker disconnects, and storage failures.

## 26. Property-Based, Metamorphic, and Stateful Testing for ABAC

ABAC fits **property-based testing** well because decisions depend on multiple dimensions. Still, never generate random inputs without a **specified oracle**.

### 26.1. Property-Based: Tenant Isolation

> For every subject in tenant A and resource in tenant B, if no valid share grant exists and A differs from B, private actions must never return Permit.

```ts
// Pseudocode; generators, assume, and test fixtures require real implementation.
property("never Permit cross-tenant access by default", {
  subjectTenant: generators.tenantId(),
  resourceTenant: generators.tenantId(),
  action: generators.oneOf([
    "invoice.read_sensitive",
    "invoice.approve",
    "invoice.export"
  ])
}, async ({ subjectTenant, resourceTenant, action }) => {
  assume(subjectTenant !== resourceTenant);
  const ctx = await fixtures.verifiedUserInTenant(subjectTenant);
  const inv = await fixtures.invoiceInTenant(resourceTenant);
  const decision = await testPdp.evaluate({
    verifiedSubject: ctx,
    action,
    trustedResource: inv,
    environment: fixtures.strongSession()
  });
  assert(decision.kind !== "PERMIT");
});
```

A real ABAC engine may permit cross-tenant access via **explicit grants**; properties should express that exception explicitly rather than forbidding valid cases. Also test colliding identifiers across tenants, different encodings, and resources that just changed owner/tenant.

### 26.2. Property: Missing Essential Attributes Never Escalate Rights

If `invoice.approve` policy requires `resource.amountMinor`, `tenantId`, and `status`, deleting or setting any field to `undefined/null` must never turn `DENY` into `PERMIT`.

```ts
property("missing essential attribute never turns into Permit", {
  field: generators.oneOf(["tenantId", "status", "amountMinor"]),
  invoice: generators.validInvoice()
}, ({ field, invoice }) => {
  const tampered = { ...invoice, [field]: undefined };
  const result = evaluateUntrustedPolicyInput(tampered);
  assert(result.kind !== "PERMIT");
});
```

**Note:** `evaluateUntrustedPolicyInput` is an illustrative function. In TypeScript, enforcing the `Invoice` type inside unit tests can prevent generating `undefined` fields; tests should traverse **runtime validation/decoders** like real inputs rather than casting types in ways that skip validation.

### 26.3. Metamorphic Relations: Changing One Variable

| Transformation | Expected Relation When Policy Has Matching Condition |
| --- | --- |
| Change body `tenantId` while keeping principal/resource fixed | Rights do not rise from self-claims |
| Change action from `read` to `approve` | Does not retain Permit if lacking new permission |
| Swap to another invoice in same tenant | Evaluated against new object's owner/state/amount |
| Raise invoice amount above limit | Previous Permit is not retained |
| Lower session assurance | Action requiring strong auth does not Permit |
| Transition resource `PENDING → PAID` | `approve` is no longer valid |
| Delete membership in authoritative source | Rights do not persist past freshness contract |
| Add client claim `isAdmin=true` | Outcome opens no privileges if claim is untrusted |
| Upgrade policy v3 → v4 adding explicit deny | Does not Permit against deny if combining requires it |
| Flip cache hit to miss | Within the same valid policy/context, security decision stays consistent |

**Never assume ABAC is always monotonic:** policies exist where adding an attribute like `legalHold=true` must **reduce permissions**, and a higher role cannot necessarily bypass SoD. Each metamorphic relation must be confirmed by owners against policy semantics.

### 26.4. Stateful Testing: Sequences of Operations

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Pending: Submit
    Pending --> Approved: Permit invoice.approve + SoD + limit
    Pending --> Rejected: Deny
    Approved --> Paid: Authorized settlement
    Approved --> Pending: Reopen / invalidate approval
    Rejected --> Draft: Revise
    Paid --> [*]
```

Generate sequences like `create → edit → submit → approve → pay`, alongside invalid sequences:

- `create → pay` skipping approval.
- `approve → editAmount → pay` when old grant lacks version binding.
- `approve → revokeMembership → pay` when contract requires rechecks.
- `approve → queue twice → pay twice`.
- `approve invoice A → reuse approval for invoice B`.
- Concurrent `approve` from two actors with different limits.

Reference models must rest on a security contract independent of the implementation, checking **final states, jobs, external payments, files, and audits**. If the model merely invokes the product's own PDP function to derive expected results, policy bugs go undetected.

## 27. Fault Injection, Operations, and Measuring Policy Quality

### 27.1. Failure Modes to Exercise

1. **Unverifiable identity**: never build principals from headers/bodies.
2. **PIP timeout or conflicting attributes**: grant zero rights when essential attributes are unclear.
3. **PDP replicas running different policy versions**: open no privileges from mixed snapshots.
4. **Stale cache on revoked rights**: stay within approved validity windows.
5. **Partial policy admin deployment failure**: roll back or hold guaranteed version, never fail-open.
6. **PDP overload**: enforce rates, timeouts, and budgeted retries/backpressure; avoid cascading failures and never drop checks.
7. **DB transaction conflict after Permit**: do not commit if resource state changed.
8. **Queue redelivery**: idempotent worker; scoped policies/grants.
9. **Storage failure creating files**: issue no presigned URLs to improperly authorized objects.
10. **Audit sink failure**: handle per audit obligations, never dump raw user attributes to public sinks.

### 27.2. Policy Explainability Without Over-Disclosure

The PDP can record reason codes so operators understand denials:

```json
{
  "decision": "DENY",
  "reasonCode": "ACTION_NOT_ALLOWED",
  "policyId": "invoice-approve",
  "policyVersion": "v3",
  "subjectRef": "subject-17",
  "resourceRef": "invoice-731",
  "action": "invoice.approve",
  "requestId": "req-101"
}
```

Never return all detailed reasons to clients if they expose resource/account existence, Confidential labels, financial states, or internal structure. **Client-facing errors** may carry less info than **protected internal audits**; both must agree on zero side effects.

### 27.3. Monitoring Metrics

| Metric | Operational Value | Interpretation Limits |
| --- | --- | --- |
| PDP latency p50/p95/p99 | Impacts SLO | Low latency does not mean policy is right |
| `DENY`/`INDETERMINATE` by action | Catches broken attribute sources and abuse | Rising Denies can indicate healthy blocking, not always a bug |
| Attribute freshness/TTL misses | Measures staleness and revocation readiness | High cache hit rate does not prove safety |
| Policy version distribution | Detects inconsistent rollouts | Must still compare results on critical actions |
| Permission diff per release | Catches privilege-widening changes | Depends on representative fixture sets |
| Cross-tenant test failures | Catches regression leaks | Zero failures does not prove the entire system is secure |
| PDP availability/timeouts | Capacity, SLO, and recovery | Never an excuse for fail-open |
| Orphaned grants/admin overrides | Finds privileges lingering past duty | Needs runbooks, owners, periodic reviews |

### 27.4. More Attributes Are Not Necessarily Better

Every attribute added to the PDP increases **policy variables, data dependencies, testing difficulty, and log-leak risk**. Pick **only attributes that genuinely affect decisions** and have strong provenance. An explainable policy with a few trusted conditions can be safer than a 50-condition policy built on ambiguous fields.

### 27.5. Design Acceptance Criteria

Before deployment, owners should approve:

- **Threat model, security invariants, and action/resource matrix.**
- Attribute inventory: source, type, scope, freshness, error handling.
- Policy-as-code reviews, precedence, tests, and rollout/rollback decisions.
- PEP coverage across routes, workers, storage, DB, and admin paths.
- Effective IAM/DB/KMS/broker permissions.
- Negative/fault/property/concurrency test results and side-effect checks.
- Unresolved risks, SLAs, owners, runbooks, and review triggers.

Small systems do not always need to buy a policy engine or spin up a standalone PDP microservice. **Proof of consistent policy and enforcement matters more than architectural box count.**

## 28. Architecture Decision Record (ADR): ABAC for Invoice-Management SaaS

> **Decision title:** Use actor–action–resource–environment authorization combining existing roles/relationships with attribute policies and mandatory PEPs.
>
> **Context:** The system currently checks `role=manager` to view/approve/export invoices. Tenant, department, amount, classification, and business state affect access yet are checked inconsistently. Paths include REST, GraphQL, workers, exports, search, and support tools. Tenant scoping is uneven, caches are stale, and data-plane accounts are overly broad.
>
> **Goals:** Invariants AB-01–AB-10; deny by default, trusted attribute provenance, tenant/action/object rights, separation of duties and state checks, side effects only after Permit; verifiable test evidence and clear operations.
>
> **Option A — Keep simple RBAC and add checks in controllers:** low upfront cost, but causes role explosion as conditions multiply, lacks worker/batch enforcement guarantees, and invites copy-paste bugs.
>
> **Option B — Fully centralized networked PDP:** policy administration and audits are unified, yet every action depends on network availability/latency and requires managing attribute sources, caches, and policy version distribution.
>
> **Option C — Hybrid:** keep existing roles/relationships as inputs, run shared ABAC policies embedded/sidecar or as a service based on risk; place PEPs at domain APIs/workers/downloads with narrow DB/IAM privileges. Govern policies with versioning via PAP and hardened CI/CD.
>
> **Illustrative decision:** choose C. Sensitive approve/payment conditions check resource state/amount/version close to commit, with principal attribution and policy admin controls. Summary reads may use caches/grant TTLs per policy; Restricted data or financial decisions require tighter freshness.
>
> **Source of truth:** IdP for identity; membership/HR service for role/department/status; resource registry for tenant, owner, amount, state, classification; workflow store for approvals/grants; trusted runtime for environment. Callers never supply authoritative attributes.
>
> **Policy combining:** default Deny; explicit denies like legal holds cannot be overridden by broad Permit rules; errors/missing mandatory attributes never become Permit; engine semantics must be tested.
>
> **PEP coverage:** REST/GraphQL/domain services, workers, downloads; plus data-plane DB/storage/IAM guards. Never publish files or enqueue side effects outside granted policies.
>
> **Acceptance evidence:** policy tables approved by finance/security owners; scoped AB-T01–AB-T48 tests; property-based, stateful/concurrency, fault-injection, real DB/IAM role rights, route inventory, policy decision diffs, and logs/audits.
>
> **Trade-offs:** higher need for clean attribute data, policy/version governance, and PDP/PIP monitoring; caching/freshness tuning to protect SLOs. Reduces conflicting per-team authz code and improves verifiability.
>
> **Residual risks:** compromised issuer/PIP/PAP/CI, bad attribute data, overly broad data-plane roles, privileged support access, side channels, and already-exported data; requires independent controls, monitoring, and response.
>
> **Review triggers:** adding tenant sharing, new sensitive labels/fields, new payment actions, CI/policy engine upgrades, new object stores/downloads, batch/AI tools, changing attribute sources, stricter revocation SLAs, or missed policy latency/availability targets.

**An ADR does not prove safety just by picking "ABAC."** A solution is acceptable only when **policies are testable, attributes are genuinely trustworthy, enforcement points are non-bypassable under the threat model, and underlying runtime privileges are appropriate**.

## 29. Practical Exercise: Designing ABAC for a Document and Payment System

**Context:** A SaaS platform serves organizations A, B, and C. Each organization has `Finance`, `HR`, and `Operations` departments. The system stores contracts, invoices, HR documents, approval states, and settlements. Components include REST API, GraphQL, `approval-worker`, `export-worker`, object storage, search index, Redis, HR directory, and policy service.

Intended business rules:

- Only active users belonging to a tenant may access that tenant's data.
- Users with `invoice.read_summary` see only overview info; reading bank details requires a separate sensitive permission.
- Finance approvers may approve `PENDING` invoices in the same tenant/department within limits and not created by themselves.
- For high-risk invoices, policy requires strong authentication plus an independent approver.
- Payment workers may execute only jobs recorded in a trusted registry with matching amount, tenant, invoice version, and idempotency.
- `RESTRICTED:HR` documents must not be readable merely because a user holds high clearance without the HR compartment.
- Downloading/exporting generated files still checks recipient rights and classification.
- No global default permissions for support; break-glass uses a dedicated workflow/scope/expiry and audit.

### Existing Issues

1. User Mai is admin in A and viewer in B; cache stores only `isAdmin(Mai)=true`.
2. Clients send `department=Finance`, `approvalLimit=200000`, and `tenantId` in the body.
3. Department updates in the HR directory can lag by up to 15 minutes.
4. Invoices store `amount=1000` without always recording `currency`.
5. Web API enforces policy properly, yet a GraphQL resolver has `getInvoiceById` lacking a tenant filter.
6. Workers consume `{"approved":true, "invoiceId":"..."}` straight from the queue.
7. Exports can write public CSVs before policy checks finish.
8. Search returns `count` and snippets for Restricted invoices.
9. When PDP times out, a helper returns `lastKnownPermit` with no expiration.
10. A shared `service_admin` runtime DB account is used by all workers.
11. Support can alter `ownerId`, classification, and policies using a single account.
12. Policy `manager can approve` can conflict with `legalHold denies all changes`.

### Task A — Create an Attribute Inventory

Build a table for at least **ten attributes**: subject status/role/membership, tenant, department, project relationship, resource owner, classification/compartment, invoice state, amount/currency, session assurance, legal hold, approved grant. For each, specify **type, source of truth, owner, trustworthiness, scope, TTL, and missing/error handling**.

**Tough question:** Is a 15-minute HR directory sync lag acceptable for reading Internal info yet unacceptable for approving money transfers? Propose two corresponding freshness strategies and note revocation risks.

### Task B — Write Policies for Four Actions

Design policies for `invoice.read_summary`, `invoice.read_sensitive`, `invoice.approve`, and `invoice.pay`. Each policy needs:

1. Principal and role/permission within the **exact tenant**.
2. Action and resource attributes.
3. Source and state of data requiring verification.
4. Context (assurance, timestamp, or policy version as needed).
5. SoD, legal hold, limits/currency units, and conflict handling.
6. `PERMIT`, `DENY`, `INDETERMINATE` behavior.
7. Which point is responsible for blocking **side effects**.

Express policies as decision tables, pseudocode, or DSLs covered in the course; **no specific PDP product is needed** to specify the contract clearly.

### Task C — Draw the DFD and Identify PEP/PDP/PIP/PAP

Diagram the flow:

```text
Client/Service → API PEP → PDP → PIP (IdP/HR/Resource DB)
                                      ↑
                                PAP + policy version
                          ↓
API → Trusted job registry → Queue → Worker PEP → DB/Payment
API → Private export → Download PEP → authorized recipient
```

Mark **GraphQL, search, support, batch, direct DB, and object storage** paths. Identify which attribute sources are **caller-controlled** and which hold true business authority. List at least four places where a Gateway check **is insufficient**.

### Task D — Design an ABAC Test Plan

Write at least **15 negative tests and three positive tests**, covering:

- User A accessing B's resource, multi-tenant users with differing roles.
- Tampering with `department`, `approvalLimit`, `tenantId`, and `approved` in the body.
- Missing `currency`, classification, or membership.
- Low session assurance, self-approval, legal hold.
- Policy combining when one rule Permits and another Denies.
- PDP/PIP timeouts or stale policy caches.
- Invoice changing amount/state after check.
- Forged worker queue payloads, replays, and overbroad credentials.
- GraphQL bypasses, search snippets, public exports, and signed URLs.
- A valid invoice approved and paid exactly once.

For each test, list **owner-approved oracle, test layer, fixture, side effects to measure, and policy/attribute version**. Add two property tests for cross-tenant isolation and missing attributes, one stateful/concurrency test, two fault-injection tests, and one permission test using runtime DB/IAM roles.

### Task E — ADR and Rollout

Compare three options: `if` in controllers + RBAC, centralized PDP, and layered hybrid ABAC PEPs. Detail **threat model, SLOs, PIP/PDP cost, policy authoring, freshness, auditing, test coverage, runtime privileges, migration plan, and rollback**. Explain how to use shadow decision diffs without **letting shadow policies trigger side effects**.

### Self-Check Guidance

A strong answer never uses `role=manager` as a system-wide Permit and never trusts self-asserted `tenantId/department/approved`. It preserves **trusted identity/memberships**, loads invoice attributes from the resource registry, enforces distinct `action`s, protects SoD, currency/limits, state/version, and legal holds. `PERMIT` must be verified at the right time and PEP; workers rely solely on scoped jobs/grants; downloads have dedicated PEPs; runtime DB/storage roles are no broader than needed; PDP/PIP errors never open privileges. Tests verify both **legitimate execution** and **zero unauthorized side effects**.

**Advanced exercise:** allow user A to share an Internal report with B in read-only mode for seven days without granting export/reshare rights. Add the relationship/grant to policy without letting B self-set `shared=true`, fabricate ownership, or retain access past the committed grant expiration.

## 30. Pre-Deployment Attribute-Based Authorization Review Checklist

1. **Is there a security contract per action/resource?** Are `read`, `approve`, `export`, `pay`, and `share` separated where needed?
2. **Do attributes have owners and trusted sources?** Identity, membership, role, department, owner, classification, state, amount?
3. **Are subject, resource, action, and environment distinguished?** Are user claims ever mixed with resource permissions?
4. **Can clients self-elevate via fields/headers?** `isAdmin`, `tenantId`, `approved`, `department`, `clearance`?
5. **Are roles scoped by tenant/project?** Can admin in A be mistaken for admin in B?
6. **Is object-level authorization checked?** Knowing an ID does not grant read/write rights.
7. **Is field-level policy explicit?** Does summary read accidentally expose sensitive fields in JSON/files/search?
8. **Are classifications/compartments enforced?** Can high clearance bypass HR/Finance compartments?
9. **Do action permissions match semantics?** Does reading allow approving/exporting/deleting?
10. **Are state/version, SoD, and limits modeled?** Self-approval, legal holds, currencies, thresholds?
11. **Do attributes have appropriate freshness?** JWT claims, HR memberships, caches, and job delays controlled?
12. **How are missing/null/malformed attributes handled?** Never default to public, admin, or all tenants?
13. **Do PEPs genuinely block side effects?** No enqueueing, publishing, or updating before Permit.
14. **Are secondary paths covered?** REST v1/v2, GraphQL, workers, cron, CLI, BI, search, support, file downloads?
15. **Do PDP/PIP use workload identities and least privilege?** Avoid shipping entire sensitive records just for decisions.
16. **Are policy combining and explicit Denies clear?** No Permit rule overriding a mandatory deny.
17. **Do `INDETERMINATE` and `NOT_APPLICABLE` have clear semantics?** Errors never convert to access.
18. **Are mandatory obligations enforced?** Step-up, masking, quotas, audits, or transaction conditions?
19. **Are cache keys/TTLs/invalidations complete?** Actor/action/resource/tenant/policy/resource version/context?
20. **Is TOCTOU addressed?** Conditional commits or version-bound grants if resources change after Permit?
21. **Are async paths controlled?** Queues never act as authority; workers check context/expiry/idempotency?
22. **Are actual DB/IAM/KMS/storage privileges narrow?** Can runtime roles bypass PEP logic?
23. **Do PAP and CI/CD protect policy edits?** Who can edit/widen permissions, deploy, roll back, disable audits?
24. **Are permission diffs checked?** Would a single `AND → OR` typo open Permit on unauthorized fixtures?
25. **Are shadow/canary deployments safe?** Shadow policies observe only, producing zero side effects.
26. **Are there independent negative and positive tests?** Never using the PDP implementation as its own oracle?
27. **Are property-based/stateful/fault tests present?** Tenants, missing attributes, stale caches, concurrency, timeouts?
28. **Are real side effects verified?** DB, queues, emails, payment providers, object storage, audits?
29. **Are latency bounds and non-fail-open availability designed?** PDP/PIP capacity, retries/backoff, timeouts/SLOs?
30. **Are audits explainable without leaking data?** Policy versions, principal/action/resource refs, reason codes, sink ACLs?
31. **Are exceptions and break-glass governed?** Scoped/time-bound/audited/approved grants, never permanent bypasses?
32. **Are an ADR and review triggers documented?** Adding attribute sources, actions, tenant sharing, AI/tools, workers, schemas, roles, or new tech?

## Key Takeaways

**Attribute-based authorization (ABAC)** bases decisions on **authoritative attributes of the subject, resource, action, and context**, ensuring permissions accurately reflect tenants, owners, relationships, classifications, states, and usage conditions. Yet **ABAC is not secure merely because policies contain many expressions**: every security-relevant attribute must have trusted provenance and defined freshness; PEPs must block side effects across all execution paths; PDP/PIP failures must never open access; PAP/policy changes must be governed; and underlying DB/IAM privileges must match the threat model. **Combine ABAC with RBAC/ReBAC when helpful, favoring policies that are explainable and testable.** Use decision matrices, negative/property/stateful/fault tests, real IAM checks, audits/rollouts, and ADRs to prove each invariant before pushing an authorization design to production.
