# Anonymous Subject: Unauthenticated Subjects in Authorization

## Learning Objectives

An unauthenticated visitor can still send requests to a server: viewing an overview page, reading a public course, searching documentation, or starting account registration. Therefore, a system **still needs to evaluate access control for requests without an authenticated identity**. The concept of an **anonymous subject** helps model this scenario explicitly.

After this lesson, you will be able to:

1. Explain what an anonymous subject is, and distinguish it from an authenticated principal, guest account, service account, and pseudonymous subject.
2. Place the anonymous subject into the **subject–action–resource–context** model to make authorization decisions.
3. Design public access policies based on action, object state, tenant scope, and contextual conditions.
4. Implement server-side handling for unauthenticated requests without accidentally bypassing permission checks.
5. Test cases involving missing credentials, invalid tokens, private objects, cross-tenant access, and data leakage bugs.

## 1. What Is an Anonymous Subject?

In an authorization model, a **subject** is the entity requesting to perform an action on a resource. A **principal** usually refers to the identity or security entity that the system uses to authenticate, assign permissions, and trace actions. Depending on the architecture, these two terms may be used closely together.

An **anonymous subject** represents a request for which the system **does not yet have an authenticated subject identity**. For example, an unauthenticated website visitor sends:

```http
GET /api/courses/course-42
Host: academy.example
```

The server knows there is a request to read a course, but does not know which user account is behind it. This **does not mean the request has no permissions**. Policy may allow `course:read` when the course is published and marked public.

Conversely, that same visitor does not automatically gain permission to edit the course, view private quizzes, or list enrolled students simply because the website supports anonymous access.

### Related but Distinct Concepts

| Concept | Has an Authenticated Identity? | Example | Notes |
| --- | --- | --- | --- |
| **Anonymous subject** | No | Unauthenticated guest browsing the public course catalog | Permitted only for actions defined in policy for anonymous access |
| **Authenticated user principal** | Yes | Learner `u-17` with a valid session | Permissions still depend on role, tenant, object relationships, and context |
| **Guest account** | Possibly | Guest issued a temporary account with its own ID | If authenticated through a valid mechanism, it is an identified principal with limited permissions; not automatically anonymous |
| **Pseudonymous subject** | Depends on mechanism | User identified via a pseudonymous identifier | “Not using a real name” does not mean “unauthenticated” |
| **Service principal** | Usually yes | `svc-reporting` using workload identity | Do not treat a service as anonymous just because it is non-human |
| **Capability bearer** | May not authenticate personal identity | Holder of a share link containing a valid token | Access may come from the token/proof of possession; must be evaluated as a distinct credential form |

A visit-tracking cookie, IP address, or browser fingerprint **does not by itself constitute proof of identity authentication**. They may assist with rate limiting or abuse detection, but should not be used to infer which account a person owns.

## 2. Anonymous Subject in the Authorization Decision Model

An authorization decision can be written as:

```text
authorize(subject, action, resource, context) -> Permit | Deny
```

For a public page view:

| Component | Illustrative Value |
| --- | --- |
| `subject` | `{ kind: "anonymous" }` |
| `action` | `course:read` |
| `resource` | `course-42`, tenant A, `visibility=public`, `status=published` |
| `context` | Website/tenant scope being served, timestamp, sharing conditions |
| `decision` | `Permit` if public policy conditions are all satisfied |

If `action` changes to `course:update`, the decision switches to `Deny`. If the action remains `course:read` but the resource becomes `visibility=private` or `status=draft`, the outcome must also be re-evaluated.

The key point is: **having no login session does not mean skipping authorization**. The system needs an explicit subject and must apply an explicit policy.

### Authentication and Authorization Solve Two Different Questions

**Authentication** answers “whose identity has been verified?”. For an anonymous subject, the answer is **no authenticated identity yet**. **Authorization** still must answer “for this unauthenticated subject, is the requested action permitted on this specific resource?”.

The system should avoid flawed inferences such as:

- “No token” `=>` “skip authorization middleware”.
- “Public API” `=>` “every method and every object of the API is public”.
- “Knows the resource ID” `=>` “allowed to view its contents”.
- “Unknown sender” `=>` “no need for auditing or access controls”.

**Sound principle:** allow anonymous access through explicit policies, with narrow scope and default deny for any undeclared actions.

## 3. Representing an Anonymous Subject in an Application

In some frameworks, the principal of an unauthenticated request is represented as `null` or `undefined`. While workable, this makes authorization logic prone to falling into an “if there is no user, skip the check” branch.

A clearer model uses a **discriminated union type**:

```ts
type AnonymousSubject = {
  kind: "anonymous";
};

type AuthenticatedSubject = {
  kind: "authenticated";
  userId: string;
  memberships: ReadonlyArray<{
    tenantId: string;
    roles: ReadonlyArray<"member" | "editor">;
  }>;
};

type Subject = AnonymousSubject | AuthenticatedSubject;
```

The benefit is that the authorization function always receives a valid `subject`: either `anonymous` or `authenticated`. When the subject is unauthenticated, there are no fabricated `userId`, `role`, or `tenantId` fields.

Some RBAC systems represent unauthenticated users with a pseudo-role such as `anonymous` or `public`. This approach can work, provided the pseudo-role is assigned **by the server**, has documented semantics, and is never treated as a tenant member or authenticated user.

### Distinguishing “No Credential Provided” from “Invalid Credential”

These two cases are not the same:

1. **No credential provided:** The server can represent the caller as `AnonymousSubject` on endpoints that allow optional authentication.
2. **Credential provided but expired, tampered with, or invalid:** The server must handle the authentication failure according to defined rules, typically returning `401` and requiring re-authentication.

Do not silently downgrade a request carrying an invalid token to anonymous and continue processing as if nothing were wrong. That can mask session errors, create confusing UX, and in some flows cause unintended permission behavior. If a product intentionally supports falling back to public content, document the policy explicitly, ensure responses contain only public data, and test this behavior thoroughly.

### An Anonymous Session Is Not an Authenticated Session

A website may issue a temporary session cookie to a guest to store a shopping cart or form progress. That cookie links requests within the same session, but **does not prove a user account identity**. Only when an appropriate authentication mechanism completes may the principal state be upgraded to `authenticated`. Upon login, rotate or regenerate the session ID to reduce session fixation risk.

## 4. “Public” Must Be Defined at Both Action and Resource Levels

A publicly accessible resource usually requires **multiple conditions to hold simultaneously**. For example, a public course reading policy:

```text
Permit anonymous course:read when:
  course.status == "published"
  AND course.visibility == "public"
  AND course belongs to the requested website/tenant scope
  AND no additional public restriction rules are violated

Otherwise: Deny
```

Do not use a single `isPublic` flag to automatically open every action. “Public viewing” differs from “public editing,” “bulk data export,” “anonymous commenting,” or “sharing permissions with others.”

| Anonymous Subject Request | Sample Condition | Reference Outcome |
| --- | --- | --- |
| View course catalog | Return only published public courses within allowed scope | `Permit`, but results must be filtered |
| Read published public course | Matching resource, tenant, and status | `Permit` |
| Read private course | No public read permission | `Deny` |
| Read draft course | Not yet published | `Deny` |
| Edit or delete course | Not declared as an anonymous action | `Deny` |
| View student roster and grades | Private data | `Deny` |
| Submit account registration form | Registration flow is open and passes appropriate protections | May `Permit` for `account:register` |
| Leave anonymous comment | Product-specific policy, moderation/abuse limits | May allow if explicitly designed |

These decisions are **illustrative policies**, not universal rules for every product. For instance, a public library may allow downloading files without logging in, whereas a student records system will not.

### “Public Within a Tenant” and “Public on the Internet” Are Not the Same

A multi-tenant system may have visibility levels:

- `private`: only the owner or explicitly authorized users.
- `tenant_visible`: only authenticated members within the same tenant.
- `public`: unauthenticated visitors can view, though the public scope must still be clearly defined.

The term `public` might mean “anyone with tenant A's website URL can view it,” or “anyone on the Internet can view it via a shared directory.” Policy must state which meaning is used. Tenant A must never inadvertently expose tenant B's resources due to a query failing to filter by tenant.

When the server derives `tenantId` from a path, domain, or header, it must map and validate that source against trusted configuration. **Do not treat a client-supplied `tenantId` as proof of tenant membership.** For anonymous access, there is no membership to rely on; choosing the website scope and checking the resource's public attributes becomes even more critical.

### “Knowing the Link” Does Not Necessarily Mean “Public”

Links containing a one-time access token, invitation code, or signed URL may allow the **token holder** to view a resource without logging into an account. This is **capability/credential-based access**, which differs from a policy open to **all anonymous subjects**.

For example:

```text
GET /shared/document-42?token=<secret>
```

The server must verify the token's signature or lookup record, target resource scope, granted actions, expiration, and revocation conditions. Do not conflate requests carrying a valid capability token with ordinary `anonymous` access, nor treat a hard-to-guess random ID as authorization proof unless the policy intentionally defines it that way.

## 5. Designing an Action Catalog for Unauthenticated Users

Actions must reflect **business meaning**, not merely HTTP methods:

| Entry Point | Suggested Action | Usable by Anonymous? |
| --- | --- | --- |
| `GET /catalog/courses` | `course:list_public` | Yes, listing only valid public content |
| `GET /catalog/courses/{id}` | `course:read_public` or `course:read` with public condition | Yes, for valid resources |
| `POST /accounts/register` | `account:register` | Yes, if registration is open |
| `POST /auth/login` | Authentication flow with dedicated abuse limits | Can accept unauthenticated requests; login itself is an authentication process |
| `POST /courses/{id}/comments` | `comment:create` | Policy-dependent; default deny unless intentionally opened |
| `PATCH /courses/{id}` | `course:update` | No per illustrative policy |
| `GET /reports/grades/export` | `grades:export` | No |
| `POST /tenants/{id}/members` | `membership:invite` | No per illustrative policy |

Two common naming approaches exist:

1. Separate actions such as `course:read_public` when it represents an independent business capability.
2. Share `course:read`, and let the policy inspect `subject.kind` and resource attributes.

Neither choice fits every system universally. If sharing `course:read`, ensure **both resource and subject are always checked**; if separating `course:read_public`, ensure the handler does not merely rename the action while skipping status/visibility checks.

Unify the action catalog across REST APIs, GraphQL, server-side rendering, export jobs, and internal services. Hiding a “Read more” link in the UI only improves UX and cannot replace server-side access decisions.

## 6. Server-Side Implementation Example

Suppose a platform hosts courses across multiple tenants. Unauthenticated visitors can read published, public courses. Authenticated members can read additional courses within their tenant; editors can update draft courses they own.

The following TypeScript snippet illustrates a **policy decision function (PDP)** with an explicit subject:

```ts
type Subject =
  | { kind: "anonymous" }
  | {
      kind: "authenticated";
      userId: string;
      memberships: ReadonlyArray<{
        tenantId: string;
        roles: ReadonlyArray<"member" | "editor">;
      }>;
    };

type Action = "course:read" | "course:update";

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  visibility: "public" | "tenant_visible" | "private";
  title: string;
};

type Context = { requestedTenantId: string };

function canPerform(
  subject: Subject,
  action: Action,
  course: Course,
  context: Context,
): boolean {
  // Resource must belong to the website/tenant being served.
  if (course.tenantId !== context.requestedTenantId) return false;

  // Public branch: applies to both guests and logged-in users.
  if (
    action === "course:read" &&
    course.status === "published" &&
    course.visibility === "public"
  ) {
    return true;
  }

  // Remaining cases require an authenticated identity.
  if (subject.kind === "anonymous") return false;

  const membership = subject.memberships.find(
    (item) => item.tenantId === course.tenantId,
  );
  if (!membership) return false;

  if (action === "course:read") {
    // Reading member-accessible resources; "private" resources
    // are viewable only by the owner per the example policy.
    if (course.visibility === "private") {
      return subject.userId === course.ownerId;
    }
    return membership.roles.includes("member")
      || membership.roles.includes("editor");
  }

  if (action === "course:update") {
    return membership.roles.includes("editor")
      && course.ownerId === subject.userId
      && course.status === "draft";
  }

  return false;
}
```

The function above has these properties:

- An anonymous subject is **only** allowed to read courses satisfying the public policy; it has no update permission.
- A `private` document cannot be read merely by knowing its ID.
- Tenant membership is used for non-public resources.
- Role, owner, tenant, and resource status are never taken from self-asserted client data.
- The default result is `false` when the action does not match or conditions are not met.

In real-world applications, additional actions and policies are needed for `tenant_visible` resources and other permission groups depending on product design. The example is intentionally simple to highlight that **anonymous is a subject state** with no accompanying owner or role data.

### Enforcing Decisions at the API (PEP)

A server handler must control both inputs and returned outputs:

```ts
// Illustrative APIs: must be implemented in an actual application.
async function getCourse(req: RequestContext, res: ResponseContext) {
  // No credential -> { kind: "anonymous" }.
  // Invalid credential -> authentication error handled as 401.
  const subject: Subject = await resolveOptionalAuthentication(req);

  // Tenant obtained via server-verified routing/configuration.
  const requestedTenantId = resolveTrustedTenant(req);
  const course = await courseRepository.findById(req.params.id);

  // PEP: every request, including anonymous, must pass through authorization.
  if (
    !course ||
    !canPerform(subject, "course:read", course, { requestedTenantId })
  ) {
    return res.sendStatus(404); // Do not reveal private objects.
  }

  // Return only fields allowed to be exposed in this context.
  return res.json(serializeVisibleCourse(course, subject));
}
```

**Note:** `resolveOptionalAuthentication`, `resolveTrustedTenant`, the repository, and the serializer are illustrative interfaces. In an actual implementation, the authentication layer must verify signatures, expirations, audience/session, and relevant bindings before constructing an identified principal. Providing an invalid credential must be handled according to authentication policy, typically `401`; never turn it into a valid user merely by decoding a token payload.

Separating responsibilities makes auditing easier:

| Responsibility | Example |
| --- | --- |
| Authentication | Construct `AuthenticatedSubject` from a valid credential, or `AnonymousSubject` from a request with no credential |
| Policy Decision Point (PDP) | `canPerform(subject, "course:read", course, context)` |
| Policy Enforcement Point (PEP) | Handler halts and returns no data if the decision is denied |
| Policy Administration Point (PAP) | Where public visibility rules, member/editor permissions, and policy versions are managed |
| Policy Information Point (PIP) | Repository storing `visibility`, `status`, tenant, owner, and membership |
| Audit | Log action, scope, decision, and result appropriate to sensitivity level |

### Public Resources Also Require Query-Level Filtering

For listing endpoints, checking `course:list_public` once and returning the **entire** courses table is wrong. Queries must restrict the result set:

```sql
SELECT id, title, description
FROM courses
WHERE tenant_id = :requested_tenant_id
  AND status = 'published'
  AND visibility = 'public'
ORDER BY published_at DESC
LIMIT :page_size;
```

`:requested_tenant_id` must be a value verified from trusted routing/configuration and passed via query parameters, never concatenated directly into SQL strings. Returned fields must be those permitted for public exposure; row filtering alone does not automatically guarantee every column is safe. If cross-tenant viewing is intentionally allowed, both policy and query must express that scope explicitly.

## 7. HTTP Status Codes and Access Boundaries

When an anonymous subject requests a private resource, the server has several responses suited to its design:

| Situation | Common Response | What Must Be Guaranteed |
| --- | --- | --- |
| Unauthenticated request to an account-only endpoint | `401 Unauthorized` | Require authentication before proceeding |
| Authenticated, but lacks the action or scope | `403 Forbidden` | Do not perform unauthorized operations |
| Resource does not exist or existence must be hidden | `404 Not Found` | Do not leak information about private objects in responses |
| Expired or invalid credential | Typically `401 Unauthorized` | Do not turn broken credentials into authenticated access |
| Request rate threshold exceeded | `429 Too Many Requests` | Rate limiting helps prevent abuse, does not replace authorization |

The HTTP standard name `401 Unauthorized` can be misleading: in practice it usually indicates **authentication** is needed; `403 Forbidden` usually indicates the system understood the request but refuses to fulfill it due to permissions.

Returning `404` instead of `403` can reduce resource enumeration on appropriate APIs. However, status code choice alone is insufficient protection: **unauthorized data or side effects must actually be blocked** before sending a response.

## 8. Common Security Mistakes with Anonymous Subjects

### 8.1. Automatically Skipping Permission Checks When No User Is Present

Faulty example:

```ts
if (req.user) {
  await requirePermission(req.user, "document:read");
}
return sendDocument(req.params.id);
```

Here an unauthenticated user **skips the check branch** yet still receives the document. The right way is to always construct an explicit subject, then evaluate `subject + action + resource + context` and return content only when permitted.

### 8.2. Protecting Only List Endpoints and Forgetting Detail Endpoints

The public listing filters `visibility='public'`, but `GET /documents/{id}` returns records directly by ID without checking. Visitors probing sequential IDs can view drafts or private documents. This is a form of **Broken Object Level Authorization (BOLA/IDOR)**. Both list queries and single-object access require matching policies.

### 8.3. Treating Every Resource in a Tenant as Public

Tenant A's website publishes one public course, yet an endpoint exposes internal documents of tenant A because it checks only `tenantId`. Public eligibility must be evaluated on **each resource and each action**, never inferred from the existence of a public page.

### 8.4. Treating Empty/Malformed Tokens as “Logged In”

Middleware merely decodes part of a token or treats headers like `X-User-Id` as identity. Users can spoof principals. Always authenticate credentials using standard mechanisms; an anonymous subject must never receive client-declared roles or tenant memberships.

### 8.5. Leaking Personal Data in Public Responses

An endpoint `course:read` may be permitted to show the title and description, yet the serializer also returns the instructor's email, internal notes, student phone numbers, or test settings. **Object read permission does not automatically mean every field is public.** Restrict exposed fields, or apply field-level policies when business rules require it.

### 8.6. Caching Exposing Logged-In User Data

An endpoint serving both anonymous users and members may produce different responses by principal. If a CDN or shared cache stores a member's private content and serves it to an anonymous guest, origin authorization is not enough. Design cache keys/headers by tenant and permission scope; personalized responses typically need `Cache-Control: private` or `no-store` depending on sensitivity. Allow public caching only for data that is **truly identical and safe for every recipient**.

### 8.7. Confusing Anti-Abuse Mechanisms with Authorization

Rate limiting, CAPTCHA, WAF, `robots.txt`, or CORS each have distinct roles; they do not prove an anonymous caller is authorized to read a resource. CORS primarily governs how browsers share responses across origins, not API authorization on the Internet. Direct HTTP callers must still undergo authorization checks.

### 8.8. Allowing State Changes Through “Public APIs”

Registration, form submission, or comment endpoints may intentionally allow anonymous write actions. That **does not mean all POST operations are open**. Restrict actions, payloads, write volume, input validation, anti-spam rules, and necessary session/cookie protections. For state changes using cookies, evaluate CSRF and appropriate mitigations.

## 9. Auditing, Monitoring, and Privacy

Lacking a logged-in account does not mean the system cannot record access events. Audits for sensitive or denied actions can record:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "subjectKind": "anonymous",
  "action": "course:read",
  "tenantId": "tenant-A",
  "resourceType": "course",
  "resourceId": "course-42",
  "decision": "deny",
  "reasonCode": "RESOURCE_NOT_PUBLIC",
  "policyVersion": "v4",
  "traceId": "req-xyz123"
}
```

The log fields are illustrative. **Do not invent a fake `userId` for anonymous visitors** and treat it as an authenticated identity. You may use a request ID or temporary session ID for debugging, while keeping it distinct from user identities. If collecting IPs, user agents, or anti-abuse signals, limit purpose, retention, and log access according to data protection policies.

Monitor counts of denied private-object accesses, sequential ID guessing attempts, abnormal query volumes, token validation failures, and per-tenant error rates. **Auditing and rate limiting are supporting layers**; they cannot fix an endpoint missing a PEP.

Public policies also need owners and a change process. When a course transitions from `published/public` to `private`, APIs, caches, search indexes, and file download paths must reflect the new state within the system's revocation requirements.

## 10. Testing Anonymous Subjects

Assume `course-42` belongs to tenant A and the application applies the policy from Section 6:

| Subject | Action | Resource and Context | Expected Result |
| --- | --- | --- | --- |
| Anonymous | `course:read` | Course A, `published/public`, tenant A website | `Permit` |
| Anonymous | `course:read` | Course A, `draft/public` | `Deny` |
| Anonymous | `course:read` | Course A, `published/private` | `Deny` |
| Anonymous | `course:update` | Course A, any status | `Deny` |
| Anonymous | `course:read` | Tenant B course while serving website A | `Deny` per example policy |
| Valid tenant A member | `course:read` | Course A, `tenant_visible` | `Permit` |
| Valid tenant B member | `course:read` | Course A, `tenant_visible` | `Deny` |
| Expired credential | `course:read` | Request carrying malformed/expired credential | Authentication error per design, typically `401` |
| Anonymous | `course:list_public` | List containing both public and private items | Return only publicly permitted items |

### Decision Testing (PDP)

Construct multiple `subject/action/resource/context` combinations and invoke `canPerform` directly. Verify that no branch accidentally accesses `subject.userId` when the subject is anonymous; verify default-deny when a resource is in another tenant, unpublished, or non-public.

### Actual API Testing (PEP)

Send HTTP requests **without cookies or an Authorization header**, attempt to read drafts and private IDs, tamper with `tenantId` in queries/headers, send `PATCH` directly, and add `role=editor` to the body. Verify that data is not leaked, records are unchanged, and no side effects occur.

```text
Given: No login session; course-42 belongs to tenant A, status=draft
When:  GET /api/courses/course-42
Then:  Do not return course-42 contents; return appropriate deny/conceal response

Given: No login session; course-43 belongs to tenant A, published/public
When:  GET /api/courses/course-43
Then:  Return only fields permitted for public access
And:   No private emails, internal notes, or student lists

Given: No login session; course-43 is public
When:  PATCH /api/courses/course-43 with body { "role": "editor" }
Then:  Deny and data state remains unchanged

Given: No login session; catalog contains course-public and course-private
When:  GET /api/catalog/courses
Then:  Only course-public appears in results with accurate pagination metadata
```

Add tests for **invalid sessions/tokens**, state transitions from public to private, caching/CDN, GraphQL resolvers, file exports, and secondary data access paths. If an action allows anonymous data creation, also test rate limits, payload bounds, CSRF protections, and business-level tenant isolation.

### A Short Code Review Checklist

1. Is the endpoint accepting anonymous requests **intentionally opened**? Which actions are permitted?
2. Is the anonymous subject explicitly represented, and are invalid tokens handled properly?
3. Does the policy check **action, object, visibility, status, and tenant/context** from trusted data sources?
4. Is `Deny` enforced on the server before reading/returning data or writing changes?
5. Do listings, search, serializers, caches, and file download URLs share the same public boundary?
6. Do unit and integration tests prove private resources are **neither leaked nor modified**?

## 11. Practice Exercise

A system allows unauthenticated visitors to view course overviews and download sample materials; logged-in learners can view personal assignments; instructors can grade submissions within their tenant.

Design:

1. A `Subject` type separating `anonymous`, `authenticated`, and if needed, a capability credential for share links.
2. An action catalog (`course:read`, `material:download_sample`, `assignment:read`, `submission:grade`) with authorization policies for each.
3. A minimal test matrix covering a guest viewing a course overview, a guest guessing private assignment IDs, a guest sending an invalid token, a learner trying to grade submissions, and an instructor attempting to grade submissions in another tenant.
4. Enforcement points for the web UI, file download API, bulk export endpoint, and background tasks, along with how to verify out-of-scope data is never returned.

**Self-check:** if changing an ID or stripping the Authorization header lets a caller view a document disallowed by policy, the system has a flaw in its authorization decision, enforcement point, or both.

## Key Takeaways

**An anonymous subject is a subject without an authenticated identity, yet it remains a valid input to the authorization system.** Public access must be declared explicitly by **subject, action, resource, and context**, where publication status, visibility level, and tenant boundaries determine whether a resource is genuinely open to guests. RBAC, ABAC, object-level permissions, policy management, auditing, and testing still apply as appropriate. The core rule is that every server-side access path must enforce authorization decisions, even when the caller is not logged in.
