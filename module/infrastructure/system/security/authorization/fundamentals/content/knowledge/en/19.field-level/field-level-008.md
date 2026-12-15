# Property-level authorization — Authorization down to individual data properties

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization decision must bind **principal, action, resource, and context**. The **Field-level** chapter brings protection down to a finer granularity than the object: **property-level authorization** determines which callers may read, view, search, edit, or export **which properties** of a resource.

After this lesson, you will be able to:

1. Distinguish **object-level authorization** from **property-level authorization** and recognize vulnerabilities when endpoints check object permissions yet still return or accept unauthorized properties.
2. Build a permission matrix for **reading, writing, searching, filtering, sorting, and exporting** per property, combining tenant, role, resource relationship, and ABAC conditions.
3. Design **response projection/DTO allowlists** to prevent data leaks across REST, GraphQL, search, batches, exports, and caches.
4. Prevent **mass assignment**, over-posting, and silent updates to sensitive fields across POST, PUT, PATCH, nested JSON, or JSON Patch.
5. Set up PEP/PDP/PIP, control policy freshness, enforce on the server, audit, and test cross-tenant, wrong-object, and wrong-property access cases.

## 1. What is property-level authorization?

**Property-level authorization** is controlling permissions over **a specific property of a resource**, rather than only deciding whether accessing **the resource as a whole** is allowed. In APIs, a property can be a JSON field, database column, computed property, nested field, relation item, or sensitive detail derived from multiple fields.

Example employee object:

~~~json
{
  "id": "emp-81",
  "tenantId": "north",
  "displayName": "An Nguyen",
  "workEmail": "an@example.invalid",
  "personalPhone": "+00-000-0000",
  "salary": 75000,
  "internalNotes": "Confidential HR note",
  "managerId": "emp-17",
  "createdAt": "2026-11-01T09:00:00Z"
}
~~~

A colleague may be permitted to read **displayName** and **workEmail**, yet lack permission to view **salary**, **personalPhone**, or **internalNotes**. HR may be permitted to read salary with the proper role, tenant, scope, and business purpose, without automatically holding permission to **edit** salary.

Therefore, the authorization question is not only:

~~~text
Can principal READ employee emp-81?
~~~

but also:

~~~text
Can principal READ employee emp-81 property salary?
Can principal WRITE employee emp-81 property personalPhone?
Can principal FILTER employees by property salary?
Can principal EXPORT employee emp-81 property internalNotes?
~~~

**Permission to read an object does not automatically grant permission to read all properties. Permission to write an object does not automatically grant permission to edit all properties.**

### 1.1. What is a property across different technologies?

| Technology | Example property to control | Key note |
| --- | --- | --- |
| **REST/JSON** | `employee.salary`, `employee.personalPhone` | Serializers may emit all entity fields automatically |
| **GraphQL** | `employee.salary`, `employee.manager.email` | Nested fields can be queried via multiple resolver paths |
| **SQL/ORM** | `salary`, `internal_notes`, `api_secret_hash` | Row-level security does not automatically hide columns |
| **Search index** | `title`, `snippet`, `ownerEmail`, `salary` facet | Leaks via results, filtering, ranking, and counts |
| **CSV/Excel export** | `salary`, `personalPhone` columns | Exports often follow a separate code path from detail APIs |
| **Event/webhook** | `employee.updated` payload | Consumers may receive fields outside permitted scope |
| **Audit/log** | before/after payloads | Logging whole entities can disclose restricted fields |
| **Cache** | JSON responses with many fields | High-privilege projections may be reused for another user |

Field-level and property-level are commonly used nearly interchangeably. In this model, **property** is the policy unit and can represent paths like **employee.manager.workEmail** or **invoice.lineItems.unitPrice**. Those paths must be **normalized against a schema**, preventing clients from bypassing checks through formatting tricks.

## 2. Why are object-level checks insufficient?

Suppose user **usr-support-5** has permission to view customer **customer-40** in tenant **north** to provide support. The API checks:

~~~text
authorize(usr-support-5, customer.read, customer-40) -> PERMIT
~~~

Yet the route handler returns the raw ORM entity:

~~~typescript
// WRONG: object check may be right, but serializes all properties.
const customer = await db.customers.findById(id);
if (!await canReadCustomer(principal, customer)) throw forbidden();
return customer;
~~~

The response may accidentally include **internalRiskScore, billingToken, privateNotes, personalPhone**, or future fields added to the entity. This is **property-level data exposure**, even though the object-level guard was not bypassed.

A symmetric flaw occurs in update endpoints:

~~~typescript
// WRONG: any field sent by the client can be written.
await db.employees.update({
  where: { id: employeeId },
  data: request.body
});
~~~

A legitimate client can change the payload from **displayName** to **salary**, **tenantId**, **ownerId**, or **isAdmin**. If the ORM updates every matching property name, that is **mass assignment / over-posting**, an authorization flaw at the property level.

These vulnerabilities are commonly categorized under **Broken Object Property Level Authorization (BOPLA)**. Do not confuse them with **BOLA/IDOR**: BOLA focuses on accessing **the wrong object**, whereas property-level focuses on accessing **the wrong field** even on an otherwise permitted object.

| Check | BOLA / object-level | Property-level |
| --- | --- | --- |
| **Does resource belong to right tenant/scope?** | Mandatory | Still mandatory |
| **Is reading this object allowed?** | Mandatory | Necessary but insufficient |
| **Is viewing this object's salary allowed?** | Unresolved if checking object only | Must be checked separately |
| **Is editing tenantId/role/status allowed?** | Unresolved if writing whole entity | Must be checked separately |
| **Can metadata leak via search/export?** | Possible | Must evaluate exact property/operation |

**Protection order:** first verify principal, action, object, and real tenant; next evaluate **property-level decisions**; finally read, modify, or return only approved fields. One step cannot replace another.

## 3. Mental model: subject + action + object + property + context

A property-level decision can be expressed as:

~~~text
authorizeProperty(
  principal,
  action,
  resource,
  propertyPath,
  context
) -> PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

Inputs:

- **Principal:** authenticated user or service principal, with tenant membership and delegated scope when applicable.
- **Action:** **readProperty**, **writeProperty**, **filterProperty**, **sortProperty**, **exportProperty**, or normalized business permissions.
- **Resource:** real object with ID, tenant, owner, project, version, classification, and state.
- **Property path:** schema-defined property path, never an arbitrary client string bypassing policy.
- **Context:** MFA assurance level, processing purpose, device, expiration, approval status, policy version, or temporal constraints.

Example:

~~~text
PERMIT employee.salary.read when:
  principal.active
  AND principal holds payroll_reader role in resource.tenantId
  AND resource.tenantId is verified
  AND principal has grant on this employee or approved payroll scope
  AND context.businessPurpose == payroll
  AND context.sessionMfaVerified
  AND no mandatory DENY policy applies
~~~

**MFA does not grant salary read permission.** It is only an additional condition when the principal already holds an appropriate grant and scope.

### 3.1. Object permissions and property permissions can differ

A system may define:

- **employee.read**: access the resource at the object level.
- **employee.publicProfile.read**: view work profile fields.
- **employee.personalPhone.read**: view personal phone number.
- **employee.salary.read**: view salary.
- **employee.salary.write**: adjust salary.
- **employee.sensitive.export**: export policy-permitted fields.
- **employee.salary.filter**: use salary in search criteria.

A permission for **salary.read** does not automatically imply **salary.write**, **salary.export**, or **salary.filter**. Bulk export permissions typically require stricter conditions due to higher impact than single-record reads.

### 3.2. Distinguishing field policies from mandatory business rules

Not every check is authorization. For instance, **salary >= 0**, **valid email format**, and **managerId creating no management cycles** are **data validation / business invariants**. Conversely, **whether the user may edit salary** is authorization.

Both must be enforced:

~~~text
Input is schema-valid
AND actor has permission to edit the corresponding field
AND business rules still hold
AND scope/tenant/object match
AND update executes consistently
~~~

Never use data-type validation as a substitute for permissions. A numerically valid salary can still be an unauthorized modification.

## 4. Defining a policy matrix for each property

Suppose an HR SaaS has two tenants **north** and **south**. Within a tenant, roles exist:

- **employee**: views select information about themselves and updates their own personal phone number.
- **team_manager**: views work profiles of members in managed teams.
- **support_agent**: views contact info for support without viewing salaries.
- **payroll_reader**: views salaries of employees within an approved payroll scope.
- **payroll_editor**: edits salaries within an approved scope under proper approval workflows.

Illustrative matrix:

| Property | Self-viewing employee | In-scope team manager | Support agent | Payroll reader/editor |
| --- | --- | --- | --- | --- |
| **id, displayName** | Read | Read | Read | Read |
| **workEmail** | Read | Read | Read per scope | Read |
| **personalPhone** | Read; Write own when verified | No by default | Read only with support policy & valid purpose | No by default |
| **salary** | Depends on self-service policy; e.g., DENY | DENY | DENY | Read with grant; editor may Write after approval |
| **internalNotes** | DENY | DENY without separate grant | DENY | DENY unless separate policy |
| **tenantId, id, createdAt** | Read per required projection | Read when allowed | Read when allowed | Read when allowed; **no client-write** |
| **managerId** | Read when authorized | Read when authorized | Read per workflow | Write only via authorized workflow |
| **isAdmin, roleAssignments** | No self-write | No by default | No by default | Never via profile API; use dedicated permission API |

**This is a policy example, not the default permissions of a real HR system.** "Having permission in the same tenant" is also insufficient if the grant applies only to a specific team, project, or object group.

If **usr-manager-north** holds a manager role in tenant north, they have no permission to view or edit salaries of employees in south. Even within north, a manager does not automatically hold salary read permission unless policy grants it.

### 4.1. Principal's permission over their own properties

Many applications use **resource.userId == principal.id** to grant self-service permissions. Verify the owner/userId attribute from the database, never accepting **userId** or **isSelf=true** from the request body.

Example:

~~~text
PERMIT employee.personalPhone.write IF
  resource.userId == principal.id (server verified)
  AND principal.active == true
  AND principal.tenantMembership includes resource.tenantId
  AND context.requiredVerificationSatisfied == true
~~~

A user editing their own phone number **does not** imply permission to edit `employeeId`, `tenantId`, `salary`, or approval status. If contact verification steps exist, enforce them as a **business workflow**, never allowing bypass via nested field paths.

## 5. Property-level operations are not all identical

A common mistake is checking only **field.read** and **field.write**, while the API also offers search, sorting, statistics, exports, and filtering.

| Operation | Example | Policy considerations |
| --- | --- | --- |
| **Read** | GET `employee.salary` | Is viewing the value permitted? |
| **Write** | PATCH `employee.salary` | Is changing the value permitted? |
| **Filter** | GET `employees?salaryMin=...` | May the secret value serve as a query predicate? |
| **Sort** | `ORDER BY salary` | Ordering can disclose relative salary relationships |
| **Aggregate** | `AVG(salary)`, `COUNT` by `salaryRange` | Is viewing statistics from sensitive fields permitted? |
| **Search/highlight** | Match employee name inside `internalNotes` | Snippets can leak the property |
| **Export** | CSV with `personalPhone`, `salary` columns | Are extraction volume and purpose authorized? |
| **Subscribe/webhook** | Monitor changes to `salary` | Is receiving this property over time authorized? |
| **Compare/diff** | View before/after values of `salary` | Before-values and history also require permissions |
| **Audit viewing** | Read events containing old/new salary | Viewing logs does not automatically grant sensitive field values |

For instance, a user cannot read **salary** yet is allowed to filter **salary > 100000**. Simply by probing multiple thresholds, they can deduce each employee's salary bracket. Therefore, **filter/sort/aggregate** are **data-observation channels** and cannot be dismissed as harmless just because the response lacks a salary column.

### 5.1. Property permissions and field projection

There are at least three response strategies:

1. **Omit field:** completely drop unauthorized properties from JSON.
2. **Redact/mask:** return only masked values or permitted display segments, such as only a few phone characters per policy.
3. **Reject request:** if the client requests an unauthorized sensitive field and the API disallows partial projections, reject the request.

Which option is chosen must be specified by the API contract. **Returning `null`** is not implicitly equivalent to omitting a field: `null` can mean data genuinely does not exist, whereas omitted can mean lack of permission. That distinction sometimes leaks whether the property holds a value.

For sensitive requests, **rejecting** may be preferable to returning a partial response. For profile lists, **projecting only permitted fields** may fit better. Whichever is chosen, responses must never vary unpredictably by serializer.

## 6. Threat model: ways property-level authorization is bypassed

~~~mermaid
flowchart TD
    A["Client / service caller"] --> B["API PEP authenticates principal + tenant/object"]
    B --> C{"Operation?"}
    C --> R["READ / LIST / GraphQL"]
    C --> W["CREATE / UPDATE / PATCH"]
    C --> S["SEARCH / SORT / AGGREGATE"]
    C --> E["EXPORT / EVENT / CACHE"]
    R --> P["Per-property policy + server projection"]
    W --> Q["Schema validation + writable allowlist + policy"]
    S --> T["Authorized query predicates and statistics"]
    E --> U["Projection matching recipient + action + time"]
    P --> O["No unauthorized field exposure"]
    Q --> O
    T --> O
    U --> O
~~~

Attack paths:

- **Excessive data exposure:** API returns the entire entity even though the client needs only display name.
- **Mass assignment:** client adds **salary**, **isAdmin**, or **tenantId** to payload and the ORM updates them automatically.
- **Nested property bypass:** policy blocks **employee.salary**, yet another API returns **team.members.salary**.
- **GraphQL aliases/fragments:** secret field surfaces via fragment, alias, or relational resolver.
- **Search/aggregation inference:** user cannot read salary yet guesses it via filter, sort, or count.
- **Cached rich response:** output generated for `payroll_reader` is served back to `support_agent`.
- **Export/background job:** primary API filters fields properly, while CSV or webhook outputs raw entities.
- **Bulk update:** checks field permissions on the first item and applies them to the whole batch.
- **Overly broad admin role:** an admin role in a tenant/project is inferred as permission to edit properties across all tenants.

**Never rely on the UI hiding the Salary column or disabling inputs.** Those aid user experience, yet clients can call the API directly. Decisions must reside in the **server PEP**.

## 7. PEP–PDP–PIP architecture for property-level permissions

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant P as PDP
    participant I as PIP / Grant & Resource source
    participant D as Database / ORM

    C->>E: GET employee emp-81
    E->>E: Authenticate principal, tenant, action
    E->>I: Load object metadata + real scope
    I-->>E: Tenant, owner, classification, version
    E->>P: Permission to read object and requested properties
    P->>I: Grant, role, ACL, policy context
    I-->>P: Authoritative attributes
    P-->>E: PERMIT property set / DENY + obligations
    E->>D: Read required fields within allowed scope
    D-->>E: Values from authoritative source
    E->>E: Explicit projection + masking
    E-->>C: JSON with only granted fields
~~~

Responsibilities:

- **PEP**: enforces on the server before reading/serializing and before writing. Executes obligations such as masking, watermarking, or security auditing when applicable.
- **PDP**: evaluates **principal + action + resource + property + context** and applies policy combining (e.g., deny-overrides).
- **PIP**: supplies authoritative role bindings, tenant memberships, ownership, relations, field classifications, device/MFA, and grant states.
- **PAP**: manages field policies, versions, approvals, grants, and change lifecycles.
- **Data access/serializer**: fetches or returns only permitted fields, never granting permissions based on ORM outputs.

### 7.1. When the PDP returns decisions for a field set

To avoid calling the PDP once per property too often, the PDP can return a **field-set** decision:

~~~json
{
  "resource": "employee:emp-81",
  "action": "employee.read",
  "decision": "PERMIT",
  "allowedProperties": ["id", "displayName", "workEmail"],
  "deniedProperties": ["personalPhone", "salary", "internalNotes"],
  "policyVersion": "field-policy-v9",
  "obligations": ["omit-denied-properties"]
}
~~~

This is an **illustrative format**, not a standard PDP protocol. Output must be source-verified and **bound to the exact principal, tenant, resource, action, context, and policy version**. Never reuse resource A's `allowedProperties` for resource B.

If the PDP returns `PERMIT` solely for **employee.read**, the PEP must not assume all properties are permitted. Policies and contracts must specify whether **object-level PERMIT** differs from **field-projection PERMIT**.

### 7.2. When fields or policies cannot be verified

If required field classification, tenant, role, owner, or grant **cannot be loaded**, the PDP must not assume the field is public. A safe option:

~~~text
Known permitted property -> may be included in projection.
Known denied property    -> omit.
Unknown / PIP error      -> omit or reject entire request per contract.
Unknown input property   -> disallow writing.
~~~

Even if a product permits partial responses, a request where mandatory fields cannot be verified may need to **fail closed completely**, rather than returning misleadingly incomplete data.

## 8. Reading resources: designing projection allowlists

Two basic approaches:

**Unstable denylist:** fetch entity and delete a few known sensitive fields.

~~~typescript
// WRONG: when schema adds payrollAccountNumber, the new field leaks automatically.
const employee = await db.employee.findUnique({ where: { id } });
delete employee.salary;
delete employee.internalNotes;
return employee;
~~~

**Permission- and schema-based allowlist:** explicitly select permitted fields.

~~~typescript
// RIGHT in principle: build DTO solely from approved fields.
return {
  id: employee.id,
  displayName: employee.displayName,
  workEmail: employee.workEmail
};
~~~

Advantage of an allowlist: **new fields do not appear automatically** in responses. This is vital as ORM schemas evolve over time.

### 8.1. Omitting, redacting, and computing derived fields

A **fullName** property might be built from `firstName` and `lastName`. A **salaryBand** property might be derived from `salary`. Just because `salaryBand` is a computed field does not make it public by default; it can reveal salary ranges.

A policy might allow:

~~~text
employee.salary.read      -> DENY
employee.salaryBand.read  -> PERMIT for in-scope manager
employee.salary.export    -> DENY
~~~

**Derived values must also be classified and controlled like other properties.** If `salaryBand` is granular enough to reconstruct `salary`, the design must re-evaluate disclosure risk.

### 8.2. Nested fields and collections

A response can contain:

~~~json
{
  "employee": {
    "id": "emp-81",
    "manager": {
      "id": "emp-17",
      "personalPhone": "+00-000-0017"
    }
  }
}
~~~

Even when **employee.personalPhone** is hidden, **employee.manager.personalPhone** must still be evaluated against **target resource emp-17** and matching permissions. Never use permission to view a subordinate to infer permission to view their manager's personal phone number.

For collections like **employees[].salary**, each element can have a different owner, tenant, classification, and scope. Never decide permissions on the first element and apply them to the whole list.

## 9. Writing data: preventing mass assignment and over-posting

Suppose an API lets employees edit their own **personalPhone**, not **salary** or **tenantId**.

Valid payload:

~~~json
{
  "personalPhone": "+00-000-0018"
}
~~~

Tampered payload:

~~~json
{
  "personalPhone": "+00-000-0018",
  "salaryMinorUnits": 10000000000,
  "tenantId": "south",
  "isAdmin": true
}
~~~

If code invokes ORM updates directly on the body, the client can escalate property permissions. An API might still check **employee.update** at the object level without knowing whether the user may edit **salaryMinorUnits**.

### 9.1. Do not silently ignore unauthorized fields

Two options:

- **Reject entire mutation** if any field lacks permission, is unsupported, or violates schema.
- **Explicit-contract partial update**: per-field outcomes with documented transaction/partial-success semantics.

For high-integrity profile updates, **rejecting the whole mutation** is usually easier to verify. Silently dropping sensitive fields and returning 200 can mislead clients into thinking the operation succeeded or mask critical security failures.

### 9.2. PUT, PATCH, JSON Patch, and nested JSON

With `PUT`, never accept a client-sent whole object and overwrite server-managed values. With `PATCH`, you must:

1. **Normalize the list of fields/paths** requested for modification.
2. Verify the **operation method** (`replace`, `add`, `remove`, `move`, `copy`, ...) and matching permissions.
3. Reject paths absent from the schema or properties disallowed for writing.
4. Check permissions **on both source and destination** for `move`/`copy` when sensitive data is involved.
5. Protect **nested paths** and immutable/metadata fields.
6. Perform business validation and commit data consistently with permissions.

JSON Patch example:

~~~json
[
  {
    "op": "replace",
    "path": "/personalPhone",
    "value": "+00-000-0018"
  }
]
~~~

You cannot merely check if path starts with **/profile** and allow everything beneath it, because **/profile/roles** or **/profile/ownerId** may hold server-controlled data. Nor should unnormalized paths containing escapes, Unicode, or aliases be trusted; parse according to the API's chosen specification and match fields **after canonicalization**.

### 9.3. Do not modify sensitive fields via side effects

Even when a client may write **departmentId**, changing departments might alter **role assignments**, approval powers, project access, or payroll policies. If a field triggers **privileged side effects**, control the overall business action rather than merely column write permission.

For example, an **employee.managerId.write** path can alter who approves salaries or receives notifications. That should be an approval-gated workflow, not a freely updatable property.

## 10. TypeScript example: reading by explicit projection, writing by allowlist

The following example defines two parts:

- Reads: check object-level first, then evaluate each property and build the response solely from schema-published fields.
- Writes: treat payload as **unknown**, reject unsupported fields, and verify per-field permissions before committing.

To avoid confusion, **TrustedPolicy** and **TrustedStore** are hypothetical server-controlled interfaces. A production build must add transactions, authz freshness, durable auditing, and PEP enforcement across all data paths.

### 10.1. Models and data retrieval

~~~typescript
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type EmployeeRow = {
  id: string;
  userId: string;
  tenantId: string;
  displayName: string;
  workEmail: string;
  personalPhone: string | null;
  salaryMinorUnits: number;
  internalNotes: string;
  managerId: string | null;
  createdAt: string;
  version: number;
};

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type PropertyName =
  | "id"
  | "displayName"
  | "workEmail"
  | "personalPhone"
  | "salaryMinorUnits"
  | "internalNotes"
  | "managerId"
  | "createdAt";

type WritableName = "displayName" | "personalPhone" | "salaryMinorUnits";

interface TrustedPolicy {
  canReadEmployee(
    principal: VerifiedPrincipal,
    employee: EmployeeRow
  ): Promise<Decision>;

  canReadProperty(
    principal: VerifiedPrincipal,
    employee: EmployeeRow,
    property: PropertyName
  ): Promise<Decision>;

  canWriteProperty(
    principal: VerifiedPrincipal,
    employee: EmployeeRow,
    property: WritableName
  ): Promise<Decision>;
}

interface TrustedStore {
  loadEmployee(
    employeeId: string,
    tenantId: string
  ): Promise<EmployeeRow | null>;

  // This API requires a transaction and matching version + tenant + id.
  // Revocation and race policies must be handled inside the write path.
  updateEmployeeConditionally(
    employeeId: string,
    tenantId: string,
    expectedVersion: number,
    changes: Partial<Pick<EmployeeRow, WritableName>>
  ): Promise<"committed" | "conflict">;
}

const READ_FIELDS: readonly PropertyName[] = [
  "id",
  "displayName",
  "workEmail",
  "personalPhone",
  "salaryMinorUnits",
  "internalNotes",
  "managerId",
  "createdAt"
];

async function readEmployeeAuthorized(
  principal: VerifiedPrincipal,
  employeeId: string,
  policy: TrustedPolicy,
  store: TrustedStore
): Promise<Record<string, unknown> | null> {
  if (!principal.active) return null;

  const employee = await store.loadEmployee(
    employeeId,
    principal.activeTenantId
  );
  if (employee === null) return null;

  if (await policy.canReadEmployee(principal, employee) !== "PERMIT") {
    return null;
  }

  const view: Record<string, unknown> = {};
  for (const field of READ_FIELDS) {
    const decision = await policy.canReadProperty(
      principal, employee, field
    );
    if (decision === "PERMIT") {
      view[field] = employee[field];
    }
    // Any outcome other than PERMIT -> omit field from response.
  }
  return view;
}
~~~

**Security significance:**

- Never take **READ_FIELDS** from query strings and never let clients select fields outside a managed schema.
- For each property, **only a valid PERMIT** puts it into the projection. `DENY`, `NOT_APPLICABLE`, or `INDETERMINATE` must never serialize the field.
- Object-level guards and tenant scope are **independent mandatory conditions**. A `PERMIT` for salary on resource A grants nothing on resource B.
- If the API requires a mandatory property yet the PDP cannot evaluate it, returning a field-missing response may be inappropriate; the endpoint must reject the whole request per contract rather than masking the outage.
- Loading the full **EmployeeRow** into trusted server memory is done for clarity, **not optimal data minimization**. For sensitive data, evaluate scope and properties first, then query only permitted columns; never let the full entity flow through logs, serializers, or middleware.

### 10.2. Updating by schema and per-property permission

~~~typescript
function isObjectRecord(value: unknown): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function parseAuthorizedUpdatePayload(
  payload: unknown
): Partial<Pick<EmployeeRow, WritableName>> {
  if (!isObjectRecord(payload)) {
    throw new Error("invalid_payload");
  }

  const keys = Object.keys(payload);
  if (keys.length === 0 || keys.length > 3) {
    throw new Error("invalid_field_count");
  }

  const changes: Partial<Pick<EmployeeRow, WritableName>> = {};

  for (const key of keys) {
    switch (key) {
      case "displayName": {
        const value = payload.displayName;
        if (
          typeof value !== "string" ||
          value.trim().length < 1 ||
          value.length > 120
        ) throw new Error("invalid_display_name");
        changes.displayName = value.trim();
        break;
      }

      case "personalPhone": {
        const value = payload.personalPhone;
        if (
          value !== null &&
          (typeof value !== "string" || value.length > 32)
        ) throw new Error("invalid_personal_phone");
        changes.personalPhone = value;
        break;
      }

      case "salaryMinorUnits": {
        const value = payload.salaryMinorUnits;
        if (
          typeof value !== "number" ||
          !Number.isSafeInteger(value) ||
          value < 0
        ) throw new Error("invalid_salary");
        changes.salaryMinorUnits = value;
        break;
      }

      default:
        // Fields such as tenantId, isAdmin, managerId are rejected.
        throw new Error("unknown_or_non_writable_field");
    }
  }

  return changes;
}

async function updateEmployeeAuthorized(
  principal: VerifiedPrincipal,
  employeeId: string,
  payload: unknown,
  policy: TrustedPolicy,
  store: TrustedStore
): Promise<"committed" | "conflict"> {
  if (!principal.active) {
    throw new Error("access_denied");
  }

  const employee = await store.loadEmployee(
    employeeId, principal.activeTenantId
  );
  if (employee === null) {
    throw new Error("resource_not_found");
  }

  const changes = parseAuthorizedUpdatePayload(payload);

  // Reject entire mutation if any field lacks PERMIT.
  for (const property of Object.keys(changes) as WritableName[]) {
    const decision = await policy.canWriteProperty(
      principal, employee, property
    );
    if (decision !== "PERMIT") {
      throw new Error("property_access_denied");
    }
  }

  // Never write client-supplied tenantId, managerId, isAdmin...
  return store.updateEmployeeConditionally(
    employee.id,
    employee.tenantId,
    employee.version,
    changes
  );
}
~~~

This is **a demonstration of field control**, not a complete payroll system. **Salary writes** can also require approval workflows, monetary bounds, separation of duties, notifications, and approval evidence; those constraints must be enforced in transactions/business logic rather than skipped just because policy returns `PERMIT`.

**Limitations to address in real implementations:**

1. **Object identity and tenant:** trusted store must bind **employeeId + tenantId** and verify the real object, never allowing a `south` tenant ID to be fetched under a `north` context.
2. **Data validation:** validate payload schemas at runtime, reject inputs that are not accepted JSON objects, and cap request sizes; the code above shows only minimal checks.
3. **Atomicity:** all field updates commit or roll back together; check `expectedVersion` in the DB.
4. **Authorization races:** employee owner, tenant, grant, or role may change after `canWriteProperty` returns `PERMIT`. The write path needs consistency matching revocation requirements.
5. **Audit:** log principal, action, resource, changed properties, policy version, and outcome, avoiding old/new salary or phone values unless strictly required.
6. **Null vs. missing:** a payload omitting `personalPhone` differs from `personalPhone=null`; `null` can mean a data-deletion action needing its own permission depending on policy.
7. **Nested paths:** the example supports only top-level fields; block **profile.personalPhone**, **profile[personalPhone]**, or JSON Patch bypasses until parsers/canonicalization are designed.
8. **Never default secrets to writable via API:** fields like credentials, `roleAssignments`, or `isAdmin` have no place in writable schemas.
9. **Minimal projection:** the earlier example loaded the entire row for explanation. Production should separate metadata needed for authorization from columns actually returned and restrict raw-object paths.
10. **TrustedPolicy** must verify PDP origin, request bindings, and obligations; a plain function call does not make a `PERMIT` trustworthy by itself.

### 10.3. Why use minor units for money?

In the example, **salaryMinorUnits** is a safe integer to avoid decimal comparison bugs common with floating-point numbers. However, if a system supports multiple currencies, contracts must include **currency, unit, and rounding rules**; you cannot take an arbitrary integer and let it adjust salaries across currencies.

## 11. PostgreSQL and ORMs: row-level does not replace column-level

Databases can provide control layers:

- **Row-level security (RLS):** restricts **which rows** are accessible, e.g., only employees in tenant north.
- **Column-level privileges/views:** restricts **columns** queryable by a database role, fitting certain use cases.
- **Application authorization:** decides by **real user, object, property, action, context**, usually far more flexible than a shared database service account's privileges.

Example query fetching only display fields for a directory screen:

~~~sql
-- $1: employee_id
-- $2: server-verified_tenant_id, never taken arbitrarily from client

SELECT e.id, e.display_name, e.work_email
FROM employees AS e
WHERE e.id = $1
  AND e.tenant_id = $2
  AND e.deleted_at IS NULL;
~~~

This SQL demonstrates **data minimization**, without replacing checks on whether the user may read the employee. Combine it with **object-level authorization** and application scope/ABAC rules.

Dedicated view example:

~~~sql
-- Defines only a fixed projection at the database.
CREATE VIEW employee_directory_view AS
SELECT id, tenant_id, display_name, work_email
FROM employees
WHERE deleted_at IS NULL;
~~~

Views reduce the chance of accidentally selecting salary in directory queries. Yet **view privileges and tenant isolation must still be configured accurately**, and a plain SQL view does not check application-user roles if all requests share one database principal. Use RLS or tenant/authorization predicates at the appropriate layer.

### 11.1. Never build SQL columns from arbitrary property names

Wrong:

~~~typescript
// DESIGN FLAW: client picks column names the server reads.
const sql = "SELECT " + req.query.fields + " FROM employees";
~~~

Even when values are parameterized, **identifiers/columns** are typically not handled as value parameters; concatenating client column names can cause injection and unauthorized data reads.

The right design is a **server-controlled map** from public field to column, permission, and projection. Every field must pass policy and belong to a fixed allowlist before building the query.

### 11.2. ORM serializers can become leak paths

Some frameworks auto-serialize entities and automatically include relations:

~~~text
employee
  -> manager
  -> department
  -> payrollAccount
  -> documents
~~~

If an endpoint returns an ORM model directly, a schema change, eager loading, or nested relation can expose sensitive fields without touching the route handler. Use **DTOs/view models with explicit field lists** or tested policy-aware serializers. Never just add a **private** annotation and assume every serializer, GraphQL resolver, and mapper obeys the same rule.

## 12. GraphQL: field resolvers are permission enforcement points

GraphQL lets clients select and nest many properties:

~~~graphql
query EmployeeDetails {
  employee(id: "emp-81") {
    id
    displayName
    salaryMinorUnits
    manager {
      id
      personalPhone
    }
  }
}
~~~

Risks include:

- The **employee** resolver has object-level `PERMIT`, yet the **salaryMinorUnits** field lacks a guard.
- Aliases/fragments open another route to the same field.
- Nested resolver **manager.personalPhone** has a different owner/resource.
- DataLoaders or response caches return an entity loaded under a privileged user.
- GraphQL introspection shows the schema; although introspection does not give data by itself, **schema visibility is not authorization**, and field-level resolvers must still enforce protections.
- Deep queries or excessive aliases cause high cost; use query depth/complexity limits as an operational safeguard.

**Principle:** every field or projection group with protection rules must be enforced server-side. If policy allows partial responses, return `null` with field errors per GraphQL semantics, yet weigh existence/value leakage and schema nullability. Avoid resolvers reading secrets first and deciding to mask only at the end.

### 12.1. Relations must check the target object

Being permitted to read **employee emp-81**, navigating to **manager emp-17** does not imply permission to read all of emp-17's fields. When a resolver fetches a related object, check **scope, tenant, and field policy on the target resource** instead of reusing the `PERMIT` from the source object.

For GraphQL mutations, input types should clearly separate **editable fields** instead of reusing a raw `EntityInput`. Validation and authorization must run in both root resolvers and helpers handling nested updates.

## 13. Search, filtering, sorting, and aggregation by property

A user without permission to read salary can still probe salary through queries:

~~~http
GET /api/employees?salaryMin=100000
GET /api/employees?sortBy=salary
GET /api/employees/analytics?groupBy=salaryBand
~~~

If the API returns employee IDs, ranking positions, or matching counts, the user can infer sensitive data. Permissions must be defined for:

- **employee.salary.filter** before applying `salaryMin`/`salaryMax`.
- **employee.salary.sort** before sorting.
- **employee.salary.aggregate** before computing counts/averages/ranges.
- **employee.salary.search** if the index permits searching by salary.
- **employee.salary.export** before downloading a CSV containing this column.

For name searches, even if a user holds **employee.search**, snippets or highlights from **internalNotes** still require read permission on that field. Never put sensitive fields into a shared full-text index just to improve search results.

### 13.1. Authorization and statistics

Even when an endpoint returns aggregated figures, a small tenant with only one employee in a bucket can allow deducing salary or phone numbers. For sensitive statistics, **group thresholds**, drill-down limits, purpose controls, or dedicated statistical disclosure protections may be needed beyond property-level permissions.

**Property-level authorization does not solve every inference attack alone.** It is an essential layer that must combine with query controls, sample sizes, rate limiting, and data policies where appropriate.

### 13.2. Exports and batches

Exporting data can amplify risk:

~~~text
GET employee emp-81:
  authorized fields = id, displayName, workEmail

POST /employees/export:
  client requested columns = id, displayName, workEmail, salary
~~~

Salary cannot be allowed in exports simply because the user has `employee.read` or general export permission. You must:

1. Check permission for the **export action** by tenant/scope and purpose.
2. Check permission for **each requested column** or approved projection policy.
3. Check permission for **each object** included in the file.
4. Control file storage, TTL, download URLs, recipients, and auditing.
5. For async jobs, re-check permissions at execution time per policy or use clearly scoped, time-bound delegations.

Never evaluate field permissions on the first row and apply them to thousands of remaining rows when records have different owners, tenants, or ABAC attributes.

## 14. Property-level authorization with caches, events, and derived data

An API may check permissions correctly on the first request, yet serve a cached response to another user without re-evaluating field projections.

Dangerous example:

~~~text
Cache key: employee:emp-81
Value: {id, displayName, workEmail, personalPhone, salaryMinorUnits}

Payroll reader -> stores cached response
Support agent  -> hits same cache key -> receives unauthorized salary
~~~

Fields to consider in cache keys or revalidation checks include:

~~~text
principalId, effectivePrincipalId, action, tenantId, resourceId,
resourceVersion, requestedProjection, fieldPolicyVersion,
authorizationEpoch, relevantABACContext, delegationScope
~~~

**Detailed keys alone are insufficient** if permissions are revoked. TTLs, event invalidation, version checks, or online authorization are needed according to risk. For salary, medical notes, credentials, and similar sensitive attributes, a stale cached `PERMIT` can cause a severe leak.

### 14.1. Cache by projection instead of raw entities

Safer in principle:

- Cache only **authorized projections** when the caching mechanism is properly bound to principal/scope and permission version, or
- Cache data in a well-protected internal layer, then always execute **policy-aware projection** before returning responses.

Never place high-privilege raw entities in a CDN or shared cache hoping the UI strips fields. When using HTTP caching, clearly define **private**, Vary semantics, token/tenant boundaries, and the risk of sensitive data outliving access rights.

### 14.2. Event buses and webhooks are also read APIs

A service authorized to update an employee might emit an event:

~~~json
{
  "type": "employee.updated",
  "employeeId": "emp-81",
  "changes": {
    "displayName": "An Nguyen",
    "salaryMinorUnits": 8000000
  }
}
~~~

If a consumer only needs to know **that the profile changed**, sending salary is inappropriate. Events and webhooks require **per-recipient schema projections**, authorization, secrets/transport protection, and retention controls.

Distinguish **internal events** with restricted access from **events sent to partners or tenants**. Never forward full internal events to public webhooks merely because they share an event name.

### 14.3. Historical data and copies

Revoking current property read permission does not automatically erase:

- previously exported PDF/CSV files;
- already sent emails or webhooks;
- audit logs containing old values;
- browser caches;
- search indexes or summaries containing derived fields.

Therefore, revocation requirements must define **controllable boundaries** and how to handle copies, expiring download links, saved exports, backups, or external recipients. Never promise "complete revocation" if the system only updates permissions in the main API.

## 15. Consistency between permission decisions and actual operations

Property-level authorization can be defeated by **time-of-check to time-of-use (TOCTOU)**:

1. User is `payroll_editor` and has **salary.write** permission on `emp-81`.
2. PDP returns `PERMIT` based on tenant `north` scope and an active approval state.
3. An administrator revokes the permission or cancels the approval.
4. The API uses the stale `PERMIT` and writes salary anyway.

Checking `emp-81`'s `expectedVersion` alone may be **insufficient**, because roles/grants or approvals may reside in a separate system that does not increment `employee.version`.

Options depending on required consistency guarantees:

| Goal | Possible implementation | What to verify |
| --- | --- | --- |
| Limit revocation latency | Short cache TTL, invalidation, authz epoch | How long a stale PERMIT window is acceptable |
| Prevent write if object changed | Conditional update / optimistic concurrency | Employee version still matches at commit |
| Prevent write after grant change | Sync permission version, proper transaction/lock, online recheck | Does PEP/mutation read current permission version? |
| Prevent bypassing revoked approval | Approval state checked inside commit path | Permissions do not bypass workflows |
| Prevent sensitive field leak on reads | Consistent snapshot or read/serialize at permission version | Never return projections based on stale policies |

**Calling the PDP twice does not eliminate races** if permissions can still change between the final check and commit. Clearly document security guarantee timelines, especially for writing, exporting, and sharing sensitive data.

### 15.1. When field policies change

Suppose a policy change previously allowed `support_agent` to view **personalPhone**, and now allows only **workEmail**. The system must:

- Publish the new policy version through the PAP.
- Identify every PEP/serializer/GraphQL resolver using that rule.
- Update or invalidate old projection caches.
- Audit webhooks and exports/saved reports using the old schema.
- Audit requests granted under the old version during any transition window.
- Test uncommon paths such as batches, nested relations, downloads, and support dashboards.

Updating one route while GraphQL, search indexes, or workers keep an old whitelist is insufficient.

## 16. Property-level auditing and secret protection

An audit record should answer:

- Who acted, and did a service principal act on a user's behalf?
- Which business action, on which real object and real tenant?
- Which properties/paths were requested to be **read**, **edited**, **filtered**, or **exported**?
- Which properties received `PERMIT`/`DENY`? Which policy, version, and ABAC constraints applied?
- Which fields did the PEP return or commit?
- Were there missing conditions, explicit denies, or revoked grants?

Example audit for a rejected write payload:

~~~json
{
  "eventId": "audit-384",
  "requestId": "req-761",
  "actorPrincipalId": "usr-42",
  "resourceType": "employee",
  "resourceId": "emp-81",
  "resourceTenantId": "north",
  "operation": "employee.update",
  "requestedProperties": ["personalPhone", "salaryMinorUnits"],
  "deniedProperties": ["salaryMinorUnits"],
  "authorizationDecision": "DENY",
  "policyVersion": "field-policy-v9",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

The audit intentionally **does not store the new salary, new phone number, or old values**. For data protection actions, knowing which field someone attempted to change is often enough for investigation. If policy requires value history, use a separate protected store with encryption and corresponding read permissions—never dump values into general application logs.

### 16.1. Logs, error responses, and debugging

Do not write:

~~~typescript
// WRONG: may put all sensitive fields into logs.
logger.info({ employee, requestBody, principal }, "employee updated");
~~~

Use structured logging with a field allowlist: `requestId`, actor ID, resource ID, tenant, operation, property names, and outcome. Never log access tokens, refresh tokens, secrets, session cookies, full phone numbers, raw salaries, or sensitive profiles.

Client error responses do not need to say "emp-81.salary exists but access denied" if security requirements dictate hiding object or property existence. Return 403/404/validation errors per contract while logging safe reason codes in internal audits.

### 16.2. Observability without creating new inference channels

Counts of `DENY` properties, query timings, or differences between "null field" and "omitted field" can become leakage signals if users can repeat queries rapidly. Consider:

- Consistent response shapes per policy.
- Not disclosing metadata about hidden fields without discovery permission.
- Restricting queries/filters/sorts to curb value inference.
- Rate limiting and monitoring abnormal queries.
- Limiting policy details in client-facing errors.

Auditing and metrics must focus on data protection rather than placing authorization-restricted property values onto shared dashboards.

## 17. Property-level authorization test matrix

Setup:

- Two tenants **north** and **south**.
- User **usr-employee** owns only `emp-81` in `north`.
- **support_agent** can read `displayName`, `workEmail` in `north`.
- **payroll_reader** has `salary.read` but not `salary.write` in `north`.
- **payroll_editor** has `salary.write` in valid payroll scope, with MFA and approval.
- `emp-81` in `north`, `emp-99` in `south`; `emp-82` is another employee in `north`.
- A read/write REST API, a GraphQL API, search, CSV export, webhooks, and caching.

| Scenario | Expected result |
| --- | --- |
| Employee reads own `displayName`/`workEmail` | Only permitted projection |
| Employee reads `emp-81` salary when policy lacks self-read | Does not return salary |
| Employee edits own `personalPhone` when conditions pass | Commits exact field |
| Employee adds `salaryMinorUnits` in `personalPhone` PATCH | Rejects entire mutation |
| Employee tries editing `tenantId` or `isAdmin` | Rejected, no side effects |
| Employee edits `emp-82`'s `personalPhone` | DENY without matching object-level grant |
| `north` user edits `emp-99` in `south` | DENY by real tenant |
| Client swaps `tenantId` in URL while resource is in `south` | Never uses self-declared tenant to allow |
| Support agent reads unauthorized salary | Omits field even when object-level read is `PERMIT` |
| Support agent reads `internalNotes` via secondary endpoint | DENY or omit per policy |
| Payroll reader with `salary.read` attempts `salary.write` | DENY |
| Payroll editor has grant yet approval canceled | DENY, no salary write |
| Payroll editor has grant yet lacks policy-required MFA | DENY |
| Payload has unknown field or mass assignment sign | Rejected by schema/authorization |
| Payload has mistyped, `NaN`, negative, or out-of-bounds `salaryMinorUnits` | Rejected by validation, no write |
| Empty payload or out-of-schema nested object | Rejected |
| JSON Patch uses `/salaryMinorUnits` when only `personalPhone` editable | DENY |
| JSON Patch `move`/`copy` from secret field to public field | Blocked without source read / target write policy permissions |
| GraphQL queries salary via alias | Field guard still applies |
| GraphQL nested `manager.personalPhone` | Checks permissions on manager object and target property |
| GraphQL fragment pulls salary into another response | Does not bypass field authorization |
| ORM adds new `payrollAccountNumber` field | Does not leak automatically via DTO allowlist |
| API returns raw ORM entity | Integration test detects fields outside projection |
| Query filters employees by salary without filter permission | DENY |
| Sorting by salary without sort permission | DENY or rejects that field |
| Aggregate `AVG(salary)` without aggregate permission | Does not disclose sensitive statistics |
| Search snippet matches `internalNotes` | Omits snippet without read permission |
| CSV export includes salary column when user has only `employee.read` | Blocks column/disallows export per policy |
| Batch includes employees from two tenants | Evaluates object and properties per record |
| Export job runs after payroll role revoked | Follows runtime permission/delegation recheck policy |
| Shared cache serves `payroll_reader`'s rich response to `support_agent` | Does not leak salary |
| CDN caches privileged user's response | Never reused across wrong scope/tenant |
| Webhook sends `employee.updated` containing salary to unauthorized receiver | Strips field or blocks delivery |
| Audit logs raw request body with salary | Test detects data leak in logs |
| PIP fails to load field classification/role | Does not auto-PERMIT sensitive fields |
| PDP returns object `PERMIT` without property permissions | PEP does not assume all fields are readable |
| Stale policy version remains in sidecar after revocation | Checks TTL, version, and state per SLA |
| Resource owner changes between authz and mutation | Rejected or race handled per guarantees |
| Client sends `null` to delete `personalPhone` | Checks delete semantics and corresponding permission |
| Error response discloses salary existence on unauthorized object | Leaks no out-of-contract info |
| Field-level authz on primary API yet omitted in GraphQL/export | Test catches secondary-path flaw |
| Service principal writes on user's behalf | Checks actor/effective user/delegated property scope, preventing confused deputy |

**Tests must use server execution paths**, not just screenshots of a UI missing a column. A good test verifies **the value is absent from responses**, **the database is unmodified**, **events/caches/exports do not leak**, and audits log the right reason/outcome.

### 17.1. Post-update invariant check

For a request allowed to edit only `personalPhone`:

~~~text
Before:
  emp-81.personalPhone = A
  emp-81.salaryMinorUnits = S
  emp-81.tenantId = north
  emp-81.isAdmin = false

Allowed PATCH personalPhone = B

After (if commit succeeds):
  personalPhone = B
  salaryMinorUnits = S        (unchanged)
  tenantId = north           (unchanged)
  isAdmin = false            (unchanged)
~~~

For any payload containing an unauthorized field, **all data** must remain untouched if the API chooses atomic rejection semantics.

### 17.2. Property-based tests and schema evolution

Beyond fixed test cases, generate randomized field combinations, probe all out-of-allowlist properties, multi-level nested paths, and varied roles/scopes. Add tests for **adding a new field to an entity**: by default, new fields **must neither appear in responses nor be writable** until policies, schemas, and tests are deliberately updated.

This is the practical application of **deny by default** during schema evolution.

## 18. Scenario exercise: employee profile leaked via fields and exports

**Context:** An HR SaaS has tenants **atlas** and **nova**.

- Employee **An** can view their own work profile in `atlas` and edit their own `personalPhone`.
- **Binh** is `support_agent` in `atlas`, allowed to read `displayName`/`workEmail` for employees in support scope.
- **Chi** is `payroll_reader` in `atlas`, allowed to read `salary` in scope, not edit.
- **Dung** is `payroll_editor` in `atlas`, able to edit `salary` with valid MFA and approval.
- **Employee emp-A** in `atlas` has `salary`, `personalPhone`, `internalNotes`, `managerId`; **emp-N** is in `nova`.
- **GET /employees/{id}** checks `employee.read` and then returns the raw ORM entity.
- **PATCH /employees/{id}** checks only `employee.update` and updates using the request body.
- GraphQL allows querying `employee.salary` and `employee.manager.personalPhone`.
- CSV export and salary search filters have no separate policies yet.
- CDN cache uses a key containing only employee ID.
- An export job started by Binh runs after Binh's permissions are altered.

**Questions:**

1. Why does checking `employee.read` fail to protect `salary` and `internalNotes` in GET?
2. Since Binh can read `emp-A`'s `displayName`, may Binh view `personalPhone` or `salary`?
3. An sends a PATCH editing `personalPhone` while adding `isAdmin=true`. How should the server respond?
4. Chi has `salary.read`; why is Chi still barred from sending `salaryMinorUnits` in PATCH?
5. Dung has the right role, yet lacks MFA or has an expired approval. Can Dung write salary?
6. If Binh sends a URL with an employee ID in `nova` yet header `tenantId=atlas`, which tenant must the server use?
7. Where must GraphQL aliases, fragments, and nested `manager` be protected?
8. Why are filtering, sorting, and aggregating by salary also property-level authorization issues?
9. Can CSV export directly reuse the admin's response serializer?
10. What vulnerability does a CDN cache key of just employee ID create?
11. What must an export job running after Binh's role is revoked check?
12. What should audit log to detect attempts to edit salary without logging salary values?
13. When adding **bankAccountNumber** to the database, how do you ensure it does not appear automatically?
14. If authorization returns `PERMIT` yet the employee switches tenants before commit, what control is needed?

**Solution hints:**

1. Object-level permission confirms only access to `emp-A`; **salary/internalNotes are separate properties** needing read/projection policies—never serialize raw entities.
2. **No**, unless Binh has a dedicated grant with scope and conditions. In this example, `support_agent` grants only `displayName`/`workEmail`.
3. Reject the whole mutation under an atomic contract; **isAdmin** is outside the writable schema and permissions. Never silently drop it and report success.
4. **Read differs from write.** A `salary.read` grant does not include `salary.write`.
5. **No.** MFA and approvals are mandatory ABAC/workflow conditions that cannot be skipped solely for having the role.
6. The real tenant from the resource store: `emp-N` belongs to **nova**; using `atlas` membership/grants is wrong.
7. At **server resolvers/PEPs** for each resource/property or an equivalent projection; object-level `PERMIT` does not automatically authorize nested fields.
8. They can infer salary values via ordering, counts, or thresholds even though `salary` never appears directly in JSON.
9. **No.** Exports require permissions per action, column, and object; never use a high-privilege serializer for out-of-scope recipients.
10. A salary-containing response generated for `payroll_reader` could be served to `support_agent`/`employee`; projections must be separated by permissions and cache/revalidation managed.
11. Per policy: re-verify user/delegation/property scope at runtime, or prove a pinned delegation remains valid with clear scope/expiry/revocation.
12. Log actor, `requestId`, real tenant, resource, action, `requestedProperties`, `deniedProperties`, `policyVersion`, and outcome; **never log salary values**.
13. Use read DTO/allowlists, write allowlists, and schema-evolution tests; new fields are neither readable nor writable automatically.
14. Use transactions/conditional mutations, version/authorization epochs, or matching consistency mechanisms; never rely solely on request tenant or stale `PERMIT`.

## 19. Property-level authorization design checklist

- [ ] **Object-level authorization** and tenant isolation run before evaluating properties.
- [ ] Every important property has permissions for **read/write/filter/sort/aggregate/export** as needed.
- [ ] Roles and grants are bound to the exact tenant, team, project, or object.
- [ ] Use **response DTOs/allowlists** so new fields never leak automatically.
- [ ] Check nested properties, relations, arrays, derived fields, aliases, and GraphQL resolvers.
- [ ] Never serialize raw ORM entities to APIs, exports, webhooks, or caches outside protected boundaries.
- [ ] Write inputs have explicit schemas; out-of-schema or unauthorized fields are rejected.
- [ ] PUT/PATCH/JSON Patch validate fields/paths after canonicalization, including `move`/`copy`/`remove` operations.
- [ ] Write permissions do not replace validation, approvals, workflows, or business invariants.
- [ ] Reject the entire mutation when an unauthorized property appears if the contract requires atomicity.
- [ ] Never accept self-declared roles, owners, tenants, policy versions, or MFA as authoritative data.
- [ ] ABAC conditions and explicit `DENY` rules are evaluated per defined semantics.
- [ ] PEP enforces on the server across REST, GraphQL, batches, search, exports, jobs, and service-to-service calls.
- [ ] Caches are bound to principal/tenant/projection/policy version with invalidation on permission changes.
- [ ] Never reuse stale `PERMIT`s to bypass revocations, resource moves, or classification changes.
- [ ] Audits log field names and outcomes sufficiently for investigation without recording sensitive values.
- [ ] Test object-level, tenant, read/write, nested fields, new schemas, mass assignment, and inference.
- [ ] Maintain approval, versioning, rollback, and impact assessment processes when editing field policies.

## Key takeaways

**Property-level authorization clarifies not only "who may access which object," but also "who may perform which operations on each property of that object."** A `PERMIT` for **employee.read** does not implicitly allow reading **salary**, and a `PERMIT` for **employee.update** does not automatically grant writing **tenantId** or **roleAssignments**. Systems must evaluate **principal, action, resource, property, and context**, combining RBAC/ABAC, tenant/object scoping, deny by default, and fail closed. **Read DTO allowlists, writable allowlists, server-side control across every data access path, auditing, and negative tests** are essential to prevent data exposure and mass assignment across REST, GraphQL, search, exports, and asynchronous tasks.
