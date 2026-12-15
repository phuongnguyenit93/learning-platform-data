# Object-level authorization

## 1. Why API-calling permission is not enough

**Object-level authorization** is checking whether a subject is permitted to perform an action on **a specific target object**. Objects can be submissions, invoices, files, profiles, courses, or other business records.

A user permitted to use the “view submissions” function is not necessarily permitted to view every submission in the system. The server must distinguish the user's own submissions, others' submissions, submissions in classes they oversee, and submissions in other organizations.

Example:

```http
GET /courses/course-demo-a/submissions/submission-demo-17
```

The caller replaces `submission-demo-17` with another learner's submission ID. If the server checks only the login session and fetches the record by ID, data can leak even when authentication works properly.

Vulnerabilities caused by missing or flawed object permission checks are often called **broken object-level authorization**. Altering direct references to objects is a common exploitation pattern, often referred to as **insecure direct object reference**. References can appear in URLs, query parameters, bodies, headers, queue messages, or file download links—not only in a parameter named `id`.

In security requirements design, the goal is turning “users may access only their own data” into concrete rules: which data, which actions, which relationships grant access, which sources verify relationships, and which tests prove boundaries cannot be bypassed.

## 2. Distinguishing permission control layers

| Control layer | Question to answer | Example |
|---|---|---|
| Authentication | Which subject is requesting and is evidence valid? | Session belongs to learner A |
| Function-level permission | May the subject use this function? | Learner may call the view-submission function |
| Object-level permission | May the subject perform the action on this record? | A may read only submissions matching A's enrollment relationships |
| Attribute-level permission | Which fields may be read or edited? | Learner cannot edit their own score or owner |
| Business conditions | Does current state permit the action? | Only edit drafts before the submission deadline |

These layers complement one another. Checking role `STUDENT` does not replace checking which learner owns the submission. Checking owner also does not automatically allow editing all fields or bypassing graded status.

Do not equate “object created by user” with “user holds full permissions.” A request creator may not self-approve that request; a learner creating a submission may not delete it after grading.

Similarly, admin roles do not automatically grant access to every object across every tenant. Administrative scope must be part of policy, including support rights or on-behalf-of-user actions if any.

## 3. Identifying subject, action, object, and relationships

### 3.1. Decision model

A decision can be expressed as:

```text
authorize(
    subject,
    action,
    resource,
    trusted_context
) → Permit or not permitted
```

For the decision to be meaningful, know:

- **Subject:** stable internal ID, account status, active permitted tenants, and required permission relationships.
- **Action:** read content, edit draft, grade, delete, export, share, or transfer ownership.
- **Object:** ID, type, tenant, parent–child relations, associated subjects, state, and version.
- **Permission-granting relationships:** ownership, assigned oversight, shared access, valid membership, or received delegation.
- **Context:** timestamp, deadline, step-up authentication conditions, or task scope.

Relationships must come from authoritative sources. `owner_id`, `role`, or `tenant_id` fields sent by the browser never prove the caller holds corresponding permissions.

### 3.2. A sample policy for submissions

Suppose a system manages submissions in courses across multiple organizations. The illustrative policy chosen is:

| Subject | Action | Conditions on object and relationships |
|---|---|---|
| Learner | `SUBMISSION_READ` | Learner's own submission, matching valid tenant, and still holds active learner enrollment in the course |
| Learner | `SUBMISSION_UPDATE_DRAFT` | Meets read conditions, submission in `DRAFT` state, before deadline, and version matches |
| Instructor | `SUBMISSION_READ` | Actively assigned to the exact course and tenant of the submission |
| Instructor | `SUBMISSION_GRADE` | Assigned to the exact course, submission in gradable state, and meets grading conditions |
| Data export service | `SUBMISSION_EXPORT` | Technical permission and valid delegation for the exact task, tenant, course, and object set |
| Support staff | Designated support actions | Dedicated permission scoped by purpose and duration; never infer permissions from being internal staff |

These are decisions for the hypothetical system, not mandatory rules for every learning platform. For instance, another product might let learners who finished a course still read their submissions; in that case, specify the corresponding permission relationship rather than accidentally using stale data to pass traffic.

Cases lacking a matching allow rule must be denied. Never use “shares the same tenant” as permission to read every member's data in that tenant.

### 3.3. Tenant boundaries and user boundaries are two layers

Suppose learners A and B are in the same organization, and learner C is in another organization. A must be blocked from reading B's submission without sharing permission, and also blocked from reading C's submission.

Checking only `resource.tenant_id == currentTenant` prevents cross-organization access yet still allows horizontal access within the same organization. Checking only `resource.owner_id == subjectId` might omit tenant or course-enrollment conditions required by policy.

Specify the full combination of conditions. Designs can use roles, attributes, or relationships, yet must never drop a mandatory boundary just because another boundary passed.

## 4. Identifying all references to objects

### 4.1. Identifiers are not authorization evidence

Sequential numbers, UUIDs, or unpredictable strings can all serve as object IDs. Unpredictable IDs reduce enumeration, yet never replace permission checks: IDs can still appear in emails, browser history, logs, or share links.

Likewise, an encrypted or signed ID does not prove the sender is permitted to perform every action on the object. Know whether the token merely protects reference integrity or genuinely represents a scoped delegated capability.

If the design intentionally uses links as access capabilities, specify action, object, expiration, transferability, and revocation. A URL allowing download of one file does not automatically grant permission to edit the submission containing it.

### 4.2. Checking parent–child relationships

Consider the path:

```http
GET /courses/course-demo-a/submissions/submission-demo-b
```

The server must not check only that the caller has permissions on `course-demo-a`, and then fetch `submission-demo-b` by ID without verifying that submission belongs to course A.

Verify all of:

1. Subject has permission to perform the action within the corresponding course.
2. Submission genuinely belongs to the referenced course.
3. Tenant and other relationships are consistent per authoritative data.
4. Action is permitted on the submission itself and its current state.

This principle continues for deeper nesting like course → submission → attachment → file version. Permission on a parent does not automatically cascade down to every child unless policy specifies that inheritance.

### 4.3. Indirect references and new objects

A request to copy submissions, attach files, import data, or generate exports may contain multiple object IDs even with no ID in the URL. Each reference must be evaluated for its corresponding action.

When creating new objects, nonexistence of the object does not mean skipping authorization. Check creation permissions within the parent or tenant scope, validate input references, and set sensitive attributes per server-side policy.

For example, a learner creating a submission must not self-select someone else's `student_id` or an unauthorized `course_id`. If creating on behalf of others is supported, it must be a dedicated permission with clear conditions.

## 5. Architecture for enforcing object permissions

### 5.1. Checking where sufficient trusted information exists

```mermaid
sequenceDiagram
    actor U as Caller
    participant API as API
    participant S as Business Service
    participant P as Policy
    participant DB as Data Store
    U->>API: Send action and object reference
    API->>API: Verify identity and request structure
    API->>S: Pass verified context
    S->>DB: Query required attributes and relationships
    DB-->>S: Tenant, course, subject, state, and version
    S->>P: Evaluate permissions on exact object
    alt Valid permission and conditions met
        P-->>S: Scoped Permit
        S->>DB: Read or write within permitted scope
        S-->>API: Permitted data or operation result
        API-->>U: Success response
    else Unauthorized or unable to evaluate
        P-->>S: Not permitted
        S-->>API: Return no data, create no business side effects
        API-->>U: Denial response per contract
    end
```

The UI can help users pick permitted objects, yet callers can alter requests afterward. An API gateway can verify sessions and routes, yet typically lacks sufficient business relationships to decide per-record permissions.

Enforcement components must sit on every path to protected data or business side effects. If the same operation is callable via HTTP, background tasks, and support tools, all three paths must obey corresponding policies.

### 5.2. Two common lookup patterns

**Scoped lookup** queries only objects within the set the subject is permitted to touch. **Security-context lookup then evaluate** fetches minimal attributes to check policy before returning or mutating data.

Either approach can work. Ensure fetching internal data to evaluate permissions does not leak content into responses, logs, or caches before an allow decision is reached.

Do not expose an unscoped `findById` across the codebase and rely on each caller remembering to add checks afterward. Contracts of the business and repository layers must clarify which operations already enforce permissions, which serve only for checks, and who owns enforcement.

### 5.3. Separating permission context from self-declared data

Subject context must originate from verified authentication mechanisms. Active tenant can be selected by the user, yet the server must check whether the person holds an eligible relationship with that chosen tenant.

Owner, tenant, course, and submission state attributes must be read or verified from managed data. Never compare two values both supplied by the caller and treat that as verifying a relationship.

If an upstream service sends permission context downstream, protect sender authenticity, integrity, target usage, and scope of that info. A header named `X-User-Id` is not trustworthy merely because its name looks internal.

## 6. Scoped lookup and safe update examples

### 6.1. Illustrative query for a learner reading their own submission

Under the sample policy, queries can restrict by subject, tenant, path course, and enrollment relationships:

```sql
SELECT s.id, s.course_id, s.status, s.version, s.content
FROM submission s
JOIN course c
  ON c.id = s.course_id
 AND c.tenant_id = s.tenant_id
WHERE s.id = :submission_id
  AND s.course_id = :path_course_id
  AND s.tenant_id = :authorized_tenant_id
  AND s.student_id = :authenticated_subject_id
  AND EXISTS (
      SELECT 1
      FROM tenant_membership m
      WHERE m.tenant_id = s.tenant_id
        AND m.subject_id = :authenticated_subject_id
        AND m.status = 'ACTIVE'
  )
  AND EXISTS (
      SELECT 1
      FROM course_enrollment e
      WHERE e.tenant_id = s.tenant_id
        AND e.course_id = s.course_id
        AND e.student_id = :authenticated_subject_id
        AND e.status = 'ACTIVE'
  );
```

This is a hypothetical data-structure example, not verbatim SQL for every system. Values must be passed via bound parameters; subject and tenant contexts must be server-verified.

If no rows return, the application must never fall back to querying solely by `submission_id` to “try again.” Such a fallback strips away the entire permission scope just established.

The query above describes only the learner branch. The instructor branch needs corresponding oversight assignment conditions. Never drop the learner condition and let everyone with role `TEACHER` read all submissions.

Returning no rows can mean the object does not exist or falls outside permitted scope. Public responses and internal differentiation levels must follow the system's anti-disclosure contract.

### 6.2. Updates must bind both permissions and state

For editing drafts, the system must check subject, enrollment, tenant, course, `DRAFT` state, deadline, and data version.

An update condition can require current version to match checked version. If updated row count misses expectations, never treat the operation as successful or automatically re-issue an unconditional write.

Submission version alone may not protect against concurrent changes to permission relationships. For instance, an instructor assignment can be revoked without the submission version changing. Designs must specify how consistency between permission data and object data is maintained per committed guarantees.

Transactions with suitable locks, permission-relationship versions, conditional updates, or other coordination mechanisms may be needed. Calling a permission check and then `save` in two disconnected steps does not create atomicity.

Time used to check submission deadlines must come from server-side sources per policy, never relying on a caller-sent `current_time` field. Score, owner, and tenant fields must stay out of attributes updatable by draft editing.

## 7. Lists, searches, bulk actions, and derived data

### 7.1. Every data-returning path must preserve the same boundaries

A single-submission read API might be right while a list API returns every submission in the course. Therefore, specify permissions for:

- Lists and search results.
- Record totals, pagination, suggested filters, and autocomplete.
- Reports, statistics, and export files.
- Previews, thumbnails, attachments, and prior revisions.
- Data returned via events, notifications, or long-lived streams.

For instance, if learners cannot view others' submissions, search results must also exclude titles, authors, or snippets of those submissions. A `count` API must not count all data and return numbers exposing another class's activity.

Restrict the permitted dataset before running calculations or pagination that can leak information. If architecture uses dedicated search indexes or analytics stores, propagate and enforce permission scopes there; primary database checks do not protect replicas.

### 7.2. Bulk operations require per-object contracts

A request to grade or delete multiple submissions needs per-object permission evaluation. Never check the first submission and apply the outcome to the whole list, nor assume all IDs in the body belong to the same course.

One of two contracts can be chosen:

| Contract | Mandatory behavior |
|---|---|
| All or nothing | If one object is unauthorized, create no changes on any object in the set |
| Partial results | Operate only on permitted objects; partial responses disclose no secret contents or states of denied objects |

Projects must pick explicitly per action. External side effects like sending notifications or creating files must also be part of the design, avoiding sent notifications when the data transaction subsequently aborts.

### 7.3. Derived data still carries access rights

A ZIP or PDF export created from multiple submissions is a new resource whose contents carry permission constraints. It does not become a public file merely because a worker created it.

Manage who may download, which dataset the file holds, retention time, revocation methods, and impacts when source permissions change. A file store knowing only storage keys does not know instructor, learner, or tenant relationships.

Applications should map business references to files via authoritative metadata. Never accept an arbitrary storage key from callers and fetch data using system permissions.

## 8. Object lifecycle, caching, and asynchronous processing

### 8.1. Object changes can alter permissions

Switching courses, changing assignees, changing tenants, sharing, revoking shares, locking accounts, ending enrollments, or soft-deleting can all affect access decisions.

Specify permissions on deleted objects, old versions, and restored backups. Restoring data should not automatically reactivate revoked sharing rights unless policy allows it.

Transferring owners or tenants are separate sensitive actions. Never let users with only content-edit permissions alter fields that shift authorization boundaries.

### 8.2. Caches must bind to sufficiently granular context

Decision caches or data caches can leak objects if keys hold only resource ID while omitting subject, tenant, action, or permitted field scope.

For example, instructors view submissions and internal scores, whereas learners view a restricted field set. A shared cache keyed by `submission_id` could return the instructor view to a learner even though the object read check passed.

Distinguish internal raw data caches from authorized response caches. Response caches must bind to matching access scopes, or be re-checked and filtered before returning.

Specifications must define lifetimes, versions, invalidation events, and maximum revocation latency. When required freshness cannot be proven, never reuse a stale `Permit` to pass traffic just because the policy service is failing.

### 8.3. Workers must know which permissions they act under

A worker may hold technical rights to read broad data yet execute a single task within a permitted scope. Identify service identity, initiator if any, delegation content, tenant, object set, and expiration.

Policy must state permissions checked at intake, when the worker reads data, and when the user retrieves results. Never treat a message sitting in a queue as an unexpired permission.

In the sample system, submission export workers re-check permissions from authoritative sources before reading; result download endpoints also re-check current permissions. Neither reuses a `Permit` from request creation time.

For user-independent system tasks, use an intentionally granted service permission. Never impersonate an admin user just to avoid defining the task's policy.

### 8.4. Download links and long-lived streams

Using time-limited download links instead of re-checking on every download is a different delegation choice. Clarify whether revoking permissions blocks the link immediately or only when the link expires.

Never promise immediate revocation if the real mechanism checks only signatures and expiration without checking revocation state. Link duration, forwardability, and usage count limits must match the threat model.

For large downloads or long-running event streams, define whether permissions are checked only at start or re-evaluated mid-stream. One check at connection start does not satisfy mid-stream revocation requirements.

## 9. Sample measurable and verifiable requirements set

Applicable context is the submission policy in section 3. The system uses stable internal IDs, authoritative tenant data, and enrollment relationships. Requirements below are illustrative specifications, not default policies for every product.

| ID | Security requirement | Acceptance evidence |
|---|---|---|
| OA-01 | Every read, edit, grade, delete, export, and share action must have permission conditions on each involved object; deny if no matching rule exists | Validly logged-in user able to call the function still cannot access out-of-scope objects |
| OA-02 | Subject used for evaluation must come from verified auth context; permission attributes must not be trusted merely for appearing in body or header | Self-sending another subject ID, role, or tenant does not alter effective permissions |
| OA-03 | Learners may read only own submissions meeting tenant and course relationships per sample policy | A reads A's submission; cannot read B's in same tenant or C's in another tenant |
| OA-04 | Instructors may read or grade only submissions in courses to which they are validly assigned, with matching state conditions | Swapping to a submission ID from another course is rejected despite holding instructor role |
| OA-05 | All parent–child references must be verified against authoritative data before granting child access | Pairing a permitted course with a submission or file ID from another course returns no data |
| OA-06 | Create or edit actions must not alter owner, tenant, score, or sensitive attributes outside separate permissions | Sending these extra fields produces no unauthorized changes; no write path before denial |
| OA-07 | Lists, searches, counts, reports, and export files must preserve identical object boundaries; returned fields must also obey attribute permissions | Mixed-user and mixed-tenant test data leaks no out-of-scope content, counts, or fields |
| OA-08 | Bulk operations in sample system use all-or-nothing contract; every object must be checked before business side effects | Mixing one permitted and one unpermitted submission modifies neither |
| OA-09 | Draft updates must check permissions, state, deadline, and version per designed consistency mechanism | Submissions transitioning state, passing deadline, or changing version before write are not updated via old decision |
| OA-10 | Sample system does not reuse cached `Permit` across requests on submissions; each request evaluates from authoritative sources | After confirming relationship revocation, new requests are denied instead of reusing previous allow decision |
| OA-11 | Workers must re-check permissions before reading; result file downloads must check current permissions; neither reuses queue-time decisions | Revoking permissions before worker starts or before download blocks the respective step |
| OA-12 | Inability to identify object, mandatory relationships, or valid policy decision must return no data or cause business side effects | Simulated dependency errors, missing relationships, and out-of-scope decisions never open permissions |
| OA-13 | All access paths, including direct APIs, background tasks, and support tools, must obey object policies | Bypassing UI or calling alternate routes still cannot bypass permissions |
| OA-14 | Denial events and relationship changes must record subject, action, object reference, policy version, and correlation ID appropriately | A decision can be explained without logging tokens, submission contents, or excess data |

OA-10 defines behavior for new requests after permission changes commit at the authoritative source. In-flight requests must follow OA-09's consistency contract or long-lived stream rules; omitting caches alone does not make distributed operations atomic.

If a project allows permission caching, replace OA-10 with concrete decision lifetime bounds and revocation times, plus measurement mechanisms. Never use vague phrases like “fast updates” or “immediate revocation” before defining guarantee boundaries.

## 10. Responses, logging, and denial handling

### 10.1. Do not let responses disclose objects

Applications must pick a contract for nonexistent objects vs. existing objects the caller may not know about. Depending on the threat model, a uniform response can reduce existence probing.

Crucially, never return submission content, learner names, filenames, or sensitive attributes inside an error message. For instance, “You may not read learner B's submission in class X” already leaks info even if the main body holds no submission content.

Check status codes, body structures, headers, redirect URLs, previews, and cache headers. Changing only UI display text cannot hide data already returned by the API.

Never write business changes first and then return an error to appear as a denial. For blocked operations, emit security events or increment abuse counters per policy, yet create no unauthorized business side effects.

### 10.2. Events must suffice to explain decisions

```json
{
  "event_type": "OBJECT_ACCESS_DENIED",
  "correlation_id": "request-demo-309",
  "subject_id": "subject-demo-a",
  "action": "SUBMISSION_READ",
  "resource_ref": "submission-ref-demo-17",
  "resource_type": "SUBMISSION",
  "enforcement_point": "submission-service",
  "policy_version": "submission-policy-v3",
  "reason_code": "REQUIRED_RELATION_NOT_SATISFIED",
  "occurred_at": "2026-01-15T11:00:00Z"
}
```

This is an example event structure using dummy data. When trusted data exists, add tenant, course, or permission-relationship version references as needed for auditing.

Never log cookies, bearer tokens, still-valid download links, full submission contents, or full request bodies just for investigation convenience. Object references and IDs in logs can still be sensitive data; apply suitable read permissions, retention, and protection.

Caller-provided references must be logged in safe structures with length limits and control-character sanitization. Distinguish self-declared data from server-verified object attributes to avoid investigating based on a spoofed tenant or owner.

### 10.3. Observation and recovery

Monitor repeated object ID swapping, cross-tenant attempts, out-of-scope decision usage, or spikes in permission-relationship errors. However, a denial spike can also stem from assignment changes, corrupt relationship data, or missing policies in a rollout.

When legitimate users are blocked, fix the exact relationship, data, or policy via authorized workflows. Never resolve by removing object checks on an endpoint or granting tenant-wide permissions beyond need.

Restoring data and assignments must also leave change trails. Operations must know whether fixes impact caches, queued workers, exported files, and issued links.

## 11. Test dataset and acceptance test matrix

### 11.1. Creating distinct relationships intentionally

A mock dataset can include:

- Tenant T1 with courses K1 and K2; tenant T2 with course K3.
- Learners A and B in T1 with active enrollments in K1; C in T2 and K3.
- A owns submission S-A in K1; B owns S-B in K1; C owns S-C in K3.
- Instructor I1 oversees K1; I2 oversees only K2; I3 oversees only K3.
- Each submission has its own attachments and versions; include drafts, submitted, and graded items.
- One revoked relationship and one time-bound share if the product supports sharing.

Datasets must include different owners within the same course, different courses in the same tenant, and different tenants. Using one person or one organization hides many authorization flaws.

### 11.2. Testing both valid permissions and boundary bypasses

| Test case | Request or alteration | Expected outcome |
|---|---|---|
| Valid learner permission | A reads S-A while all relationships are valid | Returns only fields A is allowed to read |
| Horizontal access | A reads S-B in same K1 | Denied; leaks no content or secret attributes of S-B |
| Cross-tenant | A reads S-C or swaps input tenant to T2 | Gains no access to T2 from self-declared data |
| Correctly assigned instructor | I1 reads or grades K1 submission in permitted state | Executes exact granted action and scope |
| Wrong-course instructor | I2 reads K1 submission or I1 reads K3 submission | Denied despite holding instructor role |
| Wrong parent–child relation | Use K1 in URL with submission ID belonging to K3 | Returns no K3 submission and does not use K1 rights to pass |
| Mismatched child file | Use S-A with attachment ID of S-B | Returns no unauthorized file |
| Moving reference location | Swap ID in query, body, message, or alternate route | Still checks identical policy on object |
| Attribute spoofing | Send someone else's `student_id`, role, or tenant | Does not change effective subject or actual permissions |
| Unauthorized field modification | A sends extra score, owner, or privileged status | Does not write fields outside granted action |
| Creating on behalf | A creates submission with B's learner ID or unauthorized course | Does not create out-of-scope object |
| State and time | Edit submitted or overdue submission per sample policy | Does not update content via draft-edit permission |
| Concurrency | Change state, version, or permission relationship mid-flow | Matches consistency contract; old decision makes no unauthorized change |
| Lists and search | A searches or counts across mixed A, B, and C data | Leaks no out-of-scope rows, snippets, counts, or fields |
| Bulk | Batch containing both S-A and S-B sent by A | Per sample contract, neither submission is altered |
| Revocation | Revoke assignment or enrollment then send new request | Does not reuse a prior `Permit` to pass |
| Workers and export files | Revoke permission before worker reads or before file download | Corresponding step denied by fresh check |
| Response cache | Instructor reads first, then learner reads same permitted submission | Learner receives no instructor-only fields |
| Dependency failure | Unable to fetch relationship, policy, or mandatory attributes | Never auto-allows and never returns internally fetched data |
| Logging and errors | Send denied request with mock object IDs | Trail exists; responses and logs contain no secrets or excess data |

Test by varying relationships among prepared accounts and objects. Never probe real user resources to prove controls work.

For write operations, verify outcomes in stored data or actual side effects, not merely HTTP codes. For reads, inspect bodies, secondary fields, metadata, and exports. A proper error code does not prove data was not altered or sent via another channel.

## 12. Linking requirements to risks and the development lifecycle

Requirements can be traced as:

```text
Risk: learner reads someone else's submission
  → Requirements: OA-01, OA-02, and OA-03
  → Design: verified subject, ownership relation, and scoped query
  → Testing: A reads S-A allowed, A reads S-B denied

Risk: using parent permission to access unrelated child
  → Requirements: OA-04 and OA-05
  → Design: course, submission, and file relations from authoritative sources
  → Testing: mix course, submission, and file IDs across scopes

Risk: export remains accessible after losing permission
  → Requirements: OA-10 and OA-11
  → Design: fresh checks in worker and download endpoint, derived-file protection
  → Testing: revoke before execution and before download
```

When adding APIs, reference fields, bulk actions, or new file types, update the object catalog and permission-granting relationships. Never patch checks solely into the endpoint where a bug was spotted; the same object can be accessed via multiple functions.

Schema changes, tenant migrations, service splits, or adding search indexes can all affect where checks sit and relationship freshness. Requirements, data design, and tests must reflect new boundaries together.

Authorization data itself also needs change protection. If users can freely add ownership, instructor assignments, or share grants without control, a correct policy engine will still grant access from tampered data.

## 13. Specification template for an object type

> For action **[action]** on **[object type and ID]**, the system must verify **[subject]** from **[authentication source]**, obtain **[required tenant, parent–child relations, owner, state, and version]** from **[authoritative sources]**, and then check **[permission-granting relationships and conditions]**. Permission applies only to **[object and attribute scope]** at **[check or execution time]**. Lacking matching permission, missing mandatory data, or evaluation errors must lead to **[response and non-effect behavior]**. This rule applies to **[single read, lists, bulk, files, and background tasks]**, with **[consistency, caching, and revocation mechanisms]**, proven by **[test cases and audit events]**.

A good specification clarifies why a subject may act on a specific object, rather than merely describing how to fetch the object by ID. When permission relationships, data sources, check timing, and acceptance criteria are all explicit, object-level authorization becomes an implementable and verifiable security requirement.
