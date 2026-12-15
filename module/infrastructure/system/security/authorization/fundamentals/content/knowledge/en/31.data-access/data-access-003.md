# Column-level security — Protecting access at the data column level

> **Chapter:** Data access  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Permission to read a record **does not imply** permission to read every column of that record; permission to edit one field **does not imply** permission to update every attribute. **Column-level security (CLS)** binds read and write access per column or column group, working alongside **row-level, object-level, and tenant-level authorization** enforced on the server.

An HR application holds a record:

~~~json
{
  "employeeId": "e42",
  "tenantId": "t1",
  "displayName": "An",
  "department": "Engineering",
  "workEmail": "an@example.invalid",
  "personalEmail": "an.personal@example.invalid",
  "salaryMinor": 85000000,
  "bankAccountLast4": "1234",
  "internalInvestigationNote": "Restricted"
}
~~~

A teammate may be permitted to view display name, department, and work email, yet **must not automatically view salary, personal email, or investigation notes**. A manager authorized to update a subordinate's department likewise is not automatically permitted to modify salary, role, tenant, or account status.

If the API does:

~~~ts
// WRONG: missing field-level authorization.
const employee = await employeeRepo.findById(req.params.id);
return res.json(employee);
~~~

or:

~~~ts
// WRONG: client can mass-assign role, salary, owner...
await employeeRepo.update(req.params.id, req.body);
~~~

the system can suffer from **excessive data exposure**, **mass assignment**, and **broken authorization**, even when the user is logged in and the record belongs to a valid tenant.

### Learning objectives

After this lesson, learners will be able to:

- Define CLS and distinguish it from **row-level security (RLS)**, object-level, tenant-level, and API field-level authorization.
- Design a permission matrix with **separate read/write permissions per column**, role, subject, resource, and context.
- Classify sensitive data, establish a permission catalog, and apply the principle of least privilege.
- Practice PostgreSQL `GRANT SELECT(column)`, `GRANT UPDATE(column)`, views, and integration with RLS.
- Understand the limits of database column privileges when end users share a single application DB role.
- Enforce **projection allowlists**, input DTO allowlists, conditional writes, field masking/redaction, and auditing on the server.
- Prevent leaks through `SELECT *`, ORMs, GraphQL, search, exports, caches, analytics, errors, and aggregates.
- Handle dynamic RBAC/ABAC policies, purpose, consent, revocation, policy caching, and system failures.
- Build tests proving prohibited columns **cannot be read, written, returned, or inferred without authorization**.

## 1. What is column-level security?

**Column-level security** controls who may **SELECT/read**, **INSERT/initialize**, **UPDATE/modify**, or receive the data of **a specific column**.

~~~text
Employee record e42
  display_name           -> team members may read
  work_email             -> team members may read
  personal_email         -> authorized HR or data subject
  salary_minor           -> authorized payroll/HR
  bank_account_last4     -> payroll for approved purpose
  investigation_note     -> designated investigators only
  mfa_recovery_codes     -> never expose as raw stored secret
~~~

CLS answers:

1. May the actor view employee `e42`?
2. For `e42`, may the actor view `salary_minor`?
3. May the actor **edit** `salary_minor` or only read it?
4. May the actor read `personal_email` for the current purpose?
5. If the actor invokes an export, may that column be exported to a file?
6. When data reaches caches, events, or logs, are sensitive columns still protected?

**Row permissions and column permissions are two independent dimensions:** being permitted to read a record does not guarantee reading every column; being permitted to view the salary column does not guarantee viewing every employee's salary.

## 2. Distinguishing row-, object-, tenant-, and column-level

| Layer | Question | Example |
|---|---|---|
| Authentication | Who is the subject? | User `u17` is authenticated |
| Function-level | Which function may be invoked? | `employee.viewProfile` |
| Tenant-level | Which tenant may be used? | `u17` is active in `t1` |
| Row-level | Which rows may be accessed? | Only personnel within authorized scope |
| Object-level | Which object may be acted upon? | `employee:e42` but not `e44` |
| Column-level | Which columns may be read/written? | Read `work_email`, not `salary_minor` |
| Context-aware | When / why? | Approved payroll task, session assurance |
| Data-layer | Where are constraints enforced? | Query projection, DB grants/RLS, guarded writes |

A decision:

~~~text
ALLOW_READ(user, employee, column, context) =
  authenticated(user)
  AND tenantAccess(user, employee.tenant)
  AND objectAccess(user, employee)
  AND columnReadPermission(user, column, employee, context)
  AND noExplicitDeny(user, employee, column, context)
~~~

Do not merely check a coarse `employee.read` and return the entire object.

## 3. Two-tenant SaaS example

Suppose:

~~~text
Tenant t1:
  employee e42: Engineering, owner u42, salary 85m
  employee e43: Finance, owner u43, salary 90m
  u17: Engineering team member
  u18: HR analyst, only permitted to view assigned payroll scope
  u19: payroll approver, permitted to update salary if workflow is valid
  u20: security investigator, reads notes on assigned cases

Tenant t2:
  employee e44: owner u44, salary 95m
  u17: has no t2 membership
~~~

Sample permissions:

- `u17` may view `e42`'s directory info, not salary, personal email, or investigation notes.
- `u18` has `employee.salary.read` for an approved set of `t1` employees; **does not automatically have `salary.update`**.
- `u19` has `employee.salary.update` if the payroll workflow is approved, but does not automatically read investigation notes.
- `u20` has `employee.investigationNote.read` for assigned cases, and does not automatically view salary.
- No `t1` user may use guessable IDs to read `e44@t2`.
- Raw MFA recovery secrets are never returned via profile APIs for any role.

| Column / operation | u17 teammate | u18 HR analyst | u19 approver | u20 investigator |
|---|---|---|---|---|
| `display_name` read in scope | Yes | Yes | Yes | Per case |
| `work_email` read in scope | Yes | Yes | Yes | Per case |
| `personal_email` read | No | Per purpose | Not by default | Per case |
| `salary_minor` read | No | Per HR scope | Per workflow | No |
| `salary_minor` edit | No | No | Only when approved | No |
| `bank_account_last4` read | No | Per payroll purpose | As needed | No |
| `investigation_note` read | No | No | No | Per case |
| `tenant_id` edit | No | No | No | No |
| MFA recovery codes raw read | No | No | No | No |

Every "Yes" cell **always depends on row/object/tenant permissions**, never the entire tenant or entire table.

## 4. Designing permissions by action and column

A permission catalog:

~~~text
employee.directory.read
employee.workEmail.read
employee.personalEmail.read
employee.salary.read
employee.salary.update
employee.bankAccountSummary.read
employee.investigationNote.read
employee.department.update
employee.profile.export
employee.payroll.export
employee.sensitiveFields.breakGlass
~~~

**Read and write permissions are separated**:

~~~text
read(employee.salary) != update(employee.salary)
update(employee.department) != update(employee.role)
read(employee.profile) != export(employee.payroll)
~~~

A PDP input:

~~~json
{
  "subject": {"id":"u18","tenantId":"t1","role":"hr_analyst"},
  "action": "employee.salary.read",
  "resource": {
    "type":"employee",
    "id":"e42",
    "tenantId":"t1",
    "column":"salary_minor"
  },
  "context": {
    "purpose":"approved_payroll_review",
    "caseId":"payroll-cycle-42"
  }
}
~~~

**Never trust `purpose` or `caseId` merely because the client sent those strings.** The server must verify an active workflow/approval bound to the actor, tenant, resource, and action.

## 5. PEP/PDP/PIP/PAP and enforcement

~~~mermaid
flowchart TD
    A[Client requests to view/edit employee] --> B[PEP authenticate and map action]
    B --> C[PIP: tenant, object, column classification]
    D[PAP: field policy, RBAC ABAC version] --> E[PDP: decide row, column, context]
    C --> E
    E --> F{PERMIT?}
    F -- No --> G[DENY or omit field]
    F -- Yes --> H[Projected SELECT or guarded UPDATE]
    H --> I[Field-aware serializer]
    I --> J[Audit decision + enforcement outcome]
    G --> J
~~~

- **PEP:** API handler, GraphQL resolver, service, worker, or repository gating the data access path.
- **PDP:** Computes PERMIT/DENY per subject/action/resource/column/context, returning masking/redaction obligations if defined by policy.
- **PIP:** Roles, groups, memberships, case assignments, classification, consent/approvals, object state.
- **PAP:** Manages permission catalog, policy versions, approvals, and revocations.
- **Data layer:** Queries exact columns and executes guarded SELECT/INSERT/UPDATE, rather than hiding fields only on the frontend.
- **Audit:** Logs decisions and enforcement outcomes while avoiding logging raw secrets or salaries.

**Never let the PEP place secret data into a response and rely on the frontend to filter it out.**

## 6. Classifying data to design column policies

| Classification | Examples | Suggested policy |
|---|---|---|
| Public | Public profile display name | Viewable within appropriate resource/API scope |
| Internal | Work email, department | Authenticated + tenant/object scope |
| Confidential | Personal email, address | Role/purpose/need-to-know |
| Restricted | Salary, fraud notes, compensation decisions | Narrow roles, approval, audit |
| Secret | Reset tokens, MFA recovery secrets, API credentials | Never returned raw via generic APIs; dedicated secret manager/workflow |

**Classification does not grant permissions by itself:** `salary_minor` being restricted still requires rules stating who may view/edit it, why, and on which resources.

Decisions may be influenced by:

- Role (`hr_analyst`, payroll approver, investigator).
- Relationship to the employee, case, or project.
- Server-verified purpose and approval.
- Sensitivity level, consent/retention, and applicable legal constraints.
- Status of the employee, case, incident, or legal hold.
- Session assurance/MFA/time window per policy.
- Explicit deny and Separation of Duties (SoD).

**An `HR` role does not automatically allow reading salaries across all tenants.**

## 7. Database column privileges differ from API field-level authorization

**DB column privileges** control which columns a **database role** can directly SELECT/INSERT/UPDATE.

**API field-level authorization** controls which fields an **end user/service actor** may view or edit on which resource, according to business policy.

Suppose requests from u17, u18, and u19 all pass through one pooled PostgreSQL role:

~~~text
Database sees: app_runtime
Business identities: user u17, u18, u19
~~~

If `app_runtime` is granted `GRANT SELECT(salary_minor)` to serve an HR endpoint, the database **cannot automatically distinguish u17 from u18**. A buggy controller using the same role could still read salary for u17 if proper PEP/PDP/guards are missing.

Layers to combine:

1. PEP/PDP checks actor/action/tenant/object/column.
2. Repository uses projections and allowlisted updates.
3. Split DB roles by function/service where feasible.
4. RLS/guarded SQL protects tenant/row scope.
5. Views, column privileges, and restricted roles serve as defense in depth.
6. Output serializers/DTOs continue enforcing API policy.
7. Check permissions of workers and BI/admin tools, not just HTTP routes.

**Never infer "the DB already has column GRANTs, so every API user is protected."**

## 8. Defense across multiple layers

~~~text
Frontend:
  Hide unauthorized fields/buttons -> UX only
  NOT a security boundary.

HTTP/GraphQL/gRPC:
  Authenticate + PDP per actor, action, object, field.
  Mandatory on the server.

Repository:
  Explicit SELECT columns + guarded UPDATE fields.
  Prevent broad queries, field injection, and TOCTOU.

Database:
  Least-privilege roles, column GRANTs,
  RLS + constraints + views/functions where appropriate.

Search/cache/export/warehouse:
  Authorized row/field projections per consumer.
  Prevent derived data from becoming a bypass path.
~~~

A request authorized to read a profile must not cause the system to log the entire salary, cache the full employee entity publicly, or emit the full payload in an SSE notification. Permission boundaries must follow the data to every consumption channel.

## 9. PostgreSQL schema for the HR example

~~~sql
CREATE TABLE public.employee_profiles (
  tenant_id uuid NOT NULL,
  employee_id uuid NOT NULL,
  display_name text NOT NULL,
  department text NOT NULL,
  work_email text,
  personal_email text,
  salary_minor bigint,
  bank_account_last4 char(4),
  investigation_note text,
  classification text NOT NULL DEFAULT 'internal',
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, employee_id)
);

CREATE INDEX employee_profiles_by_department
  ON public.employee_profiles (tenant_id, department);
~~~

- A composite primary key helps avoid cross-tenant joins/foreign keys when used consistently.
- `salary_minor` is an integer in minor currency units; currency/scale must be defined.
- `classification` can reflect object sensitivity, **but does not replace per-column classification**.
- `version` supports optimistic concurrency for updates.
- Table DDL does not create authorization: DB roles, RLS, and permission/constraint logic are still needed.
- Never store raw MFA codes in a generic employee table.

Tables can be split by sensitivity:

~~~text
employee_directory
employee_private_contacts
employee_compensation
employee_investigation_records
identity_credentials / secret manager
~~~

**Splitting tables does not protect by itself** if a service still JOINs and returns everything, but it helps separate DB privileges, service ownership, and curb `SELECT *`.

## 10. SQL: column-level GRANTs in PostgreSQL

Functional DB roles:

~~~sql
-- Executed by migration/admin role.
CREATE ROLE directory_reader NOLOGIN;
CREATE ROLE hr_salary_reader NOLOGIN;
CREATE ROLE payroll_salary_writer NOLOGIN;

GRANT USAGE ON SCHEMA public
TO directory_reader, hr_salary_reader, payroll_salary_writer;

-- Prevent default table privileges for PUBLIC.
REVOKE ALL PRIVILEGES
ON TABLE public.employee_profiles FROM PUBLIC;

-- Only the directory columns needed for reading.
GRANT SELECT (
  tenant_id,
  employee_id,
  display_name,
  department,
  work_email
) ON TABLE public.employee_profiles
TO directory_reader;

-- Salary reader only reads columns matching its function.
GRANT SELECT (
  tenant_id,
  employee_id,
  salary_minor
) ON TABLE public.employee_profiles
TO hr_salary_reader;

-- Writer needs row/version identifiers and updates narrow columns.
GRANT SELECT (
  tenant_id,
  employee_id,
  version
) ON TABLE public.employee_profiles
TO payroll_salary_writer;

GRANT UPDATE (
  salary_minor,
  version
) ON TABLE public.employee_profiles
TO payroll_salary_writer;
~~~

Expected outcomes **if the roles truly hold only the grants above**:

~~~sql
-- Executed as directory_reader.
SELECT employee_id, display_name, work_email
FROM public.employee_profiles;
-- These columns can be SELECTed per column grants,
-- while still subject to RLS/row scope.

SELECT employee_id, salary_minor
FROM public.employee_profiles;
-- Permission denied because salary_minor privilege is missing.
~~~

**Common pitfalls to watch:**

- `GRANT SELECT(column)`/`UPDATE(column)` grants access to a **DB role**, not individual HTTP users.
- If a role still holds **table-level SELECT**, omitting a column grant does not deny it.
- PostgreSQL checks privileges for columns referenced in `WHERE`, `ORDER BY`, `JOIN`, or `RETURNING`, not only the output list.
- `SELECT *` generally requires read privileges on all expanded columns; avoid it in sensitive code even if the DB blocks it.
- `REVOKE ... FROM PUBLIC` does not remove grants inherited via other roles; audit **effective privileges**.
- `GRANT UPDATE(salary_minor)` does not control **which employee's** salary a user may edit.
- Writer roles should not hold `DELETE`, `TRUNCATE`, or table-owner privileges unless needed.
- Database privileges do not replace approval, SoD, tenant, resource, and session policies.

### INSERT and DELETE do not share the same semantics

PostgreSQL supports column-specific privileges for `SELECT`, `INSERT`, and `UPDATE`. However, an employee-creation command must populate tenant/owner from server context; having INSERT on a column does not mean the client may self-assert that value.

`DELETE` is a **row-level** operation, not "deleting a column"; it requires a DELETE grant and row/action policy. `TRUNCATE` is table-wide and does not filter via RLS like DELETE, so never grant it to normal runtime roles.

## 11. Effective privileges are the union of GRANTs

A DBA writes:

~~~sql
REVOKE SELECT (salary_minor)
ON TABLE public.employee_profiles FROM directory_reader;
~~~

**This may fail to block `directory_reader` from reading salary** if the role still inherits table-level `GRANT SELECT ON employee_profiles` or holds a broader role membership.

Effective privileges can come from:

~~~text
Direct table-level GRANT
Direct column-level GRANT
Role membership / inherited privileges
GRANT to PUBLIC
Owner/superuser/privileged execution
Views/functions executing with owner/definer privileges
~~~

Therefore:

1. Create separate runtime roles by responsibility.
2. Avoid broad table-level SELECT when the goal is column restriction.
3. Use DB introspection and test queries under the **actual runtime role**.
4. Review default privileges and grants after schema migrations.
5. Inspect views, functions, materialized views, and reporting roles that might re-expose salary.
6. Never use the migration owner or superuser to test CLS.
7. Document which service uses which role; never share one all-privileged DB role across every API.

**`REVOKE` is not a business-policy explicit deny.** If a role retains permission via another grant, access remains effective.

## 12. RLS and column privileges: two orthogonal axes

**Row-Level Security (RLS)** restricts **rows**, while column privileges restrict **columns**:

~~~text
directory_reader:
  SELECT display_name, department, work_email
  NOT SELECT salary_minor

RLS tenant guard:
  only rows tenant = t1

Effective data:
  authorized rows intersect authorized columns
~~~

A tenant RLS policy:

~~~sql
ALTER TABLE public.employee_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.employee_profiles FORCE ROW LEVEL SECURITY;

CREATE POLICY employee_tenant_read
ON public.employee_profiles
FOR SELECT
TO directory_reader, hr_salary_reader, payroll_salary_writer
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**Critical caveats:**

- `app.tenant_id` must be verified by the server and set on **the exact transaction/connection**; users must not choose tenant authority themselves.
- Runtime roles must not be superuser or have `BYPASSRLS`; avoid table-owner privileges.
- Tenant-only RLS can still let a role view **all rows in the same tenant**, so object-level guards are still needed.
- Multiple **permissive policies** on the same command/role combine with **OR**, rather than automatically becoming tenant AND owner.
- DB-role RLS does not distinguish individual HTTP users sharing an app role.
- Custom GUCs can be overwritten if an attacker runs arbitrary SQL under the app role; treat them as defense in depth.

### Transaction-local tenant context

~~~ts
async function withTrustedTenant<T>(
  db: Database,
  tenantId: string, // Server verified.
  work: (tx: DbTransaction) => Promise<T>
): Promise<T> {
  return db.transaction(async (tx) => {
    await tx.query(
      "SELECT set_config('app.tenant_id', $1, true)",
      [tenantId]
    );
    return work(tx);
  });
}
~~~

`true` scopes the setting to the transaction. `set_config` and the queries must share the same connection; commit/rollback prevents `t1` context from leaking to `t2` when connections are pooled.

## 13. Database views: project only needed columns, but review privileges and RLS

A directory view:

~~~sql
-- Alternative to letting an app role read the base table directly.
CREATE VIEW public.employee_directory_view AS
SELECT tenant_id, employee_id, display_name,
       department, work_email
FROM public.employee_profiles;

GRANT SELECT ON public.employee_directory_view
TO directory_reader;
~~~

The view contains only the listed columns. However:

- A view **does not revoke** privileges the caller already holds on the base table. If the view is meant to be the sole access path, audit and restrict base-table grants accordingly.
- In PostgreSQL, views carry owner or invoker privilege/RLS semantics depending on version and configuration. Do not assume caller RLS automatically applies identically through a view.
- Depending on version, options such as `security_invoker` and `security_barrier` affect how validation and query plans execute, and do not by themselves guarantee field/tenant policies.
- Views protect **returned columns**, not **which employee rows** a user may read.
- Views filtering on tenant values from request bodies/URLs are insufficient without verifying actor/tenant.
- `SECURITY DEFINER` stored functions require review of owner, `search_path`, `EXECUTE` grants, and dynamic SQL.

**Views and column grants can be combined or adapted**, without needing every mechanism simultaneously once effective privileges and all access paths are secured.

## 14. Query projection: read only the columns needed for the operation

A directory API:

~~~sql
-- $1 trustedTenantId, $2 employeeId
SELECT employee_id, display_name,
       department, work_email
FROM public.employee_profiles
WHERE tenant_id = $1 AND employee_id = $2;
~~~

Better than `SELECT *`, yet **insufficient for object-level authorization** if not everyone in `t1` may read `e42`. Add a PDP/guard for owner, team, or ACL.

An illustrative ORM projection:

~~~ts
const directory = await db.employeeProfile.findFirst({
  where: {
    tenantId: trustedTenantId,
    employeeId: requestedEmployeeId
    // Add object scope per policy.
  },
  select: {
    employeeId: true,
    displayName: true,
    department: true,
    workEmail: true
  }
});

if (!directory) return http(404);
return http(200, directory);
~~~

Anti-pattern:

~~~ts
// WRONG: full entity includes salary/privateNote.
const employee = await db.employeeProfile.findUnique({
  where: { employeeId: requestedEmployeeId }
});
logger.info("employee", employee);
return employee;
~~~

Even if a serializer strips salary from the HTTP response, salary may already have entered logs, caches, or error reporting. **Early projection** limits sensitive data in memory and uncontrolled copies.

### Guarded salary query

~~~sql
-- $1 tenantId, $2 employeeId, $3 authenticated HR actorId
SELECT e.employee_id, e.salary_minor
FROM public.employee_profiles AS e
WHERE e.tenant_id = $1
  AND e.employee_id = $2
  AND EXISTS (
    SELECT 1 FROM hr_salary_assignments AS a
    WHERE a.tenant_id = e.tenant_id
      AND a.employee_id = e.employee_id
      AND a.actor_id = $3
      AND a.active = TRUE
      AND a.expires_at > CURRENT_TIMESTAMP
  );
~~~

This is an **illustrative object guard**; the service PEP must still check `employee.salary.read`, membership, purpose, and approval if policy requires them. Never run this SQL with a self-asserted actor ID.

## 15. Masking, redaction, and transformation differ from raw read permission

| PDP outcome | Example | Meaning |
|---|---|---|
| `DENY` | Omit `salaryMinor` | Actor lacks permission |
| `MASK` | `"****1234"` | Sees only partial account number |
| `TRANSFORM` | Salary band instead of exact salary | Permitted to see range only |
| `AGGREGATE` | Threshold-checked group payroll sum | Permitted only for aggregate reporting |
| `PERMIT_RAW` | Exact salary | Sufficient permission/approval |

**Masking does not replace authorization**: if an actor is not permitted to know a bank account exists, returning `"****1234"` still leaks information.

### Omission differs from `null`

~~~json
{"displayName":"An","workEmail":"an@example.invalid"}
~~~

versus:

~~~json
{"displayName":"An","salaryMinor":null}
~~~

`null` can be interpreted as "no value present," "not authorized to view," or "actual NULL value." The API must define a clear output contract and avoid error or redaction metadata that leaks the existence of sensitive columns.

### Masking is not the same as encryption

- **Encryption at rest** protects stored data, but does not authorize queries once decrypted.
- **Transport TLS** protects the network, not whether a user may view salary.
- **Masking** reduces output granularity, without removing raw values from logs or the DB.
- **Tokenization/secret managers** restrict raw value retrieval, yet still require permission to detokenize.
- **CLS** governs when, for whom, and at what level data may be read, written, or transformed.

Never use "the column is encrypted" as an excuse to return ciphertexts or decryption keys to every service.

## 16. TypeScript: modeling actor, column, and context sources

An example PDP modeling business fields:

~~~ts
type ReadableColumn =
  | "displayName"
  | "department"
  | "workEmail"
  | "personalEmail"
  | "salaryMinor"
  | "bankAccountLast4"
  | "investigationNote";

type Actor = {
  id: string;
  tenantId: string; // Server-verified active tenant.
  active: boolean;
  roles: readonly ("employee" | "hr_analyst" |
                   "payroll_approver" | "investigator")[];
};

type EmployeeResource = {
  id: string;
  tenantId: string;
  department: string;
  ownerUserId: string;
  classification: "internal" | "restricted";
};

type VerifiedAccessContext = {
  isTenantMember: boolean;
  canViewEmployeeObject: boolean;
  hasApprovedHrAssignment: boolean;
  hasApprovedPayrollPurpose: boolean;
  hasActiveInvestigationCase: boolean;
  strongSessionAssurance: boolean;
  policyVersion: string;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode };
}

function permit(reasonCode: string): Decision {
  return { effect: "PERMIT", reasonCode };
}

const POLICY_VERSION = "employee-column-v4";
~~~

`Actor` comes from authentication, and `EmployeeResource` comes from a tenant-scoped PIP/DB. The booleans in `VerifiedAccessContext` **are trusted server outputs**, not flags from request JSON.

For example, `hasApprovedHrAssignment` must be verified specifically for **u18, e42, tenant t1**, the right purpose, and active validity. Never cache a boolean that `u18` can read salary and reuse it for employee `e43`.

## 17. TypeScript: per-column read PDP

~~~ts
function decideReadColumn(
  actor: Actor,
  employee: EmployeeResource,
  column: ReadableColumn,
  ctx: VerifiedAccessContext
): Decision {
  if (!actor.active ||
      !ctx.isTenantMember ||
      !ctx.canViewEmployeeObject ||
      actor.tenantId !== employee.tenantId ||
      ctx.policyVersion !== POLICY_VERSION) {
    return deny("RESOURCE_OR_CONTEXT_DENIED");
  }

  switch (column) {
    case "displayName":
    case "department":
    case "workEmail":
      return permit("DIRECTORY_FIELD_ALLOWED");

    case "personalEmail":
      if (employee.ownerUserId === actor.id ||
          (actor.roles.includes("hr_analyst") &&
           ctx.hasApprovedHrAssignment)) {
        return permit("PERSONAL_CONTACT_ALLOWED");
      }
      return deny("PERSONAL_CONTACT_DENIED");

    case "salaryMinor":
      if (actor.roles.includes("hr_analyst") &&
          ctx.hasApprovedHrAssignment &&
          ctx.hasApprovedPayrollPurpose &&
          ctx.strongSessionAssurance) {
        return permit("SALARY_READ_ALLOWED");
      }
      return deny("SALARY_READ_DENIED");

    case "bankAccountLast4":
      if (actor.roles.includes("hr_analyst") &&
          ctx.hasApprovedPayrollPurpose &&
          ctx.hasApprovedHrAssignment) {
        return permit("BANK_SUMMARY_ALLOWED");
      }
      return deny("BANK_SUMMARY_DENIED");

    case "investigationNote":
      if (actor.roles.includes("investigator") &&
          ctx.hasActiveInvestigationCase &&
          ctx.strongSessionAssurance) {
        return permit("INVESTIGATION_NOTE_ALLOWED");
      }
      return deny("INVESTIGATION_NOTE_DENIED");
  }
}
~~~

TypeScript unions prevent unknown fields in type-checked code. **Runtime requests still require parsing/allowlisting**, because incoming JSON does not obey TypeScript types. If a new field is added without a rule, the policy must **deny by default**; never add a default `permit`.

### Never apply column permissions to the wrong object

A user permitted to view `e42`'s salary via an HR approval does not thereby gain access to `e43`'s salary. Likewise, an `investigationNote` from another case must not be exposed simply because the actor holds the investigator role. Resource and context binding are mandatory.

## 18. TypeScript: validating client-requested field lists

A client may send:

~~~json
{"fields":["displayName","workEmail","salaryMinor"]}
~~~

The server parses against a field catalog, then runs the PDP for **each field**:

~~~ts
const FIELD_CATALOG = [
  "displayName", "department", "workEmail",
  "personalEmail", "salaryMinor",
  "bankAccountLast4", "investigationNote"
] as const;

function parseColumns(raw: unknown): ReadableColumn[] | null {
  if (!Array.isArray(raw) || raw.length === 0 ||
      raw.length > FIELD_CATALOG.length) {
    return null;
  }
  const names = new Set<string>(FIELD_CATALOG);
  const result: ReadableColumn[] = [];

  for (const value of raw) {
    if (typeof value !== "string" ||
        !names.has(value) ||
        result.includes(value as ReadableColumn)) {
      return null;
    }
    result.push(value as ReadableColumn);
  }
  return result;
}

type ProjectionDecision =
  | { allowed: true; fields: readonly ReadableColumn[] }
  | { allowed: false };

function authorizeRequestedColumns(
  actor: Actor,
  employee: EmployeeResource,
  requested: readonly ReadableColumn[],
  ctx: VerifiedAccessContext
): ProjectionDecision {
  const allAllowed = requested.every(
    (col) => decideReadColumn(
      actor, employee, col, ctx
    ).effect === "PERMIT"
  );
  return allAllowed
    ? { allowed: true, fields: requested }
    : { allowed: false };
}
~~~

This example picks **strict mode**: if the client requests a prohibited field, the entire request is rejected. An API may instead choose **partial projection**, returning only allowed fields, provided the contract clearly defines omitted fields and avoids leaking metadata in omission reasons.

**Never concatenate client-sent column names directly into SQL.** SQL parameters bind **values**, not identifiers safely. The query builder must map authorized fields to fixed column names from a server allowlist; never construct `SELECT <client-provided-columns> FROM ...`.

### Watch TypeScript casts

The cast `value as ReadableColumn` in the example is only safe because the catalog check ran first. Without `names.has(value)`, a TypeScript cast **performs no runtime validation** and is not a security control.

## 19. Write permissions: preventing mass assignment

A dangerous generic endpoint:

~~~http
PATCH /api/tenants/t1/employees/e42
Content-Type: application/json

{
  "displayName": "An",
  "department": "Engineering",
  "salaryMinor": 1,
  "tenantId": "t2",
  "role": "admin"
}
~~~

If the server runs:

~~~ts
// WRONG: sensitive attributes chosen by the client.
await db.employeeProfile.update({
  where: { employeeId: req.params.employeeId },
  data: req.body
});
~~~

then an `employee.department.update` permission can be abused to alter salary, tenant, or role. **Input shape validation does not replace per-field authorization**, though strict allowlists ensure unauthorized fields cannot slip into writes.

### Separate commands by business action

~~~text
PATCH /employees/:id/display-name
  permission: employee.displayName.update

PATCH /employees/:id/department
  permission: employee.department.update

POST /payroll/employee/:id/salary-changes
  permission: employee.salary.changeRequest

POST /payroll/salary-changes/:requestId/approve
  permission: employee.salary.approve

POST /payroll/salary-changes/:requestId/apply
  permission: employee.salary.update
~~~

This does not dictate an exact endpoint count, but **business actions must be distinct** rather than using one generic `employee.write` to update any column.

### Strict DTO + explicit mapping

~~~ts
type SalaryChangeInput = {
  proposedSalaryMinor: number;
  expectedEmployeeVersion: number;
  approvalId: string;
};

function parseSalaryChangeInput(
  raw: unknown
): SalaryChangeInput | null {
  if (!raw || typeof raw !== "object" ||
      Array.isArray(raw)) return null;

  const r = raw as Record<string, unknown>;
  const allowed = [
    "proposedSalaryMinor",
    "expectedEmployeeVersion",
    "approvalId"
  ];
  if (Object.keys(r).some((k) => !allowed.includes(k))) {
    return null;
  }
  if (!Number.isSafeInteger(r.proposedSalaryMinor) ||
      Number(r.proposedSalaryMinor) < 0 ||
      !Number.isSafeInteger(r.expectedEmployeeVersion) ||
      Number(r.expectedEmployeeVersion) < 0 ||
      typeof r.approvalId !== "string" ||
      r.approvalId.length === 0) {
    return null;
  }
  return {
    proposedSalaryMinor: Number(r.proposedSalaryMinor),
    expectedEmployeeVersion: Number(r.expectedEmployeeVersion),
    approvalId: r.approvalId
  };
}
~~~

The DTO omits `tenantId`, `employeeId`, `actorId`, `role`, or self-asserted `salaryApproved`. The server obtains tenant/actor from authentication and employee ID from the route, then **resolves the real resource**.

## 20. PDP for `updateSalary` differs from `readSalary`

An actor permitted to read salary **does not automatically have permission to update it**.

~~~ts
type VerifiedSalaryUpdateContext = {
  actorTenantMembershipActive: boolean;
  actorPayrollWriteGrantActive: boolean;
  approvalValidForEmployeeAndAmount: boolean;
  requesterAndApproverIndependent: boolean;
  strongSessionAssurance: boolean;
  policyVersion: string;
};

function decideSalaryUpdate(
  actor: Actor,
  employee: EmployeeResource,
  ctx: VerifiedSalaryUpdateContext
): Decision {
  if (!actor.active ||
      actor.tenantId !== employee.tenantId ||
      !actor.roles.includes("payroll_approver") ||
      !ctx.actorTenantMembershipActive ||
      !ctx.actorPayrollWriteGrantActive ||
      !ctx.approvalValidForEmployeeAndAmount ||
      !ctx.requesterAndApproverIndependent ||
      !ctx.strongSessionAssurance ||
      ctx.policyVersion !== POLICY_VERSION) {
    return deny("SALARY_UPDATE_DENIED");
  }
  return permit("SALARY_UPDATE_ALLOWED");
}
~~~

These flags are **verified PIP outputs bound to employee, amount, actor, tenant, approval ID, and time**. Otherwise, a client could submit `e42`'s approval to update `e43`, or supply a salary outside the approved amount.

### Separate requester and approver

In salary-change workflows, `requester` and `approver` may need to be two distinct individuals under SoD. The actor applying the change may also need to be distinct, per policy. Never take `approvedBy` or `isApproved=true` from the body as proof; use an integrity-protected, server-managed approval record.

## 21. SQL: guarded UPDATE for the exact column and object

Suppose `salary_change_approvals` stores approval evidence from an authoritative workflow. An illustrative guard:

~~~sql
-- $1 tenantId trusted
-- $2 employeeId
-- $3 authenticated payroll actorId
-- $4 proposedSalaryMinor validated
-- $5 expectedEmployeeVersion
-- $6 verified approvalId
UPDATE public.employee_profiles AS e
SET salary_minor = $4,
    version = e.version + 1
WHERE e.tenant_id = $1
  AND e.employee_id = $2
  AND e.version = $5
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = e.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
      AND m.can_update_salary = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM salary_change_approvals AS a
    WHERE a.tenant_id = e.tenant_id
      AND a.employee_id = e.employee_id
      AND a.approval_id = $6
      AND a.approved_salary_minor = $4
      AND a.status = 'approved'
      AND a.used_at IS NULL
      AND a.expires_at > CURRENT_TIMESTAMP
      AND a.approved_by <> a.requested_by
  )
RETURNING e.employee_id, e.version;
~~~

Good properties:

- The `UPDATE` only modifies `salary_minor` and `version`, not `owner`, `tenant`, or `department`.
- Tenant, employee, version, membership, and approval are all checked.
- Approval must match **both employee and amount**.
- If `RETURNING` yields no rows, **never report APPLIED**.
- Do not return raw salary in `RETURNING` when the writer lacks salary read permission.
- `expectedVersion` prevents stale updates after the object changes.

**Note:** This SQL **illustrates a guarded write** and is not a complete production workflow. It assumes compatible database privileges, RLS `UPDATE` policies, schemas, and grant tables are configured. For instance, the RLS example in section 12 only had a SELECT policy; running UPDATE requires an appropriate UPDATE policy with `USING`/`WITH CHECK`. Never disable RLS or use superuser to bypass missing policies.

### One-time approvals must be consumed atomically

Checking `a.used_at IS NULL` inside `EXISTS` **does not consume the approval**. If an approval is single-use, you must:

~~~text
BEGIN TRANSACTION
  1. Lock approval row (SELECT ... FOR UPDATE)
     and verify actor/action/tenant/employee/amount/expiry.
  2. Lock or guarded-UPDATE employee by version.
  3. Conditionally update approval used_at / consumed status
     and verify affected rows.
  4. Write audit and outbox.
COMMIT if all steps succeed; otherwise ROLLBACK.
~~~

Concurrency guarantees also depend on isolation/locking and membership revocation policies. Never assume a single `UPDATE` with `EXISTS` resolves all races against roles/approvals in other tables or services.

## 22. TOCTOU, optimistic concurrency, and permission revocation

Race condition:

~~~text
T0: u19 has salary.update on e42, workflow approved.
T1: PDP PERMIT.
T2: Approval is revoked or e42 moves tenant/owner.
T3: Repository runs UPDATE salary WHERE employee_id=e42.
T4: Write commits contrary to live permissions.
~~~

Mitigations:

1. Include tenant, employee, action, approval, state, and version in the guarded write.
2. Use `expectedVersion` and return `CONFLICT` when stale.
3. Across multiple related rows, use appropriate transactions, locks, and isolation levels.
4. When the PDP runs in another service, define permission and approval consistency/revisions.
5. Never cache `salary.update` PERMITs too long or reuse them for other employees.
6. Role/approval/membership revocations must affect writes within a defined SLA.
7. One-time approvals must be consumed atomically with the update.
8. Audits separate policy decisions from enforcement outcomes.
9. Email/queue side effects require outboxes and idempotent consumers.
10. When facts are insufficient, fail closed; never fall back to a generic UPDATE.

Do not equate **a SQL query with a WHERE clause** with cross-service authorization consistency. Consistency guarantees must match the operation's sensitivity and impact.

## 23. Indirect leakage: WHERE, ORDER BY, and COUNT are also access

An API might omit `salary_minor` from output yet still leak it via:

~~~http
GET /employees?salaryMin=80000000
GET /employees?sortBy=salaryMinor
GET /employees?department=Engineering&salaryMax=90000000
~~~

Inference paths:

- Filtering by salary reveals who exceeds a threshold.
- Sorting by salary reveals ranking without returning values.
- Counting results across multiple thresholds allows estimating salaries.
- `DISTINCT`/`GROUP BY`/facets can expose distributions.
- Error messages involving salary conditions can reveal field existence.
- A derived `highIncomeFlag` field can reflect restricted data.

**The server must authorize using columns in filters, sorts, groupings, and predicates**, not only in JSON response fields.

In PostgreSQL, a query referencing salary in `WHERE` or `ORDER BY` normally requires `SELECT` privilege on the salary column. However, if the application shares an app DB role that has salary access for HR, a buggy public endpoint using the same role can leak filtered results. Business PEP/PDP checks remain mandatory.

### Allowlist sorting and filtering

~~~ts
const DIRECTORY_SORTS = [
  "displayName",
  "department"
] as const;

function isAllowedDirectorySort(raw: unknown): boolean {
  return typeof raw === "string" &&
    DIRECTORY_SORTS.some((s) => s === raw);
}
~~~

Never allow a directory user to choose `salaryMinor` as a sort key merely because the response omits the salary field. For users allowed to read salaries of only a subset of employees, sorting by salary over **the full set** can still leak the ordering of unauthorized rows.

## 24. Aggregates and reporting can also disclose data

~~~sql
SELECT department,
       AVG(salary_minor) AS average_salary
FROM public.employee_profiles
WHERE tenant_id = $1
GROUP BY department;
~~~

If a group contains only one person, the average salary is that person's salary. Even in larger groups, multiple queries with slightly different filters can isolate an individual's salary.

Dedicated policies are needed for:

1. `employee.payroll.aggregateRead` and `employee.payroll.export`.
2. Row/tenant/department scoping before aggregation.
3. Permission to use salary in filters, sorts, and groupings.
4. Minimum group-size thresholds and small-group suppression where required.
5. Defenses against drill-down and differencing attacks via repeated small variations.
6. Limiting precision, granularity, filters, and query budgets.
7. For sensitive cases, additional privacy techniques; group-size thresholds alone do not prevent all inference.
8. Auditing query scope and result sensitivity without logging raw salary values.

**Aggregates are derived data requiring authorization**, not public by default merely because individual employee rows are omitted.

## 25. ORMs, GraphQL, and nested field authorization

~~~graphql
query Employee {
  employee(id: "e42") {
    displayName
    workEmail
    salaryMinor
    investigationNote
  }
}
~~~

If the `employee` resolver checks only object-level `employee.read` and returns the full ORM entity, nested field resolvers can expose sensitive columns.

Requirements:

- Check permissions **per field** or use a policy-aware server projection layer.
- Never share full-entity DataLoaders/caches across different actors, tenants, or field scopes.
- Enforce policy across fragments, aliases, variables, nested lists, relations, and mutation return fields.
- Never treat hiding a field from UI or schema docs as a security boundary; clients can write arbitrary queries.
- Never prefetch `salaryMinor` and log it before a field resolver denies access.
- For GraphQL subscriptions/events, recheck field-level output on every emitted update.

An aliased query:

~~~graphql
query {
  a: employee(id: "e42") { displayName }
  b: employee(id: "e42") { salaryMinor }
}
~~~

Even though `a` and `b` target the same employee, `b` still requires `employee.salary.read` on `e42`. If using GraphQL errors or nulls for forbidden fields, ensure messages do not disclose values or unauthorized resource existence.

## 26. JSONB and derived fields still require policies

A `metadata jsonb` column holding:

~~~json
{
  "publicNote": "Team updated",
  "salaryAdjustmentReason": "Restricted",
  "fraudCaseId": "case42"
}
~~~

A DB `GRANT SELECT(metadata)` applies to **the entire JSONB column**, not separately to `publicNote` vs. `fraudCaseId`. Move private keys to separate tables/columns or project JSON via queries/views/functions and enforce field policies at the API.

Example:

~~~sql
SELECT employee_id,
       jsonb_build_object(
         'publicNote', metadata ->> 'publicNote'
       ) AS safe_metadata
FROM employee_extended
WHERE tenant_id = $1 AND employee_id = $2;
~~~

Projection is only an output layer; supplement it with row/object authorization and DB privilege reviews on `metadata`. Never accept arbitrary JSON paths from clients to bypass field policies.

### Derived fields carry their own sensitivity

~~~text
salaryBand          = derive(salaryMinor)
totalCompensation   = salaryMinor + bonus
highIncomeFlag      = salaryMinor > threshold
bankAccountLast4    = mask(bankAccountNumber)
~~~

These values can disclose sensitive facts even without raw salary or full account numbers. Evaluate **permissions on derived outputs**, rather than assuming safety because the field name differs from the source column.

## 27. Search indexes, caches, object storage, and logs

Data flows can extend well beyond PostgreSQL tables:

~~~text
PostgreSQL HR tables
  -> search index (autocomplete, snippets, facets)
  -> Redis cache (directory/full profile)
  -> SSE event stream (employee.updated)
  -> CSV/Excel/PDF export
  -> analytics warehouse/dashboard
  -> observability traces/logs
~~~

CLS must follow data scope across every path:

**Search indexes:** Do not index salary or private notes into a shared public search index. Search hits, facets, autocomplete, suggestions, and counts can all leak fields. If index ACL updates lag revocation, recheck before displaying sensitive data.

**Caches:** Cache keys and payloads must account for actor, tenant, resource, field projection, and policy revision; never reuse `u18`'s full HR entity for `u17`. Invalidate on role, ACL, purpose, or classification changes.

**Events:** `employee.salaryChanged` must not broadcast raw salaries to all subscribers. Enforce per-recipient event permissions and projections; `eventType`, `changedFields`, and employee IDs can also be sensitive metadata.

**Exports:** CSV/Excel/PDF/reports need separate actions and field allowlists rather than inheriting UI read access. Temporary files and private download links require protection, TTLs, and access checks.

**Warehouses:** PostgreSQL RLS and column GRANTs do not automatically carry over to analytics replicas. BI dashboards and datasets need their own row/column policies and functional service accounts.

**Logs/traces:** Never log full ORM entities, raw salaries, tokens, decryption keys, investigation notes, or sensitive SQL bind values. Audits retain enough metadata for traceability without becoming a secondary secrets store.

## 28. Asynchronous workers and exports

A job:

~~~json
{
  "jobId": "export-42",
  "requestedBy": "u18",
  "tenantId": "t1",
  "fields": ["employeeId", "displayName", "salaryMinor"],
  "status": "QUEUED"
}
~~~

`202 Accepted`/`QUEUED` **does not prove every field in the job was authorized**.

The worker must:

1. Verify producer/job provenance and requester/delegated grants.
2. Check the `employee.payroll.export` action.
3. Resolve the exact employee set within tenant and object scope.
4. Authorize each field/row or the proven-valid set.
5. Recheck expiry, role, and purpose at execution per policy, or use a committed authorization artifact with clear provenance, scope, TTL, and revocation semantics.
6. Limit row/column counts, batch sizes, concurrency, and sensitive export rates.
7. Store exports in private storage, issuing download URLs only upon permission checks.
8. Audit job, fields, scope, and commit outcome without logging raw salaries.
9. Clean up temporary files and manage link expiry/revocation.
10. Never run workers as DB superuser/owner merely to skip grants.

**Confused deputy:** A worker with a broad DB role can be tricked by a low-privilege user into exporting the entire tenant's salaries if it trusts `fields=["salaryMinor"]` from the payload. Workers must enforce per-field policies just like synchronous APIs.

### Bulk updates

A bulk salary update must verify actor, action, tenant, employee, approval, and version **for every item**. Under all-or-nothing semantics, lacking permission on one employee must roll back the entire batch. Under partial semantics, only authorized items are APPLIED, and the response must not disclose out-of-scope resources. Never reuse the first item's PDP PERMIT for all items.

## 29. Policy caches, revocation, and fail-closed behavior

An overly broad cache:

~~~text
canRead[u18] = true
canRead[hr_analyst] = true
~~~

omits tenant, resource, column, action, and purpose.

A cache key/snapshot may require:

~~~text
actor/service identity
tenantId + employeeId
column + action (read/write/export)
policy version + role/membership/ACL revision
purpose/approval/case assignment when required
classification + relevant session context + expiry
~~~

**Sufficient cache keys do not replace invalidation.** If `u18` loses the HR assignment while a salary PERMIT cache remains live, a subsequent response could leak data. Sensitive permissions need near-query/commit rechecks and clear revocation SLAs.

When the PDP or PIP is unavailable:

- Never fall back to `SELECT *` to "keep the app running."
- Never return full entities hoping the UI hides fields.
- Return an error, 403, 503, or partial error per contract, never emitting forbidden fields.
- Never serve stale cached ALLOWs beyond the consistency policy.
- Audit ERROR/NOT_APPLIED and metrics without logging sensitive values.

**Deny by default applies to columns too**: a newly added field without a policy rule must be denied, not automatically exposed to every role.

## 30. Per-field auditing: decision vs. enforcement outcome

A field-read event:

~~~json
{
  "eventType": "authorization.column_read",
  "requestId": "req-employee-42",
  "actorId": "u18",
  "tenantId": "t1",
  "resourceType": "employee",
  "resourceId": "e42",
  "action": "employee.salary.read",
  "column": "salary_minor",
  "decision": "PERMIT",
  "policyVersion": "employee-column-v4",
  "enforcementResult": "RETURNED"
}
~~~

A write request permitted by the PDP that did not commit:

~~~json
{
  "eventType": "authorization.column_update",
  "actorId": "u19",
  "tenantId": "t1",
  "resourceId": "e42",
  "action": "employee.salary.update",
  "column": "salary_minor",
  "decision": "PERMIT",
  "enforcementResult": "CONFLICT",
  "affectedRows": 0,
  "expectedVersion": 8
}
~~~

**PERMIT is the policy decision; APPLIED/RETURNED is the actual enforcement effect.** The repository may return 0 rows because version, state, or ACL changed; never report success based solely on the PDP.

Audits should record request ID, actor/service identity, tenant/resource, column/action, policy/version, appropriate reason codes, approval ID/provenance, and outcome, **never old/new salaries, personal emails, investigation notes, or raw secrets**. Apply data minimization, retention, audit access controls, and correlation IDs.

For bulk/export operations, audit row/field counts within authorized scope rather than printing full field value lists. If audit records could disclose the existence of `e44@t2`, log access must also be tenant- and object-scoped.

## 31. Attack and defense scenarios

### A. `SELECT *` followed by full serialization

~~~ts
const employee = await repo.findById("e42");
res.json(employee);
~~~

A user with `employee.directory.read` also receives salary and personal notes. **Defense:** Projection allowlists in repositories and field-aware serializers; negative tests on response JSON, bytes, and logs.

### B. HR role used cross-tenant

~~~http
GET /tenants/t2/employees/e44?fields=salaryMinor
Cookie: session=u18@t1
~~~

An HR role in `t1` has no default authority in `t2`. **Defense:** Derive tenant context from authn/membership, resource tenant from DB, enforce PEP/PDP role/resource checks, and guard queries.

### C. Mass assignment of salary and tenant

~~~json
{"department":"Engineering","salaryMinor":1,"tenantId":"t2"}
~~~

A `department.update` endpoint can be escalated if the ORM accepts the entire body. **Defense:** Strict DTOs, explicit mapping, separate business actions, and narrow conditional column UPDATEs.

### D. Employee has object read access without salary access

A user views `e42` and adds `?includeSalary=true`. If the server only checks `employee.read`, salary leaks. **Defense:** Independent `employee.salary.read` permission, field catalogs, and response projections.

### E. Salary inference via filtering and sorting

~~~http
GET /employees?salaryMin=84000000&salaryMax=86000000
~~~

The response only contains employee IDs, yet reveals who falls in that salary band. **Defense:** Authorize column usage in predicates, filters, sorts, and aggregates—not only raw output values.

### F. Column GRANT undermined by inherited table-level SELECT

`directory_reader` lacks a direct salary grant, yet inherits `employee_profiles SELECT` from a parent role. **Defense:** Audit effective privileges on runtime roles, revoke broad grants/role inheritance, and run regression tests.

### G. View accidentally bypasses row policy

A view created by a database owner returns salaries or out-of-scope rows because caller/RLS semantics differ from assumptions. **Defense:** Review view owners, RLS behavior, `security_invoker`/`security_barrier` where applicable, query logic, and test with real runtime roles.

### H. GraphQL nested field skips PDP

Parent resolver `employee(id)` checks object permission, yet `Employee.salaryMinor` returns the raw ORM property. **Defense:** Per-field PDP checks or policy-aware projections; test aliases, fragments, and nested relations.

### I. HR cache reused for a teammate

A cache key `employee:e42` holds `u18`'s full profile; `u17` reads the cache and sees salary. **Defense:** Partition cache keys by projection, actor, tenant, and policy revision, or cache only appropriate non-sensitive data with invalidation.

### J. Export worker uses an all-privileged DB role

The worker trusts `fields=["salaryMinor"]` in the job body and exports everyone in `t1` because the request passed the gateway. **Defense:** Job provenance, dedicated export action, per-field/row authorization, restricted runtime DB role, and execution-time rechecks.

### K. Secrets in errors and logs

The API returns filtered data, yet an exception handler logs the full ORM object or serializes query parameters containing salaries or private emails. **Defense:** Safe logging, redaction at source, avoid loading unneeded data, and audit tracing/observability.

### L. Approval reused multiple times

Two requests with the same approval ID update `e42`'s salary twice, or apply `e42`'s approval to `e43`. **Defense:** Bind approvals to tenant/employee/amount, consume single-use approvals atomically in a transaction, use `expectedVersion`, and enforce idempotency.

## 32. Column-level security test matrix

| Test case | Expected result |
|---|---|
| `u17` reads `e42`'s `displayName` within team | Returns allowed fields |
| `u17` reads `e42`'s salary via REST | DENY/omit, no leak |
| `u17` reads `e42`'s personal email | DENY/omit per policy |
| `u18` HR reads `e42` salary with valid assignment | Can PERMIT |
| `u18` HR reads `e43` salary without assignment | DENY |
| `u18` has `salary.read` and calls `salary.update` | DENY |
| `u19` has approved `salary.update` on `e42` | Updates allowed columns |
| `u19` edits salary without approval | 0 rows / DENY |
| `u19` changes salary to unapproved amount | DENY |
| `u19` uses `e42` approval for `e43` | DENY |
| `u19` uses consumed/expired approval | DENY |
| `u17` reads `e44` in `t2` | Returns no object/field |
| `u17` guesses `e44` UUID | Does not bypass BOLA |
| `u17` sends `?fields=salaryMinor` | Does not return salary |
| `u17` sends `?includeSensitive=true` | Does not elevate permissions |
| `u17` PATCHes department with `salaryMinor` | Rejects / does not modify salary |
| `u17` PATCHes role/`tenantId` via profile endpoint | Rejects / does not modify |
| `u17` sends unknown JSON key in write DTO | Rejects via strict schema |
| `SELECT *` as `directory_reader` | DB blocks out-of-grant columns |
| `directory_reader` SELECTs `salaryMinor` | Permission denied unless inherited grant exists |
| `hr_salary_reader` queries `department` without privilege | DB blocks ungranted column |
| Payroll DB role attempts DELETE/TRUNCATE | Lacks permission |
| DB role has inherited table-level SELECT | Config/privilege test flags it |
| RLS tenant context unset | Fails closed |
| RLS `tenant=t1` attempts reading `e44@t2` | Returns no rows |
| Permissive RLS OR widens access | Regression test flags it |
| Salary WHERE query without SELECT privilege | Blocked by database |
| Broad app DB role on public API with salary filter | PEP blocks inference |
| Sort by salary on rows actor cannot read salary for | DENY / does not leak order |
| Count/AVG on a single-employee group | Enforces aggregate privacy policy |
| Differential queries with inference risk | Quota/cohort/threshold controls |
| GraphQL aliases querying `salaryMinor` | Protected by resolver |
| GraphQL fragments/nested relations | Do not bypass field authz |
| Raw JSONB metadata with restricted keys | Does not return forbidden keys |
| Derived `highIncomeFlag` | Requires dedicated output permission |
| Cached HR entity served to teammate | No cross-actor data leak |
| Search autocomplete over salary/private fields | No exposure |
| Employee salary changed event stream | Does not emit raw salary without authorization |
| CSV export lacking `payroll.export` permission | DENY |
| Export worker receives client-supplied `fields` | Not treated as a grant |
| Worker role holds broad DB privileges | Architectural test flags it |
| API omits salary while logs contain raw salary | Log test flags it |
| Salary UPDATE with stale `expectedVersion` | CONFLICT / 0 rows |
| Approval reused in two concurrent transactions | Cannot be consumed twice |
| Role/approval revoked after PDP PERMIT | Does not commit outside consistency policy |
| DB `affectedRows=0` despite PDP PERMIT | Audit records NOT_APPLIED |
| PDP/PIP timeout | Fails closed |
| Policy lacks rule for new column | Default DENY |
| Audit viewer lacks permission for salary logs | No sensitive values leaked |

### Illustrative unit test

~~~ts
const actor: Actor = {
  id: "u17",
  tenantId: "t1",
  active: true,
  roles: ["employee"]
};

const employee: EmployeeResource = {
  id: "e42",
  tenantId: "t1",
  department: "Engineering",
  ownerUserId: "u42",
  classification: "internal"
};

const ctx: VerifiedAccessContext = {
  isTenantMember: true,
  canViewEmployeeObject: true,
  hasApprovedHrAssignment: false,
  hasApprovedPayrollPurpose: false,
  hasActiveInvestigationCase: false,
  strongSessionAssurance: true,
  policyVersion: POLICY_VERSION
};

expect(decideReadColumn(
  actor, employee, "displayName", ctx
).effect).toBe("PERMIT");

expect(decideReadColumn(
  actor, employee, "salaryMinor", ctx
).effect).toBe("DENY");

expect(decideReadColumn(
  actor, { ...employee, tenantId: "t2" },
  "workEmail", ctx
).effect).toBe("DENY");

expect(decideReadColumn(
  { ...actor, roles: ["hr_analyst"] },
  employee, "salaryMinor",
  { ...ctx, hasApprovedHrAssignment: true,
    hasApprovedPayrollPurpose: true }
).effect).toBe("PERMIT");

expect(decideReadColumn(
  actor, employee, "investigationNote", ctx
).effect).toBe("DENY");
~~~

This is **policy-level test pseudocode**; production tests must run under real DB roles and verify REST, GraphQL, exports, workers, response bytes, logs/caches, concurrency/approvals, and role/tenant memberships. **Mocking PDP DENY alone does not prove all read/write paths are protected.**

## 33. Hands-on exercise

Apply the data from section 3:

~~~text
Employee e42: tenant t1, department Engineering,
              salary=85m, owner=u42.
Employee e43: tenant t1, department Finance,
              salary=90m, owner=u43.
Employee e44: tenant t2, salary=95m.

u17: Engineering member t1, directory reader.
u18: HR analyst t1, approved salary.read for e42,
     no assignment for e43.
u19: payroll approver t1, has unconsumed approval to change
     e42 salary to 87m.
u20: case42 investigator, only allowed to view
     investigationNote within case42.
~~~

**Questions:**

1. May `u17` read `e42`'s `displayName`?
2. May `u17` read `e42`'s `salaryMinor`?
3. Why does permission to read a row not grant permission on every column?
4. `u18` has `salary.read` for `e42`; may `u18` edit `e42`'s salary?
5. May `u18` read `e43`'s salary in the same tenant without an assignment?
6. May `u18` use `/tenants/t2/employees/e44` to read salary?
7. Database role `directory_reader` has column `SELECT(display_name)`; can it read salary through that?
8. If this role also inherits table-level SELECT from a parent role, what changes?
9. Does `REVOKE SELECT(salary_minor)` act as an explicit deny if inherited grants remain?
10. If DB role `app_runtime` can read salary to serve HR, why does the API still need a PDP?
11. Does a view containing only directory columns guarantee end-user RLS applies correctly?
12. Does `RLS tenant=t1` prove `u18` can read every `t1` employee's salary?
13. Why are `SELECT *` and full-entity logs dangerous even when the HTTP response is filtered?
14. How should `u17` sending `?fields=salaryMinor` be handled?
15. May raw `fields` from the request be concatenated into a SQL SELECT clause?
16. May a user without `salary.read` use `sortBy=salaryMinor`?
17. Why does `AVG(salaryMinor)` over a single-person group leak salary?
18. Does a JSONB column holding `salaryAdjustmentReason` require per-key authorization?
19. Can `salaryBand`/`highIncomeFlag` be public by default because raw salary is omitted?
20. What can `salaryMinor:null` mislead a client into inferring?
21. Does masking the last four digits of a bank account replace full authorization?
22. Does encryption at rest stop an authorized DB role from seeing plaintext in the app?
23. Should `u19` PATCHing department with `salaryMinor=1` be accepted by the ORM?
24. Can an approval to change `e42`'s salary to 87m be used for `e43`?
25. If `e42`'s approval is already consumed, may `u19` reuse it?
26. If `e42`'s version changed after PDP PERMIT, what should the SQL guarded update do?
27. If DB UPDATE returns 0 rows despite PDP PERMIT, what should the audit record?
28. What risk arises if an export worker uses a broad service role and trusts client `fields`?
29. If `u18`'s HR assignment is revoked while a cached ALLOW remains, how must it be handled?
30. Why must GraphQL, search, aggregates, caches, and audit logs all be checked?
31. If a new column is added without a policy yet, what is the default?
32. Why must negative integration tests run under real runtime database roles?

### Suggested answers

1. **Can PERMIT** when object/team/tenant policy is met.
2. **No**, `employee.salary.read` is a separate permission.
3. Row scope selects the resource; column scope selects readable/writable attributes.
4. **No**, `salary.read` differs from `salary.update`.
5. **No**, an HR assignment must bind to the exact employee, tenant, and purpose.
6. **No**, `u18` is only authorized in `t1`.
7. No; separate salary column privileges and matching row policies are required.
8. Table-level SELECT can open salary reads; effective grants must be inspected.
9. No; inherited grants and role memberships can still provide the privilege.
10. The database sees `app_runtime` and cannot distinguish HTTP users `u17` and `u18` on its own.
11. No; view owner/invoker and actual RLS semantics must be reviewed.
12. No; tenant-only RLS lacks object and column business policies.
13. The full entity already entered memory, logs, or caches before response filtering.
14. Reject or omit per field contract; never return salary.
15. No; identifiers must come from a fixed server allowlist/mapping.
16. No, if salary sorting exposes the ranking of unauthorized rows.
17. The average of a one-person group is that person's salary.
18. Yes; privileges on a JSONB column do not automatically differentiate keys.
19. No; derived outputs still carry sensitivity and inference risk.
20. `null` could mean missing data or lack of permission; a clear contract is needed.
21. No; masking is a policy-approved representation, not a substitute for authorization.
22. No; once the app/DB decrypts data, business permissions must still be enforced.
23. No; strict DTOs and update column allowlists must block it.
24. No; approvals must bind employee, tenant, amount, and action.
25. No; single-use approvals must be consumed atomically.
26. Do not commit stale writes; return CONFLICT/NOT_APPLIED and re-evaluate if appropriate.
27. Decision PERMIT, enforcement CONFLICT or NOT_APPLIED, `affectedRows` 0.
28. Confused deputy, mass salary exposure, and tenant/column scope bypass.
29. Invalidate or do revision-aware rechecks per revocation SLA; never serve cached final ALLOW indefinitely.
30. They are alternative channels capable of exposing the same column or derived data.
31. **DENY by default** until an explicit permission/policy exists.
32. Mocking the PDP or running as superuser does not test real DB privileges or RLS.

## 34. Column-level security implementation checklist

- [ ] Sensitive columns cataloged with appropriate classifications and purposes.
- [ ] Function, tenant, row/object, and column permissions distinguished.
- [ ] `read`, `insert`, `update`, `delete`, and `export` permissions defined separately.
- [ ] Permission catalog uses explicit business actions rather than wildcards like `employee.*`.
- [ ] Actor, tenant, resource, and context sourced from authentication and authoritative PIP/DB.
- [ ] PEP/PDP checks object, column, and context before queries or side effects.
- [ ] Deny-by-default enforced for new fields, unknown actions, and PDP/PIP failures.
- [ ] Queries SELECT explicit fields; no `SELECT *` on sensitive paths.
- [ ] Response DTOs/serializers return only authorized fields.
- [ ] ORM `select`, eager loading/nested relations, and GraphQL resolvers obey field policies.
- [ ] Strict input DTOs and allowlisted UPDATE/INSERT fields prevent mass assignment.
- [ ] Clients cannot modify `tenantId`, `ownerId`, or `role` through generic endpoints.
- [ ] Salary/payroll updates have dedicated business actions, approvals, and SoD.
- [ ] Approvals are scoped by actor/tenant/resource/amount/time and consumed atomically in transactions.
- [ ] Guarded SQL includes tenant/object/state/version/permission predicates and `RETURNING`.
- [ ] Affected row counts checked; never report APPLIED when UPDATE did not commit.
- [ ] Transactions, revisions, or locks address TOCTOU commensurate with risk.
- [ ] Database roles separated by function; no superuser in runtime.
- [ ] Column `GRANT SELECT/INSERT/UPDATE` issued for exact columns with inherited privileges reviewed.
- [ ] Table-level grants, PUBLIC, role memberships, and default privileges audited.
- [ ] Views/functions reviewed for owner/invoker/RLS semantics with no bypasses.
- [ ] RLS protects tenant/row alongside CLS without replacing object-level policy.
- [ ] DB tenant context passed from server within the exact transaction/connection.
- [ ] DB SELECT/UPDATE privileges tested using real runtime roles.
- [ ] SQL is parameterized; dynamic column identifiers come only from server allowlists.
- [ ] `WHERE`, `ORDER BY`, `GROUP BY`, filters, counts, and aggregates governed by field policies.
- [ ] Reporting/aggregation checks cohorts, thresholds, inference, and rate limits per risk.
- [ ] JSONB keys and computed/derived fields have dedicated sensitivity policies.
- [ ] Masking/redaction authorized by policy, not treated as raw read access.
- [ ] Encryption, tokenization, and secret managers not treated as replacements for CLS.
- [ ] Search indexes, Redis caches, and background event payloads do not leak forbidden fields.
- [ ] CSV/Excel/PDF exports enforce row/field scope and dedicated export permissions.
- [ ] Workers/queues/jobs verify requester, provenance, expiry, and field list at execution.
- [ ] Warehouses, BI, replicas, and backups enforce independent row/column controls.
- [ ] Decisions and enforcement outcomes audited without logging raw salaries or secrets.
- [ ] Revocations and policy changes invalidate permission caches within SLA.
- [ ] Unit tests cover PERMIT/DENY per field, tenant, role, purpose, and classification.
- [ ] Integration tests cover REST, GraphQL, workers, exports, caches, DB roles, and audits.
- [ ] Negative tests exercise mass assignment, `SELECT *`, GraphQL aliases, salary sorting, and report inference.
- [ ] "Field hidden on the frontend" never used as security evidence.

**Key takeaway:** **Column-level security is per-column/field authorization, not merely per-table or per-record.** An actor must hold **valid permissions for the object, tenant, action, and column**, enforced across the server and data layer. **Database column GRANTs, RLS, API projections, guarded writes, and field-aware serialization** complement one another; no single layer alone replaces business authorization. Derived data, search, exports, caches, and logs must all be protected, while clearly distinguishing **policy PERMIT** from **actual read/write outcomes**.
