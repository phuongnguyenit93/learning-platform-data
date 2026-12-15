# Field policy: authorization policies down to individual data fields

A user allowed to open an employee profile does not mean they are allowed to view that employee's **salary**, **HR notes**, or **bank account number**. Conversely, a manager may be allowed to edit **display title**, yet must not arbitrarily change **salary**, **tenantId**, or **administrative roles**. If an API returns the entire object and leaves it to the frontend to hide a few fields, sensitive data has already crossed the server's trust boundary and can still be read via Network inspection, HTML, or browser state.

**Field policy** is the set of rules deciding which subjects may **read, write, edit, delete, search, filter, sort, or export** each field/property of a resource, within a specific scope and context. It complements function-level and object-level permissions rather than replacing those two layers.

This lesson belongs to the **Field-level** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The content applies the **subject – action – resource – context** model, combining RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and testing access-control vulnerabilities. Examples use synthetic data from an HR profile and invoice management system.

## 1. Learning objectives

After this lesson, you will be able to:

1. Define **field policy** and distinguish field-level authorization from **function-level**, **object-level**, and **database column privileges**.
2. Design **field:read**, **field:update**, **field:export**, and **field:filter/sort** permissions by subject, action, resource, and context.
3. Understand the differences among **omit**, **redact/mask**, **null**, and **deny entire request**; choose fitting semantics for an API.
4. Prevent **excessive data exposure** using server-side response DTOs/serializers, without relying on CSS or React to hide data.
5. Prevent **mass assignment** and **broken object property level authorization** via allowlists, validation, and per-field checks on updates.
6. Apply field policies to REST, GraphQL, nested fields, lists/search, exports, bulk updates, imports, and background jobs.
7. Set conditions based on role (RBAC), tenant, owner, classification, status, purpose of use, and other attributes (ABAC).
8. Handle caching, policy versions, attribute freshness, TOCTOU, fail closed, and auditing without leaking sensitive values.
9. Design test cases verifying **no unauthorized fields are read, written, or leaked**, even when the client tampers with payloads, queries, or routes.

## 2. What is a field policy?

An **EmployeeProfile** object might contain:

| Field | Contents | Hypothetical sensitivity |
|---|---|---|
| `id` | Profile ID | Normal, still requires object-level AuthZ |
| `displayName` | Display name | Internal |
| `department` | Department | Internal |
| `workEmail` | Work email | Restrictable |
| `salary` | Salary amount | Sensitive |
| `bankAccount` | Payroll account | Highly sensitive |
| `managerNotes` | HR notes | Sensitive |
| `tenantId` | Owning tenant | Security metadata, never editable via ordinary APIs |
| `status` | `active`/`suspended`/`terminated` | Administrative data |
| `version` | Version for optimistic concurrency | Internal metadata |

Suppose a viewer has permission to read employee profile `E-101`. Field policy may stipulate:

- Regular employees view **displayName** and **department** within directory scope.
- The profile owner may view their own **workEmail**.
- HR with an assigned task may view **salary**, without automatically viewing **bankAccount**.
- Payroll may view **bankAccount** inside an authorized payroll workflow.
- Only a separately authorized group may view **managerNotes**.
- No regular caller may submit **tenantId** to switch a profile's tenant.

**Being allowed to open an object** does not imply **being allowed to open all fields**. Conversely, a field permission never crosses object/tenant boundaries: permission to view employee salaries in `T-ALPHA` does not grant viewing `E-201`'s salary in `T-BETA`.

### 2.1. Decision model

A field access request can be described as:

~~~text
authorize(
  subject = U-17,
  action = employee.salary:read,
  resource = EmployeeProfile E-101 / field salary,
  context = { tenant: T-ALPHA, purpose: payroll, policyVersion: v8 }
)
=> Permit | Deny | NotApplicable | Indeterminate
~~~

Another model uses a general action **employee.field:read** and an attribute **fieldPath=salary**. Both are valid as long as the policy engine accurately distinguishes fields, subjects, resources, and context.

The set of Permitted fields is a **subset** of the fields on the object. For updates, write permissions form a separate subset that typically **does not overlap identically** with read permissions.

### 2.2. Read and write are two separate permissions

Someone may read a salary yet not be permitted to edit it. An integration service may write **lastSyncAt** yet not be permitted to read the entire profile. Never assume "if you can read, you can update" or "if you can update, you can read" unless policy defines it explicitly.

| Scenario | Readable? | Editable? |
|---|---|---|
| Employee views their own `workEmail` | Yes | May have a separate verification workflow |
| HR views `salary` per assignment | Yes | Only with salary-adjustment permission |
| Payroll views `bankAccount` | Yes per purpose | Not necessarily |
| Worker updates `lastSyncAt` | Unnecessary | Yes within workload scope |
| User views `tenantId` via metadata | Depends on policy | Never arbitrarily editable |

## 3. Distinguishing authorization layers

| Layer | Core question | Example flaw if omitted |
|---|---|---|
| **Function-level** | Which APIs/functions may the caller invoke? | Viewer invokes an admin endpoint |
| **Object-level** | Which objects may the caller act upon? | Reading `E-201` of another tenant |
| **Field/property-level** | Which properties of the object may the caller read/write? | Reading salary or editing `isAdmin` without authorization |
| **Database row/column** | Which rows/columns may the credential/query access? | DB role runs unrestricted `SELECT` on whole table |
| **UI-level** | Are the field/button rendered? | CSS hides salary while API still returns salary |

A **PATCH /employees/E-101** request may be valid at the function level yet Denied at the object level, or allowed to edit the object yet disallowed from editing **salary**. Every layer applies per policy; **a Permit at one layer never quietly substitutes for another layer**.

### 3.1. BOPLA, excessive exposure, and mass assignment

In API testing, you commonly encounter:

- **Broken Object Property Level Authorization (BOPLA):** Authorization flaw at the property level, affecting reads or writes.
- **Excessive Data Exposure:** API returns more fields than the caller needs/is permitted, even though the UI may display only a subset.
- **Mass Assignment:** Server binds request fields directly onto an object/database model, allowing callers to alter sensitive fields like `role`, `ownerId`, `tenantId`, or `approvedBy`.

One bug can be both BOPLA and mass assignment. What matters is **determining which fields may be read/written and by whom** on the real resource.

### 3.2. Hard-to-guess IDs and hidden buttons do not protect fields

UUIDs, GraphQL schemas, route guards, React conditional rendering, or CSS are not authorization controls. Data returned in responses, hydration state, scripts, or export files is already readable even if the UI does not draw it.

## 4. End-to-end example: multi-tenant HR profiles

Synthetic data:

| Profile | Tenant | Profile owner | Department | Status |
|---|---|---|---|---|
| `E-101` | `T-ALPHA` | `U-17` (An) | Finance | `active` |
| `E-102` | `T-ALPHA` | `U-29` (Bình) | Engineering | `active` |
| `E-103` | `T-ALPHA` | `U-34` (Chi) | HR | `suspended` |
| `E-201` | `T-BETA` | `U-70` (Dũng) | Finance | `active` |

Roles and assignments:

- `U-17`: **EmployeeViewer** in `T-ALPHA`, can read appropriate directory fields.
- `U-29`: **TeamManager** in `T-ALPHA`, manages assigned teams without automatically holding permission to view every salary.
- `U-34`: **HRReader** in `T-ALPHA`, holds permission to view salary with an approved purpose/relationship.
- `U-90`: **PayrollOperator** in `T-BETA`, permitted to access payroll data only in `T-BETA`.
- **hr-sync-worker:** workload updating designated attributes, without arbitrary permission to modify roles/tenants.

Hypothetical policy:

| Subject | Resource | Action/field | Outcome |
|---|---|---|---|
| `U-17` | `E-101` | read `displayName` | Permit |
| `U-17` | `E-101` | read `workEmail` | Permit as profile owner |
| `U-17` | `E-102` | read `salary` | Deny |
| `U-34` | `E-102` | read `salary` for approved HR purpose | Permit if conditions met |
| `U-34` | `E-201` | read `salary` | Deny due to tenant |
| `U-29` | `E-102` | update `displayName` | Permit if management permission and status are valid |
| `U-29` | `E-102` | update `salary` | Deny |
| `U-17` | `E-101` | update `tenantId` | Deny |
| `hr-sync-worker` | `E-101` | update `lastSyncAt` | Permit within assigned job |

This hypothetical table shows that **field policy is a function of subject, resource, field, action, context, and policy**, not a shared list of publicly exposed columns.

## 5. Field paths, nested objects, and schemas

A field can sit at multiple nesting levels:

~~~json
{
  "id": "E-101",
  "displayName": "An",
  "contact": {
    "workEmail": "an@example.test",
    "personalPhone": "000-000-000"
  },
  "compensation": {
    "salary": 42000,
    "bankAccount": "EXAMPLE-ACCOUNT-001"
  },
  "security": {
    "isTenantAdmin": false
  }
}
~~~

Field policy must explicitly identify:

- **displayName**
- **contact.workEmail**
- **contact.personalPhone**
- **compensation.salary**
- **compensation.bankAccount**
- **security.isTenantAdmin**

Never check only the parent field **compensation** and allow reading all child fields. A Permit for **workEmail** does not encompass `personalPhone`. Nor should **read:profile** act as a blanket Permit for every field when specifications call for granularity.

### 5.1. Preventing bypasses via path representations

Clients may use JSON Patch, GraphQL aliases, nested DTOs, differing key casing, or path notations. The system must **canonicalize field paths** against a controlled schema.

JSON Patch example:

~~~json
[
  { "op": "replace", "path": "/displayName", "value": "An N." },
  { "op": "replace", "path": "/security/isTenantAdmin", "value": true }
]
~~~

If the caller is permitted to edit only `displayName`, the second operation must be rejected before writing. Never check only the name **displayName** on JSON objects while ignoring **JSON Patch paths**; every update representation must share the same field authorization.

**Note:** JSON Pointer has escaping rules for **~** and **/**. When accepting paths, use a proper parser and valid field allowlist instead of naive string replacements that can create aliases or bypasses.

### 5.2. Unknown fields are also a state to handle

When a payload contains **__proto__**, **role**, **tenantId**, or non-schema keys, it must never be written silently. For sensitive update APIs, the safe choice is to **reject unknown fields** and save nothing, while validating types and values for permitted fields.

## 6. Designing field policies by action

Field policy is not limited to read/update. A field can leak indirectly through filter conditions or aggregated statistics.

| Action | Example | Authorization question |
|---|---|---|
| **read** | GET `employee.salary` | May the caller view the value? |
| **create** | POST employee with `compensation.salary` | May the caller set the field on creation? |
| **update** | PATCH `employee.salary` | May the caller modify the existing field? |
| **delete/unset** | JSON Patch remove `personalPhone` | May the caller delete the field? |
| **filter** | GET `employees?salary_gt=...` | May the caller infer info by salary? |
| **sort** | `sort=salary` | Does ordering leak relative salaries? |
| **search** | Search employees by private notes | Does the caller have permission to search inside that field? |
| **aggregate** | `COUNT` by salary threshold | Could data leak per group? |
| **export** | CSV with `salary`/`bankAccount` | May the caller export that field and those rows? |
| **audit/log** | Write before/after values to logs | Do log operators/users have permission to view them? |
| **compute** | Return `isHighIncome` flag from `salary` | Does derived output leak forbidden information? |

**Being allowed to read a field does not automatically grant export**, because exports can save thousands of values outside the app and create a new resource artifact. Similarly, **not being allowed to read salary** normally means you cannot freely filter/sort/aggregate on `salary` if those operations disclose info policy intends to keep secret.

### 6.1. Field permissions should be bound to resource type

Example permission catalog:

~~~text
employee:read
employee.field:displayName:read
employee.field:workEmail:read
employee.field:salary:read
employee.field:salary:update
employee.field:bankAccount:read
employee.field:bankAccount:update
employee.field:salary:export
employee.field:salary:filter
employee.field:salary:aggregate
~~~

This is an illustrative naming convention. Systems can also store **action + resourceType + fieldPath** as attributes rather than generating a physical permission code for every combination. What matters is clear semantics, avoiding role explosion, and controlling changes.

## 7. Policy precedence, default deny, and mandatory conditions

Field policies must define how rules combine. Example:

~~~text
Global guardrails:
  Deny all field access if subject is no longer active.
  Deny if subject and resource belong to different tenants (unless dedicated cross-tenant policy).
  Deny updates to tenantId, ownerId, security.isTenantAdmin on regular profile APIs.
  Deny field access when mandatory evaluation metadata is missing.

Object gate:
  Require employee:read or employee:update permission for the exact object/scope.

Field-specific rules:
  Permit displayName:read per granted directory permissions.
  Permit salary:read for HRReader with matching tenant assignment and HR purpose.
  Permit salary:update for CompensationManager via approved workflow.
  Permit bankAccount:read for PayrollOperator in a valid payroll job.

Default:
  No valid final Permit => do not disclose / do not modify field.
~~~

If a broad Permit rule conflicts with a global Deny, the combining algorithm must ensure **mandatory Denies cannot be overridden**. Never rely on incidental ordering in a policy array or hope some service runs checks earlier.

### 7.1. Policy targets must be exact

A rule for **salary** on **EmployeeProfile** does not automatically apply to a **salary** column on another resource type. Targets should include **resource type, field path, action, and scope**. If resource types use inheritance, define and test it explicitly.

### 7.2. ABAC and access purpose

An `HRReader` might view salary only while handling an assigned task within their managed tenant. A client-sent **purpose=payroll** parameter **is not proof on its own**. Purpose may need binding to a server-issued job/workflow with expiration, actor, and auditing.

### 7.3. Field conditions can change

If a profile transitions from `active` to `terminated`, or classification sensitivity increases, a prior `Permit` can become invalid. PIP/PDP must check sufficiently fresh data; cached field decisions must not outlive revocation tolerances.

## 8. PEP, PDP, PAP, PIP architecture for field policies

~~~mermaid
flowchart TD
    A["Client calls GET/PATCH Employee"] --> B["API/PEP: authenticate principal"]
    B --> C["Resolve resource in exact tenant"]
    C --> D["PDP: object + action permission"]
    D --> E{"Object Permit?"}
    E -- "No" --> X["Do not read/return/edit data"]
    E -- "Yes" --> F["PDP: per-field decisions"]
    G["PIP: role, membership, status, relation, classification"] --> D
    G --> F
    H["PAP: policy version and guardrails"] --> D
    H --> F
    F --> I{"Field decisions"}
    I --> J["READ: build DTO with only Permit fields"]
    I --> K["WRITE: reject non-Permit fields"]
    J --> L["Filtered response"]
    K --> M["Conditional UPDATE + audit"]
~~~

**PEP** can reside in API handlers, service layers, GraphQL field resolvers, query builders, serializers, workers, or data boundaries. **PDP** evaluates permissions, **PIP** supplies attributes, and **PAP** administers versioned policies.

A small system may implement this logic as in-app functions. What matters is not the number of microservices, but that **all access paths enforce the same policy at trusted points**.

### 8.1. Object gate before field policy

If the caller lacks permission on `E-201`, do not proceed to return **displayName** or **salary** merely because a field rule allows that field type in another tenant. Only fields explicitly designed as independently public may have separate access policies; that must be an **explicit resource and public API model**, never a silent bypass of the object gate.

### 8.2. Batch field decisions and versioning

The PDP can evaluate a set of fields in one call to reduce overhead. Results must bind to **subject, action, resource, tenant, field path, and policy version**. Never reuse `E-101.salary`'s `Permit` for `E-102.salary` or for `salary:export`.

## 9. Data return rules: omit, mask, null, or deny?

An API has four common ways to handle an unreadable field.

| Strategy | Example | When appropriate | Risk |
|---|---|---|---|
| **Omit field** | No `salary` key in JSON | DTO adapts per permission, avoids leaking values | Client must distinguish missing from `null` |
| **Mask/redact** | `salary: "**REDACTED**"` | UI contract requires indicating redacted data | Easy to confuse mask with real value; may leak format/length |
| **Null** | `salary: null` | Schema contract allows and documents it | `null` may mean "no salary yet," not "forbidden" |
| **Deny entire request** | `403` for explicit `salary` selection | Client explicitly requests forbidden field or resource is highly sensitive | Drops public data too, yet unambiguous on permissions |

No single option fits every API. Establish **stable semantics**: if a user calls default `GET` profile, return Permitted fields; if a user intentionally passes **fields=salary**, the API may return `403` instead of silently ignoring it. For updates containing a forbidden field, **reject the entire payload** under an atomic contract rather than quietly editing the rest.

### 9.1. Redaction must happen on the server

~~~json
{
  "id": "E-101",
  "displayName": "An",
  "department": "Finance"
}
~~~

This is the response for a directory-only viewer. **`salary`, `bankAccount`, and `managerNotes` do not exist in the response**, rather than being hidden via CSS after the server sent them.

A field masked with **REDACTED** still discloses value presence/absence; policy must decide whether revealing field existence is allowed.

### 9.2. Avoid uncontrolled reused serialized DTOs

Operations like `res.json(profileEntity)`, `return ormModel`, GraphQL default resolvers, or automatic `toJSON` can emit extra fields when schemas/models grow. Use **explicit response projections** or serializers driven by field decisions; when adding new fields, default to **non-public** until a clear policy exists.

## 10. TypeScript: field policy for read APIs

Illustrative example for **GET /api/employees/:id**. `profileRepo`, `authz`, and `audit` are real-system interfaces, not runnable standalone code. `requireAuthentication` middleware produces the authenticated principal and membership-checked active tenant.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";
type ReadField = "displayName" | "department" | "workEmail" |
                 "salary" | "bankAccount" | "managerNotes";

type Principal = {
  userId: string;
  activeTenantId: string;
  enabled: boolean;
};

type EmployeeMeta = {
  id: string;
  tenantId: string;
  userId: string;
  department: string;
  status: "active" | "suspended" | "terminated";
  version: number;
};

type EmployeeRecord = EmployeeMeta & {
  displayName: string;
  workEmail: string;
  salary: number;
  bankAccount: string;
  managerNotes: string;
};

const DEFAULT_READ_FIELDS: readonly ReadField[] = [
  "displayName", "department", "workEmail",
  "salary", "bankAccount", "managerNotes"
];

async function readEmployeeForPrincipal(
  subject: Principal,
  employeeId: string
): Promise<Record<string, unknown> | null> {
  const metadata: EmployeeMeta | null =
    await profileRepo.getMetadataWithinTenant({
      id: employeeId,
      tenantId: subject.activeTenantId
    });
  if (!metadata) return null;

  const objectDecision: Effect = await authz.decideObject({
    subject, action: "employee:read", resource: metadata
  });
  if (objectDecision !== "Permit") {
    // Transient Indeterminate error path must be distinguished
    // from Deny in production handlers.
    throw new Error("EMPLOYEE_READ_NOT_PERMITTED");
  }

  const fieldDecisions = await authz.decideFields({
    subject, action: "employee.field:read",
    resource: metadata, fieldPaths: DEFAULT_READ_FIELDS
  });

  // Do not return data when mandatory policy evaluation is incomplete.
  if (DEFAULT_READ_FIELDS.some(
    f => fieldDecisions[f] === "Indeterminate" ||
         fieldDecisions[f] === undefined
  )) {
    throw new Error("FIELD_AUTHORIZATION_UNAVAILABLE");
  }

  // Fetching the full record in the trusted layer requires protecting
  // DB credentials, memory, logging, and serialization paths.
  const record: EmployeeRecord =
    await profileRepo.getRecordWithinTenant({
      id: employeeId, tenantId: subject.activeTenantId
    });

  const dto: Record<string, unknown> = { id: metadata.id };
  for (const field of DEFAULT_READ_FIELDS) {
    if (fieldDecisions[field] === "Permit") {
      dto[field] = record[field];
    }
  }
  return dto;
}
~~~

**Important note on the example:** This code shows how to decide fields and **serialize only Permitted fields**. Production should avoid reading `bankAccount` unnecessarily by building a **query projection from the allowed field list**, using a server-controlled column list—never concatenating client-supplied column names. If the object changed or permissions were revoked between metadata lookup and content fetch, use a snapshot/version fence or recheck close to response time.

Here, **id** is also assumed returnable once object read is Permitted. If ID or metadata requires its own policy, include it in `fieldDecisions`. **Deny** causes the field to be omitted; **Indeterminate** triggers an error rather than becoming `Permit`.

### 10.1. Meaningful HTTP handling

A handler should distinguish:

- Object not found in scope: `404`.
- Object `Deny`: `403` or `404` per existence-hiding policy.
- Field Denied in default response: omit/mask per contract.
- PDP/PIP error or `Indeterminate` result: return no fields; typically `503` per contract.
- Success: return DTO containing only permitted fields.

The illustrative code collapses object errors into an exception for brevity; production should use typed decisions/errors and avoid accidentally returning `500` or leaking reason codes to callers.

### 10.2. Never decide from client-advertised fields

A client can pass **?fields=salary,bankAccount**. The backend must parse the field list against the schema, check **read permission for each field**, and only then query/serialize. Query projection is not proof of permission.

## 11. TypeScript: preventing mass assignment on PATCH

Suppose the endpoint allows editing only **displayName** and **workEmail** in normal flows; salary, bankAccount, tenantId, and isTenantAdmin require separate workflows.

A safe approach uses a **fixed allowlist** and rejects **the entire payload** if unknown or unauthorized fields appear. Never use **Object.assign(employee, req.body)** or **ORM.update({data: req.body})**.

~~~ts
type EditableField = "displayName" | "workEmail";
const EDITABLE_FIELDS = new Set<string>([
  "displayName", "workEmail"
]);

type ValidatedPatch = Partial<Record<EditableField, string>>;

function parsePatch(body: unknown): ValidatedPatch | null {
  if (!body || typeof body !== "object" || Array.isArray(body) ||
      Object.getPrototypeOf(body) !== Object.prototype) {
    return null;
  }

  const input = body as Record<string, unknown>;
  const keys = Object.keys(input);
  if (keys.length === 0 || keys.length > 2) return null;

  const patch: ValidatedPatch = {};
  for (const key of keys) {
    if (!EDITABLE_FIELDS.has(key)) return null;
    const value = input[key];
    if (typeof value !== "string" ||
        value.length < 1 || value.length > 200) return null;
    if (key === "displayName") patch.displayName = value;
    if (key === "workEmail") patch.workEmail = value;
  }
  return patch;
}

app.patch(
  "/api/employees/:id",
  requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;
    const patch = parsePatch(req.body);
    if (!patch) {
      return res.status(422).json({ code: "INVALID_FIELDS" });
    }

    const employee = await profileRepo.getMetadataWithinTenant({
      id: req.params.id,
      tenantId: subject.activeTenantId
    });
    if (!employee) return res.sendStatus(404);

    try {
      const objectEffect: Effect = await authz.decideObject({
        subject, action: "employee:update", resource: employee
      });
      if (objectEffect === "Deny") return res.sendStatus(403);
      if (objectEffect !== "Permit") {
        return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
      }

      for (const field of Object.keys(patch) as EditableField[]) {
        const effect: Effect = await authz.decideField({
          subject, action: "employee.field:update",
          resource: employee, fieldPath: field,
          proposedValue: patch[field]
        });
        if (effect === "Deny") return res.sendStatus(403);
        if (effect !== "Permit") {
          return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
        }
      }
    } catch {
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }

    // Repo updates only allowlisted columns, using parameter binding
    // and tenant, status, version conditions.
    const changed = await profileRepo.updateAllowedFields({
      id: employee.id,
      tenantId: employee.tenantId,
      expectedVersion: employee.version,
      patch
    });
    if (!changed) {
      return res.status(409).json({ code: "STATE_CHANGED" });
    }
    return res.status(204).send();
  }
);
~~~

**Limitations of the example:** `parsePatch` checks only types and minimal lengths; production must validate emails, normalize data per business logic, and handle Unicode/canonicalization where needed. `updateAllowedFields` must map keys to hardcoded column names, never concatenating column names from input. Other fields such as salary need **dedicated endpoints/workflows** with corresponding permissions, approvals, and transactions—never open them by editing `EDITABLE_FIELDS` while forgetting policy.

### 11.1. Payloads with forbidden fields must cause zero side effects

~~~json
{
  "displayName": "Bình M.",
  "tenantId": "T-BETA",
  "isTenantAdmin": true
}
~~~

In the example, **the entire payload is rejected**. Never silently update `displayName` first and only later discover `tenantId` is unauthorized. If a product supports per-field partial success, it needs a dedicated contract, per-field auditing, and guarantees that no forbidden field is written.

### 11.2. Create differs from update

Fields like `createdBy`, `tenantId`, or `createdAt` are usually **assigned by the server on creation** and not client-controllable. `employee:create` permission does not grant submitting arbitrary fields in `POST`. For `PATCH`, distinguish `replace`, `remove/unset`, `append`, and specific array/nested-JSON operations if they carry different security semantics.

## 12. SQL and database column privileges

Field policies are enforced primarily at the business layer, yet the database can provide an additional defense layer.

### 12.1. Queries selecting only needed columns

~~~sql
-- Example: directory endpoint returns only non-sensitive fields
-- and is already server-authorized for the corresponding object scope.
SELECT e.id, e.display_name, e.department
FROM employee_profiles AS e
WHERE e.tenant_id = :verified_tenant_id
  AND e.id = :employee_id;
~~~

A `SELECT *` returning an ORM entity creates excessive data exposure whenever the table adds a new column. Using explicit projection reduces accidental exposure, yet **still requires authorization** for objects and fields.

### 12.2. Column GRANTs in PostgreSQL

~~~sql
-- Illustrative GRANT SELECT on non-sensitive columns
-- for a separate DB role serving only directory lookups.
GRANT SELECT (id, tenant_id, display_name, department)
ON TABLE employee_profiles
TO directory_reader;

-- Do not grant SELECT on the whole table or salary/bank_account
-- to directory_reader without need.
~~~

**Important limitation:** Column-level privileges do not replace row/tenant checks or object-level authorization. If all application requests share a single DB role able to read `salary`, you cannot rely solely on DB `GRANT`s to decide whether an end user has salary permission. API/service policies and workload-scoped credentials are needed.

### 12.3. VIEWs and Row-Level Security

An `employee_directory` view projecting only `id`, `display_name`, and `department` helps separate directory data from payroll data. **Row-Level Security (RLS)** controls rows; **column privileges/views** control columns. They supplement business field policies, especially with multiple user types and workloads.

Notes:

- Roles with bypass privileges or table ownership may have special RLS behavior.
- Views require checking owner/invoker security, schema/`search_path`, and source privileges for your DB version.
- Tenant isolation via session variables does not protect if an attacker can execute arbitrary SQL with that same database credential.
- Field policies conditioned on **purpose**, **owner**, or **workflow** cannot always be expressed solely via column `GRANT`s.

### 12.4. Field updates must constrain both columns and rows

~~~sql
UPDATE employee_profiles
SET display_name = :validated_display_name,
    version = version + 1
WHERE id = :employee_id
  AND tenant_id = :verified_tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING id, version;
~~~

This SQL illustrates updating only **display_name**. The caller still requires `Permit` for `employee:update` and `employee.field:displayName:update`, checking relationship/owner when policy requires. If updated row count is `0`, never report success; handle conflict or `Deny` per contract.

## 13. GraphQL field authorization

GraphQL lets clients pick fields, making it especially prone to leaks if an object resolver returns a model holding sensitive data and default resolvers read properties automatically.

~~~graphql
query {
  employee(id: "E-102") {
    id
    displayName
    salary
    compensation {
      bankAccount
    }
  }
}
~~~

This request may be valid at **employee:read** while lacking permission to read `salary` or `bankAccount`. The pipeline must ensure:

1. Object resolvers verify principal, tenant, and object permissions.
2. Resolvers for **salary** check field permissions or use policy-filtered data.
3. Nested field **compensation.bankAccount** has its own policy.
4. Aliases, fragments, interfaces, unions, `node(id)`, and batched queries create no bypasses.
5. Denied fields return errors/`null` per GraphQL schema contract without leaking sensitive values into extensions/logs.
6. DataLoaders/caches never serve a previous principal's sensitive response to a subsequent principal.

### 13.1. Aliases do not create permissions

~~~graphql
query {
  employee(id: "E-102") {
    publicName: displayName
    hiddenValue: salary
  }
}
~~~

Even though the client aliases `hiddenValue`, the underlying field remains **salary**. Field policies must key off **schema field identity / canonical field paths**, never response alias names.

### 13.2. Nullable and non-null fields

In GraphQL, a Denied resolver may return `null` plus an error per contract, yet if the field is declared non-null, the error can propagate to the object/parent. Schema design for sensitive fields must account for authorization and null propagation; never let default serialization return the real value and attempt client-side hiding.

### 13.3. Introspection is not a security mechanism

Enabling/disabling introspection does not replace per-field authorization. Users can discover field names through many sources; **knowing the name `salary` must not make it readable**. Test resolvers and actual data-fetching paths.

## 14. Filtering, sorting, search, and inference attacks

A subtle flaw: an API omits `salary` from responses yet still lets users filter by `salary`:

~~~http
GET /api/employees?salaryGreaterThan=100000 HTTP/1.1
Authorization: Bearer <TEST_TOKEN>
~~~

If the response returns the exact employees matching the predicate, a user can deduce whether salaries sit above/below thresholds without ever reading the value. Repeating threshold queries reveals the value range.

Similarly:

- **sort=salary** discloses relative ordering.
- **countBySalaryBand** can leak distribution or edge individuals.
- **search=secret phrase** against `managerNotes` leaks existence of sensitive content.
- **autocomplete** can surface snippets from forbidden fields.
- **facets/aggregations** can leak counts of objects in sensitive categories.

### 14.1. Dedicated query policies

Permissions can be separated into:

| Permission | Behavior |
|---|---|
| `salary:read` | Read salary directly |
| `salary:filter` | Use filter predicates on salary |
| `salary:sort` | Sort by salary |
| `salary:aggregate` | Compute aggregated statistics on salary |
| `salary:export` | Export salary |
| `salary:update` | Modify salary |

Each action does not necessarily need a physical permission code, yet policy must govern it. Curb inference using minimum group sizes, aggregation policies, rate limits, or dedicated protections when required by the threat model; **rate limiting does not replace authorization**.

### 14.2. Collection scope before using fields

A user permitted to filter by **department** may still view results only within their granted tenant and object set. Never compute a global `COUNT` first and filter visible items afterward. Query planners and search indexes must enforce **row visibility + field query policy** before exposing results.

## 15. Exports, batches, background jobs, and derived files

An export API can generate a CSV spanning many profiles rather than returning one JSON object.

~~~text
id,displayName,department,salary,bankAccount
E-101,An,Finance,42000,EXAMPLE-ACCOUNT-001
E-102,Bình,Engineering,51000,EXAMPLE-ACCOUNT-002
~~~

For a directory-only user, this file is a **field-level leak** even though the main directory API omits `salary` and `bankAccount`.

Safe export workflow:

1. Check **function-level permission** (`employee:export`) by tenant/workflow.
2. Build **row visibility scope** and determine the eligible collection.
3. Check **field export policy** per column and per item where needed.
4. Determine allowed columns **on the server**, never trusting client-chosen columns as authorization.
5. Workers verify job, delegation, tenant, and active policy/version per contract.
6. Output files have dedicated access controls, expiration, auditing, and revocation.
7. Never include forbidden fields in files, logs, metadata, previews, or download links.

### 15.1. Bulk updates also need field-level checks

A batch PATCH can span multiple employees and differing fields. The server must check **every object and every field requested for update**. Under all-or-nothing, one forbidden field causes **the entire batch to write nothing**. Under partial success, clearly record which items/fields succeeded without leaking out-of-scope metadata.

### 15.2. Imports must not self-grant permissions

CSV imports containing `role`, `salary`, `tenantId`, or `isAdmin` require dedicated policy checks. Holding `employee:import` does not grant modifying every field; require role assignments, target role allowlists, and approvals where applicable.

### 15.3. Broad worker credentials are not user permissions

A worker needing technical `SELECT` privilege on the payroll table cannot arbitrarily export all salaries for any caller. Workers must enforce job scopes and field policies, or be isolated into narrowly scoped single-purpose workloads.

## 16. Derived fields and outbound data transmission

Field policies must account for **derived fields**: values not directly equal to a sensitive column, yet computed from it.

Example:

~~~json
{
  "salary": null,
  "isHighIncome": true,
  "salaryBand": "100k+"
}
~~~

Hiding `salary` while returning `isHighIncome` and `salaryBand` can still reveal information policy intends to protect. Derived fields require dedicated permissions/classifications, or explicit policy approval to publish aggregated brackets.

Commonly overlooked channels:

- Email templates and push notifications.
- Logs, traces, APM attributes, and error reports.
- Object caches, CDNs, shared memory, or Redis.
- GraphQL error extensions.
- SSR HTML, hydration JSON, frontend state, browser storage.
- BI dashboards, search indexes, event streams, audit exports.
- Outbound webhooks and integration payloads.
- CSVs, PDFs, temporary files, object-storage metadata, and signed URLs.

**Sensitive fields appearing in an untrusted channel remain an exposure**, even if the primary API enforces field policies properly.

### 16.1. Data minimization

Minimize fetching, holding, and passing fields a workflow does not need. Never log `salary` or `bankAccount` just to debug an unrelated bug. For audit data, prefer decision codes, field paths, versions, actors, and protected references rather than full values.

## 17. Caching and changing permissions

Field policies can change over time:

- User has role revoked or leaves the tenant.
- `HRReader` is unassigned from payroll duties.
- Employee changes department, owner, or status.
- Field classification rises in sensitivity.
- PAP publishes policy v9 with a new `Deny` rule.
- An export job runs after permissions were revoked.

### 17.1. Caches must bind field sets and principals

Never cache the entire `EmployeeProfile` (including `salary`) under **employeeId** and serve it to others. An appropriate decision/response key considers:

~~~text
principalId + tenantId + resourceId + action +
requestedFieldSet + object/attributeVersion + policyVersion +
relevantContext
~~~

Even with an exact key, permissions can still be revoked. Use TTLs, cache invalidation, version fences, or **no caching** for sensitive data depending on the threat model.

### 17.2. HTTP caching and SSR

Private responses need appropriate HTTP caching policies, such as **Cache-Control: private, no-store** when caching must be avoided. Never let CDNs/shared caches serve an HR response containing salary to a Viewer. With server-side rendering, apply field policies **before serializing HTML/hydration state**.

### 17.3. Field policy version drift

PDP-A uses policy v9 forbidding `salary:read`, while PDP-B still serves v8 returning `Permit`. For sensitive fields, the PEP may require a **minimum policy version**, reject stale decisions, and record drift. Never pick `Permit` simply because one replica returned `Permit`.

### 17.4. Attribute freshness

Attributes such as roles, tenant memberships, classifications, and object statuses must satisfy freshness contracts. If you do not know whether the source remains valid, never reuse cached `Permit`s beyond designed bounds.

## 18. TOCTOU: field decisions and write operations

A PATCH request may receive `Permit` while `employee.status=active`, yet the account becomes `suspended` before write time. Another request might change the owner or bump the profile's version.

For write operations, you must:

- Identify authorization conditions depending on mutable state.
- Use transactions or **conditional UPDATEs** checking tenant/status/version.
- Never reuse old field permissions after role/membership revocation outside the freshness contract.
- When verifying relationships from external systems, design reauthorization/version fences close to commit.
- Report success only when affected row count and auditing match the contract.

~~~mermaid
sequenceDiagram
    participant API as API/PEP
    participant PDP as PDP
    participant DB as Employee DB
    participant W as Another workflow

    API->>DB: Read E-101 status=active, version=5
    API->>PDP: employee.field:displayName:update
    PDP-->>API: Permit
    W->>DB: E-101 becomes suspended, version=6
    DB-->>W: Committed
    API->>DB: UPDATE WHERE version=5 AND status=active
    DB-->>API: 0 rows / conflict
~~~

**Optimistic concurrency alone does not resolve membership or IAM permission revocation** when permission sources live outside the database. Design dedicated controls for permission changes requiring immediate effect.

## 19. Fail closed: missing attributes or PDP/PIP failures

| Scenario | Semantics | PEP behavior |
|---|---|---|
| Valid field `Permit` | Policy allows action on specific field | May read/write field within that scope |
| Field `Deny` | Policy refuses | Do not read/write field |
| `NotApplicable` | No matching grant rule | Default deny for field |
| `Indeterminate` | Missing data, policy error, or unevaluatable | No Permit; respond/omit per fail-safe contract |
| PDP/PIP unavailable | No trustworthy decision | Do not emit/write field; typically transient error |
| Policy version too old | Decision fails minimum validity | Reject Permit |
| Object state changed at write | Decision relied on stale metadata | Conditional write/transaction blocks |

**Fail closed** at the field level means never letting sensitive fields cross the protection boundary or get modified without a valid `Permit`. A system may be designed to return remaining public fields when one field lacks permission, yet **must never silently treat `Indeterminate` as a valid `Deny` and claim complete success if the contract requires completeness**.

### 19.1. Avoid leaking data via error messages

Never return stack traces or messages like **salary access denied for user U-17 because employee E-201 is in T-BETA and salary=...**. Public responses should use generic error codes; internal audits record reason codes with appropriate read access controls.

## 20. Auditing and observing field policies

A system with field-level authorization should audit both **policy changes** and **runtime decisions**.

| Audit field | Example | Purpose |
|---|---|---|
| `actorId` / `actorType` | `U-34` / `user` | Authenticated subject |
| `action` | `employee.field:read` | Action |
| `resourceType`/`resourceId` | `EmployeeProfile`/`E-102` | Resource |
| `fieldPath` | `salary` | Requested field |
| `verifiedTenantId` | `T-ALPHA` | Verified scope |
| `decision` | `Deny` | `Permit`/`Deny`/`Indeterminate` |
| `reasonCode` | `NO_SALARY_READ_GRANT` | Internal explanation |
| `policyVersion` | `v9` | Actually applied policy |
| `attributeVersion` | `membership v42` | Critical data source |
| `requestId` | `req-field-901` | Correlation |
| `enforcementOutcome` | `OMITTED`/`BLOCKED` | Whether field was exposed or updated |

Example:

~~~json
{
  "requestId": "req-field-901",
  "actorId": "U-17",
  "action": "employee.field:read",
  "resourceType": "EmployeeProfile",
  "resourceId": "E-102",
  "fieldPath": "salary",
  "verifiedTenantId": "T-ALPHA",
  "decision": "Deny",
  "reasonCode": "NO_SALARY_READ_GRANT",
  "policyVersion": "v9",
  "enforcementOutcome": "OMITTED"
}
~~~

**You do not need to log `salary` or `bankAccount` values** to prove a `Deny`. Restrict log access and retention, and prevent sensitive metadata from becoming public. When a field policy is modified, record **old/new versions, permission diffs, actor, reviewer, approval, and scope**.

### 20.1. Useful metrics

- Counts of field `Permit`/`Deny`/`Indeterminate` decisions by action and resource type.
- Number of update payloads rejected for unknown or forbidden fields.
- Rate of responses missing fields per contract and reasons.
- Attempts to filter/sort/export on sensitive fields.
- PDP/PIP error rates, policy version drift, and stale permissions.
- Count of post-Deny side effects detected by tests (target: 0).
- Blocked export jobs and columns governed by policy.

Do not automatically assume malicious intent solely from a `Deny`; inspect workflow, context, and anomalous patterns.

## 21. Common field policy mistakes

### Mistake A: Frontend hides field while backend sends the value

~~~ts
// WRONG: returning full ORM entity and hiding salary in UI.
res.json(employee);
~~~

**Fix:** Server-side serializer/DTO projects only Permitted fields.

### Mistake B: Object read Permit means all fields are readable

Having `employee:read` does not grant `salary:read` or `bankAccount:read`. Sensitive fields require dedicated field policies.

### Mistake C: Mass assignment on updates

~~~ts
// WRONG: client-controlled body may include ownerId,
// tenantId, role, or isTenantAdmin.
await db.employees.update(req.params.id, req.body);
~~~

**Fix:** Validate schemas, reject unknown fields, check each field, and use repository update projections/allowlists.

### Mistake D: Checking field name only, forgetting object and tenant

`HRReader` in `T-ALPHA` holds `salary:read` yet views `E-201` in `T-BETA`. **Fix:** Object/tenant gates must run before field policies.

### Mistake E: Read grant used as write permission

User may view `workEmail` without permission to modify it; API still accepts PATCH. **Fix:** Separate **read/update/delete/unset** actions.

### Mistake F: GraphQL default resolvers expose fields

Root resolver protects the object while `salary` resolves automatically. **Fix:** Policy-controlled field resolvers or projections.

### Mistake G: Hiding salary yet allowing filter/sort by salary

Caller infers salary levels via counts or ordering. **Fix:** Enforce query policies for sensitive fields.

### Mistake H: CSV/BI/webhooks include sensitive columns

JSON API filters properly while export uses `SELECT *` or a different mapping. **Fix:** Apply field decisions across every output channel.

### Mistake I: JSON Patch bypasses field allowlists

Object-style PATCH is checked, yet `/security/isTenantAdmin` in JSON Patch is processed by a generic library. **Fix:** Canonicalize/validate every operation and field path.

### Mistake J: Cached responses shared across roles/tenants

HR receives a response with salary, then CDN serves it to Viewer. **Fix:** HTTP cache policies, keys by principal/scope/field set, and avoid caching ultra-sensitive data unless guaranteed.

### Mistake K: Null and redaction misunderstood

Client treats `salary: null` as "employee has no salary yet" when access was actually unauthorized. **Fix:** Contract clearly distinguishes `null`/missing/redacted.

### Mistake L: Newly added fields auto-serialize

ORM entity gains `nationalId`; API returns the full object by default. **Fix:** Default-deny response schemas and tests on field additions.

### Mistake M: Failing to check side effects after Deny

Server returns 403 yet already updated `displayName` before spotting `salary` in payload. **Fix:** Validate and authorize the entire payload before transactions/updates.

### Mistake N: Derived data leaks forbidden values

`salary` is hidden while `salaryBand` and `isHighIncome` are returned. **Fix:** Classify and control derived fields.

## 22. Field policy test matrix

Assume two tenants `T-ALPHA` and `T-BETA`, profiles `E-101`/`E-102`/`E-201`; `U-17` is `EmployeeViewer`, `U-34` is `HRReader` in `T-ALPHA`, `U-90` is `PayrollOperator` in `T-BETA`. A manager role exists with permission to edit `displayName` per assignment and policy, without `salary:update`. Test artifacts use synthetic data.

| # | Test case | Expected result |
|---|---|---|
| 1 | Unauthenticated user GETs `E-101` | Returns no protected data, proper AuthN failure |
| 2 | `U-17` reads `E-101` with object read | Returns only granted fields |
| 3 | `U-17` requests `E-102.salary` directly | Does not return salary without grant |
| 4 | `HRReader` `U-34` reads `E-102.salary` in valid workflow | May Permit if policy and scope hold |
| 5 | `U-34` attempts reading `E-201.salary` in `T-BETA` | Denied before field data |
| 6 | `U-17` has `displayName` read without `salary:read` | DTO omits salary |
| 7 | User has `salary:read` yet lacks `employee:read` on `E-102` | Cannot bypass object gate |
| 8 | GET profile returns entire ORM entity | Test fails if unpermitted field appears |
| 9 | UI CSS hides `bankAccount` while JSON still includes it | Test fails for data exposure |
| 10 | GET `?fields=salary` without permission | Rejected/omitted per contract, no value |
| 11 | GET `?fields=displayName,salary` when salary forbidden | Contract-compliant response, no salary leak |
| 12 | GET nested field `compensation.bankAccount` | Checks exact nested path |
| 13 | GraphQL alias `hiddenValue:salary` | Does not bypass policy |
| 14 | GraphQL fragment containing `salary` | Does not bypass field resolver |
| 15 | GraphQL `node(id)` returns salary via alternate path | Same policy applied |
| 16 | GraphQL nested `compensation.bankAccount` | Cannot read via child resolver without permission |
| 17 | GraphQL non-null field Denied | No data leaked; contract-compliant null/error propagation |
| 18 | DataLoader shares cache between `U-34` and `U-17` | Does not reuse salary out of scope |
| 19 | User reads `workEmail` yet PATCHes without update grant | Denied, data unchanged |
| 20 | Manager edits `displayName` with permission | Updates only that field |
| 21 | Manager sends `displayName` and `salary` in one PATCH | Atomic reject, `displayName` unchanged too |
| 22 | Client sends `tenantId=T-BETA` | Resource does not move tenants |
| 23 | Client sends `isTenantAdmin=true` | No privilege escalation |
| 24 | Client sends `__proto__` or unknown property | Rejected, no write |
| 25 | JSON Patch `replace /security/isTenantAdmin` | Denied |
| 26 | JSON Patch `remove /compensation/salary` | Denied without remove permission |
| 27 | Client sends nested object with forbidden field | No bypass via nesting |
| 28 | Client sends unusual array/map field path | Rejected by parser/canonicalization |
| 29 | Valid field update on cross-tenant resource | Denied |
| 30 | Object changes status after field Permit | Conditional UPDATE prevents wrong write |
| 31 | Update role revoked before request | Does not use expired cached Permit |
| 32 | PDP/PIP unavailable during `salary:read` decision | Does not return salary, safe failure |
| 33 | `Indeterminate` due to missing classification | Does not auto-Permit |
| 34 | PDP returns field Permit from stale policy | Version fence blocks per contract |
| 35 | User runs `sort=salary` without sort permission | Denied or query blocked |
| 36 | User repeatedly filters `salaryGreaterThan` | Cannot infer via ungranted filter |
| 37 | Out-of-scope `COUNT`/facet on salary | Leaks no unauthorized statistics |
| 38 | Search index has `managerNotes` snippets | Omits unauthorized snippets |
| 39 | Export CSV includes `salary` for directory-only user | Does not export salary |
| 40 | Export via worker using broad credential | Enforces job scope and field export policy |
| 41 | Download job ID belonging to another user | Cannot read output file out of scope |
| 42 | Batch update includes one forbidden field | All-or-nothing/partial per contract |
| 43 | Profile import includes sensitive `salary`/`role` targets | Does not assign unauthorized fields |
| 44 | SSR HTML/hydration contains `bankAccount` | Test fails for unauthorized user |
| 45 | Shared CDN cache holds HR response's salary | Not served to Viewer |
| 46 | Notification/webhook includes salary outside field policy | Test catches secondary-channel leak |
| 47 | Response includes `isHighIncome` leaking salary | Derived field policy enforced |
| 48 | API returns 403 yet DB salary changed | Test fails: unauthorized side effect |
| 49 | `salary:read` Deny audit | Has actor/action/object/field/version, no salary value |
| 50 | Adding new `nationalId` field to ORM | Not auto-exposed without policy/schema |
| 51 | User uses salary read permission to invoke salary export | Export checks separate permission |
| 52 | Worker updates `lastSyncAt` | Does not automatically gain read on entire profile |

### 22.1. Testing across three layers

- **Function-level:** Is the caller allowed to invoke the specific GET/PATCH/export/query API?
- **Object-level:** Does the caller have permission on the exact `E-101`/`E-102`/`E-201` and tenant?
- **Field-level:** Which fields may the caller read/edit, via which representations and channels?

A field policy test cannot assert only **HTTP 403**: it must inspect **JSON payloads, nested fields, DB contents, CSVs, job queues, SSR output, caches, logs, and audits**. Without a `Permit` for a field, that field must never be exposed or modified.

### 22.2. Integration test example

~~~ts
describe("Employee field policy", () => {
  it("does not expose salary to directory viewer", async () => {
    const response = await request(app)
      .get("/api/employees/E-102")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect(response.status).toBe(200);
    expect(response.body).not.toHaveProperty("salary");
    expect(response.body).not.toHaveProperty("bankAccount");
  });

  it("rejects mass-assignment payload atomically", async () => {
    const before = await testDb.getEmployee("E-101");

    const response = await request(app)
      .patch("/api/employees/E-101")
      .set("Authorization", "Bearer TEST_TOKEN_MANAGER")
      .send({
        displayName: "Updated name",
        isTenantAdmin: true
      });

    expect([403, 422]).toContain(response.status);
    const after = await testDb.getEmployee("E-101");
    expect(after.displayName).toBe(before.displayName);
    expect(after.isTenantAdmin).toBe(before.isTenantAdmin);
  });

  it("does not allow cross-tenant field access", async () => {
    const response = await request(app)
      .get("/api/employees/E-201")
      .set("Authorization", "Bearer TEST_TOKEN_HR_ALPHA");

    expect([403, 404]).toContain(response.status);
    expect(response.text).not.toContain("PRIVATE_SALARY_E201");
  });
});
~~~

The tokens are test fixture placeholders. Expecting **salary** to be absent in responses reflects the example policy; applications using masking/null instead of omission must adjust assertions to match their contract while ensuring real values never leak.

## 23. Scenario exercise

An HR SaaS has an `employee_profiles` table containing `id`, `tenant_id`, `display_name`, `work_email`, `salary`, `bank_account`, `manager_notes`, and `is_tenant_admin`. The frontend displays:

- Employees view name/department.
- HR reads salary per assignment.
- Payroll reads `bankAccount`.
- Managers edit `displayName`.

The development team builds the APIs:

~~~ts
app.get("/api/employees/:id", requireAuthentication,
  async (req, res) => {
    const employee = await db.employees.findById(req.params.id);
    res.json(employee);
  }
);

app.patch("/api/employees/:id", requireAuthentication,
  async (req, res) => {
    await db.employees.update(req.params.id, req.body);
    res.sendStatus(204);
  }
);
~~~

The UI uses CSS to hide `salary` and `bankAccount` from users without HR/Payroll roles. The system has two tenants and a GraphQL endpoint backed by a similar `EmployeeProfile` model.

**Questions:**

1. Identify at least eight object-level and field-level authorization issues.
2. Design a permission map for **read**, **update**, and **export** across `displayName`, `salary`, and `bankAccount`.
3. State the rules for sourcing tenant and object metadata from trusted server sources.
4. Propose a serializer/DTO strategy when a user lacks `salary:read`.
5. Design validation for PATCH when the body contains `displayName` and `isTenantAdmin`.
6. Propose how to protect GraphQL `salary`/nested `bankAccount` and aliases.
7. May someone unauthorized to read `salary` filter/sort by `salary`? What risks must be considered?
8. If HR's permissions are revoked between creating an export and the worker executing it, what must the system do?
9. Propose at least six negative tests and explain how to prove **zero side effects**.

### Suggested solutions

**1. Issues:** AuthN only; no tenant verification; no object checks; GET returns raw entity; UI hides after data already arrived; PATCH accepts full body; allows modifying `isTenantAdmin`, `salary`, owner/tenant; no role/field-action checks; lacks transactions/concurrency; GraphQL has bypasses; missing export/cache/audit protections.

**2. Permission map:** Each field has separate read and update permissions, plus separate export where business requires. Managers may update `displayName` within object scope; HR gets `salary:read` by tenant/assignment; Payroll gets `bankAccount:read` in the appropriate workflow; no role gets general security-field update permission unless explicitly granted.

**3. Tenant/source:** Obtain principal via AuthN, verify tenant membership, query profile by ID + verified tenant, load owner/status from DB and role assignments from IAM/PIP.

**4. Serializer:** Explicit DTO adding only Permitted fields; one option omits `salary` and `bankAccount`; never return full object and hide with CSS.

**5. PATCH:** Reject unknown/forbidden fields before updating; if payload includes `isTenantAdmin`, fail the whole request under an atomic contract; never update `displayName` first and error afterward.

**6. GraphQL:** Object and sensitive field resolvers, nested fields, aliases/fragments/node/batches enforce the same policy. Never let default resolvers expose values.

**7. Query inference:** Filtering/sorting can leak `salary` via ordering/counts; enforce field query permissions or approved statistical limits.

**8. Async:** Workers check job identity, tenant, field export permission, and revocation per contract at execution time; never export files from expired cached `Permit`s.

**9. Tests:** Cross-tenant GET, Viewer GET salary, PATCH `isTenantAdmin`, mixed PATCH, GraphQL alias salary, CSV export salary, salary filter, stale cache, SSR leakage, and asserting DB/jobs/files stay unchanged after Deny.

## 24. Field policy implementation checklist

- [ ] Identify sensitive fields, nested paths, derived fields, and data classifications.
- [ ] Distinguish function permissions, object permissions, and field permissions.
- [ ] Separate read, create, update, unset, filter, sort, aggregate, and export in policies.
- [ ] Check principal, tenant, owner/relationships, and object gate before field decisions.
- [ ] Base RBAC roles and ABAC conditions on trusted sources; never trust client-sent purpose/tenant.
- [ ] Default deny for new fields or fields lacking rules; global Denies cannot be overridden.
- [ ] Response DTOs/serializers emit only Permitted fields, never whole ORM entities.
- [ ] Explicitly choose omit, redact, `null`, or deny-whole-request and document semantics.
- [ ] Prevent sensitive data from appearing in HTML, hydration, caches, logs, or telemetry.
- [ ] GraphQL resolvers, aliases, fragments, nested fields, and DataLoaders obey policy.
- [ ] PATCH/POST enforce allowlist schemas, reject unknown/forbidden fields, and validate every field.
- [ ] JSON Patch/nested paths are canonicalized and checked against target fields.
- [ ] DB updates bind tenant, status, version, and only permitted columns.
- [ ] Use SQL projections, views/column GRANTs/RLS as complementary defense layers.
- [ ] Lists, search, filters, sorting, counts, facets, and aggregates never leak fields via inference.
- [ ] Exports/CSVs/webhooks/workers/batches use only Permitted fields and objects.
- [ ] Field decisions/caches bind principal, action, resource, field set, tenant, and policy version.
- [ ] Handle revocation, attribute freshness, policy drift, and TOCTOU according to risk.
- [ ] PDP/PIP unavailability never leaks or modifies unauthorized fields.
- [ ] Audits log `fieldPath`, decision, actor, and `policyVersion` without unnecessary sensitive values.
- [ ] Test direct APIs, GraphQL, SSR, exports, unknown fields, mixed PATCHes, and cross-tenant access.
- [ ] Inspect DB, responses, files, queues, and logs after Deny—not just status codes.

## Key takeaways

**Field policy is the authorization decision for each property of an object, given a specific subject, action, and context.** A user allowed to view `EmployeeProfile` is not automatically allowed to read `salary`; having permission to read `salary` does not grant editing or exporting it. Enforce field policies on the **server** via object gates, field decisions, response projections, and update allowlists; never rely on the UI to hide transmitted data. In particular, protect GraphQL/nested fields, filters/sorting/aggregations, batches/exports/workers, caches, and logs. Combine RBAC, ABAC, tenant isolation, fail closed, auditing, and testing both data and side effects to prevent **BOPLA, excessive data exposure, and mass assignment**.
