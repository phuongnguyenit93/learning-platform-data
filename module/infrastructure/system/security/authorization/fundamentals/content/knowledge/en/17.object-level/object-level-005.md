# Client-Supplied Object IDs

## Learning Objectives

After this lesson, you can:

1. Explain why **a client-supplied Object ID is merely a resource selector**, not proof of ownership or access permission.
2. Recognize **Broken Object Level Authorization (BOLA/IDOR)** across URLs, queries, bodies, GraphQL, gRPC, jobs, bulk operations, and multi-object links.
3. Canonicalize Object IDs at the request boundary; load **the exact resource and exact tenant** and evaluate **subject – action – resource – context** on the server.
4. Combine **RBAC, ABAC, object-level grants (owner/ACL), and tenant**, preventing spoofing of ID, owner, role, or state to bypass authorization.
5. Implement PEP/PDP enforcement, safe SQL queries, write-time TOCTOU controls, auditing, and a test matrix ensuring no wrong object is read, edited, or deleted.

## 1. What Is an Object ID and Why Can Clients Send It?

In a multi-resource application, the client must indicate which object it wants to operate on. Example:

```http
GET /tenants/North/documents/D42 HTTP/1.1
Authorization: Bearer <token>
```

`D42` is a client-chosen **Object ID** (object identifier). It is a **request input**, just like `tenantId=North` or the action corresponding to the endpoint. It **does not prove**:

- Document D42 actually exists.
- D42 belongs to tenant North.
- The sender owns D42.
- The sender has `document:read`, `document:update`, or `document:delete` on D42.
- Permissions were checked at the actual time of operation.

Identifiers can be auto-incrementing integers, UUIDs, ULIDs, opaque strings, or composite keys. **Predictability or unpredictability does not replace authorization checks.** Random UUIDs make guessing harder, yet an ID can leak via links, logs, clipboard, email, browser history, or another authorized party.

**Principle:** The client may **specify which resource it is requesting**; only **the server and authoritative policy** decide whether it may be read or written.

## 2. When Does BOLA/IDOR Happen?

**Broken Object Level Authorization (BOLA)** occurs when the server accepts an object identifier without properly verifying the caller's permissions on that **specific object**. **Insecure Direct Object Reference (IDOR)** is a common term for using a user-controlled direct object reference without corresponding access control.

For example, Lan has permission to read document D42, while D43 is a private document owned by Minh:

```text
Valid request:
  GET /tenants/North/documents/D42

ID-tampering request:
  GET /tenants/North/documents/D43

Buggy backend:
  authenticate(user)
  document = db.getById(request.documentId)
  return document  // Missing check: may Lan view D43?
```

Lan is validly authenticated, yet that **does not mean** she can view D43. If the API returns D43, that is BOLA/IDOR even though both documents are in the same tenant and even if D43 uses a hard-to-guess UUID.

### Distinguishing from Function-Level Authorization Bugs

| Flaw | Missed question | Example |
| --- | --- | --- |
| **BOLA/IDOR** | Does the actor have permission on **this exact object**? | Viewer accesses D43 instead of D42 |
| **Broken Function Level Authorization (BFLA)** | Is the actor allowed to invoke **this function/action**? | Viewer calls an admin endpoint to delete documents |
| **Mass assignment** | Can the client write fields they are not authorized to modify? | PATCH D42 with `ownerId`, `tenantId`, `acl` |
| **Injection** | Is the ID unsafely concatenated into a query/command? | SQL string concatenation from `documentId` |

These flaws can appear **together**. A PATCH endpoint can suffer from BFLA by not checking the action, BOLA by not checking D43's ACL, and mass assignment by letting the client change owner. Each layer requires its own defense.

## 3. Object IDs Enter the System in Many Places

Paths are not the only place carrying IDs. Any field selecting a resource is tamperable input:

| Entry point | Example | What must be controlled |
| --- | --- | --- |
| **Path** | `/documents/D42` | D42 belongs to tenant and actor has permission on D42 |
| **Query** | `?documentId=D42`, `?ownerId=U7` | Filter IDs must not bypass caller visibility |
| **Body** | `{"documentId":"D42"}` | Follow the exact same authorization workflow as path |
| **Nested path** | `/projects/P1/documents/D42` | Verify D42 actually belongs to P1 and requested tenant |
| **Related IDs** | `{"sourceId":"D42","destinationFolderId":"F9"}` | Independently verify read/move permissions on both source and target |
| **GraphQL** | `document(id:"D42")` | Resolver must enforce on the object; not just at gateway |
| **gRPC** | `GetDocumentRequest{id:"D42"}` | Service authenticates principal and applies resource policy |
| **Batch** | `{"ids":["D42","D43"]}` | Check permissions on **every element**; never extrapolate from D42 to D43 |
| **Message queue/job** | `{"documentId":"D42","tenantId":"North"}` | Verify job record, initiator, scope, and service identity |
| **Filename/storage key** | `tenant/North/D42.pdf` | Never treat filename/key as proof of access |

In real systems, **wherever an Object ID appears, treat it as an untrusted selector** until bound to the real resource and policy.

## 4. Request Lifecycle: From Self-Asserted ID to Verified Resource

```mermaid
flowchart TD
    A[Client sends action + tenant + object ID] --> B[PEP authenticates principal]
    B --> C{Valid identity?}
    C -->|No| X[401, do not execute]
    C -->|Yes| D[Parse ID / validate input and map action server-side]
    D --> E[Look up resource by ID + selected tenant]
    E --> F{Resource exists in scope?}
    F -->|No| Y[404 or safe denial]
    F -->|Yes| G[Load role/membership, owner, ACL, state]
    G --> H[PDP evaluates subject-action-resource-context]
    H --> I{Final decision PERMIT?}
    I -->|No| Z[403/404, audit, no unauthorized read/write]
    I -->|Yes| J[PEP executes with consistency conditions]
    J --> K[Check version, tenant, ACL/role as needed]
    K --> L[Return result and audit outcome]
```

Ordering can vary by system: rate limiting or syntax validation may run before authentication; membership may load before the resource. What **must never change** is that **no protected data or side effect is returned or written without a valid Permit decision**.

**Role breakdown:**

- **PEP (Policy Enforcement Point):** ensures zero reads/writes before `PERMIT`, protecting every execution path.
- **PDP (Policy Decision Point):** computes `PERMIT`/`DENY` from policy and verified facts.
- **PIP (Policy Information Point):** supplies authoritative membership, ACL, owner, state, and attributes.
- **PAP (Policy Administration Point):** governs policies, grants, versions, and permission rules.

Authorization is not merely an `isAuthenticated` middleware. Middleware may know who the user is without knowing **who owns D42 or which tenant it belongs to**.

## 5. Validating an ID Does Not Authorize the ID

Input validation on IDs remains important to prevent parsing errors, expensive queries, and object confusion:

1. **Type and format:** ID must match schema (string, length, characters, UUID/ULID syntax, or contracted format).
2. **Canonicalization:** Normalize under a single convention; avoid gateway, router, and DB interpreting it differently.
3. **Single source of object selection:** If the route specifies `:documentId`, never silently overwrite it with a different `body.documentId`; if multiple IDs are allowed, define clear semantics and cross-check them.
4. **No string-concatenated queries:** Use prepared/parameterized queries to prevent injection.
5. **Never infer permission from ID shape:** A valid format or long UUID still grants zero permission.

Example:

```ts
// Example parser for business ID format D42, D123...
// Each system must use its own published schema.
function parseDocumentId(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  if (!/^D[1-9][0-9]{0,11}$/.test(raw)) return null;
  return raw;
}

parseDocumentId("D42");   // "D42"
parseDocumentId("D43");   // "D43" - syntactically valid, not yet authorized
parseDocumentId("D42;DROP TABLE documents"); // null
```

The example above **validates syntax only**. It checks neither owner, role, tenant, nor ACL. For real UUIDs/ULIDs, use an appropriate parser and case-handling rules. Avoid arbitrary trimming/normalization that causes two distinct identifiers to collapse into one.

## 6. Tenant Scope: ID Alone Is Never Enough

In multi-tenant systems, IDs may be **unique only within a tenant**, or globally unique while still owned by a tenant. Both cases require tenant-scoped authorization.

Suppose:

```text
North: document D42 -> owner Lan
South: document D42 -> owner Hoa
```

If the backend only runs `SELECT * FROM documents WHERE id='D42'`, it can retrieve the wrong record, or a North user can alter the tenant in the URL to access South's object.

Safer query:

```sql
-- Object ID and tenant ID are validated parameters, never concatenated.
SELECT id, tenant_id, project_id, owner_id, status, version
FROM documents
WHERE id = :requested_document_id
  AND tenant_id = :requested_tenant_id;
```

**Yet a tenant-filtered query is not enough**: users in North do not automatically have edit rights on Lan's private documents. After loading the real record, you must still evaluate owner/ACL, action, role, and state.

In systems requiring strong tenant isolation, consider **composite keys, tenant-scoped foreign keys, row-level security (RLS) where suitable, query filters, and cross-tenant tests** as additional defensive layers. RLS helps only when properly configured, the application DB role cannot bypass policies, and the tenant/actor context is set from a trusted server source.

## 7. Object-Level Permissions: Owner, ACL, Role, and State

Illustrative document policy:

- `document:read`: Active actor in the document's tenant with role `viewer`/`editor`; document is active; actor is owner, holds ACL `read`/`edit`, or document has `visibility=tenant`.
- `document:update`: Active actor in tenant with role `editor`; document is active; actor is owner or holds ACL `edit`.
- `document:share`: Active actor in tenant with role `editor`; document is active; **only owner** may modify ACL under this sample policy.

Policies vary by application. A tenant admin might hold emergency recovery rights under a separate policy, yet **never treat admin as an automatic bypass over every ACL**.

| Actor / document | Action | Why |
| --- | --- | --- |
| Lan owns D42, editor in North | `document:update` D42 | May receive `PERMIT` if D42 is active |
| Minh is viewer, shared D42 with ACL `read` | `document:read` D42 | May receive `PERMIT` |
| Minh holds only ACL `read` | `document:update` D42 | `DENY` because role and ACL disallow editing |
| Lan is editor in North, neither owns nor has ACL on D43 | `document:update` D43 | `DENY` despite same tenant |
| Hoa is editor in South, D42 belongs to North | `document:read` D42 | `DENY` despite knowing the ID |
| Lan owns D42 but document is `locked` | `document:update` D42 | `DENY` per state condition |

**Permission layers intersect**: role governs eligible action types; owner/ACL governs the specific object; tenant bounds the organization; ABAC can add state, classification, time, MFA, or device posture. No single check substitutes for the remaining mandatory checks.

## 8. IDs in Nested Paths: Verifying Parent–Child Relationships

The route `/tenants/North/projects/P1/documents/D42` contains **two object identifiers**: P1 and D42. It is insufficient to check only:

- Caller can access project P1; and
- D42 exists somewhere in North.

The server must also verify that **D42 belongs to P1 itself**. If it checks permission on P1 and then queries D42 independently by ID, an attacker can substitute another document not belonging to P1.

```sql
SELECT d.id, d.tenant_id, d.project_id, d.owner_id,
       d.status, d.version
FROM documents AS d
WHERE d.id = :document_id
  AND d.tenant_id = :tenant_id
  AND d.project_id = :project_id;
```

Querying with tenant, parent, and child IDs prevents mismatched associations. Afterward, verify actor permissions on D42 and, if policy requires, **permissions on project P1** (e.g., `project:read` to view documents inside it).

**Note:** Never use a client-supplied `projectId` in the body instead of `document.projectId` loaded from the DB. If moving between projects is supported, evaluate permissions on **both source and destination** per business rules.

## 9. Multiple Object IDs in One Command: Check Both Ends

A move-document command:

```json
{
  "documentId": "D42",
  "destinationFolderId": "F9"
}
```

These are **two independent selectors**. Policy requires at minimum:

1. Actor is allowed to **read/move** document D42 in the source tenant.
2. Actor is allowed to **create/add documents** in folder F9 in an authorized target tenant.
3. Both document and folder are in valid scope; **cross-tenant** moves may be prohibited outright or require a dedicated workflow.
4. Target relation, lock states, classifications, and data constraints are valid.
5. At commit, the server re-guards tenant, version, and invariants on **both the document and the folder**.

**Never** authorize D42 and blindly trust any `destinationFolderId`. The same holds for `assignOwner`, `linkInvoice`, `copyDocument`, `attachFile`, or `shareWithUserId`: every referenced ID needs verification of **existence, scope, and permission for its corresponding operation**.

Some IDs can also cause the system to fetch URLs or storage keys. Distinguish **object authorization** from **SSRF/path traversal/injection** defenses on the associated handling path: neither automatically solves the other.

## 10. TypeScript Pattern: Modeling Facts for PDP Evaluation

Suppose document D42 belongs to a tenant, with an owner, ACL list, and status. The system defines `document:read`, `document:update`, and `document:share` per the Section 7 policy.

### 10.1. Types and Server-Verified Facts

```ts
type Action = "document:read" | "document:update" | "document:share";
type Role = "viewer" | "editor";
type Effect = "PERMIT" | "DENY";

type Principal = {
  id: string;
  active: boolean;
};

type Membership = {
  subjectId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  expiresAtMs: number;
};

type ObjectGrant = {
  principalId: string;
  permission: "read" | "edit";
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  acl: ObjectGrant[];
  status: "active" | "locked" | "archived";
  version: number;
};

type TrustedContext = {
  verifiedPrincipalId: string;
  requestedTenantId: string;
  nowMs: number;
};

type AuthorizationFacts = {
  principal: Principal | null;
  membership: Membership | null;
  action: string;
  document: Document | null;
  context: TrustedContext | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-object-policy-v1";

const decision = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

const validAclPermission = (v: unknown): v is "read" | "edit" =>
  v === "read" || v === "edit";
```

These types represent an **internal contract only**. `context.verifiedPrincipalId` must come from a valid session/token; `Membership` from the permission store; `Document` and ACL from the DB. Never allow clients to construct `AuthorizationFacts` and send them directly to the PDP. TypeScript **does not** validate JSON payloads at runtime.

### 10.2. PDP Grants Access Only for the Specified Action and Object

```ts
function authorizeDocument(f: AuthorizationFacts): Decision {
  const { principal, membership, action, document: d, context: c } = f;
  if (action !== "document:read" &&
      action !== "document:update" &&
      action !== "document:share") {
    return decision("DENY", "UNKNOWN_ACTION");
  }
  if (!principal || principal.active !== true ||
      typeof principal.id !== "string" || !principal.id ||
      !c || c.verifiedPrincipalId !== principal.id ||
      typeof c.requestedTenantId !== "string" ||
      !c.requestedTenantId ||
      !Number.isSafeInteger(c.nowMs) || c.nowMs < 0) {
    return decision("DENY", "UNVERIFIED_SUBJECT_OR_CONTEXT");
  }
  if (!membership || membership.active !== true ||
      membership.subjectId !== principal.id ||
      membership.tenantId !== c.requestedTenantId ||
      (membership.role !== "viewer" && membership.role !== "editor") ||
      !Number.isSafeInteger(membership.expiresAtMs) ||
      membership.expiresAtMs <= c.nowMs) {
    return decision("DENY", "NO_VALID_TENANT_MEMBERSHIP");
  }
  if (!d || typeof d.id !== "string" || !d.id ||
      d.tenantId !== c.requestedTenantId ||
      typeof d.ownerId !== "string" || !d.ownerId ||
      typeof d.projectId !== "string" || !d.projectId ||
      (d.visibility !== "private" && d.visibility !== "tenant") ||
      !Array.isArray(d.acl) ||
      !d.acl.every(grant => grant !== null &&
        typeof grant === "object" &&
        typeof grant.principalId === "string" &&
        grant.principalId.length > 0 &&
        validAclPermission(grant.permission)) ||
      !Number.isSafeInteger(d.version) || d.version < 0) {
    return decision("DENY", "INVALID_OR_OUT_OF_SCOPE_OBJECT");
  }
  if (d.status !== "active") {
    return decision("DENY", "OBJECT_NOT_ACTIVE");
  }

  const owner = d.ownerId === principal.id;
  const grantRead = d.acl.some(g => g.principalId === principal.id &&
    (g.permission === "read" || g.permission === "edit"));
  const grantEdit = d.acl.some(g => g.principalId === principal.id &&
    g.permission === "edit");

  if (action === "document:read") {
    if (owner || grantRead || d.visibility === "tenant") {
      return decision("PERMIT", "READ_ALLOWED");
    }
    return decision("DENY", "NO_READ_ACCESS_TO_OBJECT");
  }

  if (membership.role !== "editor") {
    return decision("DENY", "EDITOR_ROLE_REQUIRED");
  }
  if (action === "document:update") {
    return owner || grantEdit
      ? decision("PERMIT", "UPDATE_ALLOWED")
      : decision("DENY", "NO_EDIT_ACCESS_TO_OBJECT");
  }
  // document:share is sensitive; sample policy permits only the owner.
  return owner
    ? decision("PERMIT", "SHARE_ALLOWED")
    : decision("DENY", "ONLY_OWNER_MAY_SHARE");
}
```

**Key point:** Two documents in the same tenant and state with **different owner/ACL yield different outcomes**. Therefore, a middleware checking only `role=editor` before resolving the real `documentId` is insufficient.

In real models, add conditions such as classification, legal hold, explicit deny, role hierarchy, MFA, action limits, and audit obligations per policy. This function returns `DENY` for invalid data; multi-valued engines may return `INDETERMINATE` on PIP failure, yet **the PEP must still fail closed**.

## 11. PEP: Resolving the Route Object ID and Executing on the Exact Resource

Example endpoint allowing updates only to the **title** of document D42. The client specifies `documentId`, yet **cannot choose owner, tenant, ACL, or action via the body**.

```ts
// PSEUDOCODE: helpers, transactions, and DB APIs require real implementation.
async function patchDocumentTitle(request) {
  const session = await requireVerifiedSession(request);
  if (!session) return http(401);

  const tenantId = parseTenantIdStrict(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  const patch = parseTitleOnlyBody(request.body);
  if (!tenantId || !documentId || !patch.ok) return http(422);

  // Do not accept a different documentId in body; reject schema if present.
  const action: Action = "document:update";

  let membership: Membership | null;
  let document: Document | null;
  let accountActive: boolean;
  try {
    membership = await pip.loadMembership(session.subjectId, tenantId);
    document = await db.documents.findFirst({
      where: { id: documentId, tenantId },
      include: { acl: true },
    });
    accountActive = await identityStore.isActive(session.subjectId);
  } catch {
    auditPolicyDependencyFailure({
      actorId: session.subjectId, tenantId, documentId,
    });
    return http(503); // Never turn PIP/DB errors into PERMIT.
  }
  if (!document) return http(404);

  const facts: AuthorizationFacts = {
    principal: { id: session.subjectId, active: accountActive === true },
    membership,
    action,
    document,
    context: {
      verifiedPrincipalId: session.subjectId,
      requestedTenantId: tenantId,
      nowMs: trustedServerNowMs(),
    },
  };
  let result: Decision;
  try {
    result = authorizeDocument(facts);
  } catch {
    auditPolicyDependencyFailure({
      actorId: session.subjectId, tenantId, documentId,
    });
    return http(503); // No valid PERMIT decision.
  }
  auditPolicyDecision({
    actorId: session.subjectId,
    tenantId, documentId, action,
    effect: result.effect, reason: result.reason,
    policyVersion: result.policyVersion,
  });
  if (result.effect !== "PERMIT") return http(403);

  // Invariants must be guarded at write time; never rely
  // indefinitely on an earlier PERMIT decision.
  try {
    const committed = await updateTitleWithTransactionalRecheck({
      session, tenantId, documentId,
      expectedVersion: document.version,
      title: patch.value.title,
    });
    return http(200, committed);
  } catch (error) {
    auditWriteFailureSafely({ tenantId, documentId, error });
    return safeHttpErrorForWrite(error); // 403/404/409/503 accordingly.
  }
}
```

**Flow explanation:**

1. `tenantId` and `documentId` are client-chosen selectors; they are validated yet **not trusted as authorization**.
2. Server loads membership by `session.subjectId + tenantId` and the document by **`id + tenantId`**; uses the **real record** to check owner, ACL, and state.
3. `action` is fixed by the handler; body allows only `title` and cannot change action to `document:read`.
4. PEP enters the write path only after a final `PERMIT`; the write path preserves the same `tenantId` and `documentId` and rechecks consistency preconditions.

`parseTitleOnlyBody`, `requireVerifiedSession`, `updateTitleWithTransactionalRecheck`, and `safeHttpErrorForWrite` are illustrative APIs. Real implementations must runtime-validate all facts, handle PDP/PIP timeouts, and respond only after confirming transaction rollback if the write fails. Never include document contents or ACL details in error responses to unauthorized users.

### 11.1. Never Skip the Final Write-Time Check

```ts
// PSEUDOCODE: locking protocol and permission versioning are DB-dependent.
async function updateTitleWithTransactionalRecheck(input) {
  const { session, tenantId, documentId,
    expectedVersion, title } = input;
  return db.transaction(async tx => {
    // Load latest state and lock related rows.
    const current = await tx.lockDocumentWithAcl(documentId, tenantId);
    if (!current) throw new NotFoundError();

    const membership = await tx.loadMembershipForAuthorization(
      session.subjectId, tenantId
    );
    const active = await tx.loadActivePrincipal(session.subjectId);
    const recheck = authorizeDocument({
      principal: { id: session.subjectId, active },
      membership,
      action: "document:update",
      document: current,
      context: {
        verifiedPrincipalId: session.subjectId,
        requestedTenantId: tenantId,
        nowMs: tx.trustedNowMs(),
      },
    });
    if (recheck.effect !== "PERMIT") throw new AccessDeniedError();
    if (current.version !== expectedVersion) throw new ConflictError();

    const changed = await tx.updateDocumentWhere({
      id: documentId, tenantId,
      expectedVersion,
      expectedStatus: "active",
      nextVersion: expectedVersion + 1,
      title, // Only permitted field.
    });
    if (changed !== 1) throw new ConflictError();

    await tx.insertAuditEvent({
      actorId: session.subjectId, tenantId,
      documentId, action: "document:update",
      policyVersion: recheck.policyVersion,
      outcome: "committed",
    });
    return { id: documentId, version: expectedVersion + 1 };
  });
}
```

**Conditions for this pattern to hold:** `lockDocumentWithAcl`, `loadMembershipForAuthorization`, and ACL/membership mutation flows must follow **the same consistency protocol** whenever immediate revocation is needed. If permission data lives outside the transaction, use revalidation or an authorization epoch matching the validity contract. A transaction does not automatically protect permissions stored in a separate system.

For sensitive reads, ensure the returned data is still **the exact policy-permitted object**, avoiding "check D42, then fetch D43"; for long-running streams or file exports, define clear validity and revocation rules.

## 12. SQL: Filtering by Real Tenant and Protecting Version

Example object query/update pattern:

```sql
-- Load document within requested tenant.
SELECT id, tenant_id, project_id, owner_id, status, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id;

-- Update only after PEP/PDP has verified permissions.
-- This SQL guards tenant, state, version; it does not check role/ACL on its own.
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING id, version;
```

If `UPDATE` returns **0 rows**, never report success: the document may have changed version, been locked, moved tenants, or no longer exist. Return `409`/`412` or deny appropriately, then reload facts if business logic permits retry. `RETURNING` syntax is PostgreSQL-style; other databases obtain updated row counts differently.

**Never treat a tenant-filtered query as sufficient proof that the user is authorized.** Role, owner, ACL, context, and action are **additional requirements**. They can be integrated into the query or rechecked inside a transaction with proper locking; test whichever choice against the real DB.

## 13. Object IDs in List, Search, and Bulk Operations

### 13.1. Lists Are Many Authorization Decisions

`GET /tenants/North/documents` does not accept a single Object ID, yet every result row is still **an object** that must be filtered by permissions.

Wrong:

```ts
// WRONG: filters only by tenant, returning others' private documents.
return db.documents.findMany({ where: { tenantId } });
```

Safer is building query predicates from **verified membership and policy** — filtering owner/ACL/visibility in the DB, or using properly configured RLS — and then returning only fields the actor may read. With large datasets, avoid fetching the entire tenant into the app process and filtering in JavaScript, which risks leaks and wastes resources.

**Counts, aggregates, search suggestions, exports, and pagination** must also respect authorization. Returning `totalCount=200` when the user can view only 3 documents leaks existence information even if the items list is filtered.

### 13.2. Bulk Actions Must Check Every ID

```json
{
  "ids": ["D42", "D43", "D99"],
  "action": "archive"
}
```

If Lan can edit only D42, the backend **must not** check D42 and update the entire list. It must:

- Verify the caller holds `document:archive` on **each ID** in the exact tenant and state.
- Define **all-or-nothing** (roll back entire batch if one ID is denied) or **partial success** (handle each ID individually) semantics, while avoiding leaks about unauthorized objects.
- Cap ID count, deduplicate under explicit rules, and protect versions and concurrent mutations.
- Never check only DB row counts and assume every element shares identical permissions.

```text
for each requestedObjectId:
  parse ID -> lookup in tenant -> authorize exact action+resource
  if not PERMIT -> never apply action to that ID

batch success must obey published atomic/partial semantics
```

## 14. IDs in Create, Share, Owner Transfer, and Object Storage

### Create: When the New Object Does Not Yet Exist

`POST /tenants/North/projects/P1/documents` has no Object ID yet for the new document. Check `document:create` on **parent container/project P1** and tenant North. New IDs are generated or validated server-side per contract; never let clients arbitrarily choose `ownerId` or `tenantId` to escalate privileges.

### Share: Recipient IDs Also Need Verification

`POST /documents/D42/shares` with `{"recipientId":"U99","permission":"edit"}` contains **both document ID and recipient ID**. Verify the caller has `document:share` on D42, the recipient exists and is eligible within the tenant/scope, and the requested permission does not exceed what the caller may grant.

### Ownership Transfer

With `newOwnerId`, policy must check transfer permission, recipient status, tenant boundaries, and ACL consistency. Knowing `newOwnerId` does not make a transfer valid.

### Storage/Object Keys

`GET /files/tenant-North/D42.pdf` must not skip authorization just because the object/key name looks long. The storage service should issue short-lived signed URLs **only after `PERMIT`**, restricting method, resource, duration, and usage as needed. A signed URL or capability token grants access via the token itself; that is a **separate authorization model** requiring signature, expiry, scope, and risk-based leak/replay controls — **not an argument that every Object ID is an authorization secret**.

## 15. Avoid Disclosing Resource Existence on Denial

APIs may use:

| Case | Common response | Meaning |
| --- | --- | --- |
| Missing valid token/session | `401` | Unauthenticated |
| Malformed Object ID schema | `400`/`422` | Invalid input |
| No object in tenant scope | `404` | Not found in permitted scope |
| Object exists but lacks permission | `403` or `404` | Depends on non-disclosure policy |
| PDP/PIP/DB error, unable to check | `503` or safe service error | Do not execute / fail closed |
| Object version changed before write | `409`/`412` | Conflict; do not overwrite |

**There is no rule requiring `404` instead of `403` in all cases**, though for private/multi-tenant resources, `404` helps avoid confirming an ID exists. Whichever code is chosen, keep responses consistent and avoid exposing `ownerId`, document titles, or ACLs to unauthorized callers.

**Error messages, search autocomplete, error logs, and response timing** can also inadvertently disclose existence. Assess enumeration/side channels by risk, apply rate limiting, and monitor; however, **rate limits or hard-to-guess UUIDs are supplementary controls**, never replacements for object-level authorization.

## 16. Queues, Jobs, and Service-to-Service: IDs Remain Untrusted Input

A job pushed to a queue:

```json
{
  "jobId": "J5",
  "requestedBy": "user:lan",
  "tenantId": "North",
  "documentId": "D42",
  "action": "document:export"
}
```

A worker holding a valid workload identity does not prove a job is authorized. A producer could submit the wrong scope or a payload could be tampered with if queue producers/job records are unverified. Workers must:

1. Authenticate the **workload/service principal** and message source per queue mechanism.
2. Load the authoritative **job record** created by a trusted component, verifying job `tenantId + documentId + action`, expiration, and status.
3. If acting **on behalf of** user Lan, evaluate delegation scope, actor permissions at the policy-defined validity point, and service permissions; never borrow service roles to expand Lan's access.
4. Load the true resource in the tenant, verifying ACL/status/classification and required conditions at export time.
5. Prevent retries from generating duplicate files/events or exporting out of scope; use idempotency, auditing, and transactional guards.

**Never trust raw `requestedBy`, `tenantId`, or `documentId` as authorization evidence**; they merely indicate what was requested until verified against an authoritative job source.

## 17. Auditing, Monitoring, and Anti-Patterns

### 17.1. What Should Logs Record?

| Field | Example | Reason |
| --- | --- | --- |
| `requestId`, `timestamp` | Correlation ID, server time | Trace across API/PDP/DB/worker |
| `principalId`, `principalType` | `user:lan`, `user` | Who was authenticated |
| `tenantId`, `action`, `objectType`, `objectId` | North, `document:update`, document, D43 | Identify the exact selected object |
| `policyVersion`, `decision`, `reason` | `v1`, `DENY`, `NO_EDIT_ACCESS_TO_OBJECT` | Analyze why access was denied |
| `objectVersion`, `executionOutcome` | `7`, `blocked/committed/conflict` | Separate decision from write outcome |
| `scopeFailure` | `OTHER_TENANT`, `ACL_MISMATCH` | Detect ID enumeration / BOLA |

Never log raw tokens, session cookies, private contents, detailed owner/ACL dumps unnecessarily, or full payloads with sensitive data. Logs must be protected and have appropriate retention.

**Warning signals:** Consecutive `403`/`404` responses as IDs vary systematically; abnormal spikes in cross-tenant object lookups; API returning `200` for objects where the actor lacks an ACL; worker paths updating objects without decision logs; rising conflicts and retries after ownership/permission changes.

### 17.2. Common Anti-Patterns

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| `if (authenticated) getById(id)` | BOLA/IDOR | PDP checks exact resource with actor/action |
| Only `WHERE id=:id` | Loads another tenant's object | Scope by tenant and object policy |
| `role=editor` edits every document | Skips owner/ACL | Enforce object-level permissions |
| Hiding document links only in UI | API still called directly | Server-side PEP |
| Trusting `ownerId` in request body | Privilege spoofing, mass assignment | Load owner from DB and restrict writable fields |
| Using `body.documentId` when policy checked `path.documentId` | Checks D42, writes D43 | Single canonical immutable selector per request |
| Querying document under another project without verifying link | Child access outside parent | Verify `tenantId + projectId + documentId` |
| Approving batch because first ID is authorized | Leaks/modifies remaining objects | Authorize every ID and enforce batch semantics |
| Skipping ACLs because IDs are random UUIDs | Leaked ID in link/log grants access | Never treat entropy as permission |
| PDP error falls back to `PERMIT` | Fail-open | Execute only on valid final `PERMIT` |
| Owner/ACL changes between check and commit | TOCTOU | Transaction/locking/version/revalidation |
| Worker uses broad DB privileges, skips job/actor scope | Confused deputy | Verify job and tenant/object/delegation |

## 18. Test Matrix for Client-Supplied Object IDs

Fixture: Lan is an `editor` in tenant North, active account, owns D42 in North, D42 is `active` and `version=7`. Minh is a North `viewer` with `read` ACL on D42. D43 belongs to North, private, owned by Hoa; Lan has no ACL on D43. D99 belongs to tenant South. Project P1 contains D42; project P2 contains D43. Policy per Section 7.

| Case | Request/mutation | Expected |
| --- | --- | --- |
| 1 | Lan `GET /tenants/North/documents/D42` | `PERMIT`, only D42 |
| 2 | Lan `PATCH`es D42 title with valid schema | May `PERMIT`, updates only D42 if guard passes |
| 3 | Lan changes Object ID from D42 to D43 to read | `DENY`/`404`; never leaks D43 |
| 4 | Lan changes Object ID from D42 to D43 to update | `DENY`; D43 unchanged |
| 5 | Minh has `read` ACL on D42 yet PATCHes D42 | `DENY` due to viewer role and read grant |
| 6 | Lan is North editor, requests South D99 via North path | `404`/deny; returns no South data |
| 7 | Lan uses path `/tenants/South/documents/D99` with no South membership | `DENY`, no read |
| 8 | Lan PATCHes D42 with body `{"ownerId":"Lan","role":"admin"}` | Reject forbidden fields/no escalation, ACL/owner unchanged |
| 9 | Path D42 yet body adds `documentId=D43` | Reject schema or detect mismatch; never write D43 |
| 10 | ID contains SQL injection string | `400`/`422`; prepared query, no injection executed |
| 11 | Syntactically valid ID that does not exist | `404`; never implies caller has permission |
| 12 | Hard-to-guess UUID/opaque ID leaked, caller lacks ACL | `DENY`; randomness grants no permission |
| 13 | `/projects/P1/documents/D43` in North | `404`/deny because D43 belongs to P2 |
| 14 | Client swaps `projectId` in body to borrow P1 rights | Untrusted body ignored; DB relation checked |
| 15 | Bulk update `[D42,D43]` under all-or-nothing policy | Entire batch commits nothing since D43 lacks permission |
| 16 | Bulk update `[D42,D43]` under defined partial success | Only D42 can change; D43 never disclosed out of policy |
| 17 | `GET /documents` filtered for North | List/count includes only objects actor may view |
| 18 | Minh uses shared read on D42 to add edit ACL for self | `DENY` for `document:share` |
| 19 | Lan passes South `recipientId` to share D42 | Verify recipient object and cross-tenant rules before ACL change |
| 20 | D42 becomes `locked` after read, before UPDATE | Guard blocks invalid-state write |
| 21 | Edit ACL revoked before commit | Never commits against revocation contract |
| 22 | D42 `version` changes from 7 to 8 before write | Conditional update returns conflict; no overwrite |
| 23 | PIP/PDP/DB timeout or evaluation error | No final `PERMIT`, no unauthorized read/write |
| 24 | GraphQL resolver `document(id:D43)` bypasses REST PEP | Integration test detects; resolver/service must check object |
| 25 | Worker receives message `documentId=D99, tenantId=North` | Verifies real job/tenant/object; never exports D99 |
| 26 | Create document in P1 before document ID exists | Check `document:create` on P1 and North, do not wait for new object ACL |
| 27 | GET returns 404 for D43 yet error leaks owner/title | Fail; eliminate side channels and sensitive data |
| 28 | Cached PERMIT for D42 used to read D43 | Fail; cache must scope by subject/action/resource/tenant/version |

**Required test layers:**

1. **PDP unit tests:** role, tenant, owner, read/edit ACL, visibility, state, expiry, and missing/invalid facts; `PERMIT` only for exact action and object.
2. **Route/parser contract tests:** malformed IDs, duplicate IDs in path/body, nested parent mismatch, extra body fields, encoded IDs, and normalization across gateway/backend.
3. **API/DB integration tests:** swap in another actor's and tenant's IDs; confirm **no data returned, no DB modified, no ACL altered**, whether HTTP status is `403` or `404`.
4. **Batch/list tests:** mixed owner/tenant IDs, total counts, pagination, search, export; never expand permission from one ID to all.
5. **Concurrency tests:** alter status/owner/ACL/role or version between PDP `PERMIT` and read/write; prove invariants hold at time of use.
6. **Alternate entry paths:** GraphQL, gRPC, workers, scheduled jobs, object storage, admin APIs; zero paths bypassing the PEP.

**Asserting HTTP status alone is insufficient.** Inspect returned payloads, committed rows, events/outbox, audits, and exact resource IDs before/after the operation. An endpoint returning `403` after erroneously updating D43 is still a critical flaw.

## 19. Applied Exercise

A project management app has two tenants, North and South:

- An is a North editor and owner of document D42 in project P1.
- Binh is a North viewer shared on D42 with `read` permission only.
- D43 is also in North, located in P2, and is Chi's private document.
- D99 belongs to South.

Determine the decision and protection for each case:

1. Binh changes the Object ID in a read endpoint from D42 to D43.
2. An sends `PATCH /tenants/North/projects/P1/documents/D43` with a body editing only the title.
3. An sends `PATCH .../D42` containing `{"documentId":"D43","ownerId":"An"}`.
4. A client sends three IDs `[D42,D43,D99]` for export while policy requires the entire batch to be valid before generating a file.
5. An wants to move D42 from P1 to P2: is checking permissions on D42 alone enough?
6. The system uses random UUIDs for D43 and hides buttons in the UI; can ACL checks be skipped in the API?
7. After An receives `PERMIT` to edit D42, Chi changes D42's ACL/lock before commit.

**Reference Answers:**

| Q | Conclusion | Reason |
| --- | --- | --- |
| 1 | `DENY`/`404` for D43 | A read ACL on D42 never transfers to D43 |
| 2 | `DENY`/`404` | D43 does not belong to P1, and An also lacks an object ACL |
| 3 | Reject forbidden body fields or mismatch; never write D43/owner | Must keep route's canonical Object ID and restrict modifiable fields |
| 4 | Generate no export, never read D43/D99 unlawfully | Authorize **each object**, enforce all-or-nothing |
| 5 | **Not enough**; requires permission to add into P2, relationship, tenant, and state | Command affects both source and destination |
| 6 | **No** | UUIDs/hidden UI are secondary defenses, never replacing server authorization |
| 7 | Revalidate and use appropriate transaction/version/conditions; never write against policy | Prevent TOCTOU when state/ACL changes |

## 20. Key Takeaways

**A client-supplied Object ID is a selector, not a grant.** Whether the ID arrives in path, query, body, GraphQL, queue, or storage URL, the server must authenticate the subject, map the real action, look up the resource by exact **ID + tenant + parent–child relationship** where applicable, and then evaluate **owner/ACL, RBAC, ABAC, state, and context** in the PEP/PDP. Never treat `authenticated`, `role=editor`, hard-to-guess UUIDs, or an authorization check on D42 as automatic access to D43. For lists, batches, and multi-ID commands, verify every resource and related link. When authorization data is missing, stale, or changed before commit, the system must **deny by default/fail closed**, guard with appropriate transactions/conditional updates, emit audit records, and test BOLA/IDOR across every execution path.
