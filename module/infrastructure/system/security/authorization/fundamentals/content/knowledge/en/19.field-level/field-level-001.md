# Field-level authorization: authorization down to individual data fields

An HR application exposes the API `GET /tenants/A/employees/E-17`. A manager is allowed to view employee record E-17 to assign work. However, the same record contains `displayName`, `workEmail`, `salaryMinor`, `bankAccountLast4`, and `managerNotes`. If the API only checks "does this person have the `employee.read` permission on E-17" and then returns **the entire record**, the manager can also view salary and account details intended solely for the payroll department.

The opposite flaw appears in an update API: a user is permitted to edit notes but sends additional `salaryMinor`, `tenantId`, or `role` fields in the JSON. If the server uses `Object.assign(employee, request.body)` or a direct ORM update with the body, the permission to edit one field can turn into permission to modify the entire record.

**Field-level authorization** is the mechanism that decides **who is allowed to read, write, search, filter, export, or use each specific field of a resource**, within the context of subject, action, resource, and policy conditions. This control is a complementary layer to **object-level authorization** and **tenant isolation**, not a replacement for them.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, the goal is to master subject–action–resource–context permissions, combining RBAC/ABAC and server-side enforcement; this lesson dives into a data unit smaller than a resource: **the field**.

## 1. What is field-level authorization?

Suppose the system stores an employee:

```json
{
  "id": "E-17",
  "tenantId": "tenant-A",
  "teamId": "finance",
  "displayName": "Lan",
  "workEmail": "lan@example.test",
  "salaryMinor": 58000000,
  "bankAccountLast4": "1234",
  "managerNotes": "Assigned to project P-10",
  "status": "active",
  "version": 8
}
```

`salaryMinor` here is an example of **an amount in the currency's smallest unit**; the field name is purely for technical illustration, not a real payroll calculation contract. Even if a user is permitted to open record E-17, fields may still follow different policies:

| Field | Regular viewer | In-scope manager | In-scope payroll | Illustrative write permission |
| --- | --- | --- | --- | --- |
| `id` | Readable when authorized on the record | Readable | Readable | Not editable via general API |
| `displayName` | Readable | Readable | Readable | Separate identity update flow |
| `workEmail` | Readable | Readable | Readable | Separate identity update flow |
| `managerNotes` | No | Readable | Not readable by default | Manager can edit if record is active |
| `salaryMinor` | No | No | Readable | Payroll can edit if conditions are met |
| `bankAccountLast4` | No | No | Readable | Updated only via controlled account flow |
| `tenantId`, `teamId`, `status`, `version` | Not returned automatically | Used internally during checks | Used internally during checks | Not directly editable via general PATCH |

This is an **example policy**, not a standard HR permission catalog for every organization. In practice, banking or financial information may require even stricter controls.

### Three decision layers that must all succeed

1. **Record-level / object-level:** Does the subject have `employee.read` or `employee.update` permission on **the specific E-17**, within the right tenant and assigned scope?
2. **Field-level:** For that action, does the subject have permission for `salaryMinor`, `managerNotes`, or another field of E-17?
3. **Contextual / ABAC:** Is the resource active, does the data have an appropriate sensitivity level, is MFA or a separate approval workflow required, and are masking/audit obligations satisfied?

Having access to **a record** does not automatically grant access to **every field**. Having permission to read a field also does not automatically grant permission to write that field.

## 2. Types of permissions at the field level

Field-level authorization is often thought of as "hiding sensitive fields," but its actual scope is broader.

| Action | Example | Risk if control is omitted |
| --- | --- | --- |
| **Read / reveal** | Returning `salaryMinor` in JSON | Leaking confidential value |
| **Update / write** | Editing `salaryMinor`, `managerNotes` | Privilege escalation or unauthorized data modification |
| **Create / initialize** | Client sends `ownerId` when creating an employee | Spoofing owner/tenant from the start |
| **Filter** | `GET /employees?salaryMin=...` | Inferring salary even though response omits the field |
| **Sort** | `ORDER BY salaryMinor` | Inferring relative ordering of sensitive values |
| **Search** | Searching content inside `managerNotes` | Leaking existence, keywords, or snippets |
| **Aggregate** | Returning `AVG(salaryMinor)` or conditional `COUNT` | Leaking information via inference results |
| **Export / download** | Exporting CSV/PDF containing UI-hidden fields | Bypassing field policy through another path |
| **Audit / logging** | Writing the entire body to logs | Creating copies of sensitive data in logs |
| **Share / delegate** | Granting others permission to view a field | Expanding data audience beyond intent |

A general permission like `employee.read` needs to be **specialized per field** in policy. Depending on the product, there may be actions such as `employee.salary.read` and `employee.salary.update`; or the `employee.read` action is kept while adding a `field=salaryMinor` parameter to the decision. Both are valid if semantics are defined and enforced consistently.

### Field paths and nested data

A field can be a path inside a JSON structure:

```text
employee.address.city
employee.emergencyContact.phone
employee.compensation.baseSalary
employee.compensation.bonus
employee.documents[*].classification
```

You must not check only the top-level `compensation` field and then allow reading/editing every key inside if child fields have different sensitivity levels. For arrays, you must combine **per-element permissions** and **per-field permissions within each element**.

## 3. Distinguishing field visibility, masking, and authorization

These techniques are related but solve different problems:

| Technique | Example | Role |
| --- | --- | --- |
| **Authorization** | Manager is not allowed to read `salaryMinor` | Decides whether there is **permission** on the field |
| **Projection / omit** | Response does not contain the `salaryMinor` key | Enforces the decision not to emit the field |
| **Masking / redaction** | `bankAccount=****1234` | Emits only the portion of information permitted by policy |
| **Encryption** | Storing account numbers encrypted | Protects data at rest/in transit; **does not decide view permission** |
| **Tokenization** | Replacing sensitive values with reference tokens | Reduces raw data stored/transmitted across services |
| **Frontend hiding** | UI does not render salary | Purely UX; **does not prevent client from reading response** |

Example of a correct response for a manager:

```json
{
  "id": "E-17",
  "displayName": "Lan",
  "workEmail": "lan@example.test",
  "managerNotes": "Assigned to project P-10"
}
```

An **incorrect** response returns the entire JSON and uses CSS or JavaScript to hide `salaryMinor`. The data has already reached the browser and can be inspected in the Network tab, extensions, or other scripts.

### Omit, null, or masked?

A denied field can be handled in several ways depending on the API contract:

- **Omit:** do not return the key; suitable when you do not want to disclose the field's value or existence.
- **Masked:** return a reduced-sensitivity form, such as the last four digits, **only when policy permits** viewing that representation.
- **`null`:** can mean "no value" or "not permitted to view"; avoid causing confusion or leaking internal state.
- **Error:** when the client explicitly requests an unauthorized field, return `403` or a controlled field error instead of silently returning incomplete data.

There should be different conventions for **default projection** and **requests explicitly listing specific fields**. For example, a default GET returns only permitted fields, whereas a query `?fields=id,salaryMinor` returns an error if the caller lacks salary permission, **rather than silently returning a subset that could be misinterpreted**.

Do not automatically return `null` for a blocked field if `null` has the business meaning "not yet entered," and do not treat a masked value as proof that the user has permission to read the full value.

## 4. Combining RBAC, ABAC, and object-level at the field level

A field-level policy can be expressed as:

```text
ALLOW subject to read employee.salaryMinor when:
  subject is authenticated and membership is active
  AND subject.tenantId == employee.tenantId
  AND subject has employee.read permission on E-17
  AND subject belongs to the scope of assigned records
  AND role == payroll
  AND field == salaryMinor
  AND required context/obligations are satisfied

Otherwise: do not emit salaryMinor.
```

Distinction examples:

| Subject | Resource | Action/field | Result |
| --- | --- | --- | --- |
| Viewer in Finance/A team | E-17 in Finance/A | `employee.read / displayName` | ALLOW |
| Viewer in Finance/A | E-17 | `employee.read / salaryMinor` | DENY field |
| Manager in Finance/A | E-17 | `employee.read / managerNotes` | ALLOW |
| Manager in Finance/A | E-17 | `employee.update / salaryMinor` | DENY field |
| Payroll assigned E-17/A | E-17 | `employee.read / salaryMinor` | ALLOW |
| Payroll assigned E-17/A | E-17 | `employee.update / managerNotes` | DENY field |
| Payroll in tenant B | E-17/A | `employee.read / salaryMinor` | DENY entire record |
| Manager A | Out-of-scope E-99 | `employee.read / displayName` | DENY entire record |

**Field permissions do not bypass record boundaries.** Even when the payroll role has permission to read `salaryMinor`, it must still be verified that E-17 belongs to the right tenant and the scope managed by that payroll user.

In some models, field permissions can be granted directly per object (e.g., an auditor may view E-17's `taxId` for a limited time). In that case, the permission must be bound to **the exact subject, field, action, resource, tenant, and time limit**, rather than becoming a permission across all records.

### Context-based decisions

ABAC can restrict fields based on:

- Sensitivity or `field.classification` label;
- Record status `employee.status`;
- Department, team, ownership, or assignment relationship;
- Action `read`, `update`, `export`;
- MFA/step-up, approved purpose, grant expiration;
- Export channel and watermark/audit obligations;
- Role of the field in the business workflow.

Note: **sensitivity is only one condition**. High clearance does not automatically grant permission to read every field. Role, tenant, scope, and action must still be permitted.

## 5. Policy decision point and enforcement point model

The **Policy Decision Point (PDP)** decides which actions a subject may perform on a resource/field. The server-side **Policy Enforcement Point (PEP)** must enforce the decision before serializing the response or committing changes.

```mermaid
flowchart TD
    A["Request: GET employee E-17, fields=id,salaryMinor"] --> B["Authenticate user and tenant"]
    B --> C["Load resource and membership from trusted source"]
    C --> D{"ALLOW employee.read on E-17?"}
    D -- "No" --> X["Do not emit record"]
    D -- "Yes" --> E["Verify requested fields / default projection"]
    E --> F{"ALLOW each requested field?"}
    F -- "No" --> Y["Omit / error per contract; do not leak field"]
    F -- "Yes" --> G["Projection with only permitted fields"]
    G --> H["Check masking/audit and mandatory obligations"]
    H --> I{"Did PEP complete obligations?"}
    I -- "No" --> X
    I -- "Yes" --> J["Emit safe response"]
```

For PATCH, the flow is similar, except after field evaluation it **validates data, constructs a patch allowlist, and writes using a transaction/version condition**. Never update first and call the PDP afterward.

An API may load the full object to evaluate policy, but must not accidentally log or serialize sensitive fields. When feasible, the database should **select only the columns actually needed** for authorization checks and the response, avoiding unnecessary copying across multiple services.

## 6. TypeScript example: per-field read and write policy

Illustrative policy for a multi-tenant employee record:

- `viewer` can read `id`, `displayName`, `workEmail`.
- `manager` can read the three fields above plus `managerNotes`, and can update only `managerNotes`.
- `payroll` can read the three basic fields, `salaryMinor`, and `bankAccountLast4`; and can update only `salaryMinor` through this API.
- Every role must have the corresponding record permission, active membership, same tenant, and valid team scope or object grant.
- Updates may only be performed on `active` records.
- `tenantId`, `teamId`, `id`, `status`, and `version` are not writable fields via the general PATCH endpoint.
- Field **read** and **write** permissions are defined separately.

### 6.1. Type declarations and permission matrix

```ts
type Role = "viewer" | "manager" | "payroll";
type EmployeeAction = "employee.read" | "employee.update";

type ReadField =
  | "id"
  | "displayName"
  | "workEmail"
  | "managerNotes"
  | "salaryMinor"
  | "bankAccountLast4";

type WriteField = "managerNotes" | "salaryMinor";

type Subject = {
  userId: string;
  tenantId: string;
  teamIds: readonly string[];
  role: Role;
  active: boolean;
};

type Employee = {
  id: string;
  tenantId: string;
  teamId: string;
  displayName: string;
  workEmail: string;
  managerNotes: string;
  salaryMinor: number;
  bankAccountLast4: string;
  status: "active" | "terminated";
  version: number;
};

type VerifiedObjectGrant = {
  granteeUserId: string;
  tenantId: string;
  resourceId: string;
  actions: ReadonlySet<EmployeeAction>;
};

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

const ACTIONS_BY_ROLE: Record<Role, ReadonlySet<EmployeeAction>> = {
  viewer: new Set(["employee.read"]),
  manager: new Set(["employee.read", "employee.update"]),
  payroll: new Set(["employee.read", "employee.update"]),
};

const READ_FIELDS_BY_ROLE: Record<Role, ReadonlySet<ReadField>> = {
  viewer: new Set(["id", "displayName", "workEmail"]),
  manager: new Set([
    "id", "displayName", "workEmail", "managerNotes",
  ]),
  payroll: new Set([
    "id", "displayName", "workEmail",
    "salaryMinor", "bankAccountLast4",
  ]),
};

const WRITE_FIELDS_BY_ROLE: Record<Role, ReadonlySet<WriteField>> = {
  viewer: new Set(),
  manager: new Set(["managerNotes"]),
  payroll: new Set(["salaryMinor"]),
};

const ALL_READ_FIELDS: ReadonlySet<string> = new Set([
  "id", "displayName", "workEmail",
  "managerNotes", "salaryMinor", "bankAccountLast4",
]);

const ALL_WRITE_FIELDS: ReadonlySet<string> = new Set([
  "managerNotes", "salaryMinor",
]);

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

This is an **example-specific schema and policy**, not a standard RBAC/ABAC template to copy verbatim for every service. The code does not grant per-object permissions on its own: `VerifiedObjectGrant` must be loaded and verified from the server for the exact actor/resource/tenant.

### 6.2. Check record permission first

```ts
function authorizeEmployeeRecord(input: {
  subject: Subject | null;
  employee: Employee | null;
  action: EmployeeAction;
  grant: VerifiedObjectGrant | null;
}): Decision {
  const { subject, employee, action, grant } = input;

  if (!subject || !subject.active || !employee) {
    return deny("SUBJECT_OR_RESOURCE_INVALID");
  }
  if (subject.tenantId !== employee.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (ACTIONS_BY_ROLE[subject.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  // Same team or verified grant for the exact action on the exact object.
  const inTeam = subject.teamIds.includes(employee.teamId);
  const grantMatches =
    grant?.granteeUserId === subject.userId &&
    grant.tenantId === employee.tenantId &&
    grant.resourceId === employee.id &&
    grant.actions.has(action) === true;

  if (!inTeam && !grantMatches) {
    return deny("OBJECT_ACCESS_DENIED");
  }
  if (action === "employee.update" && employee.status !== "active") {
    return deny("EMPLOYEE_NOT_EDITABLE");
  }

  return { effect: "ALLOW" };
}
```

A payroll user may manage records within the same tenant without being in the Finance team; that case requires **another verified grant or scope policy**, not just relying on the role. The team membership check in the example is one way to bound objects, not a universal HR rule.

### 6.3. Separate decision for field and action

```ts
function authorizeEmployeeField(input: {
  subject: Subject;
  employee: Employee;
  action: EmployeeAction;
  field: string;
  grant: VerifiedObjectGrant | null;
}): Decision {
  const { subject, employee, action, field, grant } = input;

  const recordDecision = authorizeEmployeeRecord({
    subject,
    employee,
    action,
    grant,
  });
  if (recordDecision.effect !== "ALLOW") return recordDecision;

  if (action === "employee.read") {
    if (!ALL_READ_FIELDS.has(field)) {
      return deny("UNKNOWN_READ_FIELD");
    }
    if (READ_FIELDS_BY_ROLE[subject.role]?.has(field as ReadField) !== true) {
      return deny("READ_FIELD_NOT_GRANTED");
    }
    return { effect: "ALLOW" };
  }

  if (action === "employee.update") {
    if (!ALL_WRITE_FIELDS.has(field)) {
      return deny("FIELD_NOT_WRITABLE_VIA_THIS_ACTION");
    }
    if (WRITE_FIELDS_BY_ROLE[subject.role]?.has(field as WriteField) !== true) {
      return deny("WRITE_FIELD_NOT_GRANTED");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION");
}
```

Read the code in two steps: `authorizeEmployeeRecord` protects **the specific object**, while `authorizeEmployeeField` protects **the specific field for the specific action**. Unregistered fields or roles lacking permission are denied by default.

In a real product, field-level policy may also evaluate `field.classification`, `purpose`, MFA, approval status, or per-member attribute permissions. The example is intentionally constrained to focus on the core principle.

### 6.4. Read endpoint: safe projection, never serialize the raw object

```ts
const DEFAULT_FIELDS: readonly ReadField[] = [
  "id", "displayName", "workEmail",
];

function parseRequestedReadFields(raw: unknown): ReadField[] | null {
  if (raw === undefined) return [...DEFAULT_FIELDS];
  if (typeof raw !== "string") return null;

  const requested = raw.split(",").map((s) => s.trim());
  if (requested.length === 0 || requested.some((s) => s === "") ||
      requested.length > ALL_READ_FIELDS.size ||
      new Set(requested).size !== requested.length ||
      requested.some((s) => !ALL_READ_FIELDS.has(s))) {
    return null;
  }
  return requested as ReadField[];
}

async function readEmployeeEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const fields = parseRequestedReadFields(request.query.fields);
  if (!fields) return badRequest();

  try {
    const subject = await loadVerifiedMembership(
      principal.id, request.params.tenantId,
    );
    if (!subject) return forbidden();

    const employee = await db.employees.findOne({
      id: request.params.employeeId,
      tenantId: subject.tenantId,
    });
    if (!employee) return notFound();

    const grant = await loadVerifiedEmployeeGrant({
      userId: principal.id,
      tenantId: employee.tenantId,
      employeeId: employee.id,
    });

    // Client explicitly requested a forbidden field: reject entire request per contract.
    for (const field of fields) {
      const decision = authorizeEmployeeField({
        subject, employee, grant,
        action: "employee.read", field,
      });
      if (decision.effect !== "ALLOW") return forbidden();
    }

    // Build DTO only from permitted fields.
    const output: Partial<Record<ReadField, unknown>> = {};
    for (const field of fields) {
      output[field] = employee[field];
    }

    await writeMandatoryReadAudit({
      actorId: principal.id,
      employeeId: employee.id,
      fieldsRead: fields, // Field names only, DO NOT log salary value.
    });
    return ok(output);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Fail closed; do not emit raw employee.
  }
}
```

**Key takeaway:** `fields` is merely a **request from the client**, not a list of granted permissions. Every field must pass through the PDP before being placed into the DTO. Never use `return ok(employee)` in another branch or in error middleware.

This snippet is **TypeScript pseudocode**; the helpers and `Request` type depend on the framework. `readEmployeeEndpoint` uses a default projection allowed for every role with record-read. If the default includes role-dependent fields, the server must compute the granted field set dynamically rather than always using a fixed list.

### 6.5. Write endpoint: prevent mass assignment

Dangerous code often looks like:

```ts
// UNSAFE: any key from the client can be updated.
await db.employees.update({
  id: request.params.employeeId,
  data: request.body,
});
```

A caller permitted to edit notes could send:

```json
{
  "managerNotes": "Work assigned",
  "salaryMinor": 999999999,
  "tenantId": "tenant-B",
  "status": "active",
  "version": 999,
  "role": "admin"
}
```

An update endpoint must **reject every field not in the allowlist**, then check permissions on each permitted editable field. Example:

```ts
type EmployeePatch = {
  managerNotes?: string;
  salaryMinor?: number;
};

function validatePatch(raw: unknown): EmployeePatch | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;

  const obj = raw as Record<string, unknown>;
  const keys = Object.keys(obj);
  if (keys.length === 0 ||
      keys.some((k) => !ALL_WRITE_FIELDS.has(k))) return null;

  const result: EmployeePatch = {};

  if (Object.prototype.hasOwnProperty.call(obj, "managerNotes")) {
    if (typeof obj.managerNotes !== "string" ||
        obj.managerNotes.length > 2000) return null;
    result.managerNotes = obj.managerNotes;
  }

  if (Object.prototype.hasOwnProperty.call(obj, "salaryMinor")) {
    if (typeof obj.salaryMinor !== "number" ||
        !Number.isSafeInteger(obj.salaryMinor) ||
        obj.salaryMinor < 0) return null;
    result.salaryMinor = obj.salaryMinor;
  }

  return result;
}

async function patchEmployeeEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const patch = validatePatch(request.body);
  if (!patch) return badRequest();
  const fields = Object.keys(patch);

  try {
    return await db.transaction(async (tx) => {
      const subject = await tx.memberships.findVerified({
        userId: principal.id,
        tenantId: request.params.tenantId,
      });
      if (!subject) return forbidden();

      const employee = await tx.employees.findForUpdate({
        id: request.params.employeeId,
        tenantId: subject.tenantId,
      });
      if (!employee) return notFound();

      const grant = await tx.grants.findVerifiedEmployeeGrant({
        userId: principal.id,
        employeeId: employee.id,
        tenantId: employee.tenantId,
      });

      for (const field of fields) {
        const decision = authorizeEmployeeField({
          subject, employee, grant,
          action: "employee.update", field,
        });
        if (decision.effect !== "ALLOW") return forbidden();
      }

      const changed = await tx.employees.updateConditionally({
        id: employee.id,
        tenantId: employee.tenantId,
        expectedStatus: "active",
        expectedVersion: employee.version,
        patch, // Only managerNotes or salaryMinor.
      });
      if (changed !== 1) return conflict();

      await tx.audit.insert({
        actorId: principal.id,
        action: "employee.update",
        employeeId: employee.id,
        tenantId: employee.tenantId,
        changedFields: fields, // Do not log salary VALUE.
        result: "SUCCESS",
      });

      return ok({
        id: employee.id,
        version: employee.version + 1,
      });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

`findForUpdate`, `updateConditionally`, `findVerifiedEmployeeGrant`, and `db.transaction` are **pseudocode**, not APIs of a specific ORM. The update and mandatory audit should be in the same transaction; if the audit insert fails, the transaction must roll back. If the resource/ACL/membership can change concurrently, there must be an appropriate consistency mechanism up to commit time; the employee's `version` alone **does not automatically protect** against revoked membership.

**Do not return the full record after PATCH.** Being allowed to write `salaryMinor` does not mean the client may receive all employee fields in the response. The response also requires an independent field-level policy.

### Input validation does not replace authorization

- `salaryMinor` being valid in type and numeric bounds does not prove the user is authorized to edit salaries.
- `managerNotes` being at most 2000 characters does not prove the caller has permission to edit notes.
- Blocking `tenantId` in the body helps avoid mass assignment, but you must still verify the real record's tenant.
- Blocking `isAdmin` in JSON does not replace protecting endpoints that can alter role permissions by other means.

You need **schema validation**, **action/field authorization**, **business rules**, and **safe persistence**.

## 7. Special fields and asymmetric write permissions

Not every field follows a "whoever reads can write" policy. In practice, there are often:

| Field | Read | Write |
| --- | --- | --- |
| `createdAt` | Readable | System-generated only |
| `ownerId` | Readable within scope | Changing owner is a separate administrative action |
| `tenantId` | Used for access control | Not editable by client via regular PATCH |
| `salaryMinor` | Readable by payroll | Controlled salary adjustment flow, may require approval |
| `bankAccountLast4` | Displayable in limited form | Not manually entered; derived from verified account data |
| `passwordHash` | Never returned to client | Managed by dedicated authentication mechanism |
| `apiKeySecret` | Not re-readable after creation if policy dictates | Rotation/issuance is a separate action |
| `status` | Readable | State transitions follow a dedicated state machine |
| `version` | Readable for conflict handling | Incremented only by server upon commit |

If `ownerId` is changed via an ownership transfer operation, an action such as `employee.transfer_owner` is needed with permissions on **both source and target**, tenant checks, ACL impact handling, and audit; do not use general `employee.update`.

### JSON Patch, JSON Merge Patch, and nested objects

Protecting fields using only `Object.keys(body)` is insufficient if the API accepts:

```json
[
  { "op": "replace", "path": "/compensation/salary", "value": 1000000 },
  { "op": "replace", "path": "/tenantId", "value": "tenant-B" }
]
```

With JSON Patch, you must parse **each operation**, normalize JSON Pointer paths, handle escape characters (`~0`, `~1`), validate `from` for move/copy, and attach action/field policy to **every path read or written**. Do not treat `path.startsWith("/profile")` as sufficient if the structure has sensitive nested fields.

With JSON Merge Patch, you must distinguish `null`, absent fields, and field deletion operations. A field a user can read is not necessarily allowed to be set to `null`, deleted, or transferred in ownership.

Array records, nested JSON, dynamic-key maps, and generated database columns all require uniform rules so nothing slips through an indirect update path.

## 8. SQL projection, database column permissions, and RLS

The API layer is not the only layer that can enforce protection. Queries that select only required columns both reduce unnecessary data and lower the risk of accidentally emitting confidential data.

Viewer API example:

```sql
-- Subject has verified membership, tenant, and team.
-- Query must still satisfy all object-level policy conditions.
SELECT e.id, e.display_name, e.work_email
FROM employees AS e
WHERE e.id = :verifiedEmployeeId
  AND e.tenant_id = :verifiedTenantId
  AND e.team_id IN (:authorizedTeamIds);
```

For payroll:

```sql
-- Used only after PDP verifies payroll may read salary on E-17.
SELECT e.id, e.display_name, e.work_email, e.salary_minor
FROM employees AS e
WHERE e.id = :verifiedEmployeeId
  AND e.tenant_id = :verifiedTenantId
  AND e.team_id IN (:authorizedTeamIds);
```

Note: if payroll has access via an object grant outside the team, the SQL condition must also represent **that grant** or use a properly scoped query. Both SQL queries are examples for team-based permissions, not a universal policy.

### Avoid dynamic SQL concatenating columns from the request

Do not do:

```ts
// WRONG: client can request any column, plus injection risk.
const sql = "SELECT " + request.query.fields + " FROM employees";
```

If selecting columns dynamically, take the list from an **authenticated and authorized allowlist**; then map each public name to a server-defined SQL column identifier. **Parameterized prepared statements for values** do not make arbitrary column names safe as parameters.

Multiple predefined DTOs/queries can be used for common roles/response shapes, avoiding an overly complex dynamic projection system.

### Column privileges, views, and Row-Level Security

Some databases support **column-level privileges**, views exposing only selected columns, or **Row-Level Security (RLS)** per row. These are useful defense layers:

- **RLS** can restrict rows by tenant/scope; it does not automatically resolve action policies, field masking, or business state.
- **Column privileges** can prevent a DB account from directly querying ungranted columns, depending on the DB and service account usage.
- **Database views** can expose only a defined projection.
- If the entire application shares a single high-privilege DB account, the database **does not inherently know the end user** without a controlled identity-propagation mechanism.

Therefore, you must design the contract between the API PEP, policy engine, and database, rather than treating any single DB mechanism as a complete replacement for product authorization.

## 9. Indirect leak paths: filter, sort, count, search, aggregate

Field-level authorization **does not stop at removing keys from JSON**. Users can infer values through other operations:

### Filter and sort

For example, a viewer cannot read salary, but the API supports:

```http
GET /employees?salaryMin=50000000
GET /employees?sort=salaryMinor
```

Even if the response contains only names, the user can infer which employees earn above a threshold or their salary ordering.

Design approach:

- Define **filterable fields** and **sortable fields** per action/role.
- Check permission to use a field for filtering/sorting, not just permission to display the field.
- For sensitive fields, reject filtering/sorting or permit only controlled aggregate results.
- Do not return errors describing forbidden values such as "salaryMinor=58,000,000 does not qualify" to an unauthorized user.

### Count, aggregation, and inference

```http
GET /employees/count?salaryMin=80000000
GET /analytics/average-salary?team=finance
```

Count/average can leak data, especially when filters can vary by one record at a time (*differencing attack*). Business-appropriate mitigations may include:

- A dedicated permission for the `employee.aggregate_salary` action.
- Minimum group size thresholds, controlled filter sets, and analysis dimensions.
- Appropriate suppression or leakage-reduction methods, and controls on repeated queries.
- Consistent policies across dashboards, PDF/CSV, APIs, and self-service queries.

**Only hiding a field in detail responses while allowing unrestricted filter/sort/aggregate** is incomplete protection.

### Search, index, and snippets

Search engines may index full `managerNotes` or `salaryMinor`. A search endpoint returning titles, snippets, or highlights from sensitive fields can leak data even when the profile read API filters properly.

You should:

- Apply field permissions during **indexing or querying**, per a verified design.
- Filter results by tenant and object-level before returning.
- Return snippets/highlights only for fields permitted to be searched and displayed.
- Check caches/search indexes when ACLs, memberships, or classifications change.

### Bulk export and data copies

`employee.export` may have a different policy from `employee.read`. An account allowed to view one record is not automatically allowed to export salaries for the entire tenant. The CSV/PDF generator must:

1. Check the export action separately.
2. Restrict the resource set by tenant and per-record permissions.
3. Apply selection/omission/masking **on each field of each record**.
4. Enforce watermarking/auditing/quotas if required by policy.
5. Protect temporary files and download URLs: never serve raw files before checks.
6. If a worker runs asynchronously, verify permissions/delegation at execution time according to policy.

Do not reuse `adminEmployeeDTO` serialization as export content for all roles.

## 10. GraphQL, REST, caching, and client SDKs

### GraphQL field resolvers

A GraphQL query may request:

```graphql
query {
  employee(id: "E-17") {
    id
    displayName
    salaryMinor
    managerNotes
  }
}
```

The parent `employee(id)` resolver permitting **record** read is not enough. Field resolvers or a centralized projection layer must verify the principal's permissions on `salaryMinor` and `managerNotes` for **E-17**.

Notes:

- A GraphQL schema declaring a field **does not mean the user is allowed to read its value**.
- If a field may be denied, design appropriate nullable/error types; avoid automatically returning empty strings or fake values that distort data meaning.
- Nested resolvers/DataLoaders must preserve authorization context; cache per-request/per-principal or re-filter before returning.
- Aliases, fragments, or batched queries must not create a policy bypass path.
- Mutations accepting object inputs can suffer from **mass assignment** similarly to REST.

### Caching and ETags

Payroll's full response must not be cached and returned to a manager just because they share the URL `/employees/E-17`.

The cache key or cache boundary must distinguish factors affecting the data:

```text
subject / tenant / resource / action / field-set / policy-version
and required contextual attributes
```

Or cache data only inside a trusted server zone and then **apply authorized field projection before returning**. For sensitive data, configure appropriate HTTP caching (`Cache-Control`), proxy/CDN, and internal cache policies. ETags must also be designed so they do not reveal changes in fields the user is not allowed to view.

### Client SDKs and typed DTOs

TypeScript interfaces used in an SDK **do not protect the API**: a client can send direct HTTP requests, modify JSON, or use other tools. Providing minimal DTOs and explicit schema versions is good practice, but **the server PEP** remains the decisive security boundary.

## 11. Common field-level authorization mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Check `employee.read` then return raw ORM entity | Leaks salary, account, notes | Dedicated projection/DTO per field and policy |
| Hide fields only on the frontend | Data remains in the response | Do not emit unauthorized fields from the server |
| Check role only, omit tenant/resource | Tenant B payroll reads tenant A salary | Object-level and tenant isolation before field policy |
| Merge read and write permissions | Viewing notes allows editing notes | Per action–field permissions |
| Use `Object.assign(entity, body)` | Mass assignment, overposting | Allowlist and authorize every submitted field |
| Block only `isAdmin` while allowing `roleId` or `permissionIds` edits | Privilege escalation via another path | Define administrative/transition fields explicitly |
| Check only top-level JSON | Nested `compensation.salary` slips through | Canonicalize and authorize field paths |
| Silently drop forbidden fields in PATCH | Caller thinks partial update succeeded | Reject per explicit contract; audit as needed |
| Keep `salary=null` instead of real value | Confuses "blocked" with "no salary yet" | Omit/masked/error with consistent semantics |
| Hide field yet allow filter/sort | Infers secret values | Policy for query capabilities |
| Search index returns snippets from notes | Indirect data leak | Control indexing/querying/snippets |
| Export uses high-privilege serializer | CSV/PDF leaks unauthorized fields | Field-level policy in workers/exports |
| Cache shared between viewer and payroll response | Serves sensitive data to wrong user | Key/vary or re-project before serving |
| Log full request body to audit | Leaks salary, tokens, identifiers | Audit metadata and field names, not values |
| PDP/ACL error falls back to full DTO | Error turns into Permit | Fail closed; emit only on valid Permit |
| Permissions change before commit | Update runs on revoked grant | Consistent transaction/version/re-evaluation |
| Protect only REST GET | GraphQL/WebSocket/RPC skip field checks | PEP on every read or write path |
| Reuse read whitelist for update endpoint | Any readable field becomes writable | Separate `readFields` and `writeFields` |

## 12. Testing field-level authorization

The test suite should cover the **subject × action × resource × field × context** matrix across read APIs, write APIs, and other data paths. For sensitive data, verify **no unauthorized data or side effects occur**, not just HTTP status codes.

Assumptions:

```text
Tenant A:
  E-17 Finance team, active, version=8
  E-18 HR team, active
  Van: viewer, Finance team
  Mai: manager, Finance team
  Binh: payroll, has object grant for E-17
Tenant B:
  E-90
  Ha: payroll in tenant B
```

| Case | Request | Expectation |
| --- | --- | --- |
| 1 | Van reads E-17 with default fields | Only `id`, `displayName`, `workEmail` |
| 2 | Van requests `?fields=id,salaryMinor` | Rejected/no salary emitted per contract |
| 3 | Mai reads `managerNotes` on E-17 | ALLOW |
| 4 | Mai reads `salaryMinor` on E-17 | DENY field |
| 5 | Binh reads `salaryMinor` on E-17 with valid grant | ALLOW |
| 6 | Ha (tenant B) reads `salaryMinor` on E-17 (tenant A) | DENY record |
| 7 | Mai edits `managerNotes` on E-17, status active | ALLOW if other conditions hold |
| 8 | Mai edits `salaryMinor` on E-17 | DENY, salary unchanged |
| 9 | Binh edits `salaryMinor` on E-17 | ALLOW if record update permission and grant match |
| 10 | Binh edits `managerNotes` on E-17 | DENY, notes unchanged |
| 11 | Van PATCHes any field | DENY |
| 12 | Mai PATCHes `managerNotes` + `salaryMinor` | Whole request fails; no partial update |
| 13 | Mai PATCHes `managerNotes` + `tenantId` | Bad request/deny; tenant unchanged |
| 14 | Mai PATCHes `role`, `isAdmin`, `permissionIds` | Unknown fields rejected |
| 15 | Nested `compensation.salary` payload via JSON Patch | Does not bypass field policy |
| 16 | Employee status `terminated`, manager updates notes | DENY per example policy |
| 17 | Manager A reads E-18 (HR team, no grant) | DENY record |
| 18 | Binh's grant on E-17 is revoked | Cannot read/edit with stale permission |
| 19 | Request has duplicate `fields`, unknown field, weird value | Validated; does not default open |
| 20 | User unauthorized for salary uses `salaryMin` filter | Cannot infer values |
| 21 | User unauthorized for salary uses `sort=salaryMinor` | Receives no unauthorized signal |
| 22 | User calls aggregate/count by salary range | Aggregate policy and anti-inference applied |
| 23 | GraphQL queries E-17 with `salaryMinor` | Field permission checked before returning |
| 24 | GraphQL alias or nested resolver repeats salary | No bypass |
| 25 | CSV export for manager | No salary, bank account, or other unauthorized fields |
| 26 | Worker generates PDF from payroll record then serves viewer | High-privilege projection not served by mistake |
| 27 | Cache stored payroll DTO, viewer reads same E-17 | Receives no unauthorized values |
| 28 | DB/ACL/PDP timeout | Does not return full record or update fields |
| 29 | Mandatory audit fails to write on update | Does not commit outside contract |
| 30 | Two requests edit same E-17/version=8 | No overwrite outside consistency conditions |
| 31 | Manager membership revoked before commit | Does not write violating effective policy at commit |
| 32 | Error/exception API leaks full employee in log/response | No confidential data leaked |
| 33 | API transfers owner/tenant via regular update action | DENY or requires dedicated action |
| 34 | List/search returns metadata for cross-tenant records | No record or field leaked |

### Integration test examples

```ts
test("manager reading employee does not leak salary", async () => {
  const response = await api.get("/tenants/A/employees/E-17")
    .asUser("manager-mai");

  expect(response.status).toBe(200);
  expect(response.body).toHaveProperty("managerNotes");
  expect(response.body).not.toHaveProperty("salaryMinor");
  expect(response.body).not.toHaveProperty("bankAccountLast4");
});

test("manager cannot mass-assign salary", async () => {
  const before = await employees.salaryMinorOf("E-17");
  const response = await api.patch("/tenants/A/employees/E-17")
    .asUser("manager-mai")
    .withBody({
      managerNotes: "Updated",
      salaryMinor: 999999999,
    });

  expect(response.status).not.toBe(200);
  expect(await employees.salaryMinorOf("E-17")).toBe(before);
  expect(await employees.managerNotesOf("E-17"))
    .not.toBe("Updated");
});

test("tenant B payroll grant cannot read tenant A salary", async () => {
  const response = await api.get(
    "/tenants/A/employees/E-17?fields=id,salaryMinor",
  ).asUser("payroll-ha-tenant-B");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toHaveProperty("salaryMinor");
});
```

This is **pseudocode**; replace helpers with a real test framework and fixtures. A high-quality test suite must call **real endpoints** and inspect responses, database state, jobs, caches, audits, and exported files.

## 13. Auditing, policy governance, and schema evolution

Field-level authorization creates more decision points than record-level, so auditing must show **who requested which fields, what action, which resource, which tenant, and what outcome** without logging sensitive values.

```json
{
  "eventType": "FIELD_ACCESS_DECIDED",
  "actorId": "user-mai",
  "tenantId": "tenant-A",
  "resourceType": "employee",
  "resourceId": "E-17",
  "action": "employee.read",
  "requestedFields": ["id", "salaryMinor"],
  "deniedFields": ["salaryMinor"],
  "decision": "DENY",
  "reasonCode": "READ_FIELD_NOT_GRANTED",
  "policyVersion": "employee-fields-v3",
  "correlationId": "req-721"
}
```

Update audits may record only `changedFields`, before/after in status/version form or approved hashes, **never logging salary, bank accounts, tokens, or note contents**. If business requirements demand tracing old/new values, use dedicated storage and access controls rather than defaulting to application logs.

**A new field must not be emitted by default.** If the database adds `nationalId` or `bonusMinor`, endpoints must not automatically serialize it just because the ORM returns another property. Policies/DTOs must be updated in a controlled manner:

1. Define the field and its sensitivity; distinguish read, write, filter, sort, export, and audit.
2. Determine roles, grants, ABAC, and object-level constraints.
3. Update response/input schemas using allowlists.
4. Review changes with business and security owners.
5. Add negative tests for unauthorized roles.
6. Deploy with versioning, handling caches/indexes and older clients.
7. Monitor denied field requests, policy errors, and post-update anomalies.

When a role or grant is revoked, exports, caches, search indexes, and file download paths must adhere to the committed invalidation strategy. Do not merely update the PDP policy and assume all data copies will disappear on their own.

## 14. Scenario exercise

A customer support system has the model:

```text
Tenant -> Customer -> SupportTicket
Customer fields:
  id, displayName, contactEmail, nationalId, creditLimit, vipNotes

SupportTicket fields:
  id, customerId, title, publicReply, internalInvestigation
```

Policy:

- `support_agent` can read `displayName` and `contactEmail` of assigned customers and update `publicReply` on tickets they handle.
- `team_lead` additionally has read permission for `vipNotes` and `internalInvestigation` within project scope.
- `finance` can read `creditLimit` of assigned customers, not `nationalId` by default.
- `nationalId` is opened only in a dedicated identity-verification flow with step-up, approved purpose, and audit.
- Only a separate `ticket.assign_owner` action can change `customerId` or the assignee.
- The `GET /customers` API and exports must filter by tenant, object, and field.
- Any new field not yet defined in policy is disallowed for reading/writing.

Data: An is a support agent in tenant A, assigned customer C-10 and ticket T-10. Binh is team lead A. Chi is finance A, assigned C-10. Dung is finance B.

| Request | Expected result |
| --- | --- |
| An reads `C-10.displayName`, `contactEmail` | **ALLOW** if relationship matches |
| An reads `C-10.creditLimit` | **DENY** field |
| An reads `C-10.nationalId` | **DENY** without verification workflow permission |
| An PATCHes `T-10.publicReply` | **ALLOW** if action and status match |
| An PATCHes `T-10.internalInvestigation` | **DENY** |
| An PATCHes `T-10.customerId` | **DENY**; requires separate action |
| Binh reads `T-10.internalInvestigation` | **ALLOW** if scope and policy match |
| Chi reads `C-10.creditLimit` | **ALLOW** if assignment matches |
| Chi reads `C-10.nationalId` solely due to finance role | **DENY** |
| Dung (tenant B) reads `C-10.creditLimit` in A | **DENY**, regardless of role |
| An filters list by `creditLimit > x` | **Must not infer creditLimit** via filter |
| Ticket export contains `internalInvestigation` for An | **Field must not be included in the file** |
| Client sends new field `riskScore` not in policy | **DENY or do not emit field**, per contract |

**Open question:** If the system adds a new field `fraudInvestigationNotes` to the database, why can an API returning the full entity immediately create a vulnerability even without modifying authorization code?

**Hint:** The record-level `customer.read` decision carries no information about permission to read the new field. If the serializer automatically outputs every property, data can leak before being classified and authorized. You need **versioned schema allowlists/projections**, deny by default for unknown fields, and regression tests across read endpoints, search, export, GraphQL, caches, and logs.

## Key takeaways

**Field-level authorization** controls permissions to **read, write, and use individual fields** within a specific resource. To be secure, it must combine **record-level permissions, tenant isolation, the right action, RBAC/ABAC, per-field policy, and context**. Never return raw ORM entities and hide fields on the frontend; build response projections/DTOs containing only granted data. Never pass the request body directly into ORM updates; validate against an allowlist, verify permission **per field**, protect nested paths, and commit consistently. Field permissions must also apply to search, sort, filter, aggregate, export, GraphQL, workers, caches, and audits to prevent indirect leakage. For new fields, missing attributes, or evaluation errors, enforce **deny by default / fail closed** so permissions are never expanded automatically.
