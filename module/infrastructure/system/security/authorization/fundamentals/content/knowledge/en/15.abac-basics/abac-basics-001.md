# Attribute-based authorization (ABAC)

A manager with the `manager` role is allowed to view their team's reports. However, report R-18 contains salary information classified as `restricted`; this person is only permitted to handle data at the `confidential` level. If the system only checks "has the manager role," sensitive information can be exposed. Another case: the manager is allowed to view the report but is not allowed to export all data to CSV without an approved business purpose.

**Attribute-based authorization** is a way of making authorization decisions based on **attributes of the subject, action, resource, and context** of the specific request being processed. The model is commonly called **ABAC (Attribute-Based Access Control)**.

Instead of only asking "which role does the user belong to?", ABAC can also ask: "Which tenant and team does that person belong to?", "What sensitivity level does the resource have?", "Is the request to read, update, or export?", "What state is the resource in?", and "Are the current conditions valid?".

This lesson belongs to the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module: the goal is to understand how ABAC makes decisions and enforces them on the **server**, combined with RBAC, object-level permissions, tenant isolation, auditing, and privilege-escalation testing.

## 1. What is ABAC?

An authorization decision can be represented as follows:

```text
authorize(subject, action, resource, context)
    -> ALLOW | DENY
```

In ABAC, each component provides **attributes** that are meaningful to the policy:

| Component | Typical attributes | Example |
| --- | --- | --- |
| **Subject** | `userId`, `tenantId`, `role`, `department`, `teamIds`, `clearance`, membership status | Lan belongs to the Finance team of tenant A, clearance confidential |
| **Action** | Operation name and impact level | `report.read`, `report.update`, `report.export` |
| **Resource** | `id`, `tenantId`, `ownerId`, `teamId`, `classification`, `state` | R-17 belongs to A, team Finance, classification confidential |
| **Environment / context** | Timestamp, MFA freshness, approved purpose, transaction session, active policy | MFA verified 2 minutes ago, valid export purpose |

**ABAC does not necessarily have to use all attributes in every decision.** A simple policy might only check tenant and owner; another policy requires data sensitivity, state, time, or team relationships. Only add attributes if they play a clear role in the protection requirement.

Example of a read rule:

```text
ALLOW report.read when:
  subject.active = true
  AND subject.tenantId = resource.tenantId
  AND subject.teamIds contains resource.teamId
  AND subject.clearance >= resource.classification
  AND action = report.read

If a basis for granting is missing or conditions are not met => DENY.
```

Here, **having the same role** does not necessarily yield the same result: two managers in two different teams may only be allowed to read their own team's set of reports. A person allowed to read `internal` reports is not necessarily allowed to read `restricted` reports either.

### Distinguishing authentication from authorization

**Authentication** verifies identity: whether Lan's token/session is valid, which service is actually calling. **Authorization** evaluates the specific request: is Lan allowed to read **R-17** at this moment?

Attributes such as `role` or `teamIds` may originate from the authenticated identity or server-side membership, but merely having a valid token does **not** prove all attributes are still in effect. A user can be moved to another team, leave a tenant, or have permissions revoked after the token was issued.

## 2. How does ABAC differ from RBAC and object-level permissions?

There is no need to pick exactly **one** model for the entire system. Many applications use RBAC for baseline action permissions, ABAC for data/context-dependent conditions, and ACLs or relationships to restrict specific objects.

| Model | Focus | Example | Limitation if used alone |
| --- | --- | --- | --- |
| **RBAC** | Role → permission | `editor` has `document.update` | Having the role is not enough to know *which document* may be edited |
| **ABAC** | Conditions on attributes | Allow editing if same tenant, same team, and `state=draft` | Requires accurate, consistent attribute data and auditable policies |
| **Object-level ACL / grant** | Permissions on individual objects | Binh has `document.read` on D-10 | Many grants require lifecycle, scope, and revocation management |
| **ReBAC (relationship-based)** | Relationships between entities | User is a member of the project containing the document | Requires resolving/checking relationships at the right time |

Combined example:

```text
RBAC:     analyst role is allowed report.read
Object:   analyst is a member of the team owning R-17, or has a read ACL on R-17
ABAC:     tenant matches, clearance is sufficient, report is not blocked by state
Result: ALLOW when all mandatory conditions hold.
```

An ABAC attribute can carry relationship information (`teamIds`, `ownerId`), but the system still needs a **source of truth** to prove that relationship. Just because the client sends `ownerId = currentUser` does not mean that person is actually the owner.

### When is ABAC useful?

ABAC is effective when permissions depend on conditions that are hard to describe with a small list of roles:

- A user with the `editor` role may only edit data belonging to assigned projects.
- `restricted` data requires clearance or additional control conditions.
- A document may only be edited in the `draft` state.
- Data export operations require sufficiently fresh MFA or an approved business purpose.
- A manager may approve requests when the amount is within a limit.
- A service may access resources only within an authorized tenant and audience.

Using pure RBAC to express all the combinations above easily leads to *role explosion*: roles such as `editor_finance_confidential_draft` or `manager_tenantA_project7_export` become hard to manage. ABAC lets you define **rules combining attributes** instead of creating a new role for every case.

## 3. Four attribute groups and trusted sources

### Subject attributes

Examples: `id`, account status, tenant membership, role, team/group, clearance, delegated relationship.

**Recommended sources:** identity system, membership store, group management service, or server-verified grants. Do not directly trust data from the request body such as:

```json
{
  "role": "admin",
  "tenantId": "tenant-A",
  "clearance": "restricted"
}
```

A user can send JSON like the above themselves. The server must determine role and clearance from an authoritative authorization mechanism, never letting the client "pick" attributes to escalate privileges.

### Resource attributes

Examples: ID, owning tenant, containing team/project, creator, sensitivity classification, business state, version.

A report may have the following data:

```json
{
  "id": "R-17",
  "tenantId": "tenant-A",
  "teamId": "finance",
  "ownerId": "user-mai",
  "classification": "confidential",
  "state": "draft",
  "version": 8
}
```

Fields must be retrieved from the **actual resource in the database or an equivalent trusted source**. If the URL says `/tenants/A/reports/R-17`, that does not prove the report actually belongs to tenant A.

An important attribute may be **more sensitive than the enclosing resource**. For example, the overall HR profile is `internal`, but the `salary` field is `confidential`; a policy allowing profile reading does not automatically permit reading every field.

### Action attributes

`report.read`, `report.update`, `report.approve`, `report.export`, and `report.share` are **different actions** even though they may operate on the same resource.

| Action | Illustrative ABAC conditions |
| --- | --- |
| `report.read` | Same tenant, matching team/scope, sufficient clearance |
| `report.update` | Has update permission, report is in `draft` |
| `report.approve` | Correct stage, within limit, no self-approval |
| `report.export` | Separate export permission, valid purpose, sufficiently fresh MFA |
| `report.share` | Recipient and sharing scope appropriate for sensitivity |

**Do not infer `export` from `read`**, or `approve` from `update`. The policy must evaluate the **exact action** the handler is about to perform.

### Environment/context attributes

Examples: current server-side time, step-up authentication status, approved request, current access conditions, verified source/channel.

These conditions are easy to get wrong if taken from the client:

- Do not take `Date.now()` or timezone from the browser as proof of authorization time.
- Do not trust `mfa=true` sent by the client; use evidence from a verified authentication session.
- Do not treat a self-declared string `purpose="audit"` from the client as an **approved purpose**.
- Do not assume IP address, geolocation, or device is a trusted and sole deciding attribute. These signals can change, be masked by proxies, or be unsuitable for high-risk authorization.

Ask: **who created this value, who can modify it, when was it verified, and is it still valid at decision time?**

## 4. Reading an ABAC policy from a practical scenario

Assume tenant A's reporting application:

- Lan is an `analyst`, active membership, belongs to the Finance team, clearance `confidential`.
- R-17 belongs to tenant A, team Finance, classification `confidential`, state `draft`.
- R-18 belongs to tenant A, team HR, classification `internal`.
- R-19 belongs to tenant B, team Finance, classification `internal`.
- R-20 belongs to tenant A, team Finance, classification `restricted`.
- Under RBAC, `analyst` is granted `report.read` and `report.export`; the export action also has its own policy.

| Request | Governing attributes | Result |
| --- | --- | --- |
| Lan reads R-17 | Tenant matches, belongs to Finance, sufficient clearance | **ALLOW** if other conditions are valid |
| Lan reads R-18 | Not in HR team, no special grant | **DENY** even though R-18 is less sensitive |
| Lan reads R-19 | Report belongs to tenant B | **DENY** even though team name matches |
| Lan reads R-20 | Confidential clearance is insufficient for restricted | **DENY** |
| Lan exports R-17 without an approved purpose | Export action requires a valid purpose | **DENY export** even though read is allowed |
| Lan updates R-17 if analyst lacks update permission | RBAC does not grant the update action | **DENY update** |
| Lan reads a document lacking a trusted classification | Missing mandatory policy input | **Do not execute**; evaluation error or deny per contract |

This is an **illustrative policy**; there is no universal rule that `confidential` is always greater than `internal` in every organization. Organizations must define specific labels and precedence before using comparisons.

### A policy is not just a single comparison

If you only check `clearance >= classification`, Lan could read tenant B's data as long as the data is "less sensitive." This is wrong because **clearance does not replace tenant isolation or object-level permissions**.

Combined rule:

```text
ALLOW when
  subject has a valid identity and membership
  AND resource has been loaded from a trusted source
  AND subject.tenantId == resource.tenantId
  AND role permits action
  AND subject has a relationship/grant for the exact resource and action
  AND subject.clearance satisfies resource.classification
  AND resource.state is valid for action
  AND context satisfies additional action conditions
  AND no higher-precedence explicit DENY applies

Otherwise: do not execute the action.
```

## 5. PDP, PEP, and the decision flow

The **Policy Decision Point (PDP)** evaluates attributes and returns a result. The **Policy Enforcement Point (PEP)** sits on the server to enforce it: it runs the action only when receiving a matching Permit decision that satisfies all mandatory obligations.

```mermaid
sequenceDiagram
    actor U as User
    participant API as API / PEP
    participant ATTR as Membership / Resource / ACL
    participant PDP as Policy Decision
    participant DB as Business data
    U->>API: Request action + resource ID
    API->>API: Authenticate identity
    API->>ATTR: Load trusted attributes by tenant/resource
    ATTR-->>API: Subject + resource + scope + context
    API->>PDP: Evaluate ABAC with actual action
    PDP-->>API: PERMIT / DENY / INDETERMINATE
    alt PERMIT and obligations satisfied
        API->>DB: Read/write within permitted scope
        DB-->>API: Result
        API-->>U: Filtered data / valid response
    else DENY or unable to evaluate
        API-->>U: Reject/error, do not execute
    end
```

Do not confuse **successful authentication** with **being authorized**. Nor should "PDP did not return DENY" be treated as PERMIT. Some engines have internal outcomes such as `NotApplicable` or `Indeterminate`; the enforcement point must clearly specify how to handle them and **fail closed** when there is no valid permit decision.

### Post-decision obligations

A decision may include **mandatory obligations**:

```json
{
  "effect": "PERMIT",
  "obligations": [
    { "type": "omitFields", "fields": ["salary"] },
    { "type": "audit", "event": "REPORT_READ" }
  ]
}
```

The PEP must strip the `salary` field and complete the audit per contract before releasing the data. If a mandatory obligation is not supported, it must not return the raw response and ignore it.

In a multi-service architecture, gateways, APIs, workers, GraphQL resolvers, and download handlers can all be PEPs. You must protect **every entry point capable of performing the action**, not just one route in the frontend.

## 6. TypeScript example: ABAC combined with RBAC, tenant, and object grants

Suppose each report belongs to one tenant and one team. The role defines baseline actions, while ABAC checks tenant boundaries, team membership, classification, state, and export conditions.

Illustrative policy:

1. The user must have an active membership in the report's tenant.
2. The role must allow the action; `viewer` can only read, `analyst` can read/export, `editor` can read/update.
3. The caller must belong to the report's team **or** have a server-verified object-level grant **for that action**.
4. Clearance must satisfy classification.
5. Only update reports in the `draft` state.
6. Exporting `restricted` reports is forbidden in the normal flow; other reports require an approved purpose and MFA within the last 5 minutes.

```ts
type Action = "report.read" | "report.update" | "report.export";
type Role = "viewer" | "analyst" | "editor";
type Sensitivity = "internal" | "confidential" | "restricted";

type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  role: Role;
  teamIds: readonly string[];
  clearance: Sensitivity;
};

type Report = {
  id: string;
  tenantId: string;
  teamId: string;
  classification: Sensitivity;
  state: "draft" | "published" | "archived";
  version: number;
};

type Context = {
  nowMs: number;
  recentMfaAtMs: number | null;
  exportPurposeApproved: boolean;
  // Grants loaded separately by the server for subject + report + tenant.
  verifiedObjectActions: ReadonlySet<Action>;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const roleActions: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
  editor: new Set(["report.read", "report.update"]),
};

const sensitivityLevel: Record<Sensitivity, number> = {
  internal: 0,
  confidential: 1,
  restricted: 2,
};

const MAX_MFA_AGE_MS = 5 * 60 * 1000;

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeReport(
  subject: Subject | null,
  action: Action,
  report: Report | null,
  context: Context,
): Decision {
  if (!subject || !subject.active) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (!report) return deny("RESOURCE_UNAVAILABLE");
  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0) {
    return deny("INVALID_TRUSTED_TIME");
  }

  if (subject.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (roleActions[subject.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  const sameTeam = subject.teamIds.includes(report.teamId);
  const directGrant = context.verifiedObjectActions.has(action);
  if (!sameTeam && !directGrant) {
    return deny("OBJECT_SCOPE_DENIED");
  }

  const clearanceLevel = sensitivityLevel[subject.clearance];
  const resourceLevel = sensitivityLevel[report.classification];
  if (clearanceLevel === undefined || resourceLevel === undefined ||
      clearanceLevel < resourceLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  if (action === "report.update" && report.state !== "draft") {
    return deny("REPORT_NOT_EDITABLE");
  }

  if (action === "report.export") {
    if (report.classification === "restricted") {
      return deny("RESTRICTED_EXPORT_FORBIDDEN");
    }
    if (!context.exportPurposeApproved) {
      return deny("EXPORT_PURPOSE_NOT_APPROVED");
    }
    if (context.recentMfaAtMs === null ||
        !Number.isSafeInteger(context.recentMfaAtMs) ||
        context.recentMfaAtMs > context.nowMs ||
        context.nowMs - context.recentMfaAtMs > MAX_MFA_AGE_MS) {
      return deny("RECENT_MFA_REQUIRED");
    }
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

This is an **illustrative policy**, not a mandatory universal rule. Roles, classification levels, the 5-minute MFA threshold, and how team/ACL permissions are combined must be determined by the business based on risk. In particular, the "5 minutes" MFA window should not be treated as a legal standard or a universal standard for every system.

**Attribute sources must be trustworthy:**

- `subject.role` and `subject.teamIds`: from server-verified membership; not from the request body.
- `report.tenantId`, `report.classification`, `report.state`: from the actual resource; not from the query string.
- `verifiedObjectActions`: ACL/grants verified for the **exact actor, report, and tenant**, not an arbitrary permission set sent by the client.
- `recentMfaAtMs`: from an authenticated session/trusted assurance mechanism, not from an `mfa=true` header.
- `exportPurposeApproved`: from an approval workflow/trusted source, not merely a self-declared "purpose" string from the client.

The `authorizeReport` function is a **pure PDP**, so it has no side effects. Nor does it perform field reduction, auditing, transactions, or CSV generation: those belong to the PEP and the business layer.

### Endpoints must load attributes from the actual resource

```ts
async function readReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const membership = await loadActiveMembership({
      userId: principal.id,
      tenantId: request.params.tenantId,
    });
    if (!membership) return forbidden();

    // Do not trust reportId or tenantId as proof of permission.
    const report = await db.reports.findOne({
      id: request.params.reportId,
      tenantId: membership.tenantId,
    });
    if (!report) return notFound();

    // Must query grants for the EXACT subject, resource, and tenant.
    const objectActions = await loadVerifiedObjectActions({
      userId: principal.id,
      reportId: report.id,
      tenantId: report.tenantId,
    });

    const context: Context = {
      nowMs: Date.now(), // Server clock.
      recentMfaAtMs: await verifiedMfaTime(principal),
      exportPurposeApproved: false, // Not needed for read action.
      verifiedObjectActions: objectActions,
    };

    const decision = authorizeReport(
      membership,
      "report.read",
      report,
      context,
    );
    if (decision.effect !== "ALLOW") return forbidden();

    // Projection/field-level policy must be applied if the report has
    // fields more sensitive than the classification of the whole report.
    const safeView = await buildAuthorizedReportView(
      membership, report,
    );
    await writeMandatoryReadAudit(principal.id, report.id);

    return ok(safeView);
  } catch (error) {
    await reportOperationalErrorSafely(error);
    return serviceUnavailable(); // Errors must not turn into PERMIT.
  }
}
```

This example is **pseudocode**: `authenticate`, `db`, `buildAuthorizedReportView`, and the helpers represent existing application APIs. In actual use, you must validate the schema of data received from HTTP/DB/services to prevent out-of-catalog roles or classifications from entering the policy unchecked.

For `report.update`, in addition to the ABAC decision you also need to **validate modified fields**, check state/`version` in an atomic update statement, and keep permissions consistent when membership/ACL changes concurrently. For `report.export`, you must apply the export action, generate files safely, enforce obligations, and re-check permissions per contract if a job runs in the background.

### What the illustrative code does not cover

The function does not fully represent field-level policies, delegated subjects, special tenant admins, currency/limit rules, or multi-level project hierarchies. Do not turn a short example into a "universal policy" by omitting product-specific conditions.

## 7. Attribute data: trustworthiness, freshness, and lifecycle

A logically correct ABAC policy can still grant permissions erroneously if **input attributes are wrong or stale**.

### Provenance and authority

| Attribute | Recommended trusted source | Issues to control |
| --- | --- | --- |
| Membership/role | IAM or tenant membership database | User changes role or leaves tenant |
| Team/project | Server-side project relationships | Member removed from team, document moved between teams |
| Classification | Metadata managed by resource service | Unauthorized downgrade, missing label, or label change |
| Owner | Actual resource in database | Client spoofs `ownerId` or owner changes |
| Clearance | Clearance approval mechanism | Never grant clearance solely from user self-declaration |
| MFA freshness | Verified authentication session | Expired session, spoofed timestamp, out-of-sync token |
| Purpose approval | Business approval workflow | Self-declared purpose does not equal approved purpose |
| Object grant | ACL/relationship for exact resource and action | Grant revoked while cache is not updated |

### How must missing attributes be handled?

Suppose `classification` of R-17 cannot be read because the metadata service fails. You cannot quickly default it to `internal` and allow access. When an attribute **mandatory for policy evaluation** is unavailable, the system must **not execute the action**, classify the error appropriately, and record monitoring telemetry.

Distinguish:

- **DENY:** policy checks completely and concludes the subject does not have permission.
- **NOT_APPLICABLE:** no policy grants permission for the request.
- **INDETERMINATE:** cannot evaluate due to error or missing mandatory trusted data.

Engines have different names for these, but **only a valid PERMIT** may proceed to execution. Database or PDP errors must never turn into an ALLOW result.

### Caching and permission revocation

To reduce latency, systems may cache memberships, teams, or policy decisions. Evaluate the risks:

1. The cache key must bind the exact `subject, action, resource, tenant`, and context factors affecting the decision.
2. TTL/version must reflect role/grant revocation requirements.
3. Changes to resource, classification, team, or policy must invalidate caches when needed.
4. Do not reuse a payload authorized for an admin to return verbatim to a less-privileged user.
5. For sensitive actions, re-evaluating permissions at commit time or data issuance time may be necessary.

If a user is removed from P-10 but old read permissions remain in cache for an hour, ABAC has evaluated against attributes that are **no longer true**. Permission revocation requires an explicit consistency strategy rather than just updating a single database row.

## 8. Combining rules, precedence, and deny by default

A system typically has multiple policies:

```text
P1: RBAC grants analyst role report.read
P2: ABAC requires subject.tenantId = report.tenantId
P3: Resource belongs to a team subject participates in or has an ACL
P4: classification does not exceed clearance
P5: DENY report.export when classification = restricted
```

**Do not combine rules as "a single Permit policy is enough"** if protective conditions must all hold simultaneously. For example, P1 allowing the analyst role to read must not automatically bypass P2 on tenant.

An ABAC decision can be structured as:

```mermaid
flowchart TD
    A["Request subject + action + resource + context"] --> B{"Valid identity and membership?"}
    B -- "No" --> Z["DENY / do not execute"]
    B -- "Yes" --> C{"Correct tenant?"}
    C -- "No" --> Z
    C -- "Yes" --> D{"Role allows action?"}
    D -- "No" --> Z
    D -- "Yes" --> E{"Relationship/grant matches resource?"}
    E -- "No" --> Z
    E -- "Yes" --> F{"Attributes and context satisfy policy?"}
    F -- "No / missing data" --> Z
    F -- "Yes" --> G["PERMIT with appropriate obligations"]
    G --> H["PEP verifies obligations, then executes"]
```

When using a policy engine with multiple rules, you must define the *combining* algorithm (for example **deny-overrides** for priority prohibitive conditions) and how **obligations** are merged. Behavior depends on the specific engine; never assume every system automatically prioritizes Deny the same way.

### Avoiding conflicting policies

Example:

- Policy A: analyst may read their team's reports.
- Policy B: `restricted` documents may only be viewed by users with corresponding clearance.
- Policy C: tenant admin may read all reports in the tenant.

If P3 is implemented as `OR role = tenant_admin` outside other protective conditions, an admin could read unauthorized `restricted` data. Explicitly specify **whether admin permissions must obey classification and tenant**, and test edge cases.

## 9. Server-side ABAC: not just for a single GET

**Server-side evaluation** must cover every entry point capable of executing an action. Hiding a button in the frontend does not prevent a user from calling the API directly.

| Operation path | What to check | Common mistakes |
| --- | --- | --- |
| `GET /reports/:id` | Correct tenant, scope, classification, and read permission | Guessing IDs to read other reports (BOLA/IDOR) |
| `PATCH /reports/:id` | Has update, valid state, field allowlist, consistent version | Read access also allows editing |
| `POST /reports/:id/export` | Dedicated export, valid purpose and MFA, authorized dataset | Read access allows exporting everything |
| `GET /reports` / search | Filter by permissions before returning list, count, pagination, snippets | Listing exposes out-of-scope reports |
| `POST /reports/bulk-update` | Check each report and state conditions | Checking only the first ID then updating the whole batch |
| GraphQL/field resolver | Permissions at record level and field level | Returning `salary` field in nested resolver |
| PDF/CSV worker | Initiator's permission/delegation, valid time and scope | Service account bypasses checks |
| File download/signed URL | Permission to issue URL, expiration, and reusability | URL can be shared beyond authorized scope |
| Cache/search index | Keyed and filtered by tenant, subject, appropriate classification | Low-privilege user receives admin cache |
| WebSocket/RPC | Check action/resource on each sensitive event | Authenticating only the initial connection |

### Field-level sensitivity and derived data

An `internal` report may contain a `salary` field at the `confidential` level. If a general policy only evaluates the report's classification, sensitive fields can leak. Field-level controls, projection, or masking must follow policy:

```json
{
  "id": "R-17",
  "title": "November Report",
  "department": "Finance"
}
```

This is an example response for someone not permitted to view salary; the backend **must not return salary and only hide it in the UI**. For exports, aggregates, or PDFs, you must check **all data actually output**, including attachments and inferred results.

### Write operations and race conditions

A request may get ALLOW while a report is still `draft`. Then someone else transitions the report to `published` before the update statement runs. If the backend only checks once and writes unconditionally, the ABAC condition "only edit draft" can be bypassed.

A constrained write statement protects state:

```sql
UPDATE reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :verifiedReportId
  AND tenant_id = :verifiedTenantId
  AND state = 'draft'
  AND version = :expectedVersion;
```

If exactly one record is not updated, return a conflict or re-evaluate according to the workflow. And if membership/grants can be revoked concurrently, checking only the report's `version` is **not enough**: you need a transaction model or consistent permission re-check matching business requirements.

## 10. Testing ABAC with decision tables

Good tests must vary **each attribute group** in subject–action–resource–context. Testing only `admin` and `viewer` roles will not catch wrong-tenant, wrong-team, classification, or time bugs.

Assumed test fixture:

```text
Lan:
  tenant A, analyst, active
  teamIds = [Finance]
  clearance = confidential
  object grant on R-18: report.read
R-17:
  tenant A, team Finance, confidential, draft
R-18:
  tenant A, team HR, internal, draft
R-19:
  tenant B, team Finance, internal, draft
R-20:
  tenant A, team Finance, restricted, draft
R-21:
  tenant A, team Finance, internal, published
```

| Case | Subject, action, resource, context | Expected |
| --- | --- | --- |
| 1 | Lan `report.read` R-17 | **ALLOW** |
| 2 | Lan `report.read` R-18 with read grant on exact ID | **ALLOW** if other conditions are valid |
| 3 | Lan `report.export` R-18 with only read grant and not in HR team | **DENY** because grant does not cover export |
| 4 | Lan `report.read` R-19 tenant B | **DENY** |
| 5 | Lan `report.read` R-20 restricted | **DENY** due to clearance |
| 6 | Lan `report.export` R-17, unapproved purpose | **DENY** |
| 7 | Lan `report.export` R-17, valid purpose, MFA 2 minutes ago | **ALLOW** if other conditions hold |
| 8 | Lan export R-17, MFA 10 minutes ago | **DENY** in example policy |
| 9 | Lan export R-17, client-supplied `mfaAtMs` | **Do not use self-declared data** as basis for ALLOW |
| 10 | Lan uses analyst role to `report.update` R-17 | **DENY** because role does not allow update |
| 11 | Editor A assigned to edit `published` R-21 | **DENY** due to state |
| 12 | Report missing trusted classification | **Do not execute**; evaluation error / deny per contract |
| 13 | Lan's membership is no longer `active` | **DENY** |
| 14 | R-17 changes team while request is running | **Do not execute** based on invalidated scope |
| 15 | Two requests update the same report/version | Do not commit two updates violating policy |
| 16 | List and search queries include tenant B report | Do not return out-of-scope records/metadata |
| 17 | Export worker when delegated grant has expired | **Do not execute** action |
| 18 | PDP times out or returns indeterminate result | **Fail closed**, do not release data |
| 19 | PERMIT includes mask obligation but PEP does not support it | **Do not release original data** |
| 20 | Low-privilege user requests cached payroll admin report | Do not receive privileged payload |

Test both **policy unit tests** and **integration tests through real endpoints**. A correct `authorizeReport` function cannot protect an endpoint that forgets to call it. For Deny cases, verify no database writes occur, no CSV/PDF is released, and no metadata leaks through errors, counts, or caches.

### Test pseudocode samples

```ts
test("cannot read report from another tenant", async () => {
  const response = await api.get("/tenants/B/reports/R-19")
    .asUser("lan-tenant-A");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("Finance");
});

test("read permission does not imply export permission", async () => {
  const response = await api.post("/tenants/A/reports/R-17/export")
    .asUser("lan-tenant-A")
    .withUnapprovedPurpose();

  expect(response.status).toBe(403);
  expect(await exportedFiles.countFor("R-17")).toBe(0);
});
```

Pseudocode depends on the specific test framework and API contract. The value lies in verifying **outcomes and side effects**, not just code paths inside the policy function.

## 11. Auditing and ABAC policy lifecycle management

Because ABAC uses more attributes, tracing **why** a decision was made becomes critical. Audits should record necessary metadata and be protected separately:

```json
{
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "R-17",
  "decision": "DENY",
  "reasonCode": "EXPORT_PURPOSE_NOT_APPROVED",
  "policyVersion": "report-abac-v3",
  "correlationId": "req-901"
}
```

Do not log tokens, passwords, raw report contents, salaries, or unnecessary personal data. Internal reason codes can reveal information about resources; API responses to unauthorized callers should avoid exposing sensitive details.

An ABAC policy requires a governance lifecycle:

1. **Define versioned policies:** specify subject, action, resource, attributes, data sources, Deny/Allow conditions, and obligations.
2. **Review with business/security owners:** verify intended semantics, tenant scope, and impact on existing roles.
3. **Decision-table testing:** include Permit, Deny, missing/invalid attribute, concurrent update, and bypass-path cases.
4. **Controlled rollout:** monitor shifts in Deny/Permit counts; do not use feature flags to open permissions by default.
5. **Changes and revocation:** update policies, memberships, classifications/grants, and caching mechanisms under consistency constraints.
6. **Auditing and explainability:** retain policy version and reason codes to investigate when users report "I used to be able to view this, now I'm blocked."

Avoid scattering out-of-sync policies across frontend, APIs, batch jobs, and workers. Even when using a centralized PDP, every PEP must enforce decisions properly and know how to handle policy service failures.

## 12. Scenario exercise

A contract approval system has two tenants A and B. The policy is as follows:

- `legal_reviewer` has `contract.read` within assigned projects.
- `legal_approver` may `contract.approve` if in the right tenant, the contract is `submitted`, and the approver **is not the submitter**.
- For `restricted` contracts, the approver also needs corresponding clearance.
- Contracts from another tenant are always blocked.
- `contract.export` is a separate action, requiring an export grant and watermark + audit obligations.
- If mandatory attributes are missing or the policy service fails, do not execute.

Data:

| Entity | Attributes |
| --- | --- |
| An | Legal approver of tenant A, clearance confidential, belongs to project P-1 |
| Binh | Legal reviewer of tenant A, clearance restricted, belongs to P-1 |
| C-10 | tenant A, project P-1, confidential, `submitted`, submitted by Lan |
| C-20 | tenant A, project P-1, restricted, `submitted`, submitted by An |
| C-30 | tenant B, project P-1, internal, `submitted` |

**Decide and state the conditions:**

| Request | Answer |
| --- | --- |
| An approves C-10 | **ALLOW** if role and remaining conditions are valid |
| An approves C-20 | **DENY**, both the submitter and lacks restricted clearance |
| An approves C-30 | **DENY**, different tenant despite same project name |
| Binh reads C-20 | **ALLOW** if role, scope, and other conditions are valid |
| Binh approves C-10 | **DENY**, reviewer role does not grant approve action |
| An exports C-10 with only approve | **DENY** without an export grant |
| An approves C-10 when contract has transitioned to `approved` | **DENY**, invalid state |
| An approves when server cannot load classification | **Do not execute**, handle as appropriate evaluation error |
| Export worker when PDP returns Permit but watermark fails | **Do not issue download file** because mandatory obligation is incomplete |

**Advanced question:** If Binh is transferred to another team but an old token still contains team P-1, what can happen if the API only trusts an unexpired token?

**Hint:** Permissions on P-1 could continue to be used even though actual membership was revoked. You need policies for attribute freshness, token/cache TTL, version/epoch, or server-side current team checks appropriate to revocation requirements and action risk. Do not "patch" the issue by letting everyone with `legal_reviewer` read the entire tenant.

## Key takeaways

**Attribute-based authorization (ABAC)** evaluates permissions based on **attributes of the subject, action, resource, and context**, rather than relying solely on role names. In practice, ABAC is commonly combined with **RBAC, per-object permissions, and tenant isolation** to decide precisely who can do what on which resource, and when. Attribute data must come from trusted sources, be updated promptly, and be checked on the **server**; missing or erroneous results must never turn into Permit. Policies must be **deny by default, fail closed**, enforce mandatory obligations as well, be tested with an attribute matrix, and write controlled audit logs.
