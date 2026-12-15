# Sensitive field — Protecting sensitive data fields with field-level authorization

## Learning objectives

After this lesson, learners will be able to:

1. Identify a **sensitive field** in a resource and determine the risks if sensitive data is read, modified, inferred, downloaded, or logged without authorization.
2. Distinguish **object-level authorization**, **function-level authorization**, and **field-level authorization**; explain why being allowed to read an object **does not mean being allowed to read every field** of that object.
3. Design permissions for **reading**, **partial viewing/masking**, **editing**, and **controlled disclosure** per field group based on subject, action, resource, context, role, tenant, and ownership relationship.
4. Enforce field permissions on the **server** using projection/DTO allowlists, input validation, conditional queries, transactions, and obligations; never rely on UI hiding or data encryption alone.
5. Test for **excessive data exposure**, **mass assignment**, cross-tenant access, data leakage via list/search/export/GraphQL/logs/caches, PDP/PIP failures, and TOCTOU following the **deny by default** principle.

## 1. What is a sensitive field?

A **sensitive field** is a data field whose reading, modification, disclosure, or value inference requires tighter control than ordinary fields due to impacts on privacy, finances, safety, trade secrets, business integrity, or legal obligations.

Example in a multi-tenant *vendor* management application:

| Field | Example value | Risk |
| --- | --- | --- |
| `displayName` | "Sao Bac Company" | Usually low-sensitivity business info within the tenant |
| `contactEmail` | `contact@example.test` | Contact information; may be personal data |
| `taxId` | Identifying tax number | Can be sensitive depending on subject and context |
| `bankAccount` | Full payout account number | Disclosure or modification can cause financial risk |
| `bankAccountLast4` | Last four characters of account | Truncated data, can still be a sensitive signal |
| `riskNote` | Internal due-diligence notes | Business secret, harmful if disclosed |
| `tenantId` | `T-A` | Security boundary field, must not be edited arbitrarily |
| `ownerId` | `user-minh` | Access-controlling field, highly sensitive for **integrity** |
| `status` | `draft` / `active` | Controls approval flows; should not be edited via general PATCH |

**Sensitivity is not only about secrecy on reads.** `tenantId` or `ownerId` may not be secret in every case, yet **letting clients modify** them can move a resource to another tenant or hijack ownership. Thus, both **confidentiality** (reads) and **integrity** (writes) must be protected.

### Where does field-level authorization sit?

In the authorization model of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, decisions rely on:

~~~text
subject  = who is requesting? (authenticated, which role/membership?)
action   = what are they doing? (read, reveal, update, export...)
resource = which object? (vendor V-101, tenant T-A, owner Minh?)
context  = under what circumstances? (purpose of use, step-up, approval case...)
field    = which property of the resource? (bankAccount, contactEmail...)

Permit to read vendor V-101 does not automatically become Permit to read bankAccount.
~~~

For example, Minh is an `editor` in `T-A` and is allowed to read vendor `V-101`. Minh may receive `displayName`, yet may **not be allowed to see `bankAccount` or `riskNote`**, even on the same object, in the same tenant, and within the same login session.

## 2. Distinguishing authorization layers

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is the caller? | Session verifies actor is Minh |
| **Function-level** | Is calling `vendor.read` or `vendor.update` allowed? | Role `viewer`/`editor` has vendor read permission |
| **Object-level** | Is accessing `V-101` allowed? | Active membership in the vendor's real tenant |
| **Field-level** | Is reading/editing `bankAccount` of `V-101` allowed? | Only finance in a stepped-up session with sufficient purpose |
| **Context/ABAC** | Restrictions by state/purpose/device/time? | Account revealed only for payout processing |
| **Enforcement** | Which fields does the server actually send/write? | JSON omits Denied fields; PATCH rejects unauthorized fields |

**Being allowed to read an object does not mean being allowed to read all fields.** Moreover, holding `vendor.update` permission does not mean being allowed to change `ownerId`, `tenantId`, `bankAccount`, or `status`.

**Role is not the final determinant:** a finance officer in tenant `T-A` has no permission to view payout accounts of vendors in `T-B`. An auditor allowed to read `riskNote` might only read it when assigned a valid audit case.

### Three risks to separate

- **Excessive data exposure:** API returns sensitive fields even though the UI does not use them or the user is not permitted to view them.
- **Mass assignment / over-posting:** API automatically writes keys from the request body into object properties the user is not allowed to edit.
- **Broken object/function-level authorization:** user reads or alters an unauthorized object/action, thereby reaching sensitive fields.

Flaws can overlap; fixing one does not automatically fix the others.

## 3. Classifying fields before setting policy

No single classification table fits every system. Use an owned and approved taxonomy, for example:

| Illustrative level | Characteristics | Typical controls |
| --- | --- | --- |
| **Internal/basic** | Info needed for routine tenant operations | Read by role + tenant + object scope |
| **Confidential** | Contact info or personal/restricted business data | Field-level permission, masking, purpose limitation |
| **Restricted** | Full account numbers, confidential assessment notes, high-impact info | Specialized permission, step-up, approval/justification, audit |
| **Integrity-critical** | Owner, tenant, role, approval status | Dedicated API/command, conditional update, privilege checks |

A field can be both **restricted for reads** and **integrity-critical for writes**. For instance, `bankAccount` must be protected against both unauthorized disclosure and unauthorized modification of the beneficiary account number.

### Illustrative field catalog

| Field | Readable by which role? | Writable by which role? | Key conditions |
| --- | --- | --- | --- |
| `displayName` | Active member with vendor read permission | Editor who is owner while draft | Correct tenant, object scope |
| `contactEmail` | Authorized owner; finance per workflow | Editor who is owner while draft | Do not log email unnecessarily |
| `taxId` | Finance for verified due diligence | Separate `vendor.taxId.update` function | Purpose/document version per policy |
| `bankAccountLast4` | Finance for payout verification | Server-generated from safe metadata | Do not treat last four characters as completely harmless |
| `bankAccount` full | Separate `vendor.bankAccount.reveal` function | Separate `vendor.bankAccount.replace` | Step-up, valid case, audit, replay protection |
| `riskNote` | Auditor with assigned case | Separate `vendor.riskNote.write` function | Not open by default to owner/editor |
| `ownerId` | Displayable per policy | `vendor.transferOwnership` | Never editable via `vendor.update` |
| `tenantId` | Internal scope required for enforcement | Authorized migration workflow | Immutable in regular PATCH |

**This is a hypothetical policy for learning**, not a mandatory model for every company. Classification can depend on jurisdiction, sector, subject type, and data usage behavior.

## 4. Per-field permissions: read, reveal, mask, and update

A field must be controlled by **specific action**, not a single `canAccessSensitiveData` flag for every operation.

~~~text
vendor.read                   -> read record with permitted default fields
vendor.contactEmail.read      -> read email if policy requires separate permission
vendor.taxId.read             -> read tax ID under permitted purpose
vendor.bankAccount.viewLast4  -> view server-generated partial value
vendor.bankAccount.reveal     -> reveal full value under stricter conditions
vendor.bankAccount.replace    -> replace account, separate business command
vendor.riskNote.read          -> view audit notes
vendor.riskNote.write         -> edit notes with authorization
vendor.transferOwnership      -> change owner, not a regular field update
~~~

It is not necessary to create a separate permission for **every single field**: fields sharing a protection level can be grouped into a field set under one permission. However, fields with distinct consequences (such as account numbers or roles) should have **separated actions** for clear review and auditing.

### Masking is not the same as full read permission

Suppose a user is only allowed to see:

~~~json
{
  "id": "V-101",
  "displayName": "Sao Bac Company",
  "bankAccountLast4": "1234"
}
~~~

Never infer that this user also holds `vendor.bankAccount.reveal`. Partial display is an **independent projection/obligation**: the server returns only the disclosable data, rather than returning the full number and letting the browser mask it with `*` characters.

In particular, slicing the last four characters or masking manually does not automatically anonymize data. Truncated data can still allow record linkage or identity inference when combined with other sources. Masking strength must match the threat model and applicable regulations.

### Read and write may require differently authorized individuals

A finance reviewer may need to **partially view** an account number to reconcile, yet must not **change the account**. A payment operations team might submit a replacement request while an independent reviewer must confirm it. This requires **separation of duties (SoD)** and should not be collapsed into an overly broad `bankAccount.manage` permission.

## 5. Policy by subject – action – resource – field – context

Suppose:

- Minh is an active editor in tenant `T-A` and owner of vendor `V-101`;
- Lan is active finance in `T-A`;
- Hoa is an active auditor in `T-A` with a valid audit case;
- Another Hoa is an editor in `T-B` with no membership in `T-A`.

Illustrative policy:

~~~text
PERMIT vendor.read.field(displayName)
  IF authenticated(subject)
  AND activeMembership(subject, vendor.tenantId)
  AND roleGrants(subject, vendor.tenantId, vendor.read)

PERMIT vendor.read.field(contactEmail)
  IF vendor.read conditions above
  AND (vendor.ownerId == subject.id OR financeRole(subject, vendor.tenantId))

PERMIT vendor.read.field(taxId)
  IF vendor.read conditions above
  AND financeRole(subject, vendor.tenantId)
  AND verifiedPurpose(context, "vendor-compliance")
  AND validReviewCase(context, vendor)

PERMIT vendor.read.field(riskNote)
  IF vendor.read conditions above
  AND auditorRole(subject, vendor.tenantId)
  AND validAssignedAuditCase(subject, vendor, context)

PERMIT vendor.bankAccount.reveal
  IF active finance role in right tenant
  AND verifiedPurpose(context, "payout-verify")
  AND validReviewCase(context, vendor)
  AND freshStepUp(subject, context)
  AND mandatory obligations are fulfilled

OTHERWISE: do not disclose field.
~~~

Constraints for **authentication, active membership, and tenant isolation** must apply to **every** Permit branch. Never write an OR expression that lets `auditorRole` bypass tenant checks or lets a user obtain `taxId` of another vendor solely due to having the finance role.

### Context from trusted sources

| Attribute | Source to use | Untrusted |
| --- | --- | --- |
| `subject.id` | Verified session/token | `userId` in request body |
| `membership.role/status` | Tenant membership store | Client-sent `role=finance` |
| `vendor.tenantId/ownerId` | Database/resource repository | Browser-declared `tenantId`, `ownerId` |
| `context.verifiedPurpose` | Server-verified business workflow per contract | Unverified `X-Purpose: payout-verify` header |
| `context.validReviewCase` | Case/workflow service verifying actor, object, tenant, validity | Arbitrary client-sent `caseId` string |
| `context.stepUpVerified` | Authentication service confirming unexpired challenge | "Verified" checkbox on UI |
| `fieldClassification` | Reviewed metadata/schema/catalog version | Caller-declared classification |

**Self-declared reason/purpose is insufficient:** a user can type "audit" into a form. If policy requires an approved case, the system must look up the real case, matching actor, matching resource/tenant, and active validity.

## 6. Obligations and handling Deny

The PDP may return:

- **Permit** with the allowed field set and obligations such as `mask`, `audit`, `require-step-up`.
- **Deny** for a field.
- **NotApplicable** when no policy covers the field/action.
- **Indeterminate** when data is missing or an evaluation error occurs.

**The PEP may return a field only if it receives a trusted final Permit for that field and satisfies its obligations.** If policy requires masking, never drop masking just because the client knows the field name. If policy requires auditing before reveal, audit write failure must be handled in a non-disclosing manner.

### Two types of failure to distinguish

| Scenario | Recommended behavior | Rationale |
| --- | --- | --- |
| User lacks permission to view `riskNote` | Omit field in allowed view or deny dedicated reveal | Policy-based Deny |
| PIP cannot verify role/case | Do not return `riskNote`/`bankAccount` | No trustworthy Permit basis |
| PDP unavailable when entire response depends on policy | Block response or use a **predefined** degraded mode | Do not guess allowed fields |
| Client requests reveal after step-up fails | Do not return value; may guide challenge | Step-up unsatisfied |
| Mask/audit obligation unfulfilled | Do not disclose data requiring the obligation | Permit conditions incomplete for enforcement |
| Resource transferred tenant or permission revoked | Re-evaluate or block per freshness policy | Never reuse stale decisions |

For composite record endpoints, **partial projection** may be designed: still return `displayName` if that field has its own Permit, while omitting `taxId`/`riskNote` when Denied. However, if **fundamental membership/tenant cannot be verified**, never use partial projection as a shortcut for unauthenticated callers or out-of-scope resources.

### "Omitting" a field vs. "sending null" are not identical

Two payloads:

~~~json
{ "displayName": "Sao Bac Company" }
~~~

and:

~~~json
{ "displayName": "Sao Bac Company", "riskNote": null }
~~~

can carry different semantics. Returning `null` can reveal that a sensitive field exists with no value, or cause the client to confuse "no data" with "not permitted to view." For Denied data, a common design is **excluding the key from the response**; if the API requires a fixed schema, define an explicit representation convention that does not leak unauthorized details and test for inference.

## 7. Server-side sensitive field read flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Resource DB
    participant I as Membership / Case PIP
    participant D as PDP
    C->>E: GET /vendors/V-101
    E->>E: Authenticate actor + map action
    E->>R: Resolve V-101 with real tenant
    R-->>E: Resource metadata, field classification
    E->>I: Load trusted role + purpose/case
    I-->>E: Verified membership/context
    E->>D: Permission to view object and each field
    D-->>E: Final decisions + obligations
    alt Allowed to read some fields
        E->>E: Build allowlist DTO, mask/audit
        E-->>C: Only Permitted fields
    else No Permit for object
        E-->>C: Appropriate 403/404/503, no disclosure
    end
~~~

The key point is that **the PEP builds the response from the permitted field set**, rather than serializing the entire object and hoping the UI hides sensitive fields.

### Safe design: DTO/projection allowlist

~~~ts
// UNSAFE: returns all properties from internal entity.
function unsafeVendorResponse(entity: any) {
  return { ...entity };
}

// ALSO INSUFFICIENT: hidden in browser, data still visible in Network tab.
const vendor = await api.getVendor(id);
if (!canViewAccount) hideAccountInUi(vendor.bankAccount);
~~~

Responses should be built against an **intentional external schema**. When the database adds a new field like `paymentToken`, that field **does not automatically appear** in API responses.

## 8. TypeScript: field-level read policy and projection

This example uses verified vendor, role, tenant, and context models. The types and functions are learning patterns, not an off-the-shelf production library.

~~~ts
type Role = "viewer" | "editor" | "finance" | "auditor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  status: "active" | "suspended";
};

type Vendor = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "active" | "archived";
  displayName: string;
  contactEmail: string | null;
  taxId: string | null;
  bankAccountCiphertext: string | null;
  bankAccountLast4: string | null;
  riskNote: string | null;
  version: number;
};

type ReadableField =
  | "displayName"
  | "contactEmail"
  | "taxId"
  | "bankAccountLast4"
  | "riskNote";

type VerifiedContext = {
  purpose: "general" | "vendor-compliance" | "payout-review" | "audit";
  validReviewCase: boolean;
  validAssignedAuditCase: boolean;
  stepUpVerified: boolean;
};

type ReadInput = {
  actor: Actor;
  membership: Membership | null;
  vendor: Vendor;
  context: VerifiedContext;
};

function activeInResourceTenant(input: ReadInput): boolean {
  const { actor, membership, vendor } = input;
  return actor.authenticated &&
    membership !== null &&
    membership.userId === actor.id &&
    membership.tenantId === vendor.tenantId &&
    membership.status === "active";
}

function canReadField(input: ReadInput, field: ReadableField): boolean {
  if (!activeInResourceTenant(input)) return false;
  const { actor, membership, vendor, context } = input;
  // TypeScript knows membership is non-null after the guard,
  // though projects may use an explicit local guard.
  const role = membership!.role;

  switch (field) {
    case "displayName":
      return true; // Example policy: active members can read.
    case "contactEmail":
      return vendor.ownerId === actor.id || role === "finance";
    case "taxId":
      return role === "finance" &&
        context.purpose === "vendor-compliance" &&
        context.validReviewCase;
    case "bankAccountLast4":
      return role === "finance" &&
        context.purpose === "payout-review" &&
        context.validReviewCase;
    case "riskNote":
      return role === "auditor" &&
        context.purpose === "audit" &&
        context.validAssignedAuditCase;
  }
}

type VendorView = {
  id: string;
  displayName?: string;
  contactEmail?: string | null;
  taxId?: string | null;
  bankAccountLast4?: string | null;
  riskNote?: string | null;
};

function toAuthorizedVendorView(input: ReadInput): VendorView | null {
  if (!activeInResourceTenant(input)) return null;

  const { vendor } = input;
  const view: VendorView = { id: vendor.id };
  if (canReadField(input, "displayName")) {
    view.displayName = vendor.displayName;
  }
  if (canReadField(input, "contactEmail")) {
    view.contactEmail = vendor.contactEmail;
  }
  if (canReadField(input, "taxId")) {
    view.taxId = vendor.taxId;
  }
  if (canReadField(input, "bankAccountLast4")) {
    view.bankAccountLast4 = vendor.bankAccountLast4;
  }
  if (canReadField(input, "riskNote")) {
    view.riskNote = vendor.riskNote;
  }
  // Never include bankAccountCiphertext in default JSON.
  return view;
}
~~~

### Why is this code safer than object spreading?

1. Every field placed into the payload is explicitly listed.
2. Unpermitted fields **do not appear** as keys.
3. `bankAccountCiphertext` has no path into the default response.
4. When the data model adds new fields, the DTO **does not automatically expand**.
5. Each branch can be backed by an independent policy test.

**Important limitation:** the code assumes actor, membership, vendor, and context have been **authenticated, loaded with the right tenant, and runtime-validated**. TypeScript types are not a security boundary for untrusted JSON. Returning `id` is also valid only because the function checked tenant/membership; if object-level policy is stricter, check object permission first and return ID only when Permitted.

Furthermore, the `finance` role does not automatically get all data: `taxId` and `bankAccountLast4` also require matching **purpose/case**. The `validReviewCase` condition must be confirmed by the PIP for the exact vendor/actor/tenant and validity period—never taken from a client-sent flag.

### Sample outputs for the same vendor

Suppose `V-101` belongs to `T-A`, owned by Minh, with all fields populated. From the same record source:

~~~json
{
  "id": "V-101",
  "displayName": "Sao Bac Company",
  "contactEmail": "contact@example.test"
}
~~~

This could be the view for Minh as owner, **without** permission to read `taxId`, `bankAccountLast4`, or `riskNote`.

~~~json
{
  "id": "V-101",
  "displayName": "Sao Bac Company",
  "contactEmail": "contact@example.test",
  "taxId": "TAX-DEMO-42"
}
~~~

This could be the view for finance with a valid due-diligence case and `vendor-compliance` purpose. **Do not assume** finance also sees `riskNote`; that is governed by a different policy.

## 9. Full reveal: a dedicated action for highly sensitive data

Occasionally, work requires viewing **the full payout account number**. Do not add this field to the general `GET /vendors/:id` endpoint and hide it with CSS; instead, provide a **separate command/reveal endpoint** with strict conditions.

~~~text
POST /vendors/V-101/bank-account/reveal
action = vendor.bankAccount.reveal

Requirements:
  actor is authenticated;
  active finance role in the vendor's tenant;
  valid payout review case bound to the exact vendor/actor/tenant;
  server-verified purpose is payout-verify;
  step-up is unexpired;
  audit/approval policy is satisfied;
  response must not be publicly cached.
~~~

### Recommended workflow

~~~mermaid
flowchart TD
    A["Request reveal bankAccount"] --> B["Authenticate actor and session"]
    B --> C["Resolve vendor + real tenant"]
    C --> D["PIP: finance role, case, purpose, step-up"]
    D --> E{"PDP final Permit?"}
    E -->|No| F["Do not decrypt/disclose; audit"]
    E -->|Yes| G["Execute mandatory obligations"]
    G --> H{"Obligations met?"}
    H -->|No| F
    H -->|Yes| I["Controlled decryption, minimal response"]
    I --> J["No-store, audit execution, zeroize where feasible"]
~~~

**Decryption should occur only after disclosure permission is verified.** Step-up proof must match the session/actor and remain valid; Key Management Services (KMS) should restrict key usage to authorized workloads with auditing. These controls complement rather than replace field-level policy.

### TypeScript skeleton for reveal

~~~ts
async function revealBankAccount(request: Request, vendorId: string) {
  // Hypothetical example: auth/db/pip/pdp/audit/crypto/response
  // are real system components, not a default SDK.
  const actor = await requireAuthenticatedActor(request);
  const vendor = await db.findVendorById(vendorId);
  if (!vendor) return notFound();

  const membership = await db.findMembership(actor.id, vendor.tenantId);
  const verifiedContext = await pip.loadVerifiedRevealContext({
    actorId: actor.id,
    tenantId: vendor.tenantId,
    vendorId: vendor.id,
    sessionId: actor.sessionId
  });

  const decision = await pdp.evaluate({
    subjectId: actor.id,
    action: "vendor.bankAccount.reveal",
    resourceId: vendor.id,
    tenantId: vendor.tenantId,
    membership,
    context: verifiedContext
  });

  if (!isTrustedFinalPermit(decision, {
    subjectId: actor.id,
    action: "vendor.bankAccount.reveal",
    resourceId: vendor.id,
    tenantId: vendor.tenantId
  })) {
    return forbiddenOrUnavailable(decision);
  }

  // Example: audit is a mandatory obligation before disclosure.
  await auditMandatoryReveal({
    actorId: actor.id,
    vendorId: vendor.id,
    tenantId: vendor.tenantId,
    policyId: decision.policyId
  });

  // Only an authorized adapter may decrypt the value.
  const account = await cryptoService.decryptVendorAccount(vendor.id);
  return sensitiveJson(
    { bankAccount: account },
    { cacheControl: "no-store" }
  );
}
~~~

**This pattern is a flow diagram, not standalone production code.** Exceptions from PIP/PDP/audit/crypto must be handled toward **no disclosure without Permit**; verify decision source and scope, freshness, obligations, and encrypted data. Define transaction boundaries and audit timing: logging "reveal requested" does not prove the response reached the client; on ambiguous transport failures, log enough for reconciliation without logging the secret value.

### HTTP caching, CDNs, and browsers

Returning `Cache-Control: no-store` helps curb caching by compliant components, yet **does not stop a Permitted user from taking screenshots or copying data**. For sensitive data, also audit CDNs, reverse proxies, APM logging, instrumentation, browser history, and error payloads. TLS encryption protects data in transit; **it does not decide who may view it**.

## 10. Field-level write: blocking mass assignment

Unauthorized reading is one risk, but **unauthorized field writing** can also break application logic.

Suppose an API lets an editor update a vendor's name:

~~~json
{
  "displayName": "New Name",
  "ownerId": "user-attacker",
  "tenantId": "T-B",
  "bankAccount": "ACCOUNT-ATTACKER",
  "status": "active"
}
~~~

If the handler calls `db.update({ data: request.body })`, the user can alter owner, tenant, payout information, or status despite only having permission to edit `displayName`. This is **mass assignment / over-posting**.

### Allowlist-based validation

~~~ts
type VendorContentPatch = {
  displayName?: string;
  contactEmail?: string | null;
};

const ALLOWED_PATCH_KEYS = new Set([
  "displayName",
  "contactEmail"
]);

function validateVendorContentPatch(body: unknown): VendorContentPatch {
  if (typeof body !== "object" || body === null ||
      Array.isArray(body)) {
    throw new Error("INVALID_PATCH");
  }

  const data = body as Record<string, unknown>;
  const keys = Object.keys(data);
  if (keys.length === 0) throw new Error("EMPTY_PATCH");
  if (keys.some(key => !ALLOWED_PATCH_KEYS.has(key))) {
    // Reject disallowed fields; never write silently.
    throw new Error("UNSUPPORTED_FIELD");
  }

  const patch: VendorContentPatch = {};

  if (Object.prototype.hasOwnProperty.call(data, "displayName")) {
    if (typeof data.displayName !== "string" ||
        data.displayName.trim().length === 0 ||
        data.displayName.length > 200) {
      throw new Error("INVALID_DISPLAY_NAME");
    }
    patch.displayName = data.displayName.trim();
  }

  if (Object.prototype.hasOwnProperty.call(data, "contactEmail")) {
    const email = data.contactEmail;
    if (email !== null &&
        (typeof email !== "string" || email.length > 320)) {
      throw new Error("INVALID_CONTACT_EMAIL");
    }
    // Production needs email validation matching business requirements.
    patch.contactEmail = email as string | null;
  }

  return patch;
}
~~~

**Field allowlisting** and **permission to perform the action** are two distinct controls. The validation snippet blocks editing `ownerId` or `bankAccount` via the general patch endpoint, but has not yet verified the actor is an editor or owner. The handler must do both.

### A controlled PATCH handler

~~~ts
async function patchVendor(request: Request, vendorId: string) {
  const actor = await requireAuthenticatedActor(request);
  const vendor = await db.findVendorById(vendorId);
  if (!vendor) return notFound();

  const membership = await db.findMembership(
    actor.id,
    vendor.tenantId // Taken from real resource.
  );

  const canEdit = membership !== null &&
    membership.userId === actor.id &&
    membership.tenantId === vendor.tenantId &&
    membership.status === "active" &&
    membership.role === "editor" &&
    vendor.ownerId === actor.id &&
    vendor.status === "draft";

  if (!canEdit) return forbidden();

  const patch = validateVendorContentPatch(await request.json());
  const updated = await db.updateVendorContentIfAuthorized({
    id: vendor.id,
    verifiedTenantId: vendor.tenantId,
    actorId: actor.id,
    expectedVersion: vendor.version,
    patch
  });
  if (!updated) return conflictOrNotFound();

  // Do not return raw updated entity: read DTO still enforces field-level checks.
  return ok(await buildAuthorizedVendorView(actor, updated));
}
~~~

Here `requireAuthenticatedActor`, `db`, `buildAuthorizedVendorView`, and responses are illustrative interfaces requiring dedicated implementations. Production code must handle PIP/database failures and mandatory audits by failing closed. Type validation and per-field write permissions remain necessary if another role is later permitted to edit `contactEmail` without editing `displayName`.

### PATCH with `undefined`, `null`, and absent keys

Define clear semantics:

- **Absent key:** preserve old value.
- **`contactEmail: null`:** clear email if policy and validation allow.
- **`displayName: null`:** reject if name must be a non-empty string.
- **Forbidden field:** reject or strip per clear contract; never write that field.

Never coerce all `undefined`/`null` values into defaults and cause unintended side effects.

## 11. SQL: projection on read and conditions on write

### Do not use SELECT * for sensitive responses

~~~sql
-- RISKY if entire row is serialized directly into response:
SELECT * FROM vendors WHERE id = :vendor_id;
~~~

A query selecting only necessary metadata is safer:

~~~sql
SELECT v.id, v.tenant_id, v.owner_id, v.status,
       v.display_name, v.version
FROM vendors AS v
JOIN tenant_memberships AS m
  ON m.tenant_id = v.tenant_id
 AND m.user_id = :authenticated_subject_id
 AND m.status = 'active'
WHERE v.id = :vendor_id
  AND v.tenant_id = :verified_tenant_id;
~~~

**A scoped query alone is insufficient to grant field permissions:** it only restricts rows and retrieves baseline fields. For `contactEmail`, `taxId`, or `riskNote`, the PEP/PDP must check the corresponding field permissions before fetching/serializing values. If the API uses a multi-field query for evaluation, never send or raw-log unpermitted fields.

### Conditional UPDATE against TOCTOU

~~~sql
UPDATE vendors AS v
SET display_name = :validated_display_name,
    version = version + 1
WHERE v.id = :vendor_id
  AND v.tenant_id = :verified_tenant_id
  AND v.owner_id = :authenticated_actor_id
  AND v.status = 'draft'
  AND v.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = v.tenant_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING v.id, v.version;
~~~

This illustrative statement modifies only **`display_name`**. To edit `contact_email`, add that column per allowlist and policy—never `owner_id`/`tenant_id`/`bank_account`. If the UPDATE returns **0 rows**, never report a successful edit.

**Race condition:** owner, status, membership, or field policy can change after evaluation and before commit. SQL with version and conditions helps reduce TOCTOU; for concurrent membership revocation, determine appropriate isolation/locking or consistency mechanisms. A prior Permit decision is not a permanent license to write.

### DB-level protection is complementary defense

You can combine:

- **Row-Level Security (RLS):** restrict rows by tenant/subject.
- **Column privileges / views:** grant a DB role SELECT only on required columns.
- **Stored procedures or command APIs:** perform sensitive actions through controlled pathways.
- **Column-level encryption:** reduce exposure if backups/storage are read without authorization.
- **Database auditing:** support tracing queries/modifications on sensitive fields.

These mechanisms do not inherently understand all application-level **business roles, purposes, cases, step-up**, and obligations. In particular, a service account having SELECT privilege on a DB column **does not mean every user calling the service is allowed to view that column**.

## 12. How encryption, hashing, tokenization, and masking differ from field authorization

| Mechanism | What does it protect? | What does it not replace? |
| --- | --- | --- |
| **Encryption at rest** | Reduces risk if files/backups/storage leak | API may still decrypt and return to an unauthorized person |
| **Encryption in transit (TLS)** | Protects transmission channel when properly configured | Does not check role/owner/field |
| **One-way hashing** | Suits values needing only comparison checks | Unusable if business must recover full account number |
| **Tokenization** | Replaces real value with token, limiting raw storage locations | Detokenization service still requires authorization |
| **Masking/redaction** | Limits portion of data the recipient sees | No protection if server already sent full value to client |
| **Field-level authorization** | Decides who may read/edit which field and when | Does not encrypt data at rest or in transit |
| **Data minimization** | Reduces volume of data collected/returned | Remaining data still requires authorization checks |

Thus, **"data is encrypted" is never a reason to skip field-level checks**. If the endpoint decrypts and serializes the value, an unauthorized user can still see plaintext.

### Key management and separation of duties

For highly sensitive fields, KMS/decrypt permissions should be restricted per workload and operation. Two-layer model:

1. PEP/PDP confirms **business authorization** for actor, action, field, resource, and context.
2. Only the authorized workload holds **technical decryption** privilege within the minimal scope needed to complete the action.

If an attacker abuses an overly broad service account, KMS/DB layers and audits reduce blast radius, yet cannot rescue an API that intentionally returns values to unauthorized callers.

## 13. Leaking fields via non-obvious paths

### 13.1. List, search, autocomplete, and count

A `GET /vendors` endpoint might omit `taxId` directly yet support filtering `?taxId=...` or sorting by `riskNote`. Response behavior can let an attacker **infer sensitive data**.

| Surface | How leakage can happen | Control |
| --- | --- | --- |
| Filter | Searching vendor by account number, inferring account exists | Allow filtering only on permitted fields or dedicated lookup channels |
| Sort | Result ordering reveals value/rank of sensitive field | Restrict sort keys per policy |
| Count/aggregate | Counting records matching a sensitive condition | Scope results and restrict aggregates |
| Error | Exception contains field value or SQL params | Redact errors and log per policy |
| Pagination | Pre-filter counts expose out-of-scope record counts | Filter by permissions before counting/paging |
| Preview/search snippet | Snippet contains `riskNote` or `taxId` | Apply field-level policy to snippets |

A filter should appear in a user query only when **the user is authorized to use that field's information for the intended purpose**. Never assume "not returning the field means it cannot leak."

### 13.2. GraphQL and nested resolvers

~~~graphql
query {
  vendor(id: "V-101") {
    id
    displayName
    bankAccount
    audit {
      riskNote
    }
  }
}
~~~

If the schema exposes `bankAccount` or `riskNote`, every **field resolver** must enforce permissions, not just check `vendor` at the root. GraphQL introspection or field names are not necessarily secret; the danger is resolvers returning values assuming the parent was Permitted.

One design option is **excluding ultra-sensitive reveal fields from the general query schema**, substituting dedicated mutations/commands with step-up, auditing, and policy. When using GraphQL directives like `@auth`, ensure middleware applies to nested resolvers, fragments, aliases, and batching—not just one code path.

### 13.3. JSON serialization, ORM, GraphQL DataLoader

- Never return raw ORM entities or call `JSON.stringify(dbRecord)` on objects containing secrets.
- Never use `...record` and strip a few fields via a blacklist that easily misses new fields.
- Scope DataLoader or object response caches by **tenant/subject/field scope/policy version** when data depends on permissions; avoid caching full-field objects and reusing them for viewers.
- Inspect automatic serializers that may attach nested properties or unwanted metadata.

### 13.4. Exports, CSV/PDF, and background jobs

Report files are **a data export path**. A user permitted to read a vendor list is not necessarily permitted to export `taxId`, `bankAccount`, or `riskNote`.

For export jobs:

1. API checks `vendor.export` function and object scope.
2. Export manifest holds **permitted column list**, actor/effective subject, tenant, purpose, policy version, and expiration.
3. Worker does not use broad technical privileges to add extra columns; if re-evaluating permissions at runtime, clarify policy.
4. Files sit in buckets/stores with ACLs, TTLs, and short-lived signed URLs; download endpoints also check permissions.
5. CSV headers/metadata, filenames, previews, logs, and temporary copies **must not contain unauthorized secrets**.

CSV formula injection is a separate risk when exporting user-supplied data; escape appropriately, yet **CSV escaping does not replace column authorization**.

### 13.5. Audit, telemetry, crash reports, and logs

Logging full request/response bodies can leak data even when standard API responses are masked. Use **structured auditing**:

~~~json
{
  "event": "authorization.field_read",
  "requestId": "req-501",
  "actorId": "user-lan",
  "action": "vendor.bankAccount.reveal",
  "resourceId": "V-101",
  "tenantId": "T-A",
  "fieldId": "bankAccount",
  "decision": "Deny",
  "reasonCode": "STEP_UP_REQUIRED",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Store **field names and decisions**, not **bankAccount values**. For delegation/impersonation, log real actor and effective subject separately. Internal reasons like missing role/case do not necessarily need to be sent to the client, as they can reveal resource existence or classification.

## 14. Changing field read permissions over time

Field-level permissions can change when:

- a user switches roles or membership is suspended;
- a vendor changes owner/tenant via a valid workflow;
- an audit case closes and the purpose is no longer valid;
- a step-up session expires;
- a field/resource classification is upgraded;
- a new policy version restricts reveal capabilities;
- an export job is running or a signed URL has been issued.

**Permit caches must be properly scoped**: actor, action, resource, tenant, field, relevant context, and policy version. Never use a cached Permit for `displayName` to read `bankAccount`. For sensitive disclosure actions, consider requiring fresh decisions and avoiding plaintext caching at the response layer.

### Schema changes must be treated as security changes

When a developer adds a `bankRoutingNumber` field to an entity, they must:

1. Classify it and identify the data owner.
2. Decide whether the field belongs in any API.
3. Assign read/write/mask/obligation policies.
4. Add positive and negative tests.
5. Check migrations, caches, exports, DataLoaders, and logging.
6. Deploy only when **there is no default exposure** via automatic serializers.

A reviewed field catalog prevents adding new fields from widening permissions for everyone holding `vendor.read`.

## 15. Field-level authorization test matrix

### Sample data

- `V-101` belongs to `T-A`, owner Minh, status `draft`; has fields `displayName`, `contactEmail`, `taxId`, `bankAccountLast4`, `riskNote`, and encrypted bank account value.
- Minh: active editor in `T-A`, owner of `V-101`.
- Lan: active finance in `T-A`; holds valid case `C-7` for `V-101`.
- Hoa: active auditor in `T-A`; holds assigned audit case `A-3`.
- Binh: active viewer in `T-A`.
- Hoa: active finance in `T-B`, **no** membership in `T-A`.

| Request / context | Expected outcome | What must be proven |
| --- | --- | --- |
| Binh reads `V-101` | Only granted fields, e.g., `displayName` | No `taxId`/`riskNote`/full account in JSON |
| Minh reads `V-101` | `displayName`, `contactEmail` | Owner does not automatically view all fields |
| Lan reads `taxId` with compliance purpose and case `C-7` | Permit | Case matches actor/vendor/tenant and is unexpired |
| Lan reads `taxId` with general purpose | Deny field | Finance role alone is insufficient without purpose |
| Lan views `bankAccountLast4` in valid payout-review | Permit truncated form | Does not imply full reveal |
| Lan reveals `bankAccount` without step-up | Deny/challenge | Does not decrypt or send full value |
| Lan reveals with valid case, purpose, step-up | May Permit | Audit obligations and final policy applied |
| Hoa reads `riskNote` with case `A-3` | Permit | Auditor has valid assignment |
| Hoa reads `riskNote` when case expired | Deny field | No stale grant usage |
| Minh reads `riskNote` despite being owner | Deny field | Ownership does not override auditor policy |
| Hoa in `T-B` reads fields of `V-101` | Deny | Tenant isolation applies before fields |
| Binh sends PATCH `bankAccount` | Deny and do not update | Mass assignment disallowed |
| Minh PATCHes `displayName` while vendor is draft | Permit if remaining write conditions hold | Only allowlisted field updated |
| Minh PATCHes `ownerId` / `tenantId` | Rejected | Cannot alter authorization relations via PATCH |
| PIP timeout when checking case | Do not disclose case-dependent fields | No trustworthy evidence |
| PDP returns Permit for another field | Do not use mismatched-scope result | Action/resource/field binding must match |
| Policy changes after export job creation | Follows defined freshness rule | Does not export additional fields after revocation |

### TypeScript unit tests with `node:test`

Assumes importing types and functions from section 8 and test policy, e.g.:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const actor: Actor = { id: "minh", authenticated: true };
const editor: Membership = {
  userId: "minh",
  tenantId: "T-A",
  role: "editor",
  status: "active"
};
const vendor: Vendor = {
  id: "V-101",
  tenantId: "T-A",
  ownerId: "minh",
  status: "draft",
  displayName: "Sao Bac Company",
  contactEmail: "contact@example.test",
  taxId: "TAX-DEMO-42",
  bankAccountCiphertext: "ENCRYPTED-DEMO-VALUE",
  bankAccountLast4: "1234",
  riskNote: "Internal audit review",
  version: 1
};
const basicContext: VerifiedContext = {
  purpose: "general",
  validReviewCase: false,
  validAssignedAuditCase: false,
  stepUpVerified: false
};

function view(
  overrides: Partial<ReadInput> = {}
): VendorView | null {
  return toAuthorizedVendorView({
    actor,
    membership: editor,
    vendor,
    context: basicContext,
    ...overrides
  });
}

test("editor owner sees only Permitted fields", () => {
  const result = view();
  assert.deepEqual(Object.keys(result!).sort(),
    ["id", "displayName", "contactEmail"].sort());
  assert.equal("riskNote" in result!, false);
  assert.equal("bankAccountCiphertext" in result!, false);
});

test("finance role requires valid purpose/case to read taxId", () => {
  const result = view({
    membership: { ...editor, role: "finance" },
    context: {
      ...basicContext,
      purpose: "vendor-compliance",
      validReviewCase: true
    }
  });
  assert.equal(result?.taxId, "TAX-DEMO-42");
  assert.equal("bankAccountLast4" in result!, false);
  assert.equal("riskNote" in result!, false);
});

test("wrong tenant or suspended membership gets no view", () => {
  assert.equal(view({
    membership: { ...editor, tenantId: "T-B" }
  }), null);
  assert.equal(view({
    membership: { ...editor, status: "suspended" }
  }), null);
});

test("auditor without case does not see riskNote", () => {
  const result = view({
    membership: { ...editor, role: "auditor" },
    context: { ...basicContext, purpose: "audit" }
  });
  assert.equal("riskNote" in result!, false);
});

test("PATCH rejects owner, bankAccount, tenant fields", () => {
  for (const key of ["ownerId", "bankAccount", "tenantId"]) {
    assert.throws(() =>
      validateVendorContentPatch({ [key]: "attacker-value" })
    );
  }
});
~~~

### What should integration tests verify?

Unit tests prove only local policy/projection logic; test through the real API/service:

1. **HTTP response body:** check both key names and secret values, not just 403/200 codes.
2. **Database:** record does not modify forbidden fields when PATCH mixes valid and unauthorized fields.
3. **GraphQL:** nested resolvers, aliases/fragments do not bypass field permissions.
4. **List/search/filter/count:** neither return nor infer unauthorized fields/objects.
5. **Cache/CDN/DataLoader:** finance requests do not expose expanded responses to viewers.
6. **Logs/traces/errors:** do not contain plaintext of Denied fields or redundant sensitive values.
7. **Exports/files:** column manifest contains only granted fields; download URLs enforce permissions and expiration.
8. **Concurrency:** revoking role, case, owner, or changing status between Permit and commit.
9. **Fault injection:** PIP/PDP/KMS/audit timeouts, malformed decisions, mismatched action/field bindings.
10. **Serialization regression:** adding a new field to the entity does not automatically expose it in responses.

**Testing invariant:** Without a valid final Permit matching **actor + action + resource + tenant + field + context**, **never read, write, or disclose** that field through any path.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading vendor means reading every column | Leaks `bankAccount`, `riskNote` | Per-field / field-set policy |
| Hiding fields only in the UI | Browser still receives plaintext | Server-side projection |
| Returning `{ ...entity }` from API | New fields leak on schema addition | Allowlist response DTO |
| Blacklist stripping `password` while forgetting `taxId` | Misses sensitive fields | Default deny, classify, and allowlist |
| Finance role from another tenant | Cross-tenant disclosure | Check membership against resource tenant |
| Owner can read every field | Bypasses business limits, compliance | Combine owner with permission/ABAC |
| "Encrypted in DB" is enough | API decrypts and returns unauthorized data | Authorize before decrypt/reveal |
| Client sending `purpose=compliance` suffices | Purpose spoofing | Verify case/purpose on server |
| `canUpdateVendor` allows changing owner too | Mass assignment and privilege escalation | Field allowlist + separate transfer action |
| Reading field via unchecked nested GraphQL | Secondary-path data leak | Resolvers/PEP use shared policy |
| Finance cached response reused for viewer | Cross-user field leakage | Cache by permission/scope; limit secret caching |
| Logging full request/response | Secrets leak into telemetry | Redaction and structured audit |
| Export runs `SELECT *` | Bulk column exposure | Column manifest and field-level policy |
| Defaulting to Permit on unknown policy/PIP error | Fail-open | Explicit allow, fail closed |
| Testing only HTTP codes | Side effects or body still leak | Inspect DB, payload, logs, queues, files |

## 17. Sensitive field policy design exercise

An HR application has:

- `employee.displayName`, `department`: information needed for display to employees in the same company.
- `employee.personalEmail`, `homeAddress`: personal information requiring restricted reads.
- `employee.salary`: highly sensitive financial information.
- `employee.bankAccount`: payroll deposit account; changes require a controlled workflow.
- `employee.managerId`, `tenantId`: relational data affecting authorization.

Roles:

- `employee`: views their own profile within policy scope.
- `manager`: views work data of direct reports, **does not automatically view salary**.
- `payroll_officer`: processes payroll per valid tenant and pay period.
- `hr_admin`: manages authorized HR information, does not arbitrarily edit bankAccount via regular PATCH.

### Tasks

1. Create a table of field classifications, read/write actions, and roles eligible to be considered for permissions.
2. Define the `employee.salary.read` rule combining payroll role, tenant, pay period, and business purpose.
3. Why does permission to read an employee record not automatically permit reading `salary`?
4. Design the endpoint to change `bankAccount`: who proposes, who confirms, what step-up and auditing are needed?
5. Show a safe response when a manager calls `GET /employees/:id` without salary view permission.
6. Write at least eight negative tests, including cross-tenant, manager lacking payroll permission, PIP timeout, mass assignment, list export, and GraphQL nested fields.

### Solution hints

**Reference policy:**

~~~text
PERMIT employee.salary.read
  IF authenticated(subject)
  AND activeMembership(subject, employee.tenantId)
  AND roleGrants(subject, employee.tenantId, employee.salary.read)
  AND role(subject, employee.tenantId) == payroll_officer
  AND activePayrollPeriod(context, employee)
  AND verifiedPurpose(context, "payroll-processing")
  AND policy audit/step-up obligations are satisfied.

DEFAULT: do not disclose salary.
~~~

This is only an example; a product may let employees read their own salary through a **separate rule**, rather than automatically granting it to every `employee` role. A manager may see `displayName` and `department` when the team relationship is valid, yet the response **must not contain the `salary` key**, even as `null` if the contract omits Denied fields.

Changing the payroll account should be an `employee.bankAccount.replace` action verifying actor, owner/membership, destination bank, step-up, confirmation/approval when needed, auditing, and duplicate-transaction protection. Never allow general `PATCH /employees/:id` to accept `bankAccount`, `managerId`, or `tenantId`.

Tests should include:

- Manager on the same team without `salary.read`: does not see salary.
- Payroll officer with role in `T-B` calls `T-A` profile: Deny.
- Payroll officer missing valid pay period/purpose: Deny.
- Payroll role suspended or case expired: Deny.
- Sending `salary` or `bankAccount` in general PATCH body: does not update.
- GraphQL nested `employee.salary` does not return plaintext when root `employee` is Permitted.
- CSV export excludes salary when separate export permission is absent.
- PIP/PDP or audit obligation failure: does not disclose salary.
- Cache containing payroll response is not reused for manager.
- Adding a new field `salaryBonus` does not automatically expose it in the API.

## 18. Sensitive field protection implementation checklist

- [ ] Maintain a field catalog, read/write risk classifications, and accountable business owners.
- [ ] Distinguish function-level, object-level, and field-level authorization; never infer permission from login or broad roles.
- [ ] Define specific permissions/policies for read, mask, reveal, update, and export as needed.
- [ ] Verify actor, role/membership in the real tenant, owner, and context from trusted sources.
- [ ] Sensitive fields do not appear by default in responses without a Permit.
- [ ] Server-side DTOs/projections use allowlists; avoid `SELECT *` straight to JSON and object spreading.
- [ ] PATCH/PUT/mutations use schema validation and field allowlists to prevent mass assignment.
- [ ] Integrity-critical fields (`ownerId`, `tenantId`, `status`, `bankAccount`) have dedicated actions/commands.
- [ ] Sensitive reveals verify step-up, purpose/case, obligations, auditing, and `no-store` appropriately.
- [ ] Masking, encryption, tokenization, and KMS are not confused with authorization.
- [ ] Enforce permissions across GraphQL/nested resolvers, list/search/filter/count, exports, and background jobs.
- [ ] Prevent field leaks via caches, logs, exceptions, telemetry, signed URLs, or temporary files.
- [ ] Define freshness/revocation for roles, cases, policies, caches, and jobs.
- [ ] Test wrong role, wrong tenant, wrong owner, missing purpose, PDP/PIP errors, new fields, and TOCTOU.
- [ ] Inspect **body/keys**, database side effects, queues, object storage, and audits—not just status codes.
- [ ] Audits record only necessary metadata, never plaintext of protected fields.

## 19. Key takeaways

**Sensitive fields must be protected with separate read and write permissions**, even when the user is authenticated and Permitted on the object. Policies must evaluate **subject – action – resource – field – context**, relying on roles/RBAC, attributes/ABAC, ownership, and tenant from trusted sources. Server-side PEPs must **build DTOs solely from Permitted fields**, verify obligations like masking and step-up/auditing, and reject all unauthorized fields in mutations to prevent mass assignment. Encryption and UI hiding do not replace authorization; lists, search, GraphQL, exports, caches, and logs must enforce the same data boundaries. Whenever a valid final Permit is absent or evaluation fails, the system must **deny by default / fail closed**, ensuring **no sensitive field value is ever disclosed or modified without authorization**.
