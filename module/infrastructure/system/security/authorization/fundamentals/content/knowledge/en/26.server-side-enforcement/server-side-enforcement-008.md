# Do Not Rely on Random IDs — Enforce Per-Resource Authorization on the Server

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, learners need to understand that authorization decisions depend on **principal, action, resource, and context**, combining RBAC, ABAC, object-level and tenant-level permissions, and server-side enforcement. The **Do Not Rely on Random IDs** lesson, in the **Server-side enforcement** chapter, explains why a URL containing a UUID, ULID, long token string, or hard-to-guess ID **cannot replace authorization checks**.

After studying this lesson, you can:

1. Distinguish **resource identifiers**, **ID predictability**, and **valid access permissions**.
2. Explain **IDOR (Insecure Direct Object Reference)** and **BOLA (Broken Object Level Authorization)** vulnerabilities, even when IDs are random UUIDs.
3. Write server-side authorization flows based on **subject–action–resource–tenant/context**, without trusting client-declared IDs, owners, or tenants.
4. Apply checks to GET, PUT/PATCH, DELETE, nested endpoints, lists, batches, GraphQL, search, exports, and file downloads.
5. Distinguish an **opaque resource identifier** from a purpose-built **bearer capability/signed URL** with explicit scope, expiry, and controls.
6. Design tests for ID tampering, cross-tenant access, race conditions, stale authorization caches, and auditing to prove access blocking never relies on ID secrecy.

## 1. What Do Random IDs Solve — and What Do They Not Solve?

A system exposes an endpoint:

~~~http
GET /api/documents/4bb4715a-9cb8-4700-a3e8-d8f5e08fd3aa
Authorization: Bearer <verified-user-token>
~~~

The ID may be a version-4 UUID, hard to guess by random trials if generated properly. Yet if the server simply runs:

~~~sql
SELECT *
FROM documents
WHERE id = $1;
~~~

and returns the record, anyone who **knows the ID** can read the document, even without permission.

**An ID answers "which object?"; authorization answers "who may do what on that object, under which conditions?"** The two questions are independent.

An attacker does not even need to *guess* IDs. They can learn IDs via:

- Shared links or files, chat history, support tickets, emails, or screenshots.
- Responses from list, search, autocomplete, notification, or activity feed APIs.
- Logs, telemetry, analytics, referrers, debug errors, or export files.
- Object relationships, parent/child IDs, GraphQL responses, events, or webhooks.
- Their own account, internal links, and multi-tenant workflows.
- Another bug that leaks IDs without **granting permission**.

Therefore, **unpredictability never equals proof of authorization**.

### 1.1. Comparing Four Models

| Design | How the System Decides | Result |
| --- | --- | --- |
| **Knows ID only** | If a record matches the ID, return data | Unsafe for protected resources |
| **ID + login** | Valid auth token and ID exists => return | Still lacks exact object/scope checks |
| **ID + authorization** | Authenticate principal, resolve real resource, check action, tenant, owner/grant, context | Correct design direction |
| **Purpose-built capability** | Proves possession of scoped/expiring bearer credential under usage policy | Different model; requires credential protection and revocation |

**Being logged in** does not mean permission to access another user's resources. Authentication and authorization are two separate steps.

### 1.2. UUIDv4, UUIDv7, ULID, and Sequential IDs

| ID Format | Common Characteristics | Security Implications |
| --- | --- | --- |
| **Auto-increment ID** | 101, 102, 103 | Easy to scan resources, yet still safe with proper authorization |
| **UUIDv4** | Mostly random bits, hard to guess if well-generated | Reduces enumerability; **grants zero permissions** |
| **UUIDv7** | Leading bits encode timestamp, friendly for sorting | Do not treat the whole string as random secret; authorization still required |
| **ULID** | Combines timestamp and randomness, generally sortable | Not authorization; can reveal creation timing |
| **Slug / external ID** | E.g., invoice-2026-814 | Guessable/harvestable; never grounds for PERMIT |
| **Server-generated opaque ID** | Hides internal semantics from client | Good for encapsulation, does not prove permission |
| **Signed token/capability** | Carries integrity proof plus verified scope/expiry | Intentional credential, no longer a "plain ID" |

Do not assume UUIDv7 or ULID are **always fully predictable**. Guessability depends on variants and generators. What holds universally is that **ID predictability must never serve as an authorization barrier**.

### 1.3. Random IDs Are Still Useful

Hard-to-guess IDs can help:

- Reduce **large-scale scraping** of sequential IDs.
- Avoid leaking record counts or creation order via incrementing IDs.
- Minimize collisions and avoid embedding business details in identifiers.
- Act as locators exposing fewer internal semantics.

Yet once a caller knows the ID, all those benefits **cannot protect a resource missing permission checks**.

## 2. IDOR and BOLA: The Bug Lives in the Permission Decision

**IDOR** occurs when an application uses a user-controlled object reference without thoroughly verifying whether the caller holds permissions on that object.

**BOLA** emphasizes missing authorization checks **at the object level** in APIs. A request may authenticate successfully and be permitted to call an endpoint, yet lack permission to access **the specific object**.

Example project-management app:

~~~text
Tenant north:
  user An   -> permitted to read document doc-A
  user Binh -> permitted to read document doc-B

Tenant south:
  user Chi  -> permitted to read document doc-C

GET /api/documents/doc-A    with An's token -> may PERMIT
GET /api/documents/doc-B    with An's token -> DENY without grant
GET /api/documents/doc-C    with An's token -> DENY due to different tenant
~~~

If the server uses only **requireAuthenticatedUser** middleware and validates that **documentId looks like a valid UUID**, swapping IDs in the URL can cause cross-object reads.

### 2.1. Distinguishing Endpoint-Level and Object-Level

Having the **document.read** permission in a workspace does not implicitly grant **every document.read** across the entire system.

~~~text
Endpoint-level:
  May the principal call GET /documents/:id ?

Object-level:
  May the principal read the document with this ID,
  in this tenant/project, with this owner/grant/context ?
~~~

Both are required. For **document.update**, evaluate a distinct action from **document.read**; a read PERMIT cannot be reused to edit or delete.

### 2.2. Resource ID Is Untrusted Input

The client may choose **which object it wants to access**, but must never define:

~~~json
{
  "documentId": "doc-C",
  "tenantId": "north",
  "ownerUserId": "usr-an",
  "isAuthorized": true
}
~~~

Fields like **tenantId**, **ownerUserId**, and **isAuthorized** sent by the client **are not authorization evidence**. The server must resolve real metadata from authoritative sources.

Attackers can tamper with IDs not only in the URL, but also in:

- JSON bodies, form data, multipart fields.
- GraphQL arguments and nested mutations.
- Headers such as `X-Project-Id` or `X-Tenant-Id`.
- Paths carrying parent IDs, query strings, pagination cursors.
- Webhook payloads and queue events if sources are unauthenticated.

## 3. Server-Side Verification Model for a Single Object

A standard decision:

~~~text
decision = authorize({
  principal: verifiedSessionPrincipal,
  action: canonicalServerAction,
  resource: resourceLoadedByServer,
  context: trustedContext
})
~~~

Example conditions:

~~~text
PERMIT document.read ONLY IF
  principal.active
  AND resource.active
  AND principal has valid tenant membership/delegation
  AND resource.tenantId == effective authorized tenant
  AND principal has grant/role/relationship within object scope
  AND ABAC conditions (classification, time, MFA...) hold
  AND no explicit DENY or mandatory blocking policy applies
~~~

If any necessary condition **cannot be verified**, never return PERMIT.

### 3.1. PEP–PDP–PIP–PAP Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Resource store / PIP
    participant P as PDP
    participant D as Database
    participant A as Audit

    C->>E: GET /documents/{id}
    E->>E: Verify principal + resolve action
    E->>R: Load resource tenant, owner, state
    R-->>E: Trusted resource metadata
    E->>P: Check principal/action/resource/context
    P->>R: Load grants, roles, relationships, policy attrs
    R-->>P: Trusted authorization evidence
    P-->>E: PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE
    alt Valid PERMIT
        E->>D: Read authorized projection
        D-->>E: Scoped data
        E-->>C: Permitted response
    else Any other decision
        E->>E: Deny, no protected data
        E-->>C: Controlled error response
    end
    E->>A: Decision + enforcement outcome
~~~

| Role | Responsibility |
| --- | --- |
| **PEP** | Places enforcement checkpoint on server, blocks without PERMIT |
| **PDP** | Decides per role, grant, ACL, ABAC, ReBAC, and deny rules |
| **PIP** | Provides trusted resource/tenant/owner metadata, memberships, and conditions |
| **PAP** | Manages policies, permission/action catalog, grants, and versions |
| **Resource store** | Protects scope and data consistency in actual queries |
| **Audit** | Distinguishes authorization decision from executed/returned outcome |

Components do not have to run in separate processes. What matters is **authoritative data sources and enforcement boundaries**.

### 3.2. Minimum API Contract

1. **Authentication:** principal from token/session verified for issuer, audience, expiry, signature, or matching proof.
2. **Action:** server maps route/method to specific permission, never using client-declared actions.
3. **Resource:** server loads exact ID and tenant/project/owner/current state metadata.
4. **Authorization:** PDP evaluates principal, action, object, and context; DENY/unknown never turns into ALLOW.
5. **Enforcement:** PEP blocks before protected reads/writes, enforces obligations and field projections.
6. **Consistency:** for mutations, handle races if resource/role/owner changes between check and commit.
7. **Audit:** record principal, action, resource ID/type, tenant, policy version, decision, and execution outcome.

## 4. Multi-Tenant: Trust the Actual Resource's Tenant

Suppose the client sends:

~~~http
GET /api/tenants/north/documents/doc-south-99
Authorization: Bearer <north-user-token>
X-Tenant-Id: north
~~~

Yet the database records **`doc-south-99.tenantId = south`**. The server must not treat the URL/header tenant as proof the document belongs to `north`.

Verify:

- Which tenants does the principal hold valid membership or delegation in?
- Which tenant does the resource actually belong to in the data store?
- Does the permission cover the specific **resource**, not just the tenant broadly?
- If the resource is shared across tenants, are there **explicit sharing policies and relationships**?
- Is tenant scope applied across all query/write/cache/search/export paths?

**No matter how unpredictable the document's UUID is, it cannot alter permissions in tenant `south`.**

### 4.1. Never Substitute Global Uniqueness for Tenant Isolation

Even when document IDs are globally unique, `SELECT WHERE id = ?` does not check permissions. A global index only helps the database locate a row; it does not prove the actor may view that row.

If IDs are unique only within a tenant, using the same ID across two tenants makes proper tenant scoping even more vital. Never resolve by an attacker-supplied tenant assuming the user is permitted.

### 4.2. Difference Between Tenant-Level and Object-Level Grants

One policy may let a **tenant_document_reader** view all documents in a tenant; another lets a **project_member** view only documents in granted projects; a third uses per-document ACLs.

Hence a **tenant match** may be a **necessary condition**, not always a **sufficient condition**. Apply the exact rule for the resource type and action.

## 5. Do Not "Protect with UI" or ID Naming

Anti-patterns:

~~~typescript
// WRONG: client hid Edit button so write API lacks authz.
await db.documents.update({ id: req.params.id }, req.body);

// WRONG: valid UUID treated as permission.
if (isValidUuid(req.params.id)) {
  return db.documents.findUnique({ id: req.params.id });
}

// WRONG: any logged-in user can read any found document.
if (req.user) {
  return db.documents.findUnique({ id: req.params.id });
}

// WRONG: trusts client-declared ownerId.
if (req.body.ownerId === req.user.id) {
  return deleteDocument(req.body.documentId);
}
~~~

Client checks like **disabled buttons**, **route guards**, and **hidden menus** only aid UX. Users can call APIs with other tools, edit URLs, alter JavaScript, or craft requests manually.

**Enforcement must live on the backend where data is read/written, or at a PEP unbypassable by other execution paths.**

## 6. Authorize by Action, Not Only by ID

The same document can require distinct permissions:

| Action | Who May Receive PERMIT | Required Conditions |
| --- | --- | --- |
| `document.read_summary` | Viewer/editor/owner per policy | Scope + projection |
| `document.read_sensitive` | Holder of sensitive-data grant | Field-level permission + ABAC |
| `document.update` | Eligible editor/owner | Unlocked, matching version |
| `document.delete` | Authorized owner/admin | Retention/legal hold and approval |
| `document.share` | Authorized sharer | Recipient, tenant, share policy |
| `document.export` | Authorized exporter | Dedicated action, field/record scope |
| `document.move` | Authorized at both source and destination | Changing parent/scope relationships |
| `document.search` | Authorized to discover/search | Prevent leaks via snippets/counts |
| `document.audit.read` | Valid auditor | Not granted by default to document viewers |

**PERMIT read does not mean PERMIT update, delete, export, or share.** An ID does not dictate the action; the server must map the endpoint or real workflow to the canonical action.

### 6.1. Nested Resources Must Check Both Parent and Child

Example:

~~~http
GET /api/projects/project-A/documents/doc-B
~~~

A common bug: verifying the user can read **project-A**, then loading **doc-B** by ID without verifying **doc-B belongs to project-A** or that the user has permission on `doc-B`.

~~~text
Authorized project-A + arbitrary doc-B
  != authorized doc-B
~~~

The server must verify the actual parent–child relationship and inheritance policy. If `doc-B` belongs to `project-C`, never permit access simply because the attacker put an accessible `project-A` in the path.

### 6.2. Parent Mutation Can Indirectly Grant Access

An endpoint allowing changes to a document's **projectId** or **folderId** can move the document into a container the attacker controls. Enforce the **document.move** action, permissions on both source and destination, cross-tenant rules, inheritance, and transactions. Never treat `projectId` as a casual editable attribute.

## 7. Choosing Status Codes and Protecting Existence Information

A server may return:

- **401 Unauthorized:** no valid authentication yet.
- **403 Forbidden:** explicitly determined unauthorized.
- **404 Not Found:** resource does not exist, or **intentionally hiding existence** of out-of-scope resources per contract.
- **409 Conflict:** current state/version is no longer valid for the mutation.
- **503 Service Unavailable:** policy/PIP system unavailable, while **not executing the protected action**.

There is no rigid rule that all BOLA must return 404; the choice depends on API contract and existence-hiding requirements. What matters is **never returning unauthorized data or side effects**.

### 7.1. Avoiding Response Side Channels

When users lack permission to know a resource exists, differing responses between "does not exist" and "exists but forbidden" can allow **enumeration**. Consider uniform messages/response shapes, consistent processing times where feasible, rate limits, and clean auditing.

Every endpoint does not have to achieve strict constant time; mitigate disclosure signals **proportionally to risk**, especially with sequential object IDs or search features.

## 8. TypeScript Example: Reading a Document with Object-Level Checks

Suppose **GET /api/documents/:documentId** returns summary details only when the principal genuinely holds permission to read the object. IDs may be UUIDs or sequential codes; **the exact same policy must work for both**.

### 8.1. Data Types and Trust Boundaries

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type DocumentMetadata = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerUserId: string;
  deleted: boolean;
  classification: "internal" | "restricted";
  version: number;
};

type DocumentView = {
  id: string;
  title: string;
  updatedAt: string;
};

interface TrustedDocumentRepository {
  // Fetches only metadata needed for authorization.
  loadMetadataById(id: string): Promise<DocumentMetadata | null>;

  // Constrains document ID, verified tenant, and version.
  // Selects only fields in the read_summary projection.
  loadReadProjection(
    id: string, tenantId: string, expectedVersion: number
  ): Promise<DocumentView | null>;
}

interface TrustedAuthorization {
  check(
    principal: VerifiedPrincipal,
    action: "document.read_summary",
    resource: DocumentMetadata
  ): Promise<Decision>;
}
~~~

Words like **Verified/Trusted** in type names are programming contracts, not runtime guarantees of safety. Identity adapters and repositories must verify source, principal/tenant status, resource metadata, policy version, and trusted grants.

### 8.2. PEP for the Read Path

~~~typescript
async function getDocumentSummary(
  principal: VerifiedPrincipal,
  requestedId: string,
  repo: TrustedDocumentRepository,
  authz: TrustedAuthorization
): Promise<DocumentView | null> {
  if (!principal.active) return null;

  // Syntax/length validation only; NOT authorization.
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(requestedId)) return null;

  const doc = await repo.loadMetadataById(requestedId);
  if (doc === null || doc.deleted) return null;

  // Real tenant comes from database metadata.
  if (doc.tenantId !== principal.activeTenantId) return null;

  const decision = await authz.check(
    principal, "document.read_summary", doc
  );
  if (decision !== "PERMIT") return null;

  return repo.loadReadProjection(
    doc.id, doc.tenantId, doc.version
  );
}
~~~

**Protections:**

1. Client chooses only **requestedId**; never supplies principal, owner, action, or tenant as permission proof.
2. Regex does not prove permission: it only limits ID formats accepted by the endpoint.
3. Server loads **real tenant and metadata** from an authoritative source.
4. **document.read_summary** must be evaluated by the PDP on the exact resource. DENY, NOT_APPLICABLE, and INDETERMINATE never return data.
5. Repository returns only **DocumentView** instead of a raw ORM entity.
6. Using `expectedVersion` detects certain resource races; it does not by itself address ACL/role changes in other systems.

**Production also requires:** identity/session verification, PDP checking tenant membership and role/ACL/ABAC/ReBAC, fail-closed exception handling, auditing, proper 403/404 responses, data classification, and cache freshness. If auditing is a mandatory obligation, guarantee it via a durable mechanism before treating the request as complete.

### 8.3. Bad Example to Avoid

~~~typescript
// WRONG: a valid UUID does not prove the caller can read the row.
async function getDocumentUnsafe(id: string) {
  if (!looksLikeUuid(id)) throw new Error("bad_id");
  return database.document.findUnique({ where: { id } });
}
~~~

Proper sequence:

~~~text
Authenticate principal
  -> server-resolved action
  -> load resource real tenant/owner/project/status
  -> PDP decision on principal/action/resource/context
  -> PERMIT only
  -> authorized read projection + audit
~~~

## 9. TypeScript Example: Mutations Must Enforce Authorization and Prevent Races

**PATCH /api/documents/:documentId** can also suffer from BOLA if updating by ID without checking whether the caller may edit that exact document.

### 9.1. Schema and Service for a Dedicated Action

~~~typescript
type TitlePatch = { title: string };

interface TrustedMutationRepository {
  loadMetadataById(id: string): Promise<DocumentMetadata | null>;

  // Actual transaction / conditional UPDATE, not just app-level compare.
  updateTitleIfVersion(
    id: string,
    tenantId: string,
    expectedVersion: number,
    newTitle: string
  ): Promise<"committed" | "conflict">;
}

interface TrustedMutationAuthorization {
  check(
    principal: VerifiedPrincipal,
    action: "document.update_title",
    resource: DocumentMetadata
  ): Promise<Decision>;
}

function parseTitlePatch(input: unknown): TitlePatch {
  if (
    input === null ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) throw new Error("invalid_payload");

  const obj = input as Record<string, unknown>;

  if (
    Object.keys(obj).length !== 1 ||
    !Object.prototype.hasOwnProperty.call(obj, "title")
  ) throw new Error("unknown_or_forbidden_field");

  if (
    typeof obj.title !== "string" ||
    obj.title.trim().length < 1 ||
    obj.title.length > 200
  ) throw new Error("invalid_title");

  return { title: obj.title.trim() };
}

async function updateDocumentTitle(
  principal: VerifiedPrincipal,
  requestedId: string,
  rawBody: unknown,
  repo: TrustedMutationRepository,
  authz: TrustedMutationAuthorization
): Promise<"committed" | "denied" | "conflict"> {
  if (!principal.active) return "denied";

  const patch = parseTitlePatch(rawBody);
  const doc = await repo.loadMetadataById(requestedId);

  if (doc === null || doc.deleted) return "denied";
  if (doc.tenantId !== principal.activeTenantId) return "denied";

  const decision = await authz.check(
    principal, "document.update_title", doc
  );
  if (decision !== "PERMIT") return "denied";

  return repo.updateTitleIfVersion(
    doc.id, doc.tenantId, doc.version, patch.title
  );
}
~~~

**Why can this not be copied straight into production?**

- **parseTitlePatch** illustrates single-field anti-mass-assignment, rejecting **tenantId, ownerUserId, projectId, role**. Each sensitive attribute needs its own action/permission and workflow.
- **updateTitleIfVersion** must enforce ID + tenant + expectedVersion constraints in the DB; return **committed** only when the transaction actually commits.
- **authz.check** must verify the update action on the exact object with an active grant, never reusing `document.read_summary`.
- Document version may not change when membership or ACLs in another service are revoked. Freshness/revision mechanisms matching commit-time permission guarantees are required.
- Decision and commit outcomes must be audited; PDP exceptions must never be caught and permitted.
- Function signatures do not guarantee `principal` is trustworthy. The PEP must receive principal from a verified identity adapter, with action fixed per endpoint.
- Validation needs request size limits and complete runtime schemas.
- Software must cover other update paths too, including GraphQL mutations, batches, and admin tooling.

### 9.2. TOCTOU Does Not Vanish Because of UUIDs

~~~text
t0  An is an editor of doc-81.
t1  PDP returns PERMIT document.update_title.
t2  Owner removes An from editor ACL.
t3  API still runs UPDATE based on t1's PERMIT.
~~~

If ACLs live in another service, `document.version` does not automatically reflect permission changes. Define the revocation SLA and design transactions/authorization epochs/re-checks providing matching consistency.

**Calling the PDP one more time does not eliminate races** if permissions can still change after the last check and before commit. Never claim instant revocation when the system guarantees only eventual consistency.

## 10. PostgreSQL: Queries Must Constrain by Permission, Not Only ID

### 10.1. Unsafe Query Standalone

~~~sql
-- WRONG for endpoints protecting object access:
SELECT id, tenant_id, title, private_note
FROM documents
WHERE id = $1;
~~~

### 10.2. Owner/Direct-ACL Example for Summary Read

Suppose the application has:

~~~text
documents(id, tenant_id, project_id, owner_user_id,
          title, updated_at, deleted_at, version)
tenant_memberships(tenant_id, user_id, active)
document_grants(tenant_id, document_id, principal_id,
                action, active, expires_at)
~~~

An example query:

~~~sql
-- $1 = client-requested document ID
-- $2 = verified user ID from server session
-- $3 = verified tenant ID of session/request
SELECT d.id, d.title, d.updated_at
FROM documents AS d
WHERE d.id = $1
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS tm
    WHERE tm.tenant_id = d.tenant_id
      AND tm.user_id = $2
      AND tm.active = TRUE
  )
  AND (
    d.owner_user_id = $2
    OR EXISTS (
      SELECT 1 FROM document_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.principal_id = $2
        AND g.action = 'document.read_summary'
        AND g.active = TRUE
        AND (
          g.expires_at IS NULL
          OR g.expires_at > CURRENT_TIMESTAMP
        )
    )
  );
~~~

Explanation:

1. ID only **selects the object**, while tenant membership and owner/ACL ground permission in this **example model**.
2. Tenant condition matches the **real row**, not inferred from the ID string.
3. Returns only summary fields; omits **private_note**.
4. Principals lacking a valid grant receive no row even when knowing the ID.

**Limits:** SQL cannot easily express full role hierarchies, groups, ReBAC, DENY rules, ABAC classification, suspended accounts, nested scopes, or cross-tenant sharing. Letting owners read documents is also a specific policy choice. Never use it directly as a general-purpose authorization engine.

### 10.3. Conditional Update

~~~sql
-- $1 = document ID
-- $2 = verified tenant ID
-- $3 = expected document version
-- $4 = validated title
-- PEP/PDP MUST have granted PERMIT document.update_title on the real object.

UPDATE documents AS d
SET title = $4,
    version = d.version + 1
WHERE d.id = $1
  AND d.tenant_id = $2
  AND d.deleted_at IS NULL
  AND d.version = $3
RETURNING d.id, d.tenant_id, d.version;
~~~

Verify **UPDATE returns exactly one row**, use transactions, and audit the actual outcome. Tenant/version predicates **do not verify the editor grant themselves**. When the model is simple and permissions share the same database, grant predicates can be placed directly in `UPDATE` with suitable locking/transactions. When permissions live in another service, handle TOCTOU accordingly.

### 10.4. Row-Level Security (RLS) as Defense in Depth

RLS can constrain rows in the database, yet if every API request shares a single **database service principal** without reliably binding application identity, RLS does not automatically know the real user.

Verify trusted tenant/user context, transaction boundaries, database roles with `BYPASSRLS`, table-owner privileges, policy effectiveness, and field-level projections. **RLS complements application authorization; it never blindly replaces server-side business checks.**

## 11. Complementary Defense Layers Do Not Replace One Another

| Control | Primary Value | Does Not Replace |
| --- | --- | --- |
| Hard-to-guess ID | Reduces scanning and sequence leakage | Per-object permissions |
| Authentication | Identifies who the actor is | Per-object authorization |
| Authorization | Decides whether actor can run action on resource | Input validation, rate limiting, data integrity |
| Input validation | Protects parsers, types, lengths | Tenant/ACL/RBAC checks |
| Tenant scope/RLS | Reduces cross-tenant reach | Project/object permissions when policy requires |
| Rate limiting | Slows brute-force, enumeration, DoS | DENY on already-exposed IDs |
| Data minimization | Avoids returning unrequired/unauthorized fields | Proving row-level access |
| Audit/monitoring | Detection and investigation | Blocking unauthorized side effects |

An application with random UUIDv4s, valid JWTs, rate limiting, and a WAF **can still suffer from BOLA** if a route returns an object by ID without checking permissions on that object.

## 12. Resource IDs Differ from Bearer Capabilities and Signed URLs

One case must be clearly separated: a system **intentionally issuing a bearer capability** so recipients access a resource within a defined scope without ordinary login.

For example:

~~~text
https://files.example/download?token=<opaque-capability>
~~~

This **does not prove "random IDs are authorization."** A capability is an **authoritatively issued credential** with explicit permission semantics. It takes effect only after the server verifies the credential against scope and policy.

### 12.1. Comparing the Two

| Attribute | Plain Resource ID | Purpose-Built Bearer Capability |
| --- | --- | --- |
| Purpose | Indicates which object | Proof that an access right was granted |
| Appearance in URLs/logs | Usually a locator, should not be treated as secret | Secret that can be abused if leaked |
| Action scope | None by default | Must explicitly specify allowed action |
| Expiry/revocation | None by default | Should be supported per risk |
| Recipient/session binding | None by default | Can be bound when required |
| Issuance policy | Not required | Must verify link creator has share permission |
| Check on use | Object permission | Validity/scope/expiry and capability constraints |
| Knowing another object ID | Creates no PERMIT | Missing matching credential => DENY |

**Primary-key UUIDs should never silently become public bearer capabilities simply because they are hard to guess.**

### 12.2. Example Managed Capability

~~~json
{
  "capabilityId": "share-928",
  "resourceType": "document",
  "resourceId": "doc-81",
  "allowedAction": "document.download",
  "tenantId": "north",
  "issuedByPrincipalId": "usr-an",
  "recipientScope": "approved-external-recipient",
  "expiresAt": "2026-11-28T12:00:00Z",
  "maxUses": 1,
  "status": "active",
  "policyVersion": "share-v5"
}
~~~

This is a **server-side record**, not a client-editable JSON token. If signed, verify integrity, issuer, audience, and expiry; if an opaque random string, generate with a CSPRNG and protect like a secret.

Usage requirements:

1. Issuing actor holds **document.share** on that exact object/tenant, not just `document.read`.
2. Token carries **action/resource/expiry/use-count** and defined context constraints.
3. Anyone holding a **valid bearer token** may exercise its scoped rights, unless the system additionally enforces recipient/session binding.
4. One-time links must **check and consume atomically**, preventing concurrent duplicate uses.
5. Clear revocation and TTL/revalidation/cache-control mechanisms exist.
6. Never leak tokens into logs, referrers, telemetry, chats, or improper URL analytics.
7. Revoking a link **cannot recall data already downloaded/copied**.
8. If CDNs/caches store the file, account for cache expiry and access policies.

### 12.3. "Anyone with the Link" Is a Policy Decision

An application may allow **anyone with the link** to download a document. In that case, **possessing an explicitly granted capability** is the authorization mechanism the product deliberately designed.

The difference:

~~~text
Unsafe:
  client knows documentId -> server defaults to PERMIT.

Intentional design:
  actor has document.share -> creates capability for document.download
  -> server verifies token, expiry, action, resource, and revocation
  -> returns projection/file per granted scope.
~~~

Never reuse primary IDs as permission-granting secrets if the app needs to rotate/revoke links without changing resource identities.

## 13. GraphQL, Nested REST Endpoints, and DataLoaders

GraphQL allows referencing an object by ID and traversing nested relationships:

~~~graphql
query ShowDocuments {
  document(id: "doc-81") {
    id
    title
    owner {
      id
      privateEmail
    }
    project {
      id
      documents {
        id
        title
      }
    }
  }
}
~~~

Protecting the **document** resolver is not enough if **owner.privateEmail** or **project.documents** uses IDs to load related resources without checking permissions on target objects.

### 13.1. Nested Paths Are New Authorization Steps

Example:

~~~text
user can read document doc-81.
doc-81.owner is usr-binh.
user lacks permission to read usr-binh's privateEmail.

document.title -> may PERMIT
owner.privateEmail -> DENY/omit per field policy
~~~

Owner IDs and relations do not automatically grant access to the owner's full profile. When resolvers traverse to other documents, re-evaluate object/tenant/action rules.

### 13.2. Aliases, Fragments, and DataLoaders

GraphQL aliases/fragments can request the same field through multiple paths; guards must bind to **principal, action, and resource**, never display aliases.

DataLoaders must be scoped to the request/actor, or use policy-aware cache isolation. A shared DataLoader returning raw entities loaded for a privileged user can leak private fields to another request.

### 13.3. Nested Mutations

~~~graphql
mutation {
  moveDocument(
    documentId: "doc-81",
    destinationProjectId: "project-7"
  ) {
    id
  }
}
~~~

Verify the real document, source project, destination project, **document.move** permission, tenant, parent–child relations, and current state. Checking only that `destinationProjectId` is a valid UUID or that the actor can view the destination project is insufficient.

## 14. List, Search, Pagination, and Filtering

All of these APIs accept IDs or context from the client:

~~~http
GET /api/documents?projectId=project-7
GET /api/documents?ownerId=usr-binh
GET /api/documents?sortBy=createdAt
GET /api/documents?cursor=<opaque-value>
~~~

Risks:

- Swapping `projectId` to another project.
- Swapping `ownerId` to view unowned documents.
- Query returning out-of-tenant rows while the UI merely hides the Open button.
- Search snippets/titles exposing unauthorized content.
- Counts/facets/aggregates revealing existence or classification.
- Reusing another user's pagination cursor; server mistakenly treats cursor as permission.

**Cursors represent pagination state, never permission on subsequent rows.** Even a tamper-signed cursor does not replace object and field checks.

### 14.1. Secure Search Flow

~~~text
Verify principal/action
  -> apply tenant and permitted project/object constraints
  -> query authorized candidate set
  -> reauthorize per object when required
  -> apply permitted field projection
  -> compute safe pagination/count/facets
  -> return results
~~~

If a search index cannot express full ACL/ABAC rules, prefilter by tenant and **reauthorize candidates**. Beware: `totalHits`, facets, or pagination metadata can still leak data prior to filtering.

### 14.2. Exports and Batches

~~~http
POST /api/documents/export
Content-Type: application/json

{
  "documentIds": [
    "doc-81",
    "doc-82",
    "doc-south-99"
  ]
}
~~~

Do not check only the first document and allow the whole array. Require:

1. Proper **document.export** permission, distinct from read.
2. Tenant, owner/grant, and policy **for each real document**.
3. Fields/projections permitted in the export file.
4. Destination, recipient, TTL, signed download URL, and audit.
5. Atomic or partial semantics per API contract.
6. Valid permissions when the worker processes or via valid scoped delegation.

**A PERMIT for `doc-81` never transfers to `doc-82` or `doc-south-99`.**

## 15. Asynchronous Jobs and Over-Privileged Service Principals

A BOLA bug can trigger later than the originating request:

~~~text
t0  User An supplies document IDs to an export request.
t1  API only authenticates An and enqueues job.
t2  Worker svc-report with broad DB rights receives ID list.
t3  Job runs 20 minutes later and exports every resource ID.
~~~

If the worker exercises its own technical privileges in place of An's business permissions, it becomes a **confused deputy**: a privileged service tricked into fulfilling an unauthorized user request.

Job records must carry authoritative state, not just IDs:

~~~text
actorPrincipalId = usr-an
serviceActor = svc-report
requestedAction = document.export
verifiedTenant = north
requestedResourceIds = [doc-81, doc-82, ...]
delegatedScope = specific actions/resources/time
authorizationPolicyVersion = known revision
~~~

At execution time, the worker must follow a defined contract:

- **Reauthorize at execution:** re-check actor's current permissions for the real action/resource.
- **Scoped delegation:** use an approved prior delegation with integrity, scope, expiry, and explicit revocation rules.
- **System-purpose workflow:** use dedicated system privileges for genuine system tasks without returning unauthorized results to users.

Never trust any ID in a queue simply because "the API already enqueued it"; verify message provenance/integrity, scope, and freshness at execution.

### 15.1. File Download Tasks

A file in object storage may have a long, unpredictable object key. Yet if the download API takes a key and calls storage with service credentials:

~~~text
GET /api/files/<opaque-storage-key>
  -> server uses global storage credential
  -> streams object without checking user/resource/tenant
~~~

that is still BOLA. The server must map the storage key to an authoritative record/tenant and check **file.read** on the resource, or require a properly issued download capability. Never treat a storage key as proof of access.

### 15.2. Retries Do Not Skip Permission Checks

A job Permitted on its first attempt might retry after the user's access was revoked or the file changed tenants. Retries must follow execution-time authorization policy or still-valid delegation; never treat an earlier attempt's success as a permanent license.

## 16. Caches, CDNs, and Authorization Freshness

An overly broad cache key:

~~~text
cache["doc-81"] = {title, private_note, owner_id}
~~~

can serve an owner's privileged response to a viewer or another tenant. Even when **doc-81** is highly unpredictable, keying solely on ID bypasses actor/permission checks.

Dimensions to bind or revalidate against:

~~~text
principalId, effectivePrincipalId, action,
tenantId, resourceId, fieldProjection,
resourceVersion, policyVersion,
grantRevision, membershipEpoch, relevantABACContext
~~~

Not every factor must be concatenated into one literal key, yet **every input affecting PERMIT** must be protected against stale reuse.

### 16.1. CDNs and HTTP Caching

For personalized data, choose **private/no-store** where appropriate; if publicly cached, apply an authorization policy suited to that exact content. Never push private responses onto a public CDN merely because the URL is a UUID.

Check `Vary` semantics, cookie/authentication partitioning, `Cache-Control`, TTLs, and signed URL paths. CDNs or reverse proxies must never drop tenant/subject context.

### 16.2. Revocation and Stale PERMITs

After a user loses group membership, ownership transfers, a document locks, or classification changes, an old PERMIT may linger in PDP/PEP caches.

Mitigations:

- Risk-appropriate TTLs.
- Event-driven invalidation with outbox/retries.
- Authz/tenant/grant revisions or epochs.
- Online PDP checks for sensitive actions.
- Reconciliation and monitoring propagation lag.

**A proper cache key does not equal instant revocation.** Document and measure the actual SLA, especially for mutations, exports, and financial actions.

## 17. Rate Limiting Curb Enumeration, Yet Cannot Fix BOLA

If attackers can guess sequential IDs, they can send many requests. Rate limiting, query complexity caps, IP/session throttling, anti-scraping, and consistent errors are helpful defenses.

However, if the attacker **already knows one valid ID belonging to someone else**, a single request leaks data without object authorization. Therefore:

~~~text
Unpredictable ID + rate limiting + authentication
  ≠ authorization

Verified actor + action + object + scope + context + DENY rules
  -> authorization decision
~~~

**Never set a low request threshold and treat it as a fix for IDOR.** Tests must prove unauthorized requests fail **even when the exact ID is known**.

### 17.1. Preventing Resource Enumeration and Side Channels

When resource existence must be protected:

- Avoid differing error messages revealing "this ID exists" to unauthorized callers unnecessarily.
- Restrict exposure of `totalHits`, facets, previews, file metadata, and thumbnails.
- Consider consistent processing times/response shapes proportional to risk.
- Never log raw secrets or unauthorized data in errors/logs for debugging convenience.
- Alert on repeated denied object IDs or anomalous cross-tenant IDs.

You need not claim strict constant-time execution everywhere; reduce high-risk inference channels while **never substituting hiding for enforcement**.

## 18. Commonly Overlooked IDOR Variants

| Access Path | Caller-Controlled Reference | Easy Mistake | What Must Be Checked |
| --- | --- | --- | --- |
| **GET detail** | `documentId` | Authenticate user and fetch row only | `document.read` on exact object |
| **PATCH update** | `documentId` | Check generic editor role only | `document.update` + scope/status |
| **DELETE** | `fileId` | Delete whenever user knows ID | `file.delete` + retention |
| **Nested URL** | `projectId`/`documentId` | Check `projectId` then read any doc | Real parent relation and child authz |
| **GraphQL field** | `objectId`, `ownerId` | Nested resolver lacks guard | Permission per resource/field |
| **Batch** | ID array | Check only first item or count | Every object + action |
| **Search** | `projectId`, `ownerId`, cursor | Return raw hits/counters | Discover/filter/projection |
| **Export** | selected IDs | Worker uses service credential | Export action, each row/field, delegation |
| **File storage** | `storageKey` | Long key treated as secret | File mapping and authz/capability |
| **Webhook** | `resourceId` in event | Trust unverified event | Producer provenance and effective authz |
| **Admin tooling** | arbitrary `userId`/`objectId` | Superuser endpoint lacks bounds | Tenant/resource-scoped admin permission |
| **Owner transfer** | `ownerUserId`/`newOwnerId` | Client changes owner via PUT | Transfer permission + target eligibility |
| **Move/reparent** | `folderId`/`projectId` | Attach to parent caller owns | Source/target permissions and invariants |
| **Shared cache** | ID-only key | Admin response served to viewer | Authz-aware caching |
| **Async retry** | IDs from queue | Reuses expired PERMIT | Freshness/delegated scope |

### 18.1. Newly Created IDs Must Also Be Controlled

Existing IDs are not the only concern. On **POST /projects/:projectId/documents**, a caller may supply someone else's project ID as the parent for a new document. The server must check **document.create** in the target project, tenant, and quota/policy, not merely whether `projectId` is a valid UUID.

A file upload can create a new object with client-sent **ownerId** or **tenantId**. Assign owner metadata from **server-side verified context** and verify creation permission in scope, never treating body owner/tenant as truth.

### 18.2. Slug IDs and Equivalent Object Identifiers

An object may simultaneously have an **internal UUID**, **externalReference**, **slug**, **legacy numeric ID**, and **storage key**. Every resolution path must enforce the same resource/policy.

Never protect only the new UUID endpoint while leaving a legacy numeric-ID endpoint unguarded. **Changing ID representation never fixes a vulnerability** if aliases still resolve to the same object.

## 19. Auditing: Detecting Unauthorized ID Access

Audits support compliance and BOLA investigations without opening a new disclosure channel.

An illustrative record:

~~~json
{
  "eventId": "audit-obj-813",
  "requestId": "req-0271",
  "actorPrincipalId": "usr-an",
  "action": "document.read_summary",
  "resourceType": "document",
  "resourceId": "4bb4715a-9cb8-4700-a3e8-d8f5e08fd3aa",
  "resourceTenantId": "south",
  "actorTenantId": "north",
  "policyVersion": "authz-v19",
  "authorizationDecision": "DENY",
  "decisionReason": "tenant_scope_mismatch",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

This is an internal schema example. Full IDs need not be visible to all staff if resource metadata is sensitive; hash or restrict fields per audit purpose and log access controls.

### 19.1. Decision vs. Enforcement vs. Execution

~~~text
PDP decision = DENY
PEP enforcement = blocked
Business outcome = not_started
~~~

differs from:

~~~text
PDP decision = PERMIT
PEP enforcement = allowed
Business outcome = committed / not_found / conflict / rolled_back
~~~

If **DENY** yet the database updated, that signals a **PEP bypass or auditing bug**. If the PDP PERMITs yet the transaction fails, never report a successful business outcome.

### 19.2. Audits Should Not Expose Blocked Data

Never log entire documents, private notes, tokens, or rows just to explain why a user was denied. Record **reason code, scope ID, policy version, principal/action/resource type, and outcome**.

Audits must be protected by tenant and role. Support agents must not read denied `resourceId`/owner metadata system-wide without audit permissions.

### 19.3. Metrics and Alerts

| Signal | Purpose |
| --- | --- |
| **authz_object_denied_total** | Count of object-level blocks |
| **authz_cross_tenant_denied_total** | High cross-tenant attempt volume |
| **authz_pdp_indeterminate_total** | PIP/PDP failures or missing data |
| **authz_enforcement_mismatch_total** | DENY yet side effect succeeded |
| **authz_batch_partial_denied_total** | Batch containing unauthorized items |
| **authz_cache_stale_total** | Cached ALLOW lacking freshness |
| **authz_unscoped_query_alert_total** | Data queries missing required scope |
| **authz_unknown_action_total** | API actions missing declared policy |
| **authz_signed_capability_abuse_total** | Capability replay/expiry/wrong-recipient |
| **authz_suspicious_id_probe_total** | Many distinct object IDs denied |
| **authz_export_scope_denied_total** | Export attempting out-of-scope objects |

Avoid high-cardinality labels like individual `resourceId`, `userId`, or raw tokens on metrics. Keep those details in access-controlled audit logs.

## 20. "Do Not Rely on Random IDs" Test Matrix

Setup:

- Tenants **north** and **south**.
- User **An** has read access to **doc-A** in north/project-alpha.
- User **Binh** has read/edit access to **doc-B** in north/project-beta; An has no grant on doc-B.
- User **Chi** has read access to **doc-C** in south.
- Documents have UUIDv4, UUIDv7, ULID, and legacy numeric IDs to test format independence.
- Endpoints cover GET/PATCH/DELETE, nested project URLs, GraphQL, batch/export, search, file download, CDN/cache, and async workers.

| Scenario | Expected Result |
| --- | --- |
| An GETs own doc-A with read grant | May PERMIT |
| An GETs same-tenant doc-B without object grant | DENY/404 per contract |
| An GETs south's doc-C using exact ID | DENY/404 |
| An learns doc-C UUIDv4 from shared link | Still DENY |
| An learns doc-C ULID or UUIDv7 from notification | Still DENY |
| An guesses legacy numeric ID of doc-B | Still DENY |
| An flips one UUID character in URL | Format validity grants zero permission |
| An sends malformed ID | Input rejected, no raw object lookup |
| Viewer An tries PATCH on doc-A | DENY if read-only |
| Editor Binh tries DELETE on doc-B | DENY without delete permission |
| An has read on doc-A, tries export without export grant | DENY export |
| An sets `ownerUserId` to self in JSON | Creates no owner grant |
| An sets `tenantId` to `north` in body/header for doc-C | Server uses real tenant, DENY |
| An passes `project-alpha` and `project-beta`'s doc-B in nested URL | Verifies child actually belongs to parent and permissions |
| An moves doc-B into `project-alpha` via PATCH `parentId` | Cannot bypass `document.move` |
| Actor holds tenant reader role while project ACL restricts | Enforces exact object/project policy |
| Disabled user with unexpired JWT | Denied within revocation SLA |
| North membership revoked | Cannot ALLOW solely because doc-A ID is known |
| Restricted document requires MFA, session lacks MFA | DENY |
| Document on legal hold, user tries delete | DENY per policy even for owner |
| Soft-deleted document | Not returned as active document |
| PIP record missing classification | Never defaults to PERMIT |
| PDP timeout | INDETERMINATE / fail closed |
| Unknown action on new API | Default DENY |
| Client sends `action=read` in body on export route | Route still enforces export action |
| GraphQL document resolver guarded, `owner.privateEmail` unguarded | Test catches related-field leak |
| GraphQL fragment/alias accessing sensitive field | Cannot bypass permissions |
| GraphQL nested documents from another project | Checks each object |
| GraphQL mutation changing `projectId` | Checks move/tenant and transaction |
| Batch with doc-A, doc-B, doc-C | Checks each item; exports no unauthorized objects |
| Batch checks only first item | Integration test catches bug |
| Search querying someone else's `projectId` | Returns no out-of-scope hits/metadata |
| `totalHits`/facets computed over hidden documents | No sensitive info leaked |
| Binh's cursor used in An's session | Cursor grants no permissions |
| Valid signed pagination cursor after access revoked | Cannot bypass authz |
| Unpredictable file storage key leaked | Unreadable without permission/capability |
| User has `document.read` without `document.share` | Cannot mint public share capability |
| Expired signed download URL | DENY |
| Valid signed capability token used on wrong action/resource | DENY |
| One-time bearer capability hit concurrently by two requests | Does not exceed `maxUses` per policy |
| Capability revoked before use | DENY per consistency contract |
| CDN caches owner's rich response served to viewer | No unauthorized fields leaked |
| South tenant cache served to north | No cross-tenant reuse |
| Cached PERMIT after ACL revocation | Does not exceed freshness SLA |
| User role changes between PDP check and PATCH commit | Race handled per consistency model |
| UPDATE missing `expectedVersion` | Concurrency test catches stale-snapshot write |
| Async export worker with global DB credentials | Cannot use service privilege to bypass user authz |
| Export job runs after user loses grant | Reauthorize/delegation per policy |
| Queue message with forged ID/tenant | Worker rejects unverified message |
| New REST endpoint guarded while legacy ID endpoint unguarded | Test catches BOLA on legacy path |
| Different 401/403/404 reveals resource existence | Review anti-enumeration contract |
| Audit records DENY yet row still modified | Catches PEP bypass |
| Audit logs entire private document on DENY | Test catches log leak |
| New secret field added, old serializer returns raw entity | Schema-evolution test catches leak |
| User passes huge ID array | Input/complexity bounded without breaking authz |
| Rate limit blocks scanning yet one known ID reads unauthorized | Test proves rate limit does not fix BOLA |

**A good negative test uses someone else's exact valid ID.** Only when the outcome stays DENY have you tested the authorization boundary; testing non-existent random UUIDs only tests not-found handling.

### 20.1. "Change One Variable" Testing Across Principal–Action–Resource–Context

To isolate root causes:

1. Keep principal An and **document.read**, swap `doc-A` for `doc-B`: tests object permission.
2. Keep `doc-A`, swap An for a user without a grant: tests principal scope.
3. Keep An/`doc-A`, swap **read** for **update**: tests action mapping.
4. Keep An/`doc-A`/read, change tenant membership or classification: tests context and ABAC.
5. Keep everything else, switch document ID format from UUID to legacy numeric in fixtures: decision must still come from policy.
6. Keep PERMIT while revoking permission between check and commit: tests consistency.
7. Keep the exact object ID, call via GraphQL/batch/storage APIs: tests distinct PEPs.

### 20.2. Invariant Independent of ID Randomness

~~~text
For every protected operation:
  resourceId is a locator only;
  principal must be verified;
  server action must be canonical;
  resource metadata must be trusted;
  tenant/object scope must be checked;
  DENY/unknown must not execute;
  field projection must be authorized;
  mutations must respect transaction/consistency rules.
~~~

A useful invariant: **replacing an ID with any other valid ID on which the principal lacks permission must never grant access**, regardless of ID guessability.

## 21. Case Study: UUIDs Did Not Prevent Invoice Leakage

**Context:** A SaaS platform has tenants **atlas** and **nova**. Invoices carry server-generated random UUIDv4s.

- An belongs to atlas, permitted to view invoice **INV-A** in project-alpha.
- Binh belongs to atlas, permitted to view invoice **INV-B** in project-beta. An lacks permission on INV-B.
- Chi belongs to nova, managing invoice **INV-C**.
- `GET /invoices/{invoiceId}` requires login yet returns the row by ID.
- `PATCH /invoices/{invoiceId}` has tenant-level `invoice_editor` role middleware, checking neither project nor object ACL.
- UI lists only invoices An can view and hides Edit for viewers.
- An receives INV-B's UUID in a misdirected notification.
- An learns INV-C's ID from an improperly scoped export file.
- `POST /invoices/export` accepts an array of UUIDs; the worker holds global DB privileges.
- Share links generate long tokens stored in a separate table with 24-hour expiry.
- A GraphQL nested endpoint `project.documents` uses a DataLoader shared across requests.
- The API uses a cache key containing only the invoice ID.
- An admin revokes An's permissions while an old PERMIT stays in the PDP cache.

**Questions:**

1. Why does UUIDv4 fail to protect INV-B once An knows the ID?
2. Does login middleware solve authorization?
3. An has permissions in atlas but not project-beta; which scopes must be checked on GET INV-B?
4. Why does hiding Edit in the UI not stop a direct PATCH?
5. Is tenant-level `invoice_editor` middleware enough if policy restricts by project/object?
6. Does changing the URL tenant to atlas for nova's INV-C let An read it?
7. When querying nested `project.documents`, which permissions and relations must be checked?
8. What bug can a shared DataLoader or invoice-ID-only cache key cause?
9. May the export worker use its DB rights to export every UUID requested by the client?
10. How does a share token differ from an invoice UUID and what constraints does it need?
11. If a share link expired while the CDN still holds the file, what risk exists?
12. When An's permissions are revoked, how must old cached PERMITs be handled?
13. What should a blocked BOLA audit record log, and what must it avoid logging?
14. What tests should be written to prove protection covers leaked IDs, not just non-existent IDs?
15. Which principles should fix the GET, PATCH, and export paths?

**Solution Hints:**

1. A UUID is a locator. Once leaked, checking only ID existence returns INV-B unlawfully.
2. **No.** Authentication proves who An is, not that An may read INV-B.
3. Check the real tenant and specific project/object grant per the invoice type's policy.
4. Users can call APIs directly; the PEP must block on the server.
5. Insufficient if policy constrains by project/object; evaluate **invoice.update** on that exact invoice and context.
6. **No.** INV-C's real tenant is nova; clients cannot redefine a resource's tenant.
7. Project/discover permission, real parent relationship, and permissions on each target document/field per policy.
8. Privileged user's responses or cached entities can be served to others; isolate/project/revalidate.
9. **No.** Technical service rights are not automatic delegation; require export action, per-invoice checks, and actor scope.
10. Share tokens are capabilities issued with action/resource/expiry/revocation, unlike primary IDs.
11. Content may remain downloadable past token expiry if the CDN lacks access controls.
12. Invalidation, TTL/epoch, or online recheck to meet SLA; never treat ID-only cache as authority.
13. Principal, action, resource/type, real tenant, policy version, decision/outcome, and requestId; never log invoice contents or secret tokens.
14. Use the **exact UUIDs of INV-B and INV-C** with An's token, expecting DENY; test read, update, export, and GraphQL.
15. GET checks object/tenant and returns a projection; PATCH checks update permission and conditional mutation; export checks each object/field in the worker or trusted delegated scope.

## 22. Implementation Checklist

- [ ] Every resource ID is treated strictly as a **locator**, never PERMIT evidence.
- [ ] Authentication and authorization are separated on the server.
- [ ] UUIDv4/UUIDv7/ULID/numeric IDs never weaken object-level authorization requirements.
- [ ] Each endpoint maps to the right action per business semantics.
- [ ] PEP verifies principal, action, real resource, tenant, and context prior to protected reads/writes.
- [ ] Tenant is verified from session and resource store, never trusted from arbitrary body/header/path.
- [ ] Object ACL, RBAC, ABAC, ReBAC, and mandatory DENY rules combine per policy.
- [ ] Parent–child relationships are verified in nested routes and move/reparent operations.
- [ ] UUID regexes, disabled UIs, and rate limits never replace permissions.
- [ ] DENY, NOT_APPLICABLE, or INDETERMINATE never turns into ALLOW.
- [ ] Data projections strip out-of-scope fields; raw ORM entities are never serialized.
- [ ] PUT/PATCH/JSON Patch check action and field writes, preventing mass assignment.
- [ ] Mutations bind ID/tenant/version and maintain ACL/grant freshness per SLA.
- [ ] List/search/filter/count/cursor never disclose out-of-scope objects.
- [ ] GraphQL nested resolvers, aliases, DataLoaders, and batches are all protected.
- [ ] Exports check every resource/action/field, not just the first item.
- [ ] Storage keys, signed URLs, share capabilities, and file downloads are guarded separately.
- [ ] Capabilities are issued only by actors with share permission, with proper scope/expiry/revocation.
- [ ] Async workers never use service privileges beyond actor/delegation bounds.
- [ ] Caches and CDNs never share unlawfully across users, tenants, actions, or projections.
- [ ] Audits separate decision, enforcement, and business execution outcomes without leaking data.
- [ ] Negative tests use valid IDs belonging to other users, not only non-existent random IDs.
- [ ] Tests cover legacy paths, admin tools, GraphQL, batches, workers, file storage, and caches.
- [ ] Enumeration monitoring and rate limiting operate as secondary layers, never replacing authorization.

## Key Takeaways

**A random ID, even an unguessable UUIDv4, is not an authorization mechanism.** IDs identify resources, whereas **authorization** must prove the principal is permitted to perform a **specific action on the real resource in the current tenant/context**. When an attacker already knows a valid ID, the server must still **DENY** without a properly scoped grant. Therefore, you need **backend PEPs, trusted PDP/PIPs, tenant/object checks, field projections, conditional mutations, cache/revocation controls, and negative tests** covering GET, PATCH, GraphQL, search, exports, workers, and file downloads. **Capabilities/signed URLs** are an intentional exception only when issued as scoped, expiring credentials with dedicated policy—never permissions born organically from an unpredictable resource ID.
