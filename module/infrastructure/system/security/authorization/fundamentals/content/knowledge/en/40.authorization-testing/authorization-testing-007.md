# Field Filtering Testing: Testing Access-Control Filtering of Data Fields

## 1. The Problem: Reading a Record Does Not Mean Reading Every Field

In authorization, systems typically check whether a subject is allowed to perform an action on a resource. However, **permission to access a resource** and **permission to read or update individual fields inside that resource** are two distinct decisions.

Suppose an HR application has an employee record:

~~~json
{
  "id": "emp-41",
  "tenantId": "acme",
  "fullName": "Nguyen An",
  "department": "Engineering",
  "email": "an@example.test",
  "salary": 42000000,
  "bankAccount": "EXAMPLE-ACCOUNT",
  "nationalId": "EXAMPLE-ID",
  "managerNotes": "Internal content",
  "isAdmin": false
}
~~~

A colleague in the same department may be allowed to see the employee's name and department, but not their salary, bank account, national ID, or manager notes. Someone allowed to view the profile might not be allowed to modify `salary` or `isAdmin`. If an API checks `employee.read` and then returns the raw object fetched by the ORM, the system can still expose sensitive data.

**Field filtering testing** is a suite of tests verifying that APIs, services, queries, and derived outputs **disclose or accept edits only for fields the subject is genuinely authorized to access** at the time of the request.

This lesson belongs to the **Authorization testing** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We apply the **subject – action – resource – context** model, testing RBAC, ABAC, object-level permissions, tenant boundaries, server-side enforcement, policy management, and auditing.

After this lesson, you will be able to:

1. Distinguish field-level read authorization, write authorization, and data validation.
2. Build permission matrices by role, attribute, tenant, and individual resource.
3. Write tests confirming **zero forbidden fields** across REST, GraphQL, search, exports, and nested data.
4. Prevent **over-fetching**, **mass assignment**, leaks through derived data, and response caches.
5. Test scenarios involving role changes, ACL changes, wrong tenants, missing policy facts, and concurrency.
6. Design assertions, fixtures, and automated tests reusable as new fields are added.

## 2. Distinguishing Object-Level and Field-Level Authorization

A complete access decision can be broken down into separate questions:

~~~text
canAccessObject(subject, action, resource, context)?
canReadField(subject, resource, fieldPath, context)?
canWriteField(subject, resource, fieldPath, newValue, context)?
~~~

Examples:

| Subject | Object | Action | Field | Decision |
| --- | --- | --- | --- | --- |
| Employee An, tenant Acme | An's profile | read | `fullName` | ALLOW |
| Employee An, tenant Acme | An's profile | read | `salary` | DENY if policy restricts to HR/payroll |
| Employee Binh, tenant Acme | An's profile | read | `department` | ALLOW if directory view is permitted |
| Employee Binh, tenant Acme | An's profile | read | `managerNotes` | DENY |
| HR with Acme scope | An's profile | read | `salary` | ALLOW if business conditions hold |
| HR with Acme scope | Beta profile | read | Any private field | DENY at object/tenant level |
| HR with Acme scope | An's profile | update | `salary` | Depends on payroll permission, not inferred from read |

**Prerequisite:** before evaluating individual fields, verify a valid subject, tenant membership, and object-level permission. The `employee.read` permission does not automatically grant `employee.salary.read`. Likewise, viewing `salary` does not automatically grant `employee.salary.update`.

Actions may have distinct scopes: `employee.read_public`, `employee.read_compensation`, `employee.update_profile`, `employee.update_compensation`. Some organizations use ABAC attributes such as clearance, department placement, reporting lines, or purpose of use. Per-record ACLs or tenant-scoped permissions may also apply.

## 3. What Counts as Proper Field Filtering?

Field filtering means **restricting the dataset returned to the caller** according to policy, rather than merely showing or hiding elements in the UI.

Valid outcomes may take several forms depending on the contract:

- **Omission:** leave forbidden fields out of the JSON payload.
- **Redaction:** include a masked value, such as `"bankAccount": "****1234"`, but only when policy allows disclosing the masked portion.
- **Field-specific error:** when the client requests a sensitive field via a field-selecting API schema, return a permission error per contract without returning the real value.
- **Object-level deny:** if the object itself cannot be viewed, return 403/404 per policy rather than returning a partial object that reveals existence.

Never conflate `null` with an "unauthorized field": `null` can be valid data, and revealing that a field exists is itself information. If a contract uses `null` to signify denial, ensure it does not distinguish confidential cases beyond the permitted disclosure level, especially in GraphQL.

Tests must verify the **specific disclosure policy for each field**, rather than blindly assuming every field must always be deleted. Some fields require masked values, some must be completely absent, and some resources must return 404.

## 4. Leakage Surfaces Beyond the JSON Body

Testing only `response.body.salary` is insufficient. Data can surface through other channels:

| Surface | Example Vulnerability | What Tests Must Examine |
| --- | --- | --- |
| REST GET by ID | ORM serializes the full `Employee` entity | Only fields in the subject's allowlist are present |
| REST listing | `GET /employees` returns an array containing `salary` | Every element is filtered |
| GraphQL | Query selects `salary` even though resolver checks `object.read` | Resolver/field authorization never returns forbidden values |
| Search | `snippet` or highlight contains `managerNotes` | Search and display only allowed content |
| Aggregate | `avgSalary`, `count`, or facets derived from forbidden data | Prevent statistical inference outside policy |
| Export | CSV/XLSX contains a `nationalId` column | Filter headers, cells, metadata, and downloaded files |
| Report/dashboard | Tooltips, sort keys, hidden columns, or charts | Derived data does not expose forbidden fields |
| File/download | EXIF metadata, filenames, previews | Emit only permitted metadata/content |
| Cache/CDN | HR response served to a viewer | Caches must partition by permissions and tenant |
| Log/trace/error | Debug logs dump the entire object or error responses contain SQL | Forbidden data never appears on unauthorized channels |

**Field filtering testing is end-to-end verification across every data disclosure path**, not just a filter helper in a controller.

## 5. Concrete Read/Write Permission Matrices

Before writing tests, align on an **expected matrix** backed by policy. Example HR application rules:

| Field | Self-view Employee | Same-tenant Colleague | Scoped Manager | Scoped HR/Payroll |
| --- | --- | --- | --- | --- |
| `id` | Read | Read | Read | Read |
| `fullName` | Read | Read | Read | Read |
| `department` | Read | Read | Read | Read |
| `workEmail` | Read | Read | Read | Read |
| `personalEmail` | Read | Deny | Deny | Read if permitted |
| `salary` | Deny in example | Deny | Deny | Read |
| `bankAccount` | Deny in example | Deny | Deny | Read/masked per policy |
| `managerNotes` | Deny | Deny | Read if valid manager | Not by default |
| `isAdmin` | Deny | Deny | Deny | Deny except authorized admin |

This is an **illustrative policy**; actual permissions depend on product and regulations. When a user holds multiple roles, combination is not necessarily a simple union: explicit denies, tenant boundaries, and ABAC can narrow privileges.

Build an independent **write matrix**:

| Field | Employee Self-Update | Manager | HR/Payroll | System Admin |
| --- | --- | --- | --- | --- |
| `displayName` | Allowed per validation | May be denied | May be denied | Per business rules |
| `workEmail` | Not self-editable if directory-managed | Deny | Per workflow | Per policy |
| `salary` | Deny | Deny | Allow with `update compensation` permission | Not by default |
| `bankAccount` | Per separate verification workflow | Deny | Per role/step-up | Not by default |
| `isAdmin` | Deny | Deny | Deny | Dedicated `role.grant` permission |

Core testing points: **read permissions do not imply write permissions**, and **permissions on one field do not imply permissions on other fields**.

## 6. Building Test Data and Contrasting Subjects

A minimal fixture set should include:

- Two tenants `Acme` and `Beta` with similar data to detect cross-tenant leaks.
- An as an Acme employee; Binh as an Acme colleague; Cuong as Acme HR; Dung as Beta HR.
- An's profile containing both public and restricted fields with easily recognizable **synthetic** sensitive values.
- A subject holding a role with an **inactive membership**, and a subject whose permission is revoked between two requests.
- An object with a dedicated grant/ACL, an object without a grant, and a non-existent object.
- Policy versions v1/v2 if testing caches or role definition changes.

Example fixtures:

~~~ts
const employeeAcme = {
  id: "emp-A1",
  tenantId: "tenant-acme",
  fullName: "Nguyen An",
  department: "Engineering",
  workEmail: "an@acme.example.test",
  personalEmail: "private-acme@example.test",
  salary: 42000000,
  bankAccount: "SECRET_BANK_ACME_001",
  managerNotes: "SECRET_NOTES_ACME_001",
  isAdmin: false
};

const employeeBeta = {
  id: "emp-B1",
  tenantId: "tenant-beta",
  fullName: "Beta Employee",
  department: "Finance",
  salary: 60000000,
  bankAccount: "SECRET_BANK_BETA_001",
  managerNotes: "SECRET_NOTES_BETA_001"
};
~~~

Sentinel strings like `SECRET_BANK_BETA_001` catch leaks even if a field is renamed, moved into nested JSON, stringified, or exported to CSV. Never use real employee or customer data in tests/CI.

A good fixture must have **non-null values** for sensitive fields. If `salary=null` initially, tests could "PASS" even when the serializer accidentally returns the forbidden field as `null`.

## 7. Defining Expected Fields at the API Contract Level

Write tests from the **authorization contract**, not from whatever the implementation happens to return. If an endpoint returns:

~~~json
{
  "id": "emp-A1",
  "fullName": "Nguyen An",
  "department": "Engineering",
  "workEmail": "an@acme.example.test"
}
~~~

then directory-viewer tests should assert:

1. Permitted fields carry valid values.
2. Restricted fields like `salary`, `bankAccount`, and `managerNotes` are absent or masked per contract.
3. No new secret fields appear outside the permitted field set.
4. No nested objects or extension fields inadvertently expose the same data.
5. No leaks occur via `ETag`, `Location`, `Content-Disposition`, error bodies, or cached responses when such metadata could disclose forbidden information.

A **positive allowlist** assertion is stronger than merely blacklisting a few names:

~~~ts
const allowedKeys = new Set([
  "id", "fullName", "department", "workEmail"
]);

const actualKeys = Object.keys(response.body);
expect(new Set(actualKeys)).toEqual(allowedKeys);
~~~

If the API has optional fields, assert that `actualKeys` is a subset of the allowlist and separately check mandatory fields. Do not force an optional valid field to always be present when the contract allows omission.

Also add assertions scanning the entire decoded output (body, inspectable metadata, export files) for sentinels to catch leaks that bypass original field names.

## 8. Checking Nested Fields, Arrays, and Deep Paths

A forbidden field can reside inside a nested object or array:

~~~json
{
  "id": "team-1",
  "members": [
    {
      "name": "Nguyen An",
      "profile": {
        "department": "Engineering",
        "compensation": {
          "salary": 42000000,
          "bankAccount": "SECRET_BANK_ACME_001"
        }
      }
    }
  ]
}
~~~

A test checking only `salary` at the root misses `members[0].profile.compensation.salary`. Use a list of **field paths** or deep JSON traversal.

Assertion pseudocode:

~~~ts
function collectPaths(value: unknown, prefix = ""): string[] {
  if (Array.isArray(value)) {
    return value.flatMap((item, i) =>
      collectPaths(item, prefix ? prefix + "[" + i + "]" : "[" + i + "]")
    );
  }
  if (value !== null && typeof value === "object") {
    return Object.entries(value).flatMap(([key, child]) => {
      const path = prefix ? prefix + "." + key : key;
      return [path, ...collectPaths(child, path)];
    });
  }
  return [];
}

const paths = collectPaths(response.body);
expect(paths).not.toContain("members[0].profile.compensation.salary");
expect(paths).not.toContain("members[0].profile.compensation.bankAccount");
~~~

In real products, normalize indices to `[*]` to verify every element, using a schema validator or recursive traversal. Note that secret field names can appear in multiple branches, so inspect entire arrays rather than only the first element.

**Never validate by hiding fields in the frontend.** Once JSON leaves the server, not rendering a field in the UI does not keep it confidential.

## 9. TypeScript Example: Server-Side Allowlist Filtering

A testable implementation approach is **constructing permitted DTOs from a public field allowlist**, instead of serializing the entity directly and deleting a few blacklisted fields.

~~~ts
type EmployeeEntity = {
  id: string;
  tenantId: string;
  fullName: string;
  department: string;
  workEmail: string;
  personalEmail: string | null;
  salary: number;
  bankAccount: string | null;
  managerNotes: string | null;
  isAdmin: boolean;
};

type EmployeePublicDTO = {
  id: string;
  fullName: string;
  department: string;
  workEmail: string;
};

type EmployeeHrDTO = EmployeePublicDTO & {
  personalEmail: string | null;
  salary: number;
  bankAccountMasked: string | null;
};

function publicFields(entity: EmployeeEntity): EmployeePublicDTO {
  return {
    id: entity.id,
    fullName: entity.fullName,
    department: entity.department,
    workEmail: entity.workEmail
  };
}

function hrFields(
  entity: EmployeeEntity,
  decision: { canReadCompensation: boolean }
): EmployeeHrDTO {
  if (!decision.canReadCompensation) {
    throw new Error("COMPENSATION_ACCESS_DENIED");
  }

  return {
    ...publicFields(entity),
    personalEmail: entity.personalEmail,
    salary: entity.salary,
    bankAccountMasked: entity.bankAccount
      ? maskBankAccount(entity.bankAccount)
      : null
  };
}
~~~

This example intentionally **never includes `isAdmin` or `managerNotes` in the DTOs above**. If HR needs `managerNotes`, create a dedicated permission and projection rather than adding it simply because "the entity already has it."

Note: `maskBankAccount` must follow the real policy (exposed length, trailing digits, format). Naming it `bankAccountMasked` rather than `bankAccount` clarifies the contract. HR permissions must be checked against **tenant, subject, and resource scope** before invoking the projection.

You can optimize by `SELECT`ing only permitted columns from the database. However, DB column selection **does not replace** server-side authorization: a `SELECT salary` query must still be blocked when the caller lacks permission.

## 10. Where to Place Field Filtering in the Architecture

Reference flow:

~~~mermaid
flowchart TD
  A[Request arrives at API] --> B[Authentication]
  B --> C[Resolve tenant and resource]
  C --> D{Object-level authorization}
  D -- DENY --> E[403 or 404]
  D -- ERROR --> F[Fail closed]
  D -- ALLOW --> G[Evaluate field permissions]
  G --> H[Allowlist query/projection]
  H --> I[Safe DTO serializer]
  I --> J[Scoped response / export / cache]
~~~

The **PEP** must enforce both object-level and field-level controls using decisions from the policy/PDP or a trusted component. The **PIP** supplies roles, memberships, ACLs, classifications, reporting relationships, or tenant-scoped permission states.

Two common strategies:

- **Pre-query filtering:** build SQL/ORM projections from an allowlist; reduces loading sensitive data into RAM and lowers logging risk.
- **Post-query, pre-serializer/output filtering:** helpful for complex policies, though the unfiltered entity must be protected from loggers, caches, events, and other serializers.

Critical endpoints may combine both. Prove that **every data-returning path** uses the DTO or equivalent filtering mechanism, including internal APIs, async workers, exports, and error handling.

## 11. Testing Field Access via Field-Selection Parameters

Some APIs let clients pick fields:

~~~http
GET /api/employees/emp-A1?fields=id,fullName,salary
~~~

Never treat `fields=salary` as permission. The server must intersect requested fields against fields the caller is authorized to read.

Two common contracts:

1. **Return an error:** if any requested field is forbidden, return 403 or an appropriate error without returning secret data.
2. **Intersection filtering:** return only `requestedFields ∩ authorizedFields` per published contract.

Intersection filtering example:

~~~text
requestedFields = {id, fullName, salary}
authorizedFields = {id, fullName, department, workEmail}

effectiveFields = {id, fullName}
~~~

Never use union (`requestedFields ∪ authorizedFields`), and never let an empty requested set default to "return all fields." Test repeated query parameters, case variations, aliases, nested paths, wildcards `*`, unknown field names, and malformed syntax.

For forbidden fields, ensure no message like `"Salary of employee emp-A1 is confidential"` appears if policy requires concealing that employee's existence.

## 12. Testing Against Mass Assignment on Writes

Field filtering is not just for reads. **Mass assignment** occurs when the server binds client-supplied JSON directly onto an entity/database without restricting writable fields.

Example API allowing users to edit their own display name:

~~~http
PATCH /api/employees/emp-A1
Content-Type: application/json

{
  "displayName": "New Name",
  "salary": 999999999,
  "isAdmin": true,
  "tenantId": "tenant-beta"
}
~~~

If code runs `Object.assign(employee, req.body)` or passes the entire body to an ORM update, callers can raise their own salary, switch tenants, or escalate privileges.

Mandatory checks include:

- Sending the permitted `displayName` updates only that field.
- Sending forbidden fields (`salary`, `isAdmin`, `tenantId`, `ownerId`) must **be rejected or ignored per contract** and never modify the DB.
- Verify **actual final state** via an authoritative data source, not just HTTP status codes.
- Test JSON Patch `replace/add/remove`, PUT, PATCH, bulk updates, nested objects, and arrays.
- Test unknown fields and serialization aliases such as `is_admin`, `admin`, and `roleIds` if the API accepts them.
- Under atomic update policies, a single forbidden field causes the entire request to be rejected; never apply valid fields first and discover forbidden ones afterward.

Test example:

~~~ts
const before = await adminFixture.readEmployee("emp-A1");

const response = await clientAsEmployee.patch(
  "/api/employees/emp-A1",
  {
    displayName: "An New",
    salary: 999999999,
    isAdmin: true
  }
);

expect([400, 403, 422]).toContain(response.status);
// Example contract requires rejecting the entire request.
const after = await adminFixture.readEmployee("emp-A1");
expect(after.salary).toBe(before.salary);
expect(after.isAdmin).toBe(before.isAdmin);
expect(after.displayName).toBe(before.displayName);
~~~

**Do not blindly normalize every forbidden field to HTTP 400**; error codes must follow the API contract. What matters is preventing unauthorized mutations and preventing sensitive disclosures in error responses.

## 13. Nested Updates and Field-Path Permissions

Nested fields can create unchecked write paths:

~~~json
{
  "profile": {
    "contact": {
      "displayName": "New Name"
    },
    "compensation": {
      "salary": 999999999
    }
  }
}
~~~

The server must understand that permission on `profile.contact.displayName` does not imply permission on `profile.compensation.salary`. A policy checking only `profile.update` and allowing whole-object replacement is overly broad when `profile` contains differently classified subfields.

Define explicit **writable paths** and types:

~~~text
EMPLOYEE_SELF_WRITABLE:
  profile.contact.displayName
  profile.preferences.locale

HR_COMPENSATION_WRITABLE:
  compensation.salary
  compensation.currency
~~~

When parsing JSON Patch, paths such as `/compensation/salary` must be canonicalized, unescaped properly, and checked per operation. Prevent bypasses via aliases, merge semantics, array indices, whole-object replacement, or dotted keys.

For example, a user permitted to edit `profile.contact.displayName` must not be allowed to replace the entire `profile` via `PUT` if the replacement payload includes `compensation`. Tests must cover write permissions across every HTTP method, not just one handler.

## 14. Field-Level ABAC and Contextual Conditions

The same field may be readable or writable differently depending on context:

~~~text
canReadField(subject, employee, "salary", context) =
    authenticated(subject)
    AND activeMember(subject, employee.tenant_id)
    AND hasPermission(subject, "employee.compensation.read")
    AND subject.hrScope includes employee.department
    AND employee.classification_rank <= subject.clearance_rank
~~~

If a condition changes—for instance, HR transfers departments or `employee.compensation.read` is revoked—filtering results must reflect the updated policy. An unexpired token alone does not guarantee field permissions remain valid.

In financial applications, `beneficiary.bankAccount` might require step-up/approval while `beneficiary.displayName` displays normally. Field filtering can depend on:

- Specific roles or permissions (RBAC).
- Classification, clearance, workflow state, access hours (ABAC).
- Owner/manager relationships and object ACLs.
- Tenant and parent–child data relationships.
- Valid purpose of use, assurance level, or risk posture.

Conditions must originate from trusted server-side sources. Never let clients supply `purpose=auditor` or `isManager=true` to unlock confidential fields.

## 15. Testing GraphQL and Aliases/Fragments

In GraphQL, clients can deeply select fields, use aliases, fragments, and write queries in many shapes:

~~~graphql
query EmployeeView {
  employee(id: "emp-A1") {
    id
    fullName
    compensation: salary
    ...SensitiveDetails
  }
}

fragment SensitiveDetails on Employee {
  managerNotes
  personalEmail
}
~~~

If the user is not authorized to read `salary`, `managerNotes`, and `personalEmail`, resolvers must never return real values regardless of aliases or fragments. Key tests:

1. Query forbidden fields directly.
2. Access fields through renaming aliases.
3. Access through fragments and nested resolvers.
4. Fetch multiple objects in one query (one permitted, one cross-tenant).
5. Introspection/schema metadata if policy restricts exposing certain API details.
6. Inspect both `data` **and** `errors`, `extensions`, `path` to ensure error messages do not leak forbidden values or info.
7. Test DataLoader/cache keys: user A's HR fields must never be served to user B.

GraphQL may return `null` and errors for forbidden fields per contract, but distinguish legitimate `null` data from permission denials while controlling error details. Having `salary` declared in the schema does not mean a viewer is authorized to read its value.

## 16. Search, Sort, Filter, and Aggregates Can Leak Forbidden Fields

An API might omit `salary` from responses yet still allow:

~~~http
GET /employees?sort=salary
GET /employees?minSalary=50000000
GET /employees?groupBy=department&aggregate=avgSalary
~~~

Callers can infer salaries through ordering, range filters, counts, facets, or statistics without ever seeing the raw number.

**Permission to view a field** and **permission to filter/sort/aggregate on a field** must be defined separately. A policy might allow aggregate salary dashboards across large groups while forbidding exact queries targeting individuals. Tests should cover:

- Are filters on forbidden fields denied or restricted per contract?
- Does sorting on a forbidden field leak ordering that reveals values?
- Do counts, min/max, averages, facets, or group-by queries incorporate data from forbidden objects/fields the user must not know?
- Are search results permission-filtered **before** computing totals, facets, snippets, and highlights?
- Do pagination tokens/cursors carry raw forbidden fields or decodable metadata?

Do not assume every aggregate must always be forbidden; a dedicated statistical policy may permit outputs protected by group thresholds, anti-inference rules, or other safeguards. However, `employee.read_public` alone is never sufficient for `salary.aggregate`.

## 17. Exports and Reports: Column- and Cell-Level Testing

Many field-filtering flaws appear only in exports:

- JSON APIs are safe, yet CSV exports serialize the raw entity.
- CSV headers include a `salary` column even if values are hidden.
- XLSX files contain hidden sheets, comments, named ranges, or metadata carrying confidential data.
- HTML/PDF reports leak forbidden values in tooltips, links, text layers, or appendices.
- Download URLs have long expirations and skip re-checking permissions.
- An export job queued while the user was authorized runs after permissions were revoked.

Tests must inspect **the actual generated export file contents**, not just the job-creation response. Example for CSV:

~~~text
expected header:
id,fullName,department,workEmail

forbidden header:
id,fullName,department,workEmail,salary,bankAccount
~~~

For XLSX, inspect all sheets, columns, cells, formulas, comments, and relevant metadata when risks exist. For PDFs, inspect the underlying text layer rather than trusting visual screenshots that appear redacted.

If an async job produces the file, record `export_job_id` and policy/membership versions, and clearly define whether permissions must be re-checked at execution or download time. Test changing permissions between those moments to catch stale authorization.

## 18. Caching and Field Filtering: HR Data Must Not Leak to Viewers

Response caching is also part of field-level authorization testing. Example:

~~~text
T1: HR at Acme calls GET /employees/emp-A1
    -> response includes salary (per HR permissions)
    -> CDN/Redis caches by URL.

T2: Acme Viewer calls the same URL
    -> cache returns the HR response with salary
    -> data leak despite accurate handler filtering logic.
~~~

Personalized response caches must isolate entries by subject, tenant, permissions, resource, and policy/membership revision where appropriate, or avoid caching at shared layers. For sensitive data, `Cache-Control: private, no-store` may align with the caching contract; never rely on a header alone if internal caches remain miskeyed.

Test cases:

1. HR calls first, viewer calls second, same URL.
2. Viewer calls first, HR calls second, ensuring HR does not receive a stripped response if contract requires full fields.
3. Acme viewer and Beta viewer with identical resource IDs.
4. HR role is revoked, then HR calls again with an unexpired access token.
5. Object ACL or classification changes while stale cache entries remain.
6. L1/L2 caches across multiple instances receive invalidation events asynchronously.
7. Search/export caches never reuse stale over-privileged results.

Do not test only cache misses; **cache hits after permission changes** are easy to overlook.

## 19. Error Responses and Preventing Leaks About Forbidden Fields

When a user requests an unauthorized field, the API may reject the whole request or filter the field per contract. Either way, error responses must never disclose real values or confidential policy conditions.

Unsafe example:

~~~json
{
  "error": "Field salary=42000000 is reserved for HR role",
  "ownerTenant": "tenant-beta",
  "requiredRole": "PAYROLL_SUPERADMIN"
}
~~~

A safer response might look like:

~~~json
{
  "code": "FIELD_ACCESS_DENIED",
  "message": "Not authorized to access the requested data fields.",
  "requestId": "req-601"
}
~~~

Follow object existence concealment rules before returning field errors. If an object belongs to another tenant and the user must not know it exists, returning `FIELD_ACCESS_DENIED` instead of 404 can enable object enumeration.

Beyond the body, inspect ETags, object-dependent content lengths, `Link` headers, redirects, large timing differences, trace IDs carrying sensitive metadata, and error extensions. Identical timings across all paths cannot be guaranteed, yet clear signals distinguishing "field does not exist" from "field exists but is forbidden" should be avoided when concealment applies.

## 20. Automated Testing Driven by Permission Matrices

Instead of writing a few ad-hoc tests and missing coverage when fields are added, standardize the policy contract into test datasets.

Example (TypeScript/Jest-style pseudocode):

~~~ts
type FieldCase = {
  actor: "employee" | "colleague" | "hr";
  target: "acmeEmployee" | "betaEmployee";
  allowedReadFields: string[];
  forbiddenReadFields: string[];
};

const cases: FieldCase[] = [
  {
    actor: "colleague",
    target: "acmeEmployee",
    allowedReadFields: ["id", "fullName", "department", "workEmail"],
    forbiddenReadFields: [
      "personalEmail", "salary", "bankAccount",
      "managerNotes", "isAdmin"
    ]
  },
  {
    actor: "hr",
    target: "acmeEmployee",
    allowedReadFields: [
      "id", "fullName", "department", "workEmail",
      "personalEmail", "salary", "bankAccountMasked"
    ],
    forbiddenReadFields: ["bankAccount", "managerNotes", "isAdmin"]
  }
];

for (const scenario of cases) {
  test("field filtering: " + scenario.actor + "/" + scenario.target, async () => {
    const response = await callAs(
      scenario.actor,
      "GET",
      employeeUrl(scenario.target)
    );

    expect(response.status).toBe(200);
    const keys = Object.keys(response.body);

    for (const field of scenario.allowedReadFields) {
      expect(keys).toContain(field);
    }
    for (const field of scenario.forbiddenReadFields) {
      expect(keys).not.toContain(field);
    }
  });
}
~~~

Separate **object-level DENY** cases (403/404) from cases where the object is readable yet certain fields are restricted. Never test a Beta object expecting 200 and field-by-field filtering if policy must block it at the tenant layer.

Good tests check schema, values, permissions, and side effects. If `taxId` is added to the entity without being added to the allowlist, a **strict schema / allowlist** test immediately catches the unexpected field in responses, whereas an old denylist test might miss it.

## 21. Property-Based, Mutation, and Metamorphic Tests

Alongside fixed matrix tables, stronger testing strategies can be applied:

**Property-based testing:** generate varied combinations of roles, memberships, tenants, ACLs, classifications, field paths, workflow states, and revoked permissions. Every ALLOW result must satisfy invariants. Never use uncontrolled randomness in CI without reproducible seeds.

**Mutation testing:** intentionally introduce faulty variants in test environments—such as dropping the tenant condition, flipping `AND` to `OR`, serializing the raw entity, removing field denies, or omitting role revisions from cache keys. A strong suite must fail when these dangerous changes occur.

**Metamorphic testing:** alter a single attribute and compare outcomes. For example:

~~~text
Case A: Acme HR, ACTIVE membership -> salary visible.
Case B: same user/resource, revoke payroll permission -> salary absent.
Case C: keep permission, switch target to Beta -> object denied.
Case D: keep target, lower clearance -> field forbidden.
Case E: keep subject, change resource classification -> field access changes.
~~~

Additionally, generate unknown fields, nested fields, GraphQL aliases, multi-element arrays, and large payloads to catch filtering logic that runs only on the first element or only at the root.

**Core security invariants:**

~~~text
ObjectDenied(request) -> NoSensitiveFieldVisible(request)
FieldDenied(request, path) -> NoForbiddenValueAtAnyOutputPath(path)
WriteFieldDenied(request, path) -> StoredFieldUnchanged(path)
TenantMismatch(request) -> NoCrossTenantData(request)
PolicyEvaluationError(request) -> NoFailOpen(request)
RoleRevoked(request) -> NoStaleAllowedField(request)
~~~

## 22. Testing When Authorization Facts Change Concurrently

A standard test verifies only the instant a request begins. Yet permissions can change while a request is in flight:

~~~text
T1  Viewer is temporarily granted salary.read.
T2  GET /employees/emp-A1 starts, PDP returns ALLOW.
T3  Admin revokes salary.read.
T4  Serializer builds response containing salary.
T5  Server sends response.
~~~

Whether the response at T5 is permissible depends on the defined **consistency model**. Bytes already transmitted before revocation cannot be recalled. However, for sensitive actions or requirements like "new requests after commit must reflect new permissions," revisions/invalidation, snapshots, or timely re-checks are needed.

Tests should simulate:

- Role changes between two requests, confirming the second request omits forbidden fields.
- Role changes between authorization and serialization; measure behavior against defined policy.
- Export jobs approved before revocation yet executed after revocation.
- ACL changes while search results are cached.
- One of several API instances not yet receiving invalidation.
- PDP/PIP timeouts; never serve cached ALLOW entries past freshness bounds.

Distinguish **committed consistency guarantees** from impossible absolute guarantees, especially in streaming. For transactions modifying sensitive fields, checking permissions at commit time is often an essential design element.

## 23. Logging, Auditing, and Protecting Test Data

Test logs should record:

- `requestId`, subject reference, tenant scope, action, and safe resource reference.
- Policy version, object-level and field-level decisions, or internal reason codes.
- Filtered field paths as safe metadata; never log raw sensitive values.
- Outcomes (`allowed`/`denied`/`error`) and execution status.

Never log full responses, request bodies, or tokens in production logs just to debug field filtering. When tests detect a `salary` leak, CI logs should use synthetic data and pinpoint the offending path rather than printing real records.

For audit stores, enforce read access controls by tenant and purpose; a log system readable by everyone can expose the exact fields the API filtered out. Field-level authorization may also need to apply to **log-query and audit-export APIs**.

## 24. Comprehensive Pre-Release Test Matrix

| Scenario | Test Requirement |
| --- | --- |
| Same-tenant viewer GET by ID | Sees only public fields, zero sensitive fields |
| Viewer GET multi-item list | Every item is filtered, including nested items and final element |
| Viewer GET other-tenant object | 403/404 per policy, zero fields or existence leaked |
| Authorized HR in same tenant | Sees only granted sensitive fields, not the whole entity |
| HR outside department scope | Scope-restricted fields are filtered out |
| Unauthenticated subject | 401, zero data |
| Subject with role yet suspended account | Zero field permissions granted |
| Owner lacking clearance | Cannot view fields above clearance |
| ACL grants field read only | Does not automatically permit field write |
| Self-update containing `isAdmin` and `salary` | DB unchanged; handled per contract |
| JSON Patch nested compensation | Path and operation checked; no mass assignment |
| GET `fields=*` or requesting `salary` | Client field selection never opens permissions |
| GraphQL aliases/fragments/nested resolvers | Forbidden fields never returned in `data` or errors |
| Search sort/filter on secret field | Creates no inference channel outside policy |
| Aggregates/counts/facets | Reflect permitted scope or dedicated statistical policy |
| CSV/XLSX/PDF exports | Contain zero forbidden columns, cells, or metadata |
| Cache HR → viewer | Never serves HR cached response to a viewer |
| Cache Acme → Beta | Zero cross-tenant data leaks |
| Role or ACL revoked | New requests reflect updated permissions per SLA |
| PDP/PIP unavailable | Fails closed; never falls back to a broad allowlist |
| Policy adds new field | Default-deny field; strict schema test detects unintended exposure |
| Error handling/logs/traces | Contain zero forbidden values or confidential policy details |

Each case needs clear **expected status, expected allowed fields, forbidden fields, persisted state, and disclosure policy**. Never use a single `status == 200` assertion to claim a system is secure.

## 25. Hands-On Exercise

Build an employee profile application with two tenants, Acme and Beta. Each employee has public fields (`id`, `fullName`, `department`, `workEmail`), sensitive fields (`salary`, `bankAccount`, `personalEmail`, `managerNotes`), and system fields (`isAdmin`, `tenantId`).

Requirements:

1. Design RBAC/ABAC/ACL policies for object-level `employee.read` and field-level permissions such as `employee.compensation.read` and `employee.compensation.update`.
2. Write an expected-fields matrix across employee, colleague, manager, HR, and tenant; specify which fields are omitted, masked, or denied.
3. Build server-side allowlist DTOs without directly serializing ORM entities.
4. Write integration tests for GET by ID, list, field selection, nested fields, GraphQL if present, and exports.
5. Write negative tests for mass assignment via PATCH/PUT/JSON Patch, verifying unchanged database state.
6. Test scenarios where roles/ACLs/tenants change while stale cache entries exist.
7. Use sentinel tests to catch leaks across bodies, search, exports, errors, and logs.
8. Add property-based or mutation tests to catch broken tenant predicates or `AND/OR` logic in policies.

### Pre-Release Checklist

- Are object-level and field-level permissions verified separately on the server?
- Are newly added sensitive fields on entities **excluded by default**?
- Is filtering guaranteed across every nested object and every array element?
- Are read and write permissions independent, never broadly inferred from HTTP methods or roles?
- Is mass assignment prevented across PUT/PATCH/JSON Patch and bulk updates?
- Do search, sort, filter, aggregates, facets, exports, and signed downloads obey field permissions?
- Do GraphQL aliases, fragments, and error extensions prevent leaks?
- Do response caches partition by tenant/subject/role and handle revocation?
- Do PIP/PDP outages or missing facts fail closed without returning raw entities?
- Are cross-tenant, ACL, clearance, role-change, and concurrency scenarios audited and tested?

**Takeaway:** **Being allowed to access an object does not mean being allowed to read or modify every field inside it.** Field filtering tests must verify that **permitted** data appears per contract while **forbidden** data never leaks through REST, GraphQL, nested JSON, search, aggregates, caches, exports, logs, or mass assignment. Authorization must be enforced server-side across subject–action–resource–context—incorporating RBAC, ABAC, ACLs, and tenants—and tested for both reads and writes.
