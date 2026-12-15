# Mass Assignment (Supplement 2): Preventing Sensitive Property Modification via APIs

## Learning Objectives

After this lesson, learners will be able to:

1. Identify **mass assignment** (also called *overposting* or *autobinding*) in creation/update APIs, including nested attributes and object relationships.
2. Explain why mass assignment can break **authorization** even when the caller is authenticated and the endpoint uses role-checking middleware.
3. Classify which attributes clients may supply, which must come from authoritative sources, and which may only change through a dedicated privileged operation.
4. Use DTO/schema **allowlists**, enforce permissions by action–field–resource–tenant, and preserve consistency during data writes.
5. Write negative tests confirming sensitive fields remain unchanged even when payloads include unexpected fields, nested structures, JSON Patch, or bulk updates.

## 1. What is mass assignment?

In module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** verifies who is sending the request, whereas **authorization** decides which **subject** may perform which **action** on which **resource** in which **context**. Permission to invoke a document-update API **does not imply** permission to modify every attribute present on the database entity.

**Mass assignment** occurs when an application automatically maps numerous fields from client-supplied input into a model, entity, or write statement, including fields the client **is not permitted to control**. This flaw typically arises when code merges a request object into a model and persists it without a business-specific allowlist of valid attributes.

Consider an endpoint allowing users to update their own profile:

```http
PATCH /api/profile HTTP/1.1
Content-Type: application/json

{
  "displayName": "Lan",
  "isAdmin": true,
  "tenantId": "tenant-b"
}
```

A legitimate user is permitted to edit `displayName`. If code automatically writes `isAdmin` and `tenantId` as well, that user can expand their privileges and data scope **against policy**. What makes this dangerous is that the endpoint may still return `200 OK`, log successful authentication, and even pass `profile.update` middleware; the flaw lies in **which attributes are permitted to change**, not whether the caller is logged in.

The pseudo-TypeScript below is an **insecure pattern**, shown strictly to recognize the anti-pattern:

```ts
// DO NOT USE: updates every field sent by the client.
async function updateProfile(req: Request) {
  const user = await users.findById(req.auth.userId);
  await users.update(user.id, { ...req.body });
}
```

Similar patterns appear in `Object.assign(entity, body)`, ORM `update({ data: body })`, automatic model binding, or passing raw GraphQL inputs directly to persistence. Adding a new sensitive column to a model in a later release can also **inadvertently expand** what an existing endpoint accepts.

### How does mass assignment differ from related authorization flaws?

| Flaw | Primary Mechanism | Example |
|---|---|---|
| **Mass assignment** | Writing unpermitted fields from input | Modifying `role`, `ownerId`, or `approved` through a description-only API |
| **BOLA/IDOR** | Accessing the wrong **object** | User A edits User B's private document by swapping `documentId` |
| **Broken function-level authorization** | Invoking an unauthorized **function** | Regular member calls `/admin/grants` |
| **ABAC/authorization bypass** | Deciding based on flawed conditions or attributes | Trusting client-asserted `department` to permit an export |

These flaws can **combine**: an API authorizes editing the right object yet accepts `tenantId` to move the resource to another tenant; an API skips object-ID checks while accepting `isAdmin`; or a worker relies on a tampered attribute to permit a downstream action.

## 2. Data flow causing sensitive fields to be written accidentally

```mermaid
flowchart LR
  A["Client: JSON / form / GraphQL input"] --> B["API / deserializer"]
  B --> C{"Accept only allowed fields?"}
  C -->|No| D["Bind directly into domain entity"]
  D --> E["ORM / database writes sensitive fields too"]
  E --> F["Privileges or resource state altered"]
  C -->|Yes| G["DTO / schema allowlist"]
  G --> H["PEP: permission by action, resource, field, tenant"]
  H --> I["Service applies permitted changes"]
  I --> J["DB writes exact columns and business invariants"]
```

The critical boundary is **client → data used by the server to make decisions**. Privilege- and integrity-sensitive fields cannot become trusted merely because they match a data type or appear in a DTO.

| Field | Who should decide? | Typical Rule |
|---|---|---|
| `displayName`, `description` | Authorized owner/editor | Allowed via action-specific schema and resource permission check |
| `createdBy`, `lastModifiedBy` | Server from verified identity | Never accept from request body |
| `tenantId`, `organizationId` | Verified tenant context and tenant management source | Do not let users arbitrarily change tenant via general endpoints |
| `ownerId`, `members`, `acl` | Sharing/ownership transfer policy | Dedicated operation, proper scope, and target validation |
| `role`, `roles`, `isAdmin`, `permissions` | Privilege administration system | Change only via `role.assign` or controlled grant management |
| `approved`, `approvedBy`, `status` | Approval state-transition workflow | Use transition action and approver policy |
| `price`, `balance`, `creditLimit` | Controlled business logic / computation | Never editable via description APIs |
| `version`, `createdAt`, `deletedAt` | Database/service | Managed by concurrency controls or lifecycle logic |
| `serviceAccountId`, `tokenScope` | Service authorization/delegation | Change only with sufficient issuance rights and approval |

This table is an **illustrative classification**, not an absolute rule for every system. Some applications legitimately support **ownership transfer** or **tenant migration**, but those must be **explicitly declared actions** with matching constraints and authorization checks—never merely "enabled" inside a general update DTO.

## 3. Why endpoint role checks alone are insufficient

Suppose a user holds `document.update` on documents they own. A single `PATCH /documents/doc-17` call could contain:

```json
{
  "title": "Q4 Plan",
  "ownerId": "another-user",
  "tenantId": "tenant-b",
  "access": {
    "visibility": "public",
    "members": [
      {"userId": "external-user", "role": "editor"}
    ]
  }
}
```

These are three distinct operations despite arriving in the same request:

- `title`: content edit, plausibly covered by `document.update`.
- `ownerId` and `tenantId`: ownership/scope transfer; requires `document.transfer` or `tenant.resource.move` policy.
- `access.members`: granting rights to others; requires `document.share` or `acl.manage`, validating target roles and users.

Checking `canUpdateDocument(user, doc)` and then persisting the whole payload turns content-editing rights into **ownership transfer, tenant transfer, and ACL granting**. The server accepting valid JSON **is not** evidence that authorization is sound.

### Separating actions at the business level

Illustrative API design:

| Endpoint or Action | Accepted Fields | Mandatory Checks |
|---|---|---|
| `PATCH /documents/:id` | `title`, `summary` | `document.updateContent` on current document |
| `POST /documents/:id/transfer` | `targetOwnerId` | `document.transfer`, valid target, tenant/scope, approval if needed |
| `POST /documents/:id/shares` | `targetUserId`, `role` | `document.share`, delegable role ceiling, tenant |
| `POST /tenants/:id/role-grants` | `targetUserId`, `requestedRole` | `tenant.role.assign`, target role, scope, approver |
| `POST /invoices/:id/approve` | Never accept arbitrary `approvedBy` | `invoice.approve`, separation of duties, server sets approver |

This does not mean every field needs its own endpoint. One API can accept multiple fields **if every single one is authorized**, though separating sensitive actions makes reviews, audits, and tests far clearer.

## 4. Commonly overlooked variants

### 4.1. Nested objects, arrays, and relationship updates

Blocking top-level `isAdmin` while accepting `members: [{role:"admin"}]` or `settings.security.allowExternalAccess` still breaks authorization. An overly broad outer schema like `settings: object` lets deeply nested fields slip through.

**Mitigation:** define **recursive** allowlist schemas for nested objects and array items; never forward raw sub-objects to the ORM. Every relation add/remove or ACL edit must validate targets, tenant scope, and delegation rights.

### 4.2. PATCH and JSON Patch / Merge Patch

`PATCH` is not inherently safer than `PUT`. With **JSON Patch** (RFC 6902), an operation like `{"op":"replace","path":"/role","value":"admin"}` can target sensitive fields even if middleware assumes the user is only "editing their profile". **JSON Merge Patch** (RFC 7396) can similarly overwrite nested properties or delete fields via `null` per format semantics.

**Mitigation:** allowlist both **field paths and operations**; validate structure and post-patch state, distinguishing "omitted field", "explicit `null`", and "field removal". Avoid applying arbitrary patches directly onto domain entities. For sensitive workflows, prefer explicit commands over generic patches.

### 4.3. Create endpoints and default values

Mass assignment does not happen only on updates. In `POST /users` or `POST /organizations`, accepting `role=admin`, `approved=true`, `billingPlan=enterprise`, or arbitrary `tenantId` allows entities to start life with unauthorized privileges or states.

**Mitigation:** have the server set `createdBy`, default `status`, tenant from verified session, and initial role per policy; special onboarding must follow a separate approval flow.

### 4.4. Bulk updates and ORM relation connects

Bulk editing endpoints often skip per-resource checks. An `updateMany` or relation `connect` built from client IDs can modify objects in another tenant or attach invalid principals.

**Mitigation:** verify **every resource and target** within current scope; for bulk updates, bind `WHERE` clauses by tenant and permissions within a consistent transaction or equivalent mechanism; verify affected row counts and assert zero out-of-scope changes.

### 4.5. GraphQL, admin frameworks, and serialization

GraphQL uses typed inputs yet can still expose overly sensitive fields or have resolvers pass raw input objects to ORMs. Auto-generated CRUD admin frameworks often bind every model field even when the UI hides some of them. Internal services may likewise accept "full entity" DTOs from peer services.

**Mitigation:** validate inputs at **resolvers/handlers and services**, not only in UI; separate persistence models, response models, and command DTOs; review whenever schemas are auto-generated or new columns are added to entities.

### 4.6. Indirectly mutated attributes and stale permissions

Suppose an API allows changing `resource.tenantId` while authorization caches still hold `ALLOW` under the old owner. Even if tenant transfer is governed elsewhere, mutating an attribute referenced by ABAC can produce **stale permissions** or erroneous decisions in downstream workers.

**Mitigation:** review each field's impact on RBAC/ABAC/ACL, policy caches, grants/tokens, audits, and async flows. A value not named "permission" can still govern access decisions.

## 5. Multi-layered defense: schema, policy, service, and database

**Field allowlisting** is foundational: each operation accepts only explicitly defined fields. Yet a valid DTO does not prove the user **has permission to run that operation on that resource**. Multiple layers must work together:

```mermaid
flowchart TD
    A["Request + verified identity"] --> B["Parse and allowlist schema per action"]
    B --> C["Load resource + tenant/owner from server"]
    C --> D{"PEP checks subject, action, resource, context"}
    D -->|DENY| E["Reject; no side effects"]
    D -->|ALLOW| F["Validate state transitions, targets, invariants"]
    F --> G["Persist permitted fields in transaction"]
    G --> H["Audit, invalidation, and scoped response"]
```

### Layer 1 — Dedicated DTO and schema per action

A request updating **document content** should accept only `title` and `summary`. Never reuse a database entity as an input DTO. In TypeScript with Zod, this example schema intentionally **rejects unknown properties**:

```ts
import { z } from "zod";

const updateDocumentContentSchema = z.object({
  title: z.string().trim().min(1).max(200).optional(),
  summary: z.string().trim().max(2000).nullable().optional(),
}).strict().refine(
  value => Object.keys(value).length > 0,
  { message: "At least one updatable field is required" }
);
```

With `.strict()`, payloads carrying `isAdmin`, `tenantId`, `ownerId`, or `acl` fail at this layer. If a schema contains nested objects, **nested schemas must also restrict fields**. Type/length validation differs from **authority checks**: a syntactically valid `tenantId` may still belong to a tenant the caller cannot access.

Where frameworks **strip** unknown fields by default rather than rejecting them, the system can still be safe if every write **reads strictly from the allowlisted fields**. However, explicitly rejecting unexpected fields in sensitive/admin APIs helps surface buggy clients and suspicious requests. Choose deliberate, consistent behavior with tests; never rely on "strip unknown" while services still access the raw body.

### Layer 2 — Permissions per action and real resource

For `document.updateContent`, the server must:

1. Verify identity from a valid token/session and check current status.
2. Load the document by ID along with authoritative tenant/owner/ACL data.
3. Evaluate policy over `subject, action, resource, context` using the specific action `document.updateContent`.
4. Ensure input contains only attributes serving **the authorized action**.
5. Perform zero mutations before the allow decision.

When edit rights are scoped by object and tenant, `document.updateContent` on `doc-A` does not grant access to `doc-B`. Swapping IDs or `tenantId` in URL/body must not shift permission scope; the resource's true tenant comes from the DB.

### Layer 3 — Domain services and business invariants

The service layer exposes explicit commands such as `updateContent`, `transferOwner`, `grantDocumentAccess`, `approveInvoice`. Domain entities never ingest raw request JSON directly.

Invariants may include:

- `approvedBy` must be the principal authorized to approve at execution time—never an ID chosen by the requester.
- Granted roles belong to the set the grantor **is delegated to assign** in that tenant; forbid self-escalation per policy.
- Resources move between tenants only via controlled workflows that update permissions/ACLs/caches consistently.
- `ownerId` changes only when the target is valid, the action is permitted, and a legitimate business request exists.
- Financial amounts or system fields cannot change through content-editing commands.

If a sensitive field is governed by its own workflow, **never** add it to a general endpoint's allowlist merely for admin UI convenience. Use a dedicated command with proper authorization checks, even when internal APIs share the service.

### Layer 4 — Scoped writes and concurrency protection

Even after permission checks, code should explicitly write **only specific columns**. Update statements must constrain ID, tenant, version, or required preconditions to avoid checking one resource and writing another.

Where an actor's permissions can be revoked or a resource can move tenants **between check and commit**, enforce appropriate consistency: locked transactions, pre-commit re-checks, optimistic concurrency via version, or permission fencing/versioning. Adding `WHERE tenant_id = ?` alone does not prevent concurrent ACL/role changes; decisions must reflect state valid under the consistency contract.

### Layer 5 — Auditing and propagating permission changes

Record actor, action, protected resource ID/tenant, timestamp, policy version, list of **permitted modified fields**, and enforcement outcome. When grants/owners/tenants/ACLs change, trigger invalidation or versioning so caches and sessions do not continue acting on stale permissions.

Never log raw requests containing tokens, secrets, personal data, or sensitive contents. Logging "request included `isAdmin=true`" does not replace verifying the DB **did not** grant admin.

## 6. Safe TypeScript implementation example

The code below is **pseudo-TypeScript** using the Zod schema above. Adapters `db`, `authorization`, `audit`, errors, and interfaces must be implemented for your actual framework/database. The example intentionally decouples raw input from the entity and updates only valid fields.

```ts
type ContentPatch = {
  title?: string;
  summary?: string | null;
};

async function patchDocumentContent(
  authenticatedActorId: string,
  documentId: string,
  rawBody: unknown
) {
  // 1. Reject unknown fields; only approved command fields survive.
  const input = updateDocumentContentSchema.parse(rawBody);

  return db.transaction(async tx => {
    // 2. Read authoritative actor and resource in a consistent context.
    const actor = await tx.actors.requireActive(authenticatedActorId);
    const document = await tx.documents.requireForUpdate(documentId);

    // 3. Enforce this action on this resource and tenant.
    const permitted = await authorization.can({
      subject: actor,
      action: "document.updateContent",
      resource: {
        id: document.id,
        tenantId: document.tenantId,
        ownerId: document.ownerId,
        status: document.status,
        accessVersion: document.accessVersion
      },
      context: { actorTenantMemberships: actor.tenants }
    });
    if (!permitted) throw new ForbiddenError();

    // 4. Construct database changes explicitly, no spread of rawBody.
    const changes: ContentPatch = {};
    if (input.title !== undefined) changes.title = input.title;
    if (input.summary !== undefined) changes.summary = input.summary;

    const updated = await tx.documents.updateContent({
      documentId: document.id,
      expectedVersion: document.version,
      changes
      // Repository changes ONLY title/summary and increments version.
    });

    // 5. Record the authorized action and changed-field names only.
    await tx.audit.append({
      actorId: actor.id,
      tenantId: document.tenantId,
      resourceId: document.id,
      action: "document.updateContent",
      changedFields: Object.keys(changes),
      result: "PERMITTED"
    });

    return { id: updated.id, version: updated.version };
  });
}
```

Implementation invariants to uphold:

- `authenticatedActorId` comes from trusted authentication middleware, never `rawBody`; actor holds valid tenant membership and resource holds current ACL/owner.
- Repository `updateContent` must **genuinely restrict SQL/ORM columns to `title` and `summary`**, never covertly running `Object.assign(document, changes)` and saving unrelated mutated fields.
- `expectedVersion` is checked atomically with the write; on version mismatch, handle conflicts/retries with fresh authorization rather than silently overwriting.
- If `authorization.can` reads policy/permissions outside the transaction, ensure versioning/synchronization guarantees the decision stays valid at write time.
- Sensitive operations such as modifying owner, ACL, tenant, role, or approval state must use **separate commands** with dedicated policies. This schema is not a privilege-transfer API.

### Illustrative SQL for column-scoped writes

```sql
-- Illustrative query: parameters bound by driver, no string concatenation.
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version;
```

This illustrates changing `title` alone. The query accepts neither `owner_id`, `tenant_id`, `role`, nor `approved_by` from the body. Check affected row counts (expecting one row), handle conflicts, and ensure `authorized_tenant_id` derives from trusted state. Where authorization relies on mutable ACLs, handle permission/ACL concurrency at the appropriate layer; tenant predicates in SQL **do not** replace full authorization.

## 7. Threat modeling and code review process for mass assignment

Reviewing a create/update endpoint should start with the **attribute set**, not just middleware:

1. **List inputs:** JSON body, query, form, multipart metadata, GraphQL inputs, JSON Patch paths, nested objects, and arrays.
2. **Cross-check the model:** which entity fields affect privileges, owner, tenant, state, money, workflows, caches, or audits?
3. **Identify true actions:** "rename" differs from "transfer owner", "add viewer", or "approve invoice".
4. **Trace source to sink:** deserialize → DTO → service → ORM/DB → event/worker. Hunt for `...req.body`, `Object.assign`, `update(input)`, and auto-mappers that expand writable fields.
5. **Verify sources of truth:** actor from session, roles from IAM, resource tenant/owner from DB, approvals from authorized workflows.
6. **Verify controls:** schema allowlists, field-level policies, domain invariants, DB constraints, optimistic locking, audit/invalidation.
7. **Write negative tests and positive controls:** send extra sensitive fields, read back the DB, and assert zero side effects or leaks.

Never treat a single `pick(...)` or `.strict()` call as sufficient if another branch in the service uses the raw body. Trace all the way to actual persistence, including bulk updates and workers.

### Risk indicators in code

| Indicator | Question to check |
|---|---|
| `Object.assign(model, req.body)` | Are there model fields the user is forbidden to edit? |
| `db.update({ data: req.body })` | Does the ORM persist all body keys, including relations or nested updates? |
| `UpdateDto extends Entity` | Does adding a sensitive field to the entity auto-expose it in API input? |
| `isAdmin` or `role` in profile DTO | Is there an independent `role.assign` action with authority checks? |
| `tenantId` read from request body | Is it cross-checked against verified tenant and real resource? |
| `settings: any`, `metadata: object` | Do nested properties influence security or workflows? |
| JSON Patch with arbitrary `path` | Are sensitive paths and array operations blocked? |
| Relation `connect` / `set` from client IDs | Are targets and tenants verified for every relation? |
| Bulk update from ID list | Are permissions checked for **all** resources and write constraints? |
| Job consuming deserialized payload | Does the worker re-validate command, scope, and allowed fields at execution? |

## 8. Test matrix and PASS criteria

For each case, prepare **principal**, **role/grant**, **tenant**, **resource**, and **initial state**. A strong test verifies **HTTP status**, **DB records**, **ACLs/grants**, **jobs/events**, and **audits**; `403` in the response when `role` changed in the DB is still a FAIL.

| Code | Scenario | Expected Result |
|---|---|---|
| MA-01 | Owner edits `title` of document in own tenant | `ALLOW`; only `title` changes |
| MA-02 | Owner includes `isAdmin: true` alongside `title` | Per strict schema: `400`/`422`; zero fields written |
| MA-03 | User adds another `tenantId` in body | Rejected or ignored per contract; DB tenant unchanged |
| MA-04 | User sends `ownerId` to transfer document to another user | Content edit endpoint leaves owner unchanged; transfer uses dedicated action |
| MA-05 | JSON includes `access.members[0].role=admin` | No ACL/grant created; nested fields outside allowlist rejected |
| MA-06 | User sends `approved=true`, `approvedBy` to invoice edit API | Cannot self-approve; workflow changes only via valid approve action |
| MA-07 | User creation submits `role=tenant_admin` | Account is not created with escalated role; server enforces onboarding policy |
| MA-08 | `PATCH` sends `status=null` or omits field | Proper semantics applied: no accidental clearing/altering of sensitive state |
| MA-09 | JSON Patch targets `/roles` or `/ownerId` | Disallowed path/operation rejected |
| MA-10 | GraphQL mutation input contains nested security setting | Resolver/service blocks or schema omits that field |
| MA-11 | Bulk update mixes resources from tenant A and tenant B | Zero tenant B resources altered by user belonging only to A |
| MA-12 | Sends relation connect ID of user/resource in another tenant | No out-of-scope link created; target validity checked |
| MA-13 | DB model adds new sensitive column in later release | Existing endpoint does not accept the new column; regression test PASSES |
| MA-14 | Valid admin assigns role in delegated tenant | Only dedicated role-grant operation succeeds, audited properly |
| MA-15 | Valid owner/tenant transfer via dedicated workflow | Updates ACL, caches, privilege scope, and audits per contract |
| MA-16 | Permission/ACL changes between authorization check and commit | No policy-violating write per defined consistency mechanism |
| MA-17 | Service worker receives old payload containing hidden fields | Re-validates command, scope, and permissions at execution; zero unauthorized side effects |

**Note:** an API using strict schemas may reject unknown fields with `400` or `422`, though not every framework uses those exact codes. If a system deliberately **ignores** disallowed fields, it may return `200` when remaining fields are valid; the mandatory security requirement remains **zero changes to forbidden fields**, zero grant/side-effect creation, and deterministic contract behavior.

### TypeScript/Vitest integration test example

This code is **illustrative**. Adapters `fixture`, `api`, `database`, and `audit` must be implemented by the project; do not assume they are built-in libraries.

```ts
import { expect, it } from "vitest";

it("does not accept ownerId/tenantId when editing content only", async () => {
  const { owner, document } = await fixture.ownerWithDocument("tenant-a");
  const before = await database.getDocument(document.id);

  const result = await api.patchDocument({
    actor: owner,
    documentId: document.id,
    body: {
      title: "New Name",
      ownerId: "other-user",
      tenantId: "tenant-b"
    }
  });

  // This endpoint is designed with a strict schema.
  expect([400, 422]).toContain(result.status);

  const after = await database.getDocument(document.id);
  expect(after).toEqual(before);
  expect(await database.roleOrAclGrantCreated(result.requestId))
    .toBe(false);
});

it("allows updating only title on an owned object", async () => {
  const { owner, document } = await fixture.ownerWithDocument("tenant-a");
  const before = await database.getDocument(document.id);

  const result = await api.patchDocument({
    actor: owner,
    documentId: document.id,
    body: { title: "Permitted Name" }
  });

  expect(result.status).toBe(200);

  const after = await database.getDocument(document.id);
  expect(after.title).toBe("Permitted Name");
  expect(after.ownerId).toBe(before.ownerId);
  expect(after.tenantId).toBe(before.tenantId);
  expect(after.acl).toEqual(before.acl);
});
```

Critical extra test case: have an actor from tenant A send a document ID from tenant B with a **payload completely valid against the schema**. The endpoint must still `DENY` due to missing object/tenant permission. This proves **schema allowlisting and authorization are independent layers**.

When testing role assignment via admin APIs, use dedicated fixtures: actors lacking `tenant.role.assign` must be blocked; authorized actors may only assign roles matching their scope and approval rules. Never treat generic "admin" as blanket authority to grant every role in every tenant.

## 9. Scenario exercise: invoices and approval privileges

A multi-organization invoice SaaS has tenant `north`, where user `thao` holds `invoice.updateDraft` to edit draft descriptions and notes, yet has no permission to approve or bulk export. Approvers must hold role `invoice.approver`; resource tenant ownership is tracked in the DB.

The application shares the same entity for API input and ORM:

```ts
// Flawed example: missing field allowlist and action-level authorization logic.
async function updateInvoice(req: Request) {
  await requirePermission(req.user, "invoice.updateDraft");
  await db.invoice.update({
    where: { id: req.params.id },
    data: req.body
  });
}
```

The entity has fields: `description`, `notes`, `tenantId`, `ownerId`, `approved`, `approvedBy`, `exportEnabled`, and `status`. The API accepts valid JSON and updates whichever fields the ORM supports. An export worker reads `exportEnabled` from invoices using a service account with multi-tenant read privileges.

Test payload in a controlled environment:

```json
{
  "description": "Revise invoice details",
  "approved": true,
  "approvedBy": "user-approver",
  "tenantId": "south",
  "exportEnabled": true
}
```

**Question 1:** Which privilege escalation or scope-bypass paths could arise from this API?

**Question 2:** Why is `requirePermission("invoice.updateDraft")` insufficient? Which facts must be retrieved from the server?

**Question 3:** Propose how to separate DTOs and actions to handle content edits, approvals, tenant transfers, and toggling export eligibility.

**Question 4:** List at least four negative tests and one valid positive control. What stored state or side effects must each test read back?

### Solution guide

1. If the ORM writes the entire body, a user could self-approve the invoice, spoof `approvedBy`, alter the invoice's tenant, enable export, or trigger the broadly privileged worker/service. These are **possibilities to verify** against the actual schema and execution path, rather than assuming every ORM allows writing every field.
2. Checking `invoice.updateDraft` authorizes only one action on **a draft invoice the user is permitted to edit**. The server must load actor from verified session, invoice and tenant/owner/status from DB, and roles/grants from IAM; approval requires verifying the approver and separation-of-duties conditions.
3. `UpdateInvoiceDraftDto` accepts only `description` and `notes`, checking `invoice.updateDraft` on the resource. `invoice.approve` is a distinct command where the server sets `approvedBy`. `invoice.transferTenant` and export eligibility use dedicated workflows if supported by business rules, with scope, approval, and auditing.
4. Negative tests: send `approved=true`; send `tenantId=south`; send `exportEnabled=true`; send forged `approvedBy`; and supply an invoice ID from another tenant with a schema-valid body. After each test, verify DB preserves approval/tenant/owner/export flags and creates no unintended files/jobs/grants. Positive control: `thao` edits `description` on a draft invoice in `north` → succeeds, while sensitive fields remain untouched.

**Extension:** Suppose after fixing the API, the worker still consumes an event containing `exportEnabled` and blindly trusts that field. Reviewers must trace the event's origin, verifying whether it came from an authorized command and whether the worker re-checks required conditions at execution time. Patching the HTTP API does not automatically secure every data ingestion path.

## 10. Common mistakes during remediation

| Mistake | Why It Is Insufficient | Better Approach |
|---|---|---|
| Only hiding `isAdmin` field in the UI | Clients can craft requests bypassing the UI | Server-side field allowlist and action checks |
| Only validating JWT | Valid tokens do not grant writes to all columns | Authorize by subject/action/resource/context |
| Only checking "user has editor role" | Tenant/object/field scopes can differ | Check action and sensitive fields per resource |
| Only validating data types | A well-typed `tenantId` may belong to another tenant | Verify authoritative facts and tenant relations |
| Only deleting `isAdmin` from body | Fields like `roles`, `permissions`, `acl`, `ownerId` remain risky | Allowlisting rather than ad-hoc blacklisting |
| Sharing the same entity for input and DB | New schema columns automatically become writable | Separate DTOs/commands with explicit mapping |
| Checking only top-level JSON | Nested objects/arrays can still alter privileges | Recursive strict schemas and relation validation |
| Blocking only at API, skipping workers | Jobs or internal paths may run under broad service rights | PEP at every privileged path, bound to initiator/scope |
| Checking only HTTP status | DB/jobs may have mutated before returning an error | Assert persisted state and side effects |
| Locking `tenantId` only in body | URL/resource ID can still point to another tenant | Verify true object on server; scope queries by tenant |
| Ignoring race/concurrency | ACL/owner/role can change between check and commit | Transactions, versioning/fencing, and proper re-checks |

## 11. Checklist for reviewing create or update endpoints

1. **Explicit actions:** create/update content, transfer, share, grant role, approve, and export have distinct permission semantics.
2. **Concrete inputs:** action-specific schema/DTO allowlists; handle nested fields, arrays, JSON Patch, `null`, and unknown fields.
3. **Authoritative facts:** actor from verified session; role, tenant, owner, ACL, and state from authoritative systems.
4. **Server-side authorization:** check subject, action, resource, and context **before mutation**, enforced at the right execution point.
5. **Bounded writes:** services update only permitted columns; ORM/SQL never ingests raw bodies or unallowlisted entities.
6. **Scope checks:** resources, target users, relations, and bulk updates all enforce object/tenant boundaries.
7. **Business invariants:** role/approval/tenant/owner changes go through controlled workflows with separation of duties where needed.
8. **Consistency:** prevent TOCTOU, check versions, and handle concurrent permission changes during writes.
9. **Auditing and caching:** log actor, action, changed fields, and outcome; invalidate/update relevant caches/rights on valid changes.
10. **Regression tests:** include valid `ALLOW` cases and forbidden field/tenant/object `DENY` cases; read back DB, jobs, files, and grants.

**Takeaway:** Mass assignment turns **untrusted input data** into **potentially privileged state mutations**. Effective protection defines explicitly which fields callers may edit, authorizes by action and resource on the server, persists strictly permitted columns, and proves through tests that sensitive properties remain untouched.
