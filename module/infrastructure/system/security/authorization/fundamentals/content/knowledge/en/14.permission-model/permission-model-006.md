# Data Field-Based Permissions: Authorization Down to Individual Data Fields

## Learning Objectives

A user allowed to view a student profile **does not necessarily** have permission to view every attribute of that profile. Similarly, permission to edit a record **is not synonymous** with modifying every field, especially `tenantId`, `ownerId`, `role`, grades, internal notes, or approval status.

**Data field-based permissions** (field-level authorization) control **who can read, write, search, or use each individual data field**, on the **exact object** and within the **exact context**. This is a finer-grained authorization layer than API-level or record-level permissions, enforcing the principle of **least privilege** in data systems holding both general and sensitive information.

This lesson belongs to the **Permission model** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, focusing on the **subject–action–resource–context** model, RBAC, ABAC, object-level and tenant permissions, server-side enforcement, auditing, and access vulnerability testing.

After this lesson, you can:

1. Distinguish **field-level authorization** from action-level, object-level, tenant-level permissions, and UI-level field controls.
2. Design separate **read and write** permissions per field; handle sensitive data, derived fields, and nested fields.
3. Enforce **safe projection/serialization** when returning responses and **input allowlists** when accepting update payloads.
4. Combine field permissions with RBAC, ABAC, ownership, course assignments, business states, and tenants.
5. Prevent **excessive data exposure, mass assignment, BOLA/IDOR, leaky filtering/querying, and flaws in GraphQL/exports**.
6. Write and test PEPs/PDPs ensuring users cannot read or alter fields outside their authority.

## 1. Problem: Allowed to Access the Record, Not Every Field

Suppose a learning platform stores an academic enrollment record:

```json
{
  "id": "enrollment-42",
  "tenantId": "tenant-A",
  "courseId": "course-7",
  "studentId": "student-17",
  "displayName": "Nguyen An",
  "email": "an@example.test",
  "grade": 8.5,
  "gradePublished": false,
  "internalReviewerNote": "Needs final exam re-check",
  "version": 3
}
```

Different people need the same record but with **different portions of the data**:

| Subject | Valid need | Not implicitly permitted |
| --- | --- | --- |
| Student owning the record | View course, their own name, their own email, and grade **after publication** | View internal notes, view unpublished grade, edit grade |
| Assigned instructor | View info needed to grade and enter grade while grading window is open | Read all personal emails, change `tenantId`, transfer ownership |
| Support staff with assigned ticket | View identifier and masked contact info if business allows | View grades/internal notes or full email by default |
| Tenant administrator | Manage tenant memberships and settings | Not automatically allowed to view grading notes or edit every student's grade |
| Analytics service | Read fields required for tenant report calculations | Access all columns containing unnecessary personal data |

If the backend only checks `enrollment:read` and returns the raw JSON record, the student can see `internalReviewerNote` or an unpublished grade. Object-level authorization **may be right**, while **field-level authorization is still wrong**.

Conversely, if the backend checks `enrollment:update` and uses the client body directly as update columns, the user could submit `grade`, `gradePublished`, or `tenantId` even when only allowed to change one personal detail.

**Conclusion:** you must verify both **which record may be accessed** and **which fields may be operated on** within that record.

## 2. Distinguishing Action, Object, Tenant, Row, and Field

Multi-layered authorization can be visualized as:

```mermaid
flowchart TD
    A[Request from subject] --> B[Action: read, update, export, grade]
    B --> C[Resource: specific record or collection]
    C --> D[Tenant/row scope: which records are accessible]
    D --> E[Field scope: which fields can be read or written]
    E --> F[Context: state, owner, purpose, deadline]
    F --> G[PEP enforces exact scope]
```

| Control boundary | Question | Example |
| --- | --- | --- |
| **Action-level** | Allowed to request this operation type? | `enrollment:read` vs. `enrollment:grade` |
| **Object-level** | Allowed on this specific record? | Only student `student-17` views their own record |
| **Tenant-level** | In which organization may subject exercise rights? | Tenant A instructor cannot read Tenant B grades |
| **Row-level** | Which rows in a list are permitted? | Only submissions for assigned courses |
| **Field-level** | Which attributes can be read/written/used? | Allowed to read `displayName`, not `internalReviewerNote` |
| **Context/ABAC** | Which business conditions must hold? | Read `grade` only after `gradePublished=true` |

These boundaries **are not mutually exclusive**. A request must pass all relevant checks to succeed. Without access to the record, do not permit reading a field just because that field seems non-sensitive. When the record is permitted but a field is not, do not return that field.

### Are Field Permissions the Same as Database Read/Write Privileges?

Not entirely. A database can grant `SELECT` on a column to a service account, yet application permissions must decide **which end user**, for **which resource and context**, may view that column. A shared backend database account typically holds broader infrastructure privileges than end users.

Column grants, security views, row-level security, or query projections can be used as defense-in-depth layers; they **do not replace** application-layer business policies.

## 3. Designing Field-Based Permissions: Separating Read, Write, and Publish

A single data field may require different actions:

| Field | Read | Write/edit | Characteristics |
| --- | --- | --- | --- |
| `displayName` | Owning student; assigned instructor | Separate profile update workflow | Typically less sensitive than grades and notes |
| `email` | Student views their own email | Only via verified email-change workflow | Contact PII; not exposed everywhere by default |
| `grade` | Assigned instructor; student **after publication** | Only assigned instructor during grading window | Read and write have different conditions |
| `gradePublished` | May determine response visibility state | Only granted `grade:publish` action | Controls when information becomes visible |
| `internalReviewerNote` | Assigned grader if business permits | Separate action if needed | Never returned to students |
| `tenantId` | May be used internally for scoping | Not editable via regular update endpoints | Defines organizational boundary |
| `studentId` | May serve as identifier in suitable responses | Never allow clients to alter ownership | Tied to object-level authorization |
| `role` or `isAdmin` on account record | Only appropriate personnel/tools | Only specialized permission-admin actions | Never edited like an ordinary profile field |

Clearly distinguish:

- **Read field:** allowed to observe the value.
- **Write field:** allowed to change the value; may carry state and workflow conditions.
- **Reveal/publish field:** making existing information visible to another group; this is usually a **separate action**.
- **Search/filter/order by field:** using field values in filters, sorting, or aggregations; can leak data even without returning the raw value.
- **Export field:** writing data to files, download APIs, or integrations; does not necessarily match UI view permissions.

Name permissions by business intent, rather than creating a `canReadAllColumns` role or a generic `update` action for every attribute.

## 4. Two Ways to Model Field-Level Permissions

### 4.1. Permissions by Action and Field Path

An application-specific syntax can be used:

```text
enrollment:read_field:displayName
enrollment:read_field:email
enrollment:read_field:grade
enrollment:update_field:grade
enrollment:read_field:internalReviewerNote
enrollment:publish_grade
```

Each permission can include ABAC conditions, such as `grade` only being readable when `gradePublished=true` for students. This syntax is an **example**, not a mandatory standard. An application may substitute a policy structure declaring field lists, resource kinds, and operations.

Advantage: explicit per-field permissions, easy to audit. Disadvantage: for data models with hundreds of fields, permissions can explode; fields need grouping by business purpose or classification.

### 4.2. Decisions Returning Permitted Field Sets

A PDP may return a policy response like:

```json
{
  "effect": "Permit",
  "resourceScope": {
    "tenantId": "tenant-A",
    "courseIds": ["course-7"]
  },
  "allowedReadFields": ["id", "displayName", "grade"],
  "allowedWriteFields": [],
  "obligations": ["audit_sensitive_read"]
}
```

This is an **illustrative contract**. The PEP must verify that the decision matches the subject/action/resource, then **apply projection** strictly to the allowed read fields. If the PEP does not know how to fulfill a mandatory obligation, such as auditing sensitive reads, it must not return the whole object while ignoring the condition.

Important: a `Permit` for an object does not mean all fields receive `Permit`. Define behavior for fields absent from policy, and deny fields outside the allowlist by default.

### Grouping Fields by Classification

For large schemas, groups can be defined:

| Group | Example fields | Read policy |
| --- | --- | --- |
| `public_profile` | `displayName`, `publicAvatar` | Per public/shared visibility rules |
| `account_contact` | `email`, `phone` | Owner or authorized support functions |
| `academic_result` | `grade`, `feedback` | Learner after publication, teachers in the class |
| `internal_review` | `internalReviewerNote` | Assigned committee/graders |
| `security_metadata` | `tenantId`, `roleAssignments`, `secretRef` | Only system/properly scoped admin via dedicated actions |

Grouping aids governance, yet must not become a blanket license to return an entire group if a new unreviewed field is added. Whenever schemas evolve, update and test classification policies.

## 5. RBAC, ABAC, and Object Relationships in Field Permissions

RBAC supplies baseline permission groups, yet many fields depend on **who owns the record**, **which tenant/course it belongs to**, and **data state**.

Example:

```text
Permit enrollment:read_field:grade when:
  actor belongs to same tenant as enrollment
  AND (
    actor is student owning enrollment
      AND enrollment.gradePublished == true
    OR actor is teacher currently assigned to course
  )
```

A policy for writing grades:

```text
Permit enrollment:update_field:grade when:
  actor has teacher role in enrollment's tenant
  AND actor is assigned to grade enrollment's course
  AND gradingWindowOpen == true
  AND enrollment.status permits grading
  AND grade value is valid per course rules
```

| Component | Trusted data | Meaning |
| --- | --- | --- |
| **Subject** | `userId`, tenant membership, teacher/student role | Identifies requester |
| **Action** | `enrollment:read_field:grade` or `enrollment:update_field:grade` | Precisely separates read and write |
| **Resource** | Enrollment with `tenantId`, `courseId`, `studentId`, `gradePublished` | Object-level permissions and state |
| **Context** | Course assignment, grading window, MFA if needed | Relationship and timing constraints |

**Never trust self-declared client attributes** like `isOwner=true`, `role=teacher`, `gradePublished=true`, or `tenantId` in the body. Obtain them from verified sessions/memberships, the database, and trusted context sources.

### Tenant Admins Are Not Automatically Allowed to Read Every Field

Tenant administrators manage memberships and organization settings, yet that **does not implicitly grant permission to view grades, evaluation notes, emails, or sensitive data of all learners**. Even senior roles in an RBAC hierarchy still require appropriate actions and field scopes.

For highly sensitive data, read access may require purpose, case ID, recent MFA, or approval; these conditions must be defined and verified on the server, never relying on a user-submitted flag.

## 6. Reading Fields Safely: Projection Instead of Returning Raw Models

A common mistake is performing an object-level check and then returning the whole entity:

```ts
// Dangerous: permission to read an enrollment does not mean
// permission to read every field in the object.
if (await canReadEnrollment(actor, enrollment)) {
  return res.json(enrollment);
}
```

If the model later gains `internalReviewerNote` or `emailVerificationToken`, this endpoint can accidentally expose the new column without touching controller code.

**The safe approach** is constructing a response DTO/serializer from explicitly permitted fields:

```ts
type EnrollmentPublicView = {
  id: string;
  displayName: string;
  grade?: number | null;
};

function serializePublicView(enrollment: Enrollment): EnrollmentPublicView {
  return {
    id: enrollment.id,
    displayName: enrollment.displayName,
  };
}
```

This snippet illustrates the allowlist mindset. In practice, the serializer must pick fields based on **PDP + resource/context**, rather than hardcoding one static view for every role.

### Omit Field, Return Null, or Return Masked Value?

Several valid behaviors exist, provided the API contract is clearly defined.

| Handling option | Advantage | Security and application considerations |
| --- | --- | --- |
| **Omit field from response** | Clear that field is excluded from granted data | Clients must understand the difference between omitted and nonexistent fields |
| **Return `null`** | Fixed schema, suits certain clients | Must distinguish true `null` from "unauthorized" if needed; may leak state |
| **Return masked value** | Supports workflows like support verification | Masking does not guarantee anonymity; revealed portion can still be sensitive |
| **Error on forbidden field** | Fits queries requesting explicit fields | May fail the entire request; handle consistently and avoid error leaks |

For example, `email` masked as `a***@example.test` still reveals partial identity/contact data. Providing masked output must require a **dedicated permission or policy allowing masked view**, never treating masked data as automatically public.

Do not confuse `grade: null` (not graded yet) with `grade` hidden because it is unpublished. If distinction is needed, expose a display-state field governed by its own policy, such as `gradeAvailable: false`, after evaluating whether revealing that state is appropriate.

## 7. TypeScript Example: Returning Exact Fields per Current Permissions

Assume the system has an illustrative policy:

- `student` can read **their own** enrollment record and email; can read grade only after `gradePublished=true`.
- `teacher` assigned to the course can read student name, grade (even unpublished), and internal note; **does not implicitly** read email.
- Users outside the tenant or without permissions on the enrollment cannot read the object.
- `tenant_admin` adds no academic data read rights in this example.

### 7.1. Data Types and Field-Level Policy

```ts
type Role = "student" | "teacher" | "tenant_admin";

type Principal = {
  userId: string;
  tenantId: string;              // Verified membership.
  roles: ReadonlySet<Role>;      // Roles in exact tenant, not account-wide.
  assignedCourseIds: ReadonlySet<string>;
};

type Enrollment = {
  id: string;
  tenantId: string;
  courseId: string;
  studentId: string;
  displayName: string;
  email: string;
  grade: number | null;
  gradePublished: boolean;
  internalReviewerNote: string | null;
  version: number;
};

type ReadableField =
  | "id"
  | "displayName"
  | "email"
  | "grade"
  | "internalReviewerNote";

function canReadEnrollment(
  actor: Principal,
  record: Enrollment,
): boolean {
  if (actor.tenantId !== record.tenantId) return false;

  const isSelf =
    actor.roles.has("student") &&
    actor.userId === record.studentId;

  const isAssignedTeacher =
    actor.roles.has("teacher") &&
    actor.assignedCourseIds.has(record.courseId);

  return isSelf || isAssignedTeacher;
}

function canReadField(
  actor: Principal,
  record: Enrollment,
  field: ReadableField,
): boolean {
  if (!canReadEnrollment(actor, record)) return false;

  const isSelf =
    actor.roles.has("student") &&
    actor.userId === record.studentId;

  const isAssignedTeacher =
    actor.roles.has("teacher") &&
    actor.assignedCourseIds.has(record.courseId);

  switch (field) {
    case "id":
    case "displayName":
      return true;

    case "email":
      return isSelf;

    case "grade":
      return isAssignedTeacher ||
        (isSelf && record.gradePublished);

    case "internalReviewerNote":
      return isAssignedTeacher;

    default:
      return false;
  }
}
```

`canReadEnrollment` performs **object-level authorization**. `canReadField` narrows access further per field. For instance, a teacher in tenant A not assigned to `course-7` has no access to that enrollment. Students read grades only once published.

The functions above are an **illustrative PDP**; in production, load role/assignment data from trusted sources, verify session validity and assignment expiration. A student lacking the `student` role in the tenant despite matching `studentId` should be handled per business policy rather than assuming access.

### 7.2. Serializer That Prevents Leaking New Fields

```ts
type EnrollmentResponse = {
  id: string;
  displayName: string;
  email?: string;
  grade?: number | null;
  internalReviewerNote?: string | null;
};

function serializeEnrollment(
  actor: Principal,
  record: Enrollment,
): EnrollmentResponse {
  if (!canReadEnrollment(actor, record)) {
    throw new Error("ENROLLMENT_ACCESS_DENIED");
  }

  const output: EnrollmentResponse = {
    id: record.id,
    displayName: record.displayName,
  };

  // Caller must still check object permission first; serializer
  // rechecks and enforces permissions per field.
  if (canReadField(actor, record, "email")) {
    output.email = record.email;
  }

  if (canReadField(actor, record, "grade")) {
    output.grade = record.grade;
  }

  if (canReadField(actor, record, "internalReviewerNote")) {
    output.internalReviewerNote = record.internalReviewerNote;
  }

  return output;
}
```

The function deliberately **avoids** `{...record}`, `Object.assign(output, record)`, or returning raw ORM entities. Adding a new database column **does not automatically cause the API to expose that column**.

### 7.3. PEP at the Read Endpoint

```ts
// Repository, req/res, and audit interfaces are illustrative stubs.
async function getEnrollment(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor: Principal = req.authenticatedPrincipal;
  const record = await enrollments.findByIdAndTenant(
    req.params.enrollmentId,
    req.trustedTenantContext.tenantId,
  );
  if (!record) return res.sendStatus(404);

  if (!canReadEnrollment(actor, record)) {
    await auditDeniedRead(actor, record.id);
    return res.sendStatus(403);
  }

  // PEP: data passes through per-field controlled serializer.
  const response = serializeEnrollment(actor, record);
  await auditAllowedRead(actor, record.id);
  return res.json(response);
}
```

For cross-tenant resources, returning `404` at load time helps avoid confirming existence depending on design. The PEP must still apply field permissions; matching the tenant alone is never grounds to return everything.

**Implementation note:** `serializeEnrollment` assumes decision attributes were loaded completely, freshly, and from trusted sources. If `gradePublished` is missing or assignment data fails to load, **never default to allowing `grade` reads**. For sensitive fields, define caching/revocation rules and recheck when returning data if permission state can change.

## 8. Writing Fields Safely: Input Allowlists and Preventing Mass Assignment

For update requests, the risk differs from reads. Someone allowed to edit `displayName` might try sending:

```http
PATCH /api/enrollments/enrollment-42
Content-Type: application/json

{
  "displayName": "New Name",
  "grade": 10,
  "gradePublished": true,
  "tenantId": "tenant-B",
  "studentId": "attacker",
  "internalReviewerNote": "Approved"
}
```

If the backend updates directly from the body:

```ts
// Wrong: mass assignment / overposting.
await enrollmentRepository.updateById(req.params.id, req.body);
```

then permission to edit one field becomes permission to change grades, publish grades, switch tenants, or hijack ownership.

### Mandatory Rules

1. **Never use ORM entities as request schemas:** use explicit DTOs/validation.
2. **Intentionally reject or ignore unpermitted fields**, never silently persisting them.
3. **Separate sensitive actions:** `enrollment:update_profile`, `enrollment:grade`, `grade:publish`, and `membership:assign_role` should not share one "update any field" permission.
4. **Validate writable fields on the server**, combining role, owner, resource state, tenant, and context.
5. **Prevent clients from modifying immutable fields** like `tenantId`, `studentId`, or security fields via regular endpoints.
6. **Hold conditions at commit time:** recheck current role/resource/state inside the write transaction to prevent TOCTOU.

Choosing to **reject unknown fields** is usually clearer and easier to test than silently ignoring them, especially for sensitive operations. If legacy API compatibility requires ignoring them, logs/tests must verify those fields are never persisted and clients are not misled into thinking they changed.

### Avoid Splitting Every Field Into a "Permission String" While Forgetting Business Logic

`enrollment:update_field:grade` still requires valid grade bounds, course assignment, grading deadlines, submission status, and grade publication rules. Field permissions determine **whether a field can be modified**; business validation determines **whether the modified value is valid**.

## 9. TypeScript Example: Grading Endpoint Accepting Only the Exact Field

Suppose an instructor assigned to a course has permission to enter grades while the grading window is open. Grades range from 0 to 10, and this endpoint grants no right to publish grades or edit internal notes.

### 9.1. Identifying Action and Validation

```ts
type GradePatch = { grade: number };

function parseGradePatch(body: unknown): GradePatch | null {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    return null;
  }

  const entries = Object.entries(body);
  // Allow only the single grade field; reject unknown/privileged fields.
  if (entries.length !== 1 || entries[0][0] !== "grade") {
    return null;
  }

  const grade = entries[0][1];
  if (
    typeof grade !== "number" ||
    !Number.isFinite(grade) ||
    grade < 0 ||
    grade > 10
  ) {
    return null;
  }
  return { grade };
}

type GradeContext = {
  gradingWindowOpen: boolean; // Verified by backend, never from body.
};

function canWriteGrade(
  actor: Principal,
  record: Enrollment,
  ctx: GradeContext,
): boolean {
  return (
    actor.tenantId === record.tenantId &&
    actor.roles.has("teacher") &&
    actor.assignedCourseIds.has(record.courseId) &&
    ctx.gradingWindowOpen
  );
}
```

Here the business `action` is `enrollment:grade` and **writable fields** consist solely of `grade`. Parsing must reject `gradePublished`, `tenantId`, `studentId`, `internalReviewerNote`, and any undeclared fields.

If the system uses letter grades or another scale, validation must reflect the real policy; `0..10` is only an example.

### 9.2. PEP and Guarded Write Operation

```ts
async function gradeEnrollment(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor: Principal = req.authenticatedPrincipal;
  const tenantId = req.trustedTenantContext.tenantId;

  const patch = parseGradePatch(req.body);
  if (!patch) return res.sendStatus(400);

  const record = await enrollments.findByIdAndTenant(
    req.params.enrollmentId,
    tenantId,
  );
  if (!record) return res.sendStatus(404);

  const context = await gradingPolicyContext.loadTrusted(
    record.courseId,
    tenantId,
  );

  // Fail closed if context cannot be verified.
  if (!context) return res.sendStatus(503);

  if (!canWriteGrade(actor, record, context)) {
    await auditGradeDecision(actor, record.id, "Deny");
    return res.sendStatus(403);
  }

  // The function below MUST recheck inside the transaction:
  // actor is still teacher in right tenant, still assigned,
  // grading window still open, and version unchanged.
  const outcome = await enrollments.gradeWithGuards({
    actorId: actor.userId,
    tenantId,
    courseId: record.courseId,
    enrollmentId: record.id,
    expectedVersion: record.version,
    grade: patch.grade,
    requiredAction: "enrollment:grade",
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome !== "updated") return res.sendStatus(503);

  await auditGradeDecision(actor, record.id, "Applied");
  return res.sendStatus(204);
}
```

**Critical contract:** the name `gradeWithGuards` guarantees nothing unless it actually rechecks conditions at commit time. If the teacher role is revoked or the grading window closes after `canWriteGrade` but before the update commits, the write must respect the effective cutoff and consistency mechanism.

If recording a grade emits an event, ensure it is **emitted only after the transaction succeeds** or use a transactional outbox so "graded" is never announced when the update was rejected. Audits should distinguish an earlier `Permit` from the final `Applied`/`Conflict` outcome.

### Why Not Check Only Field Names?

Even if the body contains only `{"grade": 10}`, the user might lack permission to grade a different course. Hence field checks **do not replace** object/tenant authorization. Conversely, valid `enrollment:grade` permission does not authorize modifying `gradePublished` or email; both layers must apply together.

## 10. SQL, Views, ORMs, and Field Projection

Do not rely entirely on "fetch all columns and remember to filter later." In many systems, data should be restricted **directly in the query**.

Example student-level query once basic view rights are verified:

```sql
SELECT id, display_name
FROM enrollments
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND student_id = :authenticated_user_id;
```

Example query fetching grades after publication:

```sql
SELECT id, display_name, grade
FROM enrollments
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND student_id = :authenticated_user_id
  AND grade_published = TRUE;
```

These two queries represent **two distinct read paths**; the second query returning 0 rows does not mean the record does not exist. The server should design responses to avoid leaking data and maintain a consistent API contract.

### Data-Layer Defense Measures

- **Column projection:** select only columns needed and permitted for the use case, reducing accidental log/cache exposure.
- **Security views:** expose pre-approved columns for specific workloads.
- **Column-level grants:** restrict database user privileges where supported by the architecture.
- **Row-Level Security (RLS):** block access to rows outside tenant/owner via database policies.
- **ORM select/projection:** configure explicit query projections rather than loading full entities and serializing by default.
- **Separate sensitive tables:** store secrets, private notes, or highly sensitive records in separate tables/services with stricter access controls.

**RLS generally protects rows, not which fields may be returned.** Combine it with column/serializer controls. Likewise, column grants on a service account do not replace end-user authorization when the backend serves multiple users through one DB identity.

### Write Queries Touch Only Permitted Fields

Illustrative example:

```sql
UPDATE enrollments
SET grade = :new_grade,
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :trusted_tenant_id
  AND course_id = :authorized_course_id
  AND version = :expected_version;
```

This SQL touches only the `grade` column, so it cannot accidentally write `grade_published` or `tenant_id` from a payload. However, **it does not fully verify the teacher role, assignment, and grading window**. Those conditions must be verified inside a transaction or consistent enforcement mechanism. Never treat having `WHERE tenant_id` as completing all authorization checks.

## 11. Field Permissions for GraphQL, Nested JSON, and Flexible APIs

### 11.1. GraphQL: Client Selecting a Field Does Not Mean Permission to Read It

A GraphQL query may request:

```graphql
query EnrollmentDetail($id: ID!) {
  enrollment(id: $id) {
    id
    displayName
    email
    grade
    internalReviewerNote
  }
}
```

The frontend showing only `id` and `displayName` does not stop a user from sending a query requesting sensitive fields. Resolvers or services must verify **permissions on every sensitive field** as well as object/tenant.

Designs can use resolver-level guards, properly implemented schema directives, authorization inside domain services, or policy-driven projection. Never assume that a field's presence in the schema means every client may query it.

A GraphQL system must clearly define behavior for **forbidden fields**: return an error, return `null` per schema, or omit per contract. Check nested resolvers, DataLoaders, caching, and introspection/schema exposure per security requirements. Introspection reveals schema structure; **it does not grant permission to read field values**.

### 11.2. Nested JSON and Arrays

Example nested profile structure:

```json
{
  "profile": {
    "name": "Nguyen An",
    "contact": {
      "email": "an@example.test",
      "phone": "000-000"
    }
  },
  "grades": [
    {"courseId": "course-7", "score": 8.5}
  ]
}
```

`profile:read` or `profile:update` can be overly broad if it fails to distinguish `profile.contact.email`, `profile.contact.phone`, and `grades[*].score`. Field paths should have consistent semantics, avoiding wildcards like `profile.*` that accidentally sweep in new fields like `profile.security.recoveryCodes`.

For arrays, reading `grades[*].score` must also check **each element by course/tenant**. A field permission is invalid if the second array item belongs to another resource the user cannot read.

### 11.3. Complex PATCH and JSON Patch

With JSON Patch, clients can submit:

```json
[
  {"op": "replace", "path": "/displayName", "value": "New Name"},
  {"op": "replace", "path": "/gradePublished", "value": true}
]
```

The PEP must validate **every operation and every path**, including move/copy/remove if supported by the API, not merely check that the request uses PATCH. Paths containing escape characters, aliases, array indices, and nested keys must be canonicalized before matching against the allowlist. If any operation is invalid, do not apply the remaining operations out of contract.

## 12. Derived Data, Search, Filtering, and Indirect Leakage Channels

A field omitted from the response can still be inferred through **filtering, sorting, pagination, statistics, error messages, or caching**.

### 12.1. Filtering/Sorting on Forbidden Fields

Suppose students cannot see grades before publication. The API omits `grade`, yet permits:

```http
GET /api/enrollments?gradeMin=9
```

If the result includes the user's own record, they can infer their grade is >= 9. Similarly, sorting by grade or searching "notes containing keyword X" leaks information even without returning the field value.

**Permission to use fields in predicates** must also be evaluated. Prohibit filtering/sorting on sensitive fields, allow only suitable threshold statistics, or provide sufficiently aggregated outputs per data policy.

### 12.2. Counts, Aggregates, and Dashboards

Fields like `COUNT(*)`, `AVG(grade)`, departmental groupings, or statistics can leak data if groups are too small or multiple queries can be combined to deduce individual values. **Permission to view a dashboard does not grant permission to read individual records**.

Separate actions like `grade:read_individual`, `grade:read_aggregate`, and `grade:export_all`. Constrain rows, groupings, filters, and detail granularity to business needs.

### 12.3. Derived Fields Also Require Authorization

An attribute such as `isAtRisk` or `ranking` might be computed from unpublished grades. Even without returning `grade`, returning `isAtRisk=true` leaks sensitive information. Classify and authorize based on the **informational meaning** of derived fields, not solely raw columns.

### 12.4. Errors, Audits, and Telemetry

Omitting `internalReviewerNote` from JSON while logging the full record into application logs, traces, event buses, or error messages can expose that data to different viewers. Field-level filtering is needed on **all outbound data paths**, not only HTTP responses.

## 13. Masking, Redaction, and Encryption Do Not Replace Authorization

Three techniques often accompany field permissions:

| Measure | Purpose | What it **does not** solve on its own |
| --- | --- | --- |
| **Masking** | Partially hides values like email/phone | Remainder may still be sensitive; does not decide who may view |
| **Redaction** | Strips/hides forbidden info from output | Does not protect if another output still exposes the value |
| **Encryption** | Protects data at rest or in transit if used properly | Anyone with a decryption path still needs field/resource authorization |

A support agent may be allowed to view a masked email to verify a call while barred from reading the full email. This requires two auditable permissions/output paths rather than assuming "once masked, anyone can see it."

Encrypted values may appear in a database, yet returning ciphertext via API is not automatically safe. Metadata, ciphertext comparison capabilities, keys, and decryption paths still require dedicated policies.

If an application supports field decryption for a special role, treat **decrypting/viewing plaintext** as a strongly gated action (purpose, MFA, audit) rather than letting anyone with `record:read` decrypt by default.

## 14. Field Permissions in Reports, Exports, Batches, and Background Tasks

A `report:export` endpoint may accept a list of columns to export:

```json
{
  "tenantId": "tenant-A",
  "courseIds": ["course-7"],
  "columns": ["displayName", "email", "grade"]
}
```

Never treat the client-supplied `columns` list as proof of export permission. The server must:

1. Verify subject and tenant.
2. Identify the `report:export` action, dataset/collection, and row scope.
3. Match every requested column against the subject's **allowed export fields** in context.
4. Enforce data-source restrictions, publication state, course assignments, and privacy rules.
5. Reject or restrict columns per the API contract, never silently exporting sensitive fields.
6. Bind the job to the actor, tenant, scope, approved field list, policy/approval, and appropriate expiration.
7. Execute the worker within exact scope, verify current delegation or bounded capability, and protect the generated file with a separate `report:download` action.

Permission to read a field in the UI **does not necessarily** allow bulk-exporting that field. Exports amplify extraction volume and off-platform sharing, so policies may require extra conditions.

### Workers with Broad Service Accounts

Service accounts sometimes hold broad DB read privileges for operations, yet must never use them to bypass end-user permissions. Receiving `isAuthorized=true` in a worker payload is insufficient; verify delegation scope and block unauthorized columns/resources to prevent **confused deputy** vulnerabilities.

### Protecting Output Files

Even when a file is generated properly, the download endpoint must check downloader, tenant, owner/capability, and permission validity. Files must not reside at guessable URLs or public storage accidentally accessible to others. If signed URLs are used, manage TTL, scope, revocation, and caching according to data sensitivity.

## 15. Common Security Mistakes

### 15.1. Excessive Data Exposure

A controller returns the entire object after checking the viewer role. The response contains `internalReviewerNote`, `email`, or newly added DB columns. **Remediation:** permission-aware allowlist serializer/projection and tests asserting forbidden fields never appear.

### 15.2. Mass Assignment / Overposting

`PATCH /profile` accepts the whole body; a user adds `isAdmin=true` or `tenantId=B`. **Remediation:** runtime schemas allowing only permitted fields, dedicated admin actions, and write-time guards.

### 15.3. Field Permissions Checked While Ignoring Tenant/Object

A user can read `grade` for a student in an assigned course, yet the API lets them swap in an enrollment ID from tenant B. **Remediation:** field checks must accompany object-level and tenant checks; otherwise this is BOLA/IDOR.

### 15.4. Confusing Read and Write Permissions

Someone allowed to read `grade` can also edit `grade` because middleware only checked `canAccessGrade`. **Remediation:** distinguish read, write, publish, and export actions.

### 15.5. Client/UI Permissions Replacing Server Checks

The frontend hides the email column or disables the grade input, yet REST/GraphQL still returns and updates the field on crafted requests. **Remediation:** server-side PEP in controllers, resolvers, serializers, and repositories.

### 15.6. Overlooked Nested Fields

Top-level DTOs are filtered, yet nested objects like `user.profile.contacts` or `course.students[*].email` are returned raw. **Remediation:** apply policies/serializers to nested schemas and per-element resources.

### 15.7. Misguided Masking

Support agents see masked emails, yet the response simultaneously includes `emailHash` or lookup links allowing email reconstruction. **Remediation:** review all related fields and indirect disclosure paths; never treat masking as making data public.

### 15.8. Policy Cache Missing Field/Action/Context

A `Permit` for `enrollment:read_field:displayName` is reused for `grade`; or Tenant A's policy is applied to Tenant B. **Remediation:** cache keys and invalidation must include subject/action/field/resource/tenant/conditions/policy version.

### 15.9. New Schema Fields Leaking Data

Adding a `medicalAccommodationNote` column (highly sensitive data) to an entity causes auto-serializers to expose every property. **Remediation:** policy review on field additions, deny-by-default for new fields, and snapshot/contract tests on endpoints.

### 15.10. Pre-Check Without Write-Time Guards

A teacher had grading permission when the PDP returned Permit, then had their assignment revoked before the write transaction. **Remediation:** revalidate or hold consistent guards at commit time, handle TOCTOU, and do not rely on stale role caches past revocation commitments.

## 16. Auditing and Verifying Effective Field-Level Permissions

Audits should answer **who requested to read or modify which fields**, on which object/tenant, under which policy, and whether the operation actually occurred.

Example grade update record:

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "teacher-9",
  "tenantId": "tenant-A",
  "resourceType": "enrollment",
  "resourceId": "enrollment-42",
  "action": "enrollment:grade",
  "affectedFields": ["grade"],
  "authorizationDecision": "Permit",
  "executionOutcome": "Applied",
  "policyVersion": "field-policy-v6",
  "traceId": "req-abc123"
}
```

This is illustrative data. **Never log raw grade values, emails, or private notes** unless strictly necessary and appropriately protected. For sensitive operations, value changes may be stored in a dedicated, access-controlled audit vault with retention rules rather than dumping full payloads into general application logs.

Distinguish:

- **Authorization decision:** `Permit`, `Deny`, or indeterminate.
- **Effective field scope:** which fields were permitted for operation.
- **Execution outcome:** `Applied`, `Conflict`, `Rejected`, or failed.
- **Policy/source:** policy version, membership, role, and relevant context.

A `Permit` decision does not mean the transaction committed; if the version changed, the audit must reflect conflict rather than falsely reporting success.

## 17. Matrix Testing for Field-Level Permissions

Assume the policy from sections 7–9, instructor assigned to `course-7` in tenant A, and student An owning `enrollment-42`. Grades are unpublished.

| Subject | Action/field | Resource/context | Expected |
| --- | --- | --- | --- |
| An, student tenant A | Read `displayName` | An's enrollment | `Permit` |
| An, student tenant A | Read `email` | An's enrollment | `Permit` |
| An, student tenant A | Read `grade` | `gradePublished=false` | `Deny` or field hidden |
| An, student tenant A | Read `grade` | `gradePublished=true` | `Permit` |
| An, student tenant A | Read `internalReviewerNote` | An's enrollment | `Deny` |
| Assigned teacher | Read `grade` | Enrollment in assigned course | `Permit` |
| Assigned teacher | Read `email` | Same enrollment | `Deny` per sample policy |
| Unassigned teacher | Read `grade` | Same tenant, different course | `Deny` |
| Assigned teacher | Write `grade` | Grading window open | `Permit` if payload valid |
| Assigned teacher | Write `gradePublished` | `enrollment:grade` endpoint | `Deny`/schema reject |
| Assigned teacher | Write `tenantId` | Same endpoint | `Deny`/schema reject |
| Tenant A teacher | Read/write `grade` | Tenant B enrollment | `Deny` |
| Tenant A admin | Read `internalReviewerNote` | No dedicated permission | `Deny` |
| Anonymous | Read any private enrollment | Any | Access denied |
| Teacher role recently revoked | Write `grade` | Stale token/decision cache | Denied per revocation timing |

### 17.1. Unit Tests for PDP/Serializer and Schema

```ts
expect(canReadField(student, unpublishedOwnRecord, "grade"))
  .toBe(false);

expect(canReadField(student, publishedOwnRecord, "grade"))
  .toBe(true);

expect(canReadField(assignedTeacher, record, "internalReviewerNote"))
  .toBe(true);

expect(canReadField(assignedTeacher, record, "email"))
  .toBe(false);

expect(parseGradePatch({ grade: 8.5 })).toEqual({ grade: 8.5 });
expect(parseGradePatch({ grade: 8.5, gradePublished: true }))
  .toBeNull();

expect(parseGradePatch({ grade: 999 })).toBeNull();
```

`student`, `assignedTeacher`, and `record` are test fixtures; additionally test tenant membership, assignments, and data states. Test `undefined`/`null`, new fields, nested fields, and unusual JSON types.

### 17.2. Integration Tests for the PEP

```text
Given: An is a student in tenant A, grade is unpublished
When:  An GETs /enrollments/enrollment-42
Then:  response contains permitted id/displayName/email
And:   no grade or internalReviewerNote
And:   no leak via nested objects, logs, or another user's cache

Given: Teacher of course-7 in A, grading window open
When:  Teacher PATCHes /enrollments/enrollment-42/grade with {"grade":8.5}
Then:  only grade changes in database
And:   tenantId, studentId, gradePublished, internalReviewerNote remain unchanged

Given: Teacher also sends gradePublished=true in grade payload
When:  Grading endpoint is called
Then:  request is rejected or field is handled per contract without saving
And:   gradePublished remains unchanged

Given: Teacher of tenant A guesses an enrollment ID belonging to tenant B
When:  Teacher calls read or grade API
Then:  API denies/hides object
And:   neither returns fields nor modifies tenant B record

Given: Teacher's assignment is revoked right before write transaction
When:  Previously Permitted request attempts to commit grade
Then:  guard prevents unauthorized write
And:   no GradeUpdated event is emitted

Given: GraphQL query selects internalReviewerNote even though UI hides it
When:  Student sends query
Then:  resolver does not disclose the sensitive field
```

### 17.3. Testing Indirect Leakage Paths

Beyond standard unit and API tests, verify:

1. **Filter/sort:** users barred from reading grades cannot infer unpublished grades via `gradeMin` or sorting by grade.
2. **Aggregates:** small-group reports, counts, dashboards, and exports do not expose unauthorized individual values.
3. **Cache:** a teacher's response is never reused for a student; cache keys consider subject, role/tenant, policy, and field scope.
4. **Batch:** every element and field in a bulk request is evaluated accurately, not just the first item.
5. **Schema evolution:** adding a new sensitive field to an entity does not automatically expose it in REST/GraphQL/CSV.
6. **Background jobs:** workers enforce the exact approved tenant/field list, even when the service account has broad DB privileges.
7. **Errors/logs/events:** no private fields in stack traces, telemetry, webhooks, or misdirected messages.
8. **Revocation:** revoked roles/assignments are respected at serialization and write transactions.
9. **PDP/PIP failures:** missing policies or essential attributes never default to returning all fields or allowing writes.
10. **Field aliases/nesting:** JSON Patch paths, GraphQL aliases, and nested keys cannot bypass the allowlist.

**Success criteria:** tests must assert more than HTTP status; check **the exact fields appearing in responses**, **the exact columns actually modified**, exported file contents, and all side effects.

## 18. Practical Exercise

A learning platform has these fields:

```text
Enrollment:
  id, tenantId, courseId, studentId,
  displayName, email,
  grade, gradePublished,
  internalReviewerNote, version
```

Roles:

- `student`: view their own basic info, their own email, and grades after publication.
- `teacher`: assigned to courses, grades when the grading window is open, views information necessary for evaluation.
- `support_agent`: views only masked contact info for assigned support cases.
- `tenant_admin`: manages tenant memberships/settings, does not read grades or internal notes by default.

Perform these steps:

1. **Build a permission matrix:** for each field, specify which roles can read/write, owner/assignment conditions, tenant, publication state, and deadlines.
2. **Design an action catalog:** `enrollment:read`, `enrollment:read_field:grade`, `enrollment:grade`, `grade:publish`, `report:export`, and `report:download`; explain why a generic `enrollment:update` action can be dangerous.
3. **Design response DTOs:** students must not see `internalReviewerNote`; teachers do not automatically receive email; support receives only masked email with a valid case.
4. **Design safe PATCH:** accept only `grade` on the grading endpoint; reject `gradePublished`, `tenantId`, `studentId`, and undeclared fields.
5. **Protect queries:** add row/tenant filters, field projections, and dedicated export policies; check GraphQL nested fields, filters, and aggregates.
6. **Write tests:** at least eight cases including unpublished grade, wrong tenant, unassigned teacher, mass assignment, GraphQL, CSV export, stale role token, and write-transaction race conditions.
7. **Audit:** design records distinguishing actor, resource, accessed/modified fields, decision, policy version, and outcome without logging raw sensitive data.

**Self-check:** An instructor is allowed to read an enrollment record for their assigned course, yet the API also returns `email` and `internalReviewerNote` even though those two fields are outside the approved need. Where is the flaw? **Object-level authorization was implemented, but field-level enforcement is missing**. The server needs field-checking projections/serializers and policy-bounded queries/outputs, not merely hiding columns in the UI.

## Key Takeaways

**Data field-based permissions** precisely control **who can read, write, publish, search, or export each data field** on a specific resource. Field-level permissions do not replace action, object, or tenant permissions: they must work together in the **subject–action–resource–context** decision. RBAC provides the baseline permission set, ABAC and owner/assignment relationships narrow scope; the server-side PEP must enforce **response allowlists/projections**, **input allowlists**, and **write-time guards**, while protecting GraphQL, nested JSON, reports, caches, logs, and background jobs. Only when tests prove **unauthorized fields are neither returned nor written to storage** is field-level authorization truly effective.
