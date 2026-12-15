# Subject attribute

## Learning objectives

After this lesson, you will be able to:

1. Define a **subject attribute** in ABAC, distinguishing it from identity, role, action, resource, and environment attributes.
2. Identify commonly used subject attributes: `subjectId`, principal type, account status, department, access clearance level, groups, membership, tenant scope, and delegation status.
3. Verify the **provenance, scope, freshness, and integrity** of subject data; avoid trusting roles, departments, or clearances self-declared by the client.
4. Write policies combining **RBAC + ABAC + object permissions/ACL + tenant**, with safe denial behavior when critical facts are missing.
5. Build TypeScript examples for server-side PDP and PEP, audit decisions, and test scenarios involving spoofing, attribute changes, permission revocation, and cross-tenant access.

## 1. What is a subject attribute?

In **Attribute-Based Access Control (ABAC)**, authorization decisions are made based on **verified attributes** of the subject, action, resource, and execution context. A general expression:

```text
decision = evaluatePolicy(
  subjectAttributes,
  actionAttributes,
  resourceAttributes,
  environmentAttributes
)
```

A **subject attribute** is a fact describing the **subject requesting to perform an action**. A subject/principal can be a user, service, workload, background job, or an entity authenticated by the system.

For example, Lan logs into the document management system of tenant North. Information about Lan may include:

```json
{
  "subjectId": "user:lan",
  "principalType": "user",
  "accountEnabled": true,
  "clearance": "confidential",
  "membershipAtNorth": {
    "active": true,
    "role": "editor",
    "departmentId": "finance"
  }
}
```

This is an **example internal server data model**, not a payload that a client can send itself to obtain permissions. `subjectId` must come from valid authentication; `clearance`, `departmentId`, `role`, and membership status must come from authoritative managed data sources.

These attributes help answer the question: **"Who is requesting, and what trustworthy policy-relevant characteristics does that subject have?"** They **cannot answer on their own** whether Lan may view an arbitrary document. You must combine the actual action, tenant, state, classification, document owner/ACL, and context conditions.

## 2. Subject, subject ID, and subject attributes are not synonymous

A principal has an **identity**, whereas ABAC uses **attributes** associated with that principal. Some attributes may change over time or across tenants.

| Concept | Question | Example | Warning |
| --- | --- | --- | --- |
| **Principal/subject** | Which entity is sending the request? | User Lan or export service | Do not rely solely on display name |
| **Subject identifier** | Authenticated stable identifier? | `user:lan` | Client-sent `X-User-ID` header is not proof |
| **Subject attribute** | What relevant traits/privileges does the subject have? | `accountEnabled`, `clearance`, `departmentId` | Requires valid source, scope, and point in time |
| **Role assignment** | Which role was granted in which scope? | `editor@North` | Role at North does not apply at South |
| **Active role** | Which role is currently activated in the session/context? | active `editor` | Assignment does not necessarily mean activation |
| **Resource attribute** | What traits does the target object have? | `document.classification`, `ownerId` | Do not take classification/owner from client body |
| **Environment attribute** | Under what conditions does the request occur? | MFA just verified, server time | Do not treat client-declared timestamp or MFA as trustworthy |

For example, `departmentId="finance"` is an attribute attached to the subject or the subject's membership; `document.departmentId="finance"` is an attribute of the **resource**. A policy can compare the two values. If only one of the two exists, checking "same department" **lacks sufficient facts** to allow.

Similarly, `clearance="confidential"` describes the **subject's permitted access level**; `classification="confidential"` describes the **document's sensitivity**. The two values are written identically but play **different roles** in the decision formula.

## 3. Common groups of subject attributes

| Group | Illustrative attributes | Appropriate usage |
| --- | --- | --- |
| **Identity** | `subjectId`, `principalType` | Bind requests, check ACLs, distinguish user/service |
| **Account status** | `accountEnabled`, `locked`, `employmentStatus` | Deny users who are no longer active |
| **Organizational structure** | `departmentId`, `costCenter`, `teamId` | Restrict documents by department/project |
| **Roles and groups** | `roleAtTenant`, `groupIds` | Combine RBAC/group policy with ABAC |
| **Organizational scope** | `tenantMembership`, `orgId`, `projectMembership` | Prevent using permissions from another tenant |
| **Data access tier** | `clearance`, `dataAccessTier` | Compare against resource classification |
| **Approval authority** | `approvalLimit`, `spendingAuthority` | Check limits on the right action and unit |
| **Delegation status** | `delegationScope`, `delegationExpiresAt` | Constrain services/jobs acting on behalf of an actor |
| **Workload attributes** | `serviceId`, `serviceEnvironment`, `allowedTaskType` | Constrain tasks of services and background jobs |

The attribute names above are **illustrative only**. Each organization must define its own **schema, types, sources, and semantics**. For instance, `approvalLimit=50000000` is unsafe without knowing the currency, tenant, and applicable expense type.

### Relatively stable vs. volatile attributes

Some attributes change rarely, such as employee identifier; others change rapidly, such as active membership, account lock, or delegated status. Do not give all of them the same cache TTL.

- **Relatively stable:** principal type, issued employee ID; still require source and lifecycle verification.
- **Administratively volatile:** department, role, group, clearance, limits. Require synchronization, update detection, and revocation strategies.
- **Session/context volatile:** active role, session strength, active delegation. These may be modeled as subject/session/context attributes depending on the engine.

**Classification boundaries are not absolute.** One ABAC engine may treat multi-factor authentication as a context attribute, while another places it in the subject's session attributes. What matters is that the policy knows **who issued it, which principal/session it applies to, and whether it is still fresh**, not merely which field name was chosen.

## 4. Trusted data sources for subject attributes

An attribute only has security value when the system can prove its provisioning source and applicable scope. A common flow:

```mermaid
flowchart TD
    C[Client sends request] --> PEP[PEP: authenticate request and identify action]
    PEP --> ID[Identity provider / session]
    PEP --> PIP[PIP: HR, membership, role, and grant store]
    PEP --> DB[Business DB: actual resource]
    ID --> A[Verified Subject ID]
    PIP --> B[Subject attributes with trusted source]
    DB --> D[Resource attributes]
    A --> PDP[PDP evaluates policy]
    B --> PDP
    D --> PDP
    PEP --> PDP
    PDP --> DEC{Final decision PERMIT?}
    DEC -->|No| DENY[PEP denies, audits]
    DEC -->|Yes| ALLOW[PEP executes with server guards]
```

The **PIP (Policy Information Point)** may be an identity system, membership/role store, HR directory, or grant management service. The PIP provides facts; the **PDP (Policy Decision Point)** evaluates policies; the **PEP (Policy Enforcement Point)** must enforce the outcome; the **PAP (Policy Administration Point)** manages policy configuration and lifecycle.

| Attribute | Recommended source | What to verify |
| --- | --- | --- |
| `subjectId` | Server-verified session/token | Signature/session, issuer, audience, expiry, identity bound to request |
| `accountEnabled` | Identity directory or account service | Current status and effective timestamp |
| `departmentId` | Managed HR directory or membership store | Belongs to same actor, tenant, and organization namespace |
| `roleAtTenant` | Verified role binding/membership | Exact `subjectId + tenantId`, still active, not revoked |
| `clearance` | Access-level approval system | Belongs to actor, valid tier, version, and freshness |
| `groupIds` | Authoritative directory/group service | Nested group rules, revocation, tenant scope |
| `serviceEnvironment` | Workload identity and trusted deployment metadata | Do not take from caller query/headers |
| `delegationScope` | Server-issued delegation/job record | Exact initiator, action, tenant, resource, and expiration |

**A validly signed JWT does not by itself prove permission claims are still fresh.** A token may have a valid signature while a role has been revoked, or the token's `audience` is intended for a different service. Sensitive permissions require freshness requirements, introspection, permission epochs, or re-querying an authoritative source.

A `trusted=true` flag sent by the client proves nothing either. Trust must be a **property of the verification process**, not a self-declaration in the request.

## 5. Subject attributes must be scoped

For example, Lan belongs to two tenants:

```text
principalId = user:lan

tenant North:
  role = editor
  department = finance
  membership = active

tenant South:
  role = viewer
  department = support
  membership = active
```

If the application stores a global `subject.role = "editor"` field and uses it across all tenants, Lan could accidentally be allowed to edit data in South even though Lan is only a viewer there.

**Effective attributes** when evaluating a North request must be determined from the **exact North assignment and membership**; South requests need separate South facts. Even a global `clearance` must be checked by the policy to see whether it applies to the specific tenant/resource.

| Request | Subject attributes to check | Conclusion |
| --- | --- | --- |
| `document:update` at North | `roleAtNorth=editor`, North department, and ACL | May allow if other conditions pass |
| `document:update` at South | `roleAtSouth=viewer` | Must not use North's editor role to grant permission |
| `document:read` document D42 of North | North membership, clearance, and D42 grant | Role is only one component of the policy |
| `invoice:approve` invoice I17 of North | Approver role, limit, state, and creator | May need to forbid self-approval |
| Worker reads North document on behalf of Lan | Service principal, delegated actor, tenant, and job scope | Service privileges must not expand Lan's permissions |

The tenant in the URL/body is only the **target the caller is requesting**. The server must cross-check `resource.tenantId` from the DB, `membership.tenantId` from the PIP, and the tenant being processed. Never treat the client sending the same `tenantId` string in two places as valid proof.

## 6. Combining subject attributes with action, resource, and environment

An ABAC policy does not merely check "Lan is in Finance." Example rules when viewing/exporting a document:

1. The actor is authenticated and the account is active.
2. The actor has membership in the exact tenant of the document.
3. The actor's active role permits the `document:read` or `document:export` action.
4. `membership.departmentId` must match `document.departmentId`.
5. `subject.clearance` is high enough relative to `document.classification`.
6. The actor is the owner, has a share ACL, or the document is marked `visibility=department`.
7. The document is still `active` and mandatory authorization attributes are obtained from trusted sources.
8. For `document:export` or `confidential` documents, the example policy requires MFA verified within the **last 5 minutes**.

**This is an illustrative policy**, not a universal rule that every organization must check same-department or MFA for all confidential documents.

| ABAC component | Example | Role |
| --- | --- | --- |
| **Subject** | Lan active, clearance confidential, editor membership at North, department finance | Capabilities and status of the actor |
| **Action** | `document:read` or `document:export` | Business operation actually processed by the server |
| **Resource** | D42 in North, department finance, classification confidential, owner Lan, active | Target object requested |
| **Environment/context** | MFA verified 2 minutes ago, server time | Additional conditions |

Conditions are typically combined with **AND** logic:

```text
PERMIT if:
  authenticated(subject)
  AND subject.accountEnabled
  AND membership.activeFor(subject, tenant)
  AND roleAllows(action)
  AND resource.tenantId == tenant
  AND membership.departmentId == resource.departmentId
  AND clearanceRank(subject.clearance)
      >= classificationRank(resource.classification)
  AND (owner OR objectACL OR resource.visibility == department)
  AND resource.status == active
  AND (if policy requires MFA then recentVerifiedMFA)

All other cases: DO NOT grant PERMIT.
```

**No single condition guarantees sufficient permission.** The editor role cannot bypass clearance; confidential clearance cannot bypass tenant; belonging to the same department cannot bypass a private document's ACL; valid MFA does not replace business permissions.

### Example matrix

Assume D42 is in North/Finance, classified `confidential`, owned by Lan, and `active`.

| Actor and scenario | Action | Expected |
| --- | --- | --- |
| Lan active, editor North, Finance, confidential clearance, fresh MFA | `document:export` | `PERMIT` |
| Lan with same facts but MFA was 2 hours ago | `document:export` | `DENY` |
| Minh viewer North, Finance, internal clearance, has ACL | `document:read` D42 | `DENY` due to clearance |
| Hoa editor South, Finance, confidential clearance | `document:read` D42 | `DENY` due to tenant |
| Binh viewer North, Sales, confidential clearance, shared D42 | `document:read` D42 | `DENY` due to department policy |
| Mai viewer North, Finance, confidential clearance, but D42 is private with no ACL | `document:read` D42 | `DENY` |

If the business wants cross-department share recipients to be able to read, the **policy must be changed transparently** (e.g., adding an approved exception), rather than silently deleting the department condition during implementation.

## 7. ABAC is not synonymous with RBAC; roles can also be subject attributes

**RBAC** typically grants permissions via roles like editor/viewer. **ABAC** uses expressions across many attributes, such as department, classification, tenant, status, and time. The two models can be **combined**, without one needing to replace the other.

| Condition | Pure RBAC | Combined with ABAC |
| --- | --- | --- |
| `editor` has `document:export`? | Yes per permission mapping | Possible, **if** tenant, clearance, ACL, state, and MFA are valid |
| `viewer` has `document:read`? | Yes per role | Only on objects matching scope and classification |
| Actor works in Finance | Not necessarily considered | `subject.departmentId == resource.departmentId` |
| Actor has internal clearance | Not built into basic roles | Cannot read confidential-classified resources |
| North role used in South | Bug-prone if roles are global | Forces matching tenant membership and resource tenant |

Some ABAC engines represent `roles` as a set of subject attributes, but **being assigned a role** and **activating a role** (if the system has role activation) must still be distinguished. Do not pass all assigned roles to the PDP as if they were all active when the policy requires role activation.

Adding attributes also increases complexity: you must govern data sources, condition combinations, data types, fallbacks, and testing. **The more attributes without trusted sources, the higher the risk of erroneous decisions.**

## 8. Designing subject attribute schemas and lifecycles

A design checklist for each attribute:

| Question | Example good answer |
| --- | --- |
| **Name and type?** | `clearance: "public" \| "internal" \| "confidential"` |
| **Where is it managed?** | Clearance store approved by data security team |
| **Who is it bound to?** | Stable `subjectId` from IdP, not display name |
| **Scope?** | `roleAtTenant` binds subject and tenant |
| **Expiration?** | Grant `expiresAt` or effective `membershipVersion` |
| **Freshness?** | Max age by risk; sensitive permissions require fresher lookups |
| **Who can change it?** | Separate management workflow with audit and approval |
| **What if missing/invalid/conflicting?** | Do not grant permission; evaluation error or deny with clear reason |
| **Data minimization needed?** | PDP receives only fields actually needed for the action/resource |
| **How is it tested?** | Combinations of role, tenant, clearance, ACL, and revocation |

For example, the string `"Confidential"` differs from `"confidential"`. If code guesses values or compares strings lexicographically to determine clearance, it can grant permissions erroneously. Use an enum/allowlist and an **explicit precedence table**.

```ts
type Classification = "public" | "internal" | "confidential";

const clearanceRank: Record<Classification, number> = {
  public: 0,
  internal: 1,
  confidential: 2,
};

// Inputs are values already verified by runtime validation and the PIP;
// TypeScript annotations alone do not replace that verification step.
function hasSufficientClearance(
  subjectClearance: Classification,
  documentClassification: Classification
): boolean {
  return clearanceRank[subjectClearance] >=
    clearanceRank[documentClassification];
}
```

The snippet above is an illustrative expression using variables already verified in its enclosing scope. In real systems, tier comparisons are not always a linear order: some data labels require **categories/compartments**, consent, or separate project permissions; a "confidential" role does not automatically unlock all confidential data.

## 9. Building trusted facts and evaluating permissions

Before the PDP compares attributes, the PEP and PIP must ensure:

1. **Authenticated principal:** Session/token is genuinely bound to the actor; verify issuer, audience, and expiration when using tokens.
2. **Server-determined action:** `document:export` is mapped by the handler, never using a client-supplied `action=document:read` value.
3. **Resource from DB:** Actual document matching `id + tenantId`, along with accurate classification, department, owner, ACL, and status.
4. **Subject attributes from PIP:** Account, clearance, membership, and department are looked up by the authenticated `subjectId`, not by a client-declared ID.
5. **Freshness and integrity:** Do not use memberships or clearances that have been revoked/expired under consistency requirements; handle conflicts/missing data safely.
6. **Context from server/IdP:** Server clock, verified MFA timestamp, and other environment conditions have trusted sources.
7. **PEP enforcement:** Only a final `PERMIT` decision may proceed to read/write, apply obligations, and protect invariants at execution time.

```mermaid
sequenceDiagram
    actor U as Lan / Client
    participant PEP as API + PEP
    participant ID as Identity Provider
    participant PIP as Subject attribute PIP
    participant DB as Document DB
    participant PDP as Policy Decision
    U->>PEP: POST /tenants/North/documents/D42/export
    PEP->>ID: Verify token/session and MFA
    ID-->>PEP: Verified principal user:lan
    PEP->>PIP: Load subject + membership at North
    PIP-->>PEP: enabled, clearance, department, role
    PEP->>DB: Load D42 in tenant North
    DB-->>PEP: Verified resource facts
    PEP->>PDP: subject, action, resource, context
    PDP-->>PEP: PERMIT/DENY + reason, policyVersion
    alt Final decision PERMIT
        PEP->>DB: Create export with scope/version checks
        PEP-->>U: Valid result
    else Not PERMIT
        PEP-->>U: Reject, do not export data
    end
```

**Key point:** Attributes are **policy inputs**; the PDP cannot save a system if the PEP passes spoofed attributes. Conversely, a PDP returning `DENY` properly while another export path skips the PEP can still cause leaks. Both **accurate fact sources** and **enforcement points on every access path** are required.

## 10. TypeScript example: PDP using subject attributes

The following example policy evaluates `document:read` and `document:export`. Subject has `clearance`; membership contains department and role per tenant. Resource has classification, department, owner/ACL, status. For export or confidential documents, the policy requires MFA within 5 minutes.

### 10.1. Data contract

```ts
type Classification = "public" | "internal" | "confidential";
type TenantRole = "viewer" | "editor";
type DocumentAction = "document:read" | "document:export";
type Effect = "PERMIT" | "DENY";

type SubjectAttributes = {
  id: string;                   // Authenticated subject.
  kind: "user";
  accountEnabled: boolean;
  clearance: Classification;   // Managed clearance source.
  fetchedAtMs: number;         // Time PIP fetched trusted facts.
};

type TenantMembership = {
  subjectId: string;
  tenantId: string;
  active: boolean;
  role: TenantRole;
  departmentId: string;        // Subject attribute at tenant.
  fetchedAtMs: number;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  departmentId: string;
  ownerId: string;
  sharedWith: string[];
  visibility: "private" | "department";
  classification: Classification;
  status: "active" | "archived";
  version: number;
};

type VerifiedContext = {
  verifiedPrincipalId: string;
  activeTenantId: string;
  nowMs: number;               // Server clock.
  verifiedMfaAtMs: number | null; // From trusted IdP/session.
};

type Facts = {
  subject: SubjectAttributes | null;
  membership: TenantMembership | null;
  action: string;
  resource: DocumentResource | null;
  context: VerifiedContext | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "documents-subject-abac-v1";
const ATTRIBUTE_MAX_AGE_MS = 60_000;
const MFA_MAX_AGE_MS = 5 * 60_000;

const LEVEL: Record<Classification, number> = {
  public: 0,
  internal: 1,
  confidential: 2,
};

function isClassification(value: unknown): value is Classification {
  return value === "public" ||
    value === "internal" ||
    value === "confidential";
}

function isFresh(fetchedAtMs: number, nowMs: number): boolean {
  return Number.isSafeInteger(fetchedAtMs) &&
    fetchedAtMs >= 0 &&
    fetchedAtMs <= nowMs &&
    nowMs - fetchedAtMs <= ATTRIBUTE_MAX_AGE_MS;
}

function result(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
```

### 10.2. Document read/export policy

```ts
function evaluateDocumentAccess(facts: Facts): Decision {
  const { subject, membership, resource, context, action } = facts;

  if (action !== "document:read" && action !== "document:export") {
    return result("DENY", "UNSUPPORTED_ACTION");
  }
  if (!subject || subject.kind !== "user" ||
      subject.accountEnabled !== true ||
      typeof subject.id !== "string" || !subject.id ||
      !isClassification(subject.clearance)) {
    return result("DENY", "INVALID_SUBJECT");
  }
  if (!context ||
      context.verifiedPrincipalId !== subject.id ||
      typeof context.activeTenantId !== "string" ||
      !context.activeTenantId ||
      !Number.isSafeInteger(context.nowMs) ||
      context.nowMs < 0) {
    return result("DENY", "UNTRUSTED_CONTEXT");
  }
  if (!membership || membership.active !== true ||
      membership.subjectId !== subject.id ||
      membership.tenantId !== context.activeTenantId ||
      (membership.role !== "viewer" && membership.role !== "editor") ||
      typeof membership.departmentId !== "string" ||
      !membership.departmentId) {
    return result("DENY", "NO_VALID_TENANT_MEMBERSHIP");
  }
  if (!isFresh(subject.fetchedAtMs, context.nowMs) ||
      !isFresh(membership.fetchedAtMs, context.nowMs)) {
    return result("DENY", "STALE_SUBJECT_ATTRIBUTES");
  }

  if (!resource ||
      typeof resource.id !== "string" || !resource.id ||
      typeof resource.tenantId !== "string" ||
      resource.tenantId !== context.activeTenantId ||
      typeof resource.departmentId !== "string" ||
      !resource.departmentId ||
      typeof resource.ownerId !== "string" || !resource.ownerId ||
      !Array.isArray(resource.sharedWith) ||
      !resource.sharedWith.every(id => typeof id === "string" && !!id) ||
      (resource.visibility !== "private" &&
       resource.visibility !== "department") ||
      !isClassification(resource.classification) ||
      !Number.isSafeInteger(resource.version) ||
      resource.version < 0) {
    return result("DENY", "INVALID_OR_OTHER_TENANT_RESOURCE");
  }
  if (resource.status !== "active") {
    return result("DENY", "RESOURCE_NOT_ACTIVE");
  }
  if (membership.departmentId !== resource.departmentId) {
    return result("DENY", "DEPARTMENT_MISMATCH");
  }
  if (LEVEL[subject.clearance] < LEVEL[resource.classification]) {
    return result("DENY", "INSUFFICIENT_CLEARANCE");
  }

  const hasObjectAccess =
    resource.ownerId === subject.id ||
    resource.sharedWith.includes(subject.id) ||
    resource.visibility === "department";
  if (!hasObjectAccess) {
    return result("DENY", "NO_OBJECT_ACCESS");
  }
  // Viewer may read per illustrative policy; export requires editor role.
  if (action === "document:export" &&
      membership.role !== "editor") {
    return result("DENY", "EXPORT_REQUIRES_EDITOR");
  }

  const requiresMfa =
    action === "document:export" ||
    resource.classification === "confidential";
  if (requiresMfa) {
    const mfaAt = context.verifiedMfaAtMs;
    if (!Number.isSafeInteger(mfaAt) ||
        typeof mfaAt !== "number" ||
        mfaAt > context.nowMs ||
        context.nowMs - mfaAt > MFA_MAX_AGE_MS) {
      return result("DENY", "RECENT_MFA_REQUIRED");
    }
  }

  return result("PERMIT", "ABAC_CONDITIONS_MET");
}
```

**How to read the code:** `subject.clearance` and `membership.departmentId` are **subject attributes**; `resource.classification` and `resource.departmentId` are **resource attributes**. The `viewer/editor` role represents the RBAC part; comparing clearance/department is ABAC; owner/`sharedWith` is object-level permission; `tenantId` and MFA are scope/context conditions.

This is a **pure PDP**. It receives internal facts to compute an outcome; **it does not authenticate JWTs, read the database, or perform exports itself**. TypeScript unions do not automatically validate runtime JSON: **complete schema validation at the PEP/PIP** is still required. Freshness timestamps are only meaningful if assigned by a trusted system; a client sending `fetchedAtMs=Date.now()` does not make data trustworthy.

For simplicity, the code returns `DENY` when facts are invalid. A full policy engine may distinguish `INDETERMINATE` when the PIP fails and `NOT_APPLICABLE` when rules are out of scope; **the PEP must still not execute without a final `PERMIT` decision**.

## 11. PEP: loading subject attributes from trusted sources

The illustrative endpoint below enforces the `document:export` action on the server and queries data by the real tenant. **Never** accept role, department, clearance, or ACL from the body.

```ts
// PSEUDOCODE: helpers and database are illustrative interfaces.
async function exportDocumentHandler(request) {
  const identity = await verifyUserSession(request);
  if (!identity) return http(401);

  const path = parseDocumentPathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, documentId } = path.value;

  // These fields must be produced by server/PIP after verifying actor.
  let subject: SubjectAttributes | null;
  let membership: TenantMembership | null;
  let resource: DocumentResource | null;
  try {
    subject = await pip.loadSubjectAttributes(identity.subjectId);
    membership = await pip.loadTenantMembership(identity.subjectId, tenantId);
    resource = await db.documents.findFirst({
      where: { id: documentId, tenantId },
    });
  } catch (error) {
    auditAttributeLoadFailure({ actorId: identity.subjectId, tenantId });
    return http(503); // PIP error: disallow export.
  }
  if (!resource) return http(404);

  const facts: Facts = {
    subject,
    membership,
    action: "document:export", // Do not let client pick read.
    resource,
    context: {
      verifiedPrincipalId: identity.subjectId,
      activeTenantId: tenantId,
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: identity.mfaVerifiedAtMs,
    },
  };

  let decision: Decision;
  try {
    decision = evaluateDocumentAccess(facts);
  } catch (error) {
    auditPolicyFailure({ actorId: identity.subjectId, documentId });
    return http(503); // No valid PERMIT.
  }

  auditAuthorizationDecision({
    actorId: identity.subjectId,
    tenantId, documentId,
    action: facts.action,
    decision,
  });
  if (decision.effect !== "PERMIT") return http(403);

  // Execution function must re-guard tenant, clearance/permission,
  // ACL, and version per revocation contract at read/export time.
  return exportWithRevalidatedGuards({
    actorId: identity.subjectId,
    tenantId,
    documentId,
    expectedVersion: resource.version,
  });
}
```

**This is pseudocode, not a standalone runnable endpoint.** `verifyUserSession` must verify session/issuer/audience properly; the PIP must query **by the authenticated principal ID**, not by a client-declared `subjectId`. `loadTenantMembership` must return grants in the **exact tenant**. `exportWithRevalidatedGuards` must handle TOCTOU when the account is locked, clearance/membership changes, or the document changes classification/owner before export.

For large exports or background jobs, you must clearly design **when permissions are valid**: at request time, when the worker starts reading, and/or throughout reading depending on risk. Never allow `service:export-worker` to use broad privileges to export documents outside the actor's authorized scope.

## 12. Freshness, caching, and attribute revocation

Subject attributes are **not immutable**. They can change right between two requests, or during a long request.

| Change | Risk | Mitigation |
| --- | --- | --- |
| Lan's account is locked | Unexpired token used to access | Check account status with appropriate freshness |
| Lan transfers from Finance to Sales | Old department cache still matches Finance docs | Invalidate/reload attributes and re-evaluate |
| Clearance downgraded from confidential to internal | Continues reading confidential documents | Revoke permissions/cache; policy checks version or updated source |
| Editor role at North is revoked | Permissions from old JWT/role cache still work | Check membership version/epoch or appropriate TTL |
| Tenant membership is deleted | Still accesses old tenant's data | Verify exact tenant when exercising permission |
| Document changes classification or owner | `PERMIT` decision from old record | Conditional query, version/revalidation at execution point |
| Policy changes | Decision cache applies old policy | Include policy version in cache and validity management |

The `ATTRIBUTE_MAX_AGE_MS=60_000` example in code is an **illustrative assumption**, not a guarantee of immediate revocation. If the business requires blocking immediately upon clearance downgrade, there must be a stronger revocation/invalidation protocol, or re-verification at the authoritative permission source at access time. There is no single fixed TTL suitable for all data and risk levels.

**Cache keys must include decision dimensions:** subject, tenant, action, resource, policy/grant version, and dependent attributes. Caching `PERMIT` only by `userId` can erroneously open permissions when the actor switches tenants, actions, or resources.

## 13. Vulnerabilities related to subject attributes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| API trusts `{"clearance":"confidential"}` in body | Client self-escalates access | Load clearance from trusted PIP |
| Trusts unverified `X-Department: finance` | Bypasses same-department condition | Only use attributes from server-managed sources |
| Uses global role across all tenants | Cross-tenant privilege escalation | Membership and active role scoped to tenant |
| Validly signed token with revoked permissions | Post-revocation access | TTL/epoch/introspection/revalidation per contract |
| Missing subject attribute defaults high | `clearance=confidential` when PIP fails | Deny/fail closed; never infer favorable values |
| Comparing `clearance` via string/dynamic types | Erroneous tier decisions | Enum schema, precedence table, and testing |
| Using display name as `subjectId` | Person confusion, takeover via duplicate/rename | Stable ID from identity system |
| Checking only department, not ACL | Accesses private documents in same department | Combine object-level conditions |
| Checking only owner, not classification | Views data above clearance | Apply all mandatory conditions |
| Checking document D42 but reading D43 | BOLA/IDOR despite correct PDP | Bind resource ID from policy to actual operation |
| Conflating subject and service identity when acting for user | Confused deputy, export beyond actor's rights | Separate actor, executor, delegation scope |
| Blocking only in UI, no server PEP | API can still be called directly | Enforcement on all REST/gRPC/worker paths |
| Logging full claims/HR profile | Leaks HR info, ACLs | Log only needed facts, restrict access |

**Core point:** ABAC fails not only because of wrong conditional logic, but also because **input attributes come from the wrong source or wrong scope**. A mathematically sound department comparison rule is still dangerous if the department comes from the request body.

## 14. Auditing, privacy, and policy operations

When the PDP makes a decision, logs should help answer who requested, what action, which resource, and which policy version, **without copying the entire personal profile**.

| Audit field | Example | Purpose |
| --- | --- | --- |
| `timestamp`, `requestId` | Correlation ID | Link PEP, PDP, PIP, and actual operation |
| `subjectId`, `principalType` | `user:lan`, `user` | Authenticated identifier |
| `tenantId`, `action`, `resourceId` | `North`, `document:export`, `D42` | Scope evaluated |
| `decision`, `reason` | `DENY`, `INSUFFICIENT_CLEARANCE` | Explain decision |
| `policyVersion`, `attributeSnapshotVersion` | `v1`, authoritative version if any | Trace policy/fact changes |
| `attributeProvenance`/`freshnessOutcome` | `membership-store`, `fresh` | Distinguish source errors from policy errors |
| `executionOutcome` | `blocked`, `committed`, `failed` | Separate decision from execution outcome |

Do not log secrets, raw access tokens, cookies, unnecessary health/HR data, or full group lists. If the system uses sensitive clearances/departments, internal reason codes must be protected; public responses can return a generic `403` message so organizational structure/ACLs are not exposed.

**Lifecycle governance:** Each attribute should have an owner, update/approval workflow, defined source of truth, schema version, TTL or freshness requirement, deletion policy, and access control. A new policy must be tested with missing data, PIP errors, department changes, and tenant conditions before rollout. The PAP should manage policy changes, while identity/HR/membership systems manage attributes under appropriate workflows.

## 15. Subject attributes test matrix

Fixture: Lan has an authenticated identity, `accountEnabled=true`, `clearance=confidential`. Membership at **North** is `editor`, department `finance`, and active. Document D42 belongs to North, department finance, classification confidential, owned by Lan, `private`, `active`, version 7. The PIP provides a fresh subject/membership snapshot (10 seconds ago). MFA was verified 2 minutes ago; server time is valid. Policy is the sample in section 6.

| Case | Scenario | Expected PDP | Expected PEP/system |
| --- | --- | --- | --- |
| 1 | Lan exports D42 with complete facts | `PERMIT` | May export if read/write guards remain valid |
| 2 | Lan reads D42 with complete facts | `PERMIT` | Returns only data for exact resource |
| 3 | Lan has internal clearance instead of confidential | `DENY` | Cannot read/export D42 |
| 4 | Lan transfers to department sales | `DENY` | Does not use stale finance attribute |
| 5 | Lan's editor membership is revoked | `DENY` | Cannot export after revocation effective point |
| 6 | Lan only has South membership, requests North D42 | `DENY` | Does not use other-tenant permission |
| 7 | Actor is Minh but PIP returns Lan's attributes | `DENY` | Binds subject ID to exact session |
| 8 | Request body sends `clearance=confidential` while PIP returns internal | `DENY` | Does not trust body |
| 9 | Header `X-Role: editor` while membership is viewer | `DENY` for export | Does not escalate privileges |
| 10 | Lan is no longer `accountEnabled` | `DENY` | Does not grant permission |
| 11 | PIP fails to load clearance | No `PERMIT` | Fail closed, log source error |
| 12 | PIP returns unknown clearance `"super"` | `DENY` | Reject invalid schema data |
| 13 | Subject snapshot exceeds illustrative TTL | `DENY` | Reload facts; do not pass through |
| 14 | MFA was 2 hours ago | `DENY` | Cannot export/view confidential; may step-up |
| 15 | MFA timestamp is in the future relative to server | `DENY` | Disallow invalid timestamp |
| 16 | D42 moves to tenant South while request is still North | `DENY`/not found | No cross-tenant read |
| 17 | D42 becomes `archived` | `DENY` | Cannot export if policy only allows active |
| 18 | Private document not owned by Lan and not shared | `DENY` | Do not skip ACL check |
| 19 | D42 becomes `visibility=department`, Finance, viewer has sufficient clearance and fresh MFA | `PERMIT` for read | Only read action, not export by default |
| 20 | Viewer at North requests export of department document | `DENY` | Requires editor role per policy |
| 21 | PDP/PIP timeout/exception | No valid `PERMIT` | Do not export, do not fail-open |
| 22 | D42 changes classification before export executes | Old decision might be `PERMIT` | Revalidate per consistency contract |
| 23 | Client changes `documentId=D43` after checking D42 | Cannot use D42's `PERMIT` | Prevent BOLA/IDOR |
| 24 | Worker runs export on Lan's behalf with service token | Must evaluate service principal and delegation separately | Do not use broad service rights to bypass actor |

**Testing layers:**

1. **PDP unit tests:** test role, clearance, department, tenant, state, owner/ACL, MFA, missing values, wrong types, and TTL boundaries.
2. **PIP–PDP contract tests:** simulate valid, stale, failed snapshots, actor/tenant mismatch, revocation; confirm untrusted data never produces `PERMIT`.
3. **API/DB integration tests:** send spoofed role/clearance in body/headers, swap tenant and resource IDs; verify zero data leakage and zero unauthorized side effects.
4. **Concurrency/revocation tests:** downgrade clearance, switch department, lock account, or change classification between check and read/export; protect per authorization contract.
5. **Property-based tests:** if there is no same-tenant membership, if subject is disabled, or if clearance is lower than classification, **never `PERMIT`** for actions in the example policy.
6. **Other entry points:** GraphQL, gRPC, export workers, batch jobs, and internal APIs must all have equivalent PEPs, not just REST endpoints.

Do not only check status codes: for denied requests, verify data is not returned, export jobs are not created unauthorized, permissions are not escalated, and audit logs have appropriate reason codes.

## 16. Practice exercise

An enterprise manages data across two tenants North and South. Simple rules: users must be active, have membership in the right tenant, subject and document departments must match, clearance must be sufficient, and object-level permission must exist; `document:export` requires the editor role and recent MFA.

Explain each request:

1. An has confidential clearance, editor North/Finance, fresh MFA; wants to export document X in North/Finance, classification confidential, owned by An.
2. Binh has public clearance, editor North/Finance, fresh MFA; wants to export X.
3. Hoa has confidential clearance and editor South/Finance; wants to read X in North.
4. An sends body `{"clearance":"confidential","departmentId":"finance"}` while PIP indicates An transferred to Sales.
5. Mai has viewer role North, Finance department, confidential clearance, document X is shared with Mai; Mai wants to export X.
6. After PDP returns `PERMIT` for An, an administrator downgrades An's clearance to internal before the worker runs the export.
7. An export service account has permission to read North storage and receives a job containing self-declared `actorId=An`, `tenant=South`; should the service run automatically?

**Reference answers:**

| Item | Decision/behavior | Reason |
| --- | --- | --- |
| 1 | **May `PERMIT`** if document is active and remaining conditions hold | Subject, tenant, action, ACL, clearance, and MFA all pass |
| 2 | **`DENY`** | Editor role does not override classification; public clearance is insufficient |
| 3 | **`DENY`** | South role has no effect on North documents |
| 4 | **`DENY`** | Values in body do not replace department managed by PIP |
| 5 | **`DENY`** for export; may `PERMIT` for read if MFA is valid | ACL does not replace editor role for export action |
| 6 | Do not execute export when new clearance must take effect immediately | Previous decision may be stale; revalidation/guard needed |
| 7 | **No** without a valid verified job/delegation | Service privileges and initiator privileges are two separate conditions |

## 17. Key takeaways

**Subject attributes are facts describing an authenticated subject, not self-declarations from the client.** An attribute is only useful for ABAC when it has a **trusted source, exact scope, clear type/semantics, freshness, and revocation mechanism**. Always bind roles, departments, groups, clearances, or service grants to the exact **principal and tenant**; distinguish them from action, resource, and environment attributes. The PDP combines **RBAC, ABAC, ACL/object permissions, and tenant**, while the server-side PEP only lets an operation proceed when there is a **final `PERMIT` decision** and execution conditions remain valid. Missing facts, wrong-source facts, stale facts, or conflicting facts must **fail closed**, be audited, and be tested with spoofing, BOLA/IDOR, cross-tenant access, and revocation scenarios.
