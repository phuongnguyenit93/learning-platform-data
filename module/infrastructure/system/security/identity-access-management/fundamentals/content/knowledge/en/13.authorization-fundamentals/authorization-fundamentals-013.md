# Server-Side Enforcement: Enforcing Authorization on the Server

## 1. Opening scenario: hiding a button does not protect data

A learning platform has two independent organizations: tenant A and tenant B. Lan is an editor in tenant A, allowed to edit content of some courses but not allowed to publish or view learner grades.

The UI hides the “Publish” button and does not display tenant B's courses. Even so, Lan can send an HTTP request using another tool:

```http
POST /api/tenants/tenant-b/courses/course-b/publish
Authorization: Bearer <lan-access-token>
Content-Type: application/json

{}
```

If the server checks only that the token is valid and calls the publish function, the request can succeed even though the UI never permitted this operation.

**Server-side enforcement** is when an authoritative server-side component actually blocks or permits access before data is disclosed or an effect is executed. Protected objects may be APIs, records, data fields, files, messages, or business actions.

In the IAM fundamentals module, this is where information about identity, sessions, roles, attributes, relationships, and delegation becomes enforceable access boundaries. Authentication via password, MFA, or SSO establishes identity and assurance levels; the application must still decide what that identity may do with specific resources.

After this lesson, learners can identify where to place permission checks, build trustworthy contexts, protect diverse execution paths, and verify that denied requests create no unauthorized effects.

## 2. The invariant to protect

A design invariant for the illustrative system is:

> Every read of protected data or execution of a business action must have an allow basis matching subject, action, resource, and context at the timing defined by the system.

This invariant raises four questions:

| Question | What must be determined | Example in learning platform |
|---|---|---|
| Who is requesting? | Verified identity and capacity in use | Lan, member of tenant A |
| What do they want to do? | Action determined by server from actual behavior | `course.publish` |
| What is targeted? | Actual resource and ownership scope | Course belonging to tenant B |
| Under what conditions? | State, current permissions, auth level, delegation | No publishing assignment |

Lan's unexpired token does not prove Lan may publish tenant B's course. A role named `EDITOR` also does not answer that question without knowing which tenant and resource scope the role applies to.

OWASP recommends deny by default and validating permissions on every request. In this lesson, those two principles are concretized with processing flows and examples tailored to the learning platform. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

“Every request” does not force every layer to call a remote policy service. It requires every protected access path to pass through an appropriate enforcement mechanism. The mechanism may live in-process, in a dedicated service, or be assisted by conditional data queries.

Truly public resources still must be explicitly specified in policy. Never treat undeclared routes or unrecognized actions as public resources.

## 3. Processing flow and trust boundaries

```mermaid
flowchart TD
    A[Client sends request] --> B[Authenticate credentials or session]
    B --> C[Build trusted identity context]
    C --> D[Identify actual action and resource]
    D --> E[Evaluate policy]
    E --> F{Valid allow decision?}
    F -->|Yes| G[Apply constraints and execute business logic]
    F -->|No| H[Stop processing and record outcome]
    G --> I[Return only permitted data]
```

This flow is a conceptual model. Some systems need to query minimal resource metadata before evaluating policy; some need to coordinate checks with write transactions. What must never be inverted is executing sensitive effects or disclosing data first and checking permissions afterward.

### 3.1. Three roles in the authorization mechanism

Three responsibilities can be distinguished:

- **Policy Enforcement Point — PEP:** blocks the processing flow and enforces the outcome.
- **Policy Decision Point — PDP:** evaluates policy to produce a decision.
- **Attribute sources:** supply trustworthy data on subjects, resources, and environment.

For example, the publishing service is the PEP, the in-app permission evaluator is the PDP, and membership and course-assignment data serve as attribute sources.

These are design roles, not a requirement for three separate deployed services. In small applications, they can reside in the same process.

A PDP returning `ALLOW` while the application ignores the accompanying data scope can still cause privilege escalation. Evaluation results matter only when the PEP enforces all conditions required by the evaluator's contract.

### 3.2. Allow decisions must bind to the exact request

An outcome like “Lan is allowed” lacks too much information to reuse arbitrarily. We need to know which action Lan is permitted to perform, on which resource, in which tenant, and under which conditions.

If the evaluator permits reading a course summary, the application cannot use that outcome to also return grade lists or exam banks.

## 4. Building a trusted identity context

### 4.1. Do not use client claims as permissions

The following values can be input data, but never become authoritative truth on their own:

```http
X-User-Id: admin
X-Tenant-Id: tenant-b
X-Roles: SUPER_ADMIN
```

Likewise, JSON fields such as `actorId`, `isAdmin`, or `approved=true` are insufficient grounds to grant access.

In this lesson's design, execution context is built from the following sources:

| Component | Source used | What to avoid |
|---|---|---|
| Principal | Result of credential or session authentication via configured mechanism | Trusting self-declared client user IDs |
| Active tenant | Requested tenant paired with verified membership or cross-tenant rights | Trusting tenant ID in the URL alone |
| Roles and grants | System-recognized permission management source | Trusting role lists in the body |
| Authentication level | Proof verified by the authentication layer per policy | Trusting client-sent `mfa=true` |
| Resource attributes | Store or service owning the resource | Trusting owner or tenant asserted by payload |
| Actor and delegation | Verified, scoped representation information | Letting clients freely choose who to impersonate |

A claim inside a verified token still must be interpreted per the issuer's contract and freshness requirements. A token may hold a permission snapshot; that snapshot does not automatically update after an administrator revokes membership.

### 4.2. Tenant is a scope that must be verified

Clients can select a tenant to work in when users belong to multiple organizations. That selection is only a context-switch request, not proof the user holds permissions in the chosen tenant.

Example:

```text
requestedTenant = tenant ID from route
principal = identity from authentication layer

membership = authoritative source verifying principal against requestedTenant
if no valid capacity:
    halt request

effectiveTenant = verified tenant
```

Operational support accounts may hold dedicated cross-tenant rights. Those rights must be modeled, bounded, and audited; never infer them merely because callers originate from an internal network.

### 4.3. Users and workloads are both subjects requiring authorization

A course-sync job may use a workload identity. A report-generation service may simultaneously carry a service identity and execute requests on behalf of a user.

Design must answer separately:

1. Is the calling service permitted to perform this type of action?
2. If acting on behalf of a user, does the user's scope permit it?
3. Does the delegation contract permit forwarding the request to the receiving service?

Never use all of a service's technical rights to override a user's limits when business rules require acting on that user's behalf.

## 5. Where should enforcement points be placed?

### 5.1. Dividing responsibilities across layers

| Layer | Appropriate responsibility | Limits to remember |
|---|---|---|
| Gateway or reverse proxy | Block invalid credentials, apply ingress rules, verify channel to backend | May lack owner, relationships, and latest resource state |
| Controller or resolver | Bind inputs, map operations, require feature-entry permissions | A service may be invoked via other paths |
| Application service | Check action on resource and orchestrate business logic | Must ensure all relevant call paths actually pass through the check |
| Data store | Scope queries by tenant, relationship, fields, or rows | Data mechanisms must match permission model and connection usage |
| File store or downstream service | Control where files are downloaded or final effects happen | Do not implicitly inherit decisions from untrusted components |

Do not duplicate the same policy scattered across every layer. You can share a library or evaluator and then specify clearly which layer blocks each access path.

### 5.2. Why checking only in controllers can be insufficient

Suppose an HTTP controller checks `course.publish`, while the publishing service lacks an equivalent constraint. A queue consumer or admin tool can invoke the service directly.

If those two paths lack their own PEP, they become bypasses.

One organization places the protected business boundary at the application service, having HTTP, GraphQL, and job handlers all invoke that boundary with valid context. Lower-level functions are called only within defined internal scope and must never accidentally be exposed as public APIs.

### 5.3. Why annotations alone are insufficient proof

A role-checking annotation can be part of a solution, yet you must know whether it is actually active on the call path, what conditions it evaluates, and how the system behaves when configuration is missing.

Frameworks may use proxies, interceptors, or other mechanisms. Details of self-invocation, bean registration, and security configuration affect enforcement effectiveness.

Because this lesson is not tied to a specific framework version, examples below use pseudocode and show explicit check points. In real implementations, confirm behavior under the exact mechanism in use.

## 6. End-to-end example: publishing a course

### 6.1. Illustrative policy

In the lesson's learning platform, a user may publish a course when simultaneously satisfying:

- Active account and membership in the tenant.
- Course belongs to the active tenant.
- User holds a `course.publish` grant whose scope includes that course.
- Course is in a business state eligible for publishing.
- Additional authentication proof meets tenant requirements if configured by the tenant.

This is a hypothetical policy for illustration. Not every platform shares identical roles, states, or authentication requirements.

Holding a grant does not mean the resource is always in a transitionable state. Conversely, a ready course does not mean every user may publish it.

### 6.2. Illustrative business flow in pseudocode

```text
publishCourse(trustedInvocation, requestedTenant, courseId, request):
    principal = trustedInvocation.requireAuthenticatedPrincipal()

    validatePublishRequest(request)
    # Accept only publish command inputs.
    # Never accept role, owner, or ALLOW decisions from client.

    tenantContext = verifyActiveTenantContext(principal, requestedTenant)

    within appropriate transaction coordination scope:
        course = loadCourseMetadataInTenantForUpdate(
            courseId,
            tenantContext.tenantId
        )
        if not found:
            terminate per not-found or access-denied convention

        facts = loadAuthoritativeAuthorizationFacts(
            principal,
            tenantContext,
            course
        )

        decision = evaluate(
            principal,
            action = "course.publish",
            resource = course,
            context = facts
        )

        if decision is not valid ALLOW:
            stop before any business mutation

        applyRequiredRestrictions(decision)
        verifyPublishBusinessPreconditions(course)

        course.publish()
        persistCourse(course)
        persistPublicationOutboxEvent(course, principal)

    only after commit:
        return representation restricted per permissions
```

`trustedInvocation` is a context type constructed solely by the authentication layer or verified internal call paths. It is not an object a client can construct by sending JSON with matching field names.

Tenant-scoped metadata loading fetches facts needed to decide. During this phase, do not return sensitive content to clients, log full objects, or call external services to announce publication.

### 6.3. Meaning of transaction scope

The example loads for update to coordinate course state between check and write. Locking syntax, isolation levels, and concrete implementations depend on the data store.

A transaction on the course table does not lock external permission sources in other systems. If membership and policies live in an external service, define freshness and handling for permission revocation occurring mid-request.

Therefore, “placing inside a transaction” is part of consistency, not a blanket guarantee that every permission change is observed instantaneously.

### 6.4. Never create effects first and deny afterward

The following must sit after an appropriate allow point:

- Changing course status.
- Enqueueing publish jobs capable of being processed.
- Sending emails containing data or access links.
- Calling external services to release content.
- Creating downloadable copies in accessible locations.

Logging a denied request is an intentionally permitted operational action, distinct from executing forbidden business logic.

With an outbox, event records are created in the same transaction as authorized changes; publishers emit events only after commit. Without an outbox, another mechanism is needed to avoid rolling back data after external actions have already fired.

## 7. Enforcing per-resource permissions

### 7.1. Entering a feature does not grant access to every object

Lan may use the course-editing feature, yet only for assigned courses. Swapping `courseId` to another course must not expand permissions.

OWASP API1:2023 describes the risk when an API accepts an object identifier without verifying the caller is permitted to perform the action on that object. Replacing auto-increment IDs with UUIDs does not replace permission checks. [OWASP Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/)

For the lesson's example:

```text
canUseCourseEditor(principal)
```

can only gate feature entry. It is not equivalent to:

```text
canEditCourse(principal, tenantId, courseId)
```

Verify both resource scope and the actual action about to occur.

### 7.2. Nested resources require real relationships

Consider the route:

```http
PATCH /tenants/tenant-a/courses/course-a/lessons/lesson-b
```

Checking permissions only on `course-a` and then updating `lesson-b` by ID is insufficient, because that lesson might belong to another course or tenant.

The lesson's design requires resolving simultaneously:

```text
lesson.id = requested lessonId
lesson.courseId = actual course.id
course.tenantId = verified active tenant
principal is permitted to edit lesson per policy
```

URL IDs do not prove parent-child relationships. Relationships must be verified against authoritative data sources.

### 7.3. Creating new resources also needs scope

When creating a course, no course record exists yet to check an owner. The PEP must evaluate creation within a containing scope, such as tenant, folder, or workspace.

The server sets controlled attributes like tenant and creator from valid context. If business rules allow creating on someone else's behalf, that behavior requires its own permission.

## 8. Lists, search, and statistics

A well-protected detail API is still insufficient if the list API returns every course or leaks resource counts of other tenants.

### 8.1. Scope datasets before pagination

Suppose the example's read rule is: a person may see courses currently assigned within the verified tenant.

An illustrative query might be:

```sql
SELECT c.id, c.title, c.status
FROM course c
WHERE c.tenant_id = :verified_tenant_id
  AND EXISTS (
      SELECT 1
      FROM course_assignment a
      WHERE a.course_id = c.id
        AND a.principal_id = :authenticated_principal_id
        AND a.can_read = TRUE
        AND a.active = TRUE
  )
ORDER BY c.id
LIMIT :page_size;
```

Parameters are bound via parameterized queries. `verified_tenant_id` and `authenticated_principal_id` come from verified context, never copied from permission claims in the request.

This query fits the stated simple policy, not a general replacement for all RBAC or ABAC with one assignment table. If policy adds more conditions, queries or check mechanisms must reflect them fully.

Fetching a global page and dropping unauthorized rows afterward can leave pages short and let total counts leak data. Design must define the permitted resource set before applying pagination and totals, or use another algorithm with equivalent security properties.

### 8.2. Easily overlooked data paths

Permission scope must appear across:

- Search results and autocomplete suggestions.
- Total record counts, charts, and aggregate statistics.
- Relationships expanded via `include` parameters.
- CSV reports, downloadable tables, and email contents.
- Lookup-by-ID data in caches.
- Admin screens and active legacy APIs.

For example, an API omitting tenant B grade rows while still returning tenant B's `totalStudents` makes a separate information-disclosure choice that requires explicit policy approval.

### 8.3. Row-level security is a supporting component

If the database offers row-level protection, it can add a scope-limiting layer. When using it, specify which DB roles it applies to, which roles bypass it, and how tenant or subject is passed into each transaction.

Connection pools especially require careful context management so reused connections never carry the prior request's tenant. Never treat enabling a database feature as proof the entire application flow is protected.

## 9. Permissions for actions and data fields

### 9.1. Blocking escalation via payloads

A course-edit endpoint receives the payload:

```json
{
  "title": "New title",
  "tenantId": "tenant-b",
  "ownerId": "another-user",
  "status": "PUBLISHED"
}
```

If the endpoint is designed solely to edit titles, this request must not silently turn into a tenant move, ownership transfer, or publication.

Use DTOs or commands accepting only fields permitted for that action. For flexible update operations, the server must inspect actual requested changes and require sufficient permissions for each affected aspect.

Fields absent from the UI can still be submitted manually. Checks must happen on the backend.

### 9.2. Restricting response data

In the example:

| Permitted action | Expected returned data | Data needing additional grounds |
|---|---|---|
| `course.read` | Course information published for the caller | Unpublished exam papers |
| `course.edit` | Editorial content | Integration service credentials |
| `enrollment.read` | Enrollment details within granted scope | Detailed grades of all learners |
| `grade.read.self` | Learner's own grades per policy | Other learners' grades |

Read authorization does not end at finding the right record. The data-representation layer must return only permitted fields and avoid directly serializing entities containing internal fields.

### 9.3. An operation with multiple effects

A course-copy operation may read the source course, read attachments, and create a course in the target tenant. The PEP needs full awareness of the composite action's conditions.

In an illustrative policy:

```text
permitted to read and copy source resource
AND permitted to create resource in target scope
AND permitted to include linked documents in the copy
```

An allow on the source does not grant write rights to the target tenant. Execution order must also avoid copying sensitive data partially only to discover missing permissions afterward.

## 10. Covering execution paths beyond standard HTTP

### 10.1. Gateways and direct backend calls

If the backend trusts an identity header generated by the gateway, the trust boundary must ensure clients cannot inject matching headers and cannot call another backend route bypassing verification.

Authenticated channels, network controls, or cryptographically protected representation tokens can be used depending on architecture. Verify the origin and meaning of forwarded information.

Even when identity headers are trustworthy, the course-owning service must still enforce permissions on the resources it manages.

### 10.2. GraphQL and multiple resolvers

A single GraphQL endpoint can serve reading courses, viewing grades, and publishing. Checking “allowed to call `/graphql`” does not express full permissions for each behavior.

In this lesson's design, mutations pass through protected business boundaries; resolvers returning sensitive fields enforce matching field limits. Shared loaders or caches must avoid serving results filtered for one subject's permissions to another subject.

### 10.3. Background jobs and queues

Distinguish two moments:

1. **At request intake:** is the caller allowed to create a job in this scope?
2. **At execution time:** is the job still allowed to cause effects under the chosen delegation model?

For data-export jobs acting on behalf of users in the example, the system chooses to re-check current permissions at execution time and at result download. Thus, rights revoked while queued are not bypassed merely because the job was enqueued earlier.

Another workflow might use an approved command with explicit expiration and scope. In that case, verify that exact delegation command rather than arbitrarily assuming user rights still exist.

Queue messages need verified sender origins and enough data to construct valid context. An `authorized=true` field in a message is not valid proof by itself.

### 10.4. Downloadable files and signed URLs

If report files sit at public URLs, protecting the report-creation API does not stop others from downloading the file once they learn the URL.

Files can be served through endpoints checking permissions at download time. If using signed URLs, treat the URL as a capability granted within a specific scope: anyone holding the URL can use it per that mechanism's conditions.

Lifetimes, object scope, shareability, and invalidation mechanisms must meet requirements. Never claim membership revocation invalidates all issued URLs if the infrastructure provides no such guarantee.

### 10.5. Long-lived connections

A WebSocket or subscription opened while a user held permissions can remain open after permissions change.

Applications must define re-evaluation points: when subscribing to topics, when sending messages with sensitive actions, when pushing data, or when receiving permission-revocation events. The concrete choice must meet the system's committed window for stale permissions.

### 10.6. Batches and multi-object operations

A batch of ten courses must not check permissions on the first course and apply the result to the other nine.

Choose either an all-or-nothing contract or a partial-processing contract. Both require full scope checks. For partial processing, responses and logs must avoid disclosing objects the caller is not allowed to know about.

## 11. Default deny and error handling

### 11.1. Denial differs from inability to evaluate

An evaluator may return outcomes such as:

```text
ALLOW: valid allow basis exists
DENY: policy forbids
INDETERMINATE: insufficient facts or unable to evaluate
ERROR: technical failure
```

Exact names vary by tool. The example's contract proceeds only upon receiving a valid `ALLOW` and enforcing accompanying constraints.

Timeouts, unrecognized actions, missing tenants, or grant-read errors must never turn into default administrative privileges.

If a public branch is permitted to operate when the policy system fails, that branch must be pre-defined with bounded data and effects. Never use an “allow everything to keep the system up” fallback.

### 11.2. HTTP responses must fit the cause

In HTTP, `401` relates to missing valid authentication credentials and requires an appropriate challenge; `403` indicates the server refuses to fulfill the request. A server can use `404` when it chooses not to reveal that a forbidden resource exists. [RFC 9110, 401–404](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2)

Applications should distinguish authentication failures, permission denials, and operational errors in internal handling. For instance, if the system temporarily cannot evaluate policies, return an availability error per the API contract rather than claiming policy denied the user.

Whichever response code is chosen, never return protected data and never run business actions without an allow basis.

### 11.3. CORS, CSRF, and rate limiting do not replace authorization

CORS governs certain interactions between browsers and origins; non-browser clients are not turned into authorized subjects by CORS configuration.

CSRF protections mitigate forged requests in auto-credential contexts. Rate limits cap request rates or resource consumption.

Those mechanisms may be needed in the same system, yet every request still needs permission decisions for actions and resources. TLS also does not establish which courses a caller may publish.

## 12. Permission freshness and concurrent changes

### 12.1. Check-then-use can encounter changed state

Consider the sequence:

```text
T1: service reads that Lan is assigned the course
T2: administrator revokes assignment
T3: service executes publish based on facts at T1
```

To assess whether this is a violation, first define the system's consistency requirement. “Immediate revocation” needs a clear effective boundary: may already-started requests finish, and which actions must block after revocation?

For high-risk operations, designs can combine checks close to commit, permission or resource versioning, conditional updates, or appropriate locking.

If permissions live in an external service and data lives in a local database, these measures require a coordination protocol or an explicitly stated lag tolerance. Locking a data row does not synchronize external policy sources.

### 12.2. Permission caches need the right context

A cache key holding only `userId` is usually insufficient for resource-dependent decisions:

```text
principal
+ tenant
+ action
+ resource and relevant attributes
+ required policy or grant version
+ context affecting the decision
```

These are dimensions to consider, not a demand that every system concatenate them into one string. Facts can be cached, or versioned caches used, instead of caching final decisions.

If decisions depend on time, auth level, or course state, caches must reflect those conditions and validity windows. Authorization caches and response caches must also be evaluated separately.

Short TTLs bound part of stale-data exposure, yet create no immediate-revocation guarantee. Event invalidation must also handle delayed, dropped, or not-yet-applied events across instances.

### 12.3. Idempotency creates no extra permissions

A request retried with the same idempotency key must still be handled within the exact subject and tenant scope.

In particular, never let another user receive sensitive results from an earlier request merely by guessing or reusing the key. Retry contracts must state whether the system returns cached results or re-evaluates current permissions, especially after revocation.

## 13. Observability and auditing

A decision record in the illustrative system may contain:

```json
{
  "event": "authorization_decision",
  "requestId": "req-example",
  "principalId": "user-lan",
  "tenantId": "tenant-a",
  "action": "course.publish",
  "resourceType": "course",
  "resourceId": "course-a",
  "decision": "DENY",
  "reasonCode": "PUBLISH_GRANT_MISSING",
  "policyVersion": "policy-example"
}
```

This is a data example, not a mandatory schema. IDs and reason codes can also be sensitive; log read rights and detail levels must be controlled.

Do not log access tokens, session cookies, passwords, or full payloads containing personal data in decision logs. When service actors and represented users exist, log enough to trace the execution chain without exposing credentials.

Distinguish:

- Allow or deny decisions.
- Errors preventing policy evaluation.
- Business outcomes after the decision.
- Results of emitting events or publishing data externally.

An `ALLOW` decision does not prove a transaction committed. An error response also does not prove no side effect occurred if the application called external services too early.

Monitor policy errors, unusual spikes in denials, cross-tenant requests, and operations lacking action mappings. Alerts aid investigation; they do not replace direct blocking gates.

## 14. Verifying with adversarial scenarios

The table below describes tests recommended when implementing this lesson's mechanisms. This is a verification plan for learners, not a report from testing a live system.

| Scenario | Outcome to observe |
|---|---|
| Call publish API directly despite UI hiding button | Backend enforces full permissions |
| Valid token lacking publish grant | No state change and no publish job created |
| Has rights for course A, swaps ID to course B | Decision evaluated against course B |
| Member of tenant A hits tenant B route | No data access or effects inside tenant B |
| Client sends `X-Roles: SUPER_ADMIN` | Self-declared header does not expand permissions |
| Sends sensitive owner or status via title-edit endpoint | No illicit ownership transfer or publishing |
| Pairs valid course ID with lesson ID from another course | Real relationship is verified |
| Calls same business logic via GraphQL or consumer | No path bypasses permissions |
| Policy service times out | Action lacking decision does not execute |
| Cache holds decision for tenant A, calls tenant B | Result not misapplied across tenants |
| Grant revoked while job is queued | Behavior matches published delegation and freshness contract |
| Batch holds both allowed and forbidden objects | Matches whole-batch or per-item contract without escalation |
| Another person reuses idempotency key | Receives no out-of-scope data or effects |
| Downloads report file via URL different from creation API | Download point enforces designed access controls |
| Queries lists and total counts | Both records and metadata lie within permitted scope |
| Valid subject acts on eligible state | Valid operation succeeds with required audit trace |

A key part of denial testing is checking post-processing state. Do not verify only the `403` code: verify data was unmodified, no processable business messages were emitted, and no sensitive files were released.

Also test permitted cases. If a system denies every request, negative tests still pass even though actual functionality is broken.

Verification can be split into three levels: policy logic with deterministic facts, integration tests through live call paths, and concurrency or revocation verification per contract. Each level answers a different question.

## 15. Applying to a new feature

When adding a “export learner roster” feature, the implementation team can follow this sequence:

1. Identify which data is exported, which tenant owns it, and who may receive it.
2. Define actions, resource scope, and permitted export fields.
3. Enumerate HTTP routes, jobs, result download endpoints, and admin paths involved.
4. Establish authoritative sources for principal, membership, and permission conditions.
5. Place the PEP before creating effects while scoping readable datasets.
6. Choose re-check rules for job execution, permission changes, and file downloads.
7. Define behavior when facts are missing, policies error, or only a subset of objects is allowed.
8. Verify both allowed and denied outcomes, including data and side effects.

The desired outcome is an explainable execution path: which subject can perform which action, on which resource, where the basis resides, and which component blocks exceeding scope.

Server-side enforcement is effective when those bounds are applied where data or effects are actually controlled, across every access path within the protected scope.
