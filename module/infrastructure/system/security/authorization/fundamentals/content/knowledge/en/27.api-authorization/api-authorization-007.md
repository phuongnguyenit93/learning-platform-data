# Property-level API check: checking authorization at the API attribute level

## Learning objectives

In a multi-tenant learning platform, an API might return a course object containing `title`, `description`, `status`, `ownerId`, `internalNotes`, and `tenantId`. A learner authorized to view a course **is not automatically permitted to read the instructor's internal notes**. An editor permitted to edit the title **is not automatically permitted to change owner, tenant, publication status, or student records**.

A **property-level API check** enforces authorization at **each property (field)** of API data, for both **reads (read/disclosure)** and **writes (create/update/patch)**, within the context of subject, action, object, and business conditions. It complements authentication, function-level rights, object-level rights, and tenant isolation without replacing them.

This lesson belongs to the **API authorization** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The module focuses on the **subject–action–resource–context** model, distinguishing authentication from authorization decisions, applying RBAC/ABAC, object/tenant-level rights, server-side enforcement, policy governance, auditing, and testing access vulnerabilities.

After this lesson, you will be able to:

1. Distinguish **object-level**, **function-level**, and **property-level authorization**, including BOLA, BFLA, and Broken Object Property Level Authorization (BOPLA) scenarios.
2. Identify which fields are **readable**, **creatable**, **editable**, or **server-controlled only**, instead of applying a single `canAccessObject` flag across all properties.
3. Design per-property permission matrices combining **RBAC, ABAC, ownership/ReBAC, tenant, state, and purpose**.
4. Protect REST `POST/PUT/PATCH/GET`, sparse fieldsets, nested JSON, JSON Patch, GraphQL resolvers, search, exports, and workers.
5. Write illustrative **DTO allowlists**, response projections, and PDP/PEP code in TypeScript without trusting client-sent `ownerId`/`tenantId`/`isAdmin`.
6. Use database/transaction guards and field-level policies to prevent **mass assignment, excessive data exposure, TOCTOU**, and side effects before Deny.
7. Govern field classification catalogs, policy versions, audits, and positive/negative test suites for both read and write directions.

## 1. Problem: object access is not enough to read every field

Suppose a course object in tenant A:

```json
{
  "id": "course-42",
  "tenantId": "tenant-A",
  "title": "Programming Fundamentals",
  "description": "Introductory course",
  "status": "draft",
  "ownerId": "user-An",
  "internalNotes": "Pending committee review",
  "reviewScore": 63,
  "publishedAt": null
}
```

Learner Binh may hold `course:read` to view the title and description of a published course, yet must not read `internalNotes` and `reviewScore`. Editor Hoa may edit `title` on an assigned draft, yet must not change `ownerId` or set `status="published"`.

If the backend returns the raw row or writes the raw payload:

```ts
// WRONG: checks object read then serializes every property.
if (await canReadCourse(user, course)) {
  return res.json(courseFromDatabase);
}

// WRONG: has update permission then writes all client-sent fields.
if (await canUpdateCourse(user, course)) {
  await courseRepo.update(course.id, req.body);
}
```

the API can be exploited in two directions: **exposing unauthorized data on read** or **modifying unauthorized properties on write**.

### Two independent questions

- **Read:** Is the actor allowed to **see** property `internalNotes` of course 42?
- **Write:** Is the actor allowed to **modify** property `internalNotes` on course 42?

An actor allowed to read is not necessarily allowed to edit; being allowed to edit one property does not permit editing all others. Express permissions explicitly by **action + property + resource + context**, not just a role string.

## 2. Distinguishing BOLA, BFLA, and BOPLA

These vulnerabilities can occur simultaneously yet require different controls.

| Level | Missed question | Example |
| --- | --- | --- |
| **Authentication** | Who is calling? | Unauthenticated request enters private API |
| **BOLA/IDOR — object-level** | May caller access **course-42**? | Viewer of course A swaps ID to a course in B |
| **BFLA — function-level** | May caller perform **course:publish**? | Viewer directly calls publish endpoint |
| **BOPLA — property-level** | May caller **read/write a specific field**? | Viewer sees `internalNotes` or editor self-assigns `ownerId` |
| **Tenant isolation** | Which tenant owns the resource/field? | Tenant B email column leaks into tenant A report |
| **Business workflow** | Are current conditions satisfied? | Publisher edits `status` without prior approval |

**BOPLA** describes authorization flaws at API object properties, encompassing what are commonly called **excessive data exposure** (returning too much data) and **mass assignment** (writing unauthorized attributes). Even if a framework uses serializers or DTOs, verify **per-field permissions**, not merely type names.

### A readable object can still contain forbidden fields

```text
User Binh: active viewer in tenant A, allowed to read course-42.
Policy:
  title, description -> Permit
  internalNotes      -> Deny
  reviewScore        -> Deny

GET /courses/course-42:
  returns only permitted properties.
```

Conversely, `ownerId` may exist on every course yet must not be editable via content-editing APIs. That is **write authorization**, distinct from read policy.

## 3. Threat model for API properties

An attacker with a valid account often needs no login bypass. They can:

1. Try adding `"role":"admin"`, `"ownerId":"attacker"`, or `"tenantId":"tenant-B"` inside creation/update bodies.
2. Send `"status":"published"` to an endpoint meant only for content edits.
3. Request GraphQL field `internalNotes` or nested `students.email` that the UI does not render.
4. Send `PATCH` with nested properties like `settings.billing.canExportAll=true`.
5. Use `PUT` instead of `PATCH` to wipe omitted fields through replace semantics.
6. Use JSON Patch paths `/ownerId`, `/members/0/role`, or JSON Merge Patch `null` to delete values.
7. Send aliased field names, unusual types, array elements, or special keys to slip past allowlists.
8. Request `fields=internalNotes`, `include=privateGrade`, `expand=owner.sessions`, or filter/sort on sensitive fields.
9. Use legacy/export/worker responses to retrieve columns hidden by REST.
10. Reuse an instructor's cached response for a learner.
11. Abuse tenant A privileges to read or edit properties on tenant B objects.
12. Keep an in-flight request running after role/ownership revocation or after a resource transitions from draft to published.

**The threat model must cover both responses and side effects.** An API returning 403 after enqueuing a status-change task still violates policy.

## 4. Property-aware decision model

A decision is not merely `allow(actor, "course:update", course)`. It must know **which set of fields the operation actually reads or writes**.

```text
subject:
  userId: user-Hoa
  activeTenantMembership: tenant-A
  rolesAtTenant: [content_editor]
  directCourseRelations: [editor]

action:
  course:update_content

resource:
  id: course-42
  tenantId: tenant-A
  status: draft
  ownerId: user-An
  version: 9

context:
  requestedWriteFields: [title, internalNotes]
  currentPolicyVersion: field-policy-v3
  tenantContextVerified: true
```

Under the example policy, Hoa may edit `title` yet **must not edit `internalNotes`** without reviewer/owner rights. Because the request asks to edit both, the entire operation is **denied**, rather than silently applying only the permitted subset.

### Conceptual expression

```text
Permit write(F) when:
  object-level permission holds for resource
  AND function-level permission holds for action
  AND tenant binding is valid
  AND for ALL fields f in F:
        fieldWritePolicy(subject, action, resource, f, context)
        == Permit
  AND workflow/transaction obligations can be guaranteed
```

For reads, the API may:

- **Project only permitted fields:** server picks the allowed attribute set to return.
- **Reject explicit forbidden fields:** if a client uses sparse fieldsets to ask for unauthorized `internalNotes`, Deny/403 or 404 per contract.
- **Intentionally mask/redact:** for fields needing structural presence without revealing raw values; clear semantics required.

Never let the client filter fields in the UI, because unauthorized data **must not cross the API boundary**.

## 5. Field-level read and write permission matrix

Suppose the learning app policy has these roles/relations:

- **Viewer:** reads permitted metadata on courses they may access.
- **Editor:** edits draft content on courses assigned or holding the editor relation.
- **Publisher:** holds a dedicated publish action after valid approval.
- **Course owner:** holds specific content/governance rights, not automatically global rights.
- **Academic reviewer:** may read/write internal notes on assigned courses.

| Property | Viewer read | Editor read | Editor write in draft | Owner/Reviewer read | Owner/Reviewer write | Who governs value |
| --- | --- | --- | --- | --- | --- | --- |
| `id` | Yes | Yes | No | Yes | No | Server-generated |
| `title` | Yes if object visible | Yes | Yes | Yes | Yes in draft | Content command |
| `description` | Yes if visible | Yes | Yes | Yes | Yes in draft | Content command |
| `status` | Scoped yes | Yes | No | Yes | Not via content PATCH | Publish workflow |
| `ownerId` | Not by default | Per policy | No | Per scope | Not via content PATCH | Ownership workflow |
| `tenantId` | Only if needed/appropriate | Possibly | No | Per scope | No | Parent/tenant binding |
| `internalNotes` | No | Not by default | No | Yes if assigned | Yes if permitted, draft | Reviewer command/field policy |
| `reviewScore` | No | Not by default | No | Possibly read-only | Not via content PATCH | Review workflow |
| `publishedAt` | Possibly when published | Yes | No | Yes | No | Server on publish |
| `studentEmails` | Not by default | Not by default | No | Not by default | No | Separate enrollment/privacy policy |

**This is an illustrative policy, not a universal rule for every school.** The key point is that every property has **distinct read and write authorization paths**. Tenant admins do not automatically read private learner data; owners do not automatically edit all fields.

### High-privilege properties

Fields like `role`, `permissions`, `isAdmin`, `ownerId`, `tenantId`, `approvedBy`, `status`, `publishedAt`, `billingPlan`, and `secretHash` commonly affect privileges or workflows. Never include them in content-update DTOs merely because the ORM maps those columns.

## 6. Read authorization differs from write authorization

An API often spans multiple field categories:

| Classification | Read | Write | Example |
| --- | --- | --- | --- |
| Public | Potentially public | Via authorized command | Published course title |
| Tenant-visible | Valid tenant members | Usually restricted | Internal class code |
| Role-restricted | Specific role/relation | May differ from read role | Internal notes |
| Owner-only | Verified owner/resource relation | May require approval | Owner metadata |
| Server-managed | Readable per policy | **Reject direct client writes** | IDs, timestamps, audit fields |
| Secret | Never serialize raw | Rotate via dedicated secure flow | API keys, password hashes |
| Derived/computed | Return only if permitted | Never written directly | Aggregate scores, enrollment counts |

An actor with `field:read` does not imply `field:write`; someone allowed to rotate a value does not automatically get to read raw secrets. For instance, a UI may allow **rotating an API key** without ever letting users read the old key again.

### Read-once secrets

Some systems display a secret **once at issuance**. Dedicated policies and delivery paths are needed; never expose the secret again through `GET /settings`. In a learning system, invitation tokens or classroom access codes may fall into this sensitive category.

## 7. Verify object and tenant before evaluating fields

Never evaluate fields against a client-described resource:

```http
PATCH /api/tenants/tenant-A/courses/course-99
Content-Type: application/json

{
  "tenantId": "tenant-A",
  "title": "New title"
}
```

If the repository shows `course-99.tenantId=tenant-B`, editor permissions in tenant A must not apply to course 99. Every property-level decision must bind to the **authoritative resource and tenant**.

### Trusted context

| Attribute | Authoritative source |
| --- | --- |
| Authenticated user ID | Session/token from authentication |
| Resource tenant | Backend resource repository |
| Tenant membership/role | IAM/membership PIP, with status/expiry |
| Course owner, editor/reviewer relations | Resource/relationship source of truth |
| Course status/approval | Current workflow repository |
| Requested fields | Server parser over payload/field selector |
| Field-level policy | PAP/policy version |
| Time/expiry | Trusted server clock |

Never compare `req.body.tenantId == req.params.tenantId` and assume validity. Both can come from the client. Nor use an `editor` role in tenant B to modify properties of a tenant A course.

### Object permission is a prerequisite

If an actor lacks `course:read` on course 42, they must not read `title` merely because title's property policy says tenant-visible while tenant membership went unverified. Logic order is **resource/tenant eligibility → action entitlement → field rules → execution**.

## 8. Reading fields in API responses: preventing excessive data exposure

A classic flaw:

```ts
const course = await courseRepo.findById(courseId);
if (await canReadCourse(actor, course)) {
  return res.json(course); // WRONG: may expose internalNotes, reviewScore.
}
```

Or using ORM/serializer `include: { students: true, grades: true }` and letting the frontend hide a few fields. Data that **reached the client** is already disclosed even if the UI does not render it.

### Safe response projection

```json
{
  "id": "course-42",
  "title": "Programming Fundamentals",
  "description": "Introductory course",
  "status": "draft"
}
```

Serialize only properties authorized by the server. Avoid:

- Spreading full database objects (`{...course}`).
- Calling default `toJSON()` on wide entities.
- Returning GraphQL types with unguarded nested resolvers.
- Relying on `@JsonIgnore` or a single global decorator without testing every route.
- Serializing error objects carrying request bodies or database records.
- Exposing sensitive fields in headers, pagination metadata, or debug responses.

### Omit vs. null, masking, and errors

When reading a property is disallowed:

- **Omit:** key absent from response; usually best for data minimization.
- **Null:** key present with value null — can confuse "no data" with "no permission".
- **Mask:** return a redacted value per policy, e.g., truncated student code.
- **Deny request:** when the client explicitly asks for a forbidden field; prevents misleading responses.

Keep contracts consistent. Do not return the real value on one endpoint and `null` on another.

## 9. Writing fields in API requests: preventing mass assignment

Endpoint:

```http
PATCH /api/tenants/tenant-A/courses/course-42/content
Authorization: Bearer <editor-token>
Content-Type: application/json

{
  "title": "New curriculum",
  "ownerId": "user:attacker",
  "tenantId": "tenant-B",
  "status": "published",
  "internalNotes": "Self-approved"
}
```

If the server calls `repository.update(id, req.body)`, the ORM can overwrite privileged properties. **Hiding inputs in the UI does not stop manual requests**.

### Do not silently ignore on sensitive writes

For `course:update_content`, an auditable approach is:

1. Parse body against a schema **accepting only** `title` and `description`.
2. If keys `ownerId`, `tenantId`, `status`, `internalNotes`, or any unknown key appear: **reject the entire request**.
3. Only then resolve actor/resource/action permissions.
4. Update only the permitted columns, never spreading arbitrary objects.

Some APIs choose to ignore unknown fields per contract; however, for security-relevant fields, **explicit rejection** reduces bugs, keeps clients from thinking an update worked, and keeps audits accurate.

### Status, owner, and tenant need separate commands

Never let `PATCH /content` update:

- `status`: must go through `course:publish`, `course:archive`, or a separate workflow.
- `ownerId`: must go through ownership transfer/approval permissions.
- `tenantId`: must go through a tenant-move process with source/destination authorization.
- `role`: must go through membership role assignment with delegation ceilings.

## 10. Create: property permissions apply before a resource exists

In `POST /courses`, the object does not exist yet. You cannot read `course.ownerId` from a new course in the DB; you must check the **parent/collection/virtual resource**.

```text
Request:
  POST /tenants/tenant-A/departments/department-2/courses
  {"title":"New course","ownerId":"user:An","tenantId":"tenant-B"}

Authoritative parent:
  department-2 belongs to tenant-A

Policy:
  activeMember(actor, tenant-A)
  AND course:create on tenant-A collection
  AND input fields restricted to permitted fields
  AND tenantId assigned by server from parent
  AND ownerId determined by permission-granting policy/transaction
```

A creation endpoint may let actors set `title` and `description`, yet **disallow choosing arbitrary tenant/owner/status**. If the product allows specifying another initial owner, check `course:assign_initial_owner` separately along with target membership and tenant.

### Server defaults must not be overwritten by clients

```ts
// WRONG if req.body is spread at the end:
const course = {
  tenantId: verifiedTenantId,
  ownerId: actor.id,
  status: "draft",
  ...req.body, // client can overwrite trusted values.
};
```

Server defaults must be applied **after allowlist validation**, or set explicitly per key so clients cannot override them.

## 11. PUT, PATCH, JSON Merge Patch, and JSON Patch

HTTP update mechanisms have distinct semantics; policies must evaluate **actual property impact**.

| Mechanism | Common semantics | Field-level risk |
| --- | --- | --- |
| `PUT` | Replaces representation per API contract | Omitted keys may be wiped/reset |
| `PATCH` custom JSON | Partial update per custom schema | Unknown fields, nested mass assignment |
| JSON Merge Patch | `null` typically signifies field deletion | Deleting mandatory/privileged properties |
| JSON Patch | Array of `add/remove/replace/move/copy/test` ops | Deep paths like `/ownerId`, move/copy across fields |
| GraphQL mutation | Input fields defined in schema | Input containing properties role cannot edit |
| gRPC/Protobuf update mask | Selects updated fields via `FieldMask` | Mask allowing nested/sensitive fields |

**Checking only top-level keys fails** if the API permits deep paths, `move`/`copy`, or nested objects.

### JSON Patch example

```json
[
  {"op":"replace","path":"/title","value":"New lesson"},
  {"op":"replace","path":"/ownerId","value":"attacker"},
  {"op":"remove","path":"/settings/reviewRequirements"},
  {"op":"copy","from":"/internalNotes","path":"/description"}
]
```

Path `/ownerId` is forbidden for write; `/settings/reviewRequirements` is a nested governance property; `copy` can **leak `internalNotes`** into a public property. Policy must check **both source and destination paths**, source read permission, destination write permission, and the resulting state.

### Do not normalize paths carelessly

JSON Pointers have escapes like `~0` and `~1`; URI decoding, Unicode normalization, and array indices create edge cases. If an API supports JSON Patch:

- Use a standard, tested parser rather than manual path concatenation.
- Canonicalize and validate op/path/from against schemas.
- Enforce property-level permissions for **every op** before side effects.
- Block disallowed governance paths, including nested ones.
- Enforce atomicity and forbid partial application when one op is Denied.
- Use versioning/ETags when needed to prevent lost updates.

If general-purpose JSON Patch is unnecessary, dedicated DTOs with narrow actions are much easier to secure.

## 12. Nested JSON, arrays, and deep-path permissions

An API might receive:

```json
{
  "settings": {
    "display": {"theme": "light"},
    "review": {"requiresApproval": false},
    "roles": [{"userId": "user:An", "role": "admin"}]
  }
}
```

An actor permitted to change `settings.display.theme` must not change `review.requiresApproval` or `roles[*].role`.

### Property paths must be part of the policy

```text
course.settings.display.theme    -> user preference editable
course.settings.review.*         -> reviewer/admin governance action
course.settings.roles[*].role    -> membership:assign_role
course.settings.roles[*].userId  -> target membership identity
```

Never write `"settings" in allowedFields` and allow updating anything inside it. With nested JSON, you should:

- Define recursive schemas and allowlist **individual paths**.
- Bind each field to its action/property classification.
- Validate array elements, especially IDs/roles and row ownership.
- Defend against `__proto__`/prototype pollution and special keys when merging objects.
- Never deep-copy untrusted input directly onto domain entities.
- Check cross-field invariants: two individually valid fields do not always form a valid combined state.

### Array items are also resources

For example, `course.students[5].grade`. An actor permitted to read `course.students` is not automatically permitted to read **every student's grade**. Each enrollment has its own ID, tenant, owner/teacher assignment, and field permissions. Index `5` is merely a position, not a stable authorization principal/resource ID.

## 13. Sparse fieldsets, include, expand, and client-driven projection

Many REST APIs support:

```http
GET /courses/course-42?fields=id,title,internalNotes
GET /courses/course-42?include=enrollments
GET /courses/course-42?expand=owner.permissions
```

These are **field requests** from the client, not permission grants. The server must:

1. Validate field names and limit count/depth.
2. Resolve permission to read the course in the tenant.
3. Check read policy for **each requested field**.
4. For nested objects, check permissions on the **nested resource and fields**.
5. Serialize only permitted results.
6. Keep denied-field behavior consistent: 403 or strip per contract, never silently leak.

### Field selection can create hidden "bypasses" simply because UI never requests them

A frontend requesting only `id,title` by default can mask missing checks. Security tests must **actively request sensitive fields** via query selection and verify the API blocks them, even if the UI has no feature displaying them yet.

### Authorize across the response shape

If an API supports `include=members.roles`, permission to read roles must check **user–membership–tenant relationships**, never letting a single `course:read` authorize an entire response tree.

## 14. GraphQL: a selection set is not a permission

GraphQL lets clients pick fields in one query, for example:

```graphql
query CourseDetail {
  course(id: "course-42") {
    id
    title
    internalNotes
    owner {
      email
      roles
    }
    students {
      email
      grade
    }
  }
}
```

If the course resolver performs a single object-level check and returns a GraphQL object holding all fields, child resolvers or default field resolvers can **expose sensitive properties**.

### Where are guards required?

- Root resolver: check access to the course object and tenant.
- Field resolvers: check read permissions on `internalNotes`, `owner.email`, `roles`, `students.grade`.
- Nested lists: return only rows the actor may view, not just field filtering.
- Mutation inputs: validate editable fields and verify actions.
- DataLoader/cache: never share serialized cached values across different principals/tenants.
- Aliases/fragments: requested fields keep the same policy even when aliased by the client.

```graphql
query {
  a: course(id: "course-42") {
    title
    secret: internalNotes
  }
}
```

Renaming to alias `secret` does not make `internalNotes` readable. Controls must rely on **schema field identity**, not alias strings.

### Do not rely on GraphQL introspection being disabled

Disabling introspection or hiding fields from the UI does not replace authorization. Clients who know the schema can query fields directly if resolvers are unguarded. **Property-level authorization runs on the server**, not via security through obscurity.

## 15. Search/filter/sort and metadata can also disclose properties

Suppose a viewer cannot read `reviewScore`, yet the API permits:

```http
GET /courses?sort=reviewScore
GET /courses?filter[reviewScore][gt]=90
GET /courses?aggregate=avg(reviewScore)
```

Even without `reviewScore` in the response, filtering/sorting/counting/aggregating reveals sensitive data via ordering or existence.

**Property-level read policy must cover query usage of fields**, not only serialization.

### Field operation matrix

| Operation | Needs control? | Example |
| --- | --- | --- |
| Select/serialize | Yes | `fields=internalNotes` |
| Filter | Yes | `reviewScore > 90` |
| Sort | Yes | `sort=privateRank` |
| Group/aggregate | Yes | `avg(privateScore)` |
| Export | Yes | CSV containing internal emails |
| Search highlight | Yes | Snippets from private notes |
| Error messages | Yes | Validation echoing current value |
| Cache/ETag | Yes | Keys/tags leaking field state |

Some products intentionally allow filtering by a field without exposing its direct value; that must be a **deliberate policy after evaluating inference risk**, not an accident of omitting serialization.

## 16. Export, download, batch, and workers must share field policies

An actor permitted to read course metadata cannot automatically export all data with notes and grades.

| Entry point | Property-level risk | Control |
| --- | --- | --- |
| REST GET | Returning row with internal fields | Response projection |
| CSV/XLSX export | Including unauthorized secret columns | Column allowlist + row scope |
| PDF report | Template pulling internal fields | Policy in report generator |
| GraphQL | Nested field resolver missing guard | Field-level resolver |
| Batch update | One item modifies forbidden field | Per-object + per-field decision |
| Queue worker | Forged `isAuthorized=true` payload | Re-evaluate/delegation + field scope |
| WebSocket | Events containing sensitive properties | Subscriber-specific projection |
| Search index | Index containing unviewable fields | Query/field isolation |
| Webhook | Payload leaking internal data | Recipient/action/field allowlist |
| Admin CLI | Bypassing DTOs used by API | Domain guards, audit |

### Export is not simply a bigger GET

An export can produce long-lived copies sent via email or signed URLs. Beyond per-field read permissions, it may require `report:export`, purpose, row/column caps, retention limits, and authorization on download.

### Batches need consistent semantics

If 1 out of 100 records lacks permission on `internalNotes`, decide upfront between **all-or-nothing** and **per-item results**. Never mutate 99 records and then return 403 for the whole batch without clear accounting/auditing. Atomic batches must roll back all side effects.

## 17. PEP/PDP/PIP/PAP model for property-level checks

```mermaid
flowchart TD
    C[Client requests GET/PATCH with field set] --> A[Authentication]
    A --> E[PEP: route/domain service]
    E --> P[PIP: resource tenant/status, membership, relations]
    P --> D[PDP: action + object + field + context]
    D -->|Permit read fields| S[Authorized serializer/projection]
    D -->|Permit write fields| W[Scoped transaction guard]
    D -->|Deny/unknown/error| X[Do not return or write unauthorized data]
    S --> R[Response with permitted fields only]
    W --> DB[Guarded DB + outbox]
    PAP[PAP: field catalog, policy versions] -.-> D
```

- **PIP:** loads tenant roles, ownership/assignments, state, classification, consent, data purpose, and policy attributes.
- **PDP:** decides whether the actor may read/write **each field** on the specific object/action.
- **PEP:** intercepts requests, executes/serializes only on valid decisions; writes require transaction guards.
- **PAP:** governs the canonical property catalog, permission mappings, policy-combining rules, versions, rollbacks, and reviews.

### Decisions are more than a single boolean

The PDP can return:

```text
Read decision:
  effect=Permit
  allowedProperties={id,title,description,status}
  obligations={redact?...}

Write decision:
  effect=Permit
  allowedWriteProperties={title,description}
  constraints={course.status == draft, tenant == A}
```

The PEP must genuinely **apply the property set and obligations**; never call the PDP and then serialize the raw object. For writes, never **pick "write only the permitted fields"** when the client requested a sensitive change and the contract requires rejecting the whole request.

## 18. TypeScript: data model with classification and roles

The following example models a course API. This is **educational/pseudocode suitable for turning into an implementation**, not a standalone runnable project because repositories, HTTP framework, and auditing are omitted.

### 18.1. Typed domain model

```ts
type CourseRole =
  | "learner"
  | "content_editor"
  | "academic_reviewer"
  | "publisher"
  | "tenant_admin";

type CourseRelation = "viewer" | "editor" | "reviewer";

type AuthenticatedIdentity = {
  userId: string; // From authentication layer.
};

type TenantMembership = {
  userId: string;
  tenantId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  roles: readonly CourseRole[];
  expiresAtMs: number | null;
  revision: number;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  title: string;
  description: string;
  status: "draft" | "approved" | "published";
  internalNotes: string;
  reviewScore: number | null;
  version: number;
};

type Field =
  | "id"
  | "title"
  | "description"
  | "status"
  | "ownerId"
  | "tenantId"
  | "internalNotes"
  | "reviewScore";

type EditableField = "title" | "description" | "internalNotes";

type VerifiedCourseContext = {
  actorId: string;
  tenantId: string;
  membershipRevision: number;
  roles: ReadonlySet<CourseRole>;
  relations: ReadonlySet<CourseRelation>;
  course: Course;
};

type FieldDecision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

**Never accept** these types from client JSON as verified data. Resource/role/relations must be loaded by the PIP from sources of truth.

### 18.2. Roles and relations differ

- Role `content_editor` is a tenant-level candidate capability.
- Relation `editor` on course 42 proves object-level scope.
- Owner `course.ownerId` may carry dedicated rights yet still requires active tenant membership.
- Role `academic_reviewer` and relation `reviewer` combine to decide `internalNotes`.

Under the illustrative policy, **tenant admins cannot automatically read all confidential properties**, and `publisher` cannot edit `status` via content PATCH.

## 19. PIP/resolver: resource tenant and membership must match

```ts
async function resolveCourseContext(
  identity: AuthenticatedIdentity,
  requestedTenantId: string,
  courseId: string,
): Promise<VerifiedCourseContext | null> {
  const course: Course | null = await courseRepo.findById(courseId);
  if (!course || course.tenantId !== requestedTenantId) {
    return null;
  }

  const membership: TenantMembership | null =
    await membershipRepo.findCurrent(
      identity.userId, course.tenantId,
    );

  const now = Date.now();
  if (
    !membership ||
    membership.userId !== identity.userId ||
    membership.tenantId !== course.tenantId ||
    membership.status !== "active" ||
    (membership.expiresAtMs !== null &&
      membership.expiresAtMs <= now)
  ) {
    return null;
  }

  const relations = await relationRepo.activeForCourse({
    userId: identity.userId,
    courseId: course.id,
    tenantId: course.tenantId,
  });

  const validated = new Set<CourseRelation>();
  for (const item of relations) {
    if (
      item.userId === identity.userId &&
      item.courseId === course.id &&
      item.tenantId === course.tenantId &&
      item.status === "active" &&
      (item.relation === "viewer" ||
        item.relation === "editor" ||
        item.relation === "reviewer")
    ) {
      validated.add(item.relation);
    }
  }

  return {
    actorId: identity.userId,
    tenantId: course.tenantId,
    membershipRevision: membership.revision,
    roles: new Set(membership.roles),
    relations: validated,
    course,
  };
}
```

If the membership/relationship repository fails, callers must treat it as **unable to decide safely**, never constructing a default actor with editor role. For endpoints without `tenantId` in the URL, the resolver loads the resource first and derives the tenant from the authoritative resource; membership in that same tenant must still be verified.

### Object scope and read eligibility

Suppose the read rule is: actor is owner, holds viewer/editor/reviewer relation, or the course is published and the actor is an active tenant member. This is evaluated **before fields**.

```ts
function canReadCourse(ctx: VerifiedCourseContext): boolean {
  return (
    ctx.course.ownerId === ctx.actorId ||
    ctx.relations.has("viewer") ||
    ctx.relations.has("editor") ||
    ctx.relations.has("reviewer") ||
    ctx.course.status === "published"
  );
}

function canEditContent(ctx: VerifiedCourseContext): boolean {
  const isOwner = ctx.course.ownerId === ctx.actorId;
  const assignedEditor =
    ctx.roles.has("content_editor") &&
    ctx.relations.has("editor");

  return (isOwner || assignedEditor) &&
    ctx.course.status === "draft";
}

function canReviewInternals(ctx: VerifiedCourseContext): boolean {
  return ctx.course.ownerId === ctx.actorId ||
    (ctx.roles.has("academic_reviewer") &&
      ctx.relations.has("reviewer"));
}
```

These predicates are **illustrative policies**. If owners can be organizational entities or granted via groups, an appropriate relationship evaluator/PIP is required; never infer `ownerId` from the client body.

## 20. PDP: per-property read decisions

An actor passing `canReadCourse` is not necessarily allowed to read `internalNotes` or `reviewScore`.

```ts
const publicCourseFields: ReadonlySet<Field> = new Set([
  "id", "title", "description", "status",
]);

function decideReadField(
  ctx: VerifiedCourseContext,
  field: Field,
): FieldDecision {
  if (ctx.tenantId !== ctx.course.tenantId ||
      !canReadCourse(ctx)) {
    return { effect: "Deny", reason: "OBJECT_NOT_READABLE" };
  }

  if (publicCourseFields.has(field)) {
    return { effect: "Permit" };
  }

  if (field === "ownerId" || field === "tenantId") {
    return (
      ctx.course.ownerId === ctx.actorId ||
      ctx.relations.has("editor")
    ) ? { effect: "Permit" }
      : { effect: "Deny", reason: "FIELD_RESTRICTED" };
  }

  if (field === "internalNotes" || field === "reviewScore") {
    return canReviewInternals(ctx)
      ? { effect: "Permit" }
      : { effect: "Deny", reason: "REVIEW_FIELD_RESTRICTED" };
  }

  return { effect: "Deny", reason: "UNKNOWN_FIELD" };
}

function allowedReadFields(
  ctx: VerifiedCourseContext,
): ReadonlySet<Field> {
  const candidates: Field[] = [
    "id", "title", "description", "status",
    "ownerId", "tenantId", "internalNotes", "reviewScore",
  ];

  return new Set(candidates.filter(field =>
    decideReadField(ctx, field).effect === "Permit",
  ));
}
```

**Important:** `allowedReadFields` must only be used on a verified context. For an out-of-scope resource, the field set will be empty — **never return an empty object as if it were a Permit** when the contract must hide existence. The PEP should decide object-level access before serializing.

### Explicit sparse field requests

```text
GET /courses/42?fields=title,internalNotes
```

If the actor lacks `internalNotes:read`, the policy may return 403 for the whole request so the client knows a field is disallowed. Avoid silently returning the real `internalNotes` merely because the client asked for it.

## 21. PDP: write decisions by property and context

For `course:update_content` in the example:

- `title` and `description` are editable when `canEditContent` holds.
- `internalNotes` is editable when the actor satisfies `canReviewInternals` **and** the course is still draft.
- `status`, `ownerId`, `tenantId`, and `reviewScore` **cannot** be written via this action.

```ts
function decideWriteField(
  ctx: VerifiedCourseContext,
  action: "course:update_content",
  field: EditableField,
): FieldDecision {
  if (action !== "course:update_content" ||
      ctx.tenantId !== ctx.course.tenantId ||
      ctx.course.status !== "draft") {
    return { effect: "Deny", reason: "ACTION_OR_STATE" };
  }

  if (field === "title" || field === "description") {
    return canEditContent(ctx)
      ? { effect: "Permit" }
      : { effect: "Deny", reason: "NOT_CONTENT_EDITOR" };
  }

  if (field === "internalNotes") {
    return canReviewInternals(ctx)
      ? { effect: "Permit" }
      : { effect: "Deny", reason: "NOT_INTERNAL_REVIEWER" };
  }

  return { effect: "Deny", reason: "FIELD_NOT_EDITABLE" };
}

function decideWritePatch(
  ctx: VerifiedCourseContext,
  keys: readonly EditableField[],
): FieldDecision {
  if (keys.length === 0) {
    return { effect: "Deny", reason: "EMPTY_PATCH" };
  }

  for (const key of keys) {
    const decision = decideWriteField(
      ctx, "course:update_content", key,
    );
    if (decision.effect !== "Permit") return decision;
  }

  return { effect: "Permit" };
}
```

**Never call `decideWriteField` with a field cast blindly from client input.** The parser must verify valid fields and the right action before the PDP receives typed fields. If the body contains `status`, the parser must not ignore it and write `title` successfully when the contract mandates rejection.

### Every property in the request must be authorized

A request attempting to edit `title + internalNotes` by an editor should usually **Deny entirely**. This guarantees atomicity and prevents unpredictable outcomes. For intentional partial-update batch APIs, per-item results and audits must be explicitly specified.

## 22. Server-side parser: genuine DTO allowlists

An illustrative parser without external dependencies:

```ts
type ContentPatch = {
  title?: string;
  description?: string;
  internalNotes?: string;
};

type ParsePatchResult =
  | { ok: true; value: ContentPatch; fields: EditableField[] }
  | { ok: false; reason: string };

const editable = new Set<EditableField>([
  "title", "description", "internalNotes",
]);

function parseContentPatch(input: unknown): ParsePatchResult {
  if (input === null || typeof input !== "object" ||
      Array.isArray(input)) {
    return { ok: false, reason: "INVALID_BODY" };
  }

  const raw = input as Record<string, unknown>;
  const entries = Object.entries(raw);
  if (entries.length === 0) {
    return { ok: false, reason: "EMPTY_PATCH" };
  }

  const patch: ContentPatch = {};
  const fields: EditableField[] = [];

  for (const [name, value] of entries) {
    // Do not copy client-supplied names into domain models before validation.
    if (!editable.has(name as EditableField)) {
      return { ok: false, reason: "UNKNOWN_OR_FORBIDDEN_FIELD" };
    }
    if (typeof value !== "string") {
      return { ok: false, reason: "INVALID_FIELD_TYPE" };
    }
    if (value.length > 5000) {
      return { ok: false, reason: "FIELD_TOO_LONG" };
    }

    const field = name as EditableField;
    fields.push(field);
    switch (field) {
      case "title":
        if (value.length === 0 || value.length > 200) {
          return { ok: false, reason: "INVALID_TITLE" };
        }
        patch.title = value;
        break;
      case "description":
        patch.description = value;
        break;
      case "internalNotes":
        patch.internalNotes = value;
        break;
    }
  }

  return { ok: true, value: patch, fields };
}
```

This example **is not a complete production validator**. Consider JSON duplicate keys, content types, maximum body size, Unicode normalization, schema versioning, HTML sanitization on render, and domain constraints. Above all, never use dynamic assignment like `patch[name] = value` with unvalidated `name`.

### Why is an allowlist better than a blocklist?

A blocklist blocking `isAdmin` misses `roleId`, `permissions`, `ownerId`, `reviewStatus`, nested `settings.privileges`, or newly added ORM columns. **Per-command allowlists** accept only the fields that the exact action is actually permitted to alter.

### Validation is not authorization

A schema stating `internalNotes` is a string does not mean an editor may modify it. Both **schema validation** and **property permissions** must run. A syntactically valid field lacking permission is still Denied.

## 23. PEP for PATCH: validate, decide, guarded execution

```ts
async function patchCourseContent(
  req: RequestContext,
  res: ResponseContext,
) {
  const identity = await authn.requireVerifiedUser(req);
  if (!identity) return res.sendStatus(401);

  const parsed = parseContentPatch(req.body);
  if (!parsed.ok) return res.sendStatus(400);

  let ctx: VerifiedCourseContext | null;
  try {
    ctx = await resolveCourseContext(
      identity,
      req.params.tenantId,
      req.params.courseId,
    );
  } catch {
    await auditAuthzUnavailable(req, "PROPERTY_PIP_ERROR");
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideWritePatch(ctx, parsed.fields);
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "course:update_content",
      decision.reason);
    return res.sendStatus(403);
  }

  // Repository/domain service updates exact field set,
  // re-verifying role/relation/tenant/state/version at commit.
  const result = await courseService.updateContentWithFieldGuards({
    actorId: ctx.actorId,
    tenantId: ctx.tenantId,
    courseId: ctx.course.id,
    expectedResourceVersion: ctx.course.version,
    expectedMembershipRevision: ctx.membershipRevision,
    requiredAction: "course:update_content",
    allowedFields: parsed.fields,
    patch: parsed.value,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "updated") return res.sendStatus(503);

  await auditAuthzApplied(req, "course:update_content",
    ctx.course.id, parsed.fields);
  return res.sendStatus(204);
}
```

**Technical warning:** the name `updateContentWithFieldGuards` and parameters `expected...Version` represent a **mandatory contract to implement**, not proof the transaction is safe on its own. The service must not use `patch` to update any field outside `allowedFields` or skip re-checking when permissions change.

### Do not audit-leak secret values

Log field names/actions/reasons without needing to log raw `internalNotes` or student data. If change history must be stored, use an audit store with dedicated access controls and retention.

## 24. PEP for GET: projections without entity spreading

Example where the server constructs the response using only keys Permitted by the PDP.

```ts
function projectCourse(
  ctx: VerifiedCourseContext,
  requested: readonly Field[],
): Record<string, unknown> | null {
  if (!canReadCourse(ctx)) return null;

  const response: Record<string, unknown> = {};
  for (const field of requested) {
    if (decideReadField(ctx, field).effect !== "Permit") {
      // Contract: reject entire explicit sparse-field request
      // whenever any forbidden field is present.
      return null;
    }

    switch (field) {
      case "id": response.id = ctx.course.id; break;
      case "title": response.title = ctx.course.title; break;
      case "description":
        response.description = ctx.course.description; break;
      case "status": response.status = ctx.course.status; break;
      case "ownerId": response.ownerId = ctx.course.ownerId; break;
      case "tenantId": response.tenantId = ctx.course.tenantId; break;
      case "internalNotes":
        response.internalNotes = ctx.course.internalNotes; break;
      case "reviewScore":
        response.reviewScore = ctx.course.reviewScore; break;
    }
  }
  return response;
}
```

In a real API, the fieldset parser must reject unknown fields and cap field counts. When no fieldset is requested, use a **safe default set** such as `id,title,description,status` or a PDP-granted set; never expose all entity properties by default.

### Sample GET handler

```ts
async function getCourseDetail(
  req: RequestContext,
  res: ResponseContext,
) {
  const identity = await authn.requireVerifiedUser(req);
  if (!identity) return res.sendStatus(401);

  let ctx: VerifiedCourseContext | null;
  try {
    ctx = await resolveCourseContext(identity,
      req.params.tenantId, req.params.courseId);
  } catch {
    return res.sendStatus(503);
  }

  if (!ctx || !canReadCourse(ctx)) {
    return res.sendStatus(404);
  }

  // Helper must parse/validate field names from query.
  const fields = parseRequestedCourseFields(
    req.query.fields,
    ["id", "title", "description", "status"],
  );
  if (!fields.ok) return res.sendStatus(400);

  const projected = projectCourse(ctx, fields.value);
  if (!projected) return res.sendStatus(403);

  return res.status(200).json(projected);
}
```

`parseRequestedCourseFields` is an illustrative interface. Returning 403 on forbidden explicit fieldsets is a contract choice; 404 may be used to hide object existence when policy requires. Yet **never return the raw entity** when projection fails.

## 25. SQL: restricting read columns and preserving write invariants

At the data layer, you can reduce risk by SELECTing only the columns actually needed for the response. However, property access may still depend on roles/resources, so **SQL projection does not replace the PDP**.

### Fetch only response-scoped columns

```sql
SELECT c.course_id, c.title, c.description, c.status
FROM courses AS c
WHERE c.tenant_id = :verified_tenant_id
  AND c.course_id = :course_id;
```

You must still add/verify object permissions at the PDP or row-level query; `tenant_id` alone is insufficient to read a private course within the same tenant.

### Update title with tenant, state, and object relation guards

```sql
-- PostgreSQL-style example of a title-only action.
UPDATE courses AS c
SET title = :new_title,
    version = c.version + 1
WHERE c.tenant_id = :verified_tenant_id
  AND c.course_id = :course_id
  AND c.status = 'draft'
  AND c.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = c.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND (m.expires_at IS NULL OR m.expires_at > :trusted_now)
  )
  AND (
    c.owner_id = :authenticated_actor_id
    OR EXISTS (
      SELECT 1
      FROM course_relations AS r
      WHERE r.tenant_id = c.tenant_id
        AND r.course_id = c.course_id
        AND r.user_id = :authenticated_actor_id
        AND r.relation = 'editor'
        AND r.status = 'active'
        AND r.expires_at > :trusted_now
    )
  )
RETURNING c.course_id, c.version;
```

The example assumes every relation has a mandatory `expires_at`; if the schema uses `NULL` for non-expiring grants, handle it accordingly. The SQL **illustrates object/tenant/field/state guards** for title; if policy mandates role `content_editor` alongside the editor relation, check **both that role** and permission revisions. Never assume the editor relation replaces all RBAC if the policy says otherwise.

A real transaction must preserve conditions at commit, handle locking/isolation/revisions, and handle outboxes so unauthorized writes never commit when roles or objects change after the initial check.

### Do not use dynamic columns from requests

```ts
// WRONG: concatenating client-supplied column name.
const sql = "UPDATE courses SET " + req.body.field + " = ?";
```

SQL placeholders normally bind **values**, not identifiers/column names. Pick columns solely from an **internal allowlist** and vetted query builders; never accept arbitrary column names from clients.

## 26. RLS, views, and database privileges as defense in depth

PostgreSQL Row-Level Security (RLS) restricts **rows**, whereas property-level policy restricts **columns/fields**. Combine:

- RLS for tenant/row isolation.
- Database column privileges or authorized views for a service's column set.
- API DTOs/projections for actor/action-specific responses.
- Domain service policies and transaction guards on writes.

### RLS is not a property-level permission by itself

```sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_courses ON courses
FOR SELECT USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )
);
```

This policy **does not stop** reading `internal_notes` for a DB role holding SELECT privileges on that column when the row matches the tenant. Field-level logic in the API or appropriate column/view privileges is required. Nor does RLS block `status=published` in a body if the app issues SQL writing that column under a DB role that can write it.

**RLS caveats:** review permissive policies combined with OR, restrictive policies, superuser/`BYPASSRLS`/table owners, security-invoker/definer views/functions, pooled connections, and where `app.tenant_id` comes from. A setting taken directly from a user header is untrusted.

### Separate domain commands using narrow database roles

Where feasible, use distinct service/database roles for reading public metadata vs. sensitive administrative operations, paired with constrained stored procedures/queries. This is an added defense layer, not a replacement for user/tenant authorization.

## 27. TOCTOU: field permissions change after PDP

A request may be valid at `t1` yet invalid at commit:

```text
t0: Hoa is editor of course-42, course is draft.
t1: PDP Permits patching title.
t2: Owner revokes editor relation or course transitions to approved.
t3: Stale request writes title to course when no longer permitted.
```

This is **time-of-check/time-of-use (TOCTOU)** if policy requires permissions to remain valid at `t3`.

### Guards to enforce

- Actor is an authenticated principal, never using client-chosen IDs.
- Resource tenant and membership remain valid.
- Permissions/roles/owners/relations used for each field remain active.
- Resource status/approval permits the action.
- Resource version and relevant policy/relation revisions did not change against rules.
- No illegal fields are written, including via ORM callbacks.
- Audit/outbox events are written only upon successful commit.

**Passing `expectedResourceVersion` alone to a service does not solve TOCTOU** if roles/relations live in another store. You need consistency/revisions/leases or transactional re-evaluation matching the product's revocation SLA.

### Barrier test

```text
Request A: resolve + PDP Permit -> [barrier] -> guarded UPDATE
Request B:                          revoke editor relation
Expected:                                                A does not commit against policy
```

Never rely on random timing delays as proof. Inspect DB, outbox, queues, caches, and audits before and after.

## 28. Fail closed when field policy information is missing

Common mistakes:

```ts
// WRONG: unknown properties treated as public.
function canRead(field: string) {
  return fieldPolicy[field] !== "denied";
}

// WRONG: PDP/PIP timeout allows editing the field.
const canWrite = await authorizeField(ctx).catch(() => true);

// WRONG: blocks only Deny, letting NotApplicable/undefined write.
if (decision?.effect !== "Deny") {
  await repository.update(req.body);
}
```

Safe policies:

- **Unknown field → no Permit**, and reject if requested.
- **Unknown action → Deny**, never infer from route names.
- **Missing tenant/owner/membership attributes → disallow access**.
- **PIP/PDP timeout → do not execute**, return an appropriate infrastructure error.
- **NotApplicable/Indeterminate → no Permit**.
- **Unrecognized nested path/op → reject**, never default-allow writes.
- **Missing/incompatible policy version → never fall back to a permissive policy**.

Fail closed does not mean every error returns 403. You may return 400 for invalid payloads, 401 for unauthenticated, 403 for missing permissions, 404 when hiding objects, 409 for version conflicts, and 503 for authorization source outages.

## 29. Caching, CDN, serialization, and field policies

A response containing `internalNotes` generated for a reviewer must never be served to a viewer because the cache key is `courseId` alone.

### Partition caches by permissions

```text
Unsafe:
  cache(courseId)

Safer when caching with policies:
  cache(
    authenticatedSubjectId,
    tenantId,
    resourceId,
    requestedFieldSet,
    relationshipRevision,
    membershipRevision,
    resourceVersion,
    fieldPolicyVersion,
    relevantContext
  )
```

This is an illustrative structure; caching public metadata separately can use a different key. For sensitive data, consider **never caching in shared CDNs** or using verified authorization-aware configurations.

### Places fields commonly leak

- SSR bootstrap JSON embedding `internalNotes` even though the UI hides it.
- CDN cache serving a reviewer's response to a viewer.
- ETag/304/conditional responses skipping current session checks.
- Global GraphQL DataLoader caches returning entities across wrong tenants/principals.
- Error stacks displaying raw payloads or database rows.
- Analytics/logs recording bodies containing private notes or API keys.
- WebSockets/events pushing identical payloads to all subscribers.
- CSV reports reusing generic entity serializers instead of report policies.

**Data minimization must occur where data crosses the trust boundary**, not only inside React components.

## 30. Policy catalog, versioning, and adding new properties

A governance problem: a developer adds `reviewerPhone` to an entity, and the serializer automatically exposes it in `GET /courses/:id`. Nobody changed the policy yet the API leaks new data.

### Suggested field catalog

| Field path | Read action | Write action | Classification | Policy owner |
| --- | --- | --- | --- | --- |
| `course.title` | `course:read` | `course:update_content` | Tenant-visible | Content policy |
| `course.description` | `course:read` | `course:update_content` | Tenant-visible | Content policy |
| `course.internalNotes` | `course:read_internal_notes` | `course:update_internal_notes` | Restricted | Academic policy |
| `course.reviewScore` | `course:read_review_score` | Via review workflow | Restricted | Review policy |
| `course.ownerId` | Per object policy | Via transfer owner | Governance | Ownership policy |
| `course.tenantId` | Per tenant context | Disallow client write | Security boundary | Platform policy |
| `enrollment.studentEmail` | Per enrollment purpose | Via profile process | Personal data | Privacy/access policy |

Some products avoid creating a separate action for every field; they use policy attributes or field groups instead. However, **every new field must have an explicit default decision**, ideally deny/omit until reviewed.

### Schema/API change workflow

1. Classify the field (public, restricted, secret, server-managed).
2. Identify read/write callers, purposes, and tenant/object scopes.
3. Update DTOs, projections, GraphQL resolvers, exports, and search mappings.
4. Review policy versions/combining rules and inherited roles.
5. Assess breaking changes, backward compatibility, and migrations.
6. Write positive/negative tests for the new field across all entry points.
7. Review auditing, caching, observability, and data retention.
8. Deploy safely without falling back to open access if policy bundles fail.

### Field classification is not a global permission

Labeling a field `restricted` marks it sensitive, not **who** may view it. The PDP must still check actor/action/resource/context. A field may be readable by a teacher on course A yet not by the same teacher on course B.

## 31. Auditing property-level decisions and changes

Audits should show **who requested reading/writing which fields, on which object, under which policy**.

```json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "actorId": "user-Hoa",
  "tenantId": "tenant-A",
  "action": "course:update_content",
  "resourceType": "course",
  "resourceId": "course-42",
  "requestedFields": ["title", "internalNotes"],
  "deniedFields": ["internalNotes"],
  "fieldPolicyVersion": "field-policy-v3",
  "authorizationDecision": "Deny",
  "executionOutcome": "NotExecuted",
  "reasonCode": "FIELD_WRITE_NOT_PERMITTED",
  "traceId": "req-field-217"
}
```

**Logging raw field values is not always required.** For secrets, PII, and instructor content, logging field names/classifications suffices for many purposes. If before/after values must be stored, use an access-controlled audit vault.

### Separate decision from outcome

- PDP may Permit at `t1`.
- Transaction rejects at `t2` because the course was published or owner access was revoked.
- Audit records `Permit + Conflict/NotExecuted`, **never** `Applied`.
- On Deny, tests verify zero unauthorized DB updates/outbox/jobs/files/emails occurred.

### Monitoring anomalous signals

- Actor repeatedly sending `isAdmin`, `ownerId`, or `tenantId` in content PATCHes.
- GraphQL queries repeatedly asking for unauthorized `internalNotes`.
- A user generating high `FIELD_READ_DENY` counts across unrelated resources.
- Responses containing a newly added field missing from the field catalog.
- Exports outputting more columns than the approved schema.
- Cache hits returning restricted fields to the wrong actor/tenant.
- APIs returning 403 while DB/outbox still recorded modifications.

## 32. Read/write property test matrix

Fixtures:

```text
Tenant A:
  course-42: draft, owner An, editor Hoa, reviewer Binh, viewer Dung
  course-43: published, not shared with Dung
  enrollment-19: learner Lan, with private email and grade

Tenant B:
  course-99: private, owner Mai

Actors:
  An: owner course 42, active member tenant A
  Hoa: content_editor + relation editor course 42
  Binh: academic_reviewer + relation reviewer course 42
  Dung: viewer relation course 42, active member tenant A
  Minh: member only in tenant B
  revokedHoa: Hoa after editor relation revoked
```

### Read matrix

| Actor | Resource/field | Expected |
| --- | --- | --- |
| Dung | `course-42.title` | Permit |
| Dung | `course-42.internalNotes` | Deny/omit |
| Dung | `course-42.reviewScore` | Deny/omit |
| Hoa | `course-42.title` | Permit |
| Hoa | `course-42.ownerId` | May Permit per illustrative policy |
| Hoa | `course-42.internalNotes` | Deny |
| Binh | `course-42.internalNotes` | Permit |
| An | `course-42.internalNotes` | Permit |
| Dung | `course-43.title` | Per published visibility within tenant |
| Minh | `course-42.title` | Deny because no tenant A membership |
| Anonymous | Private API property | Return no private data |
| Dung | GraphQL alias of `internalNotes` | Deny |
| Dung | `sort=reviewScore` | Deny per query policy |
| Dung | CSV export column `internalNotes` | Deny/omit per export policy |

### Write matrix

| Actor | Action/payload | Expected |
| --- | --- | --- |
| Hoa | PATCH `title` on draft course-42 | Permit |
| Hoa | PATCH `description` on draft course-42 | Permit |
| Hoa | PATCH `internalNotes` | Deny |
| Hoa | PATCH `title+internalNotes` | Deny **entire request** |
| Hoa | PATCH `status=published` | 400/403, do not publish |
| Hoa | PATCH `ownerId=Hoa` | 400/403, owner unchanged |
| Hoa | PATCH `tenantId=B` | 400/403, tenant unchanged |
| Hoa | PATCH `role=admin` | 400/403, role not granted |
| Binh | PATCH `internalNotes` on draft | Permit per illustrative policy |
| Dung | PATCH `title` | Deny |
| Hoa | PATCH `title` on approved course | Deny per ABAC |
| Hoa | PATCH course-99 in tenant B | Deny |
| revokedHoa | PATCH `title` on course-42 | Deny |
| Worker | Payload contains `isAuthorized=true` | Must not self-authorize writes |
| Any actor | Unknown field `foo` or nested `settings.roles` | Reject |
| Any actor | PIP timeout | Do not write |
| Hoa | JSON Patch `move internalNotes→description` | Deny |
| Hoa | PUT replacing whole object, clearing ownerId | Deny/validation error |

**Include positive controls:** Hoa edits title legitimately, Binh edits internalNotes if policy permits, and Dung reads title; avoid letting all negative tests pass merely because the entire system errors out.

## 33. Vitest unit tests for field authorization

```ts
import { describe, expect, it } from "vitest";

const course: Course = {
  id: "course-42",
  tenantId: "tenant-A",
  ownerId: "An",
  title: "Programming Fundamentals",
  description: "Introduction",
  status: "draft",
  internalNotes: "Unpublished",
  reviewScore: 63,
  version: 9,
};

const editor: VerifiedCourseContext = {
  actorId: "Hoa",
  tenantId: "tenant-A",
  membershipRevision: 2,
  roles: new Set(["content_editor"]),
  relations: new Set(["editor"]),
  course,
};

const reviewer: VerifiedCourseContext = {
  ...editor,
  actorId: "Binh",
  roles: new Set(["academic_reviewer"]),
  relations: new Set(["reviewer"]),
};

const viewer: VerifiedCourseContext = {
  ...editor,
  actorId: "Dung",
  roles: new Set(["learner"]),
  relations: new Set(["viewer"]),
};

describe("Property-level API authorization", () => {
  it("allows viewer to read title but not internal notes", () => {
    expect(decideReadField(viewer, "title").effect).toBe("Permit");
    expect(decideReadField(viewer, "internalNotes").effect)
      .toBe("Deny");
  });

  it("allows editor title update but blocks internal notes", () => {
    expect(decideWritePatch(editor, ["title"]).effect)
      .toBe("Permit");
    expect(decideWritePatch(editor, ["internalNotes"]).effect)
      .toBe("Deny");
    expect(decideWritePatch(editor, [
      "title", "internalNotes",
    ]).effect).toBe("Deny");
  });

  it("permits authorized reviewer to update internal notes", () => {
    expect(decideWritePatch(reviewer, ["internalNotes"]).effect)
      .toBe("Permit");
  });

  it("rejects unapproved property in request parser", () => {
    const result = parseContentPatch({
      title: "Test",
      ownerId: "attacker",
    });
    expect(result.ok).toBe(false);
  });

  it("does not leak internal fields in viewer projection", () => {
    const response = projectCourse(
      viewer, ["id", "title", "description", "status"],
    );
    expect(response).toEqual({
      id: "course-42",
      title: "Programming Fundamentals",
      description: "Introduction",
      status: "draft",
    });
    expect(response).not.toHaveProperty("internalNotes");
  });

  it("rejects explicit forbidden field on read", () => {
    expect(projectCourse(viewer, ["title", "internalNotes"]))
      .toBeNull();
  });

  it("denies a field decision when tenant is mismatched", () => {
    const wrongTenant = { ...editor, tenantId: "tenant-B" };
    expect(decideReadField(wrongTenant, "title").effect)
      .toBe("Deny");
  });
});
```

These are **PDP/parser/projection unit tests**; they do not prove the handler invokes the right functions or that DAOs/workers are guarded. Integration, concurrency, and fault-injection tests are still required.

## 34. Supertest integration tests and no-side-effect checks

Express-style example with `supertest` and hypothetical test repositories. Tests were not executed against a live project in STEP 4.

```ts
import request from "supertest";
import { expect, it } from "vitest";

it("editor cannot mass-assign ownerId", async () => {
  const before = await testRepo.course("course-42");
  const eventsBefore = await testOutbox.courseEvents("course-42");

  const response = await request(testApp)
    .patch("/api/tenants/tenant-A/courses/course-42/content")
    .set("Authorization", "Bearer " + tokens.editorHoa)
    .send({
      title: "Different name",
      ownerId: "Hoa",
    });

  expect([400, 403]).toContain(response.status);
  expect(await testRepo.course("course-42")).toEqual(before);
  expect(await testOutbox.courseEvents("course-42"))
    .toEqual(eventsBefore);
});

it("viewer response excludes internalNotes", async () => {
  const response = await request(testApp)
    .get("/api/tenants/tenant-A/courses/course-42")
    .set("Authorization", "Bearer " + tokens.viewerDung);

  expect(response.status).toBe(200);
  expect(response.body).toHaveProperty("title");
  expect(response.body).not.toHaveProperty("internalNotes");
  expect(response.body).not.toHaveProperty("reviewScore");
});

it("mixed allowed and forbidden PATCH is atomic deny", async () => {
  const before = await testRepo.course("course-42");

  const response = await request(testApp)
    .patch("/api/tenants/tenant-A/courses/course-42/content")
    .set("Authorization", "Bearer " + tokens.editorHoa)
    .send({
      title: "Allowed",
      internalNotes: "Forbidden",
    });

  expect([400, 403]).toContain(response.status);
  expect(await testRepo.course("course-42")).toEqual(before);
});
```

Add assertions by action:

- Zero `CoursePublished` or `OwnershipChanged` events on unauthorized PATCH.
- Zero jobs, emails, export files, or webhooks generated by a Denied request.
- Zero cross-tenant data in error responses or GraphQL errors.
- Caches never serve `internalNotes` to a viewer after a reviewer views the same course.
- GraphQL aliases/fragments and nested `students.grade` must be tested separately.
- PUT/JSON Merge Patch/JSON Patch, if supported, must enforce matching policy semantics.
- Responses never leak via pagination/count/aggregate/ETag.

### Testing TOCTOU with a barrier

```text
A: editor PATCH title -> PDP Permit -> [barrier] -> write
B: owner revokes editor relation
A: resume
Expected: A gets Deny/Conflict, title/version/outbox unchanged
```

Use transaction hooks/barriers for repeatable reproduction. If the product's consistency contract allows non-instant revocation, tests must reflect the exact SLA and never make guarantees exceeding the infrastructure.

## 35. API review checklist and common mistakes

### Common mistakes

1. **"Having object read permission grants reading all fields."** — False; private fields need separate read policies.
2. **"Having object update permission allows editing all columns."** — False; DTO/property write allowlists are mandatory.
3. **"The frontend hid sensitive inputs."** — False; clients can still submit arbitrary fields.
4. **"The schema verified string type."** — Insufficient; type validation does not grant authorization.
5. **"JWT says tenant admin."** — Does not implicitly allow reading/writing every field in the tenant.
6. **"Owners can do anything."** — Does not grant export, publish, tenant changes, or secret access.
7. **"Filtering responses in React is enough."** — False; raw fields already left the server.
8. **"JSON Patch only edits fields named in the body."** — Must validate op/path/from and nested effects.
9. **"PUT omitting ownerId means clearing owner."** — Disallowed unless the actor holds governance permission.
10. **"GraphQL introspection is disabled."** — Field resolvers must still be protected.
11. **"CSV export reuses the GET DTO."** — Insufficient if export action/field scope differs.
12. **"Caching by courseId is fine."** — Can leak a reviewer's response to a viewer.
13. **"RLS protects the entire table."** — RLS restricts rows, not columns/fields.
14. **"Returning 403 is enough."** — Not if the DB/job executed before Deny.
15. **"Just ignore unknown fields."** — Can mask security bugs; sensitive writes should reject per contract.
16. **"Return Permit on policy timeout to avoid disruption."** — Fail open.
17. **"Check role once before the transaction."** — TOCTOU after role/relation revocation.
18. **"New entity columns auto-expose via serializer."** — New fields require classification/review.

### Pull request checklist

- [ ] API action, resource tenant, and actor are verified on the backend.
- [ ] Field catalog assigns read/write classifications; unknown fields never default-Permit.
- [ ] Request parser uses command-specific allowlists, blocking mass assignment.
- [ ] Nested objects, arrays, JSON Patch/merge/PUT have explicit semantics and guards.
- [ ] Read responses are built via explicit projections, never spreading DB entities.
- [ ] Sparse fieldsets/GraphQL/expand/search/filter/sort cannot bypass field policies.
- [ ] Export/download/worker/WebSocket/CLI enforce equivalent field protections.
- [ ] Caches/SSR/CDN never leak fields across principals or tenants.
- [ ] Transaction guards check object/tenant/field/state and permission changes.
- [ ] Audits log field names/decisions/outcomes without logging raw secrets.
- [ ] Positive/negative, nested, tenant, fault, and concurrency tests are complete.
- [ ] Negative tests verify DB/outbox/queue/files remain **unchanged**.

## 36. Practice exercise

A learning platform has:

```text
Tenant A:
  course-42: draft
  owner: An
  editor: Hoa
  academic reviewer: Binh
  viewer: Dung

Tenant B:
  course-99: private
  owner: Mai

Properties:
  id, tenantId, ownerId, title, description, status,
  internalNotes, reviewScore, publishedAt
```

The system supports REST GET/PATCH/POST, GraphQL, CSV export, and a course-updating worker.

Requirements:

1. **Build a field catalog:** classify each property as public/tenant-visible/restricted/server-managed and define read/write policies.
2. **Build a permission matrix:** who may read or edit each field? Explain why owner and reviewer differ.
3. **Design PEP/PDP:** inputs include actor, action, resource, tenant, requested fields, ABAC context; outputs Deny/Permit and field projection.
4. **Fix GET endpoint:** remove raw entity serialization, return only permitted fields; handle unauthorized `fields=internalNotes`.
5. **Fix PATCH:** parser rejects unknown/privileged fields, evaluates full field set before write.
6. **Design CREATE:** tenant/owner/status assigned by server, authoritative parent collection, distrust body.
7. **Protect nested JSON:** role assignment in `settings.members[0].role` must not slip through permission to edit `settings.display`.
8. **Design JSON Patch:** inspect `replace/remove/move/copy`, especially `from=/internalNotes` to `/description`.
9. **Protect GraphQL:** test `internalNotes` alias, nested `students.grade`, fragments, and DataLoader caches.
10. **Protect query metadata:** have viewer request `sort=reviewScore` or `aggregate=avg(reviewScore)` and analyze inference risk.
11. **Design exports:** row/column scope, download permission, TTL, and avoiding sensitive log leaks.
12. **Write at least 15 tests:** read Deny, write Deny, atomic mixed PATCH, cross-tenant, unknown fields, GraphQL, cache, export, worker, PIP timeout, and TOCTOU.
13. **Design auditing:** log actor, tenant, object, action, requested/denied fields, policy version, decision/outcome, and trace ID.
14. **Add regression test:** a developer adds `reviewerPhone` to the entity without declaring a policy; the API must not automatically return that field.

### Self-assessment question

**Scenario:** Hoa is an editor permitted to edit course 42 content in tenant A. The backend checks `course:update_content` and executes `UPDATE courses SET ...req.body`. Hoa sends `{"title":"New","status":"published","ownerId":"Hoa"}`. The endpoint returns 200 and updates all three values.

**Answer:** This is **Broken Object Property Level Authorization** and **mass assignment**, potentially also causing workflow/function-level bypass. Permission to edit `title` does not allow changing `status` or `ownerId`. The PEP must use an **allowlist of editable fields only**, reject the entire payload containing invalid fields, evaluate property-level write policy and resource/tenant/ABAC, and execute transaction guards. `status` must go through publish workflow; `ownerId` must go through ownership transfer with dedicated permission. Regression tests check that status/owner remain unchanged and zero side effects occur after unauthorized requests.

## Key takeaways

**A property-level API check verifies read and write permissions for every attribute**, not merely the object as a whole or the endpoint name. A viewer allowed to read a course is not necessarily allowed to see `internalNotes`; an editor modifying `title` must not be allowed to change `tenantId`, `ownerId`, or `status`. **Read projections** block excessive data exposure; **write allowlists + field policies** block mass assignment. Both directions must be tested separately.

To enforce properly, the backend must combine **subject–action–resource–context**, tenant-scoped membership/roles, ownership/assignments/ReBAC, state-based ABAC, PIP/PDP/PEP, and a policy catalog. REST, GraphQL, JSON Patch, nested resources, list/search, exports, caches, and workers must all apply equivalent rules. **Without a trusted Permit for object/action/property, never disclose or write the field**; transaction guards, fail-closed handling, audits, and **no-side-effect** tests provide proof of effective protection.
