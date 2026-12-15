# Write field permission: controlling write permissions on individual data fields

A support agent is permitted to call the API `PATCH /tenants/T1/customers/C42` to edit a customer's display name and phone number. If the API takes the entire JSON from the client and writes it straight to the database, the agent can add `creditLimitCents`, `tenantId`, `accountManagerId`, or `isAdmin` to the payload to modify data beyond their authority. This is a form of **property/field-level authorization flaw**, commonly accompanied by **mass assignment**.

**Write field permission** is the permission to **modify a specific field or group of fields on a resource**, within a specific operation and context. Checking `customer:update` only answers *is requesting to edit the resource allowed?*; checking write field permission must also answer *exactly which fields may be edited, with what values, and in what state?*

This lesson belongs to the **Field-level** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We apply the **subject – action – resource – context** model, combining RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and testing escalation paths.

> **Principle:** Having permission to view a field **does not mean** having permission to edit that field; having permission to edit a resource **does not mean** being allowed to edit every attribute of that resource. The client only proposes changes; the server decides which fields are permitted and validates values before committing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **function-level**, **object-level**, and **field-level** authorization, especially read field permission versus write field permission.
2. Build a `subject/role × action × field × resource/context` permission matrix, applying **least privilege** and **deny by default**.
3. Design PATCH/PUT/JSON Patch APIs so clients cannot directly update system fields, sensitive fields, or tenant/owner relationships.
4. Write server code combining **field allowlists**, data type validation, role/tenant/object checks, MFA, and conditional updates.
5. Audit value changes, handle permission revocation/TOCTOU, and test for **mass assignment/Broken Object Property Level Authorization**.

## 2. Three authorization layers involved in a write operation

Suppose Lan wants to change the `creditLimitCents` field of customer `C42`.

| Layer | Mandatory question | Example check |
| --- | --- | --- |
| **Function-level** | Is Lan allowed to call the `customer:update` operation? | Does Lan's role have profile update permission? |
| **Object-level** | Is Lan allowed to edit the specific customer `C42`? | Same tenant, customer is active, valid management relationship? |
| **Field/property-level** | Is Lan allowed to edit `creditLimitCents` to the new value? | Does role grant limit write permission, fresh MFA, value within bounds? |

To write successfully, **all three layers and business conditions** must pass. An API that checks only the `support_agent` role and calls `repository.save({ ...customer, ...req.body })` skips the third layer. An API that checks fields but forgets tenant/ID opens the door to **IDOR/BOLA**.

### 2.1. Read field permission differs from write field permission

| Field | Readable? | Writable? | Notes |
| --- | --- | --- | --- |
| `displayName` | Multiple roles | Authorized support agent | Routine communication information |
| `phoneNumber` | Authorized staff | Assigned support agent | May require phone number verification |
| `billingEmail` | Appropriate accounting staff | Authorized billing manager | Can affect where invoices are sent |
| `creditLimitCents` | Certain finance roles | Billing manager with appropriate MFA/approval | Impacts financial risk |
| `tenantId` | Tenant code may be displayed | **Not writable via this endpoint** | Security boundary attribute |
| `accountManagerId` | Viewable per policy | **Not writable via this endpoint** | Must use dedicated assignee-transfer workflow |
| `roleIds`/`isAdmin` | Displayable on admin screen | **Not writable via profile endpoint** | Changed only via authorized role-management API |

A field may be **readable but not writable** (e.g., `createdAt`), or **writable in a workflow without being returned in full** (e.g., updating a secret where the API returns only status). Read and write permissions require **separate policies and test cases**.

### 2.2. Broken Object Property Level Authorization (BOPLA)

Among API risks, **Broken Object Property Level Authorization** encompasses the server failing to properly enforce permissions per object property, leading to **unauthorized writes (mass assignment)** or **property disclosure on reads (excessive data exposure)**. This is not a flaw that can be fixed merely by hiding sensitive inputs in the UI.

```http
PATCH /tenants/T1/customers/C42 HTTP/1.1
Content-Type: application/json

{
  "displayName": "Customer A",
  "creditLimitCents": 50000000,
  "tenantId": "T2",
  "isAdmin": true
}
```

If the client lacks permission to write sensitive fields, the server must **reject the unauthorized payload or strip it under an explicit, unambiguous contract**. For admin/financial APIs, the easiest-to-verify choice is to **reject the entire request**, return an appropriate error, and ensure **no field was updated**.

## 3. Designing per-field write policies

A write permission can be expressed as a set of conditions:

```text
canWriteField(subject, operation, resource, field, proposedValue, context)

ALLOW if all are true:
  subject is authenticated and active
  AND subject has operation permission in the resource's tenant
  AND subject is allowed to edit the specific resource
  AND field is in the writable set for this operation
  AND role/grant is authorized for that field
  AND resource state, subject attributes, and context allow it
  AND proposedValue satisfies schema + business rules

OTHERWISE DENY / do not execute
```

**Per-field permission is not just the field name.** For the same `creditLimitCents`, someone with `billing_manager` may edit it within permitted limits, whereas someone with `support_agent` may not—even if they hold the general `customer:update` permission.

### 3.1. Sample write permission matrix

Suppose the system has three tenant-scoped roles: `viewer`, `support_agent`, `billing_manager`.

| Field sendable in PATCH | `viewer` | `support_agent` | `billing_manager` |
| --- | --- | --- | --- |
| `displayName` | No | Yes, for assigned customers | No under illustrative policy |
| `phoneNumber` | No | Yes, for assigned customers | No under illustrative policy |
| `billingEmail` | No | No | Yes, requires fresh MFA |
| `creditLimitCents` | No | No | Yes, fresh MFA and value cap |
| `tenantId`, `accountManagerId`, `roleIds`, `isAdmin` | No | No | No |

This table shows only **baseline field-attached permissions**. Access still depends on tenant, customer status, membership validity, and current policy. In production, changing `creditLimitCents` may require **two-person approval** or a separate operation such as `customer:credit-limit-adjust` instead of a general PATCH; design according to business risk.

### 3.2. Do not default new fields to writable

If the model adds `payoutBankAccount`, a generic `Object.assign(entity, req.body)` risks automatically letting users edit the new field. With an **explicit allowlist**, undeclared fields are rejected by default; adding one to the catalog requires policy review, validation, and tests.

```text
Writable fields set for profile PATCH v1:
  {displayName, phoneNumber, billingEmail, creditLimitCents}

Model adds payoutBankAccount:
  DOES NOT automatically appear in the writable set.
  Requires separate action, field conditions, workflow, and testing.
```

### 3.3. Do not infer write permission from a role named `admin`

A `tenant_admin` can manage members but does not necessarily have permission to change credit limits; a `platform_admin` can operate the system but does not implicitly have permission to edit private billing data. You must **define per-field permissions by duty**, rather than using `isAdmin ? allowAllFields : limitedFields` without a controlled overarching policy.

## 4. Server verification flow and control scope

```mermaid
flowchart TD
    A[Client sends PATCH with fields] --> B[PEP authenticates subject and action]
    B --> C[Repository finds resource within tenant]
    C --> D[PIP fetches membership, ACL, state, MFA]
    D --> E[PDP checks object + field policy]
    F[PAP: active policy and version] --> E
    E --> G{All fields allowed and values valid?}
    G -->|No / error| H[Reject, no partial write]
    G -->|Yes| I[Conditional update / transaction]
    I --> J{State still valid at commit?}
    J -->|No| K[Conflict, no unauthorized write]
    J -->|Yes| L[Audit change and return readable view]
```

- **PEP** (Policy Enforcement Point) is the API handler, service layer, or worker responsible for **blocking before writing**.
- **PDP** (Policy Decision Point) evaluates whether the user has permission for the operation, object, and each field.
- **PIP** (Policy Information Point) supplies roles/memberships, tenant, resource state, MFA, and related data.
- **PAP** (Policy Administration Point) manages, approves, and publishes policy versions.

When the PDP/PIP lacks sufficient information, the outcome must never become `ALLOW`. Every other endpoint capable of modifying the same fields (REST v1, GraphQL mutations, bulk imports, background jobs, support tooling) must enforce an equivalent check layer.

### 4.1. Field-level does not replace object-level checks

Lan holds `support_agent` in tenant `T1` and may edit `phoneNumber` **for customers Lan manages**. Customer `C43`, also in `T1` but managed by Binh, does not become writable merely by sharing the tenant. Meanwhile, `C99` in `T2` must be blocked at the tenant boundary, even with a known ID and valid field.

### 4.2. Field-level differs from data validity checks

**Authorization**: Is Lan allowed to edit `C42`'s `phoneNumber`? **Validation**: Is the new phone number formatted properly? **Business rule**: Must the new phone number be verified via OTP before activation? All three must be satisfied; a valid JSON schema **does not prove** write permission.

### 4.3. Write permission can depend on old and new values

For example, a billing manager may raise a limit only up to 50 million VND, may not edit limits for locked customers, or requires approval for increases above 20%. These conditions must inspect `oldValue`, `newValue`, state, action, context, and required versions. A pure allowlist `creditLimitCents: true` **is insufficient** for such business logic.

## 5. Designing safe DTOs and restricting fields for PATCH

Do not use a database entity as a request DTO if the entity contains system fields. **Unsafe** examples:

```ts
// WRONG: body may contain tenantId, accountManagerId, or creditLimitCents.
const customer = await customers.findById(req.params.id);
Object.assign(customer, req.body);
await customers.save(customer);

// WRONG: client can manipulate path/body to bypass permissions.
if (req.body.role === "billing_manager") {
  await customers.update(req.params.id, req.body);
}
```

Instead, create a **dedicated update command** with declared keys, validate **each submitted field**, and build the write statement from a server-controlled map.

### 5.1. Distinguishing absent, null, and empty values

For PATCH, an **absent** field means no change requested; `null` may mean clearing the value if the schema permits; `""` is an empty string, which may or may not be valid. Do not use `if (body.field)` to detect fields to update because `0`, `false`, and `""` can be valid values. Check **whether the key actually appears** and verify permissions even when the value equals the old value.

```text
PATCH {}                          -> No changes; may reject with 400
PATCH {"displayName":"Lan"}        -> Requests writing displayName
PATCH {"phoneNumber":null}        -> Requests clearing phone; policy/schema must allow
PATCH {"creditLimitCents":0}      -> Requests setting value to 0, must not be skipped
```

### 5.2. Do not "silently ignore" unauthorized fields under high risk

An API may choose to **strip invalid fields** if the contract defines it clearly and users understand only part of the request is executed. However, for sensitive data updates, doing so can mask escalation attempts or cause workflows to behave unexpectedly. The model in this lesson chooses **atomic reject**: if *any* unauthorized field is present, **write no fields**.

## 6. TypeScript example: checking each field before writing

This example illustrates a customer PATCH API in a multi-tenant SaaS. `VerifiedActor` and `Customer` are constructed strictly from **server-verified** data, never self-declared from the request body.

### 6.1. Defining roles, fields, and conditions

```ts
type Role = "viewer" | "support_agent" | "billing_manager";
type EditableField =
  | "displayName"
  | "phoneNumber"
  | "billingEmail"
  | "creditLimitCents";

type TenantGrant = Readonly<{
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
}>;

type VerifiedActor = Readonly<{
  subjectId: string;
  authenticated: boolean;
  active: boolean;
  grants: readonly TenantGrant[];
  verifiedMfaAtMs: number | null;
}>;

type Customer = Readonly<{
  id: string;
  tenantId: string;
  accountManagerId: string;
  status: "active" | "suspended";
  version: number;
  displayName: string;
  phoneNumber: string;
  billingEmail: string;
  creditLimitCents: number;
}>;

type Decision =
  | { effect: "PERMIT"; changes: Partial<Record<EditableField, string | number>> }
  | { effect: "DENY"; reason: string };

const allowedFields: ReadonlySet<string> = new Set<EditableField>([
  "displayName", "phoneNumber", "billingEmail", "creditLimitCents",
]);

const supportFields: ReadonlySet<string> = new Set<EditableField>([
  "displayName", "phoneNumber",
]);

const billingFields: ReadonlySet<string> = new Set<EditableField>([
  "billingEmail", "creditLimitCents",
]);

function hasFreshMfa(mfaAt: number | null, now: number): boolean {
  return mfaAt !== null && Number.isFinite(mfaAt) &&
    Number.isFinite(now) && mfaAt <= now && now - mfaAt <= 5 * 60_000;
}

function validValue(field: EditableField, value: unknown): boolean {
  switch (field) {
    case "displayName":
      return typeof value === "string" &&
        value.trim().length > 0 && value.length <= 120;
    case "phoneNumber":
      return typeof value === "string" && /^\+[1-9]\d{7,14}$/.test(value);
    case "billingEmail":
      return typeof value === "string" && value.length <= 254 &&
        /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
    case "creditLimitCents":
      return typeof value === "number" && Number.isSafeInteger(value) &&
        value >= 0 && value <= 50_000_000;
  }
}
```

`validValue()` uses illustrative rules: phone/email regexes do not replace dedicated validation libraries, and the 50 million *cents* cap (in system currency units) is merely an example. Production may require email/phone verification, limit approval, and tenant- and currency-specific bounds.

### 6.2. Evaluating permissions for the entire patch

```ts
function authorizeCustomerPatch(
  actor: VerifiedActor | null,
  resource: Customer,
  patch: unknown,
  nowMs: number,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active || !Number.isFinite(nowMs)) {
    return deny("INVALID_ACTOR_OR_TIME");
  }
  if (resource.status !== "active") return deny("CUSTOMER_NOT_ACTIVE");

  // Object must be a flat JSON record; disallow arrays, null, or class instances.
  if (patch === null || typeof patch !== "object" || Array.isArray(patch) ||
      Object.getPrototypeOf(patch) !== Object.prototype) {
    return deny("INVALID_PATCH_OBJECT");
  }
  const record = patch as Record<string, unknown>;
  const keys = Object.keys(record);
  if (keys.length === 0 || keys.length > 4) return deny("INVALID_FIELD_COUNT");

  const grants = actor.grants.filter(g =>
    g.active && g.tenantId === resource.tenantId
  );
  if (grants.length === 0) return deny("NO_ACTIVE_TENANT_GRANT");

  const support = grants.some(g => g.roles.includes("support_agent")) &&
    resource.accountManagerId === actor.subjectId;
  const billing = grants.some(g => g.roles.includes("billing_manager")) &&
    hasFreshMfa(actor.verifiedMfaAtMs, nowMs);

  const changes: Partial<Record<EditableField, string | number>> = {};
  for (const key of keys) {
    if (!allowedFields.has(key)) return deny("FIELD_NOT_IN_ALLOWLIST");
    const field = key as EditableField;
    const canWrite = (support && supportFields.has(field)) ||
      (billing && billingFields.has(field));
    if (!canWrite) return deny("FIELD_WRITE_NOT_GRANTED");
    const value = record[key];
    if (!validValue(field, value)) return deny("INVALID_FIELD_VALUE");
    // Assign only after verifying permission + value. Never use ...req.body.
    (changes as Record<string, string | number>)[field] =
      value as string | number;
  }
  return { effect: "PERMIT", changes };
}
```

**Security highlights of the example:**

1. Checks **actor, tenant, and resource status** before examining fields. Permissions for `T1` do not apply to `T2` resources.
2. `support_agent` can edit support fields only when acting as the customer's `accountManagerId`; `billing_manager` can edit billing fields only when MFA is fresh.
3. For a user holding both roles, each granting branch must satisfy **all conditions of that branch itself**. Do not let the billing role's permission bypass the owner check for support fields.
4. **All keys must be valid**; `tenantId`, `isAdmin`, nested objects, arrays, and unregistered fields cannot be written. A mixed patch containing one unauthorized field is rejected entirely.
5. TypeScript types **do not validate data at runtime**; at the HTTP boundary, enforce strict schemas, payload limits, duplicate-key/unusual-path rejection, and corresponding strict parsing requirements.

### 6.3. Testing outcomes by role and field

```ts
const now = Date.parse("2026-11-28T02:00:00Z");
const actor: VerifiedActor = {
  subjectId: "usr_lan", authenticated: true, active: true,
  verifiedMfaAtMs: null,
  grants: [{ tenantId: "T1", active: true, roles: ["support_agent"] }],
};
const customer: Customer = {
  id: "C42", tenantId: "T1", accountManagerId: "usr_lan",
  status: "active", version: 7,
  displayName: "Customer A", phoneNumber: "+84901234567",
  billingEmail: "billing@example.test", creditLimitCents: 1000000,
};

authorizeCustomerPatch(actor, customer, { displayName: "New Name" }, now);
// PERMIT: support can edit the name of their assigned customer.

authorizeCustomerPatch(actor, customer,
  { displayName: "New Name", creditLimitCents: 50000000 }, now);
// DENY: creditLimitCents is unauthorized; displayName is not written either.

authorizeCustomerPatch(actor, customer, { tenantId: "T2" }, now);
// DENY: FIELD_NOT_IN_ALLOWLIST.

authorizeCustomerPatch(actor, { ...customer, accountManagerId: "usr_binh" },
  { phoneNumber: "+84907654321" }, now);
// DENY: FIELD_WRITE_NOT_GRANTED because actor is not the assignee.

authorizeCustomerPatch(actor, { ...customer, tenantId: "T2" },
  { displayName: "New Name" }, now);
// DENY: NO_ACTIVE_TENANT_GRANT.

const billingActor: VerifiedActor = {
  ...actor, verifiedMfaAtMs: now - 60_000,
  grants: [{ tenantId: "T1", active: true, roles: ["billing_manager"] }],
};
authorizeCustomerPatch(billingActor, customer,
  { billingEmail: "new@example.test", creditLimitCents: 2000000 }, now);
// PERMIT: within illustrative scope/limits, fresh MFA.
```

Each `PERMIT` here is only a **pre-write decision**. Actual data, session memberships, limits, financial workflows, and state can change, so the server needs an atomic/conditional write mechanism and proper auditing before returning success.

## 7. Integrating PEP with conditional update APIs

The endpoint must identify the **operation** as `customer:update`, fetch the resource and membership from the server, invoke policy checks on the fields, and then construct the update record **from the authorized object**—never passing raw `req.body` into the ORM.

```ts
// Pseudocode: identity, customers, and audit dependencies provided by the app.
app.patch("/tenants/:tenantId/customers/:id", requireAuthentication,
  async (req, res) => {
    try {
      const actor = await identity.loadVerifiedActor(
        req.auth.subjectId, req.auth.sessionId,
      );
      const customer = await customers.findWithinTenant(
        req.params.tenantId, req.params.id,
      );
      if (!customer) return res.sendStatus(404);

      const expectedVersion = req.body?.expectedVersion;
      if (!Number.isSafeInteger(expectedVersion) || expectedVersion < 0) {
        return res.sendStatus(400);
      }
      // expectedVersion is concurrency metadata, NOT a writable field.
      const { expectedVersion: _v, ...requestedFields } = req.body;
      const decision = authorizeCustomerPatch(
        actor, customer, requestedFields, Date.now(),
      );
      await audit.recordFieldWriteAttempt(req.auth.subjectId, customer.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // updateFieldsAtomically receives ONLY authorized changes.
      // Enforces tenant, resource state, version, and field scope in the DB.
      const outcome = await customers.updateFieldsAtomically({
        tenantId: customer.tenantId,
        customerId: customer.id,
        expectedVersion,
        actorId: actor!.subjectId,
        changes: decision.changes,
      });
      if (!outcome.updated) return res.sendStatus(409);

      await audit.recordFieldWriteCommitted(
        req.auth.subjectId, customer.id, Object.keys(decision.changes),
      );
      return res.status(204).end();
    } catch (error) {
      reportFieldAuthorizationFailure(error);
      return res.sendStatus(503); // Never default to allowing on error.
    }
  });
```

**This is integration pseudocode, not a standalone runnable API.** In production, verify `req.body` is a flat JSON object **before** destructuring, use strict parsers/schemas, cap payload size, enforce content-type constraints, and reject unusual keys. `updateFieldsAtomically()` must genuinely check **business conditions and revoked permissions** at the committed consistency level; a resource's `expectedVersion` alone does not detect if the actor's membership changed between check and commit.

### 7.1. Conditional SQL updates instead of saving all fields

Example **specifically for a support agent editing `displayName`**:

```sql
UPDATE customers
SET display_name = :new_display_name,
    version = version + 1
WHERE id = :customer_id
  AND tenant_id = :resource_tenant_id
  AND account_manager_id = :authenticated_subject_id
  AND status = 'active'
  AND version = :expected_version;
```

After this statement, check the affected row count: `0` means the conditions no longer hold or the version changed, so **do not report a successful write**. This statement supplements object/state and concurrency controls, but **does not replace** server-verified role/membership checks. If instant role revocation is required, implement an appropriate transaction/authorization version fence or consistent snapshot check.

### 7.2. With ORMs, update only verified maps

Do not use:

```ts
// WRONG: spreading unverified body into entity.
await repo.update({ id: customer.id }, req.body);

// WRONG: letting client choose SQL column name.
await db.query(`UPDATE customers SET ${req.body.field} = ?`, [req.body.value]);
```

Allow only **allowlisted + authorized** keys to map to server-declared column names. Never concatenate client-sent field names directly into SQL; parameterized queries protect **values**, not column/table identifiers. With ORMs supporting update DTOs, schemas must separate input, policy, mapper, and DB entity.

## 8. PATCH, PUT, JSON Patch, and nested fields

### 8.1. PATCH and PUT do not decide write permission on their own

- `PATCH` usually modifies part of a resource, yet **every submitted field** must still be checked. `PATCH` does not mean "low risk."
- `PUT` can carry full-representation replacement semantics; if the serializer supplies defaults for missing fields, it might accidentally clear permissions or alter security fields. Use an appropriate public DTO and keep system fields out of input.
- Bulk operations must check **every item and every field**; a role allowed to edit C42's `displayName` must not be inferred to allow editing all customers.

### 8.2. JSON Patch and field paths

If an API accepts JSON Patch (e.g., `{ "op": "replace", "path": "/creditLimitCents", "value": 2000000 }`), you must check the **patch operation**, **canonical path**, **target, and value**. Commands like `move`, `copy`, `remove`, nested paths, or array elements can cause changes beyond a seemingly safe field.

Example:

```json
[
  { "op": "replace", "path": "/displayName", "value": "New Name" },
  { "op": "replace", "path": "/roles/0", "value": "tenant_admin" }
]
```

If permitted only to edit `/displayName`, **this patch must be rejected**; never execute the first operation and discover the second afterward. For JSON Pointer, properly decode escapes `~0`, `~1`, normalize paths against the schema, and block any path not in the catalog, including aliases/case variants/alternative encodings. If JSON Patch is unnecessary, using a flat DTO with an explicit field set is easier to test.

### 8.3. Nested objects and arrays require granular permissions

For instance, `contact.address.city` may be editable while `contact.address.country` requires a different check. Do not allow editing all of `contact` just because one child field is permitted. With `items[2].price`, checking only the field name `items` is too broad; one change can affect multiple elements, ordering, or totals. When complexity grows, define dedicated operations such as `invoice:change-line-item-price` with object, value, and transaction constraints.

### 8.4. Computed, server-owned, and immutable fields

Fields such as `createdAt`, `approvedBy`, `paidAt`, `tenantId`, `ownerId`, `totalComputed`, and `permissions` usually must be computed from events/server or changed only via specialized workflows. The client sending a type-valid value **does not grant write permission**. Marking `readonly` in TypeScript or `disabled` in HTML aids development/UX, not server-side security.

## 9. Preventing TOCTOU, caching issues, and write permission revocation

A request may be permitted at `t1`, but by `t2` the customer changes assignee, switches tenants, gets locked, or the role is revoked. **Time-of-check to time-of-use (TOCTOU)** occurs when a write relies on a stale decision and fails to check invariants at commit.

```text
t1: Lan is still support_agent and manages C42 -> displayName field allowed
t2: C42 is reassigned to Binh or Lan's role is removed
t3: An in-flight PATCH request finally writes to DB

Without commit-time checks: the request can perform an unauthorized write.
```

Controls should be chosen according to the required assurance level:

1. **Optimistic concurrency**: `version` or ETag (`If-Match`) to detect resource changes; prevents overwriting others' data.
2. **Conditional update/transaction**: bind tenant, owner/manager, and status right at the DB during write.
3. **Grant/policy epoch**: if actor permissions can be revoked mid-request, verify a trusted permission version at enforcement time or place checks and updates inside an appropriate consistency mechanism.
4. **Do not reuse stale permits**: cached permissions must account for subject, action, tenant, object, field, policy version, and context, with proper revocation mechanisms.
5. **Workers and background jobs**: never accept a `mayWriteAnyField=true` flag from a queue; workers must re-evaluate or use scoped, time-bound, revocable delegations.

If the policy/PIP is unavailable and the server cannot verify write permission, it must **fail closed**. A `PERMIT` on `displayName` cannot be reused for `creditLimitCents` or another customer.

## 10. Auditing per-field write permissions

Audits should show **requested fields, permitted fields, decision, policy source, and actual changes**; avoid logging only `customer:update=ALLOW` without knowing which fields the client modified.

```json
{
  "requestId": "req_6402",
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "action": "customer:update",
  "resourceId": "C42",
  "requestedFields": ["displayName", "creditLimitCents"],
  "allowedFieldPolicy": "customer-write-fields-v4",
  "decision": "DENY",
  "reason": "FIELD_WRITE_NOT_GRANTED",
  "enforcement": "NO_WRITE"
}
```

Do not log **before/after values** by default for every field: phone numbers, billing emails, banking details, secrets, and personal data must be masked/minimized per policy. For financial changes requiring traceability, log event identifiers, access-protected values, controlled hashes/deltas, or durable audit references.

If auditing **must** succeed alongside the change, use a transaction/outbox or equivalent durability design. Never let the database commit and then return `403`/`503` claiming the request was blocked. Track metrics such as unauthorized field write attempts, un-allowlisted new fields, cross-tenant attempts, policy mismatches, stale grants, 0-row conflict updates, and revocation latency.

## 11. Write field permission test matrix

Combine policy unit tests with real integration tests running through the API, ORM, database, GraphQL/bulk/worker paths, and audits. Beyond status codes, inspect **database data before and after**.

| Test case | Input/scenario | Required outcome |
| --- | --- | --- |
| Authorized support edits name | Support T1, manages C42, patches `displayName` | **PERMIT**, only name changes |
| Support edits phone number | Authorized, valid number | **PERMIT** within support scope |
| Support edits credit limit | Adds `creditLimitCents` to payload | **DENY**, DB unchanged |
| Support sends mixed patch | Valid `displayName` + unauthorized `creditLimitCents` | **DENY all**, name unchanged |
| Support for another owner | Support T1, but C42 assigned to someone else | **DENY** |
| Cross-tenant | Support T1 edits T2 customer | **DENY** |
| Viewer sends PATCH | Has read permission, no field write permission | **DENY** |
| Billing manager edits email | Valid tenant, fresh MFA, valid email | **PERMIT** |
| Billing lacks MFA | Writes `billingEmail` or `creditLimitCents` | **DENY** |
| Billing expired MFA | `verifiedMfaAtMs` past threshold | **DENY**, no write |
| Billing changes name | Only billing role, patches `displayName` | **DENY** per sample policy |
| Actor holds both roles | Both support and billing, valid owner, fresh MFA | Writes only fields each branch genuinely allows |
| Actor role revoked | Session still active, membership inactive | **DENY** per revocation policy |
| Suspended customer | Valid role/field, resource locked | **DENY** |
| Change tenantId | Payload includes `tenantId` | **DENY**, record does not move |
| Change accountManagerId | Payload includes `accountManagerId` | **DENY**, requires separate workflow |
| Self-escalate privileges | Payload includes `roleIds`/`isAdmin` | **DENY**, no grant created |
| Unknown field | Model newly adds `payoutBankAccount` | **DENY** until policy review |
| Empty patch | `{}` | Rejected per contract; no write |
| Null/wrong-type field | `phoneNumber: null`, `creditLimitCents: "500"` | **DENY** if unsupported by schema |
| Negative/excessive amount | `creditLimitCents: -1` or over cap | **DENY** |
| Field equals current value | Unauthorized support sends `billingEmail` even unchanged | **DENY** (no-op does not bypass auth) |
| Unusual JSON Patch path | `/roles/0`, `/tenantId`, nested alias | **DENY**, do not execute partial ops |
| Full-replacement PUT | Body omits system fields, serializer defaults new values | Does not alter unauthorized fields |
| Bulk multiple IDs | One item in different tenant/manager | No unauthorized item written; clear atomic/partial contract |
| TOCTOU owner change | Owner changes after check, before commit | Conditional update/transaction blocks |
| TOCTOU role change | Role revoked before commit | Enforces consistency/revocation contract, no unauthorized write |
| Cached permit for another field | `displayName` cache used for `creditLimitCents` | Blocked; no shared scope |
| PIP/PDP failure | Unknown membership, owner, policy | **Fail closed**, no write |
| Read API leaks sensitive field | PATCH returns full DB entity | Response passes through read-field policy/serializer |
| Legacy route/GraphQL bypass | Another endpoint updates ORM directly | Integration test detects PEP bypass |
| Mandatory audit fails | Cannot write change evidence | Does not commit or uses designed durable mechanism |

**Important:** Never assert only HTTP `403`. An API might update `creditLimitCents` first and then return an error, which is still a vulnerability. Tests must verify **no unauthorized field changed**, related fields remained intact, and audit events do not falsely claim failure contrary to DB state.

### Scenario exercise

Lan is `support_agent` in `T1` and assigned customer `C42`. Binh is `billing_manager` in `T1`, having completed MFA 2 minutes ago. `C42` is `active`. Only support may edit `displayName`/`phoneNumber` for assigned customers; only billing may edit `billingEmail`/`creditLimitCents` with fresh MFA. No one may edit `tenantId`/`accountManagerId` in the general endpoint.

**Questions:** What happens when (1) Lan sends `{displayName: "New Name"}`, (2) Lan sends `{displayName: "New Name", creditLimitCents: 10000000}`, (3) Binh edits `creditLimitCents`, (4) Binh also sends `tenantId: "T2"`, (5) an admin reassigns C42 to another manager while Lan's request is awaiting commit?

**Answers:** (1) May **PERMIT** if all conditions hold and data is valid. (2) **DENY all** because one field is unauthorized; not even the name is updated. (3) May **PERMIT** if the value is within the cap and other financial conditions pass. (4) **DENY all** because `tenantId` is not in the writable set. (5) Requires **conditional update/transaction or re-verification** so stale owner/manager permissions cannot write; if invariants no longer hold, do not commit.

## 12. Key takeaways

- **Write field permission** controls **which properties** may be edited, **by whom**, **on which object**, and **with what values/context**; a general `resource:update` permission is insufficient.
- **Function-level, object-level, and field-level must all pass**. Field read permission does not imply write permission; an admin role does not automatically mean every field is editable.
- **Deny by default for new fields and system fields**; use strict DTOs/allowlists/schemas, never pass `req.body` straight to an ORM or update dynamic columns from the client.
- **Validate the entire patch before writing**; handle null/absent, JSON Patch, nested objects, arrays, and bulk updates under a clear contract without unintended partial writes.
- **RBAC + ABAC by tenant/owner/status/MFA** combined with value checks and optimistic concurrency prevent mass assignment, BOPLA, IDOR/BOLA, and TOCTOU.
- **Server-side PEP, auditing, and real-data tests** are mandatory; whenever permissions, policies, or required attributes cannot be verified, **fail closed**.
