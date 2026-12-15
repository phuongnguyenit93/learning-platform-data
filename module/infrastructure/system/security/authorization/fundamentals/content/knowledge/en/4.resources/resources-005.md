# Resource sensitivity in authorization

A human resources management system allows managers to view employee profiles within their department. A profile contains a name, work email, salary, and disciplinary notes. If the system only checks the `employee.read` permission on the entire profile, it may inadvertently return **salary** and **disciplinary notes** to someone who only needs to see the name and email to assign tasks.

This is a **resource sensitivity** problem — the sensitivity level of a resource or the information contained within it. Sensitivity indicates the potential consequences if data is read, modified, copied, disclosed, or deleted without authorization. It is an **input attribute to an authorization decision**, not an automatic replacement for user permissions.

In the authorization model:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

The system must verify **who** is performing the action, **which operation** is permitted, **on which exact resource**, and **under what current conditions** (tenant, role, sensitivity, purpose of use, state, object-level rights, etc.). Authentication only verifies identity; a successfully logged-in user can still receive a DENY for a sensitive resource.

## 1. What is sensitivity and how does it differ from access permissions?

Sensitivity is commonly expressed using a **classification label** or a set of risk-describing attributes. Organizations define their own classification scale, for example:

| Illustrative label | Typical data type | Impact if leaked or altered without authorization | Suggested authorization controls |
| --- | --- | --- | --- |
| `public` | Data approved for public release | Generally lower than other categories | Still control edit, delete, and publish actions |
| `internal` | Internal operational guidelines | May affect operations or reputation | Restrict to users with a valid organizational relationship |
| `confidential` | Internal pricing, unpublished contracts | Business harm, information leakage | Specific roles and scopes; stricter export/share controls |
| `restricted` | Highly sensitive HR data, secret keys, or specially restricted data | Legal, security risks, or severe harm | Explicit permissions, valid purpose, strict access control and auditing |

This is **not a universal label set**: an enterprise may use different names, tier counts, and criteria. Rely on the classification policy issued by the organization rather than having developers invent risk levels by guesswork.

Distinguish three concepts:

- **Sensitivity / classification:** at what level a resource needs protection, based on its content and impact.
- **Permission / grant:** which actions a subject has been granted, and in what scope.
- **Authorization decision:** in a specific request, whether all conditions from permissions, classification, resource, and context are sufficient to return ALLOW.

For example, a contract carries the `confidential` label. This label **does not by itself state who is allowed to read it**. Policy may require the person to be a member of the tenant holding the contract, hold `contract.read`, belong to the project group, and be cleared for that classification level. Conversely, a contract labeled `public` does not automatically grant every account on the Internet permission to update or delete it.

## 2. Identifying which resources require sensitivity labels

A resource does not have to be a single database row. It can be:

| Resource level | Example | Easily overlooked detail |
| --- | --- | --- |
| **Whole object** | Employee profile `employee:E-17` | Access to E-17 does not imply access to E-18 |
| **Field / attribute** | `salary`, `disciplinaryNote` in E-17 | Someone allowed to view the profile may not be allowed to view every field |
| **Attachment** | Contract PDF, ID scan images | A file may be more sensitive than its parent record |
| **Collection / list** | List of all employees in a tenant | Aggregating many records can introduce new risks |
| **Search results / statistics** | Employee counts by salary band, medical record groups | Results may disclose information even without raw records |
| **Copies / derived data** | CSV export, cache, PDF copy, snapshot | Copies must also have appropriate protection policies |
| **Metadata / relationships** | File name, owner, project label, storage path | Names or relationships alone can leak sensitive data |

Therefore, `employee.read` on a profile is only a **starting point**. For profiles containing multiple sensitivity levels, the system also needs field-level policies, data hiding/masking, or a dedicated action to read the sensitive attribute set.

Example:

```json
{
  "id": "E-17",
  "tenantId": "tenant-A",
  "name": "Nguyen Van A",
  "workEmail": "a@example.test",
  "salary": 42000000,
  "disciplinaryNote": "..."
}
```

Assume the organization classifies `name` and `workEmail` as `internal`, `salary` as `confidential`, and `disciplinaryNote` as `restricted`. Someone authorized to view work information must not receive the entire JSON above. Sensitivity metadata must be stored and managed on the **trusted side**; never trust client-submitted labels to decide which portion of data may be read.

### Sensitivity is not just about secrecy

Do not evaluate sensitivity solely on **unauthorized read exposure**. Consider all three:

1. **Confidentiality:** risk when unauthorized parties read or export information.
2. **Integrity:** consequences when data is modified, approved, or mislabeled improperly.
3. **Availability:** impact when resources are deleted, locked, or access is disrupted.

A system authorization configuration might contain no personal data yet be extremely sensitive to the `policy.update` action, because an erroneous change can open access to thousands of accounts. Thus, **resource sensitivity must be combined with the action type**, rather than treated as a single label comparison across all operations.

## 3. Combining RBAC, ABAC, and object-level permissions with sensitivity

Consider a multi-tenant report management application. Each report has `tenantId`, `ownerId`, `classification`, and `state`. Users hold roles and authorized data clearance levels within the **target tenant**.

A baseline RBAC matrix might be:

| Action | viewer | analyst | compliance |
| --- | :---: | :---: | :---: |
| `report.read` | ✓ | ✓ | ✓ |
| `report.update` | — | ✓ | — |
| `report.export` | — | ✓ | ✓ |
| `report.classify` | — | — | ✓ |

This matrix is **not sufficient** to grant access. ABAC, object-level, and tenant conditions may require:

- Membership must be active and belong to the exact `report.tenantId`.
- The subject must have access to **the specific report** via ownership, shared project, or organizational scope.
- The report's sensitivity level must not exceed the level the subject is allowed to handle **for that action**.
- The `report.export` action must be explicitly permitted, match an approved purpose, and not be blocked by anti-leakage policies.
- The `report.classify` action is reserved for subjects authorized to manage classifications; in particular, **downgrading sensitivity** may require additional approval.
- The resource must be in an appropriate state. For instance, `report.update` is allowed only when `state = draft`.

The combination can be visualized as:

```mermaid
flowchart TD
    A["Request: subject + action + resource + context"] --> B{"Identity and membership valid?"}
    B -- "No" --> X["DENY / do not execute"]
    B -- "Yes" --> C{"Correct tenant and permitted on object?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Authorized for action?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Sensitivity policy allows?"}
    E -- "No / unknown" --> X
    E -- "Yes" --> F{"Other context conditions valid?"}
    F -- "No" --> X
    F -- "Yes" --> G["ALLOW"]
```

**Do not use the `admin` role as a default shortcut bypassing all sensitivity checks.** An admin of tenant A does not implicitly have rights to tenant B resources; even admin A may lack clearance to read `restricted` HR data. If a product requires special privileges, the scope, conditions, workflow, and audit trail must be explicitly specified.

### Tenant isolation and sensitivity are two distinct control layers

Suppose report R-9 belongs to tenant B and is labeled `internal`. Lan belongs to tenant A and has clearance to view `restricted` data within **tenant A**. Lan must still be **DENY** when reading R-9: a high sensitivity clearance does not allow crossing tenant boundaries.

Similarly, an employee of tenant A who knows the ID of HR record E-17 in the same tenant is not automatically allowed to read `salary`: tenant-scoped access and permission to read sensitive fields are **independent** conditions.

## 4. How sensitivity changes decisions by action

A resource considered “readable” does not mean it is “exportable”, “shareable”, or “editable”.

| Action | Sensitivity controls typically required | Example |
| --- | --- | --- |
| `resource.read` | Object view permission and data tier; field masking | Read profile while hiding the salary field |
| `resource.list` / `search` | Limit results, returned fields, filters, and disclosed counts | Do not reveal names of out-of-scope `restricted` reports |
| `resource.export` | Scope of the entire dataset, sensitivity of each record, purpose, egress channel | Allowed to view on screen but not download CSV |
| `resource.share` | Target recipient, destination tenant, expiration, and sensitivity | Do not share `restricted` reports via public links |
| `resource.update` | Modifiable fields and integrity consequences | Allowed to edit title but not change classification level |
| `resource.delete` | Data criticality, retention policy, and approval | Cannot unilaterally delete audit records |
| `resource.classify` | Authority to assign / upgrade / downgrade labels, approvers, audit trail | Cannot downgrade from `restricted` to `public` to bypass policy |
| `resource.aggregate` | Risk of inferring sensitive data from results | Statistics on too small a group can expose personal information |

**Sensitivity is not merely a “clearance level”.** A specialist might be allowed to read `restricted` data for an investigation, yet forbidden to edit, export, share, or downgrade that data. Policies must bind sensitivity levels to **action, resource, and context**.

## 5. Field-level sensitivity, inheritance, and derived data

### Field permissions and the data minimization principle

When a record spans multiple sensitivity levels, the API can:

- Return **only those fields** the caller is permitted to read.
- Return masked values when acceptable to business logic, such as `salaryRange` instead of exact `salary`.
- Separate sensitive endpoints and actions: `employee.read` for basic profile info, `employee.salary.read` for salary.

These mechanisms must be consistent across REST, GraphQL, search, reporting, exports, and background tasks. Having the frontend hide a field after the backend has already sent the full JSON **does not protect data**.

Example response permitted for someone authorized to view only `internal` fields:

```json
{
  "id": "E-17",
  "name": "Nguyen Van A",
  "workEmail": "a@example.test"
}
```

Design clear API contracts: whether fields are omitted, masked, or trigger errors, so clients can distinguish “no value” from “not authorized to know the value”. Avoid leaking sensitive fields through validation errors, diffs, logs, webhooks, or revision histories.

### Child resources and copies

With a `confidential` parent document, child attachments must not automatically drop to `public` simply because a label is missing. A common policy is **inheriting the minimum protection level from the parent resource**, then elevating it if the child content is more sensitive. However, inheritance rules must be explicitly defined for each resource type.

Example:

```text
Project P-8                    classification: internal
  ├─ Report R-2                classification: confidential
  └─ Attachment A-5           classification: restricted
```

If exporting all of Project P-8 along with its child files, you cannot check only the project's `internal` label and allow downloading everything. You must check permissions and sensitivity for **every component actually exported**. If an element is unauthorized, policy must specify whether to reject the entire export or omit that element transparently, avoiding producing an incomplete export that misleads the user into believing it is complete.

### Datasets and sensitive inference

Combining multiple `internal` records does not guarantee the result remains `internal`. A large collection of seemingly low-sensitivity pieces can reveal business relationships, behavior, or identities. Conversely, sufficiently anonymized aggregated data may be published under a separate policy if risk-assessed.

Therefore, **output labels must be evaluated based on actual content and inference risk**, not mechanically taking the minimum or maximum label. Appropriate controls may include group size thresholds, query limits, verifiable de-identification, count suppression, or approval requirements.

## 6. Policy implementation example in TypeScript

Suppose the system has the four labels from the table above. Example rules:

1. The subject must have an active membership in the resource's tenant.
2. Have both role-based permission **and** object-level permission.
3. The maximum readable or processable data tier must satisfy the resource's label.
4. `report.export` for `restricted` is always blocked under this example policy.
5. `report.classify` is a special action; **downgrading a label** also requires a separate approval workflow.

```ts
type Sensitivity = "public" | "internal" | "confidential" | "restricted";
type Action = "report.read" | "report.update" | "report.export";
type Role = "viewer" | "analyst" | "compliance";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  maxReadableSensitivity: Sensitivity;
};

type Report = {
  id: string;
  tenantId: string;
  classification: Sensitivity;
  state: "draft" | "published" | "archived";
};

type RequestContext = {
  // Obtained from a server-verified source; do not trust self-asserted data.
  objectAccessVerified: boolean;
  exportPurposeApproved: boolean;
};

type Decision = { effect: "ALLOW" | "DENY"; reason: string };

const level: Record<Sensitivity, number> = {
  public: 0,
  internal: 1,
  confidential: 2,
  restricted: 3,
};

const roleGrants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.update", "report.export"]),
  compliance: new Set(["report.read", "report.export"]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeReport(
  member: Membership | null,
  action: Action,
  report: Report | null,
  context: RequestContext,
): Decision {
  if (!member || !member.active) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (!report) return deny("RESOURCE_NOT_AVAILABLE");

  if (member.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!context.objectAccessVerified) {
    return deny("OBJECT_ACCESS_DENIED");
  }
  if (!roleGrants[member.role].has(action)) {
    return deny("ACTION_NOT_GRANTED");
  }
  if (level[member.maxReadableSensitivity] < level[report.classification]) {
    return deny("SENSITIVITY_EXCEEDS_GRANT");
  }

  if (action === "report.update" && report.state !== "draft") {
    return deny("REPORT_NOT_EDITABLE");
  }
  if (action === "report.export") {
    if (report.classification === "restricted") {
      return deny("EXPORT_RESTRICTED");
    }
    if (!context.exportPurposeApproved) {
      return deny("EXPORT_PURPOSE_NOT_APPROVED");
    }
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

This is an **illustrative policy**: `maxReadableSensitivity` should only be granted via trusted roles and workflows, and is not the sole universal condition for every action in every product. Production APIs must also authenticate sessions/tokens, load membership, resource labels, and object-access evidence from the server; validate input data, determine valid actions, and handle errors when policy cannot be evaluated.

In the example, **`report.classify` is not included** in the permissions granted to this handler. Changing labels requires a dedicated endpoint and policy; modifying `classification` via `report.update` through mass assignment must never be allowed.

### Reading sensitive fields

If a record contains a `salary` field more sensitive than the record's primary label, checking `authorizeReport(..., "report.read", ...)` is not enough. When returning fields, apply **per-field** labels from trusted metadata:

```ts
type FieldPolicy = { key: string; classification: Sensitivity };

function visibleFields(
  fieldPolicies: ReadonlyArray<FieldPolicy>,
  member: Membership,
): string[] {
  return fieldPolicies
    .filter((field) =>
      level[field.classification] <= level[member.maxReadableSensitivity]
    )
    .map((field) => field.key);
}
```

The `visibleFields` function is strictly a filter **after object read authorization has passed**; never call it in isolation to bypass tenant, role, and resource permission checks. If viewing a field also depends on a dedicated action, purpose, or ownership, add those conditions to the field policy.

Example:

```text
Subject: Lan, analyst in tenant A, confidential clearance
Resource: R-17 in A, classification confidential
Action: report.read
Object access: valid
=> ALLOW

Same subject, same R-17, action: report.export
Export purpose: not approved
=> DENY

Lan reads R-19 in tenant B, classification internal
=> DENY due to wrong tenant, even though confidential is higher than internal

Lan reads R-20 in tenant A, classification restricted
=> DENY due to exceeding granted tier
```

## 7. Server-side enforcement of sensitivity policies

The **Policy Decision Point** (PDP) returns a decision; the **Policy Enforcement Point** (PEP) on the server must enforce the decision before reading, modifying, or serving data.

A resource read flow might look like:

```text
1. Authenticate the user/service.
2. Load active membership in the requested tenant.
3. Query the resource with appropriate tenant and scope filters.
4. Load classification/metadata and object permissions from trusted sources.
5. Evaluate action + resource sensitivity + context.
6. If DENY, stop; if ALLOW, apply field-level policy and return minimal data.
7. Write appropriate audit logs without recording sensitive data values.
```

Commonly overlooked areas:

- **List/search:** filter directly in the query or apply an equivalent secure mechanism before returning results, pagination, faceted counts, and autocomplete. Never fetch all data and merely hide forbidden rows in the browser.
- **Export:** evaluate the export action and **the entire dataset** included in the CSV/PDF/ZIP; protect download URLs, object storage, and export access lifetimes.
- **GraphQL/field resolvers:** a query might request sensitive fields even when the general endpoint is permitted; enforce checks at the field or data-retrieval layer.
- **Bulk operations:** verify each resource or run a query with guaranteed permission constraints; explicitly define fail-all vs. partial-success semantics.
- **Background jobs:** store subject, tenant, action, scope, and authorization basis so workers check at the appropriate execution time. Never assume workers hold blanket privileges to bypass policy.
- **Caching:** cache keys and cache-read permissions must distinguish tenant, subject, scope, and policy. Never allow low-privilege callers to receive sensitive payloads cached for higher-privilege users.
- **Signed URLs/downloads:** protect both URL issuance and the risk that URLs can be shared, reused, or remain valid after permissions are revoked.

When labels or memberships can change during processing, verify data consistency at the time of operation (transactions, version/ETag, conditional writes, or appropriate synchronization mechanisms). An ALLOW decision on an old label must not permit actions that violate policy on the new label.

## 8. Managing label lifecycle and classification changes

Sensitivity is **governed policy data**, not just a column editable by any user.

The lifecycle typically includes:

1. **Labeling on creation:** derived from resource type, organizational policy, and validated input. If undetermined, apply a safe default rather than assuming `public`.
2. **Inheritance and elevation:** define when parent labels, child fields, or attachments must be inherited or elevated.
3. **Approving label changes:** in particular, *downgrading* from `restricted` to `internal` requires an authorized approver and an explicit justification.
4. **Propagating to copies:** update policies for exports, caches, search indexes, data warehouses, and integrations as appropriate.
5. **Revocation or re-evaluation:** when a user changes roles, a resource changes tenant/owner, or sensitivity is elevated, existing grants and permissions may need re-evaluation.
6. **Versioning:** record classification change history, actor, timestamp, reason, and approval for traceability.

Example of a **label-downgrade bypass** risk:

```text
1. Contract C-20 is labeled restricted.
2. An account has contract.update permission but lacks contract.export.
3. The account sends a PATCH changing classification to public.
4. An export API trusts the new label and returns the contract.
```

If `contract.update` accidentally allows editing `classification`, the entire sensitivity control mechanism is neutralized. Separate `contract.classify`, enforce authority, scope, approval workflow, and server-side allowlists for updatable fields.

## 9. Testing permissions with multiple sensitivity levels

A thorough test suite must vary **every element** in `subject, action, resource, context`, not just roles.

| Case | Setup | Expected |
| --- | --- | --- |
| Valid read | Analyst A, permitted on R-17, confidential tier, R-17 confidential in A | **ALLOW** |
| Exceeds label | Analyst A with confidential tier reads R-18 restricted in A | **DENY** |
| Cross-tenant | Analyst A reads R-19 internal in B | **DENY** |
| Missing object permission | Analyst A reads R-20 internal in A outside shared scope | **DENY** |
| Different action | Analyst A can read R-17 but lacks export purpose approval | **DENY export** |
| Sensitive field | Reader of internal HR profile requests confidential salary field | **Do not return salary** if field permission is missing |
| List / search | Search matches both R-17 and out-of-scope restricted docs | **No leakage of forbidden records or metadata** |
| Mixed export | Export includes permitted resources and forbidden restricted resources | **Do not emit unauthorized data**; handle batch per policy |
| Label modification | Editor attempts PATCH `classification=public` | **DENY** if lacking classify permission |
| State change | R-17 label is elevated while a job is processing | **Re-evaluate / enforce consistency** before sensitive operation |
| Missing label | API fails to load classification | **Do not execute**; return appropriate evaluation error |
| Cache | Viewer requests a resource recently read by an admin | **Must not receive cache built for higher privileges** |

Tests should exercise **real APIs** along with paths like list/search, export, attachment download, and workers, in addition to policy unit tests. In particular, verify that on denial, the system does not leak sensitive data via response body, headers, file names, error messages, logs, notifications, events, or counts.

### Audit and monitoring

A sensitivity-related decision can record:

```json
{
  "actorId": "user-42",
  "tenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "R-17",
  "classification": "confidential",
  "decision": "DENY",
  "reasonCode": "EXPORT_PURPOSE_NOT_APPROVED",
  "policyVersion": "v3",
  "correlationId": "req-784"
}
```

Record only metadata necessary under security policies and log access controls; **do not log salary values, passwords, tokens, or document contents**. Monitor anomalous patterns such as repeated Denies at the restricted tier, repeated attempts to downgrade classifications, or exports of many large datasets.

## 10. Scenario exercise

A multi-tenant project management application has the following resources:

| Resource | Tenant | Classification | Content |
| --- | --- | --- | --- |
| P-10 | A | internal | General work plan details |
| C-20 | A | confidential | Unpublished contract |
| F-30 | A | restricted | File containing sensitive HR data |
| P-40 | B | internal | Tenant B plan |

Ha is an `analyst` in tenant A, holding `project.read`, `contract.read`, and `file.read` within shared scope; maximum tier is `confidential`. Ha has neither `export` nor `classify` permissions. Assume Ha has object-level access to P-10, C-20, F-30 and no access to P-40.

Decide the outcome:

| Request | Outcome |
| --- | --- |
| Ha reads P-10 | **ALLOW**, provided membership and general conditions are valid |
| Ha reads C-20 | **ALLOW**, having both action/object rights and sufficient confidential tier |
| Ha reads F-30 | **DENY**, because restricted exceeds permitted tier |
| Ha reads P-40 | **DENY**, because P-40 belongs to tenant B |
| Ha exports C-20 | **DENY**, because `contract.export` has not been granted |
| Ha PATCHes F-30 to downgrade classification to public | **DENY**, because classify action is missing |
| Ha searches across tenant A and results match F-30 name | **Must not expose** F-30 or unauthorized metadata |

**Open-ended scenario:** C-20 has a `restricted` appendix, and the `contract.export` API creates a ZIP containing both the contract and the appendix. Is a manager with `confidential` clearance allowed to export C-20?

**Hint:** Inspect the **actual exported dataset**, including every appendix. You cannot rely solely on C-20's confidential label to permit exporting the ZIP. You may reject the entire export or produce an export omitting forbidden components under an explicit policy, but never include the restricted appendix in the exported file if the caller lacks authorization.

## Key takeaways

**Resource sensitivity** describes the risk level and data protection requirements of a resource, including at the level of fields, metadata, child documents, datasets, and copies. Sensitivity levels must be **combined** with RBAC, ABAC, per-object permissions, tenant, action, and context; sensitivity alone does not determine ALLOW. Policies must be enforced on the server, especially for list/search, exports, sharing, derived data, and classification changes. Designing **deny by default**, verifying data from trusted sources, minimizing returned data, and auditing label changes are foundational to preventing unauthorized data exposure.
