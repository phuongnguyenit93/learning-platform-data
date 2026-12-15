# Revoking excess privileges under the Principle of Least Privilege

## Learning objectives

**Revoking excess privileges** (revocation of excessive or unnecessary privileges) is the process of detecting and removing access rights that are **no longer needed, exceed task scope, or persist beyond their approved duration**. It is an essential part of **least privilege**: granting minimal permissions upfront is not enough; when duties, roles, or resource boundaries change, permissions must also be narrowed or terminated.

In a multi-tenant learning platform, instructor An was once assigned to grade submissions in course `course-42` under tenant A. After the semester ended, An no longer had grading duties, yet the `submission:grade` permission remained. If the system keeps this permission indefinitely, An's account can continue modifying grades—even though the original grant was completely legitimate.

After this lesson, you will be able to:

1. Distinguish **excess privileges**, active legitimate permissions, and permissions retained for rare or emergency duties.
2. Trace sources of effective permissions across **roles, groups, direct grants, object relationships, ABAC policies, and tenant-level permissions**.
3. Design an auditable workflow for detecting, evaluating, approving, and revoking permissions.
4. Understand the difference between **revoking a grant** and **blocking actual access** across sessions, tokens, caches, APIs, background jobs, and file-download paths.
5. Enforce revocation safely on the server, handle concurrent access, and test against continued access after revocation.

## 1. What are excess privileges?

A permission is truly appropriate only when it is necessary for the **subject, action, resource, and context** under consideration:

```text
authorize(subject, action, resource, context) -> Permit | Deny
```

Example:

| Component | While on assignment | After assignment ends |
|---|---|---|
| Subject | An, teaching assistant in tenant A | Still An; account may remain active |
| Action | `submission:grade` | No longer needs grading action |
| Resource | Submissions of `course-42` | Course has been handed over |
| Context | During semester, assigned | Semester ended, assignment revoked |
| Expectation | `Permit` if policy is satisfied | `Deny` for unauthorized action |

**Excess privileges** can arise at grant time (over-provisioning), after duties change (stale access), or when policies grant more than users genuinely need. Distinguish:

- **Excessive privilege:** permissions broader than business needs, e.g., `tenant_admin` for someone who only needs to update a course.
- **Stale privilege:** once-valid permissions that are no longer needed, e.g., an instructor who left a project team still holding `course:update`.
- **Orphaned access:** permissions held by accounts, API keys, service accounts, or groups with no clear owner or operational accountability.
- **Privilege creep:** permissions accumulated across projects, support rotations, or role changes without removing old grants.
- **Standing privilege:** elevated permissions permanently active even though the job only requires brief activation.

Not every rarely used permission is excess privilege. Infrequently used incident-recovery access can be legitimate; retain it via a **dedicated, controlled process** with clear scope, duration, accountability, activation method, and auditing rather than deleting based on a single metric.

## 2. Revocation is both a governance decision and an enforcement requirement

Two goals must be achieved:

1. **Resolve the permission source:** the grant, membership, relationship, role, or policy causing the excess privilege must be updated or expired through the proper workflow.
2. **Enforce the outcome:** every remaining access path must disallow unauthorized actions—even if the user is already logged in, holds an old token, has an open UI tab, or previously queued a job.

For example, after removing An's `editor` role in tenant A, the admin console correctly displays the updated role. Yet a self-contained JWT issued before removal still carries the `editor` claim, and the API trusts that claim for hours. Administratively the role was revoked, yet **actual access has not necessarily been blocked**.

Therefore, a revocation process must clearly define:

- **Which permission** is revoked: action, role, membership, object grant, or capability.
- **Within what scope**: object, project, tenant, or system-wide.
- **From what time** the permission must lose effect.
- **Which components** enforce and refresh authorization state.
- **What evidence** proves post-revocation access is denied.

## 3. Finding all sources of effective permissions

Revocation fails if you delete only one direct permission while access continues via another role or group.

For example, An holds report-reading access through multiple paths:

```mermaid
flowchart TD
    U[User An] --> M[Membership tenant A]
    U --> G[Academic affairs group]
    U --> D[Direct grant for report:read]
    M --> R[Role analyst]
    G --> GR[Group permission report:read]
    R --> RP[Role permission report:read]
    D --> P[Permission to read reports]
    GR --> P
    RP --> P
```

If you revoke **one** direct grant while An remains in the academic affairs group, permission evaluation may still return `Permit`. The system must identify every **source generating effective permissions**.

| Permission source | Example | How to narrow/revoke |
|---|---|---|
| Directly assigned role | `editor` in tenant A | Remove role from tenant A membership |
| Group | `report_reviewers` group has report read rights | Remove member from group or edit group permissions, depending on blast radius |
| Direct grant | `document:read` on `doc-42` | Revoke grant for exact subject/resource |
| ACL/share | Document shared with a user or group | Remove ACL entry or share grant |
| Ownership/assignment relation | An is a reviewer of `course-42` | Update reviewer/assignment relationship |
| ABAC policy | `department=sales` grants dashboard access | Update attributes truthfully or adjust policy per duty; never "fake" attributes to bypass access rules |
| Tenant membership | An still belongs to tenant B after team transfer | Revoke membership in tenant B |
| Service credential/capability | API key, download token, or share link | Disable/revoke appropriate credential or scope |

**Distinguish editing a global policy from revoking one person's access.** If only An no longer needs to read reports, do not strip `report:read` from the `analyst` role used by all staff. Modify An's specific permission source instead, unless a review finds that **the entire role** was over-provisioned.

### One permission source can affect many people

Removing `report:export` from `tenant_admin` removes export rights from everyone holding that role. That may be the intended security goal, but it requires impact assessment and policy-change approval. For group permissions, distinguish **removing one member** from **removing a permission from the group**.

### Precedence when multiple policies apply

Policy engines define combining rules across `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`. Never assume "deleting one grant row" guarantees `Deny` if another granting path remains. Understand your engine's semantics, inheritance rules, and policy precedence, then verify **effective permissions after the change**.

## 4. Distinguishing excess privilege from necessary access

Finding rarely used permissions is a good review signal, **not enough by itself to revoke**. For instance, a data-recovery lead uses permissions once a quarter, an on-call responder handles occasional incidents, or a dedicated team inspects audit logs during investigations.

An evaluation checklist may include:

| Criterion | Review question |
|---|---|
| Current duties | Which task currently requires this permission? |
| Owner | Which manager/owner confirms that duty? |
| Action | Are `delete`/`export` needed, or only `read`/`comment`? |
| Resource | Can scope be narrowed to a single course, document, or dataset? |
| Tenant | Has access expanded into unrelated tenants? |
| Duration | Can it be time-bound or JIT instead of standing? |
| Usage activity | When was the permission last used? Can it be explained? |
| Risk | If the account is compromised, what is the blast radius of this permission? |
| Dependencies | Does any integration, scheduled job, or recovery flow genuinely require it? |

For example, when An leaves a project, the right decision may be to **immediately revoke the project's `editor` role**, while keeping the `viewer` role in the tenant if An remains a student or employee there.

Revocation should match **the exact scope of change**, avoiding disabling entire accounts or wiping all permissions when only a single grant needs reduction.

## 5. Events that should trigger review or revocation

Revoking excess privileges should be tied to organizational and resource lifecycles rather than occasional ad-hoc reviews.

| Event | Permissions to inspect | Timing/principle |
|---|---|---|
| Employee departure | User's sessions, memberships, roles, credentials, and access | At approved termination time, with emergency flow when needed |
| Department transfer | Roles, groups, and permissions from former department | Review old access and grant new scope |
| Course/project completion | Editor, reviewer, grader permissions on objects | Remove assignment/grant when duty ends |
| Support window expires | Temporary admin, debug/export, and JIT rights | Auto-expire and verify loss of effect |
| Tenant membership ends | User's access in that exact tenant | Revoke tenant-scoped grants and inherited rights |
| Service decommissioned | API keys, workload identities, secrets, DB permissions | Disable credentials and remove resource grants |
| Over-provisioning flaw discovered | Grants/policies causing excess access | Assess impact; prioritize narrowing or emergency revocation |
| Object state transition | Draft-editing rights, temporary data export rights | Re-evaluate by status/ownership; update grants if needed |
| Periodic review | Rarely used roles, long-lived grants, large groups | Certify, reduce scope, or revoke with audit |

Organizations set different priorities and SLAs. Permissions that delete data, assign roles, download sensitive data, or cross tenant boundaries typically require faster workflows and stricter verification.

## 6. Designing a verifiable revocation workflow

A practical workflow can include these steps:

1. **Detect:** IAM systems, audits, review jobs, HR managers, or resource owners flag permissions needing inspection.
2. **Confirm scope:** identify subject, action, resource, tenant, grant ID, source, effective revocation time, and dependencies.
3. **Decide:** an authorized person confirms revocation per policy; exceptions record justification, approver, and expiration date.
4. **Apply at the source:** remove/detach memberships, roles, ACLs, or mark grants revoked in authoritative data—not merely in the UI.
5. **Propagate enforcement:** invalidate appropriate sessions or credentials, refresh caches, and evaluate active jobs and download grants.
6. **Verify:** query effective permissions and send post-revocation test requests to confirm the action cannot run.
7. **Audit and monitor:** record who requested, who approved, which grant changed, timestamps, outcome, and any propagation failures.

Flowchart:

```mermaid
flowchart TD
    A[Detect potentially excess grant] --> B[Identify permission source and scope]
    B --> C{Still needed for duties?}
    C -->|Yes and confirmed| D[Keep with clear bounds or expiration]
    C -->|No| E[Approve or apply revocation rule]
    E --> F[Update authoritative permission source]
    F --> G[Sync token cache session job state]
    G --> H[Verify effective permissions and real API]
    H -->|Not yet blocked| I[Investigate alternate paths or stale data]
    I --> G
    H -->|Blocked| J[Record outcome and close request]
```

**The true completion point** is when the permission no longer allows out-of-scope access. An API response saying "revoke succeeded" proves only that **the grant update succeeded**, not that every enforcement point has observed the change.

### Routine vs. emergency revocation

- **Routine:** during project offboarding, assignment end, or periodic reviews; can be scheduled with stakeholder notice.
- **Emergency:** when account compromise, key exposure, or data-leaking grants are suspected; requires rapid blocking, invalidating affected sessions/tokens, and heightened monitoring.

When over-provisioned access is actively being abused, do not wait for the next review cycle. After blocking access, review actions that occurred and potentially impacted data per your incident response process.

## 7. Revoked yet still active: easily missed paths

### 7.1. Sessions and self-contained tokens

A signed JWT may carry `roles: ["editor"]` valid for 60 minutes. Once the role is removed in the database, an API **relying solely on that claim** can keep allowing access until the token expires.

Common strategies:

- **Short-lived tokens:** bound the stale-permission window, though they do not guarantee instant revocation.
- **Live permission lookups:** verify current membership/role on the backend for sensitive actions.
- **Session/token versioning:** embed a permission or session version, compare against server state, and reject older versions.
- **Token introspection or revocation state:** in supporting architectures, check credential validity per request or at sensitive checkpoints.
- **Terminate affected sessions:** when users leave or credentials are suspected compromised, end related sessions.

No single technique fits every application. What matters is **defining your revocation latency requirement** and never promising "instant revocation" if APIs trust unexpired self-contained tokens without checking live permission state.

### 7.2. PDP, middleware, and service caches

A cached decision:

```text
Permit(user-17, course:update, course-42)
```

becomes stale the moment the owner changes, the role is removed, or the course is published. Caches require bounded TTLs, properly scoped keys, and invalidation mechanisms.

If a cache key omits tenant, role version, action, or resource, a `Permit` from tenant A can be mistakenly served for tenant B. Revocation must account for **every cache layer**: application, PDP, gateway, service, download server, and query cache.

### 7.3. Background jobs, queued commands, and long-running tasks

An is authorized to export a report at 9:00; at 9:05 the permission is revoked; the worker starts at 9:10. Should the job still execute?

Systems need an explicit policy:

- **Re-evaluate at execution time:** the worker verifies current permissions for the actor, action, dataset, and tenant.
- **Bounded delegation:** use an approved, tightly scoped, short-lived capability/authorization lease if workflow rules allow continuation.
- **Cancel tasks:** for emergency revocation or sensitive operations, cancel queued jobs and block result downloads.
- **Immutable data bounds:** even if a job proceeds, queries must retain the exact tenant, rows/columns, and conditions originally granted.

A boolean `isAuthorized: true` placed inside a queue message does not prove post-revocation authority. Background services often hold broad infrastructure rights; prevent them from becoming a bypass (**confused deputy**) for users whose access was revoked.

### 7.4. Exported files, signed URLs, and CDN caches

Revoking `report:export` **does not automatically delete** previously generated files or invalidate active signed URLs. If policy requires cutting off access, check `report:download` on the file, revoke links/capabilities, or move/remove the stored object as appropriate.

Self-contained signed URLs may not be immediately revocable without gateway or storage-layer enforcement. Manage TTL, scope, key versions, and revocation capabilities according to data sensitivity. If a CDN caches private responses, configure cache policies so revoked users cannot retrieve cached data.

### 7.5. Access paths beyond the primary API

A role is removed, yet GraphQL resolvers, WebSocket subscriptions, export endpoints, batch APIs, internal CLIs, or service-account DB operations continue honoring the old role. Revocation is safe only when **every enforcement point (PEP)** respects the updated state.

## 8. Object- and tenant-scoped revocation

Suppose An holds these permissions:

```text
tenant-A:
  role = teacher
  course-42 -> submission:grade (specific assignment)
  course-43 -> submission:read

tenant-B:
  role = viewer
  course-99 -> course:read
```

When An stops grading `course-42`, the proper step is to **remove the grading assignment/grant on `course-42` in tenant A**. Do not accidentally strip all rights in tenant B, and do not leave a broad grant such as `submission:grade tenant-A/*` active if it continues granting equivalent access.

### Distinguishing role grants from relationship-based permissions

If policy lets instructors grade only when `assignedCourseIds` includes the course, removing the assignment immediately causes the PDP to return `Deny` upon re-evaluation. However, if a `teacher` role permits grading **all courses in the tenant**, removing the assignment alone is not enough.

Design **explainable authorization decisions**: why a request received `Permit`, which policy applied, and which role/relationship/grant produced the access. This supports investigations and prevents revoking the wrong source.

### Revoking membership does not mean deleting data

Removing An from tenant A must block access to tenant A's resources; retaining prior grading history or logs is a separate data-lifecycle concern. Do not automatically delete submissions or audit records when a user loses permissions unless retention/deletion policies require it.

## 9. Illustrative code: checking live permissions after revocation

The TypeScript example below uses a specific grant for `submission:grade`. Real systems may combine RBAC, ABAC, ACLs, and group relationships; this example focuses on **validity windows, tenant alignment, and revocation status**.

```ts
type Grant = {
  id: string;
  subjectId: string;
  action: "submission:grade";
  tenantId: string;
  courseId: string;
  validFromMs: number;
  expiresAtMs: number;
  revokedAtMs: number | null;
};

type Subject = {
  id: string;                   // Already authenticated.
  activeTenantId: string;       // Backend has verified membership.
};

type Submission = {
  id: string;
  tenantId: string;
  courseId: string;
  status: "submitted" | "graded" | "locked";
};

function canGrade(
  subject: Subject,
  submission: Submission,
  grants: ReadonlyArray<Grant>,
  nowMs: number,
): boolean {
  if (subject.activeTenantId !== submission.tenantId) return false;
  if (submission.status !== "submitted") return false;

  return grants.some((grant) =>
    grant.subjectId === subject.id &&
    grant.action === "submission:grade" &&
    grant.tenantId === submission.tenantId &&
    grant.courseId === submission.courseId &&
    grant.revokedAtMs === null &&
    grant.validFromMs <= nowMs &&
    nowMs < grant.expiresAtMs
  );
}
```

This function returns `Permit` only if **at least one grant is valid and matches the resource**. Once the grant is revoked or expired, the decision switches to `Deny`. In systems with multiple permission sources, evaluate **overall effective permissions**; never assume one expired grant blocks all other grants.

### 9.1. PEP at the grading endpoint

```ts
// Request/repository/audit interfaces are illustrative.
async function gradeSubmission(req: RequestContext, res: ResponseContext) {
  const subject: Subject = req.authenticatedSubject;
  const submission = await submissions.findByIdAndTenant(
    req.params.submissionId,
    subject.activeTenantId,
  );
  if (!submission) return res.sendStatus(404);

  // Read live permission state from an authoritative source or a cache
  // that guarantees revocation per system policy.
  const grants = await grantsRepository.findEffectiveCandidates(
    subject.id,
    "submission:grade",
    submission.tenantId,
    submission.courseId,
  );
  if (!canGrade(subject, submission, grants, Date.now())) {
    await auditAccess("submission:grade", subject.id, submission.id, "Deny");
    return res.sendStatus(403);
  }

  const grade = validateGradeInput(req.body);

  // Repository MUST re-verify role/membership, unrevoked grant,
  // grant expiration, and submission status at write time
  // inside a transaction or equivalent consistency mechanism.
  const result = await submissions.gradeWithAuthorizationGuards({
    actorId: subject.id,
    submissionId: submission.id,
    tenantId: submission.tenantId,
    courseId: submission.courseId,
    requiredAction: "submission:grade",
    grade,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);

  await auditAccess("submission:grade", subject.id, submission.id, "Applied");
  return res.sendStatus(204);
}
```

The `gradeWithAuthorizationGuards` contract must actually be implemented. Merely naming a function with "Guards" creates no security. If a grant is revoked **after the PDP returns `Permit` but before the update executes**, the transaction/write point must enforce the system's consistency model (*time of check/time of use*). For workflows that forbid actions after revocation, live permission checks must be synchronized with the write transaction.

### 9.2. Revoking a grant with caller authorization

Revocation itself is an **admin action**, such as `permission:revoke`. The backend must verify the requester is authorized to manage grants for **the right tenant and scope**; never let users guess grant IDs from other tenants to alter them arbitrarily.

```ts
// Illustrates an API revoking an individual grant within a tenant.
// authorizeRevoker and revokeGrantInTransaction are contracts
// that must be fully enforced on the backend.
async function revokeGradeGrant(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = req.authenticatedPrincipal;
  const tenantId = req.trustedTenantContext.tenantId;
  const grant = await grantsRepository.findById(req.params.grantId);

  // Do not disclose grants outside the tenant scope.
  if (!grant || grant.tenantId !== tenantId) {
    return res.sendStatus(404);
  }

  // Check permission:revoke on this exact grant.
  if (!(await authorizeRevoker(actor, "permission:revoke", grant))) {
    return res.sendStatus(403);
  }

  const result = await grantsRepository.revokeGrantInTransaction({
    grantId: grant.id,
    tenantId,
    actorId: actor.id,
    revokedAtMs: Date.now(),
    requiredAction: "permission:revoke",
    // Transaction checks that the actor STILL holds revocation rights
    // and reliably records audit/outbox entries.
  });

  if (result === "not_authorized") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);

  // System must ensure invalidation events are reliably emitted
  // (e.g., transactional outbox).
  return res.sendStatus(204);
}
```

Revocation should be **idempotent** where appropriate: repeating the same revocation call must never re-grant access or corrupt state. However, HTTP responses, missing-grant behavior, and logs are dictated by the API contract; never use idempotency as an excuse to skip caller authorization checks.

**Safe ordering:** commit the grant update and event emission via a reliable mechanism (such as a transactional outbox), then have consumers refresh state. If emergency revocation requires very low latency, sensitive actions may need live permission lookups rather than waiting solely on asynchronous cache invalidation.

## 10. Enforcing invariants when revoking administrative privileges

Some administrative privileges must not be deleted arbitrarily if doing so breaks the organization's ability to operate or recover. For example, tenant A has two admins; before revoking the last admin, policy may require designating a replacement or invoking a special recovery procedure.

Common rules to consider:

- **No self-elevation via revocation APIs:** users must not use a "revoke" request to transfer ownership or grant themselves new rights.
- **Revocation authority:** a tenant admin revokes grants only within their assigned tenant; global privileges require separate controls.
- **Protected high-level roles:** removing another admin's role may require approval or special conditions.
- **Last-admin invariant:** if business rules require at least one active admin, revocation must enforce that invariant inside the transaction.
- **Handover before removal:** before removing privileges needed for operations, conduct a verified handover.
- **Tamper-resistant auditing:** actors performing revocation must not silently erase grant/revocation history.
- **Break-glass:** emergency recovery accounts or privileges must be governed separately and never become standing default rights.

These constraints **do not mean keeping excess privileges indefinitely**. They define how to revoke safely, especially in production systems with critical workloads.

## 11. Auditing and explaining permission state

A revocation record should answer: **who requested it, who decided, which permission was revoked, which tenant/resource it belonged to, when it took effect, and whether enforcement completed?**

Example log:

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "tenant-admin-7",
  "subjectId": "user-17",
  "tenantId": "tenant-A",
  "action": "permission:revoke",
  "grantId": "grant-52",
  "revokedPermission": "submission:grade",
  "resourceScope": "course-42",
  "reasonCode": "ASSIGNMENT_ENDED",
  "authorizationDecision": "Permit",
  "operationOutcome": "Applied",
  "policyVersion": "v8",
  "traceId": "req-abc123"
}
```

This is illustrative data. Distinguish **authorization decision to revoke** from **revocation operation outcome**. If the database write fails, do not report `Applied`. If the grant update succeeds while a cache node has not yet applied the change, track propagation status separately if needed.

Audit logs should capture enough business reason and scope for investigation, without storing passwords, tokens, secrets, or unnecessary personal data. Logs require access control, tamper protection, and appropriate retention.

### Useful metrics to track

- Number of expired grants still effectively active.
- Number of user/service accounts lacking an accountable owner.
- Number of long-lived admin grants per tenant.
- Ratio of grants confirmed needed vs. revoked per review cycle.
- Latency from source revocation until every sensitive PEP denies access.
- Blocked attempts using stale roles/tokens after revocation.
- Permissions inherited through multiple groups/roles with no clear remaining purpose.

These metrics help **select review targets and detect issues**, but are not sufficient on their own to justify bulk permission deletion.

## 12. Common pitfalls when revoking excess privileges

### 12.1. Hiding permissions only in the UI

The admin console hides the "Grade" button, yet the API still accepts `POST /submissions/{id}/grade`. A server-side PEP must verify current permissions rather than relying on the UI.

### 12.2. Deleting a direct grant while forgetting inherited access

An can still read reports via the `analyst` role or the `report_reviewers` group. Compute and verify **effective permissions after revocation**, rather than merely confirming one grant row was deleted.

### 12.3. Revoking a role in tenant A while caching global claims

The API checks only `roles.includes("editor")`, so an editor role in tenant B is treated as allowing edits to tenant A's resources. Use proper tenant scoping and cache keys.

### 12.4. Sessions outliving revocation requirements

An account is disabled, yet refresh tokens remain active or self-contained JWTs stay valid. Define how related sessions/tokens are invalidated based on sensitivity instead of assuming a database update suffices.

### 12.5. Workers continuing with pre-revocation authority

A queued export job sits waiting, the requester's access is revoked, and the worker still runs under a broad service account. Re-evaluate, cancel, or constrain delegation and data bounds.

### 12.6. Overly broad revocation causing unnecessary outages

Only `submission:grade` for one course needed removal, yet the system deleted the employee's entire tenant membership, breaking valid read access. Identify the exact source, scope, and remaining duties.

### 12.7. Revoking access while files and links stay open

Export permission is removed, yet old CSV files or signed URLs remain downloadable. Maintain explicit policies for download rights, lifetimes, and artifact invalidation.

### 12.8. Checking only HTTP status codes and ignoring data

The API returns `403`, yet had already updated the grade, created a job, or emitted an event beforehand. Verify post-denial state, especially for sensitive operations.

### 12.9. Ignoring policy engine errors

A service fails to read updated grant state and falls back to an old decision. For sensitive actions, define proper **fail closed** behavior: when permissions cannot be verified, disallow the protected operation.

## 13. Post-revocation permission test matrix

Assume An is a teaching assistant in tenant A whose `submission:grade` permission for `course-42` was revoked at time `T`.

| Scenario | Action and resource | Expected after time T |
|---|---|---|
| An calls the grading API directly | `submission:grade` on `course-42` | `Deny`, grade unchanged |
| An kept the grading page open | Submits request from stale UI | Server denies even though button is visible |
| An uses an access token issued before T | Grades in `course-42` | Denied per system's revocation enforcement SLA |
| An still holds valid `submission:read` | Reads allowed submission in `course-42` | May `Permit` if policy still allows |
| An holds grading rights in another course | `submission:grade` on `course-43` | May `Permit` if separate grant remains valid |
| An tries changing ID to tenant B | Grades submission in tenant B | `Deny` |
| An holds another grant via a group | Grades in a group-granted course | Decided by **all effective permission sources**; review remaining source |
| Bulk grading job enqueued before T | Grades `course-42` after T | Per revocation/delegation policy: blocked or safely handled as defined |
| Actor lacks revoke permission | Calls API to revoke another user's grant | `Deny`, grant unchanged |
| Tenant A admin tries to revoke B's grant | `permission:revoke` on tenant B grant | `Deny`/hidden, tenant B permissions unchanged |
| Admin's revoke right is removed mid-request | Revokes grant at write transaction | Does not commit if no longer authorized per policy |

### Two required test layers

**PDP unit tests:** check `revokedAtMs`, `expiresAtMs`, role/group/assignment, tenant, exact resource, and combining policies. Watch out for multiple sources of the same permission; deleting one grant may leave `Permit` if another valid source still grants access.

**PEP integration tests:** call the grading API before and after revocation using old tokens, swapped resource IDs, GraphQL/workers, and secondary endpoints. Verify **actual data and side effects**, not just response codes.

Example specification:

```text
Given: An has a grading grant for course-42 in tenant A
When:  tenant_admin A revokes the grant and the operation takes effect
Then:  the grant is marked revoked with a valid audit entry

Given: An's grading grant for course-42 has been revoked
When:  An uses an old token to call POST /submissions/sub-7/grade
Then:  the API denies according to revocation policy
And:   grade, submission status, and version remain unchanged
And:   no SubmissionGraded event is emitted

Given: An still holds a valid submission read grant
When:  An calls GET /submissions/sub-7
Then:  only data permitted by active read rights is returned

Given: An lost the editor role in tenant A while remaining viewer in B
When:  An requests modifying a resource in tenant A
Then:  the role in tenant B never grants permission in A

Given: a bulk grading job starts after the grant was revoked
When:  the worker receives an old message stating isAuthorized=true
Then:  the worker does not grade unauthorized records using system credentials
```

For near-real-time revocation requirements, also test **race conditions** with concurrent action and revocation, multiple API instances with separate caches, token refreshes, and active workers. Measure **actual effective latency** against product guarantees.

## 14. Practice exercise

A learning platform has three tenants: A, B, and C. User Mai used to be `tenant_admin` in A, `editor` in B, and `viewer` in C. Mai transfers teams and now only needs to view data in C. Meanwhile, a service account that previously exported reports for A still has read access across A, B, and C.

Design the remediation workflow:

1. List Mai's permission sources: direct roles, groups, memberships, ACLs, per-course grants, and old tokens/sessions.
2. Propose **precisely scoped revocation** in A and B while preserving legitimate `viewer` access in C.
3. Design least privilege for the service account: datasets, required tables/columns, allowed tenant, lifetime, and credential revocation mechanism.
4. Describe how to refresh permission state at PEPs for REST APIs, GraphQL, report workers, databases, and file-download gateways.
5. Write at least six test cases: old token reuse, swapped tenant ID, group-inherited access, queued job, unexpired signed URL, and concurrent permission change during a write transaction.
6. Propose an audit record format and explain how to verify **effective permissions after removing grants**.

**Self-check question:** Mai no longer has the admin role in A, yet can still assign roles to others in A using an old token. What is the bug? **The permission source changed, but the enforcement path has not observed the revocation state.** You need live permission checks, session/token invalidation or bounded token lifetimes, and tests proving role assignment is actually blocked.

## Key takeaways

**Revoking excess privileges is the continuation of least privilege across the entire access lifecycle.** Systems must know **why a subject has access**, which role, group, grant, relationship, or policy produces it, and which duties still require it. When revoking, scope precisely by action, resource, tenant, and time; ensure APIs, services, tokens, caches, background jobs, and generated files **actually stop allowing unauthorized access**. Policy governance, auditing, and testing at both the PDP and PEP prove that permission state changes safely, consistently, and traceably.
