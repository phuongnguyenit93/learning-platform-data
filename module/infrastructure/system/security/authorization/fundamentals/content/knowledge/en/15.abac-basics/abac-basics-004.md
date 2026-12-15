# Action attribute: attributes of actions in ABAC

Lan is an analyst in tenant A. Lan is allowed to view revenue report R-17 in the UI. After reading it, Lan calls an API to **export the entire report to CSV**. If the server only checks that Lan “has access to the report,” the export operation might be allowed even though policy requires additional authentication and an approved export purpose.

The issue lies in the **action**: `report.read` and `report.export` are **two distinct actions** with different impact levels and control requirements. In the **Attribute-Based Access Control (ABAC)** model, policies can evaluate **action attributes** alongside subject, resource, and context attributes.

This lesson answers four questions:

1. **What is an action attribute?** How does it differ from an action name, HTTP method, and resource attributes?
2. **How does the action affect Permit/Deny decisions?** For example, when reading, updating, approving, sharing, and exporting data.
3. **Who determines the action and its attributes?** How do we prevent clients from spoofing a less sensitive action?
4. **How are they enforced on the server and tested?** So that every endpoint, job, and query complies with policy.

## 1. Action attributes in the ABAC model

An authorization request can be represented by four groups of data:

```text
authorize(
  subject,  // Who is performing the action?
  action,   // Which action is being requested?
  resource, // On which specific resource?
  context   // Under what conditions?
) -> ALLOW | DENY
```

In this model, **action** does not have to be just a string like `"read"` or `"update"`. An organization can model an action as an object with controlled attributes:

```json
{
  "id": "report.export",
  "category": "data_transfer",
  "effect": "disclose_data",
  "riskTier": "high",
  "requiresApprovedPurpose": true,
  "requiresRecentMfa": true
}
```

This is an **application-defined example structure**, not a universal ABAC schema shared across all products. It expresses the business semantics of the action so that policies can apply appropriate conditions.

| Component | Example attributes | Key question |
| --- | --- | --- |
| **Subject** | `id`, `role`, `tenantId`, `teamIds`, account status | Who is it, with what authority and scope? |
| **Action** | `id`, `category`, `effect`, `riskTier`, additional control requirements | **What operation** are they trying to perform? |
| **Resource** | `id`, `tenantId`, `ownerId`, `classification`, `state` | Acting on **which object**? |
| **Context** | Server time, MFA evidence, approved purpose, execution channel | Are the applicable conditions valid? |

**Key distinction:** `resource.classification = "restricted"` is a **resource attribute**, not an action. `action.riskTier = "high"` is an **action attribute**. `context.mfaVerifiedAtMs` is **context evidence**; `action.requiresRecentMfa` is the policy attribute indicating that this type of action requires that evidence.

ABAC lets you combine all attribute groups in a single decision. There is no need to create a separate role for every variant such as `analyst_export_confidential_with_mfa`.

### Action names and action attributes

There are two common ways to express actions:

- **Action identifier:** `document.read`, `document.update`, `invoice.approve`. A unique name binds permissions to business operations.
- **Action metadata/attributes:** `category=data_transfer`, `mutatesResource=false`, `requiresRecentMfa=true`. Metadata helps policies recognize action groups or required obligations.

Action names alone are often sufficient for small policies. Metadata becomes useful when multiple actions share **clear commonalities**—for example, exporting reports, exporting customer lists, and downloading datasets are all operations that move data outside the system.

However, metadata is an **authoritative part of the policy**, not an attribute callers can choose at will.

## 2. Classifying actions by business consequence

A single resource can support multiple actions. Each action needs a clear name and policy.

| Action | Meaning | Typical consequence | Controls that may be needed |
| --- | --- | --- | --- |
| `report.read` | View a report within granted scope | Discloses data on a screen | Tenant, object, classification, field controls |
| `report.list` | List reports | May expose counts/names/metadata | Filter dataset by permissions before pagination |
| `report.update` | Modify report content | Mutates data state | Update role, state, field allowlist, version |
| `report.approve` | Confirm report per workflow | Transitions state, establishes accountability | Approval authority, no self-approval, version |
| `report.export` | Export report to a file | Creates a portable copy of data | Dedicated export permission, purpose, MFA, audit |
| `report.bulk_export` | Export multiple reports | Discloses large data volume | Bulk action permission, per-resource check, quota |
| `report.share` | Grant access to other recipients | Expands set of accessing principals | Share permission, recipient, scope, and expiration |
| `report.delete` | Delete a report | May cause data loss | Delete permission, state, and recovery safeguards |
| `member.role.assign` | Grant a role to someone else | Expands privileges for another subject | Role-assignment authority, tenant, SoD, audit |

Some names contain verbs resembling HTTP methods, but **their meaning is defined by business logic**. `approve` may look like a state update at the database level, yet it must **not** be treated automatically as a subcase of `update`.

### Read action does not imply export action

A user allowed to read a document may only view certain masked fields or within a time-limited session. Exporting typically produces **a copy that can be saved, sent, and shared outside the system**. Policy may require:

- A separate permission: `report.export`.
- Recent MFA verified according to organizational criteria.
- An approved business purpose.
- Appropriate quotas, sensitivity classification, object scope, and field scope.
- Auditing and data marking/watermarking when releasing the file, if mandated as an obligation.

**Permission to read does not automatically grant permission to export.** If the export action is missing from the policy mapping, the system must **deny by default**, never fall back to read permission.

### Approve action does not imply update action

An employee allowed to edit a draft via `invoice.update` may be prohibited from approving `invoice.approve` on their own invoice. Although both actions may write to the database, they carry **different semantics and controls**:

```text
invoice.update:
  actor is allowed to edit permitted fields
  AND invoice.state == draft

invoice.approve:
  actor has approval authority at the current stage
  AND actor != invoice.submittedBy
  AND invoice.state == submitted
  AND invoice.version matches the reviewed version
```

If an API allows a user to update `state = approved` using `invoice.update` permission, the system has **bypassed the real action**. Therefore, there must also be an allowlist of fields each action is allowed to modify.

## 3. Immutable attributes of an action type vs. per-call parameters

It is essential not to mix **the definition of an action** with **caller-supplied data in an individual request**.

| Data type | Example | Trusted source |
| --- | --- | --- |
| **Action ID** | `report.export` | Route/mutation/job mapping registered on the server |
| **Action metadata** | `riskTier=high`, `requiresRecentMfa=true` | Version-controlled registry or policy |
| **Resource ID** | `R-17` | Client may select the ID; server must load the resource and verify permission |
| **Requested fields** | `["id", "salary"]` | May come from client input, but must be checked against action and field permissions |
| **Batch size** | 200 reports | Computed from validated request items; do not trust `isSmallBatch=true` |
| **Target recipient** | `user-binh` or external email | Validated input checked against share and tenant policies |
| **Purpose** | “Q4 Audit” | Self-declared purpose is insufficient; requires approval/evidence if policy demands it |
| **MFA evidence** | Timestamp of step-up authentication | From server-verified session/token |
| **Resource state** | `submitted` or `approved` | Trusted database/business data source |

Example client payload:

```json
{
  "reportId": "R-17",
  "action": "report.read",
  "exportFormat": "csv",
  "riskTier": "low",
  "mfaPassed": true
}
```

If the handler actually generates a CSV, the action to evaluate is **`report.export`**, regardless of the body claiming `"report.read"`. Likewise, self-declared `riskTier`, `mfaPassed`, and `approvedPurpose` are not authorization evidence.

**Distinction:** an action type may be tagged `supportsBulk=true` in the registry; **the number of records being exported** is a request/context attribute that must be computed or verified after validation. Both data sources affect policy, but they should not be conflated.

## 4. Designing a clear action taxonomy

A consistent action catalog enables RBAC, ABAC, auditing, and APIs to speak the same language.

Example `resource.operation` convention:

```text
report.read
report.list
report.update
report.approve
report.export
report.bulk_export
report.share
report.delete
permission.grant
permission.revoke
policy.update
```

Actions should be named after **business consequences**, not solely URL paths:

- `GET /reports/R-17` → `report.read`.
- `POST /reports/R-17/approve` → `report.approve`.
- `POST /reports/R-17/export` → `report.export`.
- `POST /reports/export-batch` → `report.bulk_export`.
- GraphQL `approveReport(id: ...)` → `report.approve`.
- Background worker generating a file for a user → `report.export` or a specific background action, per the authorization contract.

A system may define a separate `report.download_original` if downloading raw data differs significantly from exporting a filtered view. What matters is **not lumping actions that require different policies under a single generic label** like `manage`.

### Avoid overusing overly broad metadata groupings

For example, `riskTier=high` can be used to require MFA, but it does not replace a specific permission. If a policy only checks `role=manager AND riskTier=high`, a manager might unintentionally be granted **every** high-risk action, including modifying permissions or deleting data.

A tight policy typically checks:

```text
RBAC:       subject.role is authorized for action.id
Object:     subject has action.id permission on the specific resource
ABAC:       tenant, classification, state, and context are valid
Metadata:   if action.requiresRecentMfa then check MFA
            if action.requiresApprovedPurpose then check purpose
Obligation: execute audit/masking/watermarking when policy requires it
```

Group metadata should **add constraints**, never replace action ID checks and resource-level permissions.

## 5. Policy example: same subject and resource, different action

Assume a multi-tenant reporting application:

- Lan is an `analyst` in tenant A, belongs to the Finance team, and is cleared to handle `confidential` reports.
- R-17 belongs to tenant A, Finance team, `confidential` classification, `submitted` state, created by Bình.
- Per RBAC, `analyst` has `report.read` and `report.export`; it does not have `report.approve` or `report.share`.
- `report.export` requires an approved purpose, recent MFA, and an audit obligation.
- `report.approve` is for users with `approver` authority, no self-approval, and only in the appropriate state.
- `report.share` requires a separate role and cannot share with users outside the tenant in the standard flow.

| Subject, resource | Action | Notable conditions | Result |
| --- | --- | --- | --- |
| Lan, R-17 | `report.read` | Correct tenant/team/clearance | **ALLOW** if all other conditions hold |
| Lan, R-17 | `report.export` | No approved purpose yet | **DENY** |
| Lan, R-17 | `report.export` | Approved purpose, fresh MFA | **ALLOW** if audit obligation is fulfilled |
| Lan, R-17 | `report.approve` | Analyst role lacks approve | **DENY** |
| Lan, R-17 | `report.share` | Analyst role lacks share | **DENY** |
| Manager of tenant B, R-17 | `report.read` | Resource belongs to tenant A | **DENY** despite manager role in B |
| Approver A approves self-submitted report | `report.approve` | Violates maker–checker | **DENY** |
| Auditor A exports 1000 records using a Permit for R-17 | `report.bulk_export` | Single-resource Permit does not cover entire batch | **Must not automatically allow** |

Changing **only the action** can flip the decision from Allow to Deny, even when subject, resource, and tenant remain unchanged. This is why the action name must accurately reflect the behavior that will occur.

### Actions and resource state

Some actions are bound to a state machine:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted: report.submit
    submitted --> approved: report.approve
    submitted --> rejected: report.reject
    rejected --> draft: report.revise
    approved --> archived: report.archive
```

The same `report.approve` may be allowed on a `submitted` resource but denied in `draft` or `approved`. Policies must evaluate the **`resource.state` attribute**, never treating a valid action alone as sufficient.

## 6. PDP/PEP: action must originate from actual server behavior

The **Policy Decision Point (PDP)** evaluates the request and returns a decision. The **Policy Enforcement Point (PEP)** is the server-side layer that must enforce the decision before the protected action executes.

```mermaid
flowchart TD
    A["Request: POST /reports/R-17/export"] --> B["Route identifies action.id = report.export"]
    B --> C["Authenticate caller"]
    C --> D["Load membership, report, grants, and trusted context"]
    D --> E["PDP evaluates role + action attrs + tenant + object + ABAC"]
    E --> F{"Final effect?"}
    F -- "DENY / unable to evaluate" --> X["Do not release file / do not execute"]
    F -- "PERMIT" --> G["Verify obligations, expiration, state"]
    G --> H{"Execution conditions met?"}
    H -- "No" --> X
    H -- "Yes" --> I["Generate private file, write mandatory audit"]
    I --> J["Only then release valid export"]
```

A prerequisite is that **the PEP knows exactly which action is running**:

- Router `POST /reports/:id/export` explicitly binds `report.export`.
- GraphQL mutations have equivalent mappings.
- Workers processing an `exportReport` job must verify the subject's export permission or a valid delegation grant.
- `GET /reports` must check `report.list` **and** enforce per-record constraints for every item returned in results.
- Attachment downloads or pre-signed URLs must have appropriate issuance/download controls rather than relying on hard-to-guess URLs.

If new code calls `exportReport()` from a side path without going through the PEP, even a complete policy has no effect. Mandatory enforcement points and bypass-path tests must be designed in.

### HTTP method is only a routing signal

`GET` is typically used for reading, `PATCH` for updating, and `POST` for business operations; however:

- `POST /invoices/:id/approve` executes **`invoice.approve`**.
- `POST /reports/:id/export` might only enqueue a job, yet that job creates a copy of data; the permission to evaluate is **export**, not “POST”.
- `GET /files/:id/download` could expose raw data that the caller is not allowed to see on regular APIs.
- GraphQL can transport multiple operations over a single HTTP URL.

**Never use `req.method === "GET"` as a default justification to grant read access across all resources.**

## 7. TypeScript example: action metadata and ABAC decision

Below is an example for a specific report. The policy combines:

- RBAC to determine which roles are permitted an action.
- Tenant isolation and object scope to restrict accessible reports.
- Clearance and state to protect the resource.
- Action metadata to specify additional controls like MFA and purpose.
- Deny-by-default when the action or attributes cannot be verified.

### Defining a trusted action registry

```ts
type ActionId =
  | "report.read"
  | "report.export"
  | "report.approve"
  | "report.share";

type Role = "viewer" | "analyst" | "approver" | "steward";
type Sensitivity = "internal" | "confidential" | "restricted";

type ActionAttributes = {
  id: ActionId;
  category: "read" | "transfer" | "workflow" | "access_admin";
  riskTier: "standard" | "high";
  requiresRecentMfa: boolean;
  requiresApprovedPurpose: boolean;
};

const ACTIONS: Record<ActionId, ActionAttributes> = {
  "report.read": {
    id: "report.read",
    category: "read",
    riskTier: "standard",
    requiresRecentMfa: false,
    requiresApprovedPurpose: false,
  },
  "report.export": {
    id: "report.export",
    category: "transfer",
    riskTier: "high",
    requiresRecentMfa: true,
    requiresApprovedPurpose: true,
  },
  "report.approve": {
    id: "report.approve",
    category: "workflow",
    riskTier: "high",
    requiresRecentMfa: true,
    requiresApprovedPurpose: false,
  },
  "report.share": {
    id: "report.share",
    category: "access_admin",
    riskTier: "high",
    requiresRecentMfa: true,
    requiresApprovedPurpose: false,
  },
};

const ROLE_ACTIONS: Record<Role, ReadonlySet<ActionId>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
  approver: new Set(["report.read", "report.approve"]),
  steward: new Set(["report.read", "report.share"]),
};
```

The `ACTIONS` set is **server-trusted configuration**, which may live in a policy service or controlled configuration version. Users must never modify `riskTier` or `requiresRecentMfa`. In a real system, updates to the registry and permission matrix must also go through policy governance, testing, and auditing.

### Subject, resource, and context attributes

```ts
type Subject = {
  id: string;
  tenantId: string;
  role: Role;
  teamIds: readonly string[];
  clearance: Sensitivity;
  active: boolean;
};

type Report = {
  id: string;
  tenantId: string;
  teamId: string;
  classification: Sensitivity;
  state: "draft" | "submitted" | "approved" | "archived";
  submittedById: string;
};

type Context = {
  nowMs: number;
  recentMfaAtMs: number | null;
  approvedExportPurpose: boolean;
  // These permissions are server-computed for the specific subject/report/tenant.
  verifiedObjectActions: ReadonlySet<ActionId>;
  // Verified recipient for the share action.
  shareRecipientTenantId: string | null;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const LEVEL: Record<Sensitivity, number> = {
  internal: 0,
  confidential: 1,
  restricted: 2,
};

const MAX_MFA_AGE_MS = 5 * 60 * 1000; // Illustrative threshold.
const deny = (reason: string): Decision => ({ effect: "DENY", reason });
```

### Decision function: action is a policy object, not client body input

```ts
function authorizeReport(
  subject: Subject | null,
  actionId: string,
  report: Report | null,
  context: Context,
): Decision {
  if (!subject || !subject.active || !report) {
    return deny("SUBJECT_OR_RESOURCE_UNAVAILABLE");
  }

  // Runtime check; do not trust the client to send a valid action.
  if (!Object.prototype.hasOwnProperty.call(ACTIONS, actionId)) {
    return deny("UNKNOWN_ACTION");
  }
  const action = ACTIONS[actionId as ActionId];

  if (subject.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (ROLE_ACTIONS[subject.role]?.has(action.id) !== true) {
    return deny("ROLE_ACTION_DENIED");
  }

  // Example model requires matching team OR direct action grant.
  const sameTeam = subject.teamIds.includes(report.teamId);
  const hasDirectGrant = context.verifiedObjectActions.has(action.id);
  if (!sameTeam && !hasDirectGrant) {
    return deny("OBJECT_SCOPE_DENIED");
  }

  const userLevel = LEVEL[subject.clearance];
  const reportLevel = LEVEL[report.classification];
  if (userLevel === undefined || reportLevel === undefined ||
      userLevel < reportLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0) {
    return deny("INVALID_TRUSTED_TIME");
  }

  if (action.requiresRecentMfa) {
    const mfaAt = context.recentMfaAtMs;
    if (mfaAt === null || !Number.isSafeInteger(mfaAt) ||
        mfaAt > context.nowMs ||
        context.nowMs - mfaAt > MAX_MFA_AGE_MS) {
      return deny("RECENT_MFA_REQUIRED");
    }
  }

  if (action.requiresApprovedPurpose &&
      !context.approvedExportPurpose) {
    return deny("EXPORT_PURPOSE_NOT_APPROVED");
  }

  // Specific conditions per business action.
  if (action.id === "report.export" &&
      report.classification === "restricted") {
    return deny("RESTRICTED_EXPORT_FORBIDDEN");
  }

  if (action.id === "report.approve") {
    if (report.state !== "submitted") {
      return deny("INVALID_APPROVAL_STATE");
    }
    if (report.submittedById === subject.id) {
      return deny("SELF_APPROVAL_FORBIDDEN");
    }
  }

  if (action.id === "report.share") {
    if (report.classification === "restricted") {
      return deny("SHARE_RESTRICTED");
    }
    if (context.shareRecipientTenantId !== report.tenantId) {
      return deny("RECIPIENT_TENANT_MISMATCH");
    }
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Result analysis:

- With the same `subject, resource, context`, changing `actionId` from `report.read` to `report.export` causes the policy to require MFA and an approved purpose.
- `report.approve` checks state and forbids self-approval; the action is not mistaken for `report.update`.
- `report.share` checks the recipient and resource classification.
- Unregistered actions, unauthorized roles, tenant mismatches, or missing required attributes never yield ALLOW.
- Action attributes such as `requiresRecentMfa` **add conditions**; they do not by themselves authorize a role to perform the action.

**Intentional limitation of the example:** `Context.verifiedObjectActions` and `approvedExportPurpose` are merely type representations of **server-verified** results from actual ACLs/approvals. Never construct them directly from `req.body`. In production, action, subject, report, and context data must be validated at runtime; TypeScript types do not prove that JSON or data from another service is trustworthy.

The roles, MFA limits, and sharing rules above are for instructional purposes only; organizations may enforce different policies, provided they are clearly defined and tested.

## 8. Endpoint enforcing server-determined actions

A correct policy is still useless if a sensitive route invokes a handler without an authorization check, or if the PEP relies on a client-declared action.

Pseudocode example for an export API:

```ts
async function exportReportEndpoint(request: Request) {
  const actor = await authenticate(request);
  if (!actor) return unauthorized();

  // Action ID is a constant bound to the endpoint's behavior.
  const actionId: ActionId = "report.export";

  try {
    const member = await loadActiveMembership(
      actor.id,
      request.params.tenantId,
    );
    if (!member) return forbidden();

    const report = await db.reports.findOne({
      id: request.params.reportId,
      tenantId: member.tenantId,
    });
    if (!report) return notFound();

    const objectActions = await loadVerifiedObjectActions({
      userId: actor.id,
      tenantId: report.tenantId,
      reportId: report.id,
    });

    const context: Context = {
      nowMs: Date.now(), // Server clock.
      recentMfaAtMs: await loadVerifiedMfaTime(actor),
      approvedExportPurpose: await hasApprovedExportPurpose({
        actorId: actor.id,
        reportId: report.id,
        tenantId: report.tenantId,
      }),
      verifiedObjectActions: objectActions,
      shareRecipientTenantId: null, // Not applicable to export.
    };

    const decision = authorizeReport(
      member,
      actionId,
      report,
      context,
    );
    if (decision.effect !== "ALLOW") return forbidden();

    // Do not generate and release the file directly before fulfilling obligations.
    const draft = await createPrivateExport(report, member);
    await writeMandatoryExportAudit({
      actorId: actor.id,
      actionId,
      reportId: report.id,
      tenantId: report.tenantId,
    });
    return await releaseAuthorizedExport(draft, actor.id);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Fail closed.
  }
}
```

This is **pseudocode**, not a complete standalone program. `authenticate`, `loadActiveMembership`, `loadVerifiedMfaTime`, export operations, and auditing are infrastructure components to be implemented. In a real export flow, you must also ensure the file is generated in a private area, not served from cache prior to authorization, filtered by field/resource inside the file, and that any other obligations (such as watermarking) are enforced if required by policy.

If export runs via an asynchronous worker, you must determine **who the actor is**, **who is being acted on behalf of**, **whether the export permission is still valid at execution time**, and **when obligations complete**. A service account must never automatically bypass the requester's permissions.

### Bypass paths from other APIs

Imagine a system with:

```ts
router.get("/reports/:id", requireAuthorization("report.read"), readReport);
router.post("/reports/:id/export",
  requireAuthorization("report.export"), exportReport);
```

If a new endpoint `POST /reports/:id/email` calls `exportReport` and emails the file while checking only `report.read`, the policy has been circumvented through a **bypass path**. Therefore, enforcement points must exist both at routes and at **service boundaries that produce exports with data consequences**; never rely solely on which buttons the UI renders.

## 9. Action attributes in collections, bulk, fields, and composite operations

### List/search is a separate action

A `GET /reports` call does not necessarily target a single resource. Policy must decide whether the user has `report.list` **and** filter the exact set of eligible reports before returning results:

```sql
-- Simple example: user has report.list, tenant A membership,
-- and may view teams in the server-verified set.
SELECT id, title, team_id
FROM reports
WHERE tenant_id = :verifiedTenantId
  AND team_id IN (:authorizedTeamIds)
ORDER BY id
LIMIT :pageSize;
```

This illustrates an application authorizing by team; if ACLs, ownership, or classification also apply, the query or check step must cover those conditions as well. Do not query everything and hide rows on the frontend. `COUNT(*)`, pagination, autocomplete, and aggregate results can also leak out-of-scope data.

### Bulk export is an action with aggregate consequences

A `report.bulk_export` request might process 500 reports. The fact that policy allows `report.export` on **R-17** does not prove the user is allowed to export all 500.

Policy may require:

```text
ALLOW report.bulk_export when:
  role is permitted report.bulk_export
  AND resource set does not exceed approved quota
  AND ALL resources are permitted to be exported in their respective tenant and scope
  AND classification/field checks pass for each resource
  AND purpose/MFA/approval comply with policy
  AND audit and pre-release obligations are completed
```

If the API supports partial results, the contract must be clearly defined and must avoid exposing names/IDs of forbidden resources in the output. In an all-or-nothing contract, even a single unauthorized resource must fail the entire batch.

### Share action is a privilege-granting operation, not mere data export

`report.share` typically modifies ACLs/grants and opens access to recipients. Beyond verifying the actor's share permission, you must check **to whom it is shared, which action, on which resource, and for how long**.

Someone authorized to share for reading cannot automatically grant export permission or administrative roles to others. The `permission.grant` action may require a separate policy, maker–checker controls, and auditing of the grantor.

### Actions with fields or data variants

An API may support `report.read_summary` and `report.read_full` if the two operations have different policies; or keep `report.read` and let policy decide projection/masking based on requested fields, role, and classification.

Both approaches can be valid. What matters is **not returning sensitive fields just because the action name looks like read**. If a masking obligation applies, the PEP must execute it before serializing, streaming, or caching the response.

### Composite / multi-step actions

A business workflow like `approveAndPublish` may consist of:

1. `document.approve`.
2. `document.publish`.
3. `document.notify`.

If each step has different impacts and authorized subjects, a Permit for the first step should not be treated as a Permit for all steps. Either define a policy for the composite action with explicit semantics, or evaluate each sub-action at the appropriate execution boundary. When state changes concurrently, use transactions or consistency mechanisms rather than unconditionally updating based on a decision evaluated against a stale resource version.

## 10. Authorization bugs related to action attributes

| Mistake | Exploit / consequence | Prevention |
| --- | --- | --- |
| Trusting `action=report.read` in request body | Client triggers export while declaring a read action | Server determines action from actual handler |
| Using HTTP method instead of business action | `POST approve` treated like any update operation | Map explicitly to `invoice.approve`, `invoice.update` |
| Using `editor` role for all actions | Editor can share/export/approve beyond intent | Distinct permission matrix per action |
| Action registry defaults to low risk | New action missing metadata skips MFA/audit | Incomplete definition ⇒ do not execute |
| Policy checks only `riskTier=high` | A role gets too many distinct high-risk actions | Check action ID and object scope first |
| Trusting `mfaPassed=true` or `purposeApproved=true` | Context conditions bypassed | Evidence from trusted session/approval stores |
| Using `read` to allow `export` | File export may disclose data out of scope | Separate export permission and obligations |
| Using `update` to allow `approve` | Editor self-approves | Separate approve action, SoD, and state machine |
| Checking action while ignoring tenant/resource | Role from tenant A operates in tenant B | Tenant and object-level checks always mandatory |
| Protecting only REST | GraphQL, workers, or gRPC invoke action directly | PEP at every execution boundary |
| Bulk checking only a single item | Remaining items processed without authorization | Validate entire set and batch contract |
| Releasing file before masking/auditing | Data already leaked even if error returned later | Complete obligations before release |
| Changing action metadata without versioning | Policy and PEP interpret differently | Registry/policy versioning and regression tests |
| Data changes between Permit and commit | Approving an edited or state-changed document | Version check, transaction/re-evaluation |
| Caching Permit without binding action | Read Permit reused for export | Cache key includes subject/action/resource/context as needed |

**Deny by default**: only when the action is recognized, all required conditions are satisfied, and no mandatory Deny rule applies may a Permit be granted. If the PDP errors or required action metadata is missing, the system must **fail closed**: do not execute the action; return an appropriate operational error instead of letting it through.

## 11. Testing action attributes

To test thoroughly, hold subject and resource constant and **vary only the action**; then hold the action constant and vary each relevant attribute. Test actual server outcomes, not just unit tests of the policy function.

Assumptions:

```text
Lan: analyst in tenant A, Finance team, confidential clearance, active
R-17: tenant A, Finance team, confidential, submitted, submittedBy=Bình
R-18: tenant B, Finance team, internal, submitted
R-19: tenant A, Finance team, restricted, submitted
R-20: tenant A, HR team, internal, submitted, no object grant

Lan's MFA: 2 minutes ago, when declared "fresh"
Lan's purpose: may be approved or not-approved
```

| Case | Subject/resource/action/context | Expected |
| --- | --- | --- |
| 1 | Lan `report.read` R-17 | **ALLOW** |
| 2 | Lan `report.export` R-17, unapproved purpose | **DENY** |
| 3 | Lan `report.export` R-17, approved purpose, fresh MFA | **ALLOW** if obligations execute |
| 4 | Lan `report.export` R-17, stale MFA | **DENY** |
| 5 | Lan `report.approve` R-17 | **DENY**, analyst role cannot approve |
| 6 | Lan `report.share` R-17 | **DENY**, analyst role cannot share |
| 7 | Lan `report.read` R-18 tenant B | **DENY** |
| 8 | Lan `report.read` R-19 restricted | **DENY** due to clearance |
| 9 | Lan `report.read` R-20 HR team without object grant | **DENY** |
| 10 | Valid approver A `report.approve` R-17 submitted by self | **DENY** due to self-approval |
| 11 | Valid approver A `report.approve` R-17, different submitter | **ALLOW** if MFA and other conditions hold |
| 12 | Approver A `report.approve` R-17 already `approved` | **DENY** due to state |
| 13 | Steward A `report.share` R-17 to tenant B user | **DENY** under example policy |
| 14 | Client sends `action="report.read"` on export endpoint | Server still evaluates **`report.export`** |
| 15 | Client sends `riskTier="standard"` for export | Does not alter server metadata |
| 16 | Unknown action `report.download_all` with no policy | **DENY / do not execute** |
| 17 | PERMIT export but mandatory audit fails | Do not release file |
| 18 | Bulk export containing R-17 and R-18 | Do not export R-18 across tenant |
| 19 | Worker generates file after delegation grant expired | Do not continue export |
| 20 | Missing policy/registry metadata or PDP timeout | **Do not execute**; classify error |
| 21 | Report readable via GraphQL/REST but exported via gRPC | All paths enforce policy per action |
| 22 | Role revoked between check and write operation | Do not commit against chosen consistency policy |

### API test examples

```ts
test("permission to read does not imply permission to export", async () => {
  const response = await api.post("/reports/R-17/export")
    .asUser("lan-tenant-A")
    .withUnapprovedPurpose();

  expect(response.status).toBe(403);
  expect(await exports.countFor("R-17")).toBe(0);
});

test("request body cannot downgrade export action to read", async () => {
  const response = await api.post("/reports/R-17/export")
    .asUser("lan-tenant-A")
    .withBody({ action: "report.read", riskTier: "standard" });

  expect(response.status).toBe(403);
  expect(await exports.countFor("R-17")).toBe(0);
});

test("unregistered action is not allowed by default", async () => {
  const decision = authorizeReport(
    verifiedSubject,
    "report.unknown_action",
    verifiedReport,
    verifiedContext,
  );
  expect(decision.effect).toBe("DENY");
});
```

This is test pseudocode; helpers must be implemented according to your test framework and fixtures. For Deny cases, in addition to checking the HTTP status code, verify that **no export is created, no database mutation occurs, no side-effect events are emitted, and no data leaks through metadata/cache**.

## 12. Auditing and governing action definitions

The action registry and its associated metadata are **part of the security policy**. Changing `report.export.requiresRecentMfa` from `true` to `false` can lower protection across the entire system without touching a single line of handler code.

Changes should be governed through a formal process:

1. **Intentional action definition:** action ID, description of business consequences, scope, and supported attribute groups.
2. **Permission assignment:** which roles, grants, and object-level permissions allow the action.
3. **ABAC condition definition:** tenant, classification, state, purpose, MFA, SoD, and composite actions.
4. **Obligation definition:** auditing, masking, watermarking, or other steps if mandatory.
5. **Review and negative testing:** vary one action/attribute at a time and test for bypasses across all channels.
6. **Versioned deployment:** ensure PDP and PEP share the same understanding of metadata; new actions lacking policy must not open access.
7. **Audit changes:** who modified the mapping/metadata, when, why, before/after versions, and expected impact.

An audit event for an export operation might look like this:

```json
{
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "action": "report.export",
  "actionCategory": "transfer",
  "resourceType": "report",
  "resourceId": "R-17",
  "decision": "DENY",
  "reasonCode": "EXPORT_PURPOSE_NOT_APPROVED",
  "policyVersion": "reports-abac-v5",
  "actionRegistryVersion": "actions-v3",
  "correlationId": "req-831"
}
```

**Do not log** access tokens, salary values, CSV files, passwords, or full sensitive payloads. Auditing should distinguish **policy Permit** from **file actually released**, especially when export spawns an asynchronous job or fails right after the decision. Audit viewers must also be authorized by tenant and business scope.

## 13. Scenario exercise

A procurement request management application defines:

- `purchase.read`: employees can read requests within their own projects.
- `purchase.update`: the creator can edit while in `draft` state.
- `purchase.submit`: the creator can submit a draft for approval.
- `purchase.approve`: a manager in the right tenant and project can approve a `submitted` request **not submitted by themselves**.
- `purchase.export`: finance has export permission, requiring an approved purpose and auditing before releasing the file.
- `purchase.bulk_export`: in addition to export permission, requires a dedicated bulk permission and evaluation of every request in the list.

An is the creator of PR-10 in project P-1, tenant A. Bình is the P-1 manager in tenant A and is also the creator of PR-20. Hà is in finance in tenant A but does not have bulk export permission.

**Decide:**

| Request | Result |
| --- | --- |
| An updates PR-10 while in `draft` | **ALLOW** if update permission and other conditions hold |
| An changes `status=approved` via the update endpoint | **DENY**; update must not substitute for approve |
| Bình approves `submitted` PR-10 | **ALLOW** if authority and business limits hold |
| Bình approves PR-20 submitted by Bình | **DENY** due to self-approval |
| Hà exports PR-10 without an approved purpose | **DENY** despite having export permission |
| Hà exports PR-10 with an approved purpose and successful audit | **ALLOW** if all other conditions hold |
| Hà uses `purchase.export` to export a batch of PR-10, PR-20 | **DENY** without `purchase.bulk_export` |
| Client sends `action=purchase.read` in an export request | **Must still evaluate `purchase.export`** |
| Manager of tenant B uses B's role to approve PR-10 in tenant A | **DENY** due to tenant isolation |
| Export worker runs but fails to load policy | **Do not release file**, fail closed |

**Discussion question:** Why shouldn't there be a single action `purchase.manage` covering read, update, approve, export, and permission granting?

**Hint:** Those operations have **different consequences and conditions**: editing depends on draft state, approving requires maker–checker, exporting requires purpose/audit, and granting permissions requires separate authority. A single generic action makes policies overly broad, hard to audit, and prone to privilege escalation. Business actions should be named specifically enough, combining action metadata with RBAC, ABAC, and resource controls.

## Key takeaways

**Action attributes** describe **the operation being performed** in ABAC, such as the action name, impact category, and additional control requirements. A secure decision must evaluate the exact **subject–action–resource–context**: the same user and report can yield different outcomes for `read`, `export`, `approve`, or `share`. The server must determine the action from actual behavior, govern metadata from trusted sources, never trust client-supplied actions or risk tiers, and combine RBAC, object-level permissions, tenant isolation, ABAC conditions, and obligations. Only when a valid Permit decision exists and the PEP enforces everything may the action proceed; any action lacking a definition or evaluation data must **not be allowed automatically**.
