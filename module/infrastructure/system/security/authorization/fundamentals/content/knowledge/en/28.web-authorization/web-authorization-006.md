# Form Action Authorization: Access Control on Web Form Submissions

## Learning Objectives

When a user clicks **Save**, **Submit for Review**, **Approve**, or **Delete** on a web page, the browser typically sends an HTML form (*HTML form*) or an equivalent JavaScript-generated request. The HTML `action` attribute specifies the **target URL**, and `method` specifies the **HTTP method**. Neither attribute proves the sender **is authorized to perform the business action**.

**Form action authorization** is the server's verification of **which subject is allowed to execute which action, on which object, in which context**, whenever a form is submitted. A hidden button, hidden input, obscure action URL, valid CSRF token, or browser-side validation can never serve as an authorization decision.

This lesson belongs to the **Web authorization** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its content aligns with module objectives: distinguishing **authentication** from authorization by **subject–action–resource–context**, practicing RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy governance, auditing, and testing access control flaws.

After completing this lesson, you will be able to:

1. Distinguish an **HTML form action** from a **canonical business action** and an authorization decision.
2. Design server-side PEP/PDP/PIP for create, update, approve, reject, delete, and upload forms.
3. Explain why **authentication, authorization, CSRF, and validation** are related controls that **do not replace each other**.
4. Prevent abuse of `formaction`, `formmethod`, hidden inputs, `intent`, method overrides, mass assignment, and nested object IDs.
5. Apply RBAC/ABAC, ownership/ReBAC, and tenant isolation on every form submission.
6. Maintain permission checks up to the **commit point** via transaction guards, versions, idempotency, and fail-closed behavior.
7. Test UI flows and direct HTTP requests, distinguishing denial responses from **genuinely having zero side effects**.

## 1. What Is a Form Action, and What Is Authorization?

A typical HTML form:

```html
<form action="/courses/course-42/content" method="post">
  <label>
    Title
    <input name="title" value="Introduction to Programming">
  </label>
  <button type="submit">Save Draft</button>
</form>
```

Upon clicking submit, the browser sends the form data to the path in `action` using the declared `method`. **HTML has no idea whether the user is permitted to update the course.**

```text
<form action="...">    -> Specifies where to send the request
method="post"          -> Specifies the HTTP method
<button>               -> Mechanism triggering submission
<input name="title">    -> Client/browser-supplied data

Server:
  authentication      -> Who is calling?
  authorization       -> Permitted for course:update_content on course-42?
  validation          -> Does title satisfy type, length, business rules?
  execution guard     -> Are permissions, state, and version still valid at commit?
```

A client can bypass the form and send HTTP requests directly with testing tools, scripts, or custom software. Hence the **only trustworthy place to enforce permissions is the backend**, not the HTML interface.

### Vulnerability Example

A student can open the course info page and does not see an "Approve" button. However, the student discovers the endpoint:

```http
POST /api/tenants/tenant-A/courses/course-42/publication-requests/review-77/approve
Cookie: session=<student-session>
```

If the server only checks that the user is logged in and updates `status="approved"`, that is **Broken Function Level Authorization (BFLA)** despite the button being absent from the UI.

## 2. Running Scenario: Course Editing and Publication Approval

Consider tenant A:

```text
course-42:
  tenantId = tenant-A
  status = draft
  version = 12

An:
  editor assigned to course-42

Bình:
  academic_reviewer assigned to course-42

Dũng:
  viewer of course-42, no edit/approve permissions

publication-request rev-77:
  courseId = course-42
  tenantId = tenant-A
  proposedBy = An
  status = pending
  courseVersionAtSubmission = 12
```

The system requires distinct operations:

| Form | Server canonical action | Permitted subject in example |
| --- | --- | --- |
| Save draft | `course:update_content` | Assigned editor, course still draft |
| Approve publication request | `course:approve_publication` | Valid reviewer, **different from proposer**, request pending |
| Reject publication request | `course:reject_publication` | Valid reviewer, request pending |
| Actual publication | `course:publish` | Publisher/worker per separate workflow and valid approval |

**Approval does not equal executing publication.** A form labeled "Approve" should not directly invoke `course:publish` unless that is genuinely the action permitted by policy and workflow design.

### Security Invariant

```text
If actor lacks a trustworthy Permit for canonical action
on verified resource/tenant/context:
  DO NOT modify course/proposal
  DO NOT emit business events/jobs/emails/files unlawfully
  DO NOT disclose out-of-scope data
```

An HTTP `403` returned **after** writing to the database violates this invariant.

## 3. Threat Model: What Users Can Tamper With

Data coming from a browser is **untrusted input** even if originally rendered by the server.

A user can:

- Use Developer Tools to enable `disabled` buttons or unhide `hidden` form sections.
- Change `action` to an admin endpoint; add `formaction` onto submit buttons.
- Change `method`, send `POST`/`PATCH` directly, or use method overrides.
- Modify hidden inputs `courseId`, `tenantId`, `ownerId`, `role`, `approvedBy`, `intent`.
- Inject properties absent from the UI such as `status=published` or `isAdmin=true`.
- Submit forms before client-side validation completes.
- Replay old requests after resource state changed or permissions were revoked.
- Swap object IDs to another user's course within the same tenant or another tenant.
- Send concurrent requests to exploit race conditions.
- Hit v1 endpoints, AJAX/JSON, GraphQL, or workers directly without going through UI.
- Abuse another user's cookies via CSRF if CSRF defenses are missing.
- Send form data intended for one action into another action's endpoint.

**The threat model does not consist only of unauthenticated attackers.** Low-privileged valid users are an essential testing source.

## 4. Authentication, Authorization, CSRF, and Validation: Four Distinct Questions

| Mechanism | Question answered | Does not replace |
| --- | --- | --- |
| **Authentication** | Who is making the request? | Which courses that person may edit |
| **Authorization** | Is the actor allowed this action on this resource/context? | Which page the form was submitted from |
| **CSRF protection** | Did an ambient-credential request (e.g. cookie) come from a valid origin/intent per CSRF rules? | Actor's business permissions |
| **Input validation** | Does data fit schema/bounds/semantics? | Actor's permission to update that data |

For instance, a POST with a **valid session, valid CSRF token, and valid title** must still be **Denied** if the actor is only a viewer.

Conversely, an editor permitted to edit a course must still clear CSRF protection if a cross-site request abuses their cookies. **Having permission does not make CSRF vanish.**

### Two Independent Tests

```text
Test A — Authorization:
  Dũng sends valid POST with Dũng's own CSRF token,
  but lacks course:update_content.
  -> Deny.

Test B — CSRF:
  An holds course:update_content,
  but cookie-based request lacks required CSRF proof.
  -> Reject.
```

Do not test only "missing CSRF token" and assume update permissions are protected.

## 5. Subject–Action–Resource–Context Model for Forms

For `POST /courses/course-42/content`:

```text
subject:
  actualActorId = user:An
  activeTenantMembership = tenant-A
  rolesAtTenant = [content_editor]
  courseRelation = editor

action:
  course:update_content (server-determined)

resource:
  id = course-42
  tenantId = tenant-A
  status = draft
  version = 12

context:
  requestedWriteFields = [title, description]
  requestAuthnFreshness = satisfied
  policyVersion = course-authz-v4
  serverTime = trusted clock
```

The PDP evaluates actor/action/resource/context; the PEP enforces the decision, not merely showing/hiding the form.

### For the Approval Form

```text
subject = user:Binh
action = course:approve_publication
resource = publication request rev-77, course-42, tenant-A
context:
  review status = pending
  proposedBy = user:An
  course status/version = matches proposal
  reviewer assignment active
  actor != proposedBy
```

If the client alters `proposedBy` in a hidden input from Bình to An, the PDP must still use the **value from the proposal store**.

## 6. RBAC, ABAC, ReBAC, Ownership, and Tenant All Participate

Account-wide `isLoggedIn()` or `hasRole("editor")` is insufficient.

| Policy layer | Illustration |
| --- | --- |
| RBAC | User holds `content_editor` or `academic_reviewer` in the right tenant |
| ReBAC/object relation | User is assigned `editor` or `reviewer` on **course-42** |
| ABAC | Course is `draft` to edit; review is `pending` to approve |
| Ownership | Owner holds **explicitly defined** rights on the course, not every right by default |
| Tenant isolation | Resource and membership belong to the same authoritative tenant |
| SoD | Proposer cannot self-approve their own proposal |
| Field-level | Edit title/description, never tenant/owner/status |
| Context | Session meets assurance level, token/approval valid, expiry and version |

### Tenant Admin Is Not Automatically Reviewer of All Courses

A tenant admin may manage memberships without being permitted to read internal notes or self-approve proposals if business policy forbids it. **Role names do not substitute for action-specific permissions.**

### BOLA Still Exists Within the Same Tenant

An's permission to edit course 42 does not grant editing course 43 even though both are in tenant A. Check editor/owner relations on the **target object**.

## 7. HTML Reflecting Permissions Is UX, Not Enforcement

The UI should help users see what they can do:

```html
<!-- Rendered only when server view model indicates saving is possible.
     Does not replace POST authorization. -->
<form action="/api/tenants/tenant-A/courses/course-42/content"
      method="post">
  <label for="title">Title</label>
  <input id="title" name="title" required maxlength="200">
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Save Draft</button>
</form>
```

Another app might keep the button disabled with a tooltip explaining why permission is missing. Both are **presentation**.

### Hidden/Disabled Does Not Protect Endpoints

```html
<button type="submit" disabled>Approve</button>
```

Users can remove `disabled` or craft direct requests. Even a page that **omits rendering the form entirely** remains vulnerable if the endpoint accepts unauthorized requests.

### Permission Snapshots Sent to Frontend Can Go Stale

An API might return `canApprove=true` so the UI shows the button, and then the reviewer is revoked. Upon submission, the backend must **re-evaluate** permissions at request time and before commit per consistency policy, never trusting UI snapshots.

## 8. `action`/`method` Attributes Are Not the Business Action's Identity

```html
<form action="/api/courses/course-42/approve" method="post">
  ...
</form>
```

`action` is an HTTP path, not a policy decision. A URL containing the word `approve` does not prove the caller holds `course:approve_publication`.

Distinguish:

```text
HTML form action URL:
  /api/tenants/A/courses/42/publication-requests/77/approve

Canonical business action:
  course:approve_publication

Trusted resource:
  proposal 77 -> course 42 -> tenant A

Actual actor:
  session principal, not hidden input

Enforcement:
  server route/domain service -> PEP/PDP -> guarded write
```

**The server maps routes/commands to canonical actions**, never trusting client-selected action names as proof.

### Endpoint Aliases and Legacy Routes

If `POST /v1/course/42/set-status` can also approve/publish, it must pass through the same domain guard as the new endpoint. Obscuring URLs, renaming buttons, or adding middleware only to v2 leaves alternate entry points exposed.

## 9. Multiple Submit Buttons, `formaction`, and `formmethod`

An HTML form can have multiple submit buttons:

```html
<form action="/courses/course-42/save" method="post">
  <input name="title" value="New Course">

  <button type="submit" name="intent" value="save">
    Save Draft
  </button>

  <button
    type="submit"
    name="intent"
    value="submit-review"
    formaction="/courses/course-42/submit-review"
    formmethod="post">
    Submit for Review
  </button>
</form>
```

`formaction`/`formmethod` on a submitter override the form's action/method. Clients can submit directly to **any known endpoint**, without needing a button at all.

### Server Rules

- `/save` must map to `course:update_content`.
- `/submit-review` must map to `course:request_publication_review`.
- Never process `intent=approve` on the save-draft endpoint to perform approval.
- If designing a single endpoint taking `intent`, accept only an **enum of defined commands** and evaluate authorization separately **for the exact selected command**, never treating intent as permission.
- The server never trusts `formaction`, `formmethod`, labels, or button order to prove actor authority.

### Common Pitfall

```ts
// WRONG: checks one "edit" permission then executes any intent.
if (await canEditCourse(actor, course)) {
  if (req.body.intent === "approve") {
    await approvePublication(course.id);
  } else {
    await updateDraft(course.id, req.body);
  }
}
```

If multiple business actions exist, each branch needs its **own canonical action and policy**; even better, use separate routes/commands for auditability and maintainability.

## 10. Hidden Inputs Do Not Prove Authority

A form may include:

```html
<input type="hidden" name="tenantId" value="tenant-A">
<input type="hidden" name="courseId" value="course-42">
<input type="hidden" name="ownerId" value="user-An">
<input type="hidden" name="role" value="academic_reviewer">
<input type="hidden" name="approved" value="true">
```

**All of these are client-modifiable.** Hidden means not normally displayed, not secret or signed.

| Input | May be used as | Must never be used as |
| --- | --- | --- |
| `courseId` | Selector to look up target object | Proof actor may edit object |
| `tenantId` | Requested tenant scope | Proof object belongs to that tenant |
| `ownerId` | Proposed data in transfer workflow | Current owner authority |
| `role` | Role choice proposed for assignment | Actor's current role |
| `approved` | Client display/intent data | Verified approval evidence |
| `userId` | Proposed target user | Actual actor identity |
| `_csrf` | Server-issued/verified CSRF proof | Permission on the course |
| `version` | Optimistic concurrency precondition | Authoritative DB version |

### Server Must Load Source Attributes from PIP

Never let hidden `ownerId`, `tenantId`, or `isAdmin` pass straight into the PDP as proof of user authority.

## 11. HTTP Semantics: GET Must Not Execute Sensitive Mutations

An HTML form uses `method="get"` or `method="post"`. Traditional HTML forms do not natively support all HTTP methods; apps use AJAX or method overrides for `PATCH/PUT/DELETE`.

**GET should only retrieve data, never cause sensitive business state changes.** For example:

```html
<!-- WRONG: visiting link or preview could trigger deletion. -->
<a href="/courses/course-42/delete?confirm=true">Delete Course</a>
```

A crawler, link preview, or browser prefetch can hit GET. CSRF protection is only part of the picture; the design must avoid using GET for deleting, granting roles, or approving.

### Illustrative Routes

| HTTP endpoint | Canonical action | Form/UX |
| --- | --- | --- |
| `GET /courses/42/edit` | `course:read_edit_form` or permission check to read form data | Render form with authorized fields |
| `POST /courses/42/content` | `course:update_content` | Save draft |
| `POST /courses/42/reviews/77/approve` | `course:approve_publication` | Approve |
| `POST /courses/42/reviews/77/reject` | `course:reject_publication` | Reject |
| `POST /courses/42/archive` | `course:archive` | Archive |
| `GET /courses/42` | `course:read` | Post-redirect page |

Methods/URLs help route and identify commands; permissions still evaluate actor/resource/context. **A POST is not inherently safer than GET without authorization/CSRF.**

## 12. Method Overrides and Unexpected Entry Points

Some frameworks support:

```http
POST /courses/course-42
Content-Type: application/x-www-form-urlencoded

_method=DELETE&reason=test
```

or the `X-HTTP-Method-Override` header. If authorization middleware inspects the method **before override** while the router executes `DELETE` **after override**, a bypass can occur.

### Invariants When Method Override Is Supported

1. Override rules apply at a controlled step before canonical action mapping.
2. Allow only specifically designed methods/routes; reject arbitrary overrides.
3. CSRF and authorization evaluate the **actual business action being executed**.
4. Never protect a POST route while leaving a DELETE alias unguarded.
5. Test POST, method overrides, AJAX PATCH/DELETE, and legacy routes directly.

If method override is unnecessary, **disable it** to reduce attack surface. Never rely on the UI omitting `_method` inputs.

## 13. Form Parsing, Validation, and Mass Assignment

With `application/x-www-form-urlencoded`, `multipart/form-data`, or JSON, the backend parser must specify precisely which properties an action may accept.

Example unauthorized payload:

```http
POST /api/tenants/tenant-A/courses/course-42/content
Content-Type: application/x-www-form-urlencoded

title=New+Course&status=published&ownerId=attacker
```

An editor allowed to change `title` cannot change `status` or `ownerId`. Never do:

```ts
// WRONG: writes every property present in the form.
await courseRepo.update(courseId, req.body);
```

### Per-Command DTO Allowlists

```text
course:update_content accepts:
  title?: string
  description?: string
  expectedVersion?: integer (concurrency precondition only)
  _csrf: token (handled by CSRF middleware, never written to domain)

course:approve_publication accepts:
  optional reviewer comment per policy
  _csrf: token
  never accepts approvedBy/role/tenant/status from client
```

Never use a blacklist trying to "strip a few dangerous fields"; newly added fields can accidentally become writable. Use **allowlists** and reject unknown fields on sensitive forms.

### Duplicate Parameters and Nested Keys

```text
role=viewer&role=admin
ownerId=An&ownerId=attacker
settings[roles][0]=admin
__proto__[isAdmin]=true
```

If validation reads the **first** value while the ORM writes the **last** value, or if a parser automatically expands nested objects, authorization/validation can inspect different data from what executes. Align parser semantics, reject duplicate keys when the schema forbids arrays, bound nesting depth/body size, and guard against prototype pollution when merging objects.

## 14. CSRF Defense Is Complementary, Not Authorization

When cookies attach automatically to requests, an external website can try to make an authorized user's browser send a state-changing request. **Cross-Site Request Forgery (CSRF)** must be mitigated for actions relying on ambient credentials.

Common controls, depending on architecture:

- Unpredictable anti-CSRF tokens bound to sessions, or properly implemented signed double-submit schemes.
- `Origin` and/or `Referer` verification against a trusted allowlist when appropriate.
- Session cookies with `Secure`, `HttpOnly`, and appropriate `SameSite`; never rely on SameSite alone when threat models demand defense-in-depth.
- Blocking state-changing GETs and inappropriate content-type/cross-origin flows.
- For AJAX, CSRF headers are accepted only when server-verified; mere header presence is not proof.
- Mind trusted subdomains, XSS, and browser compatibility; CSRF tokens do not stop same-origin XSS.

### Sample Form Pattern

```html
<form action="/courses/course-42/content" method="post">
  <input type="hidden" name="_csrf"
         value="SERVER_ISSUED_SESSION_TOKEN">
  <label for="course-title">Title</label>
  <input id="course-title" name="title">
  <button type="submit">Save</button>
</form>
```

`_csrf` must be validated by middleware as an anti-CSRF token; **it does not prove** the user is permitted to update the course.

### Independent Verification Sequence

```text
1. Verify session + CSRF proof.
2. Load resource/tenant/role/assignments from trusted sources.
3. PDP decides canonical action.
4. Validate fields and business state.
5. Domain transaction guard + commit.
```

Lookup and validation order may adjust for performance or anti-enumeration, yet **no branch may write or disclose unauthorized data**.

## 15. Creating Resources: Create Forms Need Permission on the Parent

For `POST /tenants/tenant-A/departments/department-2/courses`, the course does not exist yet, so ownership of the new course cannot be checked.

```text
Virtual resource/collection:
  tenant-A/department-2/courses

Canonical action:
  course:create

Policy:
  authenticated actor
  AND active membership in tenant-A
  AND actor holds course:create on department-2
  AND department-2 genuinely belongs to tenant-A
  AND input fields belong to create allowlist
  AND ownership/tenant/status assigned by server policy
```

Dangerous payload:

```json
{
  "title": "New Course",
  "tenantId": "tenant-B",
  "ownerId": "attacker",
  "status": "published"
}
```

If clients can choose an initial owner, require a dedicated **assign-owner action** or target-membership constraint; never assume every creator can pick any owner/tenant.

### Assigning Server Attributes After Parsing

```ts
// Illustrative idea: body has passed allowlist parsing.
const draft = {
  tenantId: verifiedParent.tenantId,
  departmentId: verifiedParent.id,
  ownerId: authenticatedActor.id,
  status: "draft" as const,
  title: parsed.title,
  description: parsed.description,
};
```

Never spread `req.body` after server-assigned fields, as that can overwrite `tenantId` and `ownerId`.

## 16. Nested Form Resources: Parent ID Does Not Grant Permission on Child Objects

A grading form:

```http
POST /tenants/tenant-A/courses/course-42/submissions/submission-19/review
```

The backend might check that the actor is a reviewer of course 42, while `submission-19` actually belongs to course 99. Trusting the URL's course ID creates BOLA/IDOR.

**Verify relationships from the source of truth:**

```text
submission.courseId == course.id
submission.tenantId == course.tenantId
course.tenantId == authorizedTenantId
actor holds review action on submission/course within scope
payload writes only review-permitted fields
```

Hidden `submissionId`, `studentId`, or `tenantId` remain target selectors, holding zero authority.

### Multi-Object Selection Forms

Checkboxes like `selectedIds[]=...` in bulk forms must be checked **for every object**, not just a sample item. Under all-or-nothing policy, an unauthorized item rolls back the whole batch; if partial results are supported, define and audit per item.

## 17. PIP/PDP/PEP/PAP in Form Flows

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Server route / PEP
    participant P as PIP / Repositories
    participant D as PDP
    participant DB as Transactional DB
    B->>R: POST form action + session + CSRF
    R->>R: Authn + CSRF + strict parsing
    R->>P: Load course, request, membership, relations
    P-->>R: Trusted attributes
    R->>D: Decide canonical action
    D-->>R: Permit / Deny / NotApplicable / Indeterminate
    alt Valid Permit
        R->>DB: Recheck guards + commit + outbox
        DB-->>R: Applied / Conflict
    else No Permit
        R-->>B: Deny, no business side effects
    end
    R-->>B: Result / safe redirect
```

- **PIP (Policy Information Point):** supplies roles, memberships, owners, assignments, tenants, states, approvals, and versions from the backend.
- **PDP (Policy Decision Point):** decides on the server-determined action for the exact object/context.
- **PEP (Policy Enforcement Point):** enforces Deny/Permit at routes/domain services and blocks side effects.
- **PAP (Policy Administration Point):** manages action catalogs, role permissions, SoD, workflow rules, and versions/rollbacks.

A framework having only `requireLogin` middleware does not ensure a PEP exists for each business action.

## 18. TypeScript: Data Contracts Used in Examples

The following uses TypeScript styled after a hypothetical HTTP server and repositories. **This is teaching code**: interfaces such as `courseRepo`, `authn`, `approvalRepo`, and `tx` must be implemented in a real framework and do not run out of the box if copied verbatim.

### Principal, Course, and Publication Request

```ts
type Role =
  | "viewer"
  | "content_editor"
  | "academic_reviewer"
  | "publisher";

type CourseRelation = "viewer" | "editor" | "reviewer";

type VerifiedIdentity = {
  userId: string; // From authentication, never from req.body.
};

type Membership = {
  userId: string;
  tenantId: string;
  roles: readonly Role[];
  status: "active" | "suspended" | "revoked";
  revision: number;
  expiresAtMs: number | null;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "review_pending" | "approved" | "published";
  ownerId: string;
  title: string;
  description: string;
  version: number;
};

type PublicationRequest = {
  id: string;
  tenantId: string;
  courseId: string;
  proposedById: string;
  status: "pending" | "approved" | "rejected" | "revoked";
  courseVersionAtSubmission: number;
  revision: number;
  expiresAtMs: number | null;
};

type VerifiedContext = {
  actorId: string;
  tenantId: string;
  roles: ReadonlySet<Role>;
  relations: ReadonlySet<CourseRelation>;
  membershipRevision: number;
  course: Course;
  publicationRequest: PublicationRequest | null;
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

Note: types containing `Verified` express **trust-boundary contracts**, not automatic runtime verification. Never construct `VerifiedContext` by casting `req.body as VerifiedContext`.

## 19. PIP Resolver: Loading Tenant, Membership, and Relations from Trusted Sources

```ts
async function loadCourseContext(
  identity: VerifiedIdentity,
  requestedTenantId: string,
  courseId: string,
  requestId?: string,
): Promise<VerifiedContext | null> {
  const course: Course | null =
    await courseRepo.findById(courseId);

  if (!course || course.tenantId !== requestedTenantId) {
    return null;
  }

  const membership: Membership | null =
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

  const [relationRows, publicationRequest] = await Promise.all([
    relationRepo.activeForCourse({
      tenantId: course.tenantId,
      courseId: course.id,
      userId: identity.userId,
    }),
    requestId
      ? publicationRequestRepo.findById(requestId)
      : Promise.resolve(null),
  ]);

  const relations = new Set<CourseRelation>();
  for (const item of relationRows) {
    if (
      item.userId === identity.userId &&
      item.tenantId === course.tenantId &&
      item.courseId === course.id &&
      item.status === "active" &&
      (item.relation === "viewer" ||
        item.relation === "editor" ||
        item.relation === "reviewer")
    ) {
      relations.add(item.relation);
    }
  }

  if (
    requestId &&
    (!publicationRequest ||
      publicationRequest.id !== requestId ||
      publicationRequest.tenantId !== course.tenantId ||
      publicationRequest.courseId !== course.id)
  ) {
    return null;
  }

  return {
    actorId: identity.userId,
    tenantId: course.tenantId,
    roles: new Set(membership.roles),
    relations,
    membershipRevision: membership.revision,
    course,
    publicationRequest,
  };
}
```

Repository results must originate from trusted sources; PIP failure represents **inability to decide safely**, never default actor permissions. Fetching multiple sources via `Promise.all` can observe snapshots from slightly different instants: enforce **transaction/version guards** at commit time.

### Distinguishing Non-Existence from PIP Unavailability

A missing or out-of-scope course may return 404 per visibility policy. If the membership service times out, return an appropriate infrastructure error (e.g., 503), never treating the user as an admin.

## 20. PDP: Policy for Edit and Approval Operations

Under the illustrative policy:

- Edit draft: actor is owner or holds both role `content_editor` and relation `editor`; course is `draft`.
- Approve publication request: actor holds role `academic_reviewer` and relation `reviewer`; proposal is `pending`, course is `review_pending`, version matches, actor differs from proposer, and proposal is unexpired.
- Reject must also have its own action; never infer `approve` and `reject` share one permission.

```ts
function decideCourseFormAction(
  ctx: VerifiedContext,
  action:
    | "course:update_content"
    | "course:approve_publication"
    | "course:reject_publication",
  nowMs: number,
): Decision {
  if (ctx.tenantId !== ctx.course.tenantId) {
    return { effect: "Deny", reason: "TENANT_MISMATCH" };
  }

  if (action === "course:update_content") {
    const isOwner = ctx.course.ownerId === ctx.actorId;
    const assignedEditor =
      ctx.roles.has("content_editor") &&
      ctx.relations.has("editor");

    if (
      (isOwner || assignedEditor) &&
      ctx.course.status === "draft"
    ) return { effect: "Permit" };

    return { effect: "Deny", reason: "NOT_EDITOR_OR_DRAFT" };
  }

  const proposal = ctx.publicationRequest;
  if (
    !proposal ||
    proposal.tenantId !== ctx.course.tenantId ||
    proposal.courseId !== ctx.course.id ||
    proposal.status !== "pending" ||
    ctx.course.status !== "review_pending" ||
    ctx.course.version !== proposal.courseVersionAtSubmission ||
    (proposal.expiresAtMs !== null &&
      nowMs >= proposal.expiresAtMs)
  ) {
    return { effect: "Deny", reason: "REQUEST_NOT_APPLICABLE" };
  }

  if (
    !ctx.roles.has("academic_reviewer") ||
    !ctx.relations.has("reviewer") ||
    ctx.actorId === proposal.proposedById
  ) {
    return { effect: "Deny", reason: "REVIEWER_OR_SOD_DENIED" };
  }

  if (
    action === "course:approve_publication" ||
    action === "course:reject_publication"
  ) return { effect: "Permit" };

  return { effect: "Deny", reason: "UNKNOWN_ACTION" };
}
```

**This is an example policy.** One organization lets owners edit content yet forbids self-approving their own proposals; another requires two approvers or separates approval from execution. Define specific SoD and quorum rules in the PAP.

### Why Must `publicationRequest` Be Authoritative?

An `<input name="proposedById">` can be tampered with by the user. `proposedById` used for SoD verification must come from the **proposal stored in the workflow store**.

## 21. Parser: Strict Form Schema and Field Allowlist

Example parser handling `course:update_content` data; the CSRF token was already handled by middleware and is omitted from the domain model.

```ts
type ContentPatch = {
  title?: string;
  description?: string;
};

type Parsed =
  | { ok: true; patch: ContentPatch; expectedVersion: number }
  | { ok: false; reason: string };

function parseContentForm(input: unknown): Parsed {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    return { ok: false, reason: "BAD_FORM" };
  }

  const raw = input as Record<string, unknown>;
  const allowed = new Set([
    "title", "description", "expectedVersion",
  ]);

  if (Object.keys(raw).some(key => !allowed.has(key))) {
    return { ok: false, reason: "UNKNOWN_FIELD" };
  }

  if (
    (raw.title === undefined &&
      raw.description === undefined) ||
    (raw.title !== undefined &&
      (typeof raw.title !== "string" ||
        raw.title.length === 0 ||
        raw.title.length > 200)) ||
    (raw.description !== undefined &&
      (typeof raw.description !== "string" ||
        raw.description.length > 5000))
  ) {
    return { ok: false, reason: "BAD_CONTENT" };
  }

  // Form data arrives as strings; avoid Number(" ") becoming 0.
  if (
    typeof raw.expectedVersion !== "string" ||
    !/^(0|[1-9][0-9]*)$/.test(raw.expectedVersion)
  ) {
    return { ok: false, reason: "BAD_VERSION" };
  }

  const version = Number(raw.expectedVersion);
  if (!Number.isSafeInteger(version)) {
    return { ok: false, reason: "BAD_VERSION" };
  }

  return {
    ok: true,
    expectedVersion: version,
    patch: {
      ...(raw.title !== undefined
        ? { title: raw.title as string }
        : {}),
      ...(raw.description !== undefined
        ? { description: raw.description as string }
        : {}),
    },
  };
}
```

When HTML forms carry `_csrf` in the body, middleware must **read and verify the token, then forward a domain body stripped of transport fields**, or the parser must explicitly allow `_csrf` while never persisting it into the resource. Avoid letting the parser reject every valid request simply because the token remains in the body.

### Note on Duplicate Keys

This parser assumes the body has already been **normalized with duplicate-key controls** at the HTTP parsing layer. For `title=A&title=B`, some frameworks return an array or take only first/last. **Reject ambiguity** on scalar fields, cap body size, and handle multipart explicitly.

## 22. PEP Handler for the Save-Draft Form

```ts
async function saveDraftForm(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await authn.requireVerifiedUser(req);
  if (!actor) return res.sendStatus(401);

  // CSRF middleware has verified session-bound proof.
  // Body here has stripped _csrf and normalized scalar fields.
  const parsed = parseContentForm(req.domainFormBody);
  if (!parsed.ok) return res.sendStatus(400);

  let ctx: VerifiedContext | null;
  try {
    ctx = await loadCourseContext(
      actor, req.params.tenantId, req.params.courseId,
    );
  } catch {
    await auditAuthorizationUnavailable(req);
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideCourseFormAction(
    ctx, "course:update_content", Date.now(),
  );

  if (decision.effect !== "Permit") {
    await auditDenied(req, "course:update_content",
      decision.reason);
    return res.sendStatus(403);
  }

  if (parsed.expectedVersion !== ctx.course.version) {
    return res.sendStatus(409);
  }

  // Contract: domain service rechecks tenant, relation/role,
  // draft state, version, and field allowlist at commit time.
  const result = await courseService.updateDraftWithGuards({
    actorId: ctx.actorId,
    courseId: ctx.course.id,
    tenantId: ctx.tenantId,
    expectedCourseVersion: parsed.expectedVersion,
    expectedMembershipRevision: ctx.membershipRevision,
    requiredAction: "course:update_content",
    patch: parsed.patch,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "updated") return res.sendStatus(503);

  await auditApplied(req, "course:update_content", ctx.course.id);

  // Post/Redirect/Get for traditional forms.
  return res.redirect(303,
    "/tenants/" + encodeURIComponent(ctx.tenantId) +
    "/courses/" + encodeURIComponent(ctx.course.id));
}
```

Service, audit, and request-context functions are **illustrative interfaces**. Having a method named `updateDraftWithGuards` and passing versions **does not by itself prove a transaction is safe**. The implementation must genuinely check action, permissions, fields, and state at the write point per consistency contract.

### Redirects Do Not Replace Authorization

After a successful POST, `303 See Other` moves the browser to a GET and reduces accidental re-submissions on Refresh. The GET endpoint must still enforce read authorization; never let redirect responses leak out-of-scope data.

## 23. PEP for the Approval Form: Separate Action, Proposal Binding, and SoD

An approval form must never submit client-supplied `approvedById`/`role` or status as authority:

```html
<form
  action="/api/tenants/tenant-A/courses/course-42/publication-requests/rev-77/approve"
  method="post">
  <input type="hidden" name="_csrf"
         value="SERVER_ISSUED_TOKEN">
  <label for="comment">Approval Comment</label>
  <textarea id="comment" name="comment" maxlength="1000"></textarea>
  <button type="submit">Approve Request</button>
</form>
```

The server determines:

```text
actual approver = authenticated session
canonical action = course:approve_publication
proposal target = rev-77 from repository
course + tenant = source-of-truth
policy = reviewer + SoD + pending + version + TTL
```

### Illustrative Handler

```ts
async function approvePublicationForm(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await authn.requireVerifiedUser(req);
  if (!actor) return res.sendStatus(401);

  // CSRF/strict body parser middleware handles transport;
  // accepts comment per schema only, never approvedBy/status.
  const comment = parseApprovalComment(req.domainFormBody);
  if (!comment.ok) return res.sendStatus(400);

  let ctx: VerifiedContext | null;
  try {
    ctx = await loadCourseContext(
      actor,
      req.params.tenantId,
      req.params.courseId,
      req.params.reviewId,
    );
  } catch {
    await auditAuthorizationUnavailable(req);
    return res.sendStatus(503);
  }

  if (!ctx || !ctx.publicationRequest) {
    return res.sendStatus(404);
  }

  const decision = decideCourseFormAction(
    ctx, "course:approve_publication", Date.now(),
  );
  if (decision.effect !== "Permit") {
    await auditDenied(req, "course:approve_publication",
      decision.reason);
    return res.sendStatus(403);
  }

  // Must recheck role/reviewer relation, proposer != actor,
  // resource/tenant/status/expiry/version at commit.
  const result = await publicationService.approveWithGuards({
    approverId: ctx.actorId,
    tenantId: ctx.tenantId,
    courseId: ctx.course.id,
    reviewId: ctx.publicationRequest.id,
    expectedReviewRevision: ctx.publicationRequest.revision,
    expectedCourseVersion: ctx.course.version,
    requiredAction: "course:approve_publication",
    comment: comment.value,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "approved") return res.sendStatus(503);

  await auditApplied(req, "course:approve_publication",
    ctx.publicationRequest.id);
  return res.redirect(303,
    "/tenants/" + encodeURIComponent(ctx.tenantId) +
    "/courses/" + encodeURIComponent(ctx.course.id) +
    "/publication-requests");
}
```

**Approval does not equal publishing.** If a worker publishes after approval, the worker/domain service needs `course:publish` permission and checks that the approval remains valid within scope.

## 24. SQL and Transaction Guards: Preventing Stale Requests from Bypassing Permissions

A `POST` may Permit at time `t1` and be revoked at `t2` before writing at `t3`. This is **TOCTOU — time-of-check/time-of-use**.

### Guard for Editing a Draft

```sql
-- PostgreSQL-style: illustrates course-level conditions.
UPDATE courses AS c
SET title = :new_title,
    version = version + 1
WHERE c.tenant_id = :verified_tenant_id
  AND c.course_id = :course_id
  AND c.status = 'draft'
  AND c.version = :expected_version
RETURNING c.course_id, c.version;
```

This query **does not yet check** editor role, relation, membership, or field set. Never treat it as complete authorization simply because it checks tenant/status/version.

### Including Relevant Permissions at Write Time

```sql
-- Simplified example; real schema must bind
-- relation, expiry, role, and tenant properly.
UPDATE courses AS c
SET title = :new_title,
    version = version + 1
WHERE c.tenant_id = :verified_tenant_id
  AND c.course_id = :course_id
  AND c.status = 'draft'
  AND c.version = :expected_version
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = c.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
  )
  AND EXISTS (
    SELECT 1 FROM course_relations AS r
    WHERE r.tenant_id = c.tenant_id
      AND r.course_id = c.course_id
      AND r.user_id = :authenticated_actor_id
      AND r.relation = 'editor'
      AND r.status = 'active'
  );
```

If policy requires **both the `content_editor` role and the editor relation**, the illustrative SQL also needs the role check or an equivalent transaction guard. **Never silently relax policy** when translating PDP logic into SQL.

### Approval Transaction

```text
BEGIN TRANSACTION
  Lock publication request rev-77
  Lock course-42/approval state appropriately
  Load current authenticated reviewer membership and relation
  Check request/course/tenant, status pending/review_pending
  Check course version == request.courseVersionAtSubmission
  Check requester != approver, expiry/quorum/policy
  If not Permit: ROLLBACK
  Else:
    UPDATE publication request status=approved, revision+1
    INSERT immutable approval evidence
    INSERT matching audit/outbox event
COMMIT
```

If roles/memberships reside in a separate service from the DB, a single SQL transaction cannot lock them. Design **revocation consistency** via revisions/leases, rechecks, or equivalent architecture; never promise instant revocation if the system cannot support it.

## 25. CSRF Tokens, Form Replay, and Idempotency Differ

A **CSRF token** protects against one class of request forgery. By default it does not mean "this request executes only once." Browsers can double-click submit buttons, retry over flaky networks, or open multiple tabs.

### Business Examples Vulnerable to Replay

A `POST /courses/42/publish` form could:

- Enqueue duplicate publish jobs.
- Send duplicate emails.
- Deduct quotas multiple times.
- Create multiple approval records on repeated clicks.

### Control Mechanisms

1. **One-time workflow state:** `pending → approved` happens once per policy.
2. **Idempotency key** bound to session/actor, tenant, canonical action, resource, payload, or proposal version per contract.
3. **Database uniqueness/conditional updates:** prevent parallel double-submit processing.
4. **Transactional outbox:** side effects emit only after valid commits.
5. **Response replay policy:** identical keys and payloads may return the prior outcome, without letting another actor use the key to bypass read authorization.
6. **Client disabling button while sending:** reduces double-clicks, never replaces server guards.

```text
csrf proof:
  request came from an authorized context using the session

idempotency proof:
  same business operation does not execute twice

authorization proof:
  actor currently has permission for action/resource/context
```

These three proofs **are not interchangeable**.

## 26. Post/Redirect/Get and Post-Submit State

For traditional forms:

```text
Browser POST /content
  -> server authenticates + CSRF + authorizes + writes
  -> 303 See Other /courses/course-42
  -> Browser GET result page
```

Benefits: reduces re-submission on refresh, leaves a GET URL in history, cleaner UX. However:

- 303 does not replace idempotency/transaction guards.
- The post-redirect GET must enforce **its own read authorization**.
- Never let a client-selected `returnUrl` point to arbitrary external hosts; prevent **open redirects** and leaks.
- Flash messages/notifications must never expose sensitive form data.
- After a 403/409 POST error, never show a fake success banner.
- If a form carried secrets, never echo the entire body in query params after redirecting.

### Never Fake "Success" on the Client

If the server returns Deny/Conflict/timeout, the UI must not update local state as saved merely because the submit button was clicked. Optimistic UI must roll back or revalidate, especially on approve/delete.

## 27. Multi-Step Forms and Workflow Escalation

A wizard commonly has steps:

```text
Step 1: Enter course content
Step 2: Confirm details
Step 3: Submit for review
Step 4: Reviewer approves
Step 5: Publisher publishes
```

**Completing steps 1–2 in the UI does not prove permission to invoke steps 3–5.**

An attacker can POST straight to the final step or modify workflow status. The server must check:

- Is the actor permitted to execute the **current step's action**?
- Is the workflow in the right prior state for that action?
- Do proposal/approval, actor/tenant/resource bindings match?
- Did mandatory prior steps actually occur via trusted sources?
- Is Separation of Duties (maker ≠ checker) violated?
- Are deadlines/versions and policy migrations still valid?

### Never Trust Step Numbers from Forms

```html
<input type="hidden" name="currentStep" value="5">
```

That is display data, not **proof that step 4 was approved**. Retrieve authoritative workflow state from the server repository.

### Resume Links

A long/random wizard resume link may carry a state identifier; it does not grant permissions on the proposal. If using a bearer capability to resume, design a token with scope/TTL/revocation clearly distinct from ordinary resource IDs.

## 28. SSR, SPA, React Server Actions, and Non-HTML-Form Actions

Frameworks may call these "server actions," "form actions," "loaders/actions," "mutations," or "command handlers." **Framework terminology does not make permissions secure automatically.**

| Architecture | Points to protect |
| --- | --- |
| Server-rendered HTML | Form POST handler + session, CSRF, authorization |
| SPA fetch/AJAX | API mutation with actor/action/resource/tenant |
| React/Next server action | Request-callable function must enforce permissions itself |
| GraphQL mutation | Resolver/domain service guard, input allowlist |
| WebSocket command | Authorization per command, not only at connect |
| gRPC/RPC | Workload authn + user delegation + domain action |
| Background job | Actor/capability/approval still valid per policy |
| Legacy form endpoints | Must not bypass new action guards |

### Never Trust "Form Only Rendered for Admins"

Even when a server-rendered form action is omitted from a viewer's HTML, the endpoint can be called directly. Likewise, a server action imported only inside an admin component **does not prove every invocation of that function came from an admin**.

### Execution Trust Boundary

```text
UI/HTML/SPA:
  Displays actions based on permission snapshot for UX

Server route/function/domain service:
  Authentication + CSRF where applicable
  Trusted resource/tenant
  Canonical action
  Authorization + validation + execution guards
```

If an action handler accepts a user ID argument, never use that ID in place of `authenticatedSession.userId`.

## 29. File Uploads, Multipart Forms, and Large Form Payloads

Upload form:

```html
<form action="/courses/course-42/materials"
      method="post"
      enctype="multipart/form-data">
  <input type="file" name="material">
  <input type="hidden" name="_csrf" value="SERVER_TOKEN">
  <button type="submit">Upload Material</button>
</form>
```

The server must enforce:

1. Authentication + appropriate CSRF protection.
2. `course:upload_material` permission on the course in the right tenant.
3. Quotas, content type/actual content, size, filename, extension, and malware scanning per threat model.
4. For direct-to-storage uploads, **authorize before issuing the upload capability**, scoped to object key, method, and TTL.
5. Reject arbitrary client-specified `tenantId`, `storageKey`, and `ownerId`.
6. Keep uninspected/unapproved files quarantined rather than publishing automatically.
7. Bind metadata to the right resource/tenant in a transaction, cleaning up objects if the DB rolls back.
8. Audit actor and outcome without indiscriminately logging file contents.

### Resources Before and After Upload

To save resources, the server can check permissions **before buffering large bodies** if architecture permits. Still, after temporary upload, the **attach/publish** step into the course must check current resource/policy; an old upload token is not an unlimited publish license.

## 30. Bulk Forms: Per-Item and Whole-Operation Permissions

An admin form with checkboxes:

```html
<form action="/courses/bulk-archive" method="post">
  <input type="checkbox" name="courseIds" value="course-42">
  <input type="checkbox" name="courseIds" value="course-99">
  <button type="submit">Archive Selected</button>
</form>
```

If the actor can archive course 42 but lacks permission on course 99, the backend must check **every object ID**, never extending the first item's permission across the batch.

### Choosing Semantics

- **All-or-nothing:** if any item is Denied or invalid in state, archive none; use transactions or compensating mechanisms.
- **Per-item:** execute only valid items and return individual results; audit accurately without claiming overall "success" for denied items.

Never return 403 for the whole batch after having already archived a subset without a contract supporting partial results. Guard against item counts, duplicate IDs, object types, mixed tenants, and TOCTOU.

## 31. Browser Validation and Accessibility: Good UX Still Needs Server Validation

HTML attributes:

```html
<input name="title" required minlength="3" maxlength="200">
<input name="expectedVersion" type="hidden" value="12">
<button type="submit">Save</button>
```

guide the browser, yet users can send requests without a browser. The server enforces types, sizes, allowed fields, business constraints, and permissions.

### Providing Clear Denial Responses

- **401:** unauthenticated / expired session, re-authentication required.
- **403:** identified actor lacks permission for the action.
- **404:** conceals out-of-scope resources per policy.
- **409:** proposal/resource/version changed; reload required.
- **400/422:** malformed/invalid payload; per application contract.
- **503:** PIP/PDP unavailable, unable to verify permissions.

Messages must not disclose objects, owners, or other tenants' data. Never let users believe an item was "saved" when it was actually Denied.

### Accessibility in Form Actions

- Use real `<button type="submit">` elements for submissions.
- Associate labels and error messages with fields via `for`/`id` or `aria-describedby`.
- Manage focus and live regions sensibly on submission/validation errors.
- Disabled buttons are UX state with clear reasons when lacking permission; never enforcement.
- Confirmation dialogs for destructive actions never replace server checks.
- Avoid making users trigger unintended actions due to similarly named buttons or Enter submitting the wrong default button.

## 32. Caches, Sessions, Authorization Snapshots, and Policy Rollouts

An edit page might render at 10:00 while An has permission, and at 10:05 An is removed from the editor group. Having **previously viewed the form** cannot be used as proof of permission when submitting at 10:10.

### Sources of Stale State

- Permission flags in frontend stores/`localStorage`.
- Server-rendered HTML from a shared cache.
- JWTs carrying old roles without a revocation strategy.
- PDP decision caches omitting tenant/resource/action/version.
- Expired or revoked approvals/proposals.
- BFCached forms retaining stale hidden versions.
- Multiple tabs editing the same object with diverging versions.
- Policy rollouts leaving node A and node B on different rules.

### Rules

- Before state-changing actions, the backend uses currently effective authority/context per policy.
- Authorization cache keys include actor, tenant, action, resource, relevant context, and policy/relationship revisions as needed.
- Never share-cache HTML forms containing sensitive data across principals by common URL path.
- For state-sensitive forms, enforce optimistic version/concurrency guards and require reload on conflict.
- Define policy versions and handling of in-flight requests during policy changes.

**Knowing an old URL or keeping an old form open does not preserve revoked permissions.**

## 33. Fail Closed: Errors in Authority Sources Never Grant Write Access

Code patterns to avoid:

```ts
// WRONG: PIP timeout treated as permitted.
const allowed = await policyEngine.can(actor, action, resource)
  .catch(() => true);

// WRONG: only explicit Deny is blocked; undefined/NotApplicable proceeds.
if (decision?.effect !== "Deny") {
  await courseRepo.updateFromForm(req.body);
}

// WRONG: missing membership defaults to admin role.
const role = membership?.role ?? "admin";
```

Execute only when the PDP returns a **valid Permit** and all obligations/guards are satisfied.

| Scenario | Safe behavior |
| --- | --- |
| Unauthenticated | Do not process state changes |
| Missing/invalid CSRF proof | Reject if request falls in CSRF scope |
| Missing course/tenant binding | Never fall back to client fields |
| Revoked role/relation | Deny |
| Proposal already approved/rejected | Do not re-approve out of workflow |
| PIP/PDP timeout | Do not execute; appropriate infrastructure error |
| NotApplicable/Indeterminate | Never infer Permit |
| Unknown form action/field | Reject or Deny per contract |
| Version mismatch | Conflict; never overwrite |
| Mandatory audit obligation fails | Handle per policy; never claim success |
| Worker job lacks delegation | Never use service account rights to bypass |

Fail closed does not force every failure to return HTTP `403`; the essential guarantee is **zero unauthorized business side effects**.

## 34. Auditing Form Submissions and Separating Decisions from Outcomes

Audits should answer:

- Who **actually** submitted the form?
- What was the business action, regardless of route or form label?
- Which resource and tenant were verified?
- Which roles/relations/policy version applied?
- Which request/proposal/approval/version applied?
- Was the PDP Permit/Deny/Indeterminate or error?
- Was the transaction **Applied, Conflict, or NotExecuted**?
- Did a worker/delegate continue the operation?

Example:

```json
{
  "timestamp": "2026-11-28T10:30:00Z",
  "actorId": "user:An",
  "tenantId": "tenant-A",
  "action": "course:update_content",
  "resourceType": "course",
  "resourceId": "course-42",
  "requestedFields": ["title"],
  "resourceVersion": 12,
  "policyVersion": "course-authz-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "EDITOR_REVOKED_BEFORE_COMMIT",
  "traceId": "req-form-217"
}
```

**Permit at t1 does not guarantee Applied at t3.** Never log "Saved successfully" or send success emails when a transaction rolls back.

### Never Log Unnecessary Form Data

Never log raw CSRF tokens, session cookies, passwords, private notes, student submissions, or payment details. For sensitive fields, log field names and reason codes in general logs; keep before/after values only in controlled audit stores when required.

## 35. Test Matrix: Same Endpoint, Different Principals and Contexts

Fixtures:

```text
tenant A:
  course-42: draft, editor An, viewer Dũng
  course-43: review_pending, reviewer Bình
  publication request rev-77: course-43, proposedBy An, pending

tenant B:
  course-99: draft, editor Minh

Actors:
  An: content_editor tenant A, editor relation course-42
  Bình: academic_reviewer tenant A, reviewer relation course-43
  Dũng: viewer tenant A, no edit/review
  Minh: editor tenant B, no membership in A
  revokedAn: An after editor relation removed
```

### Authentication and Authorization Matrix

| Sender | Form/action | State or payload | Expected |
| --- | --- | --- | --- |
| An | Save course-42 | valid title, draft | Permit |
| Dũng | Save course-42 | Valid session and CSRF | Deny |
| Minh | Save course-42 | Holds editor role in tenant B | Deny |
| Anonymous | Save course-42 | Not logged in | 401 |
| An | Save course-99 | Tenant B course ID | Deny/404 |
| An | Save course-42 | `status=published` added to body | 400/403 |
| An | Save course-42 | `ownerId=An` added to body | 400/403 |
| An | Save course-42 | stale `expectedVersion` | 409 / no write |
| revokedAn | Save course-42 | Old form, old bookmark | Deny |
| Bình | Approve rev-77 | Right course/tenant, differs from proposer | Permit |
| An | Approve rev-77 | An is proposer | Deny |
| Dũng | Approve rev-77 | No reviewer role | Deny |
| Bình | Approve rev-77 | Wrong proposal ID/course | Deny |
| Bình | Approve rev-77 | Proposal already approved | Deny/Conflict |
| Bình | Approve rev-77 | Spoofed hidden `approvedBy` | Client ignored |
| An | POST override DELETE | Tries alternate route | Policy for real action blocks |
| An | Missing CSRF token | Cookie auth session | Reject per CSRF policy |
| Editor | PIP timeout | Cannot resolve membership | No write |
| Worker | Uses job `isAuthorized=true` | No delegation | Does not execute |
| Any user | GET delete course | State-changing GET | Zero mutations occur |

For every negative case, verify DB/outbox/jobs/emails/files are unchanged aside from valid Deny audits.

**No-side-effect assertion:** snapshot course, proposal, approval, outbox, queue, and test email sink before submitting the form; after receiving Deny/Conflict, compare snapshots to prove zero out-of-scope business operations committed. Writing a denial audit event is allowed, but no success events or background jobs capable of mutating state may be created. For asynchronous side effects, use test sinks and proper synchronization rather than merely querying the DB immediately after the HTTP response.

## 36. Vitest Unit Tests for PDP and Parser

Example using the functions from this lesson:

```ts
import { describe, expect, it } from "vitest";

const course: Course = {
  id: "course-42",
  tenantId: "tenant-A",
  status: "draft",
  ownerId: "owner-other",
  title: "Course",
  description: "Content",
  version: 12,
};

const editor: VerifiedContext = {
  actorId: "An",
  tenantId: "tenant-A",
  roles: new Set(["content_editor"]),
  relations: new Set(["editor"]),
  membershipRevision: 5,
  course,
  publicationRequest: null,
};

describe("Form action authorization", () => {
  it("permits editor to save draft", () => {
    expect(decideCourseFormAction(
      editor, "course:update_content", Date.now(),
    ).effect).toBe("Permit");
  });

  it("denies viewer even when form URL and CSRF are valid", () => {
    const viewer: VerifiedContext = {
      ...editor,
      actorId: "Dung",
      roles: new Set(["viewer"]),
      relations: new Set(["viewer"]),
    };

    expect(decideCourseFormAction(
      viewer, "course:update_content", Date.now(),
    ).effect).toBe("Deny");
  });

  it("denies editing a non-draft course", () => {
    const published: VerifiedContext = {
      ...editor,
      course: { ...course, status: "published" },
    };
    expect(decideCourseFormAction(
      published, "course:update_content", Date.now(),
    ).effect).toBe("Deny");
  });

  it("rejects hidden mass-assignment field", () => {
    const parsed = parseContentForm({
      title: "Valid",
      expectedVersion: "12",
      ownerId: "attacker",
    });
    expect(parsed.ok).toBe(false);
  });

  it("rejects ambiguous version and empty payload", () => {
    expect(parseContentForm({
      title: "OK",
      expectedVersion: "12.0",
    }).ok).toBe(false);

    expect(parseContentForm({
      expectedVersion: "12",
    }).ok).toBe(false);
  });

  it("blocks self-approval even if actor has reviewer role", () => {
    const reviewCtx: VerifiedContext = {
      ...editor,
      roles: new Set(["academic_reviewer"]),
      relations: new Set(["reviewer"]),
      course: {
        ...course,
        status: "review_pending",
      },
      publicationRequest: {
        id: "rev-77",
        tenantId: "tenant-A",
        courseId: "course-42",
        proposedById: "An",
        status: "pending",
        courseVersionAtSubmission: 12,
        revision: 1,
        expiresAtMs: null,
      },
    };
    expect(decideCourseFormAction(
      reviewCtx, "course:approve_publication", Date.now(),
    ).effect).toBe("Deny");
  });
});
```

Unit tests check only **pure policy functions and parsers against fixtures**; they do not prove the real router invokes the PEP correctly, CSRF middleware runs, or transaction guards are implemented.

## 37. Supertest Integration Tests: Direct POST and Side Effects

Examples use hypothetical project test helpers. The goal is to **traverse real HTTP paths** and verify storage outcomes.

```ts
import request from "supertest";
import { expect, it } from "vitest";

it("viewer cannot submit edit form even with valid CSRF", async () => {
  const beforeCourse = await testRepo.course("course-42");
  const beforeEvents =
    await testOutbox.eventsFor("course-42");

  // Authn and CSRF fixtures are issued by test server,
  // never faking viewer's role as editor.
  const res = await request(testApp)
    .post("/api/tenants/tenant-A/courses/course-42/content")
    .set("Cookie", tokens.viewerSessionCookie)
    .type("form")
    .send({
      _csrf: tokens.viewerCsrf,
      title: "Unauthorized Edit",
      expectedVersion: "12",
    });

  expect([403, 404]).toContain(res.status);
  expect(await testRepo.course("course-42"))
    .toEqual(beforeCourse);
  expect(await testOutbox.eventsFor("course-42"))
    .toEqual(beforeEvents);
});

it("editor cannot mass-assign status using the same form", async () => {
  const before = await testRepo.course("course-42");

  const res = await request(testApp)
    .post("/api/tenants/tenant-A/courses/course-42/content")
    .set("Cookie", tokens.editorSessionCookie)
    .type("form")
    .send({
      _csrf: tokens.editorCsrf,
      title: "New Title",
      status: "published",
      expectedVersion: "12",
    });

  expect([400, 403]).toContain(res.status);
  expect(await testRepo.course("course-42")).toEqual(before);
});

it("authorized editor can update draft once", async () => {
  const res = await request(testApp)
    .post("/api/tenants/tenant-A/courses/course-42/content")
    .set("Cookie", tokens.editorSessionCookie)
    .type("form")
    .send({
      _csrf: tokens.editorCsrf,
      title: "Valid Title",
      expectedVersion: "12",
    });

  expect(res.status).toBe(303);
  expect((await testRepo.course("course-42")).title)
    .toBe("Valid Title");
});
```

Reset **fixtures between tests** so versions remain accurate. Never assert a positive test after a previous test modified the course without resetting.

### Additional Integration Cases to Include

```text
- Bình reviewer: valid approve rev-77 -> 303 and right evidence.
- An proposer holding reviewer role: approve own rev-77 -> Deny, no outbox.
- Rev-77 of course-43 under URL targeting course-42 -> Deny/404.
- Content form adding role=admin, tenantId=B -> 400/403.
- POST _method=DELETE on unauthorized route -> no deletion.
- Missing/wrong CSRF with cookie session -> no write.
- Two concurrent submits with same version -> at most one commits per contract.
- PIP or approval service failure -> no publish/approve.
- Worker receives message with only isAuthorized=true -> does not execute.
```

## 38. Playwright E2E: Accurate UI While Server Still Protects

An E2E test can confirm buttons appear properly by role, yet **integration tests sending direct requests are mandatory** to catch bypasses.

```ts
import { test, expect } from "@playwright/test";

test("viewer does not see approval action", async ({ page }) => {
  await signInAs(page, "Dung");
  await page.goto(
    "/tenants/tenant-A/courses/course-43/publication-requests",
  );

  await expect(page.getByRole("button", {
    name: "Approve Request",
  })).toHaveCount(0);
});

test("editor sees save and can submit a valid draft", async ({
  page,
}) => {
  await signInAs(page, "An");
  await page.goto("/tenants/tenant-A/courses/course-42/edit");

  await page.getByLabel("Title").fill("New Title");
  await page.getByRole("button", {
    name: "Save Draft",
  }).click();

  await expect(page).toHaveURL(/\/courses\/course-42$/);
  await expect(page.getByText("New Title")).toBeVisible();
});
```

### Never Treat E2E UI Tests as Authorization Proof

Even when Dũng sees no button, use Supertest/cURL/HTTP client with Dũng's session to send **the exact approve POST**. Expect the server to Deny without modifying the proposal/outbox.

### Form Tampering in the Browser

You can modify `formaction`, `formmethod`, and hidden fields via Developer Tools in authorized test environments. Still, integration tests calling endpoints directly are generally faster, more reliable, and independent of UI rendering.

## 39. Concurrency Tests: Revoking Between Permit and Commit

A TOCTOU test can use a barrier/hook:

```text
t0: An is editor of course-42, draft version 12.
t1: An sends valid form POST; PDP Permits.
t2: Test pauses request right before DB write.
t3: Admin revokes An's editor relation.
t4: Test resumes request.
Expected: if policy requires current permission at commit,
          request does not write unlawfully.
```

Measure:

- Course title/description and version remain unchanged.
- Editor relation shows as revoked per the separate operation.
- Zero unauthorized `CourseUpdated` events/jobs/emails.
- Audit clearly distinguishes decision and outcome, e.g., `Permit + Conflict`.
- No alternate PATCH/GraphQL path bypasses the guard.

**Never use `sleep(100)` to probabilistically reproduce races.** If permissions live in a distributed store, test consistency/revocation against the SLA the system genuinely guarantees.

## 40. Form Action Authorization Review Checklist

### Common Pitfalls

1. **Hiding buttons is enough.** — No, APIs must still enforce.
2. **Valid session means authorized.** — No, action/object/tenant are required.
3. **Valid CSRF token means authorized.** — No, that is a separate control.
4. **Hidden inputs are trusted data.** — No, clients can modify them.
5. **`formaction`/`formmethod` are fixed by HTML.** — No, users can send arbitrary HTTP requests.
6. **One "editor" role covers every form operation.** — No, approve/delete/publish require separate permissions.
7. **`GET /delete` with a confirm query parameter.** — No, GET is not for mutations.
8. **Parser accepts valid schema so actor is authorized.** — No, field validation differs from authorization.
9. **Checking only the course ID in the URL.** — No, verify tenant/assignment/parent-child.
10. **POST on v2 route protected, v1 doesn't matter.** — No, v1 remains an entry point.
11. **Internal worker trusts `isAuthorized=true`.** — No, enforce delegation/policy.
12. **Old form can still save because it rendered when authorized.** — No, recheck.
13. **A 403 proves no side effect occurred.** — Not if DB/outbox changed beforehand.
14. **Any reviewer suffices even if they are the proposer.** — No if SoD forbids self-approval.
15. **Disabling button on submit prevents double execution.** — No, idempotency is required.
16. **Checking roles only before the transaction.** — Vulnerable to TOCTOU on role revocation.

### Pull Request Checklist

- [ ] Endpoint → canonical action mapping is server-defined.
- [ ] Authenticated principal and tenant membership are verified.
- [ ] Form CSRF defense matches the credential transport.
- [ ] Resource/parent/nested object IDs are loaded from authoritative sources.
- [ ] RBAC/ABAC/ReBAC/ownership/SoD evaluated for the exact action.
- [ ] Hidden fields, `intent`, `formaction`, and method overrides do not grant permissions.
- [ ] Strict parser/DTO allowlists, duplicate-key handling, and nested-field policies enforced.
- [ ] GET causes zero state-changing side effects.
- [ ] Transaction guards preserve permission/state/version until commit per policy.
- [ ] Idempotency, PRG, outbox, and retry semantics are explicit.
- [ ] REST/SPA/server actions/GraphQL/RPC/workers have equivalent enforcement.
- [ ] Errors, redirects, caches, and audits never leak cross-tenant data.
- [ ] Unit/integration/E2E tests include both positive and negative controls.
- [ ] Negative tests verify DB/outbox/queues/files/emails remain unchanged.

## 41. Hands-On Exercise

A course management application has:

```text
tenant A:
  course-42: draft, other owner, editor An, viewer Dũng
  course-43: review_pending, version 12
  proposal rev-77: course-43, proposedBy An, pending
  Bình: academic_reviewer + reviewer relation course-43

tenant B:
  course-99: draft, editor Minh

Forms:
  POST /courses/:id/content
  POST /courses/:id/publication-requests/:reviewId/approve
  POST /courses/:id/publication-requests/:reviewId/reject
  POST /courses/:id/materials
  POST /courses/bulk-archive
```

Tasks:

1. **Analyze form actions:** explain the roles of `action`, `method`, `formaction`, `formmethod`, hidden fields, and why none constitutes authorization.
2. **Build a canonical action catalog** for save, approve, reject, upload, and archive. Identify server mappings and route aliases requiring guards.
3. **Construct an actor–action–resource–context matrix** for An, Bình, Dũng, and Minh, including tenants and assignments.
4. **Write RBAC/ABAC/ReBAC policies** for draft editing and approval; block An from self-approving his own proposal.
5. **Design a PIP** loading authoritative course/tenant/proposal/membership/relations without trusting roles/owners from hidden inputs.
6. **Write a DTO parser** rejecting `status`, `ownerId`, `tenantId`, `isAdmin`, and duplicate scalar fields on the content form.
7. **Design CSRF** for cookie-authenticated POSTs; prove CSRF does not replace authorization.
8. **Handle multi-button forms:** Save and Submit for Review must map to two distinct actions despite sharing one UI.
9. **Design transaction guards** against an editor being revoked or course state changing after PDP Permit.
10. **Design PRG/idempotency** to avoid duplicate execution on double submits and retries.
11. **Protect uploads/bulk archive** with authorization prior to commit/attach, scoping every file and course.
12. **Write at least 15 test cases:** valid, missing role, self-approval, cross-tenant, hidden tampering, method override, missing CSRF, PIP timeout, stale form, bulk, and concurrency.
13. **Audit:** record authenticated actor, canonical action, resource/tenant/proposal, policy version, decision, and execution outcome.
14. **Regression test:** a new GraphQL/server-action route calls the domain service directly; verify it cannot bypass the PEP.

### Self-Check Question

**Scenario:** Dũng is a viewer, yet the app only hides the "Approve" button in the UI. The backend receives `POST /courses/43/reviews/77/approve`, verifies a valid session + CSRF token, reads `approvedById` from a hidden field, and sets `status="approved"`. Dũng submits a forged request setting `approvedById="Bình"` and gets 200.

**Answer:** This is **Broken Function Level Authorization** and approval/identity spoofing. Hidden buttons, CSRF tokens, and hidden fields do not prove Dũng holds `course:approve_publication`; `approvedById` must come from the authenticated session, and proposer/tenant/resource must come from the repository. The PEP must evaluate reviewer/assignment/SoD policy and block Dũng before writing; the transaction must recheck workflow and version. Regression tests must verify `status` remains pending and no approval event is emitted after the unauthorized POST.

## Key Takeaways

**Form action authorization is enforced by the server, not by HTML.** Attributes like `action`, `method`, `formaction`, `formmethod`, hidden inputs, labels, disabled buttons, client-side validation, or CSRF tokens **do not prove business permissions**. The server must derive the canonical action from the command/route, authenticate the actor, load authoritative object/tenant/relations, evaluate **RBAC/ABAC/ReBAC/ownership/SoD**, and validate writable fields.

**Authentication, CSRF, validation, and authorization are distinct layers**: omitting any single layer can still leave a vulnerability. For sensitive operations, enforce commit-time transaction conditions, use proper idempotency/PRG/outbox semantics, fail closed on PIP/PDP errors, and audit actor–action–resource–outcome. A denied form is truly safe only when **zero unauthorized side effects occur**, across REST, GraphQL, server actions, workers, and legacy APIs.
