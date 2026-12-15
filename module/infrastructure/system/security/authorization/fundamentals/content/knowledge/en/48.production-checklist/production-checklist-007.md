# Field-Level Checked: Pre-Production Checklist for Field-Level Authorization

An API may properly check `document:read` on the right document yet still leak `personal_email`, `salary`, or `internal_notes` if the response returns the raw object directly from the database. Similarly, a user allowed to edit `title` might try adding `ownerId`, `tenantId`, or `approvalStatus` in the JSON body; if the server persists the entire body, they can alter permission-deciding attributes even though middleware permitted `document:update`.

That is why **field-level authorization** must be a separate pre-production check item. It answers two questions:

1. **Read:** Is the subject allowed to receive the value of this **specific field**, in raw or masked form, on this resource, in the current context?
2. **Write:** Is the subject allowed to **change this specific field** from the old value to the new value, via the current action and within granted scope?

This lesson belongs to the **Production Checklist** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It extends authorization by **subject – action – resource – context**, RBAC/ABAC, object/tenant permissions, server-side checks, policy management, auditing, and access vulnerability testing. **Being allowed to read an object does not mean being allowed to read every field; being allowed to update an object does not mean being allowed to edit every field.**

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **object-level** from **field-level authorization**, and distinguish read permissions, write permissions, masking, and permissions to use fields in filtering/sorting.
2. Build an inventory of sensitive fields, owners/scopes, classification sources, policies, and corresponding PEPs for APIs, workers, exports, and integration flows.
3. Prevent mass assignment, over-posting, excessive data exposure, GraphQL overfetching, nested-field bypasses, and indirect leaks via search/count/errors.
4. Design contracts that allow **only explicitly permitted fields**, reject unknown fields, and protect sensitive state transitions.
5. Enforce server-side per RBAC/ABAC, tenant, object, state, policy, and masking/audit obligations; prevent cache/TOCTOU from undermining enforcement.
6. Produce negative test evidence and **go/no-go** criteria before marking the production checklist complete.

## 1. Where Does Field-Level Authorization Sit in the Authorization Model?

Consider a request:

```text
subject  = user:u_editor, role=project_editor@t_red/p_alpha
action   = document:read or document:update_metadata
resource = document:doc_17, tenant=t_red, project=p_alpha
context  = session assurance, status, classification, purpose...
field    = personal_email / owner_id / title / internal_notes
```

During object-level evaluation, the system asks whether `u_editor` is allowed to perform the action on `doc_17`. During field-level evaluation, the system additionally asks **whether each piece of data inside the object may be viewed/edited**. A field may be modeled as part of the resource (`document:doc_17/field:personal_email`) or as a target attribute in the authorization request; what matters is a **consistent contract and enforcement**.

```mermaid
flowchart TD
    U[Subject + trusted session] --> R[Resolve resource / tenant / ACL]
    R --> O{Object action Permit?}
    O -- No --> X[Block entire request]
    O -- Yes --> F[Field-policy evaluation]
    F --> D{Field action + obligations?}
    D -- Deny / error --> E[Hide, reject, or block changes]
    D -- Permit --> S[Read/write only permitted fields]
    S --> A[Audit outcome]
```

### 1.1. Outcomes to Distinguish

| Check | What Does It Allow? | What Does It Not Automatically Allow? |
| --- | --- | --- |
| `document:read` | Read document in scope per object policy | Read `salary`, `secret_token`, or `internal_notes` |
| `document:update_metadata` | Edit clearly scoped metadata | Transfer ownership, switch tenant, downgrade classification |
| `document.field:read:email` | Read email in a specific document | Export email list of the entire tenant |
| `document.field:write:title` | Change title per conditions | Change `ownerId` via mass assignment |
| `report:export` | Create export for granted resources | Export all columns or bypass masking |
| `audit:query` | Query events within granted scope | View tokens/secrets or another tenant's data |

The product does not have to use these exact illustrative permission names. A system may represent `field:read`, `field:update`, projection policies, or obligations. Regardless of representation, **an “object Permit” status is never a verdict for individual sensitive fields**.

### 1.2. Field-Level Has Three Distinct Permission Dimensions

A field can be:

- **Read as a value:** returning the raw value in APIs, UI, exports, or webhooks.
- **Written/modified:** changing the stored value, including setting to `null`, deleting, or transferring owner.
- **Used in queries:** filtering, sorting, searching, grouping by, or counting by that value.

For example, a user disallowed from reading `medical_status` who is still permitted to query `?medical_status=positive` can infer the information through returned ID lists, result counts, or response timing. Therefore, **field-level read** policies and **field usage** policies must be explicitly designed rather than merely stripping the field from the JSON response.

## 2. Prerequisite: Field Inventory and Data Classification

The production checklist cannot be marked passed if the development team does not know which fields exist and how sensitive they are. A sample inventory:

| Resource/field | Illustrative Classification | Read | Write | Notes |
| --- | --- | --- | --- | --- |
| `document.title` | Standard | Member with `document:read` | Editor when `draft` | May appear in search results |
| `document.description` | Standard | Member with read access | Editor when `draft` | May contain free-text PII |
| `document.ownerId` | Privilege-sensitive | Users allowed to view metadata | Only `transfer_ownership` action | Change can grant additional permissions |
| `document.tenantId` | Security boundary | Limited metadata | Never via generic PATCH | Tenant move is a separate workflow |
| `document.classification` | Protective attribute | Per policy | Only role allowed to reclassify | Forbid arbitrary downgrade |
| `document.internalNotes` | Internal | Authorized reviewer | Reviewer with field write access | Not automatically returned to viewers |
| `report.personalEmail` | PII | Viewer with conditions or masking | Approved principal/workflow | Exports must preserve masking obligation |
| `report.salary` | Sensitive | HR/finance within scope | Dedicated payroll workflow | Do not expose via generic data API |
| `user.mfaSettings` | Security-critical | Minimal metadata only | Dedicated endpoint/step-up | Never leak seeds/secrets |
| `roleAssignment.role` | Security-critical | Per role-view permission | `role_assignment:grant/revoke` | Block self-granting privileged roles |
| `auditEvent.actorRef` | Audit data | Auditor in right tenant/scope | System-append only | Disallow tampering by investigated users |

Classifications and roles in the table are **illustrative only**: real systems must base them on data classification, legal requirements, and product contracts.

### 2.1. What Attributes Must a Field Inventory Contain?

For each field, include at minimum:

1. **Canonical name and path:** e.g., `document.internalNotes`, `customer.contacts[*].email`.
2. **Type and structure:** string, object, array, map, enum; nullable or required.
3. **Data source:** DB, derived field, third-party enrichment, secret manager.
4. **Protection classification:** public, internal, restricted, or internal taxonomy.
5. **Policy owner:** team deciding who can read/write and under what control conditions.
6. **Object/tenant owner:** parent resource, tenant/project boundaries.
7. **Actions:** read, export, write, transfer, redact, declassify, filter/search.
8. **Obligations:** mask, omit, step-up, approval, audit, retention.
9. **Exposure surfaces:** detail/list/search APIs, GraphQL, CSV/PDF, logs, caches, webhooks, workers.
10. **Evidence:** test IDs, responsible PEP, schema/version, and review date.

**Critical trap:** A new field named `debugInfo` or `metadata` may hold sensitive contents despite being unclassified. **Unclassified/unknown fields must default to not being exported or updated automatically**; an owner must decide.

### 2.2. Nested Fields and Canonical Paths

Nested payloads are frequently overlooked:

```json
{
  "title": "Quarterly report",
  "contacts": [
    { "name": "An", "personalEmail": "an@example.test" }
  ],
  "metadata": {
    "security": { "classification": "restricted" }
  }
}
```

If only the top-level key `classification` is forbidden, the client might update `metadata.security.classification` or an equivalent path in JSON Patch. You need **canonical field paths** and validation schemas for nested objects/arrays/maps, bounding depth and operation count; do not treat dots in keys, JSON Pointer escapes, or array indices as negligible details.

Do not hand-roll path parsers with arbitrary string concatenation. Use reviewed libraries/schemas with clear canonicalization rules, guarding against dangerous keys like `__proto__`, `constructor`, or `prototype` when merging objects in JavaScript. For maps with dynamic keys, define how keys map to permissions; never apply a blanket `metadata:*` just because keys were not enumerated.

## 3. Common Vulnerabilities Causing Field-Level Failures

### 3.1. Excessive Data Exposure: Returning Raw Database Entities

```ts
// WRONG: permission to read a document does not mean seeing every property.
const doc = await repository.findById(documentId);
await authorize(actor, "document:read", doc);
return res.json(doc);
```

If the object contains `internalNotes`, `salary`, `apiKeyHash`, or `securityFlags`, the serializer may accidentally include them in the response. Hiding fields with CSS or omitting them in frontend rendering **does not stop** users from calling the API directly. Adding a new DB column can silently widen returned data if using `res.json(doc)` or object spreading.

**Control:** map DTOs/output projections via a **field allowlist** and per-field policies; never serialize raw entities. Watch out for nested DTOs, debug endpoints, error objects, and automatic schema serialization.

### 3.2. Mass Assignment / Over-Posting: Writing the Entire Body

```ts
// WRONG: body may contain ownerId, tenantId, classification, permissions.
await authorize(actor, "document:update_metadata", document);
await repository.update(document.id, req.body);
```

The user sends `{"title":"Valid","ownerId":"u_attacker","tenantId":"t_blue"}`. Even though policy Permitted updating metadata, if the ORM/builder accepts fields outside the list, security data gets altered. Consequences can include **privilege escalation via ownership**, **cross-tenant bypass**, **classification downgrade**, or altering approval flows.

**Control:** **strict** input DTOs/schemas rejecting unknown fields; separate field write policies from generic updates; operations changing privileged owner/tenant/role/status must have dedicated commands/actions.

### 3.3. Masking Only in UI or a Single Endpoint

`GET /reports/r_7` applies masking, while `GET /reports`, `POST /exports`, webhooks, or an admin endpoint return the same field raw. A field-level policy existing only on the frontend fails to protect all data consumption paths.

**Control:** share field policy definitions, enforce in services/serialization/export pipelines, and test all entry points; still verify obligations at each specific output point because different formats expose data differently.

### 3.4. Nested GraphQL Queries

```graphql
query {
  document(id: "doc_17") {
    id
    title
    owner {
      email
      mfaSettings
    }
    auditHistory {
      actorIp
    }
  }
}
```

A GraphQL schema may allow querying nested fields that normal UI views do not select. Authorizing only the root `document` is insufficient: resolvers/field policies must govern `owner.email`, `mfaSettings`, and `auditHistory.actorIp`. Schema introspection and query validation **do not replace** field-level authorization.

### 3.5. Side Channels via Search, Filter, Count, and Sort

Hiding `salary` from the response while allowing filters like `salary > 100000` reveals high-earning individuals, especially combined with counts/pagination. Likewise, sorting by `risk_score` or error messages like “this email already exists in tenant X” can disclose data.

**Control:** authorize `field:filter`, `field:sort`, `field:aggregate` if those operations can leak information; limit inference via counts, errors, timing, and combinatorial queries according to the threat model. Do not claim a field is “hidden” merely because the key is absent from JSON.

### 3.6. Derived Fields and Transformed Data

`ageFromDateOfBirth`, `totalCompensation`, `hasOutstandingDebt`, or `riskCategory` can leak underlying data. Policies must assess the **sensitivity of derived values**, never assuming a derived field is public just because its name differs from the source field.

### 3.7. Caching, Workers, and Delegation Tokens

If a cache key omits **field projection, subject/tenant, policy revision, and relevant context**, a response containing sensitive fields from an authorized user may be served to an unauthorized user. A worker running under a service account might also export raw fields because it omits the initiating user's field-level obligations.

**Control:** cache responses scoped by appropriate projection/authority, or cache raw data only inside a trusted boundary and **re-filter at output**; workers receive verified actor/delegation context and enforce field policies; download endpoints recheck permissions on the artifact and released contents.

## 4. Designing a Field-Level Permission Model with RBAC/ABAC/Tenant

A field-level decision can be represented as:

```text
authorizeField(
  subject,
  action = document.field:read | document.field:write,
  resource = document:doc_17 / field:internalNotes,
  context = {
    tenant, project, status, classification,
    purpose, sessionAssurance, proposedValue
  }
)
-> Permit | Deny | NotApplicable | Indeterminate
   + obligations if Permit
```

### 4.1. Example Policy Matrix

| Subject | `title` read/write | `internalNotes` read/write | `ownerId` read/write | `personalEmail` read/write |
| --- | --- | --- | --- | --- |
| Viewer in right project | Read / No | No / No | Read metadata / No | Masked / No |
| Editor in right project | Read / Write if draft | No / No | Read metadata / No | Masked / No |
| Scoped reviewer | Read / No | Read / Write per workflow | Read / No | Masked / No |
| Delegated owner | Read / Write per rule | Per classification | Read / Only via transfer flow | Per policy |
| Tenant admin | Per scope | Per policy, not full read by default | Read / Self-transfer may be blocked | Per policy and obligations |
| Export service | Per delegated scope | Not by default | Per output design | Only approved masked form |

Illustrative decisions are not universal rules. A tenant admin may also **be barred** from reading sensitive PII fields if the admin role is strictly for tenant configuration.

### 4.2. Order of Applying Protections

An easy-to-review sequence:

1. Verify subject and tenant/identity context.
2. Resolve the real resource, owner, classification, and state from trusted sources.
3. Check the **object-level action**.
4. Determine the list of requested/proposed fields to read or change.
5. For **each field**, check field action permissions + ABAC conditions; apply hard guardrails for tenant, classification, and policy denials.
6. Check obligations: masking, MFA/step-up, approval, audit.
7. Return only valid fields or commit only authorized changes.

An RBAC `Permit` for `document:read` must never override a mandatory `Deny` on `salary` or a tenant guardrail. On PDP errors or missing classification, never “assume the field is public”. **Explicit Permit only**.

### 4.3. Field-Level Writes Can Depend on Old and New Values

For example, only `security_reviewer` may **downgrade** classification from `restricted` to `internal` after approval; yet a normal editor may **upgrade** classification from `internal` to `restricted`. Checking only “has write permission on the classification field” would be too broad. Policy must evaluate:

```text
resource.classification_before = "restricted"
proposed.classification_after  = "internal"
actor.role                    = "project_editor"
action                        = "document:declassify"
=> Deny
```

Similarly, owner transfers or modifying `approvedBy`, `legalHold`, `paymentAccount`, or `role` typically require **dedicated actions** and state-transition checks rather than looking solely at the field name.

## 5. Read APIs: Returning Only Authorized Projections

Example document read contract:

```http
GET /documents/doc_17?fields=id,title,ownerId,internalNotes
Authorization: Bearer <access-token>
```

The server cannot trust the client to pick only permitted fields. Use one of two contracts:

- **Strict explicit selection:** If the client requests any unauthorized field, return `403` (or an error avoiding resource disclosure) and return no fields at all. This makes sensitive-data testing straightforward.
- **Server-defined filtered projection:** Return the authorized subset per schema and product rules, omitting forbidden fields from output. Clearly define the distinction between **unauthorized**, **true null**, and **non-existent field**; do not leak sensitive info via metadata/errors.

In both approaches, **projections must be constructed on the server based on policy**. A response containing a masked field (e.g., `a***@example.test`) is still a decision to release transformed data, not public by default.

### 5.1. TypeScript Example: Field-Read Projection

The code below is **pseudocode** using illustrative type/function names. Objects `documentStore`, `authorization`, and `fieldRegistry` must be implemented for the real system.

```ts
type DocumentViewField = "id" | "title" | "ownerId" | "personalEmail";

type AuthzEffect = "Permit" | "Deny" | "Indeterminate" | "NotApplicable";
type FieldReadDecision =
  | { effect: "Permit"; transform: "raw" | "mask_email"; policyRevision: string }
  | { effect: Exclude<AuthzEffect, "Permit"> };

async function getDocumentProjection(
  principal: VerifiedPrincipal,
  documentId: string,
  untrustedFields: unknown
): Promise<Record<string, unknown>> {
  const requested: DocumentViewField[] =
    fieldRegistry.parseStrictReadSelection(untrustedFields);
  const doc = await documentStore.findInAuthorizedTenant({
    id: documentId,
    tenantId: principal.activeTenantId
  });
  if (!doc) throw new NotFound();

  const objectDecision = await authorization.evaluateObject({
    subject: principal,
    action: "document:read",
    resource: doc
  });
  if (objectDecision.effect !== "Permit") throw new Forbidden();

  const result: Record<string, unknown> = {};
  for (const field of requested) {
    // PDP errors and malformed responses must not become Permit.
    const decision: FieldReadDecision = await authorization.evaluateField({
      subject: principal,
      action: "document.field:read",
      resource: doc,
      field
    });
    if (decision.effect !== "Permit") throw new Forbidden();

    const raw = fieldRegistry.readTrustedValue(doc, field);
    result[field] = decision.transform === "mask_email"
      ? maskEmail(raw)
      : raw;
  }
  return result; // Never spread doc into this DTO.
}
```

**Mandatory implementation details:**

- `parseStrictReadSelection` allows only registered field names; rejects unsupported nested/unknown fields, duplicates, or oversized payloads. Newly added DB columns **never** appear automatically in output.
- `findInAuthorizedTenant` uses the verified tenant; data loading may need projection optimization to limit holding sensitive fields in memory.
- `evaluateField` must bind the decision to the exact resource, tenant, action, field, revision, and context; reject malformed schema responses.
- `maskEmail` illustrates a transformation obligation; for more sensitive fields, **complete omission** may be required. Masking must be tested on edge-case inputs (null, Unicode, varied formats, arrays).
- Do not log the entire `doc` or `result` if they contain PII; audit keeps decision metadata and enforcement outcome per policy.
- The example uses strict selection. If a product chooses filtered projection, the subset-returning policy must be explicitly designed; never silently swallow a PDP error into a `Permit`.

### 5.2. Applying to List, Search, and Export

For `GET /documents`, check **each object** or use a query proven equivalent to the policy; then apply field projection per item. Never fetch 100 raw objects and send them to the client hoping the UI renders only `title`.

For CSV/PDF exports:

1. Verify actor, tenant, and `report:export` permission.
2. Check each record and each exported column/field.
3. Apply appropriate masking/aggregation before creating the downloadable artifact.
4. Never store uncontrolled raw artifacts and mask only at the download page.
5. Separately check permission to **download the artifact** along with validity period, scope, and authorized recipient.
6. Audit the job, item/field counts processed, and outcome; never log raw data.

Do not forget webhooks, email notifications, audit dashboards, and error/debug responses: they are also **data egress paths**.

## 6. Write APIs: Blocking Mass Assignment and Evaluating Each Changed Field

A secure update workflow never starts with `repository.update(id, req.body)`. It starts by **parsing the right action command** and checking permissions on the **proposed set of changes**.

### 6.1. Distinguishing Three Commands with Different Privilege Levels

```text
PATCH /documents/doc_17/metadata
  action = document:update_metadata
  allowed candidates = title, description

POST /documents/doc_17/transfer-ownership
  action = document:transfer_ownership
  required approval = policy dependent

POST /documents/doc_17/declassify
  action = document:declassify
  required approval / audit = policy dependent
```

These are API design examples only. A unified endpoint with a command type may be used, provided it verifies the **action for each command/field**, disallowing generic updates from expanding privileges via payload.

### 6.2. TypeScript Example: Strict Patch and Pre-Commit Check

```ts
type MetadataPatch = {
  title?: string;
  description?: string | null;
};
type EditableField = keyof MetadataPatch;

async function updateDocumentMetadata(
  principal: VerifiedPrincipal,
  documentId: string,
  rawBody: unknown
): Promise<void> {
  // Reject unknown fields, nested objects, non-string title, and dangerous keys.
  // Accept only title/description; ownerId/tenantId/classification are invalid.
  const patch: MetadataPatch = parseStrictMetadataPatch(rawBody);
  const requestedFields = Object.keys(patch) as EditableField[];
  if (requestedFields.length === 0) throw new BadRequest("Empty patch");

  const original = await documents.findInAuthorizedTenant({
    id: documentId,
    tenantId: principal.activeTenantId
  });
  if (!original) throw new NotFound();

  const objectDecision = await authorization.evaluateObject({
    subject: principal,
    action: "document:update_metadata",
    resource: original
  });
  if (objectDecision.effect !== "Permit") throw new Forbidden();

  // Field write is a separate decision; setting null is still a change.
  for (const field of requestedFields) {
    const fieldDecision = await authorization.evaluateField({
      subject: principal,
      action: "document.field:write",
      resource: original,
      field,
      before: original[field],
      after: patch[field],
      context: { operation: "document:update_metadata" }
    });
    if (fieldDecision.effect !== "Permit") throw new Forbidden();
    await obligations.requireSatisfied(fieldDecision.obligations);
  }

  await database.transaction(async tx => {
    const current = await tx.documents.requireForUpdate(
      documentId, principal.activeTenantId
    );
    // Recheck authoritative resource/role/policy revisions; if changed,
    // abort/re-authorize rather than relying on stale Permit.
    await authzConsistency.requireStillValid({
      principal, original, current, requestedFields
    });
    await tx.documents.updateOnlyAllowedFields(current.id, patch);
    await tx.audit.append({
      eventType: "document.metadata_updated",
      actorId: principal.id,
      tenantId: current.tenantId,
      documentId: current.id,
      changedFields: requestedFields
      // No raw PII/secret field values in audit.
    });
  });
}
```

**Limitations and notes:**

1. `parseStrictMetadataPatch` must perform **runtime schema validation** (unknown keys = error). TypeScript types do not stop clients from sending extra fields. Check for duplicate JSON keys and canonical form if parsers/proxies interpret payloads differently.
2. `Object.keys(patch)` is safe here only because the strict parser removed unknown/prototype keys and normalized input. For JSON Patch / JSON Merge Patch, apply corresponding rules rather than reusing this parser.
3. `fieldDecision.effect === "Permit"` is only a necessary condition; validate integrity, policy revision, obligations, and session per the chosen model.
4. `authzConsistency.requireStillValid` is a concrete implementation contract. A lock on the document **does not by itself protect** roles/tenant memberships/policies residing in another store. If immediate revocation is required, use corresponding revision/epoch or transaction/coordination mechanisms.
5. `updateOnlyAllowedFields` must maintain a repository whitelist and never spread the whole payload into a model. When updating multiple fields concurrently, handle atomicity per contract: never commit an unexpected partial update.
6. `document:update_metadata` does not allow changing owner, tenant, or classification. For those actions, evaluate old/new values, target identity, separation of duties, and dedicated approvals.
7. Mandatory logging/auditing must align with transactions or an outbox. Never claim an event reached the SIEM merely because the outbox committed.

### 6.3. PUT, PATCH, Null, and Omitted Have Different Meanings

A range of bugs arise when programs fail to distinguish:

| Payload | Possible Meaning | What to Consider |
| --- | --- | --- |
| `description` omitted | No change (per JSON merge/command contract) | Do not silently clear description |
| `"description": null` | Clear value (if schema allows) | Still requires field write permission |
| `"description": ""` | Set empty string | Business validation |
| `"ownerId": null` | Could clear owner or alter ownership | Does not belong in metadata update |
| `"members": []` | Could remove all members | Dedicated member-management action |
| JSON Patch `remove /classification` | Delete security field | Reject outside privileged action |

With `PUT` replacing the entire object, define how fields the caller **cannot read or write** are handled: never take a payload missing security fields and overwrite them with null; use separate command APIs or server-side merging preserving unauthorized fields. When applying JSON Patch, normalize and check every `add/remove/replace/move/copy/test` path—both **source and destination** of `move/copy`.

### 6.4. Bulk Updates and Nested Arrays

For example, `PATCH /users/bulk` changes emails for 100 people. A `Permit` for the first user **does not** apply to the remaining 99. Similarly, updating `contacts[3].email` requires verifying the actual element, the contact's owner/tenant, the field action, and post-change invariants—not just searching for `"email"` in keys.

Choose explicit semantics:

- **All-or-nothing:** validate and authorize everything before committing (within a transaction or equivalent workflow).
- **Partial:** each item gets its own outcome without exposing data from unauthorized items; accurately audit changed items.

## 7. Blocking Bypass Paths Outside Normal Endpoints

A field-level check in the controller alone will not protect the system if other paths still read/write objects directly.

```mermaid
flowchart LR
    HTTP[REST / GraphQL] --> DOMAIN[Domain service]
    BATCH[Batch / Bulk] --> DOMAIN
    WORKER[Queue / Worker] --> DOMAIN
    ADMIN[Admin / Support tools] --> DOMAIN
    DOMAIN --> POLICY[Field authorization / obligations]
    POLICY --> REPO[Trusted repository / output projection]
    REPO --> DB[(Resource store)]
    REPO --> EXPORT[JSON / CSV / Webhook / Download]
```

### 7.1. API, GraphQL, SDK, and Admin Console

- **REST:** detail, list, search, patch, update, export, admin/debug endpoints.
- **GraphQL:** nested resolvers, aliases, fragments, field arguments, mutations, introspection do not alter permissions.
- **RPC/service-to-service:** service callers have their own identities and do not automatically inherit end-user field permissions.
- **Admin/support:** may need supervised access to certain fields, without implicitly bypassing tenants and masking.
- **SDK:** calling the same API means obeying the same server policy; never rely on hiding methods in a client SDK.

### 7.2. Background Jobs, Notifications, and Exports

Workers receive jobs with `actorId`, `tenantId`, `fieldNames`, and object lists; these values must come from **trusted job records or signed/verified grants**, not self-declared messages. Execution must enforce assigned policies and consistency/revocation commitments.

Email notifications/webhooks can leak fields indirectly:

```json
{
  "event": "document.updated",
  "documentId": "doc_17",
  "changes": {
    "personalEmail": "private@example.test",
    "internalNotes": "internal-only"
  }
}
```

If the recipient is not allowed to see those two fields, the event payload is a leak path. Define **outbound event schemas** and per-recipient or per-integration projection/masking instead of emitting raw modified rows.

### 7.3. Logs, Analytics, and Caches

Do not log raw `req.body` or `doc` into application logs for debugging, as they may contain fields log readers cannot view. Analytics/tracing can become a secondary copy of sensitive data. Restrict pipeline access, minimize payloads/attributes, and verify retention.

CDN caches or shared response caches must never serve an admin's projection to a viewer. Cache keys and scopes can include subject/tenant, field selection, policy/attribute revisions, and masking mode, or perform post-cache filtering inside a proven-safe trust boundary.

## 8. Field-Level, Multi-Tenant, and ABAC: Non-Negotiable Invariants

Before field policy runs, **the resource must be within the user's allowed scope**, barring valid delegation. There is no cross-tenant access just because a field is marked `public` inside a non-public object.

**Suggested invariants:**

1. **Object first:** an object-level `Deny` blocks all field actions.
2. **Tenant isolation:** a role in tenant A grants neither read nor write on fields of tenant B objects.
3. **No implicit fields:** new/unknown fields are not readable/writable automatically.
4. **No read→write escalation:** field read permission does not grant field write permission.
5. **No metadata bypass:** generic patch cannot modify tenant/owner/ACL/classification/approval.
6. **No downgrade without authority:** moving data from `restricted` to `public` requires a separate action and approval when policy demands it.
7. **Mandatory obligations:** mandatory masking/step-up/audit cannot be skipped on any egress/write path.
8. **Fail closed:** `Deny`, final `NotApplicable`, `Indeterminate`, PDP/PIP failures, or missing facts never produce `Permit`.
9. **Version integrity:** never serve stale cached projections/`ALLOW`s beyond policy/revocation commitments.
10. **No hidden side-channels:** filter/sort/count/derived fields must not disclose unauthorized fields per threat model.
11. **Field change atomicity:** authorized fields must not serve as a vehicle to commit unauthorized fields in the same request.
12. **Audit truthfulness:** logs distinguish field decisions, masking, rejected attempts, and actual side effects.

### 8.1. Do Not Let Fact Changes After Checking Bypass Permissions

Example:

```text
T0: resource.classification=internal -> editor allowed to edit title.
T1: security reviewer upgrades classification=restricted.
T2: editor uses old Permit to write title after policy forbids edits.
```

If business rules require decisions against current state, verify version/conditions at commit time and re-evaluate when stale. Likewise, a subject's role may be revoked after the PDP returns `Permit`; a defined consistency mechanism is needed rather than assuming a resource lock addresses all permission changes.

### 8.2. Encrypted Fields Do Not Replace Authorization

Data encryption protects storage against unauthorized access; however, a service holding the decryption key can still return plaintext to an unauthorized client without a field-level PEP. Key access permissions and decrypt policies can be an additional control layer, **never automatically replacing** business API authorization.

## 9. Pre-Production Field-Level Test Matrix

Tests must verify **responses, DB state, files/exports, and side effects**, not only HTTP status.

| ID | Scenario | Expected |
| --- | --- | --- |
| F01 | Viewer reads `title` of document in same project | Returns only allowed fields |
| F02 | Viewer requests `internalNotes` | Field/value not leaked via query params or GraphQL |
| F03 | Viewer receives document response containing `personalEmail` | Masked/omitted per policy, never raw |
| F04 | Editor updates `title` of draft document | Succeeds if both object and field Permit |
| F05 | Editor sends `title` alongside `ownerId` in PATCH | Rejected or no forbidden fields committed per contract |
| F06 | Editor sends `tenantId`/`classification` in nested object | Rejected, tenant/classification unchanged |
| F07 | User uses `t_red` role to read field of `t_blue` object | No cross-tenant data leaked |
| F08 | Editor p_alpha edits field of p_beta document | Not committed, DB unchanged |
| F09 | New unknown field appears in entity | Neither serialized nor assigned via generic update |
| F10 | Missing `description` vs. `null` in patch | Proper semantics; null still requires write permission |
| F11 | JSON Patch `move/copy/remove` on forbidden field | Rejects both dangerous sources and destinations |
| F12 | GraphQL nested `owner.email`, `auditHistory.actorIp` | Resolvers apply policy; no leak via aliases/fragments |
| F13 | Search filter/sort/count on forbidden field | Blocked or constrained against inference per policy |
| F14 | Export mixes 9 readable reports and 1 unauthorized report | Forbidden items/fields omitted from export |
| F15 | Worker/export uses broad service credential | Still obeys actor, tenant, delegated scope, and masking |
| F16 | Cache contains admin projection, viewer reads again | No field leak from wrong key or stale authority |
| F17 | PDP/attribute provider timeout | No raw data returned / no unauthorized fields committed |
| F18 | Policy Permits yet masking/audit handler fails | No raw data released / no commit if mandatory |
| F19 | Classification/role changes between check and commit | Old Permit unusable against consistency contract |
| F20 | Multi-field PATCH where one field is Denied | Honors all-or-nothing/partial contract, no unauthorized updates |
| F21 | Webhooks and notifications containing sensitive fields | Recipients receive no out-of-scope fields |
| F22 | Role has field read permission but not field write | Cannot write via PUT/PATCH/GraphQL/batch |
| F23 | Admin/support views another tenant's fields | Cannot cross tenant by default; requires dedicated scope/approval |
| F24 | Error/debug/tracing when accessing forbidden field | Field value never enters responses or unauthorized logs |

### 9.1. TypeScript Test Example: Reads Must Not Leak Forbidden Fields

Helpers in the example are **testing pseudocode**, to be replaced with project fixtures and APIs:

```ts
test("viewer does not receive internalNotes via detail API", async () => {
  const { viewer, document, api } =
    await fixtures.documentWithInternalNotes();

  const res = await api.getDocument(viewer, document.id, {
    fields: ["id", "title", "internalNotes"]
  });

  // Strict selection contract example: unauthorized field => 403.
  expect(res.status).toBe(403);
  expect(JSON.stringify(res.body)).not.toContain(document.internalNotes);
});

test("editor patching title alongside ownerId does not change owner", async () => {
  const { editor, document, api, db } =
    await fixtures.editorWithDraftDocument();
  const before = await db.documents.get(document.id);

  const res = await api.patchMetadata(editor, document.id, {
    title: "New title",
    ownerId: editor.id
  });

  expect(res.status).toBe(400); // Strict schema rejects unknown field.
  expect(await db.documents.get(document.id)).toEqual(before);
});

test("forbidden nested field does not appear in GraphQL", async () => {
  const { viewer, document, graphql } =
    await fixtures.documentWithPrivateOwner();
  const res = await graphql.execute(viewer, {
    query: 'query($id: ID!) { document(id: $id) { owner { email } } }',
    variables: { id: document.id }
  });
  expect(JSON.stringify(res.data)).not.toContain(
    document.owner.personalEmail
  );
});
```

Exact API expectations (`403`, `404`, stripping fields, or GraphQL error/null) depend on the **approved contract**. The invariant is no value disclosure, no unauthorized side effects, and never treating an evaluation error as `Permit`.

### 9.2. Testing Masking, Exports, and Permission Changes

```ts
test("restricted export must mask email", async () => {
  const { analyst, report, exports } =
    await fixtures.restrictedReportAndAnalyst();
  const job = await exports.request(analyst, [report.id], {
    columns: ["title", "personalEmail"]
  });
  const file = await exports.waitAndDownload(analyst, job.id);

  expect(file).not.toContain(report.personalEmail);
  expect(file).toContain("title");
  expect(await exports.auditHasMaskingOutcome(job.id)).toBe(true);
});

test("raising classification invalidates prior Permit", async () => {
  const { editor, document, api, db } =
    await fixtures.concurrentClassificationChange();
  const oldRevision = document.authzRevision;
  await db.documents.reclassify(document.id, "restricted");

  const res = await api.patchMetadataWithExpectedRevision(
    editor, document.id, { title: "Attempt" }, oldRevision
  );
  expect([403, 409]).toContain(res.status);
  expect((await db.documents.get(document.id)).title).not.toBe("Attempt");
});
```

In production, tests must verify different tenants/projects, revoked roles, stale caches, nested payloads, workers/notifications, and policy version drift. **Unit snapshot tests** on JSON DTOs are insufficient if export paths and data pipelines still read raw data.

### 9.3. Property-Based and Mutation Testing

To check all field modification paths:

- Generate payloads with unknown fields, deeply nested keys, array indices, `null`, empty strings, Unicode, duplicate keys, JSON Pointer escapes, and dangerous keys; expect parser/PEP rejection per contract.
- For each subject with fixed role/scope, move the resource to another tenant/project and assert no `Permit` without delegation.
- Swap a permitted field for an unpermitted field in selections/patches and confirm no data leak or side effects.
- Add a new field to the sample entity without adding it to the projection registry; confirm it appears in zero responses/exports.
- Attempt changing field classification from restricted to public and verify the separate action/approval.
- Inject faults into PDP, masking handlers, audit stores, exporters, and caches; confirm no raw data returns or unauthorized writes occur.

Use fixed seeds and save minimal failing cases to reproduce in CI. Mutation testing can verify whether dropping `tenantId`, `field === allowed`, or masking handler conditions turns tests red.

## 10. Auditing and Monitoring Field-Level Permissions

Audits must prove **which fields were requested, the decision effect, and whether the action actually occurred** without containing raw sensitive values.

```json
{
  "event_type": "authorization.field_check",
  "occurred_at": "2026-11-28T09:30:00Z",
  "request_id": "req_934",
  "actor_ref": "user:u_42",
  "tenant_ref": "t_red",
  "action": "document.field:write",
  "resource_type": "document",
  "resource_ref": "doc_17",
  "field_paths": ["title", "ownerId"],
  "decision": "Deny",
  "reason_code": "OWNER_TRANSFER_REQUIRES_SEPARATE_ACTION",
  "policy_revision": "v17",
  "enforcement_outcome": "blocked",
  "changed_fields_committed": []
}
```

Fields to monitor:

| Group | Suggestions | Notes |
| --- | --- | --- |
| Identity | Actor, executing principal, tenant/scope | Never log tokens/raw credentials |
| Decision | Action, resource, field path, `Permit/Deny/Indeterminate` | Never log `Permit` on evaluation failure |
| Policy | Revision, reason code, mandatory obligations | Supports rollback/drift investigation |
| Enforcement | Blocked/serialized/masked/updated/failed | Decision differs from execution outcome |
| Provenance | Request/trace/job ID, source service | Links API, worker, export |
| Data minimization | Field names/IDs instead of raw values | Sensitive field names themselves may need hiding in log viewers |

**Alerts to consider:** repeated attempts to update `ownerId`, `tenantId`, or `role` via generic PATCH; repeated requests for ungranted GraphQL nested fields; anomalous exports with PII columns; `Deny` fields still serialized raw downstream; masking handler failures; access patterns on salary/risk filters; and cache serving invalid projections.

Logs must be read-access controlled and protected for integrity/retention. A user denied updating `internalNotes` must not be able to use an audit endpoint to view **before/after values** of that same field.

## 11. Go/No-Go Criteria for “Field-Level Checked”

This production item cannot be marked merely because a `hideSensitiveFields` helper exists in the frontend. Documentation, owners, and execution evidence are required.

### 11.1. Acceptance Table

| Item | Mandatory Evidence | If Missing |
| --- | --- | --- |
| Field inventory | Schema, classification, owner, nested paths, data provenance | **NO-GO** for unclassified sensitive paths |
| Read/write policy | Permission matrix by role/scope, tenant, context, obligations | **NO-GO** if object Permit opens all fields |
| Strict input | Schema rejects unknown/nested/prototype keys, PUT/PATCH tests | **NO-GO** if mass assignment remains |
| Safe output | Server DTO/projection by allowlist, accurate masking | **NO-GO** if raw entity returned |
| Resource isolation | Object + tenant/project check before field check | **NO-GO** if field bypasses object Deny |
| API surface coverage | REST detail/list/search, GraphQL, export, webhook, worker | **NO-GO** if any egress/write path lacks PEP |
| ABAC transitions | Classification/ownership/role/approval have dedicated actions & validation | **NO-GO** if generic PATCH alters security fields |
| Consistency | Revision/locking/recheck/caching per revocation contract | Assess and address risk before release |
| Failure handling | `Indeterminate`, timeout, missing facts, and obligation errors fail closed | **NO-GO** if errors become Permit |
| Tests | Positive/negative, nested, cross-tenant, export, mutation, side effects | **NO-GO** if only happy-path exists |
| Audit | Field/action outcomes, policy revision, no raw secrets logged | **NO-GO** if sensitive paths cannot be traced |
| Ownership | Policy approver, schema/PEP maintainers, release approval | Insufficient acceptance evidence |

**NO-GO** labels are proposed control principles for **sensitive functions**; real release processes must have pre-defined criteria, risk tiers, and exception approval authorities. Never use “someone approved an exception” to legitimize an obvious data-leak path without commensurate mitigations.

### 11.2. Ownership Contract

Assign explicit responsibilities:

- **Data/domain owner:** owns field definitions, classifications, computed fields, and privilege-transferring fields.
- **Security/policy owner:** owns RBAC/ABAC/tenant conditions, masking, and exceptions.
- **API/service owner:** ensures all endpoints/workers/serializers invoke the PEP and obey output/input schemas.
- **Platform/cache owner:** controls decision/projection caching, versioning, and invalidation.
- **QA/release owner:** holds test matrices, CI results, artifact/policy revisions, and go/no-go decisions.
- **Audit/privacy owner:** oversees logs, PII protection, retention, and incident reconciliation.

## 12. Case Study Exercise: Field Leakage in Multi-Tenant SaaS

A document management service has two tenants `t_red` and `t_blue`. User `u_editor` is `project_editor` only in `t_red/p_alpha`. Document `doc_17` belongs to this project:

```json
{
  "id": "doc_17",
  "tenantId": "t_red",
  "projectId": "p_alpha",
  "title": "Plan",
  "ownerId": "u_owner",
  "classification": "restricted",
  "internalNotes": "Reviewers only",
  "personalEmail": "owner@example.test",
  "status": "draft"
}
```

Business policy specifies:

- Editors can read `title` and read `personalEmail` **only in masked form**.
- Only reviewers can read/write `internalNotes`.
- Editors can update `title` of `draft` documents, but cannot transfer `ownerId` or downgrade `classification`.
- The export API must apply the same masking as the detail API; workers do not inherit broader field permissions than the initiating actor.
- Tenant `t_red` cannot access `t_blue` documents by default.

Review uncovers:

```ts
// A: document read endpoint
await authorize(actor, "document:read", doc);
return res.json(doc);

// B: metadata update endpoint
await authorize(actor, "document:update_metadata", doc);
await repository.update(doc.id, request.body);

// C: export worker
const rows = await repository.getMany(job.documentIds);
return csv.stringify(rows);

// D: search
return repository.search({ salaryGreaterThan: request.query.minSalary });
```

### Questions

1. Identify at least four leak or privilege-escalation paths.
2. Design a field-permissions table for `title`, `ownerId`, `classification`, `internalNotes`, and `personalEmail`.
3. Propose **server-side** changes, including output DTOs, input schemas, per-field authorization, and masking/exports.
4. List at least six negative tests proving the product enforces field-level protection.
5. What documents/evidence must be presented before checking off the production checklist?

### Reference Answers

**A:** `res.json(doc)` leaks `internalNotes`, raw `personalEmail`, and unclassified fields; must return an allowed projection with email masked. **B:** mass assignment allows `ownerId` or `classification` changes; needs a strict `title` schema for this action and separate commands for owner/classification. **C:** worker exports raw fields and can fetch cross-tenant documents; must verify each resource/column, apply delegated field authorization, masking, auditing, and authorize downloads. **D:** filtering on a sensitive field creates a side channel if the user lacks permission to use `salary`; requires `field:filter` policies and anti-inference controls.

Minimum negative tests: editor reads `internalNotes` via REST; GraphQL nested/alias; PATCH `title` + `ownerId`; JSON Patch removes `classification`; export contains raw `personalEmail`; accessing fields of another tenant's document; filtering/sorting by restricted fields; reviewer's cached response replayed to editor; PDP timeout; audit/logs contain no raw values. Tests must inspect **responses, files, DB, and audit**, not just HTTP codes.

Acceptance evidence: reviewed field inventory, read/write/filter matrix, strict parsers and output schemas, API/worker/GraphQL mapping, negative CI tests, consistency/cache plans, policy/audit revisions, owner sign-off, and detection/rollback plans.

## 13. End-of-Lesson Checklist

### Classification and Contracts

- [ ] Inventoried protected fields, nested paths, and derived fields.
- [ ] New/unknown fields are not automatically read/written/exported.
- [ ] Owners, trusted sources, tenant/scope, classification, and obligations exist for sensitive fields.
- [ ] Read/write/filter/sort/aggregate and privileged state transitions are separated.

### Server-Side Enforcement

- [ ] Object-level Deny blocks before field evaluation.
- [ ] Outputs go through DTO/projection allowlists, never serializing raw entities.
- [ ] PATCH/PUT/GraphQL mutation inputs use strict schemas rejecting unknown or dangerous nested keys.
- [ ] Old/new values, owner transfer, declassification, and ACL/role changes are checked under dedicated actions.
- [ ] All routes, searches, exports, notifications, webhooks, caches, and background jobs enforce field policies.
- [ ] Masking/MFA/audit/approval obligations are executed, not merely emitted by the PDP.
- [ ] Never fall back to Permit when attributes are missing, PDP fails, or schemas are invalid.

### Testing and Operations

- [ ] Positive/negative tests cover tenant, project, object, field, nested paths, and commands.
- [ ] Tested mass assignment, GraphQL overfetching, JSON Patch, export columns, and filter side channels.
- [ ] Tests verify response/file contents, DB, caches, and audits, including failure/race cases.
- [ ] Policy revisions, owner reviews, monitoring, and per-action traceability exist.
- [ ] Go/no-go decision rests on concrete evidence, not verbal assurances.

## 14. Key Takeaways

**“Field-level checked”** does not mean merely hiding a few columns in the UI. To be production-ready, a system must **know every sensitive field**, separate **per-field read and write permissions**, verify subject–action–resource–tenant/context, and enforce at **every server-side data ingress/egress path**. Object read access does not grant reading all fields; metadata edit access does not grant changing owner/tenant/classification. Completion evidence includes **field inventory, policy matrix, strict DTO/input schemas, negative tests for API/GraphQL/export/worker, masking, auditing, and a go/no-go process**. When a field's protection level is unclear or evaluation results are untrustworthy, the safe choice is **neither disclosing nor modifying that field** until explicitly permitted.
