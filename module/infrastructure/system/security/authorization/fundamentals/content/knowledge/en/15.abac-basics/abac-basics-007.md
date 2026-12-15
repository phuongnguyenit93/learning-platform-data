# Attribute source in ABAC: Choosing the right data sources for authorization decisions

In **Attribute-Based Access Control (ABAC)**, a system does not merely ask what role a person holds; it also evaluates **attributes** describing that person, the action, the resource, and the environment. For example: “only someone belonging to the report's tenant, holding the required security clearance, and using a verified session may read a confidential report.”

However, a logically sound ABAC expression can still grant unauthorized access if its inputs come from an **untrusted source**, are stale, belong to the wrong tenant, or are missing. A client might send `{"role":"admin","classification":"public"}`; if the PDP trusts those fields, the policy can be manipulated. Therefore, **where an attribute comes from, who owns it, how much it can be trusted, and whether it is still valid** matter just as much as “how attributes are compared.”

This lesson belongs to the **ABAC Basics** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. Its focus is **Attribute source**—attribute data sources for authorization over subject, action, resource, and context. The lesson connects ABAC with RBAC, object- and tenant-level permissions, server-side enforcement, policies, auditing, and access-control testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Classify attributes by **subject, action, resource, and environment/context** and identify the authoritative source for each.
2. Distinguish **client-supplied data**, **claims inside verified tokens**, **server-queried metadata**, and **system-derived attributes**.
3. Explain the role of the **PIP** in supplying attributes to the **PDP**, alongside the responsibilities of the **PEP** and **PAP**.
4. Design an attribute contract covering data types, provenance, tenant, update timestamps, freshness, and versioning.
5. Handle missing data, schema mismatches, conflicting sources, network errors, and stale caches according to **fail closed**.
6. Write and test server-side ABAC decisions to prevent object/tenant privilege escalation, reliance on stale claims, and TOCTOU bugs.

## 2. What facts does an ABAC decision need?

Consider the request:

```http
PATCH /api/reports/R42
Authorization: Bearer <verified-access-token>
Content-Type: application/json

{"title":"New plan"}
```

Suppose the business policy is:

> Allow editing a report only when the subject is active, holds `report:update` permission in the active tenant, the report resides in that tenant, the caller is the owner or assigned editor, the report is in `draft` status, and the session meets required security conditions.

The PDP needs an appropriate set of attributes:

| Group | Example attributes | Why needed |
|---|---|---|
| **Subject** | `subject.id`, `subject.active`, `subject.rolesByTenant`, `subject.clearance` | Caller identity, status, roles, and clearance level |
| **Action** | `action = report:update` | Identifies the requested business operation |
| **Resource** | `report.id`, `report.tenantId`, `report.ownerId`, `report.status`, `report.classification` | Identifies exact target object, owner, tenant boundary, and operational conditions |
| **Context/environment** | `activeTenantId`, `session.valid`, `session.mfaVerifiedAt`, server time | Verifies session, active tenant, and contextual conditions |

**Authentication** verifies who the caller is, whereas **authorization** decides whether that caller may perform `report:update` on **R42** in the **current context**. A JWT having a valid `sub` does not automatically make owner, resource status, or membership attributes trustworthy.

An RBAC permission such as `editor` can contribute to an ABAC decision; it **never overrides** tenant, ownership, classification, or `locked` state policies on its own.

## 3. What is an attribute source? “Having data” vs. “trusting data”

An **attribute source** is the origin or authoritative provider of an attribute used in an authorization decision. A source may be an identity store, entitlement service, session store, resource database, policy service, gateway-verified network signal, or a value computed by the server at evaluation time.

In authorization architecture, the **Policy Information Point (PIP)** is typically the component responsible for **retrieving, normalizing, and supplying attributes** to the PDP. A PIP may query multiple sources; it does not have to be a single service or database table.

### Classifying sources by trust and responsibility

| Source | Examples | Usable directly to grant access? |
|---|---|---|
| **Verified identity provider / session store** | `subjectId`, valid session, active tenant, MFA | Yes, within the attributes that source truly governs and its validity window |
| **Directory / entitlement service** | Account active, memberships, tenant-scoped roles and permissions | Yes, if authoritative, authenticated, and sufficiently fresh |
| **Resource database / service** | `resource.tenantId`, owner, ACL, status, classification | Yes, when querying the exact record and validating data |
| **Server-controlled context source** | System clock, operational environment state | Yes, provided source quality/accuracy meets policy |
| **Signature-verified JWT** | `sub`, `scope`, some role claims | Only within designed scope and freshness; a valid token does not guarantee roles were not revoked |
| **Client-sent path/query/body/headers** | `reportId`, `tenantId`, `isAdmin=true`, `X-Role: admin` | Must not be used as **permission evidence** without checking authoritative sources |
| **Derived values from trusted attributes** | `sameTenant = subject.tenant == resource.tenant` | Yes, if inputs are verified and the calculation is well defined |

**Not all client-sent data is useless.** `reportId` in a URL is a **candidate identifier** for the server to locate the report; `startDate` is request data usable for filtering; `selectedTenant` may indicate user selection. Yet these values **become authorization facts only after the server confirms their meaning and constraints**. For example, when selecting a tenant, the server must verify membership before treating it as a valid active tenant.

## 4. Binding every attribute to an authoritative source

ABAC design starts with an **attribute inventory**. Before writing policies, the team identifies who owns the data, where it is read from, its schema, freshness, and sensitivity for each key:

| Attribute | Authoritative source | Risk of choosing the wrong source |
|---|---|---|
| `subject.id` | Identity middleware verifying issuer/audience/signature/session | Using client-supplied `userId` leads to impersonation |
| `subject.active` | Account directory / authoritative session state | Token still valid after account was disabled |
| `subject.rolesByTenant` | Entitlement / role assignment service | Using stale token roles or merging roles across tenants |
| `subject.memberTenantIds` | Tenant membership service | Role in tenant A applied to tenant B |
| `resource.tenantId` | Resource table / metadata service | Client edits body to spoof resource tenant |
| `resource.ownerId` | Resource database or relationship-owning service | Changing ID in URL to read/edit unassigned records |
| `resource.classification` | Classification service or governed field with dedicated workflow | Missing label treated as `public` |
| `resource.status` | Workflow / resource service | Allowing edits to finalized/locked documents |
| `context.activeTenantId` | Authenticated session + membership verification | Accepting client `X-Tenant` as self-granted authority |
| `context.mfaVerifiedAt` | Authoritative identity / session service | Trusting `mfa=true` in JSON body |
| `context.now` | Properly operated server clock | Client sends fake timestamp to bypass limits |

An attribute may **appear in many places**, which does not mean every place has authority to **define its value**. For instance, a JWT carries a copy of `role=editor`, while the entitlement service manages current role revocation state. When fast revocation is required, the PDP must read or receive updates from the authoritative source rather than relying indefinitely on signed claims.

### Attribute sources for combined RBAC and ABAC

RBAC partially answers “which role grants which permission?”. ABAC adds “under what conditions?”. For the same `report:update`:

```text
subject.rolesByTenant["alpha"] contains "editor"   # role service
AND subject.memberTenantIds contains "alpha"       # membership service
AND resource.tenantId == "alpha"                   # resource database
AND resource.ownerId == subject.id                 # resource database + identity
AND resource.status == "draft"                     # workflow/resource database
AND context.sessionValid == true                   # session service
```

For the policy to be meaningful, **all six attributes must be fetched and verified with the right scope**. A valid permission cannot compensate for a wrong or missing `resource.tenantId`.

## 5. The PEP – PDP – PIP – PAP flow for retrieving attributes

| Component | Attribute-related responsibility |
|---|---|
| **PEP – Policy Enforcement Point** | Intercepts server requests, authenticates request context, requests a decision, and enforces only upon a valid `Permit` |
| **PDP – Policy Decision Point** | Determines attributes needed by policy, evaluates conditions and policy combining, returns decision |
| **PIP – Policy Information Point** | Connects to authoritative sources, normalizes, validates, returns attributes with provenance and errors |
| **PAP – Policy Administration Point** | Manages policies, attribute names/types, versions, and usage conditions |

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant E as PEP / API server
    participant D as PDP
    participant I as PIP
    participant S as Identity/Entitlement/Resource stores
    participant P as PAP / Policy store
    U->>E: PATCH /reports/R42
    E->>E: Authenticate; action=report:update, resourceId=R42
    E->>D: Evaluate(verifiedSubject, action, resourceId)
    D->>P: Fetch deployed policy/version
    P-->>D: Rules and required attributes
    D->>I: Fetch role, membership, resource, session
    I->>S: Query authoritative sources
    S-->>I: Attributes + version/timestamp data
    I-->>D: Normalized attributes or errors
    D->>D: Verify source, type, tenant, freshness; evaluate policy
    D-->>E: Permit / Deny / Indeterminate
    alt Permit and write constraints still hold
      E->>E: Execute strictly on checked resource
      E-->>U: Authorized result
    else No valid Permit
      E-->>U: Safe denial
    end
```

The diagram illustrates **PDP pull**: the PDP actively pulls attributes from the PIP. Systems may also use **PEP push**: the PEP fetches data through trusted PIP adapters and sends them with the request to the PDP. In both models, sources must be controlled and client-asserted attributes rejected. The PDP can cache PAP-distributed policies instead of calling the PAP on every request.

### Fetch only the attributes the policy needs

You do not necessarily need to load every user and resource field for every request. If the `report:read` policy does not care about `resource.locked`, there is no need to fetch lock state just for reads; if `report:update` depends on `locked` and ownership, fetching them is mandatory. Selective retrieval lowers latency and limits unnecessary handling of sensitive data.

In complex engines, a PDP may call the PIP in multiple rounds because it must know `resource.type` before selecting dependent policies/attributes. The design must bound rounds, timeouts, and overall deadlines so requests do not hang.

## 6. Attribute contract: schema, provenance, version, and freshness

To make attributes trustworthy, the system needs an **attribute contract** rather than an unstructured JSON object.

Example lookup request from PDP:

```json
{
  "requestId": "req-802",
  "subjectId": "u-17",
  "sessionId": "verified-session-reference",
  "resource": { "kind": "report", "id": "R42" },
  "requiredAttributes": [
    "subject.active",
    "subject.rolesByTenant",
    "subject.memberTenantIds",
    "resource.tenantId",
    "resource.ownerId",
    "resource.status",
    "context.activeTenantId"
  ]
}
```

`sessionId` is illustrated as an identifier **issued by the authentication middleware**, not a string the PIP trusts straight from the client. The PDP–PIP channel must authenticate services and authorize queries for the corresponding attribute types.

Illustrative response:

```json
{
  "requestId": "req-802",
  "attributes": {
    "subject.active": true,
    "subject.rolesByTenant": { "alpha": ["editor"] },
    "subject.memberTenantIds": ["alpha"],
    "resource.tenantId": "alpha",
    "resource.ownerId": "u-17",
    "resource.status": "draft",
    "context.activeTenantId": "alpha"
  },
  "sourceVersions": {
    "subject.rolesByTenant": "entitlement-rev-63",
    "resource.status": "report-version-18"
  },
  "retrievedAt": "2026-11-28T10:00:00Z",
  "schemaVersion": "authz-attributes-v2"
}
```

This is an **example contract**, not a mandatory standard format. Elements that must be clearly specified:

- **Types and value domains:** `subject.active` must be boolean, `tenantId` a valid identifier, `classification` within an allowlist; never coerce arbitrary strings to truthy.
- **Authoritative sources:** who has authority to update roles, classification, sessions, and resource ownership.
- **Identity and scope match:** subject ID in the response must match the authenticated identity; resource ID/type and tenant must match the requested resource.
- **Freshness:** maximum acceptable data age and how caches are invalidated upon permission revocation.
- **Versioning/consistency:** role revision, resource version, policy version; do not merge disparate snapshots without understanding the consequences.
- **Completeness:** a missing policy-required field is an evaluation error, not equivalent to `false`, `[]`, or `public`.
- **Source security:** service authentication, least privilege for the PIP, secure transport, and selective logging.

## 7. Missing attributes, type mismatches, and source conflicts: Never guess permissions

The PDP must distinguish **valid values that fail conditions** from **lack of trustworthy facts to evaluate**:

| PIP data | Meaning | Handling |
|---|---|---|
| `rolesByTenant["alpha"] = []` from right source, valid schema | Looked up; user has no role in alpha | Grant no role-based permission |
| `rolesByTenant["alpha"]` key missing when policy requires it | Missing/undefined attribute | `Indeterminate`; PEP blocks |
| `resource.status = "locked"` matching schema | Document is locked | `Deny` when policy forbids edits |
| `resource.classification = null` unsupported by policy | Missing required value | Never coerce to `public`; block |
| `subject.active = "false"` (string) | Type mismatch; string `"false"` can be truthy in code | Schema error; block |
| PIP timeout, network error, service error | Cannot obtain trustworthy attributes | `Indeterminate`; PEP blocks |
| Session store says activeTenant A, resource DB says tenant B | Real data violates tenant boundary | `Deny` |
| Conflicting role sources | Unclear which source is authoritative or data changed | Follow approved source-precedence rule; if not safely resolvable, block |

**Default deny**: no policy permits → deny. **Explicit deny**: an applicable policy actively denies. **Fail closed**: policy cannot evaluate reliably due to errors or missing facts → do not execute the action. Internal result categories may vary across engines, yet the PEP **accepts only a valid `Permit`**.

### Avoid favoring the “more permissive source”

For instance, an old JWT states `role=editor`, while the current entitlement service says it was revoked. If the entitlement service is the authoritative source for current roles, never pick the JWT role simply because it grants access. If policy allows tokens to carry roles for a bounded duration, you must **explicitly design revocation commitments**, token lifetimes, and usage bounds—never silently switch sources during failures.

## 8. TypeScript example: Reading attributes from multiple sources and evaluating ABAC

This example uses a reporting API. The PEP supplies the verified identity and server-mapped action. The PIP gathers subject, session, and resource facts; the PDP fails safely when information is missing. Networked PIP responses are typed as `unknown` to emphasize **runtime schema validation**, rather than using `as` casts in place of validation.

```ts
type Action = "report:read" | "report:update";
type Effect = "Permit" | "Deny" | "Indeterminate";

type VerifiedIdentity = { subjectId: string; sessionId: string };
type AuthzRequest = {
  identity: VerifiedIdentity;
  resourceId: string;
  action: Action; // chosen by handler, never accepted from request body
};

type SubjectFacts = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  rolesByTenant: Record<string, string[]>;
  clearance: "standard" | "restricted";
};

type SessionFacts = {
  subjectId: string;
  valid: boolean;
  activeTenantId: string;
};

type ReportFacts = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "restricted";
  status: "draft" | "locked";
  version: number;
};

interface PIP {
  getSubject(id: string): Promise<unknown>;
  getSession(id: string): Promise<unknown>;
  getReport(id: string): Promise<unknown>;
}

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
  resourceVersion?: number;
};

const POLICY_VERSION = "report-authz-v4";
const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const isString = (v: unknown): v is string =>
  typeof v === "string" && v.length > 0;
const isStringList = (v: unknown): v is string[] =>
  Array.isArray(v) && v.every(isString);

function isSubject(v: unknown): v is SubjectFacts {
  if (!isRecord(v) || !isRecord(v.rolesByTenant)) return false;
  return isString(v.id) && typeof v.active === "boolean" &&
    isStringList(v.memberTenantIds) &&
    Object.values(v.rolesByTenant).every(isStringList) &&
    (v.clearance === "standard" || v.clearance === "restricted");
}

function isSession(v: unknown): v is SessionFacts {
  return isRecord(v) && isString(v.subjectId) &&
    typeof v.valid === "boolean" && isString(v.activeTenantId);
}

function isReport(v: unknown): v is ReportFacts {
  return isRecord(v) && isString(v.id) && isString(v.tenantId) &&
    isString(v.ownerId) &&
    (v.classification === "public" || v.classification === "restricted") &&
    (v.status === "draft" || v.status === "locked") &&
    typeof v.version === "number" &&
    Number.isSafeInteger(v.version) && v.version >= 0;
}

async function authorize(req: AuthzRequest, pip: PIP): Promise<Decision> {
  const deny = (reasonCode: string, resourceVersion?: number): Decision => ({
    effect: "Deny", reasonCode, policyVersion: POLICY_VERSION, resourceVersion,
  });
  const indeterminate = (reasonCode: string): Decision => ({
    effect: "Indeterminate", reasonCode, policyVersion: POLICY_VERSION,
  });

  let subjectRaw: unknown, sessionRaw: unknown, reportRaw: unknown;
  try {
    [subjectRaw, sessionRaw, reportRaw] = await Promise.all([
      pip.getSubject(req.identity.subjectId),
      pip.getSession(req.identity.sessionId),
      pip.getReport(req.resourceId),
    ]);
  } catch {
    return indeterminate("pip_unavailable");
  }

  if (reportRaw === null) return deny("resource_not_found");
  if (!isSubject(subjectRaw) || !isSession(sessionRaw) || !isReport(reportRaw))
    return indeterminate("missing_or_invalid_attributes");

  // Verify returned records match the exact requested subject/session and resource.
  if (subjectRaw.id !== req.identity.subjectId ||
      sessionRaw.subjectId !== subjectRaw.id ||
      reportRaw.id !== req.resourceId)
    return indeterminate("attribute_identity_mismatch");

  if (!subjectRaw.active || !sessionRaw.valid)
    return deny("inactive_account_or_session", reportRaw.version);

  const tenant = sessionRaw.activeTenantId; // confirmed by session store
  if (!subjectRaw.memberTenantIds.includes(tenant) ||
      reportRaw.tenantId !== tenant)
    return deny("tenant_boundary", reportRaw.version);

  // Policy requires the tenant's role array to exist and match schema.
  const roles = subjectRaw.rolesByTenant[tenant];
  if (!Array.isArray(roles))
    return indeterminate("missing_tenant_roles");

  if (reportRaw.classification === "restricted" &&
      subjectRaw.clearance !== "restricted")
    return deny("insufficient_clearance", reportRaw.version);

  if (req.action === "report:read") {
    const allowed = roles.includes("viewer") || roles.includes("editor");
    return allowed
      ? { effect: "Permit", reasonCode: "read_allowed",
          policyVersion: POLICY_VERSION, resourceVersion: reportRaw.version }
      : deny("missing_read_grant", reportRaw.version);
  }

  if (req.action === "report:update") {
    const allowed = roles.includes("editor") &&
      reportRaw.ownerId === subjectRaw.id && reportRaw.status === "draft";
    return allowed
      ? { effect: "Permit", reasonCode: "update_allowed",
          policyVersion: POLICY_VERSION, resourceVersion: reportRaw.version }
      : deny("update_conditions_not_met", reportRaw.version);
  }

  return deny("unsupported_action", reportRaw.version);
}
```

**Reading the example's outcomes:**

- `isSubject`, `isSession`, and `isReport` validate data types before use. `active="false"` (a string) will fail the boolean validator.
- `subject.id`, `session.subjectId`, and `resource.id` must match the **authenticated/normalized** request identifiers, preventing the PIP from returning an unrelated record.
- `rolesByTenant[tenant]` reads roles solely within the **active tenant**, never merging roles across different tenants.
- The `editor` role alone is insufficient to edit: the report must also match tenant, owner, status, and classification.
- Network errors, missing metadata, or schema-invalid facts return `Indeterminate`; **the PEP must block** rather than treating them as permission.

This code snippet **does not cover timeouts, service-to-service authn, per-source versions, caching, policy combining, or MFA controls**. In production, PIP adapters need bounded deadlines, trusted connections, and provenance/freshness metadata; the PDP or PEP must handle policy versions and obligations. If the client carries a token with action-limiting scopes, verify those scopes as an additional guardrail.

### Server-side PEP enforcing the decision

```ts
// Pseudocode: helpers depend on application framework and database.
async function patchReportHandler(req: HttpRequest, pip: PIP) {
  const identity = requireVerifiedIdentity(req);
  const reportId = req.params.reportId;
  const decision = await authorize({
    identity, resourceId: reportId, action: "report:update",
  }, pip);

  await auditDecision(identity.subjectId, reportId, decision);
  if (decision.effect !== "Permit") return forbidOrUnavailable(decision);

  const patch = validateEditableFields(req.body); // title/description only
  const updated = await updateReportIfCurrent({
    id: reportId,
    expectedVersion: decision.resourceVersion!,
    verifiedIdentity: identity,
    patch,
  });
  return updated ? okResponse(updated) : conflictOrNotFoundResponse();
}
```

`updateReportIfCurrent` must re-verify critical conditions at write time (tenant, owner, status, and version) using an appropriate transaction/conditional update. The handler example shows **where the PEP lives**, not a complete implementation. Never use `req.body.tenantId` or `req.body.ownerId` to make authorization decisions; never write to the database using a `resourceId` different from the object the PDP evaluated.

## 9. Freshness, caching, and permission revocation

ABAC can fail even when every attribute was accurate at one point in time. Example:

```text
09:00  PIP caches Alice's editor role.
09:05  Administrator revokes the editor role in the entitlement source.
09:10  Alice submits report:update.
09:10  PDP uses the 09:00 cache and returns Permit if freshness is unchecked.
```

If a system promises that a revoked role takes effect immediately or within a tight window, **caching must honor that commitment**. Solutions include risk-appropriate TTLs, event-driven invalidation, revision checks, or re-reading the authoritative source for sensitive actions. No single default TTL fits all workflows.

### Cache keys must include scope

Never cache roles solely by `subjectId` and reuse them across all tenants. Attribute/decision cache keys must reflect scope and factors that can alter the decision:

| Cache type | Attributes/keys to consider | Risk if omitted |
|---|---|---|
| Membership/roles | Subject, tenant, source, revision, max age | Tenant A role applied in tenant B |
| Resource metadata | Resource type, canonical ID, tenant/namespace, version | Another object's decision or data reused |
| Session/MFA | Session ID, subject, state, expiration, MFA timestamp | Expired session or stale MFA reused |
| Authorization decision | Subject, action, resource, tenant, policy version, and dependent attributes | `Permit` reused after policy/owner/status changes |

There is no automatic consistent snapshot when a PDP calls different sources. A response might contain a fresh role from entitlement alongside a stale `resource.ownerId` from the database. For high-risk operations, design versioning, transactions, conditional writes, or re-checks within the consistency bounds the system can guarantee.

### TOCTOU: Attribute valid at check time, invalid at execution time

```text
T1: PDP reads report.status = draft, version = 18 -> Permit.
T2: Another workflow changes status to locked, version = 19.
T3: API attempts to write using the decision based on version 18.
```

One database-level safeguard:

```sql
UPDATE reports
SET title = :validatedTitle, version = version + 1
WHERE id = :verifiedReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

If affected rows equal `0`, do not report success. For roles/memberships residing in another service, choose an appropriate consistency and revocation strategy; a single SQL statement does not automatically create a distributed transaction across systems.

## 10. Safety rules for context sources and client-carried data

Some environmental attributes are harder to verify than database records:

- **Time:** use the server clock and clear timezone/schedule rules; never trust client-asserted `requestedTime` to bypass business-hour restrictions.
- **Client IP:** understand the trusted proxy chain. Clients can spoof `X-Forwarded-For` if the gateway fails to block/overwrite it; extract the IP via safely configured reverse-proxy infrastructure. IP/geolocation should not be the sole identity proof.
- **Device/trust:** a client-asserted `deviceTrusted=true` flag is insufficient; signals need an actual verification source and appropriate expiration.
- **MFA:** rely on a verified identity/session service, never a JSON body or merely a UI “verified” message.
- **Resource classification labels:** never default to `public` when data is missing or a classification service errors. Store in a pending-classification state with restricted access policy.
- **Active tenant:** if clients may select a tenant via path/header, the server must verify membership and session context; never treat that selection as “permission evidence.”

Specifically, **client-derived** attributes (device geolocation, device clock, feature flags) may assist UX or risk scoring, but should not be elevated into strong authorization evidence without an appropriate verification process.

## 11. Security and privacy when the PIP aggregates attributes

The PIP may read more information than an end user is allowed to see. Thus **least privilege** applies to the attribute-supply system itself:

1. **Service authentication:** PDP/PIP use dedicated service identities over authenticated channels, never implicitly trusting internal IPs.
2. **Query only needed attributes:** if policy only needs tenant and role, do not ship full personal profiles, tokens, or documents.
3. **Least privilege on data sources:** the PIP should not hold permissions to modify roles/ACLs just to serve read queries; separate read and admin privileges.
4. **Validate and normalize:** enforce schema versions, data types, canonical identifiers, and approved source mappings; never silently replace errors with permissive defaults.
5. **Tenant isolation:** validate query scopes, cache keys, and target objects; prevent cross-tenant data mixing if internal IDs collide.
6. **Control logs and traces:** log sources, versions, reason codes, and latency; avoid logging full sensitive attributes or unnecessary identifiers.
7. **Operational monitoring:** track PIP timeouts, schema mismatches, missing attributes, cache staleness, and `Indeterminate` decisions.

For auditability, a decision record may include `requestId`, verified subject ID, action, resource type/ID, tenant, policy version, effect, reason code, attribute source/version, and evaluation timestamp. Having enough detail to investigate **does not require** storing raw sensitive attribute values.

## 12. Attribute source test matrix

Suppose Alice belongs to tenant `alpha`, holds the `editor` role, and owns `R42`; the report is `draft` with `public` classification. Tests must verify **attribute provenance and trustworthiness**, not merely feed a pre-built object into the PDP.

| ID | Scenario | Expected outcome |
|---|---|---|
| A01 | Attributes from right sources, valid account/session, editor is owner | `Permit` for `report:update` if all conditions met |
| A02 | Client sends `{"roles":["admin"]}`, PIP returns roles without editor | Do not grant access from body |
| A03 | Client sends `tenantId=alpha`, resource DB says `beta` | `Deny` due to tenant mismatch |
| A04 | Client changes URL from `R42` to another user's report | Decision evaluated on real record; never reuse `R42`'s owner |
| A05 | PIP returns `subject.active="false"` (string) | Schema error, no access granted |
| A06 | Role PIP legitimately returns `rolesByTenant.alpha=[]` | No role-based grant; `Deny` unless another allow path exists |
| A07 | PIP omits `rolesByTenant.alpha` | `Indeterminate`; PEP blocks |
| A08 | Report PIP omits required `classification` | Never default to `public`; PEP blocks |
| A09 | PIP unresponsive/timeout | `Indeterminate`; no side effects |
| A10 | Session has different subject ID than directory | Access denied due to identity mismatch |
| A11 | Resource metadata carries a different ID than requested | Never use mismatched metadata to grant access |
| A12 | Token has old role, entitlement revoked | Honor authoritative source and freshness/revocation SLA |
| A13 | Tenant A role cache reused for tenant B request | Test must catch this; no cross-tenant grant |
| A14 | Report flips from `draft` to `locked` before write | Conditional update blocks stale operation |
| A15 | Client spoofs IP header with unauthenticated gateway | Spoofed header not treated as trusted attribute |
| A16 | Valid `editor` role, `restricted` resource classification, low clearance | `Deny` per ABAC |

Unit test example for `authorize`:

```ts
const subject = {
  id: "alice", active: true,
  memberTenantIds: ["alpha"],
  rolesByTenant: { alpha: ["editor"] },
  clearance: "standard",
};
const session = {
  subjectId: "alice", valid: true, activeTenantId: "alpha",
};
const report = {
  id: "R42", tenantId: "alpha", ownerId: "alice",
  classification: "public", status: "draft", version: 18,
};
const req: AuthzRequest = {
  identity: { subjectId: "alice", sessionId: "session-1" },
  resourceId: "R42", action: "report:update",
};

function fakePip(
  overrides: Partial<{ subject: unknown; session: unknown; report: unknown }> = {},
): PIP {
  return {
    getSubject: async () => overrides.subject ?? subject,
    getSession: async () => overrides.session ?? session,
    getReport: async () => overrides.report ?? report,
  };
}

expect((await authorize(req, fakePip())).effect).toBe("Permit");
expect((await authorize(req, fakePip({
  subject: { ...subject, rolesByTenant: { alpha: [] } },
}))).effect).toBe("Deny");
expect((await authorize(req, fakePip({
  subject: { ...subject, active: "false" },
}))).effect).toBe("Indeterminate");
expect((await authorize(req, fakePip({
  report: { ...report, tenantId: "beta" },
}))).effect).toBe("Deny");
expect((await authorize(req, fakePip({
  report: { ...report, classification: undefined },
}))).effect).toBe("Indeterminate");
```

These `expect` calls assume Jest/Vitest. `fakePip` illustrates substituting inputs, not an integration test against real sources. Note that `??` in the helper only works for fixtures that do not need to simulate `null`; when testing non-existent resources, build a helper that distinguishes **omitted key** from **key with value null**.

Integration tests must prove: middleware does not trust role headers/bodies, real PIP reads tenant/owner strictly from authoritative sources, caches use proper keys and freshness, PDP handles timeouts properly, PEP blocks whenever `Permit` is absent, and the database stays unchanged when a resource is locked or permissions are revoked.

## 13. Scenario exercise

A multi-tenant document platform has three information sources:

- **JWT** containing `sub="mai"` and `role="editor"` issued 30 minutes ago.
- **Entitlement service** just removed Mai's editor role in tenant `north`, while keeping Mai's membership there.
- **Document database** records document `D9` as belonging to tenant `south`, owner Bình, classification `restricted`.

Mai sends the request:

```http
PATCH /documents/D9
X-Tenant: north
X-Role: admin

{"title":"Edited","classification":"public","ownerId":"mai"}
```

**Answer:**

1. Which source must each critical request attribute come from? Can `X-Role` and body `classification`/`ownerId` be trusted?
2. Is a still-valid JWT sufficient to prove Mai is still an editor in `north`? Which revocation commitment does the decision depend on?
3. If Mai is a member of `north` yet `D9` belongs to `south`, what must the PDP conclude?
4. If the entitlement service times out during evaluation, how must the PDP and PEP respond?
5. If a report/document changes tenant or state right after the PDP checks it, what control is needed at write time?

**Hint:** Identity comes from the verified token/session, role/membership from the authoritative entitlement source, owner/tenant/classification from the database, and active tenant from membership-verified session context. Never trust self-asserted body/header claims. Document `D9` is outside the active tenant and must be denied; revoked roles must not be reused in violation of freshness SLAs. If the PIP fails, no safe `Permit` exists. At write time, use transactions/conditional checks against ID, tenant, owner, status, and version.

## 14. Key takeaways

**Attribute source** is the trust foundation of ABAC. A policy condition is only as sound as its attributes' **authoritative source, accurate identity binding, valid data type, matching tenant scope, and appropriate freshness**. The PIP supplies facts, the PDP evaluates policies, the PEP enforces decisions on the server, and the PAP manages policies. Signed claims, client bodies, caches, or records missing attributes must never be elevated into permission evidence. When required facts are missing or sources are untrusted, fail closed; testing, versioning, and auditing prove decisions remain sound when the system changes or experiences failures.
