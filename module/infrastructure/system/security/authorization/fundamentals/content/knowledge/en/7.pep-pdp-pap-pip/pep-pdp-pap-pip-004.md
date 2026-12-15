# Policy Information Point (PIP) — The Information Source for Authorization Decisions

> **Chapter:** PEP PDP PAP PIP  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Topic:** Role of the **Policy Information Point (PIP)** in supplying trustworthy attributes and relationships so the system makes accurate authorization decisions.

A user submits a request to update document `doc-42`. The system has authenticated the caller as `u17`, yet knowing identity alone is **not enough** to conclude whether they may edit the document. We still need to find out: is `u17` still a member of the tenant containing the document, what role do they hold, who owns the document, is the document locked, and are any current contextual restrictions in effect?

**Policy Information Point (PIP)** is the logical component that supplies the **attributes, facts, and relationships** required for policy evaluation. PIP can retrieve information from databases, identity management systems, membership services, business resource stores, or dedicated attribute services.

Crucially: **PIP supplies information; PDP makes the decision; PEP enforces it.** An answer like `role=editor` from PIP is not yet permission to modify every document.

After this lesson, learners will be able to:

- Explain PIP's responsibilities within the **PEP – PDP – PAP – PIP** architecture, and how information flows from data sources to decisions.
- Classify attributes of **subject, resource, action, and environment**, plus relationships supporting RBAC, ABAC, ACL/ReBAC, and multi-tenancy.
- Design PIP contracts with **trustworthy data sources, tenant scoping, explicit missing-data states, and clear errors**.
- Handle caching, data freshness, permission revocation, evaluation consistency, and state-change risks prior to execution.
- Create TypeScript/SQL examples and tests to prevent **BOLA/IDOR**, cross-tenant access, and authorization based on spoofed or stale data.

## 1. Where Does PIP Sit in the Authorization Architecture?

A common model divides responsibilities into four parts:

| Component | Acronym | Responsibility | Core Question |
|---|---|---|---|
| **Policy Enforcement Point** | **PEP** | Intercepts requests at API, service, or data layer; enforces results | "Should this request proceed?" |
| **Policy Decision Point** | **PDP** | Evaluates policies on provided facts | "ALLOW or DENY?" |
| **Policy Administration Point** | **PAP** | Manages, reviews, versions, and deploys policies | "Which authorization rules are currently active?" |
| **Policy Information Point** | **PIP** | Supplies relevant attributes and relationships for policy evaluation | "What facts are true about the caller, resource, and context?" |

Example:

~~~text
Request: u17 wants document.update on doc-42

PEP: There is a request to check.
PIP: u17 is editor in tenant t1, membership active;
     doc-42 belongs to t1, owner=u17, locked=false.
PDP: Policy permits editors to edit documents they own,
     within the same tenant, while unlocked.
PDP: ALLOW.
PEP: Execute update, guarding conditions at write time.
~~~

Diagram showing the data flow:

~~~mermaid
flowchart TD
    A[Client sends request] --> B[PEP in API or service]
    B --> C[Subject authenticated?]
    C -- No --> D[Deny]
    C -- Yes --> E[PDP needs facts to evaluate]
    E --> F[PIP supplies attributes]
    G[Identity / Membership / Resource / Context] --> F
    H[PAP manages approved policies] --> I[PDP evaluates rules]
    F --> I
    I --> J{Final decision}
    J -- ALLOW --> K[PEP executes within exact scope]
    J -- DENY or error --> L[PEP blocks]
    K --> M[Audit when needed]
    L --> M
~~~

In some implementations, **PEP fetches information first and passes it to PDP**; in others, **PDP queries PIP directly as needed**. Both are valid as long as data comes from trustworthy origins, tenant boundaries are preserved, and policies are enforced consistently.

PIP is an **architectural role**, not necessarily a standalone service. A repository reading memberships from a database or an adapter querying an identity system can fulfill the PIP responsibility.

## 2. Which Data Questions Does PIP Answer?

An authorization decision typically takes the form:

~~~text
Decision = evaluate(
  subject,
  action,
  resource,
  environment,
  policy
)
~~~

PIP clarifies values that authentication or URL inputs alone cannot reliably establish.

| Attribute Group | Examples | Common Sources | Impact on Decision |
|---|---|---|---|
| **Subject** | `userId`, `accountStatus`, department | Identity/account system | Is the subject valid and active? |
| **Tenant membership** | `tenantId`, `role`, `active`, `expiresAt` | Membership service / DB | Which organizations does the user hold permissions in? |
| **Resource** | `documentId`, `tenantId`, `ownerId`, `locked`, `classification` | Business data store | Does the object match policy scope and conditions? |
| **Relationship** | Owner, group member, ACL, approver | DB relationships / graph / ACL | Does the user hold an authorizing relationship with this exact object? |
| **Environment / context** | Server timestamp, achieved MFA level, session status | Server, verified session, context service | Are current usage conditions met? |
| **Organization / policy context** | Department, data region, contract status | Authoritative business system | Are there additional organizational constraints? |

**Action** is usually established by PEP from the business operation, such as `document.read` or `document.update`. PIP may supply attributes supporting actions, but clients must never be allowed to self-assert "action=admin" and have it treated as permission.

Attributes may be single values, lists, relationships, or query results. For instance, `departmentId=engineering` is an attribute; `isMemberOf(user, group)` is a relationship; `document.ownerId===user.id` is a condition evaluated by PDP from two attributes.

## 3. How Does PIP Differ from Authentication and Policy Decisions?

Consider a valid access token confirming `subject=u17`. Authentication middleware has verified signature, expiration, and token constraints. Still, any of these may hold:

- `u17` was suspended after the token was issued.
- `u17`'s `editor` role in tenant `t1` was revoked.
- `u17` is `admin` in `t1` but only `viewer` in `t2`.
- Document `doc-42` changed owner or was locked.

These **current** facts must come from appropriate sources, possibly via PIP. An authenticated token is **evidence of identity or verified-origin claims**, not proof that permission claims are still fresh. If role claims inside tokens are used, the system needs clear policies on trust, lifetime, revocation, and tenant scope.

Do not confuse these three questions:

| Stage | Question | Illustrative Output |
|---|---|---|
| **Authentication** | Who is the request coming from? | `u17` |
| **PIP** | Which facts are true and trustworthy? | `u17` is an active editor in `t1`; `doc-42` is unlocked |
| **PDP** | Given those facts, does policy allow it? | `ALLOW` or `DENY` |

**PIP does not grant access**, and returning `role=admin` does not mean the user can execute every action. PDP must still check the exact resource, tenant, and other conditions; PEP must ensure the decision is enforced.

## 4. Running Scenario: PIP in a Multi-Tenant Application

Suppose a document platform serves two companies:

~~~text
Tenant t1 (Acme)
  u17: editor, active
  u18: viewer, active
  u19: admin, active

Tenant t2 (Beta)
  u17: viewer, active
  u20: admin, active

Document doc-42: tenant=t1, owner=u17, locked=false
Document doc-43: tenant=t1, owner=u18, locked=false
Document doc-44: tenant=t2, owner=u20, locked=false
Document doc-45: tenant=t1, owner=u17, locked=true
~~~

Illustrative policy:

- Users must have active accounts and valid memberships in the document's tenant.
- `viewer` may read documents within the tenant.
- `editor` may read and update documents **they own**, if unlocked.
- `admin` may read, update, or delete documents in the tenant, but cannot modify/delete locked documents.
- Any action outside rules, cross-tenant access, or missing required data is denied.

### What Data Must PIP Supply for Each Request?

| Request | Facts PIP Must Supply | Expected Decision |
|---|---|---|
| `u17` updates `doc-42` | membership `editor@t1`; owner `u17`; `locked=false` | `ALLOW` |
| `u17` updates `doc-43` | membership `editor@t1`; owner `u18` | `DENY` |
| `u17` updates `doc-45` | membership `editor@t1`; owner `u17`; `locked=true` | `DENY` |
| `u17` reads `doc-44` | membership `viewer@t2`; resource belongs to `t2` | `ALLOW` |
| `u17` updates `doc-44` | membership `viewer@t2`; owner `u20` | `DENY` |
| `u19` reads `doc-44` | `u19` membership exists only in `t1`; document in `t2` | `DENY` |
| `u18` has t1 membership revoked then reads `doc-42` | Current membership invalid | `DENY` |

Crucially: **roles must be scoped**. If PIP returns `user.globalRole="admin"` when the system actually grants roles per tenant, PDP may emit `ALLOW` across organizational boundaries. Data contracts should express `(userId, tenantId, role, active)` without dropping the tenant.

## 5. Designing Trustworthy PIP Data Sources

PIP often aggregates data from multiple places; every attribute must have a clear **authoritative source**.

### 5.1. Authoritative Source Matrix

| Attribute | Source to Trust | Source Insufficient to Grant Access |
|---|---|---|
| `subject.id` | Auth middleware from verified session/token | Arbitrary `userId` in body |
| `account.suspended` | Current account record / identity service | Frontend-sent `isActive` flag |
| `membership.role` | Managed membership DB/service | `role` in query or request body |
| `resource.tenantId` | Server-side resource record | Tenant merely claimed in URL |
| `resource.ownerId` | Trusted owner/share relationship record | Client-supplied `ownerId` requesting access |
| `resource.locked` | Current workflow/resource state | `locked=false` inside update payload |
| `mfaSatisfied` | Verified session or MFA system | Client-sent "MFA done" checkbox |
| `currentTime` | Server-side clock per policy | Client-supplied timestamp |

External system data also requires source authentication, integrity checks, access control, and verified **attribute semantics**. For example, `role="owner"` on a project does not equate to document `owner` rights if two systems define "owner" differently.

### 5.2. Provenance and Data Quality

For critical attributes, know:

1. **Which source** produced this value?
2. Has the value been **authenticated and mapped to the right identity**?
3. Does it **belong to the exact tenant/resource** under evaluation?
4. **When** was the data read and could it have changed since?
5. How are missing, conflicting, or unavailable responses handled?

PIP need not return all this metadata on every call; however, the design needs ways to track versions/events, freshness, or cache age when risk requires.

### 5.3. Normalization and Schema Validation

If two systems represent statuses as `ACTIVE`, `active`, and `1`, PIP adapters must map to a unified schema with strict validation. Avoid loose coercion such as:

~~~ts
// Dangerous if string "false" has truthiness = true.
const active = Boolean(externalPayload.active);
~~~

Instead, validate types/values against an explicit contract. Missing fields must remain distinct from valid `false` values; an unrecognized role must be rejected or treated as a data error, never defaulting to `admin` or a high-privilege fallback.

## 6. PIP Contract: Requests, Results, and Errors

PIP should accept requests containing **verified/validated identifiers**, returning attributes with clearly defined states. Illustrative logical contract:

~~~ts
type AttributeQuery = {
  authenticatedUserId: string; // Supplied by trusted middleware
  requestedTenantId: string;   // Scope client wishes to act in
  documentId: string;          // Object client wishes to act on
};

type AttributeBundle = {
  subject: { id: string; suspended: boolean };
  membership: {
    userId: string;
    tenantId: string;
    role: "viewer" | "editor" | "admin";
    active: boolean;
  };
  document: {
    id: string;
    tenantId: string;
    ownerId: string;
    locked: boolean;
  };
};

type PipResult =
  | { kind: "FOUND"; attributes: AttributeBundle }
  | { kind: "NOT_FOUND" }
  | { kind: "UNAVAILABLE" };
~~~

Here, `requestedTenantId` and `documentId` serve solely as **selectors to look up information**. PIP is responsible for verifying the actual record belongs to the requested scope; they are not authorization evidence.

Distinguish:

- **`FOUND`**: attributes loaded and verified sufficiently for PDP evaluation.
- **`NOT_FOUND`**: membership/resource not found under this policy's lookup rules and scope; PEP may handle with `404` to avoid leaking existence.
- **`UNAVAILABLE`**: attribute provider failed or could not determine completeness; must never be treated as "empty attributes yet still permitted".

PIP itself does not need to return `ALLOW`/`DENY`. If required data is missing, the decision layer can express `INDETERMINATE`; at PEP, **without a trustworthy `ALLOW`, the action is not executed**.

Some domains distinguish "resource does not exist" from "user is not permitted to know the resource exists"; APIs must be consistent in using `403` or `404` to limit information disclosure.

## 7. TypeScript Example: Gathering Attributes for PDP

The following illustrates aggregating attributes from three trusted sources. This is architecturally illustrative code: `accounts`, `memberships`, and `documents` are repositories/server services that must be implemented with proper validation and query contracts.

~~~ts
type Role = "viewer" | "editor" | "admin";
type Subject = { id: string; suspended: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
};

type AuthorizationAttributes = {
  subject: Subject;
  membership: Membership;
  resource: Document;
};

type PipResult =
  | { kind: "FOUND"; data: AuthorizationAttributes }
  | { kind: "NOT_FOUND" }
  | { kind: "UNAVAILABLE" };

interface AccountRepository {
  findById(userId: string): Promise<Subject | null>;
}
interface MembershipRepository {
  findForUserAndTenant(
    userId: string,
    tenantId: string
  ): Promise<Membership | null>;
}
interface DocumentRepository {
  findByIdAndTenant(
    documentId: string,
    tenantId: string
  ): Promise<Document | null>;
}

async function loadAuthorizationAttributes(
  actorId: string,         // From authentication middleware
  tenantId: string,        // Parsed and validated
  documentId: string,      // Parsed and validated
  accounts: AccountRepository,
  memberships: MembershipRepository,
  documents: DocumentRepository
): Promise<PipResult> {
  try {
    const subject = await accounts.findById(actorId);
    if (!subject || subject.id !== actorId) {
      return { kind: "NOT_FOUND" };
    }

    // Role must be fetched within the requested tenant scope.
    const membership = await memberships.findForUserAndTenant(
      actorId,
      tenantId
    );
    if (!membership) return { kind: "NOT_FOUND" };

    // Do not query documents outside the selected tenant.
    const resource = await documents.findByIdAndTenant(
      documentId,
      tenantId
    );
    if (!resource) return { kind: "NOT_FOUND" };

    // Check invariants to detect mismatched source data.
    if (
      membership.userId !== actorId ||
      membership.tenantId !== tenantId ||
      resource.tenantId !== tenantId ||
      resource.id !== documentId
    ) {
      return { kind: "UNAVAILABLE" };
    }

    return {
      kind: "FOUND",
      data: { subject, membership, resource }
    };
  } catch (err) {
    // Log sanitized internal error at operational layer.
    return { kind: "UNAVAILABLE" };
  }
}
~~~

Note: TypeScript interfaces do not automatically guarantee runtime data from databases or external services conforms to schema. Adapters at data-source boundaries must verify that `role` belongs to valid enum values, `active`/`locked` are genuine booleans, and all IDs match accurately. If a repository returns invalid schema data, PIP must fail safely.

We intentionally **do not** take `role` or `ownerId` from the client-submitted body. Client changes to `role=admin` do not alter the trusted attributes supplied to PDP.

### Using PIP Attributes in PDP

A pure decision function receives the verified bundle:

~~~ts
type Action = "document.read" | "document.update" | "document.delete";

function decide(
  attributes: AuthorizationAttributes,
  action: Action
): "ALLOW" | "DENY" {
  const { subject, membership, resource } = attributes;

  if (subject.suspended || !membership.active) return "DENY";
  if (membership.userId !== subject.id) return "DENY";
  if (membership.tenantId !== resource.tenantId) return "DENY";

  if (action === "document.read") {
    // Example policy: active members can read within the tenant.
    return "ALLOW";
  }

  if (resource.locked) return "DENY";

  if (action === "document.update") {
    return membership.role === "admin" ||
      (membership.role === "editor" && resource.ownerId === subject.id)
      ? "ALLOW" : "DENY";
  }

  if (action === "document.delete") {
    return membership.role === "admin" ? "ALLOW" : "DENY";
  }

  return "DENY";
}
~~~

PIP provides `locked`, `role`, `ownerId`; PDP applies business rules to return `ALLOW` or `DENY`. Separating responsibilities enables independent testing: one test suite verifies PIP adapter accuracy, while another verifies policy against input facts.

## 8. Connecting PIP to an Endpoint Without Leaking Resources

An update endpoint should execute in sequence:

~~~ts
async function updateDocument(request: Request) {
  const authenticatedUser = request.authenticatedUser;
  if (!authenticatedUser) return response(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return response(400);

  const pip = await loadAuthorizationAttributes(
    authenticatedUser.id,
    tenantId,
    documentId,
    accounts,
    memberships,
    documents
  );

  if (pip.kind === "NOT_FOUND") return response(404);
  if (pip.kind === "UNAVAILABLE") return response(503);

  // PDP receives only server-sourced attributes.
  if (decide(pip.data, "document.update") !== "ALLOW") {
    return response(403);
  }

  const title = validateTitle(request.body.title);
  const changed = await documents.updateTitleWithGuard({
    tenantId,
    documentId,
    actorId: authenticatedUser.id,
    title
  });

  return changed ? response(204) : response(409);
}
~~~

In this example, `parseTenantId` and `parseDocumentId` merely validate input format. **Having a properly formatted ID does not imply permission on the object bearing that ID.**

`updateTitleWithGuard` names an operation that must **re-verify conditions at write time**: tenant, active membership, account, owner, role, and lock state. PIP facts gathered at read time may change before write commits (**TOCTOU**, *time-of-check to time-of-use* risk).

One cannot assume an `ALLOW` response grants permanent permission for subsequent changes. If immediate revocation enforcement is required during concurrent transactions, the system must design isolation, locking, or an appropriate synchronization mechanism.

## 9. SQL Queries as Attribute Sources and Tenant Boundaries

PIP often fetches memberships and resources from databases. With multi-tenant data, every query must preserve **exact resource identifiers** and **permission scope**.

Example membership lookup by `userId` and `tenantId`:

~~~sql
-- $1: userId from authenticated session
-- $2: tenantId parsed from route
SELECT m.user_id, m.tenant_id, m.role, m.active
FROM tenant_memberships AS m
WHERE m.user_id = $1
  AND m.tenant_id = $2;
~~~

And document lookup:

~~~sql
-- $1: documentId, $2: tenantId
SELECT d.id, d.tenant_id, d.owner_id, d.locked
FROM documents AS d
WHERE d.id = $1
  AND d.tenant_id = $2;
~~~

Variables must be passed via **query parameters**, never manual SQL concatenation. If IDs are only unique per tenant, `(tenant_id, id)` must be preserved from routes and repositories through cache keys and audits.

A statement protecting the update right at the database, illustrating the policy above:

~~~sql
-- $1: validated title
-- $2: documentId
-- $3: tenantId
-- $4: actorId from authenticated session
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $4
      AND m.active = TRUE
      AND u.suspended = FALSE
      AND (
        m.role = 'admin'
        OR (m.role = 'editor' AND d.owner_id = m.user_id)
      )
  )
RETURNING d.id;
~~~

Separating responsibilities for clarity:

- **PIP** fetches accurate attributes so PDP can decide.
- **PDP** evaluates policy for the request.
- **PEP/data layer** permits the action only when conditions hold, including volatile conditions at write time.

The SQL above is one operation-guarding layer, not a requirement that every policy be hand-written in SQL. Transactions, row-level security (RLS), or other unified mechanisms can be used; choices must align with data boundaries and be tested. If multiple layers enforce checks, rules must remain consistent to avoid divergence between decision and execution.

## 10. PIP, Caching, and Attribute Freshness

PIP may query multiple services; caching reduces latency, yet can retain **revoked permissions**.

Scenario:

~~~text
10:00  PIP caches: u17 is admin of t1
10:01  Administrator revokes u17's admin permission
10:02  PDP reads role=admin from stale cache
10:02  Decision ALLOW for document deletion
~~~

If deletion requires current permissions, caching produced the wrong decision.

Design should consider:

| Issue | Mitigation |
|---|---|
| **Cache key** | Include tenant, subject, and resource when object-dependent; never key multi-tenant memberships on `userId` alone |
| **Freshness** | Define TTL/`validUntil` by sensitivity; deletion or role edits typically need checks close to execution |
| **Revocation** | Provide event/invalidation, versioning, or re-reads from authoritative sources |
| **Policy changes** | Attribute caching and decision caching are distinct; account for policy changes too |
| **Cache failure/unavailability** | When required facts are missing, never default to ALLOW just to keep the system running |
| **Consistency** | Attributes fetched from multiple sources may reflect different timestamps; define suitable snapshot/freshness rules |

For ordinary low-risk reads, an organization may accept bounded cache staleness under an explicit policy. For administrative rights, sensitive data, or irreversible actions, prefer fresh attributes and additional verification.

**Distinguish attribute cache vs. decision cache:** Caching `role=editor@t1` stores one fact; caching `ALLOW document.update on doc-42` stores a conclusion derived from multiple facts and policies. Both require mechanisms to avoid misuse when memberships, resources, or policies change.

## 11. When PIP Lacks Facts or Sources Fail: Do Not "Fail Open"

Distinguish these states:

| State | Example | Safe Outcome |
|---|---|---|
| No membership | `u17` has never belonged to `t2` | Do not grant access in t2 |
| Expired/inactive membership | `active=false` or expired | Do not grant access |
| Resource absent in requested tenant | `doc-42` belongs to another tenant | Do not reveal out-of-scope resource |
| Missing mandatory attribute | Unable to read `ownerId` or `locked` | Do not grant access for actions depending on that attribute |
| PIP source error | Timeout to membership service | Do not assume role is admin; handle service error |
| Conflicting sources | Resource tenant in DB differs from search index | Block or follow defined authoritative source, and investigate |
| Invalid data | Role outside enum, malformed tenant ID | Data error; never default to high privileges |

At the policy layer, `INDETERMINATE` can express "insufficient basis to decide". At enforcement, **only a trustworthy final `ALLOW` permits processing**. The API contract may return `403`, `404`, or `5xx` depending on error origin and non-disclosure policy.

Some applications make certain resources public without login under a separate policy; that must be an **explicit allow rule**, not a fallback when PIP is unavailable.

## 12. PIP in RBAC, ABAC, Object-Level, and ReBAC Models

PIP becomes especially critical once policies go beyond flat role checks.

### RBAC: Role Attributes Must Be Scoped

~~~text
subject u17:
  role in t1 = editor
  role in t2 = viewer
~~~

Loading only `u17`'s "latest role" or "first role" can grant wrong permissions. PIP must supply **membership for the exact tenant**; PDP uses that role to evaluate the action.

### ABAC: Same Role, Two Resources, Two Decisions

~~~text
doc-42: owner=u17, locked=false
doc-43: owner=u18, locked=false
doc-45: owner=u17, locked=true
~~~

For `editor u17`, PDP permits updating only `doc-42`. PIP must return the exact owner and state of **each resource**, enabling policy to differentiate outcomes.

### Object-Level ACL: Per-ID Permissions

~~~text
(documentId=doc-43, userId=u17, permission=read)
(documentId=doc-43, userId=u19, permission=update)
~~~

If ACLs are used, PIP must query by **exact resource identifier and tenant**; an ACL carrying `docId=42` in tenant A must not apply to document ID 42 in tenant B.

### ReBAC: Inferring Permissions via Relationships

Example: "Users may read a document if they belong to a group shared on that document." PIP may return relationships:

~~~text
u17 --memberOf--> team-7
team-7 --canRead--> doc-43
doc-43 --belongsTo--> t1
~~~

PDP evaluates the relationship path per policy. Watch out for disbanded groups, removed members, expired relationships, or graph replication lag.

**Tenant boundaries must still be enforced** if mandatory for the product. An individual valid ACL/ReBAC path must not bypass tenant isolation on its own.

## 13. Common PIP Design Mistakes Creating Access Vulnerabilities

| Mistake | Symptom | Consequence |
|---|---|---|
| **Trusting client attributes** | `role=admin` or `ownerId=u17` in body used directly | Privilege escalation |
| **Dropping tenant in queries** | `findDocument(id)` lacks tenant scope | BOLA and cross-tenant data leak |
| **Merging roles across tenants** | Using `globalRole` instead of `role@tenant` | Tenant A admin can access tenant B |
| **Using revoked data** | Cached membership stays `active=true` | Sensitive operations continue to be permitted |
| **Defaulting missing attributes favorably** | Missing `locked` inferred as `false` | Locked documents become editable |
| **Wrong canonical ID** | PIP alias resolves to a different object than PEP writes | Policy evaluates the wrong object |
| **Not cross-checking multi-source attributes** | `membership.tenantId` and `resource.tenantId` differ yet ALLOW | Out-of-scope access |
| **PDP fails, PEP allows through** | PIP/PDP timeout treated as `ALLOW` | Fail-open |
| **UI-only checks** | Button hidden while endpoint skips PDP | Direct API calls succeed |
| **Skipping write-time re-checks** | Owner/locked changes after PIP step | TOCTOU vulnerability |

A practical rule: **an attribute holds security value only when its source, scope, semantics, and freshness fit the decision being made.**

## 14. PIP Observability, Auditing, and Data Protection

When debugging "why did PDP return DENY?", enough trace data is needed to identify what facts PIP supplied without flooding logs with sensitive data.

Example redacted evaluation record:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-81fd",
  "subjectId": "u17",
  "tenantId": "t1",
  "resourceType": "document",
  "resourceId": "doc-45",
  "action": "document.update",
  "pipSources": ["membership-db", "document-db"],
  "attributeState": "FOUND",
  "policyVersion": "documents.v3",
  "decision": "DENY",
  "reasonCode": "DOCUMENT_LOCKED"
}
~~~

Pay attention to:

- **Log results and sources at the needed level**: IDs, tenant, fact status, policy version, request ID, appropriate denial reason.
- **Never log tokens, cookies, secret values, or document content** merely to debug permissions.
- **Measure PIP source errors**: timeouts, missing data, stale cache rates, membership/resource lookup latency, indeterminate counts.
- **Monitor consistency** across sources when replication or async sync exists.
- **Control access to logs**; audit logs themselves contain info about users, tenants, and resources.
- **Separate decision outcome from execution outcome**: PDP `ALLOW` followed by a DB write blocked due to updated state does not mean the update succeeded.

In distributed systems, pass request/correlation IDs across PEP, PDP, and PIP so audit data can be joined. Log granularity and retention must follow security and operational requirements.

## 15. Multi-Layer Testing of PIP

**PIP contract tests** verify adapters return attributes from the right source, scope, and schema. **PDP unit tests** use fixed facts to verify policies. **API integration tests** confirm PEP actually fetches facts and enforces decisions without skipping any endpoint.

| Test Case | Facts or Scenario | What to Verify |
|---|---|---|
| Same-tenant membership | `u17` has `editor@t1` | Returns tenant-scoped role, not another tenant's role |
| Cross-tenant access | `u19` only has t1 membership, requests t2 doc | Neither grants access nor reveals t2 resource |
| Different owner | Editor wants to edit colleague's doc | PIP returns actual owner; PDP denies |
| Locked document | `locked=true` | Edit blocked even when editor is owner |
| Client self-asserted role | Body contains `role=admin` | PIP ignores or rejects self-asserted field |
| Malformed data schema | `active="false"` or unknown role | Does not grant access via loose coercion |
| Resource absent in tenant | ID exists in another tenant | Out-of-scope resource not returned |
| PIP timeout | Membership DB unresponsive | API does not execute action; error logged |
| Revoked membership | Cache holds stale role | Result obeys committed freshness and revocation policy |
| Change after evaluation | Document locked prior to write | Data layer blocks unauthorized write |
| Duplicate IDs across two tenants | `documentId=42` in t1 and t2 | ACL queried in exact scope without collision |
| Access via download/export | Same object has multiple read paths | Checks based on trusted attributes are not bypassed |
| Attribute logs | Trace has `tenantId` and `reasonCode` | No tokens, contents, or sensitive data leaked |

Example unit test for PIP consistency:

~~~ts
const result = await loadAuthorizationAttributes(
  "u17",
  "t1",
  "doc-42",
  fakeAccounts,
  fakeMemberships,
  fakeDocuments
);

expect(result.kind).toBe("FOUND");
if (result.kind === "FOUND") {
  expect(result.data.membership.userId).toBe("u17");
  expect(result.data.membership.tenantId).toBe("t1");
  expect(result.data.resource.tenantId).toBe("t1");
}
~~~

When building fake repositories, include cases returning **deliberately inconsistent data** and throwing errors; testing only happy paths will miss fail-open bugs. Test **two tenants and two documents with different owners**, swapping IDs in real APIs to check BOLA/IDOR.

## 16. Exercise: Identifying Attribute Sources and Safe Decisions

Use the policy from section 4. Answer on your own before viewing the answers:

1. `u17` is editor in t1 and viewer in t2; wants to edit `doc-44` in t2. What role must PIP return and what should PDP decide?
2. `u17` wants to edit `doc-42`. Client also sends `ownerId=u17` and `locked=false`. Should PIP trust those two fields?
3. `u19` is admin of t1, wants to read `doc-44` in t2. What minimal facts must be compared?
4. Membership DB is unavailable, yet `u17`'s cache records `role=admin@t1` from yesterday. Can the system automatically grant delete permission?
5. `u17` receives `ALLOW` to edit `doc-42`, then the document is locked before update. Which component must block the final mutation?
6. PIP looks up `documentId=42` while both tenants have a record with ID 42. What must be added to queries and cache keys?
7. `membership.active` is missing from an external payload. Code uses `active ?? true`. Is this safe?
8. PIP returns `ownerId=u17` while a search index returns `ownerId=u18`. Should we pick the "permissive" record so the request succeeds?
9. PIP reports `u17` belongs to `team-7`, but the group's read access on `doc-43` was revoked. Is checking group membership alone enough?
10. You need to investigate `DENY` causes in production. Which fields should be logged, and what data should be avoided?

**Suggested Answers:**

1. PIP must return **`viewer@t2`**; PDP **DENIES** update because the t2 role lacks edit permission.
2. **No.** Owner and lock status must come from trustworthy server-side resource data.
3. Verify **`u19`'s membership in t2** and **the actual tenant of `doc-44`**; admin in t1 grants no permissions in t2.
4. **Not by default.** Decisions must obey freshness and revocation requirements; without sufficiently trusted facts, block sensitive operations.
5. **PEP/data layer** must protect conditions at write time via conditional queries, transactions, or equivalent mechanisms.
6. Use **`(tenantId, documentId)`** in queries, related policies, and caches whenever IDs are only unique per tenant.
7. **No.** Missing mandatory status must not be interpreted as an active membership.
8. **No.** Follow the defined authoritative source, handle conflicts safely, and investigate; never pick a value merely because it permits.
9. **No.** Active group–document share relationships, scope, and other policy conditions must also be checked.
10. Log request ID, actor, tenant, resource, action, source status, policy version, and decision/reason as needed; **avoid tokens, cookies, secret values, and document contents**.

## 17. PIP Design Checklist for Real Applications

- [ ] List attributes **PDP genuinely needs** for each action and resource.
- [ ] Designate **authoritative sources** for subject, role, tenant, owner, status, and relationships.
- [ ] Preserve **tenant/resource scope** in all queries, joins, ACLs, and cache keys.
- [ ] Validate data format and schema; never trust client-asserted authorization attributes.
- [ ] Define semantics for `null`, "does not exist", "revoked", and "retrieval failed".
- [ ] Define TTL, freshness, cache invalidation, and handling of unavailable PIP sources.
- [ ] Confirm PDP and PEP use the **same normalized resource identity**.
- [ ] Re-check mutable conditions at write time or via an equivalent guard mechanism.
- [ ] Test BOLA/IDOR, cross-tenant access, stale roles, schema violations, and attribute-source failures.
- [ ] Provide observability/auditing sufficient to explain decisions without exposing sensitive data.

**Key takeaway:** **PIP supplies verified facts about subjects, resources, tenants, and context.** PDP uses those facts to decide access per policy; server-side PEP enforces the exact decision. The quality, provenance, scope, and freshness of PIP attributes determine whether RBAC/ABAC, object-level, and tenant policies can operate securely.
