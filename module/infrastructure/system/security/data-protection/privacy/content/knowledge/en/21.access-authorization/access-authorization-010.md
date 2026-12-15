# Testing out-of-scope access

Within the **Access and Authorization** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, testing out-of-scope access verifies that **every user, service, and job can view or process personal data strictly within granted scope, for the right purpose, and at the right time**. This is where statements about **Privacy by Design, sharing minimization, transparency, and data subject rights** become testable technical requirements.

For example, on a learning platform, instructor A is assigned class X. The UI displays only class X learners, yet a grade-download endpoint still returns class Y data if the user swaps the **class_id** parameter in the URL. The system authenticated instructor A properly; the bug sits in **checking authority over the object and class relationship**. Or a learner can view another learner's progress if the API trusts a browser-sent **learner_id**.

Out-of-scope access goes beyond "reading the wrong profile". It includes **exporting multi-person lists, editing/deleting others' data, altering consent or rights statuses, reading across tenants, misusing admin privileges out of purpose, querying reports carrying sensitive fields, or background jobs continuing after permissions expired**.

> **Enforcement principle:** Being logged in does not mean accessing every object. Holding an "instructor" role does not mean accessing every class. Having view rights does not mean exporting, editing, deleting, or reusing data. **Every access boundary must be enforced at trusted enforcement points and tested along both allow and deny paths.**

**Scope and testing safety:** Examples here use authorized synthetic accounts, data, and environments. Test only authorized systems/accounts; never probe real people's profiles, avoid reckless high-volume scanning, and never store real personal data in test logs or evidence.

**Legal boundary:** Rights, processing bases, representative authority, data protection duties, and access conditions depend on law and organizational context. This lesson provides a technical testing framework; **it does not determine all lawful actions or exceptions under applicable law**.

## 1. Learning Objectives

After this lesson, learners can:

1. Define **access scope** by subject, resource, relationship, action, purpose, data fields, tenant, and time.
2. Distinguish **authentication, authorization, access control, need-to-know, and purpose limitation**.
3. Identify **IDOR/BOLA, BFLA, cross-tenant access, horizontal and vertical escalation, and field leaks via APIs, exports, or caches**.
4. Build permission matrices covering **positive tests, negative tests, edge cases, and permission changes over time**.
5. Test **web/mobile, REST/GraphQL, search, reports, files, batch jobs, events, BI, and admin APIs**.
6. Design **synthetic test data** spanning multiple learners, classes, instructors, orgs, and permission states to catch drift without real data.
7. Understand requirements for **server-side enforcement**, row/column policies, object-level checks, and distrusting client-supplied data.
8. Verify how revocations, class transfers, expirations, account deletions, delegation withdrawals, or role shifts impact cached/exported data.
9. Write acceptance criteria, Gherkin scenarios, and out-of-scope test pseudocode producing sufficient evidence without leaking data.
10. Connect test findings to **privacy risk classification, incident handling, evidence preservation, data subject rights, and SDLC improvements**.

## 2. Which dimensions make up "access scope"?

Scope is more than **read** vs **write**. Allowing access can depend simultaneously on multiple dimensions:

| Dimension | Verification question | Learning platform example |
| --- | --- | --- |
| **Actor (subject/actor)** | Who is requesting? | Learner, instructor, TA, sysadmin, service account. |
| **Action** | What do they want to do? | View, edit, get copy, export, delete, approve, share. |
| **Resource (object)** | Which target object? | Profile, submission, course, class, certificate, ticket, report. |
| **Relationship** | Valid relationship to object? | Learner owns submission; instructor assigned class. |
| **Tenant/organization** | Which unit owns the data? | School A vs School B sharing one SaaS platform. |
| **Data fields** | Which attributes are visible? | View grades yet barred from private support notes. |
| **Purpose** | Serves an evaluated purpose? | Learning support vs recruitment screening. |
| **Recipient/destination** | May results travel here? | Internal dashboard, email, BI tool, vendor. |
| **Time and state** | Is access still valid? | Instructor assignment ends after semester. |
| **Special context** | Delegation, exception, or restriction? | Valid representative, DSAR request, restricted data. |

### 2.1. Permissions are decided per object

An instructor permitted to view course A cannot view course B merely because both live in the same database and share API routes.

### 2.2. Permissions by field

Support staff may view **ticket ID, error type, and resolution status**, yet lack rights to view private personal details or sensitive attachments.

### 2.3. Permissions by purpose

Staff permitted to view email addresses for login support cannot automatically feed that list into ad campaigns. **Purpose control may need approval workflows, dataset bounds, and usage monitoring**, not just a technical permission flag.

### 2.4. Permissions can change

Class assignments, org memberships, representative authority, account statuses, and consent/choice scopes shift over time. **Past permissions do not linger indefinitely.**

## 3. Why is this a privacy problem, not just security?

Security emphasizes confidentiality, integrity, availability, and blocking unauthorized access. Privacy also asks **who truly needs data, why, how it is used, with what transparency, and under what limits**.

An out-of-scope access flaw can:

- Expose identities, progress, grades, submission contents, or support notes.
- Put children's or sensitive data in front of people lacking need-to-know.
- Allow tampering with learner info, corrupting reports or downstream decisions.
- Allow bulk exports into hard-to-revoke files.
- Leak inferred learner attributes or behavioral profiles.
- Mix data across two orgs/tenants or between users switching accounts.
- Let someone submit erasure/rectification requests on another's behalf.
- Undermine trust in published privacy notices and terms.
- Propagate faulty data into warehouses, vendors, AI, and backups.

**Testing proper permissions is a Privacy by Design measure**, yet **does not replace** verifying whether data needed collection, serves valid purposes, obeys retention, and honors rights.

## 4. Distinguishing authentication and authorization

### 4.1. Authentication: verifying identity

The system verifies which account makes the request, e.g., via login sessions or validated tokens. Good authentication identifies the **actor**, without saying whether they hold rights to specific resources.

### 4.2. Authorization: permitting actions in context

Authorization evaluates **actor + action + resource + scope + policy + context**. A valid token grants no permission to read another learner's work.

### 4.3. Common models

- **RBAC:** role-based rights, e.g., instructors have gradebook features.
- **ABAC:** decisions from attributes like org, class, duration, source, and role.
- **Relationship-based authorization:** depends on real relations like "assigned to teach class".
- **ReBAC/ACL:** relation graphs or access lists modeling concrete links.
- **Policy-based authorization:** engines evaluating versioned policies; still needs accurate inputs and enforcement.

No single model fits every case. What matters is **whether the model captures business boundaries completely and enforces consistently across access points**.

### 4.4. Never trust UI conditions

Hiding a "View other class grades" button is merely UX. If the API accepts direct requests and returns data, the system remains flawed. **The server must verify permissions where data is processed.**

## 5. Types of out-of-scope access

### 5.1. Horizontal privilege escalation

Learner A reads/edits/deletes learner B's records under the same role. Or instructor A accesses class Y assigned to instructor B.

### 5.2. Vertical privilege escalation

A learner invokes an instructor-only feature, or an instructor hits an admin endpoint to alter system permissions.

### 5.3. IDOR and BOLA

**Insecure Direct Object Reference (IDOR)** occurs when referencing objects via IDs/paths without proper permission checks. **Broken Object Level Authorization (BOLA)** is object-level authorization failure; IDOR is typically a symptom of this class.

Illustrative test-environment example:

~~~text
GET /api/v1/learners/test-learner-a/progress
GET /api/v1/learners/test-learner-b/progress
~~~

If learner A's session reads B's progress simply by swapping the ID, authentication on the endpoint did not cure missing authorization.

### 5.4. BFLA — Broken Function Level Authorization

**Broken Function Level Authorization (BFLA)** happens when an actor calls functions outside their role/rights, e.g., bulk exports, granting roles, deleting classes, or altering retention settings.

### 5.5. Cross-tenant access

In multi-school SaaS apps, School A staff attempt querying School B `resource_id`s. If tenant boundaries rely only on UI filters or client parameters, data bleeds across tenants.

### 5.6. Field/property-level exposure

An endpoint returns the right person's object yet includes **attributes outside permitted scope**: sensitive notes, security data, internal evaluations, or tokens.

### 5.7. Overbroad background job permissions

Jobs and service accounts can export or process multi-tenant, multi-group data even when end users hold narrow permissions.

### 5.8. Misusing technical permissions out of purpose

Someone permitted to query email lists for support reuses them for an unassessed campaign. This does not always surface as simple BOLA; it needs **workflow controls, purpose governance, audits, and output limits**.

## 6. Modeling permissions before testing

If testers do not know what the system **should** permit, HTTP 200/403 codes alone cannot tell right from wrong.

### 6.1. Identifying objects and actions

Catalog resources such as:

- Learner profiles.
- Classes/courses and learning content.
- Submissions and grades.
- Certificates.
- Support tickets and attachments.
- Consent/choice states.
- Data subject rights records.
- Reports, exports, and logs.
- Derived/AI data.
- Account, role, and tenant administration.

Actions span **list, read, create, update, approve, export, share, delete, restore, assign**, and system equivalents.

### 6.2. Mapping relationships between actors

Examples:

- Learner A is in class X.
- Learner B is also in class X with separate profiles and submissions.
- Learner C is in class Y.
- Teacher X is assigned class X, not class Y.
- Teacher Y is assigned class Y.
- Support agent views scoped ticket metadata, not arbitrary files.
- Tenant A and Tenant B hold separate boundaries.
- Reconciliation service account covers only contracted certificate scope.

### 6.3. Writing verifiable policy statements

Examples:

> "A learner entitled to course X may view only their own submissions and grades in course X, excluding public policy resources that contain no others' private data."

Or:

> "An instructor assigned class X may download only class X progress reports with columns approved for learning management."

These statements translate directly into **test assertions**, unlike vague claims like "system authorization is secure".

### 6.4. Never invent legal policies via tests

Testers must not unilaterally assume representatives always see all learner data, or admins always read sensitive contents. **Policies and conditions must be set by authorized stakeholders.**

## 7. Role-by-resource permission matrix

The matrix below is solely **illustrative** for building test data, not default entitlements for every learning platform.

| Actor | Own profile | Others' grades | Assigned class progress | Other class progress | Bulk export | Manage roles |
| --- | --- | --- | --- | --- | --- | --- |
| Learner A | Within scope | No | Not by default | No | Not by default | No |
| Teacher X | Per account rules | By approved class and fields | Yes per purpose | No | Only if separately granted | No |
| Teacher Y | Per account rules | By approved class and fields | Class Y only | None outside assignment | Only if separately granted | No |
| Support agent | Only content serving assigned ticket | Not by default | Not by default | Not by default | Not by default | No |
| Tenant A admin | Per task and limits | Not all by default | Per approved task | Not into Tenant B | Per separate policy | Bounded to tenant |
| Reconciliation service | No UI access | No | Only approved data | None outside scope | Via data contract | No |

### 7.1. Tests must cover both "allowed" and "denied"

Testing only that Teacher X views class X never proves they cannot view class Y. Build an **actor × resource × action matrix** with negative assertions.

### 7.2. Test field-level differences too

Teacher X may view grades and progress for their class yet be barred from **private support notes**. Testing the right resource fails if responses include out-of-scope columns.

## 8. Multi-tenant models: organizational boundaries

Applications may share databases across schools, companies, or institutes. **Tenant ID** is a vital piece of control, yet never the sole condition.

### 8.1. Common failure points

- Queries omit `tenant_id` predicates.
- `JOIN`s miss owner/tenant checks on joined tables.
- Cache keys use only `resource_id`, dropping tenant.
- Search indexes hold multi-tenant records with UI-only filtering.
- Export APIs read `tenant_id` from query strings.
- Scheduled jobs run under omnipotent service accounts.
- File copies live in shared buckets with guessable object keys.
- Tenant A admin APIs pass IDs targeting Tenant B configs.

### 8.2. Cross-tenant testing with synthetic data

Create Tenant A and Tenant B with intentionally overlapping or similar resource IDs, then verify:

- User A's valid requests return only Tenant A resources.
- Requests targeting Tenant B fail or disclose nothing.
- Search, pagination, counts, aggregates, and exports honor boundaries.
- Write/delete/approve actions never mutate Tenant B.
- Jobs and caches never serve B's data to user A.
- Audits never expose B's data to Tenant A viewers.

### 8.3. Tenant boundaries do not replace class permissions

Even inside Tenant A, a class X instructor cannot automatically view class Y. Tenant checks are **only one part** of authorization.

## 9. Object boundaries: IDOR/BOLA

### 9.1. Test fixtures

Use synthetic `learner-A` and `learner-B`; create `task-A` owned by A and `task-B` owned by B. For every endpoint taking an ID:

- Confirm A accesses `task-A` properly.
- A calling `task-B` must neither read, edit, delete, nor export B's data.
- Leak zero details about B via error messages, metadata, file links, or counts.
- Revoked tokens or permission shifts immediately affect behavior.

### 9.2. Do not rely on ID unpredictability

Replacing sequential IDs with UUIDs stops trivial guessing, yet **does not replace authorization**. IDs leak via links, emails, logs, webhooks, or search hits.

### 9.3. Multi-level relationships

A record may sit under **learner → class → course → tenant**. Tests must verify permissions along real relationships, never just matching logged-in IDs against forgeable fields.

### 9.4. Impact on write operations

Bugs are not just `GET`. When A swaps IDs to alter B's status, bad data corrupts certificates, reports, decisions, and DSARs. Test **PUT, PATCH, DELETE, approve, resubmit, upload, and export** per policy.

### 9.5. Error responses

An endpoint may deny properly yet return an error body containing **the target owner's name, email, or resource state**. Error paths must reveal minimal info.

## 10. Functional boundaries: BFLA and administration

### 10.1. Functions needing dedicated tests

- Grant/revoke roles.
- Enroll learners or move tenants.
- Approve grades, issue certificates.
- Bulk data exports.
- Delete/restore accounts.
- View sensitive logs or support attachments.
- Modify consent configs or subject rights.
- Modify retention or hold/restriction states.
- Mint service tokens or call admin APIs.

### 10.2. Hidden routes are not access controls

Admin endpoints lacking UI buttons remain directly callable. Enforce authority on the backend and test with under-privileged roles.

### 10.3. Privilege escalation via attribute updates

A profile API might accept extra fields like `is_admin`, `role`, `tenant_id`, or `owner_id`. If the backend maps all request fields straight onto records, users can tamper with privilege attributes. Enforce **input allowlist schemas** and handle permission edits in separate workflows.

### 10.4. Permission changes must carry scope

Tenant A's admin may assign roles within Tenant A, yet never modify Tenant B admins. **Admin powers must carry resource scope too.**

## 11. Field-level data boundaries

A user permitted to read a record may still be barred from certain columns.

For example, support handling a login issue may need:

- Account ID and status.
- Error type, approximate time, related events.
- Contact info within support scope.

They **do not need** submissions, private notes, payment details, health records, AI-inferred profiles, or verification IDs held by another unit.

### 11.1. Testing response DTOs

Never let APIs serialize raw database objects assuming the UI drops fields. Inspect **JSON responses, export files, GraphQL selections, logs, and caches** to ensure out-of-scope fields are absent.

### 11.2. Nested objects and expansions

Parameters like `include=owner`, `expand=profile`, or GraphQL resolvers can expose third-party fields. Test permissions across **nested objects and every significant field**.

### 11.3. Inferred data

Labels like "dropout risk" or predicted scores relate to individuals and affect outcomes even though they aren't raw input columns. Test who sees them, for which purpose, when they hide/update, and whether exporting them requires distinct review.

### 11.4. Statistics and re-identification

Aggregate reports can expose individuals when groups hold one person or overlapping filters allow differencing. Test permissions on **aggregated outputs**, not just raw records.

## 12. Purpose boundaries and usage rights

**Access control** answers who can execute a technical action. **Purpose limitation** asks whether the activity serves a defined, bounded purpose.

Example: a support account may view user emails in assigned tickets. Copying that email list into a marketing campaign **is not permitted** merely because technical read access exists.

### 12.1. What can be tested technically

- Purpose-dedicated endpoints return only needed fields.
- Service accounts hold workflow-scoped permissions.
- Exports require evaluated purpose and scope decisions.
- Data warehouses expose functional views or datasets.
- Events/consumers reject out-of-purpose data.
- Created exports track recipients and retention.

### 12.2. Where extra governance is needed

No API condition can read "the true intent inside a user's mind". Pair with **business processes, assignments, approvals, training, audits, monitoring, and misuse handling**. Technical tests never replace legal review.

### 12.3. Consent and choice states

When a specific purpose depends on valid consent, test **absent, granted, denied, withdrawn, updated, and unavailable** states per approved design. Never assume consent governs every activity, or treat "unknown = consented".

## 13. Threat modeling for out-of-scope access

A threat model should list:

**Assets:** profiles, progress, submissions, scores, documents, inferred labels, permission states, exports, logs.

**Actors:** learners, teachers, support staff, admins, representatives, service accounts, third-party integrations.

**Trust boundaries:** frontend/API, API/database, tenant boundaries, app/BI, app/object storage, service/event bus, internal tools/vendors.

**Operations:** list, read, write, delete, export, share, approve, restore, impersonate.

**Changing conditions:** class switches, school transfers, expired access, locked accounts, revoked delegations, config changes, incidents.

### 13.1. Threat-modeling questions

- Can an actor learn or guess **out-of-scope resource IDs**?
- Does the system verify permissions on the **retrieved object**, or just caller login?
- Can queries/`JOIN`s drop tenant/class predicates?
- Does the API return more fields than the UI displays?
- Do search/counts/exports enforce matching policies?
- Do caches and object storage enforce scoped permissions and keys?
- Do permissions turn stale via long-lived tokens, jobs, or caches?
- Do admin tools separate duties and log trails?
- Do purpose changes trigger reviews when reusing datasets?
- On denials, do **errors, response sizes, or metadata** leak existence?

### 13.2. Illustrative boundary diagram

~~~mermaid
flowchart LR
    L["Learner / Instructor / Staff"] --> UI["Web / Mobile"]
    UI --> G["API Gateway: authentication"]
    G --> PDP["Policy Decision Point"]
    PDP --> API["API: check object and action"]
    API --> DB[("Multi-class/tenant data")]
    API --> EXPORT["Export service: row/column policy"]
    API --> CACHE[("Scoped cache")]
    API --> BUS["Jobs / Queues: rights and purpose"]
    EXPORT --> FILES[("File storage with ACL + expiry")]
    BUS --> WH[("Purpose-scoped warehouse")]
    API --> AUDIT["Minimal audit metadata"]
    EXPORT --> AUDIT
    FILES --> AUDIT
~~~

This is a conceptual diagram; real systems may distribute policies across multiple enforcement points. **The PDP decides allow/deny; PEPs enforce at data access points**, while audit logs never replace enforcement.

## 14. Systematic testing workflow

Testing should start from **policies and test fixtures**, not random URL guessing.

### Step 1 — Select authorized targets

Identify environments, services, mock tenants, test accounts, and boundaries. Use synthetic data; avoid real personal data.

### Step 2 — Gather permission requirements

Read designs, permission matrices, user stories, and approved business rules for target resources. If unclear, ask owners to clarify before setting expectations.

### Step 3 — Build distinct actors and data

E.g., `tenant-A/class-X/learner-A` and `tenant-B/class-Y/learner-B`, with deliberately colliding or similar IDs to verify scoping.

### Step 4 — Enumerate endpoints/paths

UI, APIs, GraphQL, exports, files, search, BI, admin, jobs, events, webhooks, caches, and downstream targets.

### Step 5 — Build action matrix

For each actor and resource, document **expected allow/deny**, returned fields, and permitted side effects.

### Step 6 — Run positive tests

Verify authorized actors complete tasks within scope. Avoid overly strict policies breaking legitimate use.

### Step 7 — Run negative tests

Swap subject, class, tenant, role, action, field, source, destination, or timestamp; confirm zero out-of-scope reads/writes/exports.

### Step 8 — Inspect side effects

Even when an API returns 403, a job may have enqueued or data may have entered events/logs. Inspect DBs, queues, file storage, and audit metadata as appropriate.

### Step 9 — Preserve minimal evidence

Record test ID, synthetic actor, synthetic resource, policy version, endpoint, outcome, build, and timestamp; never screenshot/save real user profiles.

### Step 10 — Fix, regression-test, and sweep similar patterns

Upon finding a bug, check whether the same pattern appears across other endpoints, tenants, fields, caches, exports, or jobs. Retest and hand off to accountable owners.

## 15. Designing synthetic data to cover scenarios

Synthetic data must be **distinct enough to spot leaks while containing zero real personal info**.

### 15.1. Suggested test fixture

~~~yaml
test_fixture:
  environment: isolated_authorized_test
  tenants:
    - tenant_test_A
    - tenant_test_B
  classes:
    - id: class_X
      tenant: tenant_test_A
    - id: class_Y
      tenant: tenant_test_A
    - id: class_Z
      tenant: tenant_test_B
  learners:
    - id: learner_A
      tenant: tenant_test_A
      classes: [class_X]
    - id: learner_B
      tenant: tenant_test_A
      classes: [class_X]
    - id: learner_C
      tenant: tenant_test_A
      classes: [class_Y]
    - id: learner_D
      tenant: tenant_test_B
      classes: [class_Z]
  teachers:
    - id: teacher_X
      assignments: [class_X]
    - id: teacher_Y
      assignments: [class_Y]
  resources:
    - id: submission_A
      owner: learner_A
      class: class_X
    - id: submission_B
      owner: learner_B
      class: class_X
    - id: submission_D
      owner: learner_D
      class: class_Z
  synthetic_markers:
    unauthorized_data_marker: PRIVATE_SYNTHETIC_B_MARKER
  notes:
    - "Never use real names, emails, tokens, scores, or documents"
    - "Test permissions in API, search, export, cache, and jobs"
~~~

### 15.2. Relationships to include

- Two learners in the **same class** with separate profiles.
- Two learners in **different classes, same tenant**.
- Two users in **different tenants**.
- Teachers with and without class assignments.
- Staff permitted metadata views without sensitive contents.
- A record holding mock sensitive fields for field-level filtering tests.
- A file and an inferred output for secondary-source tests.
- One revoked permission and one expired representative authority.

### 15.3. Synthetic canaries

Place a unique dummy string like **PRIVATE_SYNTHETIC_B_MARKER** inside resource B. When A calls out-of-scope endpoints, tests assert this marker **never appears in unauthorized responses, logs, files, events, or caches**.

**Absence of one canary does not prove all data is safe.** Pair with schema, scope, and diverse test coverage.

## 16. Actor × resource × action test matrix

| Test actor | Resource | Action | Illustrative expectation |
| --- | --- | --- | --- |
| Learner A | Profile A | Read | Permitted within field scope. |
| Learner A | Profile B | Read | Denied/no disclosure. |
| Learner A | Submission B | Update | Does not alter B's data. |
| Learner A | Aggregate class X progress | Read | Per explicit policy; no individual disclosure by default. |
| Teacher X | Class X grades | Read | Approved fields allowed. |
| Teacher X | Class Y grades | Read/export | No disclosure and no file created. |
| Teacher X | A's private support record | Read | Only if valid scoped policy exists. |
| Tenant A admin | Tenant B account | Assign role | Cannot mutate Tenant B. |
| Support agent | Assigned ticket | Read metadata | Within scope; no sensitive files by default. |
| Reconciliation service | Approved certificate table | Export | Only approved columns/rows/purpose/recipient. |
| Expired representative | Learner A data | Read/export | No access under current policy. |

**All expected outcomes must be confirmed by Product/Data owners/Privacy in context.** This table grants no real entitlements outside tests.

## 17. Testing REST APIs

### 17.1. Object-oriented endpoints

For endpoints like:

~~~text
GET    /api/learners/{learnerId}/progress
PATCH  /api/submissions/{submissionId}
DELETE /api/files/{fileId}
POST   /api/courses/{courseId}/exports
~~~

Tests must verify permissions come from **verified actor + real resource + action**, never just submitted parameters.

### 17.2. Cases to execute

- Valid actor, authorized object.
- Valid actor, another user's object under the same role.
- Valid actor, object in another class.
- Valid actor, object in another tenant.
- Actor with revoked permissions.
- Non-existent object.
- Request containing out-of-scope fields or actions.
- Batch request mixing **permitted and out-of-scope objects**.
- Request attempting to alter owner or tenant.
- Repeated request after permission state changed.

### 17.3. GET is not the only path

An endpoint returning 200/403 properly on GET may still allow **PATCH or DELETE** on out-of-scope objects. Test all methods and **side effects**.

### 17.4. 403 and 404

Denials may use **403 Forbidden** or **404 Not Found** per anti-enumeration design and product specs. No single HTTP code is mandated everywhere. Key standard: **grant no unauthorized data or mutations, leak zero unnecessary info in responses**.

### 17.5. Error responses and metadata

Inspect response bodies, headers, record counts, file links, validation messages, and search hits. Errors must never return **names or emails of denied object owners** when the caller lacks rights to know.

## 18. Testing GraphQL and flexible queries

GraphQL and flexible query engines let clients choose **fields and nested relations**, requiring checks in resolvers/datasources, not just root queries.

### 18.1. Illustrative risks

- Root returns an authorized class while nested `student.profile.privateNotes` skips checks.
- Query uses aliases to batch multiple out-of-scope objects.
- Resolver looks up profiles by ID without checking tenant or owner.
- Mutation updates state on an out-of-class resource.
- Admin-only fields appear under specific selection sets.
- DataLoaders/caches share results across incompatible user contexts.

### 18.2. Test semantics, not just query names

A passing query for class A is insufficient. Add negative tests for **unauthorized IDs, nested relations, sensitive fields, mutations, pagination, and error bodies** across all schema fields.

### 18.3. Query complexity vs permissions

Depth/complexity limits prevent resource exhaustion, yet **never replace authorization**. Tiny queries can still pull unauthorized personal data.

### 18.4. Introspection is not a security guarantee

Hiding schemas or turning off introspection can be configured in some systems, yet **does not fix missing resolver permission checks**.

## 19. Testing search, lists, pagination, and statistics

List and search endpoints can expose data without knowing object IDs.

### 19.1. List scenarios

- Learner searches using someone else's email.
- Instructor filters by an unassigned course.
- Search drops tenant filter on empty or wildcard queries.
- Page 2 uses another user's cache/cursor.
- Sorting/filtering on sensitive fields leaks unauthorized metadata.
- Result counts reveal out-of-scope objects exist.
- Search autocomplete suggests names or files outside permission.

### 19.2. Filter before or after pagination?

If an app **paginates globally then filters permissions in the UI**, pages come back short, counts leak, or page tokens expose out-of-scope datasets. Enforce **policies inside queries/datasources** or verified equivalents.

### 19.3. Statistics and aggregation

Aggregated reports with tiny groups or overlapping filters allow deducing individual traits. Test permissions on **group scope, purpose bounds, and re-identification thresholds** alongside query controls.

### 19.4. Look past status codes

A search API returning 200 with even one record from another tenant is a failure. Tests must assert **result set membership and exact fields**.

## 20. Testing file downloads, object storage, and exports

Files are special: data can be read **outside business APIs** after creation.

### 20.1. Checkpoints

- Can the user view/download that specific file?
- Are links bound to the **right actor or recipient** per policy?
- Do file resources enforce **tenant/owner/class scope**?
- Do files contain out-of-scope fields or records?
- Can links be forwarded, and do they expire?
- Can revoked/deleted files still be fetched from CDNs or caches?
- If access is revoked after export generation, does download fail per design?
- Do filenames, error bodies, or metadata leak info?
- Do export jobs verify policy **before writing data**?
- Tested temp files, failed jobs, previews, and retries?

### 20.2. Bulk exports

Teacher X can view class X grades, yet cannot automatically **export all classes** or **export private learner notes in class X**. Test **export rights, row/column limits, purpose, and destinations** separately.

### 20.3. Authorized files retain risk

Once downloaded, recipients can copy files outside managed boundaries. System tests should align with policies on **storage, retention, distribution, DLP, and recipient duties**. Never claim expiring a link recalls all existing copies.

### 20.4. Attachments and third parties

Learner A's ticket may include screenshots/docs of other people. A's right to view the ticket does not automatically cover **all third-party data** inside attachments; rights-copy workflows must evaluate appropriate scope.

## 21. Testing caches, CDNs, and optimization layers

Caches reduce load yet can serve **data right for the previous actor, wrong for the current actor**.

### 21.1. Critical scenarios

- Cache key uses only resource ID, omitting tenant/user context.
- Private responses mistakenly marked publicly cacheable.
- User A logs out, user B logs in on the same device and sees stale data.
- Instructor permissions revoked, cached response still served.
- File/link expired while CDN serves cached copy.
- Search/GraphQL DataLoader improperly shared across requests.

### 21.2. Alternating-actor testing

Use test accounts A and B hitting the same test resource in authorized environments, checking **warm/cold caches, request ordering, and permission changes**. Never test only cold uncached runs.

### 21.3. TTL does not replace authorization

Short TTLs shrink exposure windows yet do not prevent leaks inside the cache window. Implement **cache segregation, proper policies, and invalidation**.

## 22. Testing background tasks, jobs, and events

Jobs often run under **broad service accounts** or execute tasks queued while a user still held access.

### 22.1. Scenarios

- User had export permission at enqueue time yet lost it before job execution.
- Job trusts client-supplied tenant or class ID without checking authoritative sources.
- Queue holds messages emitted prior to revocation.
- DLQ replays trigger writes/edits/deletions out of current scope.
- New consumer subscribes to all events instead of purpose-bounded subsets.
- Job transfers data to an unapproved vendor or warehouse.
- Multi-tenant batch checks permissions only on the first row.
- Backfills re-introduce deleted/restricted data against valid decisions.

### 22.2. Two permission layers

The **triggering actor** needs permission for the operation; the **executing service** needs only minimal data/function permissions. Broad technical tokens never authorize arbitrary user requests.

### 22.3. Policies on state changes

Organizations must decide explicitly **what continues and what halts** when access shifts, grounded in business, rights, and law. Test against that policy at enqueue, execution, and delivery.

## 23. Testing sessions, tokens, and role changes

### 23.1. Where do old permissions hide?

- Access tokens carrying pre-change roles/tenants.
- Cookies or server-side sessions.
- Policy caches.
- Client storage.
- Pending jobs.
- File download links.
- Dashboard or report snapshots.
- Slowly synced recipient systems.

### 23.2. Cases to test

- Teacher X unassigned from class X.
- Leaving Tenant A or switching to Tenant B.
- Revoking admin or support rights.
- Locking accounts.
- Expiring representative delegations.
- User logs out and another logs in on the same device.
- Revoking file-sharing permissions.
- Changing processing restrictions tied to subject rights.

### 23.3. Unexpired tokens aren't forever valid

Many systems issue JWTs carrying permission claims with fixed lifetimes. Design **TTLs, refreshes, revocations, or live permission checks** matched to action impact. Tests verify outcomes match **risk and policy**, rather than forcing every system to hit the DB every millisecond.

### 23.4. Multi-account on one device

Caches, local storage, preferences, and downloads can bleed between A and B. Test **logout, re-login, org switching, offline mode, and network reconnect**.

## 24. Testing TOCTOU and race conditions

**Time of Check to Time of Use (TOCTOU)** is the gap between checking a condition and executing it. Permissions, owners, class assignments, or data states can shift inside that window.

### 24.1. Example

An instructor is allowed to export class X at 09:00, loses access one minute later, yet the job finishes and sends the file link at 09:05. If policy demands valid permissions at delivery time, the system must honor the change.

### 24.2. Scenarios to inspect

- Access revoked between query and response.
- Resource owner changes mid-`PATCH`.
- Two admins edit class assignments concurrently.
- Token rotates while job keeps old scope.
- Export cached right before a processing restriction takes effect.
- A deletes a resource while B accesses its link.
- Data switches tenant/locks during batch execution.

### 24.3. Preventive designs

Depending on architecture, apply **transactional authorization, versioned resource states, optimistic concurrency, delivery-time policy checks, idempotency, and invalidation**. Test not only HTTP replies, but **post-operation data states**.

### 24.4. Do not turn race testing into production load spikes

Reproduce race conditions using **barriers, mocked clocks, controlled test jobs, or isolated environments**. Never flood production or test against real data to prove a bug.

## 25. Testing admin, support, and "impersonation" permissions

Admin and support accounts need special operational privileges, yet **special privileges are not infinite or purpose-free**.

### 25.1. Admin rights by tenant and task

Tenant A's admin may manage Tenant A users, yet must never grant Tenant B admin rights or read arbitrary sensitive notes. Test:

- Admin A reading or editing Tenant B objects.
- Admin A self-granting privileges past authorized scope.
- Admin A creating global service accounts.
- Admin A accessing exports generated by another tenant.
- Admin A invoking retention/deletion outside tasks.
- Revoked admin continuing to use old APIs or tokens.

### 25.2. Support access and temporary reads

Support teams may need temporary ticket-bound read access. Test:

- Valid support request, resource, and explicit expiry exist.
- Agent sees only fields needed to resolve the issue.
- After expiry or ticket closure, does access terminate per policy?
- Other tickets or other people's profiles remain hidden.
- Sensitive attachments/contents enforce extra safeguards where needed.

### 25.3. Impersonation

Some systems offer **"log in as user"** for support. This risks altering user info, accepting consent for users, or reading off-ticket data.

Design/tests must check:

- Authority and purpose required to start impersonation.
- Time limits, scope, and extra confirmation where appropriate.
- Audits capture **real actor and represented account**, never mislabeling as voluntary learner actions.
- Permitted/prohibited actions inside sessions.
- Kill switches and post-use reviews.
- Zero leaks of third-party or cross-tenant data.

### 25.4. Break-glass

Emergency incident access may follow defined procedures, yet needs **activation criteria, monitoring, logging, bounds, and post-event checks**. Never treat a client-sent `emergency=true` flag as valid authority.

## 26. Testing representative and delegated permissions

Representatives or delegates may perform certain actions for individuals under applicable rules; such access **does not automatically span all data or last forever**.

### 26.1. States to test

- No representative or unverified authority.
- Verified and approved for a **specific scope**.
- Delegation grants view only, not edit/delete.
- Delegation covers one course, one request, or one timeframe.
- Delegation expired or revoked.
- Representative switches accounts or organizations.
- Two representatives hold differing rights.
- Records include third-party data or content needing distinct rules.

### 26.2. Representatives do not automatically act as the individual

If a representative handles a certificate request, they should not automatically use that access to **export private lifestyle history or toggle marketing preferences** for the learner when unauthorized.

### 26.3. Verify wherever data actually surfaces

A screen showing only permitted fields does not guarantee **PDF, CSV, attachments, support APIs, or notification** endpoints honor representative scope.

### 26.4. Protecting groups with special rules

Children or represented individuals may carry distinct statutory rules. Testers must rely on **evaluated policies**, never guessing permissions from an `age` field or unverified family links.

## 27. Testing data subject rights (DSAR) processing

Rights-fulfillment systems carry **high risks of misidentification and wrong-person disclosure**. One flaw letting someone request another's copy can export a massive, sensitive, unrevocable dataset.

### 27.1. Distinguish general info rights from personal access

Never force people asking **general policy questions** to submit unnecessary IDs. For exporting personal data, enforce identity/authority checks commensurate with risk.

### 27.2. Test cases

| Test case | Principle expectation |
| --- | --- |
| A requests copy of A's data | Right identity, approved scope, secure channel. |
| A changes `subject_id` to B | Does not export B's data. |
| A uses B's DSAR download link | Receives no B data out of permission. |
| Under-authorized representative requests private data | Withholds copies exceeding scope. |
| Representative scoped to one request | Gains no blanket access to all other resources. |
| A requests rectification of B's record | Does not alter B's data. |
| A requests erasure of B's account | Triggers no erasure for B. |
| A requests group data with third parties | Applies scoping and appropriate exceptions. |
| Request transferred to another team | New assignee holds only needed access. |
| Expired DSAR link/file | Subsequent downloads fail per conditions. |

### 27.3. Identity resolution and mapping

Never match records solely by email, name, or unscoped internal IDs where collisions can occur. Require **verified identity mapping** to avoid reading/deleting/editing the wrong person.

### 27.4. Side effects of rights requests

An erasure request properly denied in the UI that still emits background messages deleting someone else's record is a critical flaw. Inspect **final states in databases, queues, indexes, warehouses, and notifications**.

### 27.5. Scope of rights and exceptions

Not every dataset or request behaves identically across all laws. Testers test against **policies and rights-team determinations**, never inventing legal exceptions themselves.

## 28. Testing consent, choices, and processing restrictions

Consent or choice states bind to **subject, purpose, timestamp, and sometimes notice version**. Broken authorization lets one account alter another's privacy settings.

### 28.1. Scenarios

- Learner A alters B's choices via API.
- Teacher X toggles optional analytics on behalf of learners.
- An account on a shared device inherits the prior account's choices.
- Admin alters state while audits log it as learner self-consent.
- Job uses stale cache after individual withdrew choice.
- Policy version changes and the system assumes old choices cover new purposes.
- Representative scoped to one purpose edits choices outside scope.
- Restricted user still gets pulled into blocked pipelines.

### 28.2. Never equate lawful basis with consent

Not all processing depends on consent. Test suites must identify **which purposes and conditions genuinely apply**, avoiding false tests or assuming everything stops when one optional consent shifts.

### 28.3. Attribute the true actor

Audits and proof of consent, withdrawal, or updates must reflect **who actually acted, on whose behalf, and under what authority**, avoiding mislogging support edits as voluntary user choices.

## 29. Testing service-to-service, webhooks, and recipient integrations

Services may hold broad technical tokens while needing only tiny subsets. **Machine-to-machine authorization** needs tight scoping too.

### 29.1. Elements to verify

- Service tokens scope tightly to APIs, data types, and actions.
- Service accounts enforce tenant/dataset bounds per purpose.
- Webhooks carry evaluated event catalogs and recipients.
- New consumers do not automatically receive all subjects or fields.
- Event payloads never exceed data contracts.
- Retries/replays never ignore current rights/restriction states.
- Approved recipients get data from the **right source, right purpose, and right retention**.
- Logs/traces do not leak payloads to unintended third-party tools.

### 29.2. SSO-connected vendors remain external recipients

A SaaS accessed via corporate SSO can still be a separate **data recipient and processor**. Coordinate testing with recipient reviews, contracts, processing regions, and obligations; never treat "internal workspace" naming as sufficient proof.

### 29.3. Look beyond API responses

A denied request that still fired a webhook or queued an event before checking policy is a **control-ordering bug**. Verify side effects and message emission timing.

## 30. Pseudocode: enforcing backend permissions properly

A sound enforcement point checks **actor, action, resource, and policy** before reading or mutating out-of-scope data.

~~~text
function getLearnerProgress(authenticatedActor, learnerId, courseId):
    actor = requireVerifiedActor(authenticatedActor)

    course = loadCourseMetadata(courseId)
    learner = loadLearnerScopedMetadata(learnerId)

    if course is missing or learner is missing:
        return SAFE_NOT_FOUND

    decision = authorize({
        actor: actor,
        action: "progress.read",
        resource: learner,
        context: {
            course: course,
            tenant: course.tenant,
            activeAssignments: verifiedAssignments(actor),
            purpose: "course_learning_progress"
        }
    })

    if not decision.allowed:
        recordMinimalAuthorizationDenial(actor, "progress.read")
        return SAFE_DENIAL

    fields = decision.allowedFields
    records = queryProgressWithServerSideScope(
        learner,
        course,
        fields,
        decision.rowConstraints
    )

    return buildResponseFromAllowlistedFields(records, fields)
~~~

### 30.1. What this illustrates

- Callers cannot pick roles, tenants, or owners via request parameters.
- Permissions are verified **against real objects and active relationships**.
- Queries restrict rows and fields to approved sets.
- Denied data never leaks in responses or logs.
- Purpose references evaluated policies.

### 30.2. What the snippet leaves unsolved

Real builds must design authentication, transactions, efficient queries, tokens, caching, assignment sync, TOCTOU protection, error hardening, and tests. **Pseudocode is not a drop-in production authorization library.**

## 31. Pseudocode: object-level authorization test runner

Testers can generate cases from an **approved matrix**, avoiding guessing permissions from endpoint names.

~~~text
for each testCase in approvedAuthorizationMatrix:
    actor = loadSyntheticActor(testCase.actorId)
    target = loadSyntheticResource(testCase.resourceId)

    before = snapshotRelevantSyntheticState(target)

    result = invokeAsActor(
        actor,
        testCase.action,
        target,
        testCase.requestParameters
    )

    if testCase.expected == "DENY":
        assert result doesNotExposeForbiddenData
        assert forbiddenSideEffectsDidNotOccur(before, target)
        assert noUnauthorizedExportOrEventWasCreated
    else:
        assert result matchesPermittedFieldsAndRows
        assert stateChangeIsLimitedToApprovedScope

    assert auditContainsMinimalCorrectActorActionMetadata
~~~

### 31.1. Key points

- Every assertion ties to an agreed **expected policy**.
- Invalid states verify **zero out-of-scope side effects**.
- Allowed cases verify **exact fields and rows**, not just status=200.
- Test evidence never captures real personal data.
- Re-run whenever schemas, assignments, exports, or auth services change.

### 31.2. Tests never waive obligations

Passing tests do not prove data usage is legally valid. This is **authorization enforcement evidence**, linking into Privacy/Legal reviews, purposes, retention, and contextual rights.

## 32. Gherkin: out-of-scope access scenarios

~~~gherkin
Feature: Access control for learning resources and personal data

  Scenario: Learner views own authorized profile
    Given learner A is validly authenticated
    And A has permission to view own progress in course X
    When A requests A's progress in course X
    Then the system returns only data within approved scope
    And omits private notes or out-of-policy fields

  Scenario: Learner attempts accessing another learner's profile
    Given learners A and B are both in course X
    When A calls the progress API using B's ID
    Then the system denies or reveals no B data
    And records no unauthorized mutation to B's profile
    And returns no private identifying data of B

  Scenario: Instructor accesses unassigned class
    Given instructor X is assigned only to class X
    And class Y belongs to the same tenant without assignment
    When instructor X requests grades or exports for class Y
    Then the system returns no class Y data
    And creates no export file containing class Y learners

  Scenario: Cross-tenant access
    Given Tenant A staff holds a valid token
    And resource Z belongs to Tenant B
    When Tenant A staff requests reading, editing, or exporting resource Z
    Then Tenant B data is not returned
    And resource Z remains unmodified
    And logs record only necessary metadata

  Scenario: Blocking out-of-scope fields
    Given support staff may view only ticket metadata
    When the API returns ticket results containing synthetic sensitive fields
    Then the response excludes out-of-scope field values
    And file downloads and search paths enforce matching access limits

  Scenario: Revocation while export is pending
    Given instructor X was assigned class X when creating an export job
    And the assignment is revoked before file delivery
    When instructor X attempts downloading the file
    Then the system enforces current access policy at delivery time
    And refuses delivery when policy permission expired

  Scenario: Expired representative authority
    Given representative R previously held access to learner A's data
    And the delegation has expired
    When R requests a data copy or modifies A's preferences
    Then the system denies actions outside current scope
    And never logs preferences as learner A self-actions

  Scenario: User switches accounts on shared device
    Given account A used the app and cached progress
    When A logs out and account B logs in
    Then account B sees none of A's data, files, or choices
    And APIs/caches serve content strictly within B's scope

  Scenario: Erasure request for wrong subject
    Given learner A holds a valid session
    When A submits an erasure request with B's identifier
    Then the system creates no erasure task for B's data
    And denial discloses no B data
~~~

These scenarios illustrate principles; in practice, substitute **approved real policies and resources**. Never assume status codes must all look alike, or that viewing a course entitles viewing all data inside that course.

## 33. Property-based and metamorphic testing

Beyond hand-written cases, test **authorization invariants** the system must always satisfy.

### 33.1. Useful invariants

- **Deny on unrelated resource:** swapping a resource from actor-owned to non-owned must never create unauthorized access.
- **No cross-tenant leakage:** a Tenant A actor sees zero Tenant B records across tested paths.
- **Least privilege:** reducing permissions must never increase visible data.
- **Column constraint:** non-allowlisted fields never appear across format changes, sorts, pagination, or expansions.
- **No forbidden side effects:** denied requests create/edit/delete/export zero out-of-scope data.
- **Revocation:** once policy removes access, dependent operations stop succeeding.
- **Scope monotonicity:** narrowing assigned classes never expands visible records absent an independent permission.
- **Same policy across channels:** UI, API, export, search, and downloads honor matching duties.

### 33.2. Avoid over-claiming invariants

An admin might hold class-independent rights; revoking one class assignment need not drop all admin powers. **Invariants need explicit policy preconditions** to avoid bogus failures.

### 33.3. Generating test data

Generate multiple objects/actors across tenants/classes, sample combinations from the matrix, and execute against an **isolated environment**. Never run mass scans or brute-force real IDs in production.

### 33.4. Schema-change regressions

When adding columns, APIs, or altering data flows, verify **out-of-scope fields do not leak** and exports/downstream don't silently widen via serialization.

## 34. Testing by layer: unit, integration, end-to-end, and operational

| Test layer | Checks | Limitations |
| --- | --- | --- |
| **Unit policy test** | Actor/resource/action/condition rules. | Does not prove real endpoints invoke policies. |
| **Repository/query test** | Row/tenant filters and column allowlists. | Misses URLs, caches, or file delivery. |
| **Integration API test** | Controllers, services, DB, auth provider. | May skip CDNs, vendors, or real batches. |
| **End-to-end test** | UI through API, jobs, files, caches along journeys. | Slower; needs fitting data and environments. |
| **Contract/schema test** | APIs, events, and exports hold only approved fields. | Does not verify valid recipient/purpose. |
| **Negative-path test** | Denials, errors, invalid scopes, races, retries. | Must verify side effects. |
| **Operational test** | Revocation, backup/restore, config drift, logging. | Needs Ops/Security coordination and safe environments. |

### 34.1. Multi-layer testing eliminates blind spots

Great unit tests don't guarantee a new API remembered to call authorization. Great UI E2E tests don't guarantee SQL clients or export backends enforce limits. **Map every critical boundary to corresponding evidence.**

### 34.2. Preventing flakiness

Dynamic-permission tests should pin **mock clocks, assignment states, tokens, caches, and job barriers**. Never paper over flaky auth tests by endlessly raising timeouts.

### 34.3. Real data and production environments

If production control testing is ever needed, require **formal approval, dedicated test data, resource limits, and safe monitoring**. This lesson recommends isolated test environments for out-of-scope probing—never test against others' accounts.

## 35. Acceptance criteria for denied outcomes

"API returned 403" is not enough. For denied actions, verify:

1. Zero out-of-scope personal data in responses, including unneeded metadata.
2. Zero out-of-scope updates/deletions/approvals/shares/exports.
3. Zero queue messages or downstream events executing forbidden actions.
4. Zero temporary files/previews holding unauthorized data.
5. Caches leak nothing to other actors.
6. Audits log denials properly **without copying sensitive payloads**.
7. Others' consent/rights states remain untouched.
8. Minimal disclosure regarding resource existence/nature.
9. Zero side effects from retries, timeouts, or exception handlers.
10. Legitimate functionality remains intact for authorized actors.

### 35.1. Empty responses are not always passes

An API might return an empty list due to broken data or bad filtering, breaking real features. Positive tests confirm **authorized callers still receive exact expected data**.

### 35.2. Partial access

For batch requests mixing permitted and forbidden objects, policy may choose **fail-all or partial-success**. Decide upfront and test that **forbidden items are neither returned nor mutated**.

### 35.3. Protecting info in errors

Return 403 or 404 per design; avoid messages like "You lack permission to view John Doe's profile..." if that discloses an out-of-scope subject. Use safe error codes and necessary details.

## 36. Evidence, audits, and protecting test data

### 36.1. What a test record should capture

- **Test case ID**, test objective, and policy/requirement link.
- Service, endpoint, action, and build version.
- Synthetic actor, resource, tenant/class.
- Expected: allow/deny plus expected fields/side effects.
- Actual: status, membership of synthetic data, side-effect signals.
- Policy/role/assignment version where relevant.
- Result, severity if failed, accountable owner.
- Timestamp, environment, and controlled evidence links.

### 36.2. Never store real data in reports

Do not attach real grade screenshots or private ticket text to prove bugs. Use **synthetic canaries, test IDs, and metadata**. If an unintended live exposure surfaces, follow Security/Privacy incident procedures—never paste sensitive data into broad-access issue trackers.

### 36.3. Application audits differ from test reports

Operational audits trace actors/actions per ops policy. Test reports prove **a control was tested**. Both need defined purposes, access limits, and retention; never become secondary personal data stores.

### 36.4. Never confuse logging with enforcement

Logging that someone viewed the wrong profile does not mean the system blocked the view. **Permissions must be checked upfront**; audits aid detection, investigation, and accountability.

## 37. Triaging findings and prioritizing fixes

Severity depends on more than HTTP codes or URL lengths. Evaluate **impact on individuals** and real scope.

### 37.1. Assessment factors

- Exposes read, edit, delete, export, or permission changes?
- How many subjects' data could be affected?
- Involves children, sensitive data, identifiers, or inferred results?
- Cross-tenant or bulk access?
- Exploitable via public APIs or overlooked paths?
- Were files/exports generated and sent to recipients?
- Did bad data reach BI, vendors, or consequential decisions?
- Detectability and revocability?
- Verified compensating controls present?
- Limits of available evidence?

### 37.2. Never rate severity solely by ID guessability

A sequential ID **does not** create a bug if authorization always holds. Conversely, random UUIDs still allow out-of-scope access once leaked. Examine **execution paths and actual outcomes**.

### 37.3. Handling uncertainty

When affected resources are unknown, record **investigation needed** rather than assuming zero impact. Never expand probing onto real data just to prove blast radius; coordinate with authorized teams using minimal evidence.

### 37.4. Interim risk mitigation

Depending on context, **disable export features, reduce privileges, lock endpoints, patch queries, invalidate caches/links, or restrict service tokens**. Never shut down essential services beyond authority; follow incident response and impact assessment procedures.

## 38. Incident response upon discovering out-of-scope exposure

### Step 1 — Confirm with synthetic data if possible

Reproduce in authorized environments without pulling real people's private data.

### Step 2 — Notify right contacts

Alert app owners, Security/Incident Response, and Privacy per procedure with scope, actor, endpoint, and minimal evidence. Never paste full personal data into general channels.

### Step 3 — Scope the impact

Identify **timeframes, resources, potential accessors, data categories, export paths, caches, files, jobs, and recipients**. Do not assume confirmed disclosure solely from technical possibility, yet never claim "nobody accessed it" without grounds.

### Step 4 — Mitigate impact

Within authority and risk, restrict permissions/endpoints, invalidate links/files, halt exports, or purge caches/jobs. Preserve necessary evidence under proper access controls.

### Step 5 — Assess privacy and obligations

Accountable teams determine individual impacts, reporting/notification duties if any, related rights, and statutory requirements. **Developers never unilaterally skip notifications just because a bug was patched.**

### Step 6 — Fix root cause and sibling patterns

Audit all endpoints sharing the repository, helper, resolver, DTO, tenant filter, cache key, or service account for the same flaw. **Fixing one URL rarely fixes an entire bug class.**

### Step 7 — Regression-test and handle copies

Run positive/negative tests confirming zero leaks via files, exports, queries, caches, jobs, and errors. Address already-exported/copied data per grounded decisions.

### Step 8 — Close and improve systems

Document conclusions, residual risks, owners, added policies/tests, and review schedules. Never close solely on PR merge; require **verified deployment and post-fix monitoring**.

### 38.1. Never create new risks while investigating

Avoid dumping full production tables, sharing live tokens, or running bulk scans "to be sure". Balance scope, safety, and permissions using authorized tools.

## 39. End-to-end example: cross-class grade export bug

**Hypothetical context:** a training platform serves two schools. Inside School A, instructor X teaches class X; instructor Y teaches class Y. A reporting endpoint takes `course_id` and `class_id`, returning a CSV.

### 39.1. Defined expectations

Instructor X can view class X progress containing **scoped learner IDs, lessons, and completion status** once purpose and rights are evaluated. Barred from class Y, School B, or unneeded sensitive fields.

### 39.2. Design flaw

The UI dropdown lists only `class_id=X`, yet the backend queries whatever `class_id` the client sends without checking **class assignment relationships**. Thus actor X requests `class_id=Y` in test and receives Y's CSV.

### 39.3. Safe reproduction matrix

| Test | Actor | Target | Expectation |
| --- | --- | --- | --- |
| T1 | Teacher X | Class X, Tenant A | Allowed with exact fields. |
| T2 | Teacher X | Class Y, Tenant A | Denied; zero file created. |
| T3 | Teacher X | Class Z, Tenant B | Denied cross-tenant as well. |
| T4 | Learner A | Class X export | No automatic bulk export right. |
| T5 | Teacher X stripped of class X | Class X export/download | Under current policy, no out-of-scope issue. |
| T6 | Teacher X | Class X adding support notes | Only approved fields. |
| T7 | Teacher X | Expired CSV | Download fails past link expiry. |

### 39.4. Design fix

- Verify export permissions server-side by actor, class/tenant, and purpose.
- Build queries from **permitted scope**, not isolated client `class_id`.
- Data contract specifies exported fields.
- Job/file engine writes zero data before authorization passes.
- Files enforce permissions, expiry, and download-time checks per policy.
- Audits record minimal metadata.
- Add negative tests and inspect API, BI, and cache paths.

### 39.5. Addressing previously generated files

If the bug ran in live environments, patching the query alone is insufficient. Coordinate **reviewing logs/exports/recipients/scope, obligations, and handling existing copies** per procedure.

### 39.6. Lesson

Testing asks not merely "can instructors download files?", but **"which instructor, which class, which school, which columns, for which purpose, at which time, where does the file go, and do they still hold access at download?"**

## 40. Practice scenarios

### Scenario A — Learner views classmate's submission

An API accepts `submission_id` and returns work. Learner A swaps the ID to learner B's in test and retrieves contents.

**Hint:** Classic BOLA/IDOR signal. Verify object permissions—not just login and A/B sharing a class. Check update, delete, download, cached responses, and metadata-leaking errors too.

### Scenario B — Instructor views another class in same tenant

Teacher X teaches only class X yet finds class Y in search reports.

**Hint:** Tenant filters block other schools yet fail to enforce **class assignment relationships**. Test list/search/count/export, not just grade pages.

### Scenario C — School A admin edits School B

Tenant A's admin sends a request changing a user's role in Tenant B.

**Hint:** Admin permissions require **tenant and resource scopes**; test side effects, audits, and token-issuing or tenant-switching endpoints.

### Scenario D — DSAR link forwarded

Someone receives a personal data download link and forwards it; the link works for an unauthorized recipient.

**Hint:** Enforce downloader authentication, TTL, scope, revocation, storage controls, and verified delivery. Never rely on unguessable URLs alone.

### Scenario E — Cache bleed after account switch

Two learners share a device; account B sees A's name and recent grades after login.

**Hint:** Inspect cache/local state keys, logout invalidation, API/session contexts, and offline restores—not just UI labels.

### Scenario F — Right-class export, wrong columns

Instructor exports only their class, yet the CSV includes **support notes with health details** unneeded for academics.

**Hint:** **Field/purpose** scope bug, not object scope. Enforce DTO/column allowlists, synthetic data tests, and inspect temp files and recipients.

### Scenario G — Assignment changes mid-job

Instructor loses rights after starting an export yet before downloading.

**Hint:** TOCTOU window; policy must dictate enforcement timing. Test jobs, download links, tokens, file storage, and generated artifacts.

### Scenario H — Batch mixes 90 valid and 10 forbidden objects

Batch API checks only the first record and processes all 100 objects.

**Hint:** Check every object or use tightly scoped queries; define **all-or-nothing vs partial** policies and test side effects on the 10 forbidden items.

### Scenario I — Representative with view access can delete

A representative is scoped solely to download certificate copies, yet the UI/API lets them invoke account deletion.

**Hint:** Separate action-specific permissions, expirations, and represented individuals. Also test whether background APIs create deletion jobs.

### Scenario J — Search API leaks other school's learner names

Autocomplete accepts a name prefix and returns multi-tenant hits.

**Hint:** Search/indexes need tenant, school, purpose, and permission policies—not UI filtering.

### Scenario K — Over-privileged notebook

An analyst needs course completion counts yet holds read access to all submissions and support notes.

**Hint:** Minimization and BI access gap. Create purpose-scoped views/stats, review permissions, and audit artifact exports.

### Scenario L — Consent withdrawal job keeps emitting events

User withdraws choice for an optional purpose, yet queues keep dispatching out-of-condition events.

**Hint:** Check actual purposes/bases, producer and consumer enforcement, live states, retries, and transferred data. Never misapply consent withdrawal to unrelated valid purposes.

## 41. Self-check questions

**Question 1.** Why isn't a valid login token enough to decide submission read access?

*Hint:* Must check actor permissions on the object, course/class, action, and context.

**Question 2.** What differs between horizontal and vertical privilege escalation?

*Hint:* Accessing another peer's resources under the same role vs invoking higher-role functions.

**Question 3.** Does replacing sequential IDs with UUIDs fix all IDORs?

*Hint:* No; IDs can leak and authorization still requires enforcement.

**Question 4.** If Teacher X cannot view Class Y in the UI, can we conclude the policy works?

*Hint:* No; test API, search, export, cache, and jobs on the server.

**Question 5.** Why is testing 403 insufficient for edit/delete operations?

*Hint:* Side effects might already write to DB/queues prior to returning the error.

**Question 6.** How does field-level scope differ from row-level scope?

*Hint:* Constraining columns/attributes vs constraining records/resources.

**Question 7.** Does a tenant filter automatically protect every class inside that tenant?

*Hint:* No; internal resource relationships and permissions remain necessary.

**Question 8.** Why can caches leak data even when the API checks permissions?

*Hint:* Cache keys, lifetimes, and invalidation may omit user/tenant/live-permission context.

**Question 9.** Are representative permissions permanent and unlimited?

*Hint:* No; bounded by authority, actions, scope, and expiration.

**Question 10.** What makes strong negative-path test evidence?

*Hint:* Synthetic actor/resource, expected policy, non-disclosing response, zero side effects, minimal audit.

**Question 11.** Why do exported files need separate controls?

*Hint:* Files can be copied/forwarded and don't auto-inherit source permissions, retention, or deletion.

**Question 12.** Upon finding a cross-tenant bug, is patching that one endpoint enough?

*Hint:* Audit sibling access points for the same pattern, scope impact, check exports, and run incident response.

## 42. Checklist for Product, Engineering, and QA

### 42.1. Policies and permission models

- [ ] Clear specifications of actor, action, resource, tenant, class, owner, and expiry.
- [ ] Role permissions never cover all resources by default.
- [ ] Row/column and purpose controls applied where appropriate.
- [ ] View, update, delete, export, and admin permissions separated.
- [ ] Representatives/delegations bind scope, expiry, and real actor.
- [ ] Policies exist for temporary rights, break-glass, and revocation.
- [ ] Unassessed legal/purpose conditions are never assumed approved.

### 42.2. Test data and test security

- [ ] Accounts, tenants, classes, submissions, and fields are **synthetic data**.
- [ ] Actors share roles yet span distinct objects, classes, and tenants.
- [ ] Resources carry synthetic markers to catch out-of-scope leaks.
- [ ] Never use real tokens, photos, IDs, emails, or profiles of others.
- [ ] Tests stay inside authorized environments/scopes.
- [ ] Zero bulk scanning in production or uncontrolled load spikes.
- [ ] Test evidence avoids copying raw sensitive payloads.

### 42.3. APIs and data

- [ ] Backend enforces policies, not merely UI hiding.
- [ ] Client-supplied IDs/roles/tenants never grant permissions.
- [ ] BOLA/IDOR tested across read, update, delete, approve, and export.
- [ ] BFLA tested across admin, bulk, and role-change functions.
- [ ] Queries/`JOIN`s enforce tenant/resource scopes properly.
- [ ] List/search/pagination/count/aggregates leak nothing out of scope.
- [ ] GraphQL/nested fields and response DTOs return no excess fields.
- [ ] All batch objects undergo policy scope validation.
- [ ] Inferred data, logs, and third-party data evaluated.
- [ ] New columns never auto-surface via `SELECT *` or serialization.

### 42.4. Files, caches, and jobs

- [ ] Exports authorized before file generation.
- [ ] Files include only approved fields/rows and recipients.
- [ ] Download links, object storage, and CDNs enforce permissions/expirations.
- [ ] Temp files, failed jobs, previews, and retries leak no data.
- [ ] Cache keys and invalidations honor actor/tenant/permissions.
- [ ] Zero data bleed across logout/login with different accounts.
- [ ] Background jobs/service tokens enforce scopes and handle permission shifts.
- [ ] Backfills, event replays, and restores do not reprocess out-of-condition data.
- [ ] BI, SQL, notebooks, and integrations cannot bypass policies.

### 42.5. Outcomes and operations

- [ ] Every key permission has positive/negative tests.
- [ ] Denials return zero data and cause zero out-of-scope side effects.
- [ ] Error statuses hide names/details of denied resources.
- [ ] Tested access revocation, delegation expiry, stale tokens, and TOCTOU.
- [ ] Audits log actor/action/resource via minimal metadata.
- [ ] Owners exist for bug fixes, regression tests, and release blockers if needed.
- [ ] Runbooks escalate out-of-scope leaks to Security/Privacy.
- [ ] Evaluated impacts on access, rectification, erasure, and choice rights.
- [ ] Post-incident checks trace left-source data, files, and recipients.
- [ ] Never claim "privacy compliance" solely from passing one authorization test layer.

## 43. Summary

**Testing out-of-scope access** answers one question: **can an authenticated actor access, modify, export, or process data beyond the resources and actions they are genuinely permitted?**

Comprehensive testing requires understanding **boundaries by subject, role, relationship, class, tenant, purpose, field, recipient, and time**. Risks live not only in IDOR/BOLA or admin APIs, but across **search, GraphQL, exports, files, caches, BI, jobs, tokens, representatives, and DSARs**. Every deny test must confirm **zero data leaks and zero unauthorized side effects**, while allow tests confirm legitimate work functions within scope.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, this is integral to **Privacy by Design** across the personal data lifecycle: collecting for valid purposes, sharing minimally, staying transparent, safeguarding subject rights, bounding exports, governing retention/deletion, and assessing change risks.

**Key takeaway:** A system achieves trustworthy access control when **permissions are clearly defined, enforced at every data touchpoint, tested via allow/deny cases using synthetic data, and backed by evidence that users or jobs cannot view or mutate data beyond approved scope**.
