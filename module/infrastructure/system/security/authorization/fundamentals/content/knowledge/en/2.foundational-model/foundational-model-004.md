# Action in Authorization Models

## Learning Objectives

In an authorization system, the question “what is this user allowed to do?” can be answered accurately only when the system clearly defines **actions**. On the same document, one person may be allowed to view but not edit; edit a draft but not publish; download a single file but not export the entire dataset. **An action is the specific operation a subject requests to perform on a resource**, typically represented by a standardized name shared between the application and authorization policies.

After this lesson, you will be able to:

1. Identify an action and distinguish it from subject, resource, context, role, and permission.
2. Choose appropriate action granularity and naming conventions aligned with business semantics.
3. Map HTTP operations, UI interactions, background jobs, and internal APIs to consistent actions.
4. Evaluate actions alongside RBAC, ABAC, object-level, and tenant constraints.
5. Implement server-side action checks, auditing, and tests to prevent privilege escalation.

## 1. Where Does Action Fit in an Authorization Decision?

The foundational model can describe an authorization request as follows:

```text
authorize(subject, action, resource, context) -> Permit | Deny
```

| Component | Question | Example |
| --- | --- | --- |
| **Subject** | Who is requesting? | Learner `u-12`, administrator `u-20`, service account `svc-report` |
| **Action** | What operation do they want to perform? | `course:read`, `course:update`, `course:publish` |
| **Resource** | On which object? | Course `course-42` belonging to tenant A |
| **Context** | Under what conditions? | Course in `draft` state, MFA-verified session, request timestamp |
| **Decision** | Is it permitted? | `Permit` or `Deny` |

Example: instructor An requests `course:update` on `course-42`. If An holds the instructor role in tenant A, the course belongs to tenant A, An is the owner, and the course is a draft, policy may allow it. For **the same An and the same course**, the action `course:publish` may still be denied because publishing requires a separate permission or approval workflow.

That difference shows that action is an independent dimension of the decision—it cannot be inferred merely from a user being logged in or holding a broad role.

### Distinguishing from Commonly Confused Concepts

| Concept | Meaning | Relationship to Action |
| --- | --- | --- |
| **Authentication** | Verifies the subject's identity | Authentication answers “who?”; it does not grant permission to act |
| **Role** | Group of responsibilities or capabilities, e.g., `editor` | A role may be assigned multiple actions within a specific scope |
| **Permission** | Granted authorization, often pairing an action with a resource type/scope | E.g., `course:update` on one's own courses |
| **Resource** | The target object affected | `update` is meaningless without knowing what is being updated |
| **Context** | Additional conditions during evaluation | `course:publish` may be valid only when status is `approved` |
| **Access control** | Mechanisms forcing decisions to be enforced | Server/API must block if the action is not permitted |

**Action describes the requested operation; permission describes whether a subject is allowed to perform that operation within a given scope.** For instance, `document:delete` is an action name; the right to delete documents belonging to tenant A is a scoped permission.

## 2. One Resource Has Multiple Distinct Actions

Take a document object in a learning platform as an example:

| Action | Business Meaning | Impact or Risk to Note |
| --- | --- | --- |
| `document:list` | List visible documents | Can leak document existence, titles, or counts |
| `document:read` | Read a specific document | Content leakage if object-level checks fail |
| `document:create` | Create a document in a workspace | Must verify tenant and permitted creation location |
| `document:update` | Edit allowed content or attributes | Must check owner, status, and editable fields |
| `document:comment` | Comment without altering original content | May be granted more broadly than edit permission |
| `document:publish` | Transition document to published state | Affects visibility and approval workflow |
| `document:share` | Grant view or collaboration access to others | Expands who can access; must constrain sharing scope |
| `document:export` | Export or download one or more documents in another format | Can exceed per-document viewing limits, especially for bulk exports |
| `document:delete` | Delete a document | Destructive; may require retention checks and recovery handling |

You can add `document:restore`, `document:archive`, `document:transfer_ownership`, or `document:approve` if the domain distinguishes those capabilities. There is no single standard action set for every system: actions must reflect **the meaning and consequences of real operations**.

In particular, never assume:

- Having `read` implies `export`; bulk export may require stricter policies.
- Having `update` implies `publish`; publishing may require approval.
- Having `create` implies `delete` across all objects of the same type.
- Having `share` implies `assign_role` or `grant_admin`; granting administrative roles is a distinct sensitive action.
- Having `list` implies `read` for every item in the list; rather, list results must be filtered by policy.

A policy may define subsumption relationships between actions, but such relationships must be **explicitly declared**, never inferred from names alone.

## 3. Action Granularity: How Broad Is Enough?

If actions are defined too broadly—such as `manage`—grantees easily gain unintended capabilities. If split too finely per button or per endpoint, policies become hard to read, audit, and keep consistent.

Choose granularity based on **real differences in authority, sensitivity, and business impact**.

| Level | Example | When Appropriate? |
| --- | --- | --- |
| Too broad | `course:manage` covering edit, delete, publish, grant roles | Often makes least privilege difficult to enforce |
| By business capability | `course:read`, `course:update`, `course:publish`, `course:delete` | Good starting point for most APIs |
| By sensitive operation | `course:update_content`, `course:change_visibility`, `course:transfer_owner` | Reasonable when operations have different conditions or user groups |
| Tied to implementation | `click-save-button`, `call-controller-v2` | Couples policies to UI or code structure; hard to reuse |

### How to Decide Whether to Split an Action

Ask:

1. Could the two operations be granted to **different groups of people**?
2. Does one operation carry more sensitive consequences, such as publishing, deleting, transferring ownership, or granting permissions to others?
3. Do the two operations require different **approval or contextual conditions**?
4. Do we need separate metrics, auditing, or revocation for one operation?

If the answer is “yes”, consider a separate action. If operations only differ in how users enter data while representing the same business permission, they can share an action.

For example, editing a title and description may both be `course:update`, whereas moving a course from `draft` to `published` should be `course:publish`. If you check only `course:update` on every `PATCH`, an attacker might include `status: published` in the body to bypass the publishing workflow. Therefore, **actions must be paired with validation of writable fields and valid state transitions**.

## 4. Naming Conventions and Action Catalogs

For many systems, a manageable format is `resource:verb`:

```text
course:read
course:create
course:update
course:publish
course:delete
enrollment:approve
user:invite
membership:assign_role
report:export
```

This convention is simply a design choice; some systems use `read:course`, `courses.publish`, enums, or action IDs. What matters is **consistency and documentation explaining business meaning**.

A useful action catalog should include:

| Field | Example |
| --- | --- |
| Action name | `course:publish` |
| Meaning | Transition an eligible course to published state |
| Resource type | `course` |
| Scope | Courses within a tenant where the subject holds appropriate membership |
| Policy conditions | `publisher` role, `approved` status |
| Enforcement points | Publish API, publish command in service, background job if any |
| Audit | Who published, which course, which tenant, result, timestamp |

In code, manage action names through a predefined set rather than concatenating arbitrary strings in multiple places:

```ts
const ACTION = {
  COURSE_READ: "course:read",
  COURSE_UPDATE: "course:update",
  COURSE_PUBLISH: "course:publish",
  COURSE_DELETE: "course:delete",
  REPORT_EXPORT: "report:export",
  MEMBERSHIP_ASSIGN_ROLE: "membership:assign_role",
} as const;

type Action = (typeof ACTION)[keyof typeof ACTION];
```

When adding or renaming an action, synchronously update policies, enforcement points, tests, authorization docs, and relevant audit records. Renaming an action while missing one endpoint can cause that endpoint to deny erroneously, or worse, fall through to an overly broad check.

Patterns like `course:*` or `*` can help administration, but require strict usage policies. A wildcard covering `delete`, `publish`, and `assign_role` typically violates least privilege if granted to ordinary roles.

## 5. Business Actions Are Not HTTP Methods

**HTTP methods express protocol operations**, whereas actions express **business authorization semantics**. They relate, but do not map 1:1.

| Endpoint Example | HTTP Method | Applicable Business Action |
| --- | --- | --- |
| `GET /courses` | GET | `course:list` |
| `GET /courses/{id}` | GET | `course:read` |
| `PATCH /courses/{id}` | PATCH | `course:update` |
| `POST /courses/{id}/publish` | POST | `course:publish` |
| `POST /reports/export` | POST | `report:export` |
| `POST /members/{id}/roles` | POST | `membership:assign_role` |
| `DELETE /courses/{id}` | DELETE | `course:delete` |

`POST` might create, confirm, grant permissions, export a report, or run a workflow: the same HTTP method, different actions. Conversely, `report:export` might be triggered via HTTP, a background job, or an internal CLI: **policies must still check the same business permission**, based on the requester's actual identity or the service account's explicit permissions.

### Actions in GraphQL, WebSockets, and Background Jobs

- **GraphQL:** Calling something a `query` does not guarantee it is read-only; each field/resolver and resource must map to an appropriate action. A mutation may require multiple actions across affected objects.
- **WebSocket:** Checking permissions only on connect is insufficient if the user can send various commands later; verify actions on every sensitive event or subscription.
- **Background jobs:** Not every job should be treated as admin. Determine whether the job acts on behalf of a user, a tenant, or under a service account's own permissions; check the exact action and assigned scope.
- **Listing and searching:** `list` or `search` is typically enforced via a query that **filters all results** by permission scope, rather than running only a single boolean check before returning a dataset.

### Who Determines the Requested Action?

The action should come from the **trusted server execution path**. For example, the `publishCourse` handler must know it protects `course:publish`; do not trust a client-sent `action=course:read` parameter to skip publishing checks.

The client may ask the server whether an action is permitted in order to render the UI, but **the server must re-evaluate when the action actually runs**. Permissions can change between page load and button click.

## 6. Evaluating Actions Alongside RBAC, ABAC, and Tenant

Authorization decisions should not reduce to `role -> allowed actions`; for permissions on specific resources, multiple conditions are usually required:

```text
Permit(subject, action, resource, context) when:
  subject belongs to same tenant as resource
  AND subject is granted this action in the tenant
  AND object, status, owner, context conditions are satisfied
Otherwise: Deny
```

Example policy for a course platform:

| Action | Roles That May Be Considered | Required Additional Conditions |
| --- | --- | --- |
| `course:read` | `viewer`, `editor`, `publisher` | Same tenant; course public in tenant or user holds appropriate viewing relationship |
| `course:update` | `editor` | Same tenant; owns course; `draft` status |
| `course:publish` | `publisher` | Same tenant; `approved` status; valid approval conditions |
| `course:delete` | `tenant_admin` | Same tenant; complies with retention policy and allowed status |
| `membership:assign_role` | `tenant_admin` | Only within administered tenant; cannot self-grant global role or role above delegated authority |

These actions are **illustrative conventions for this example**, not a default policy for every platform.

### RBAC Identifies Which Roles Hold Which Actions

RBAC maps roles to permissions, such as `editor` holding `course:update`. However, roles must be scoped properly: an `editor` in tenant A does not mean permission to edit courses in tenant B. Even within tenant A, `course:update` may permit editing only courses owned by that user.

### ABAC Adds Attribute-Based Conditions

ABAC can check `resource.status == "draft"`, `subject.department`, data classification level, approval status, or strong-authentication context. A sensitive action like `membership:assign_role` might require a session recently re-authenticated with MFA. These attributes must come from trusted sources, not client-asserted `role`, `tenantId`, or `status` values.

### Object-Level Permissions Enforce Specific Boundaries

For `document:read`, a single tenant may contain owner-only documents, group-shared documents, and documents readable by all members. The list of actions assigned to a role is only part of the check; the system must also verify **the subject's relationship to that exact resource**. Omitting this check can lead to Broken Object Level Authorization (BOLA/IDOR).

## 7. Integrating Actions into Server Enforcement

A useful design separates **policy evaluation** from **outcome enforcement**:

```mermaid
flowchart TD
    A[User or service requests operation] --> B[Server authenticates subject]
    B --> C[Handler assigns business action]
    C --> D[Read trusted resource and context]
    D --> E[PDP: evaluate subject/action/resource/context]
    E -->|Permit| F[PEP allows controlled execution]
    E -->|Deny or policy error| G[PEP denies]
    F --> H[Apply write constraints and audit]
    G --> I[Appropriate response and audit]
```

The **PDP** (Policy Decision Point) returns the authorization decision. The **PEP** (Policy Enforcement Point) sits on the mandatory execution path of the operation: it ensures a `Deny` decision actually blocks access. Both responsibilities may live in the same service or in separate components.

Below is a TypeScript example illustrating `course:update` and `course:publish` separately:

```ts
type CourseAction = "course:update" | "course:publish";
type CourseRole = "viewer" | "editor" | "publisher";

type Subject = {
  id: string;
  tenantId: string;                 // Membership verified on backend.
  roles: ReadonlySet<CourseRole>;    // Loaded from trusted source.
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  version: number;
};

// PDP: action has business semantics independent of HTTP method.
function isAllowed(
  subject: Subject,
  action: CourseAction,
  course: Course,
): boolean {
  if (subject.tenantId !== course.tenantId) return false;

  switch (action) {
    case "course:update":
      return subject.roles.has("editor")
        && subject.id === course.ownerId
        && course.status === "draft";

    case "course:publish":
      return subject.roles.has("publisher")
        && course.status === "approved";

    default:
      return false; // Do not grant permission for undefined actions.
  }
}

// PEP: publish handler assigns the exact action itself, never trusting body action.
async function publishCourse(req: RequestContext, res: ResponseContext) {
  const subject = req.authenticatedSubject;
  const course = await courseRepository.findById(req.params.id);

  // Prevent resources from other tenants from leaking through the endpoint.
  if (!course || course.tenantId !== subject.tenantId) {
    return res.sendStatus(404);
  }

  if (!isAllowed(subject, "course:publish", course)) {
    await audit(subject, "course:publish", course.id, "deny");
    return res.sendStatus(403);
  }

  // Enforce state transition by version/conditions inside a transaction.
  const published = await courseRepository.publishIfApproved({
    courseId: course.id,
    tenantId: subject.tenantId,
    expectedVersion: course.version,
    actorId: subject.id,
  });
  if (!published) return res.sendStatus(409);

  await audit(subject, "course:publish", course.id, "permit");
  return res.sendStatus(204);
}
```

The `RequestContext`, `ResponseContext`, repository, and `audit` types are illustrative interfaces, not a standalone runnable library. In a real application, `publishIfApproved` must enforce tenant, status, and version conditions during the write/transaction so the resource cannot change between check and write (*time of check/time of use*); depending on requirements, you may also need to re-check permission validity and policy version when the transaction commits.

Key points to note:

- **Action is a server-side constant:** `"course:publish"` is bound to the publish branch. Clients cannot change it to `course:update` to bypass conditions.
- **Role and tenant are trusted data:** tokens or sessions must be verified, and memberships may need reloading upon permission revocation.
- **Action does not replace resource verification:** you must verify the exact object, tenant, owner, status, and other conditions.
- **Deny must block before side effects:** never execute the state transition first and then return `403`.
- **Writes still need guards:** if an `approved` course transitions to another status, publishing must not proceed solely because `Permit` was returned earlier.

## 8. Common Mistakes When Designing Actions

### 8.1. Using One Action for Every “Edit” Operation

A `PATCH /courses/{id}` API accepts `title`, `status`, and `ownerId`, yet checks only `course:update`. Someone permitted to edit titles can self-publish or transfer ownership. Fix this by separating sensitive actions (`course:publish`, `course:transfer_owner`), validating payloads, and guarding state transitions in the service/database.

### 8.2. Checking Roles Without Knowing the Action

Scattered `if (isAdmin) allow` checks can accidentally give a `tenant_admin` unrestricted power to delete, export data, or grant higher roles. Define **specific actions** and the resource scope that role administers.

### 8.3. Treating Every `GET` as Equivalent Read Permission

`GET /reports/export?tenantId=B` might export thousands of records, whereas `GET /documents/{id}` views a single document. If both only check `read`, the system may bypass bulk-export restrictions. Map actions according to actual business semantics.

### 8.4. Checking Actions Only in the UI

The “Publish” button is hidden from unauthorized users, yet the API accepts direct calls. Actions are truly protected only when **the server verifies them** at the endpoint or service through which all calls must pass.

### 8.5. Checking Actions While Ignoring Tenant or Object

An `editor` in tenant A has `course:update` and guesses a course ID from tenant B. If checking `editor` suffices, they can modify an unauthorized object. Evaluate the full subject–action–resource–context and scope queries by tenant.

### 8.6. Missing Sensitive Actions in the Catalog

A “invite user” workflow might also assign an administrative role while checking only `user:invite`. If role assignment requires separate authorization, check `membership:assign_role` and restrict assignable roles. When an operation comprises multiple steps, it may require **multiple actions** or a higher-level action explicitly designed to encompass those steps.

### 8.7. Treating Policy Evaluation Errors as Allow

An unmatched action or unavailable policy engine that defaults to `Permit` causes privilege escalation. Design with **deny by default/fail closed** and explicit error handling; if `NotApplicable` or `Indeterminate` decisions exist, define how they combine into a safe enforcement decision.

## 9. Action Auditing and Policy Management

A stable action catalog keeps auditing consistent across interfaces. For critical actions, an audit record may include:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "actorId": "u-12",
  "tenantId": "tenant-A",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-42",
  "decision": "deny",
  "reasonCode": "COURSE_NOT_APPROVED",
  "policyVersion": "v3",
  "traceId": "req-abc123"
}
```

Timestamps and identifiers in this example are illustrative. Audit logs should be protected against unauthorized tampering and avoid containing tokens, passwords, or unnecessary personal data. When an action has multiple effects, clarify whether you are **logging the decision**, **the operation outcome**, or both: `Permit` does not guarantee the write succeeded; a transaction may hit a conflict and return `409`.

Adding a new action typically entails operational decisions: who may be granted the action, which policies permit it, whether approval or extra authentication is required, which endpoints use it, and what logs/alerts monitor abuse. These rules should be versioned, reviewed, and tested before rollout.

## 10. Testing Actions and Enforcement Points

To test properly, treat **action as a decision input** and verify **actual outcomes** after API execution.

Assume the policy from Section 6:

| Subject | Action | Resource/Context | Expected Outcome |
| --- | --- | --- | --- |
| Editor tenant A, owner | `course:update` | Course in tenant A, `draft` | `Permit` |
| Editor tenant A, owner | `course:publish` | Course in tenant A, `approved` | `Deny` (lacks `publisher` role) |
| Publisher tenant A | `course:publish` | Course in tenant A, `approved` | `Permit` |
| Publisher tenant A | `course:publish` | Course in tenant A, `draft` | `Deny` (invalid status) |
| Publisher tenant A | `course:publish` | Course in tenant B, `approved` | `Deny` (tenant mismatch) |
| Viewer tenant A | `course:update` | Course in tenant A, `draft` | `Deny` |
| Editor tenant A, non-owner | `course:update` | Course in tenant A, `draft` | `Deny` |
| Any user | Action not in catalog | Any course | `Deny` |

**Layer 1 — Decision testing (PDP).** Pass `subject/action/course` tuples to `isAllowed` and assert expected outcomes. Add cases for missing attributes, non-applicable policies, and revoked roles. If the language supports enums/unions, verify invalid actions are rejected at the system boundary.

**Layer 2 — Enforcement testing (PEP).** Send real HTTP requests to `POST /courses/{id}/publish` using a `viewer` or `editor` session, try resource IDs from another tenant, alter `action` in the body, and try publishing a `draft` course. Verify the request is denied, **database state remains unchanged**, and no side effects like publish notifications fire. Do not rely solely on HTTP status codes.

**Layer 3 — Alternative paths.** If publishing can also happen via WebSocket, GraphQL, background job, or internal service, verify that the `course:publish` policy applies consistently. Also test race conditions where status changes right before the write, and role/membership revocation when permissions are cached.

Example of a short integration test specification:

```text
Given: editor in tenant A, course-42 in tenant A in approved status
When:  POST /courses/course-42/publish with editor session
Then:  API returns appropriate denial response (e.g., 403)
And:   course-42 still has status = approved in the database
And:   no CoursePublished event is emitted

Given: publisher in tenant A, course-99 in tenant B
When:  POST /courses/course-99/publish with tenant A publisher session
Then:  API denies or conceals resource (e.g., 404)
And:   course-99 in tenant B remains unchanged
```

## 11. Applied Exercise

A platform has roles `student`, `teacher`, and `course_admin`. The system allows viewing courses, editing syllabi, submitting quizzes, grading, exporting gradebooks, and adding teachers to a course.

Complete these steps in order:

1. Propose an action catalog using `resource:verb` format. Clearly distinguish **submitting** (`submission:submit`) from **grading** (`submission:grade`), and **viewing grades** (`grade:read`) from **exporting gradebooks** (`grade:export`).
2. Write the subject–action–resource–context conditions for `submission:grade`: a teacher with grading permission in the **relevant course/tenant**, a recorded submission, and grades not yet locked.
3. Specify which endpoints require a PEP, including gradebook download APIs and background export jobs.
4. Write at least one allow test case and three deny test cases: wrong role, wrong course/tenant, and invalid state. Every case must verify that denied operations **do not modify data**.

Self-check hint: if a teacher can grade submissions in course A yet edit or export grades for course B simply by swapping IDs, your action model or enforcement layer is missing resource-level bindings.

## Key Takeaways

**Action is the “what to do” in the subject–action–resource–context quad.** For accurate authorization, actions must carry clear business semantics, match risk granularity, and bind to specific resources. RBAC indicates which roles may request an action; ABAC, object-level permissions, and tenant boundaries determine additional case-specific constraints. Only when the server enforces `Permit/Deny` decisions, manages policies, and audits actions does the system truly control access.