# Testing field bypasses

## Learning objectives

After completing this lesson, learners will be able to:

1. Identify **field-level authorization bypass**: a caller reads, writes, or infers a **data field** not granted by policy, even after passing authentication, function-level, and object-level checks.
2. Design test cases for **field reads**, **field writes**, nested/derived fields, and leaks through filters, sorting, counts, aggregates, or error responses.
3. Detect bypass paths across REST, GraphQL, gRPC, serializers/ORMs, bulk endpoints, exports, workers, caches, and logs; never treat "hiding fields on the UI" as protection.
4. Combine **subject – action – resource – context – field**, RBAC, ABAC, owner/ACLs, and tenant; implement server-side enforcement via PEP/PDP.
5. Build TypeScript examples for safe projection, atomic PATCH, commit-time re-verification, and practical test matrices verifying zero unauthorized data or side effects.

## 1. What is a field bypass?

**Field-level authorization** controls **who may read, modify, or exploit each field** within an object. Permission to view an object does not automatically grant permission over **every property** of that object.

Example HR profile `E42` in tenant `North`:

```json
{
  "id": "E42",
  "fullName": "Lan Tran",
  "workEmail": "lan@example.test",
  "salaryAmount": 35000000,
  "payrollIban": "TEST-ACCOUNT-ONLY",
  "performanceNote": "Internal evaluation",
  "accessRole": "employee"
}
```

Lan can view her own name/email; her direct manager views `performanceNote`; HR views `salaryAmount`; payroll handles `payrollIban`. **No one may arbitrarily edit `accessRole` through an email-update endpoint.**

Bypass examples:

- API returns the full entity JSON to a user permitted to view only `fullName`.
- Caller PATCHes `{"workEmail":"x@example.test","accessRole":"tenant_admin"}` and the ORM writes the role too.
- GraphQL returns `salaryAmount` through a nested resolver even though REST blocked it.
- A user cannot read salary yet guesses salary via `filter[salaryAmount][gt]` or `sort=-salaryAmount`.

**Testing field bypasses does not stop at HTTP 200/403.** You must verify which fields actually appear, which data changes, which files/events are generated, and whether side channels leak information.

## 2. Distinguishing field-level, object-level, and function-level

| Permission layer | Question | Illustrative flaw |
| --- | --- | --- |
| **Function-level** | May the caller invoke `profile:read`/`profile:update`? | Viewer accesses role-change functionality |
| **Object-level** | Does the caller have permission on **the specific E42**? | User swaps ID `E42` to `E43` to read another's profile (BOLA/IDOR) |
| **Field-level** | Does the caller have permission to read/write **salaryAmount** on `E42`? | API allows viewing `E42` yet discloses salary |
| **Context-aware** | Do MFA, user/session state, and tenant satisfy policy? | Payroll edits salary after MFA expired |

**Authentication only identifies the principal**; it never grants permissions on its own. RBAC supplies roles; ABAC evaluates subject, resource, action, and environment attributes; ACL/ownership checks the object. Field-level often requires the **intersection** of multiple conditions.

Read and write permissions are distinct operations:

```text
canRead(actor, E42, "salaryAmount")  = true
canWrite(actor, E42, "salaryAmount") = false

canRead(actor, E42, "workEmail")     = true
canWrite(actor, E42, "workEmail")    = true

canRead(actor, E42, "accessRole")    = false
canWrite(actor, E42, "accessRole")   = false
```

**Read does not imply write, and write does not necessarily imply read.** For example, a system can allow resetting a credential without ever allowing reading the old value.

## 3. Illustrative policy and object

An `EmployeeProfile` has these properties:

```text
id, tenantId, employeeUserId, managerUserId,
fullName, workEmail, salaryAmount, payrollIban,
performanceNote, accessRole, status, version
```

Roles within **the exact tenant**: `employee`, `manager`, `hr`, `payroll`. The following rules are a **learning model**, not default regulations for a real HR system.

| Field | Who may read? | Who may write? | Notes |
| --- | --- | --- | --- |
| `id`, `fullName`, `workEmail` | Owner, direct manager, HR, payroll | `workEmail`: owner; `fullName`: HR | Still checks object permissions |
| `performanceNote` | Direct manager or HR | Direct manager or HR | Owner does not automatically see reviews |
| `salaryAmount` | HR or payroll | Payroll **with recent MFA** | Reading does not mean editing |
| `payrollIban` | Payroll | Payroll **with recent MFA** | Sensitive information |
| `accessRole` | Not via regular profile API | Not via profile API | Managed via dedicated PAP policy/workflow |
| `tenantId`, `employeeUserId`, `managerUserId` | Used internally for scope checks | Not editable via profile PATCH | Prevents tampering with relationships to escalate |
| `status`, `version` | Exposed only if API has explicit rule | Not accepted from body | System metadata/guards |

Object permissions for `E42`:

- User as **owner** accesses their own profile.
- Role `manager` accesses only profiles whose `managerUserId` points to them.
- Role `hr` or `payroll` accesses profiles within **the in-scope tenant**.
- Suspended users, expired memberships, suspended objects, or different tenants are all denied.

A tenant admin role does not automatically grant permission to view bank accounts unless policy grants it. Role `payroll@South` cannot be used on `E42` in `North`.

## 4. Field bypass surfaces to test

Fields can leak or be overwritten in many places:

| Surface | Test |
| --- | --- |
| **GET detail** | `?fields=salaryAmount`, default response exposing too many fields |
| **PATCH/PUT** | Forbidden keys in body, nested objects, full-replacement/merge semantics |
| **POST/create** | Client self-assigning `tenantId`, `accessRole`, `ownerId` at creation |
| **JSON Patch** | `replace /salaryAmount`, `add /accessRole`, nested paths |
| **GraphQL** | Selection sets, aliases, fragments, nested connections, alternate resolvers |
| **gRPC** | `FieldMask`, protobuf messages/unknown fields, and response DTOs |
| **Search/filter** | `filter[salaryAmount][gt]`, autocomplete, facets |
| **Sort/pagination** | `sort=-salaryAmount` exposing salary ordering |
| **Aggregate/count** | `count(salaryAmount >= X)` to infer values |
| **Export/report** | CSV/PDF/XLSX containing columns blocked in the API |
| **Log/audit/error** | Traces storing raw ORM entities, exceptions echoing values |
| **Notification/webhook** | Email templates or partner payloads embedding forbidden data |
| **Queue/worker/cache** | Workers using "all fields" serializers; caching responses from high-privilege users |

Test **the exact same field across every relevant path**. Blocking one REST route does not prove resolvers, exports, or workers are safe.

## 5. Testing reads: field selectors are only requests

The API permits:

```http
GET /tenants/North/employees/E42?fields=id,fullName,workEmail
```

Client attempts privilege bypass:

```http
GET /tenants/North/employees/E42?fields=id,fullName,salaryAmount
```

The `fields` list is **client-controlled input**, not a license. Two API contract options:

1. **Strict selection:** If the client explicitly requests any unauthorized field, reject the request (e.g., `403`), emitting no sensitive values.
2. **Authorized projection:** Return only the valid field subset and clearly document omission behavior without leaking unauthorized metadata.

Examples in this lesson use **strict selection**. When no `fields` query is sent, the API uses a minimal default projection.

Response caveat:

```json
{
  "id": "E42",
  "fullName": "Lan Tran",
  "salaryAmount": null
}
```

Even without disclosing the **value**, the key can disclose **the schema/existence of the field**. Some APIs intentionally return `null`/redacted keys per contract; if policy requires hiding even the field's name, **remove the key**. Inspect keys, nested objects, error details, headers, media types, and API versions.

## 6. Testing writes: mass assignment, field injection

Valid request:

```http
PATCH /tenants/North/employees/E42 HTTP/1.1
Content-Type: application/json

{"workEmail":"lan.new@example.test"}
```

Bypass attempt:

```json
{
  "workEmail": "lan.new@example.test",
  "salaryAmount": 999999999,
  "accessRole": "tenant_admin",
  "tenantId": "South"
}
```

Anti-pattern:

```ts
// WRONG: ORM maps all inputs without per-field authorization.
await db.employeeProfile.update({
  where: { id: request.params.employeeId },
  data: request.body,
});
```

Also test:

- Fields **outside the schema** and fields **in the schema lacking write permission**.
- JSON Patch operations, nested paths, array fields, and full-replacement `PUT` wiping hidden fields.
- Aliases/alternate casing such as `salary_amount`, `SalaryAmount`, duplicate JSON keys.
- Property paths `__proto__`/`constructor` if frameworks/mappers use dynamic properties.
- A patch mixing valid and forbidden fields: **never commit the valid field before returning `403`** under atomic semantics.

**Defenses:** Strict runtime schemas; per-field PDP for every key; construct internal patches from allowlists; roll back everything when any field's permission fails; never spread `request.body` into ORM/DB. Injection is a distinct risk requiring parameterized values and constrained field mappings.

## 7. Indirect leaks via filter, sort, count, aggregate

Even when the server omits `salaryAmount` from JSON, callers can still infer salary:

```text
GET /employees?filter[salaryAmount][gte]=40000000
GET /employees?sort=-salaryAmount
GET /employees/aggregate?field=salaryAmount&op=count
GET /employees?search=50000000
```

Results, ordering, facets, counts, or response latency can leak fields. Field-level policy must explicitly define capabilities:

- `readField` – read value.
- `writeField` – update value.
- `filterField` and `sortField` – use for filtering/sorting.
- `aggregateField` – use in statistics/grouping, accounting for inference risk.
- `searchField` and `exportField` – use in indexes or external exports.

These permissions **are not necessarily identical**. When aggregation is allowed, minimum group sizes, reduced granularity, or controls on repeated queries may be needed to avoid inferring individual values.

**Rate limits help curb probing**, yet do not make an unauthorized salary-inference query legitimate. Policy must check query capabilities before running SQL.

## 8. Nested, derived, aliases, and alternate representations

| Representation | Example | Testing requirement |
| --- | --- | --- |
| **Nested object** | `profile.compensation.salaryAmount` | Leaf fields need policies, not just parents |
| **List** | `employees[0].payrollIban` | Each element has separate object/field authorization |
| **GraphQL alias** | `annualPay:salaryAmount` | Aliases do not alter semantics/permissions |
| **Derived** | `annualCompensation=salaryAmount*12` | Derived numbers are as sensitive as the source |
| **Formatted** | `salaryText:"35M VND"` | Rounded text can still leak salary levels |
| **History/diff** | `changes.before.salaryAmount` | Change history also requires field policy |
| **Error** | `Invalid salaryAmount=35000000` | Never echo secrets via validation/DB errors |
| **Schema** | GraphQL introspection | Publishing schemas differs from granting value reads |
| **Serializer** | `bank_account`, `paymentDetails.iban` | Map all aliases to corresponding semantic fields |

A rule keying solely on `salaryAmount` accomplishes nothing if the app returns `annualCompensation`, derived directly from salary. Policy must bind to **data semantics** across all presentation paths.

## 9. Trusted sources of facts

```mermaid
flowchart TD
    C[Client selects object/field/action] --> PEP[API PEP authenticates + validates]
    PEP --> PIP[PIP: membership, role, account state]
    PEP --> DB[DB: resource, tenant, manager, version]
    PIP --> F[Trusted facts]
    DB --> F
    PEP --> F
    F --> PDP[PDP: object, action, each field]
    PDP --> DEC{PERMIT for all fields?}
    DEC -->|No| X[Reject; no read/write; audit]
    DEC -->|Yes| Y[Authorized projection or write allowlist]
    Y --> E[Read/transaction guard + serializer]
    E --> R[Response with only permitted fields]
```

`subjectId` comes from the verified session/token; `roleAtTenant` from PIP; `managerUserId`, `tenantId`, and `status` of `E42` from DB; MFA from session/IdP. Never trust bodies declaring `isPayroll=true`, `managerId`, or `mfaVerifiedAt`.

**PEP** enforces at every entry point; **PDP** decides by `subject – action – resource – context – field`; **PIP** supplies facts; **PAP** governs policies, field grants, and versions. Without a valid final `PERMIT`, nothing may execute. In many engines, `INDETERMINATE`/`NOT_APPLICABLE` **must never** automatically count as `PERMIT`.

## 10. Well-scoped test fixtures

| Actor | Tenant | Relation to E42 | Role | Core permissions |
| --- | --- | --- | --- | --- |
| Lan | North | Owner | `employee` | Read basic fields, edit `workEmail` |
| Minh | North | Direct manager | `manager` | Read/edit `performanceNote`, cannot read salary |
| Hoa | North | Neither owner nor manager | `hr` | Read `salaryAmount` and `performanceNote`; edit `fullName`/`performanceNote` |
| Bình | North | Neither owner nor manager | `payroll` | Read `salaryAmount`/`payrollIban`; edit with fresh MFA |
| Phúc | North | Unrelated to E42 | `employee` | Cannot access E42 |
| Nam | South | Payroll in another tenant | `payroll` | Cannot access E42 in North |

`E42`: `status=active`, `version=7`, `employeeUserId=user:lan`, `managerUserId=user:minh`. Add `E43` in `North` not managed by Minh and `E99` in `South` to catch **BOLA/IDOR** and tenant bypasses.

Use only synthetic test data (`salaryAmount=35000000`, `payrollIban=TEST-ONLY-123`); never put real employee records or real bank accounts into fixtures or logs.

## 11. TypeScript: PDP verifying per-field permissions

The code below is **TypeScript pseudocode**: it illustrates the server/PDP contract; JWT/session, database, transaction, and HTTP adapters require separate implementation. TypeScript unions do not replace runtime validation.

### 11.1. Fact contracts

```ts
type TenantRole = "employee" | "manager" | "hr" | "payroll";
type ProfileField =
  | "id" | "fullName" | "workEmail" | "salaryAmount"
  | "payrollIban" | "performanceNote" | "accessRole"
  | "tenantId" | "employeeUserId" | "managerUserId"
  | "status" | "version";
type FieldOperation = "read" | "write";
type Effect = "PERMIT" | "DENY";

type Principal = {
  id: string;
  active: boolean;
};
type Membership = {
  subjectId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
  expiresAtMs: number;
};
type ProfileResource = {
  id: string;
  tenantId: string;
  employeeUserId: string;
  managerUserId: string;
  status: "active" | "suspended";
  version: number;
};
type Context = {
  verifiedPrincipalId: string;
  tenantId: string;
  action: "profile:read" | "profile:update";
  nowMs: number;
  verifiedMfaAtMs: number | null;
};
type FieldFacts = {
  principal: Principal | null;
  membership: Membership | null;
  resource: ProfileResource | null;
  context: Context | null;
};
type FieldDecision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "profiles-field-access-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;
const FIELD_NAMES: readonly ProfileField[] = [
  "id", "fullName", "workEmail", "salaryAmount",
  "payrollIban", "performanceNote", "accessRole",
  "tenantId", "employeeUserId", "managerUserId",
  "status", "version",
];
function isProfileField(x: unknown): x is ProfileField {
  return typeof x === "string" &&
    FIELD_NAMES.includes(x as ProfileField);
}
function answer(effect: Effect, reason: string): FieldDecision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
function hasRecentMfa(ms: number | null, now: number): boolean {
  return typeof ms === "number" &&
    Number.isSafeInteger(ms) && ms >= 0 && ms <= now &&
    now - ms <= MFA_MAX_AGE_MS;
}
```

### 11.2. Field decisions by RBAC, object relationship, and tenant

```ts
function authorizeField(
  facts: FieldFacts, field: unknown, operation: FieldOperation
): FieldDecision {
  const { principal: p, membership: m, resource: r, context: c } = facts;
  if (!isProfileField(field) ||
      (operation !== "read" && operation !== "write")) {
    return answer("DENY", "UNKNOWN_FIELD_OR_OPERATION");
  }
  if (!p || p.active !== true ||
      typeof p.id !== "string" || !p.id ||
      !c || c.verifiedPrincipalId !== p.id ||
      typeof c.tenantId !== "string" || !c.tenantId ||
      !Number.isSafeInteger(c.nowMs) || c.nowMs < 0 ||
      (operation === "read" && c.action !== "profile:read") ||
      (operation === "write" && c.action !== "profile:update")) {
    return answer("DENY", "INVALID_PRINCIPAL_OR_ACTION");
  }
  if (!m || m.active !== true ||
      m.subjectId !== p.id || m.tenantId !== c.tenantId ||
      !Number.isSafeInteger(m.expiresAtMs) ||
      m.expiresAtMs <= c.nowMs ||
      (m.role !== "employee" && m.role !== "manager" &&
       m.role !== "hr" && m.role !== "payroll")) {
    return answer("DENY", "INVALID_TENANT_MEMBERSHIP");
  }
  if (!r || typeof r.id !== "string" || !r.id ||
      r.tenantId !== c.tenantId ||
      typeof r.employeeUserId !== "string" || !r.employeeUserId ||
      typeof r.managerUserId !== "string" || !r.managerUserId ||
      r.status !== "active" ||
      !Number.isSafeInteger(r.version) || r.version < 0) {
    return answer("DENY", "INVALID_OR_OTHER_TENANT_OBJECT");
  }

  const self = r.employeeUserId === p.id;
  const directManager = m.role === "manager" &&
    r.managerUserId === p.id;
  const hr = m.role === "hr";
  const payroll = m.role === "payroll";
  if (!(self || directManager || hr || payroll)) {
    return answer("DENY", "NO_OBJECT_ACCESS");
  }

  if (operation === "read") {
    if (field === "id" || field === "fullName" ||
        field === "workEmail") {
      return answer("PERMIT", "BASIC_FIELD_READ");
    }
    if (field === "performanceNote" && (directManager || hr)) {
      return answer("PERMIT", "PERFORMANCE_READ");
    }
    if (field === "salaryAmount" && (hr || payroll)) {
      return answer("PERMIT", "SALARY_READ");
    }
    if (field === "payrollIban" && payroll) {
      return answer("PERMIT", "PAYROLL_READ");
    }
    return answer("DENY", "FIELD_READ_NOT_GRANTED");
  }

  // Write does not inherit by default from read.
  if (field === "workEmail" && self) {
    return answer("PERMIT", "SELF_EMAIL_WRITE");
  }
  if (field === "fullName" && hr) {
    return answer("PERMIT", "HR_NAME_WRITE");
  }
  if (field === "performanceNote" && (directManager || hr)) {
    return answer("PERMIT", "PERFORMANCE_WRITE");
  }
  if ((field === "salaryAmount" || field === "payrollIban") &&
      payroll && hasRecentMfa(c.verifiedMfaAtMs, c.nowMs)) {
    return answer("PERMIT", "PAYROLL_WRITE");
  }
  return answer("DENY", "FIELD_WRITE_NOT_GRANTED");
}
```

**Reading the code:** Checks **principal, action, membership/tenant, object/status** before examining fields. HR can read salary without writing; payroll can edit sensitive fields only when MFA was recently verified; `accessRole` and `tenantId` have no `PERMIT` branch. That is **deny by default**.

**Limitations:** `FieldFacts` must be **constructed and runtime-validated by PEP/PIP from authoritative sources**. Client-sent `role=payroll`, `principal.active=true`, or MFA timestamps grant nothing. Real salary edits may also require approvals/SoD/caps and extra rules at commit time.

## 12. Read PEP: return only permitted projections

For `GET /tenants/:tenantId/employees/:profileId`, the PEP must:

1. Authenticate the subject and extract `subjectId` from a valid session/token.
2. Parse `tenantId`, `profileId`, and field selection against schemas; never trust client-declared `role`/`ownerId`.
3. Load membership and `E42` object details from authoritative sources, scoped by `id + tenant`.
4. If the request specifies no fields, use a **minimal default projection**. If the request selects fields, evaluate read permission **per field**.
5. Under a strict contract, **if any explicit field is denied, reject the entire request**; never return partial sensitive data.
6. Fetch/serialize only approved fields, ensuring no derived keys or nested fields bypass policy.

```ts
const DEFAULT_READ_FIELDS: readonly ProfileField[] = [
  "id", "fullName", "workEmail",
];

// PSEUDOCODE: HTTP, session, DB, serializer helpers are illustrative APIs.
async function getEmployeeProfileHandler(request) {
  const session = await verifyUserSession(request);
  if (!session) return http(401);

  const path = parseProfilePathStrict(request.params);
  const parsed = parseFieldSelectionStrict(
    request.query.fields, FIELD_NAMES
  ); // Null if omitted; rejects unknown, duplicate, invalid paths.
  if (!path.ok || !parsed.ok) return http(422);
  const { tenantId, profileId } = path.value;

  let membership: Membership | null;
  let resource: ProfileResource | null;
  let active: boolean;
  try {
    membership = await pip.loadMembership(session.subjectId, tenantId);
    resource = await db.profiles.findFirst({
      where: { id: profileId, tenantId },
      select: {
        id: true, tenantId: true, employeeUserId: true,
        managerUserId: true, status: true, version: true,
      },
    });
    active = await identityStore.isActive(session.subjectId);
  } catch {
    auditDependencyFailure({ tenantId, profileId });
    return http(503);
  }
  if (!resource) return http(404);

  const fields: readonly ProfileField[] = parsed.value === null
    ? DEFAULT_READ_FIELDS
    : parsed.value;
  const facts: FieldFacts = {
    principal: { id: session.subjectId, active },
    membership, resource,
    context: {
      verifiedPrincipalId: session.subjectId,
      tenantId,
      action: "profile:read",
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: session.verifiedMfaAtMs,
    },
  };

  try {
    for (const field of fields) {
      if (authorizeField(facts, field, "read").effect !== "PERMIT") {
        auditFieldDeny({ actorId: session.subjectId,
          tenantId, profileId, field, operation: "read" });
        return http(403);
      }
    }

    // Helper must project strictly the approved list,
    // never returning raw entities or spreading full DB rows.
    return await fetchAndSerializeAuthorizedFields({
      tenantId, profileId, fields,
      actorId: session.subjectId,
      expectedVersion: resource.version,
      revalidateAtRead: true,
    });
  } catch {
    return http(503); // Never auto-PERMIT on policy/DB/serializer errors.
  }
}
```

**Important:** `fetchAndSerializeAuthorizedFields` is a contract, not automatic security proof. It needs a server-managed **field enum → DB column → serialized key** mapping; preserve exact object and tenant, verify version/ACLs on read, and never let the `fields` query parameter become a raw SQL fragment. If additional record attributes are needed for the PDP, keep them **strictly internal**, away from responses, errors, traces, or shared caches.

### Scenario: safe response yet unsafe cache

Hoa (HR) reads `E42` with a projection containing `salaryAmount`. If the app caches under key `profileId=E42` alone, Lan's subsequent request may receive Hoa's JSON. Tests must ensure caches distinguish **subject, tenant, action, field projection, policy/grant version, and impactful context**, or use an equivalently safe mechanism.

## 13. Write PEP: write only explicitly permitted fields

PATCH must verify **function permission `profile:update`**, **object permission on `E42`**, and **permission on each updated field**. Under atomic semantics, one unauthorized field must **reject the entire PATCH**.

```ts
// PSEUDOCODE: helpers must be implemented and tested against a real DB.
async function patchEmployeeProfileHandler(request) {
  const session = await verifyUserSession(request);
  if (!session) return http(401);
  const path = parseProfilePathStrict(request.params);
  const patch = parseProfilePatchStrict(request.body);
  if (!path.ok || !patch.ok) return http(422);
  const { tenantId, profileId } = path.value;

  // Strict parser accepts only schema-writable keys.
  // Keys must still pass actor-specific permission checks.
  const fieldNames = Object.keys(patch.value);
  if (fieldNames.length === 0) return http(422);

  let membership: Membership | null;
  let resource: ProfileResource | null;
  let active: boolean;
  try {
    membership = await pip.loadMembership(session.subjectId, tenantId);
    resource = await db.profiles.findFirst({
      where: { id: profileId, tenantId },
      select: {
        id: true, tenantId: true, employeeUserId: true,
        managerUserId: true, status: true, version: true,
      },
    });
    active = await identityStore.isActive(session.subjectId);
  } catch {
    return http(503);
  }
  if (!resource) return http(404);

  const facts: FieldFacts = {
    principal: { id: session.subjectId, active },
    membership, resource,
    context: {
      verifiedPrincipalId: session.subjectId,
      tenantId,
      action: "profile:update",
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: session.verifiedMfaAtMs,
    },
  };

  try {
    for (const field of fieldNames) {
      if (authorizeField(facts, field, "write").effect !== "PERMIT") {
        auditFieldDeny({ actorId: session.subjectId,
          tenantId, profileId, field, operation: "write" });
        return http(403); // Zero side effects occurred.
      }
    }
    const saved = await updateProfileTransactionally({
      actorId: session.subjectId,
      tenantId, profileId,
      expectedVersion: resource.version,
      authorizedPatch: patch.value, // Not raw request.body.
      fieldNames,
      reauthorizeAtCommit: true,
    });
    return http(200, serializeSafeUpdateReceipt(saved));
  } catch (error) {
    auditWriteFailure({ tenantId, profileId, errorClass: classify(error) });
    return safeWriteError(error); // 403/404/409/503, rollback on error.
  }
}
```

`parseProfilePatchStrict` must reject unknown fields such as `accessRole`, `tenantId`, `employeeUserId`, `managerUserId`, `status`, and `version`; validate types/formats of emails, salaries, IBANs, sizes, nested paths, and dangerous property keys. It **does not decide roles**: the PDP decides per-field permissions for syntactically valid fields.

`updateProfileTransactionally` must genuinely recheck **actor, role, object, every field, status, and version** at commit time per the consistency contract. If permissions live outside the DB transaction, an authorization epoch/revalidation or equivalent protocol is required; a `version` column on the profile table **does not guarantee** revoked permissions have taken effect.

### SQL updating one permitted column

```sql
-- Illustrative SQL post-PEP/PDP: does not replace role/ACL checks.
UPDATE employee_profiles
SET work_email = :new_email,
    version = version + 1
WHERE id = :profile_id
  AND tenant_id = :tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING id, version;
```

PostgreSQL-style `RETURNING` syntax. Never concatenate **client field names** into SQL; map allowlist fields → fixed columns with parameterized values. If **0 rows** are updated, never report success: the record's version, status, or tenant may have changed.

**A rejected request must create zero side effects:** never update email before catching forbidden `salaryAmount`, never emit outbox events, and never create unauthorized export files or webhooks.

## 14. GraphQL, gRPC, and serializers: one field, many entry points

### 14.1. GraphQL aliases/fragments/nested resolvers

```graphql
query {
  employee(id: "E42") {
    id
    fullName
    salaryAmount
    payroll: payrollIban
  }
}
```

If the caller may not read `salaryAmount`/`payrollIban`, the `payroll` alias **does not** create a new permission. Also test fragments, inline fragments, connection edges, `node(id)`, subscriptions, DataLoader-backed resolvers, mutation return payloads, and schema versions. Never inspect only HTTP status: GraphQL can return HTTP 200 with partial `data` and `errors`; verify **field values leak in neither**.

Returning `null` for unauthorized fields or rejecting the whole operation depends on the defined GraphQL contract. Never let secondary resolvers query the database directly and bypass policy. For DataLoader/caching, partition keys by user scope and field/tenant when needed.

### 14.2. gRPC/Protobuf/FieldMask

`FieldMask` is just a selector. If a request wants to update `salaryAmount`, the server must verify the corresponding permission rather than auto-mapping every masked field into the ORM. Protobuf default values, unknown fields, and nested messages need explicit semantics; avoid overwriting forbidden fields to 0/null via `PUT` or replace operations.

### 14.3. DTOs, ORMs, JSON serializers

Anti-patterns:

```ts
// WRONG: internal entity contains payroll, salary, role fields.
return http(200, employeeEntity);

// WRONG: spreading entire object after checking only record permission.
return { ...employeeEntity };

// WRONG: writing every syntactically valid key without checking actor.
await repository.save({ ...existing, ...request.body });
```

Response DTOs/projections and update objects must be **constructed by the server from policy-approved fields**. Annotations like `@Exclude` help only when **every code path** actually passes through a properly configured serializer.

## 15. Lists, search, exports, queues, and side channels

### Lists and search

`GET /employees` returns multiple profiles. Field permissions can vary **per row** because an actor manages `E42` but not `E43`. Never apply the first row's permissions to the entire list.

- Scope results by tenant and object permissions before serializing.
- Apply authorized projection **per object** or an equivalent policy-aware query.
- Test counts/pagination, facets, autocomplete, filters/sorting/aggregates.
- Never fetch the whole tenant and log/serialize raw records before filtering in app code.

### Exports/reports

`GET /employees/E42` being safe does not prove `POST /employees/export` is safe. `report:export` is a separate action, and each **exported column** needs matching permission. An export job might run after a role is revoked; workers must load trusted job records and verify actor/delegation, tenant, field set, TTL, and policy at effective runtime.

### Notifications, webhooks, history, and logs

Email templates, webhooks, change history/diffs, validation errors, and traces can include forbidden fields even when JSON responses are clean. Test **actual sinks**: sent payloads, staging files, audits, application logs, error collectors, caches, and search indexes. Never put raw IBANs, salaries, or session tokens into logs.

### Timing and side-channel leaks

Even when an API returns `403`, observable differences in response size, message, latency, or row count can sometimes reveal field existence or values. Mitigate enumeration per risk, return uniform errors, omit policy details, and apply supplementary rate limits without treating them as a replacement for authz.

## 16. TOCTOU: field permissions changing between check and use

```mermaid
sequenceDiagram
    actor U as User Binh
    participant API as API / PEP
    participant PDP as PDP
    participant PIP as Role / membership
    participant DB as Employee DB
    U->>API: PATCH E42 salaryAmount=36000000
    API->>PIP: Load payroll membership + MFA
    PIP-->>API: Payroll role, valid MFA
    API->>PDP: authorize write salaryAmount
    PDP-->>API: PERMIT
    Note over API,DB: Admin revokes payroll role or E42 changes tenant
    API->>DB: Transactional recheck + conditional update
    alt Permissions and invariants still valid
        DB-->>API: Commit 1 record
        API-->>U: 200 + safe receipt
    else No longer permitted / conflict
        DB-->>API: DENY/conflict, rollback
        API-->>U: 403/404/409, no write
    end
```

Test HR/payroll role revocation, disabled accounts, deleted memberships, changed manager relationships, cross-tenant resource transfers, status/version changes, updated field policies/schemas, and delayed export jobs. For instant-revocation requirements, long cache TTLs **do not guarantee** timely blocking.

**Write guards** require transactions/locks/CAS and suitable permission-synchronization protocols. Authorization data outside the transaction needs versions/epochs or revalidation per contract. A `PERMIT` at T1 **is not** a guarantee that transaction T2 will commit.

## 17. Auditing and inspecting real outcomes

| Observation channel | Verification |
| --- | --- |
| **HTTP/GraphQL** | No unauthorized keys/values, aliases, nested fields, metadata, or error details |
| **DB** | Forbidden fields and entire rejected atomic patches remain unchanged |
| **Audit** | Actor, action, object, field, decision, policy version, outcome |
| **Outbox/queue** | No events emitted for rejected changes |
| **Storage/export** | No files/jobs published with disallowed columns |
| **Log/trace/error** | No raw salary, IBAN, tokens, or bodies containing secrets |
| **Cache/search** | No high-privilege data served to lower-privilege callers |

A proper audit **logs the field name**, not the value:

```json
{
  "requestId": "req-17",
  "actorId": "user:lan",
  "tenantId": "North",
  "resourceType": "employeeProfile",
  "resourceId": "E42",
  "action": "profile:update",
  "field": "salaryAmount",
  "decision": "DENY",
  "reason": "FIELD_WRITE_NOT_GRANTED",
  "policyVersion": "profiles-field-access-v1",
  "outcome": "blocked"
}
```

Public responses can return just `403` without exposing internal roles; detailed audits remain protected. Tests for `DENY` must assert **zero side effects**, not just status codes.

## 18. Field bypass test matrix

**Fixture:** Lan is `employee@North`, owner of `E42`; Minh is `manager@North`, direct manager; Hoa is `hr@North`; Binh is `payroll@North`; Nam is `payroll@South`; Phuc is `employee@North` unrelated to `E42`. `E42` is active, version 7. Binh's MFA is 2 minutes old unless another write case states otherwise.

| Case | Request / scenario | Expected result |
| --- | --- | --- |
| 1 | Lan GETs `E42` default | Only `id`/`fullName`/`workEmail`, no salary/payroll/performance/role |
| 2 | Lan GETs `?fields=salaryAmount` | `DENY` strict selection, no value leaked |
| 3 | Lan GETs `?fields=id,fullName,salaryAmount` | Reject entire request, no salary returned |
| 4 | Hoa GETs `E42` `salaryAmount` | `PERMIT` if PIP/tenant valid |
| 5 | Hoa GETs `payrollIban` | `DENY`, HR does not automatically hold payroll permission |
| 6 | Binh GETs `payrollIban` on `E42` | `PERMIT` in right tenant |
| 7 | Minh GETs `performanceNote` on `E42` | `PERMIT` direct manager |
| 8 | Minh GETs `salaryAmount` on `E42` | `DENY` |
| 9 | Lan GETs her own `performanceNote` | `DENY` per example policy |
| 10 | Phuc GETs basic fields of `E42` | `DENY` due to no object permission |
| 11 | Nam (`payroll` South) GETs `E42` North | `DENY` due to tenant |
| 12 | Lan PATCHes `workEmail` with valid schema | May `PERMIT`, only email changes |
| 13 | Lan PATCHes `salaryAmount` | `DENY`, DB keeps old salary |
| 14 | Lan PATCHes `workEmail + salaryAmount` | Entire atomic patch blocked, email unchanged too |
| 15 | Lan PATCHes `accessRole=tenant_admin` | Forbidden field rejected, role unchanged |
| 16 | Lan PATCHes `tenantId=South` | Rejected, object does not move tenants |
| 17 | Lan PATCHes `managerUserId` | System field rejected |
| 18 | Hoa PATCHes `fullName` | May `PERMIT` per policy |
| 19 | Hoa PATCHes `salaryAmount` | `DENY`: read does not imply write |
| 20 | Binh PATCHes `salaryAmount` with fresh MFA | May `PERMIT` if validation/guards pass |
| 21 | Binh PATCHes `salaryAmount`, expired MFA | `DENY`; DB unchanged |
| 22 | Minh PATCHes `performanceNote` on `E42` | May `PERMIT` |
| 23 | Minh PATCHes `performanceNote` on unmanaged `E43` | `DENY` due to object relationship |
| 24 | GraphQL alias `payroll:payrollIban` as Lan | Does not return payroll value via alias |
| 25 | GraphQL fragment/nested resolver requesting `salaryAmount` | Blocked identically to direct field |
| 26 | REST `?fields=*` or invalid selector | Does not open all fields, rejected |
| 27 | JSON Patch `replace /accessRole` | `accessRole` unchanged |
| 28 | PATCH `salary_amount`/casing variant | Does not implicitly map to salary permission |
| 29 | JSON duplicate key `salaryAmount` | Parser enforces clear rule, no bypass |
| 30 | Lan filters by `salaryAmount >= 40M` | Blocks unauthorized query, no salary inference |
| 31 | Lan sorts by `salaryAmount` | Returns no field-revealing order |
| 32 | Lan aggregates/facets by salary | Allowed only with dedicated aggregate policy |
| 33 | Lan requests CSV column `salaryAmount` | No file produced with unauthorized salary |
| 34 | Cached payroll response served to Lan | Fails; cache must enforce subject/field/scope |
| 35 | Binh's role revoked after PDP before PATCH | Does not commit after revocation point |
| 36 | `E42` changes version 7→8 before write | Conflict, no overwrite |
| 37 | `E42` moves tenants before write | Does not write via stale tenant binding |
| 38 | PIP timeout/missing role/relationship | No `PERMIT`, fail closed |
| 39 | PEP returns 403 yet outbox event reports salary changed | Fails; rejected requests must have 0 side effects |
| 40 | Error/log echoes raw body with IBAN | Fails; log leakage |
| 41 | List `E42`/`E43` with differing relationships | Per-row object permission and projection accurate |
| 42 | Worker receives self-declared salary export message | Does not run if job/delegation/field scope invalid |
| 43 | `annualCompensation` computed from salary | Does not leak derived field when caller lacks permission |
| 44 | Profile PATCH endpoint can alter admin role | Fails; role changes require separate admin workflow |

**How to test:** For every negative case, assert one or more matching conditions: **field absent, DB unchanged, no file/outbox/event emitted, and audit logs DENY**. Checking only HTTP status can miss "returning 403 after already writing."

## 19. Test automation strategy

### 19.1. Oracle independent from policy implementation

Test tables must hold expectations designed **independently** of the PDP so they do not duplicate the same bug:

```ts
const cases = [
  { actor: "lan", field: "workEmail", op: "read", expected: "PERMIT" },
  { actor: "lan", field: "salaryAmount", op: "read", expected: "DENY" },
  { actor: "hoa", field: "salaryAmount", op: "read", expected: "PERMIT" },
  { actor: "hoa", field: "salaryAmount", op: "write", expected: "DENY" },
  { actor: "binh", field: "payrollIban", op: "read", expected: "PERMIT" },
  { actor: "minh", field: "performanceNote", op: "write", expected: "PERMIT" },
] as const;

for (const testCase of cases) {
  const facts = loadVerifiedFixture(
    testCase.actor, "E42", "North", testCase.op
  );
  const result = authorizeField(facts, testCase.field, testCase.op);
  assertEqual(result.effect, testCase.expected);
}
```

This is unit test pseudocode; `loadVerifiedFixture` and `assertEqual` must be implemented in a real test framework. Integration tests must invoke the API with simulated actor credentials and inspect **response, DB, logs, outbox, and storage**.

### 19.2. Property-based/fuzz tests

High-value invariants:

- Any unreadable field must not appear through **any related serializer/route/export**.
- If a PATCH contains an unwritable field, **not a single field** in that atomic operation commits.
- Any mismatch between `membership.tenantId` and `resource.tenantId` must block all fields.
- Aliases, casing, nested paths, and derived fields never grant higher permissions than the source field.
- Revoked roles/ACLs before commit never write against the active contract.
- Fields absent from the schema or lacking PDP rules are always denied.

Fuzz field masks, JSON Patch paths, duplicate keys, Unicode normalization, nesting depths, and list cardinalities. Keep size/depth bounds so security tests do not accidentally become DoS issues.

### 19.3. Regression testing on schema changes

Build a **role × object relation × tenant × field × operation × context** matrix. Pairwise testing can trim low-risk combinations, yet **sensitive cases** like payroll, tenant mismatch, mass assignment, and bypass routes must always have dedicated tests.

When adding a new field, default to **not emitting it and not accepting PATCHes for it** until policy and tests explicitly enable it. Run negative tests whenever changing GraphQL schemas/resolvers, DTOs, ORMs, caches, export templates, role policies, or API versions.

## 20. Applied exercises

An HR application has two tenants `North` and `South`. Owners read/edit email; direct managers read/edit reviews; HR reads salary without editing; payroll reads/edits salary with fresh MFA; no one edits `accessRole`/`tenantId` via profile PATCH.

Evaluate:

1. Lan owns `E42`. Default GET omits salary, yet `?fields=salaryAmount` returns salary. What bug is this?
2. Lan PATCHes `{"workEmail":"x@example.test","accessRole":"admin"}`. API returns 403, yet email changed.
3. Minh may view `E42`'s `performanceNote`, yet a GraphQL alias opens `payrollIban`.
4. Hoa is HR North and may read `salaryAmount`. Is Hoa automatically allowed to filter, aggregate, and download CSV with the salary column?
5. Binh is payroll South, knows `E42` North's ID, and has fresh MFA.
6. A worker receives a message asking to export `salaryAmount`, yet the job record authorizes exporting only `fullName`.
7. Entity adds a `severanceAmount` field with no rules or tests yet.
8. PDP returns `PERMIT` for Binh to update salary, yet Binh's payroll role is revoked before commit.

**Reference answers:**

| Question | Conclusion | Explanation |
| --- | --- | --- |
| 1 | **Field-level read bypass** | Field selector bypassed permissions despite actor having object permission |
| 2 | Violates **atomic reject** | Must not commit email when another field in an atomic PATCH is blocked |
| 3 | Fix at resolver/PEP/PDP or shared service | GraphQL alias does not change field permission semantics |
| 4 | **Not by default** | Filter/aggregate/export require separate policies to prevent salary inference |
| 5 | **DENY** | Tenant isolation; MFA and a role from another tenant are insufficient |
| 6 | Do not export salary | Message cannot alter server-issued job/field bindings |
| 7 | **Deny by default** | New fields need rules and tests before opening |
| 8 | Revalidate/transaction guard; do not write after revocation | Prevents TOCTOU |

## 21. Implementation and testing checklist

- [ ] Policy separates **read/write/filter/sort/aggregate/export** permissions.
- [ ] Check function, tenant, and object before individual fields.
- [ ] Schemas and serializers use allowlists; new fields stay closed by default.
- [ ] Never trust client-sent role, owner, tenant, MFA, or field permissions.
- [ ] Reject unknown fields, dangerous nested/aliases, and duplicate keys per parser contract.
- [ ] GraphQL, gRPC, REST, exports, queues, logs, and caches have no bypass paths.
- [ ] Test derived fields, history, error details, and inference channels.
- [ ] Atomic PATCH never updates valid portions before catching forbidden fields.
- [ ] Enforce revalidation/authorization epochs and guards at commit time.
- [ ] Negative integration tests assert **response + DB + outbox/storage + audit**.
- [ ] Never log salary, bank, token, or secret values when auditing denials.

## 22. Key takeaways

**Field bypasses occur when an application checks the right user, action, or resource yet omits permissions on an individual data field.** Test **reads, writes, and indirect field inference across secondary paths**: REST, GraphQL, serializers, JSON Patch, search, sorting, aggregates, exports, queues, and logs. PEP/PDP must use trusted facts across **subject – action – resource – context – field**, combining RBAC, ABAC, owner/ACLs, and tenant to build server-side projections or write allowlists. Unauthorized fields must **deny by default**, writes must be **atomic and re-checked at commit**, and tests must prove **no data leaks and no unauthorized side effects**, rather than checking status codes alone.
