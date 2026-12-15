# Enforcing Policy in the Authorization Lifecycle

## Learning Objectives

An authorization policy can be written accurately, approved, and stored in the system, yet still **fail to protect data** if an API ignores the decision result, a worker uses a different policy version, or a query omits tenant filtering. In the authorization lifecycle, **enforcing policy** is the stage that turns governed rules into verifiable access control decisions and enforcement behavior across all real request paths.

This lesson is part of the **Authorization lifecycle** chapter, using the **subject–action–resource–context** model to connect the steps: publishing policies, activating policies, evaluating, enforcing, recording, monitoring, and updating when conditions change. The primary example centers on a multi-tenant training platform where instructors, publishers, academic staff, and service accounts hold distinct permission scopes.

After this lesson, you can:

1. Describe where **policy enforcement** sits in the permission management lifecycle.
2. Distinguish **defined policy**, **activated policy**, **PDP decision**, and **actual PEP enforcement**.
3. Enforce policies based on subject, action, resource, context, RBAC/ABAC, object-level grants, and tenant.
4. Design consistent enforcement across REST APIs, GraphQL, services, databases, workers, and file downloads.
5. Safely handle versioning, caching, permission revocation, concurrent changes, service failures, and policy rollbacks.
6. Audit and test to prove that denied operations **never leak or mutate data**.

## 1. Where Does Policy Enforcement Sit in the Authorization Lifecycle?

A policy has no effect merely by existing in a configuration file. Before protecting requests, it must be verified and deployed into the runtime environment; the system must then apply it to every relevant action.

```mermaid
flowchart TD
    A[Design policy from business requirements] --> B[Review and approve changes]
    B --> C[Version and publish policy]
    C --> D[Activate policy across PDPs]
    D --> E[PEP receives access request]
    E --> F[Verify subject and attributes from PIP]
    F --> G[PDP evaluates subject-action-resource-context]
    G -->|Valid Permit| H[PEP executes within exact scope and obligations]
    G -->|Deny or indeterminate| I[PEP blocks action]
    H --> J[Audit actual outcome]
    I --> J
    J --> K[Monitor, review, and update policy]
    K --> A
```

This lifecycle can be viewed across two planes:

- **Control plane:** defining, reviewing, approving, versioning, publishing, activating, retiring, or rolling back policies.
- **Data plane:** receiving requests, authenticating, fetching attributes, evaluating, blocking/allowing execution within exact scope, and recording outcomes.

These two planes are related but not identical. An approved policy may not yet be activated across all instances. A PDP may return `Deny` accurately while a legacy API still executes updates because it lacks a PEP. **Successful policy enforcement requires both the right policy and the right enforcement mechanism.**

### Distinguishing Three Easily Confused States

| State | Meaning | What It Is Not Enough to Conclude |
| --- | --- | --- |
| **Policy written** | Rules exist defining roles, actions, resources, and conditions | Not yet guaranteed to be approved or deployed |
| **Policy activated** | PDPs can evaluate according to the selected policy version | Not yet guaranteed that all endpoints call the PDP or apply results |
| **Policy enforced** | PEPs apply decisions to real operations on the right resources and scopes | Still needs proof via testing, auditing, and monitoring |

A request may be denied during evaluation yet data mutation still occurs due to a controller bug; in that case, **the policy was evaluated correctly but enforced incorrectly**.

## 2. Decision Inputs Must Be Explicit

The foundational model:

```text
authorize(subject, action, resource, context) -> decision
```

Example: user An requests to publish course `course-42`.

| Component | Example Value | Trusted Information Source |
| --- | --- | --- |
| **Subject** | An, principal `u-17`, role `publisher` in tenant A | Authenticated session/token and backend membership |
| **Action** | `course:publish` | Server handler/service determined by business operation |
| **Resource** | `course-42` belonging to tenant A, status `approved` | Server-side repository/state data |
| **Context** | Active tenant, timestamp, MFA/approval if policy requires | Verified context and related services |
| **Decision** | `Permit` if all policy conditions match | PDP returns result; PEP enforces |

An example policy:

```text
Permit course:publish when:
  subject is authenticated
  AND subject has role publisher in course's tenant
  AND course.tenantId == trustedActiveTenantId
  AND course.status == approved
  AND course approval is still valid per workflow
Otherwise: Deny
```

If An has the `publisher` role in tenant A but the course belongs to tenant B, the result is `Deny`. If the course belongs to A but is not yet approved, also `Deny`. **A role is a necessary attribute in the policy, not a pass to ignore the target object and context.**

### Clients Do Not Decide Authorization Attributes

Clients can submit the course ID and operation payload, but cannot self-certify:

- `role="publisher"` or `isAdmin=true`.
- That `tenantId` is a tenant the user is allowed to manage.
- `course.status="approved"`.
- `ownerId` or `approvalVerified=true`.
- A lower-privilege action name to bypass checks, such as sending `course:read` to a publish endpoint.

The server must **canonicalize the action** according to the business flow and load memberships/roles and resource state from trusted sources. Client-supplied inputs must validate syntax, scope, and relationships against backend data.

## 3. The Four Components PEP, PDP, PAP, and PIP in Enforcement

| Component | Role in Lifecycle | Example |
| --- | --- | --- |
| **PAP — Policy Administration Point** | Creates, approves, modifies, versions, and publishes policies | Manages permission catalogs and publication rules |
| **PIP — Policy Information Point** | Provides verified attributes | Tenant roles, courses, owners, statuses, approvals |
| **PDP — Policy Decision Point** | Evaluates active policies to decide | `canPublishCourse` function or policy engine |
| **PEP — Policy Enforcement Point** | Blocks or allows actual operations; applies required limits | Controller, domain service, worker, database guard |

Request-level flow:

```mermaid
sequenceDiagram
    participant U as Client
    participant PEP as API/PEP
    participant PIP as Attribute Source/PIP
    participant PDP as PDP
    participant DB as Database
    U->>PEP: POST /courses/42/publish
    PEP->>PEP: Authenticate principal, determine action
    PEP->>PIP: Fetch course, membership, approval
    PIP-->>PEP: Verified data
    PEP->>PDP: subject/action/resource/context
    PDP-->>PEP: Permit or Deny
    alt Valid Permit
        PEP->>DB: Publish with tenant/status/version guard
        DB-->>PEP: Update result
        PEP-->>U: Success or conflict
    else Deny/unable to verify
        PEP-->>U: Denial or service error
    end
```

In a small application, these responsibilities may live in the same service using direct function calls. In a large organization, PAP/PDP/PIP may be split into separate services. **Splitting services does not automatically guarantee security**: the core question is whether every access path goes through an effective PEP.

## 4. From Approved Policy to Effective Policy

Before evaluating requests, the system must know **which policy version is in effect** for the environment, tenant, and resource type.

A release record might include:

```yaml
policyId: course-publication
version: v12
scope: tenant
status: active
effectiveFrom: "2026-11-28T00:00:00Z"
actions:
  - course:publish
  - course:unpublish
owner: security-team
```

This is an **illustrative metadata model**, not a mandatory format for policy engines. Real implementations may use Git, policy registries, databases, signed bundles, or dedicated control planes.

A safe release workflow should include:

1. **Structural checks:** are actions, resource types, and referenced attributes valid; never accept a malformed policy that silently opens access.
2. **Regression testing:** test both permitted and denied requests, especially cross-tenant and low-privilege cases.
3. **Review and approval:** high-impact changes require accountable approvers; prevent editing policies to grant oneself privileges.
4. **Packaging/versioning:** every decision can be tied back to a policy version.
5. **Distribution and activation:** ensure PDPs/instances apply the right version per rollout plan.
6. **Monitoring and rollback:** detect spikes in `Permit`/`Deny`, cross-version discrepancies, or runtime errors; roll back only to a **verified and permitted** version.

Never allow an untested policy straight to production merely because the deployment pipeline technically succeeded.

### Caution with Multiple Versions Running Concurrently

During a phased rollout, one API might hit a PDP running `v12`, while another hits `v11`. For sensitive changes (such as revoking the ability to grant an admin role), this can cause users to be denied in one place yet permitted in another.

Depending on the system, use **version pinning**, synchronized rollouts, policy revisions in decisions, or consistency controls for privileged operations. What must be defined is **when a new policy must take effect** and how instances that have not received the update are handled; version skew must never be treated as a reason to grant access.

## 5. Mandatory Processing Flow on the Server

A properly implemented PEP should execute in order:

1. **Authenticate subject:** establish the principal from a valid session or credential. For public endpoints, create an explicit `anonymous subject` if policy allows.
2. **Bind business action:** the handler or service determines `course:publish`, `document:read`, `membership:assign_role`, etc., without relying on client-declared `action` to lower checks.
3. **Verify tenant/context:** select the tenant via routing and trusted membership; do not trust headers/bodies as proof of tenant membership.
4. **Load resource:** retrieve the record or virtual resource, status, owner, classification, and relevant approval data.
5. **Evaluate policy:** send complete inputs to the PDP; obtain the decision for the exact request and effective version.
6. **Block when not Permit:** `Deny`, no matching policy, missing attributes, or PDP failure must never turn into `Permit`.
7. **Apply execution constraints:** filter rows/columns, enforce business limits, audit/approval obligations, and write-time guards.
8. **Execute and record outcome:** distinguish authorization decision from transaction, job, or file download outcome.

A short rule for the PEP:

```text
Proceed only when:
  decision.effect == Permit
  AND decision applies to the exact subject/action/resource/context
  AND mandatory scope/obligations can be enforced
  AND the actual operation still satisfies business invariants
Otherwise: do not execute the protected action
```

Specifically, **successful authentication does not equal successful authorization**. Logged-in access must continue through policies on the specific resource.

## 6. Decision Semantics: Not Just True or False

A PDP may return `Permit`, `Deny`, or extended results depending on the engine.

| Result | Interpretation | What Should the PEP Do? |
| --- | --- | --- |
| `Permit` | Policy permits within the evaluated scope | Execute within exact scope and obligations if write conditions still hold |
| `Deny` | Policy determines action is not allowed | Block, produce no side effects |
| `NotApplicable` | No matching policy | Do not allow by default; follow combining/default-deny rules |
| `Indeterminate` | Unable to evaluate with certainty | Do not perform action without a valid Permit |
| Timeout/invalid format | No trustworthy decision | Fail closed, return appropriate service error |

**Never write** `if (decision !== "Deny") allow`. Under that check, `undefined`, `NotApplicable`, or connection errors could be misinterpreted as allowing access.

If the PDP returns **obligations** or **constraints** — for instance, requiring audit logging, restricting visible columns, or scoping to a tenant — the PEP must enforce them. If a mandatory obligation cannot be fulfilled, **never skip it and proceed**.

### Distinguishing Security Outcomes and HTTP Status Codes

- Missing or invalid credentials on an auth-required endpoint: typically `401`.
- Authenticated but lacking permission: typically `403`.
- Cross-tenant object or hiding existence: may use `404`.
- PDP/PIP temporarily unavailable: may use `503` or appropriate system error.
- Resource changed so write is no longer valid: may return `409` or cause-appropriate rejection.

**Fail closed requires not executing unauthorized access**, not returning `403` for every kind of error.

## 7. TypeScript Example: Enforcing a Course Publication Policy

Suppose the business rules are:

- A `publisher` may only publish courses belonging to **a tenant where they hold an active membership**.
- The course must be in `approved` status with a valid approval.
- `course:update` permission cannot be used to bypass publishing checks.
- The server must preserve tenant/status/version conditions at write time; events are emitted only after a valid transaction commits.

### 7.1. Defining Trusted Inputs and the PDP

```ts
type Subject = {
  kind: "authenticated";
  userId: string;
  tenantId: string;           // Verified tenant context.
  roles: ReadonlySet<"viewer" | "editor" | "publisher">;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  approvalValid: boolean;     // Loaded from trusted approval state.
  version: number;
};

type Action = "course:read" | "course:update" | "course:publish";
type Decision = { effect: "Permit" } | { effect: "Deny" };

// Illustrative PDP function: decides only, mutates nothing.
function decide(
  subject: Subject,
  action: Action,
  resource: Course,
): Decision {
  if (subject.tenantId !== resource.tenantId) {
    return { effect: "Deny" };
  }

  if (action === "course:publish") {
    const allowed =
      subject.roles.has("publisher") &&
      resource.status === "approved" &&
      resource.approvalValid;

    return { effect: allowed ? "Permit" : "Deny" };
  }

  // Other actions need dedicated policies, never default Allow.
  return { effect: "Deny" };
}
```

This function is a simple sample illustrating the separation between **role** and **resource conditions**. If department checks, approver-distinct-from-publisher, or step-up MFA are needed, the policy must add the corresponding attributes and conditions. Placing `approvalValid` on the resource does not mean trusting client-supplied data.

### 7.2. PEP in the Publish Handler

```ts
// RequestContext, ResponseContext, repository, and audit
// are assumed interfaces to be implemented in a real application.
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedSubject;
  const tenantId: string = req.trustedTenantContext.tenantId;

  const course = await courseRepository.findInTenant(
    req.params.courseId,
    tenantId,
  );
  if (!course) return res.sendStatus(404);

  const decision = decide(subject, "course:publish", course);

  // PEP: action must not run without a Permit.
  if (decision.effect !== "Permit") {
    await auditAuthorization({
      actorId: subject.userId,
      action: "course:publish",
      tenantId,
      resourceId: course.id,
      decision: "Deny",
    });
    return res.sendStatus(403);
  }

  // Transaction/service MUST re-check active membership,
  // publisher role, tenant, approval, status, and version
  // consistently with the write operation.
  const result = await courseRepository.publishWithGuards({
    actorId: subject.userId,
    tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    requiredAction: "course:publish",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);

  await auditAuthorization({
    actorId: subject.userId,
    action: "course:publish",
    tenantId,
    resourceId: course.id,
    decision: "Permit",
    execution: "Applied",
  });
  return res.sendStatus(204);
}
```

**Critical contract:** `publishWithGuards` must actually re-verify the stated conditions **at write time**. A function name or a `requiredAction` parameter does not create a security constraint on its own. Real systems may use transactions, row-level security, optimistic locking, and a transactional outbox to update state and reliably record publication events.

Also, `auditAuthorization` illustrates post-processing event recording; if policy requires audit logging to be **mandatory and lossless**, design a durable audit/outbox tied to the transaction rather than calling an async log function and ignoring failures.

### 7.3. Policies Must Be Checked at the Write Point

Scenario:

```text
t0: An is still a publisher and course-42 has status=approved
t1: PDP returns Permit
t2: An's publisher role is revoked or approval is canceled
t3: Handler still updates status=published
```

Without a guard, a stale decision allows an out-of-policy operation. This is a **time-of-check/time-of-use (TOCTOU)** vulnerability.

An SQL example showing only part of the resource conditions:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

The SQL statement **does not yet verify role, membership, or approval on its own**. Those conditions must be enforced consistently with the transaction/authorization. If a policy requires revoked permissions to take effect immediately, the system must specify how grant changes synchronize with concurrent transactions.

## 8. Policies for Collections and Multi-Tenant Data

For single-object access, the PDP can evaluate `document:read` on `doc-42`. For lists or searches, a `document:list` check does not automatically grant reading **every** record in the collection.

Suppose tenant A members may only view tenant A documents that are published or draft documents they own.

```sql
SELECT id, title, status
FROM documents
WHERE tenant_id = :trusted_tenant_id
  AND (
    status = 'published'
    OR (status = 'draft' AND owner_id = :authenticated_user_id)
  )
ORDER BY id
LIMIT :page_size;
```

The filter is an illustrative example; real applications may also require ACLs, shared groups, classifications, and field-level permissions. If the policy evaluates user permissions yet the repository returns tenant B data due to a missing `WHERE tenant_id`, then **policy enforcement still fails** even though the PDP decided properly.

The PEP must ensure:

- **Row scope:** every row satisfies tenant, owner, group, or permitted rules.
- **Field scope:** never return emails, private notes, secrets, or unreadable fields.
- **Pagination and counts:** total counts, searches, and autocomplete must not leak forbidden data.
- **Export:** `list/read` does not imply `export_all`; exported file data must be filtered to the exact same scope.
- **Tenant context:** filter values must come from the backend-verified tenant selection, never just headers/body.
- **Secondary enforcement points:** GraphQL, streaming, file downloads, and background jobs must never bypass filters.

### Virtual Resources: Authorizing Before an Object Exists

For `course:create`, there is no new course yet to check ownership. The policy can evaluate on the **collection/parent**:

```text
authorize(
  subject = instructor in tenant A,
  action = course:create,
  resource = course_collection(tenant=A, department=dept-3),
  context = { requestedVisibility: "private" }
)
```

The server verifies the parent belongs to tenant A and the actor is allowed to create within it. After creation, set `ownerId`/`tenantId` from verified data and control subsequent actions separately. **Create permission does not automatically grant publish, delete, or share permissions** on the newly created object.

## 9. Enforcing Policies Consistently Across Entry Points

A system may expose the same functionality through multiple interfaces:

| Execution Path | Example | Required Control Point |
| --- | --- | --- |
| REST API | `POST /courses/{id}/publish` | Handler/service determines `course:publish` on exact course |
| GraphQL | `publishCourse` mutation | Resolver or domain service never bypasses policy |
| WebSocket | Document update commands during open session | Check action/resource per sensitive message, not only on connect |
| Background job | Automated report export requested by user | Check actor/delegation, action, tenant, dataset before running |
| Internal CLI | Operations support tool | Authenticate human or service runner, authorize specific actions |
| Download gateway | Download report file `export-123` | Check `report:download`, owner/tenant, or valid capability |
| Database | Tenant-scoped Query/UPDATE | Row/column guards, transaction/RLS where appropriate |

**Never treat the internal network as a sufficient trust boundary to skip authorization.** A service account authenticated via workload identity still needs appropriate permissions, especially when acting on behalf of users.

### Asynchronous Jobs Need Execution-Time Policies

Suppose a user is authorized to request a report at 9:00, their role is revoked at 9:05, and the worker runs at 9:10. The system must define:

1. **Re-evaluation at runtime:** the worker checks current permissions of the actor, tenant, and dataset.
2. **Bounded delegation:** if business rules allow the task to continue, use an authorization lease/capability with explicit scope, TTL, and integrity.
3. **Revocation/cancellation:** when immediate stoppage is needed, cancel pending jobs or block result retrieval.
4. **Data scoping:** even if using a privileged service account, the worker queries only authorized rows/columns.
5. **Result download:** the generated file is a separate resource requiring an independent download policy.

An `isAuthorized: true` field inside a queue message neither proves the decision is still valid nor prevents message tampering. This creates a **confused deputy** risk where a privileged service is exploited by a low-privilege user.

## 10. Policy Update Lifecycle: Cache, Rollout, Rollback, and Revocation

Policies are not static. Roles can be removed, documents can change owners, courses can change state, or new policy versions can be published. Those changes must reach PEPs/PDPs within the system's effectiveness commitments.

### 10.1. Decision Caches Must Match Exact Context

A decision:

```text
Permit(u-17, course:publish, course-42, tenant-A, policy-v12)
```

must not be reused to publish another course or in tenant B. Caches must include attributes affecting the outcome, such as subject, action, resource, tenant, policy version, role/membership version, status, approval, and time.

You can use short TTLs, event-driven invalidation, token introspection, or membership verification at sensitive operations. If a cache expires while the PDP is unavailable, never default to reusing an old `Permit` indefinitely.

### 10.2. Policy Changes Must Account for Active Grants

When removing `course:publish` from the `editor` role, subjects holding that role must be denied by the defined effective time. If instance A uses the new policy while instance B still runs the old one, authorization state becomes inconsistent.

For sensitive changes, plan for **consistent activation, distribution/invalidation, and runtime version verification**; also define how instances unable to update are handled.

### 10.3. Rollback Only to Valid Policies

When a new version has a configuration bug, rollback can restore availability. However, rolling back to an older version **must not re-open a permission that was revoked due to a security incident** without a risk assessment. Inspect policy diffs, privileged decisions, and recovery conditions.

A signed/verified fallback with a defined effective scope evaluated normally is very different from "when the PDP errors, let every request through".

### 10.4. Grant Expiration and Revocation

Revoking a direct grant may not suffice if the user still receives permissions via a group, role, or another relationship. The system must compute **effective permissions across all sources**. When permissions change, sessions, tokens, cached decisions, workers, and signed URLs must all adhere to the designed validity mechanics.

**Updating a policy in the PAP does not mean the permission is already blocked at every PEP.** Measure and test from the time a change occurs at the source until all real access paths reflect it.

## 11. Error Handling: Fail Closed Yet Operable

A safe enforcement lifecycle must define what happens when:

- A token or session cannot be authenticated.
- Tenant/owner attributes cannot be loaded from the PIP.
- The PDP times out or returns a malformed decision.
- A new policy fails to parse or rollout is incomplete.
- Mandatory row/column filters cannot be applied.
- Database guards fail because the resource/role changed.
- Mandatory auditing cannot be written per the required mechanism.

Principle: **never grant access without a valid `Permit` and guaranteed scope enforcement**. This may mean denying and returning `503` when the PDP is failing, rather than attributing the failure to insufficient user permissions.

A dangerous pattern:

```ts
// Wrong: treating authorization failure as permitted.
const allowed = await authorize(request).catch(() => true);
if (allowed) {
  await courseRepository.publish(courseId);
}
```

A simpler, safer handling pattern:

```ts
let decision: Decision;
try {
  decision = await policyClient.evaluate(authzRequest);
} catch {
  return res.sendStatus(503); // Do not execute action.
}

if (!decision || decision.effect !== "Permit") {
  return res.sendStatus(403); // Distinguish NotApplicable/error per contract.
}

// Proceed only if mandatory constraints can still be enforced.
return performAuthorizedOperation();
```

This is a logic example; interfaces and functions must be implemented to fit the application. Never let an exception thrown after causing side effects skip auditing or treat a failed transaction as successful. All critical mutations should run inside reliable transaction mechanisms.

## 12. Auditing: Which Policy Allowed It and What Actually Happened?

A useful audit record separates **decision** from **execution outcome**:

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-42",
  "policyId": "course-publication",
  "policyVersion": "v12",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "COURSE_VERSION_CHANGED",
  "traceId": "req-abc123"
}
```

Data is illustrative. If the PDP permits yet the transaction fails to update because state changed, the log must record **Permit + Conflict**, never as a successful publication.

A sufficiently contextualized record helps:

- Identify which policy version caused a spike in `Deny` or unexpected permission openings.
- Separate PDP/PIP/PEP faults from business errors.
- Investigate cross-tenant access attempts or privilege escalation attempts.
- Track propagation lag from policy/grant change to PEP reflection.
- Correlate decisions, database transactions, outbox events, and jobs via `traceId`.

Never log passwords, access tokens, secrets, unnecessary personal information, or full sensitive query payloads. Audit stores must have restricted read access, integrity protection, and appropriate retention periods.

### Signals to Monitor

| Signal | What to Check |
| --- | --- |
| Sudden spike in `Permit` after rollout | Did the new policy unintentionally broaden permissions? |
| Mass increase in `Deny` | Is the policy missing roles/attributes or not distributed properly? |
| PDP timeouts or `Indeterminate` | PIP, policy engine, network/schema issues |
| Decisions diverging across instances | Inconsistent policy versions or caches |
| Data changes occurring after `Deny` | Were PEP/transaction guards bypassed? |
| Reports containing multiple tenants | Query scope or worker enforcement flaw |
| Role revoked yet requests still receive `Permit` | Token/cache/grant source or propagation lag |

Auditing does not replace blocking; a system that only alerts "unauthorized update detected" after committing still fails to enforce policies properly.

## 13. Testing Policy Enforcement Across Layers

Testing must cover **decision inputs, enforcement paths, and data outcomes**.

### 13.1. Decision Matrix

For policy `course:publish`:

| Subject | Action | Resource/Context | Expectation |
| --- | --- | --- | --- |
| Publisher tenant A | `course:publish` | Course A, `approved`, valid approval | `Permit` |
| Editor tenant A | `course:publish` | Course A, `approved` | `Deny` |
| Publisher tenant A | `course:publish` | Course B, `approved` | `Deny` |
| Publisher tenant A | `course:publish` | Course A, `draft` | `Deny` |
| Publisher tenant A | `course:publish` | Course A, approval canceled | `Deny` |
| Anonymous | `course:publish` | Any course | Do not execute |
| Publisher with just-revoked role | `course:publish` | Course A | `Deny` per effective timing |
| Publisher tenant A | Undeclared action | Course A | Default deny |

### 13.2. Unit Tests for Policies (PDP)

For `decide` or the policy engine, thoroughly test combinations of roles, tenants, states, owners/approvals, actions, and missing attributes. With versioned policies, run the same test suite against each candidate release to catch unintended behavior changes.

Test `NotApplicable`, `Indeterminate`, and attribute failures too. If using policy combining, test precedence between `Permit` and `Deny`.

### 13.3. Integration Tests for PEP and Database

Send real requests through the API and verify **database, events, jobs, files, and response** afterward. Never assert only HTTP status.

```text
Given: An is an editor in tenant A, course-42 is approved
When:  An POSTs /courses/course-42/publish
Then:  API denies for lacking action course:publish
And:   course-42 does not transition to published
And:   no CoursePublished event is emitted

Given: An is a publisher in tenant A, course-99 belongs to tenant B
When:  An swaps the ID to course-99 and calls publish
Then:  API denies or hides resource existence
And:   tenant B data remains unchanged

Given: An is a publisher in tenant A, course-42 is approved
When:  approval is canceled before the write transaction
Then:  guard prevents update
And:   no successful publication event occurs

Given: PDP cannot return a trustworthy decision
When:  An calls publish API
Then:  API fails safely (e.g., 503)
And:   no database updates or job enqueues occur
```

### 13.4. Testing Rollout, Caching, and Concurrency

Beyond standard unit/integration tests, verify:

1. **Old and new policies running simultaneously:** which instances still hold withdrawn permissions? Does the system meet its effectiveness SLA?
2. **Stale cache:** role removed, owner changed, or document state changed; is a cached `Permit` wrongly reused?
3. **Race conditions:** approval/role revoked between PDP permit and write transaction.
4. **PIP/PDP fault injection:** timeouts, malformed schemas, network failures, and missing policies; must never open access.
5. **Side paths:** GraphQL, WebSockets, batch APIs, CLI, workers, and download endpoints enforce exact actions.
6. **Tenant leakage:** list, count, search, dashboard, and export queries contain no out-of-scope rows/columns.
7. **Obligation failure:** if policy requires auditing or field restrictions that the PEP cannot fulfill, stop per contract.
8. **Rollback:** revert to an approved policy without accidentally re-opening security-revoked privileges.

**Success criteria:** for denied or error authorization cases, no data is disclosed and no unauthorized operations cause side effects.

## 14. Operational Process to Put Policies into Practice

Use a short checklist for each feature requiring authorization:

| Step | Verification Question | Expected Evidence |
| --- | --- | --- |
| 1. Define actions | What is the business operation and sensitivity level? | Unambiguous action catalog |
| 2. Identify resources | Where do ID, tenant, owner, status, and classification come from? | Schema and trusted PIP |
| 3. Write policy | Are RBAC/ABAC, object, context, and default deny clear? | Policy with allow/deny test cases |
| 4. Approve | Was the change reviewed by accountable owners? | Version and sign-off |
| 5. Activate | Which version do PDPs/instances use? | Rollout status and version checks |
| 6. Place PEPs | Do all entry points enforce checks obligatorily? | List of protected endpoints/services/workers |
| 7. Preserve scope | Do queries, payloads, and transactions preserve tenant/object/field bounds? | Code guards and integration tests |
| 8. Record | Are decisions distinguished from update outcomes? | Safe audit/traces |
| 9. Revoke/rollback | Where and how fast do role/policy changes take effect? | Invalidation/rollback procedures |
| 10. Failure testing | Are PDP/PIP timeouts, stale caches, and race conditions blocked? | Fault-injection tests |

The checklist does not require splitting everything into microservices. It simply requires that the system **can prove** the chain from approved policy to actual execution is unbroken.

## 15. Practice Exercise

A multi-tenant training platform has these features:

- `course:publish`: publishers publish approved courses.
- `membership:assign_role`: tenant admins may only assign `viewer` or `editor` roles within the tenant they administer.
- `report:export`: analysts export enrollment statistics for authorized tenants and datasets.
- `report:download`: download generated files per owner/tenant or valid share permissions.

Design:

1. **Policies:** write a subject–action–resource–context table for all four actions, including RBAC, ABAC, tenant, and approval or time conditions.
2. **Lifecycle:** describe steps from a new policy change to production PDP activation. Who approves, which version is active, and how to confirm rollout completed?
3. **Enforcement:** identify PEPs in APIs, services, workers, databases, and downloads. How do you prevent a tenant A admin from assigning roles to tenant B users?
4. **Consistency:** if an analyst's permissions are revoked after enqueueing a job, choose between re-evaluation, bounded leases, or job cancellation; explain why data scope still cannot be exceeded.
5. **Testing:** write at least eight tests covering missing role, wrong tenant, wrong state, overly high new role, cross-tenant export, downloading another person's file, PDP timeout, and stale cache.
6. **Auditing:** create a record showing policy version, `Permit/Deny` decision, and actual operation outcome; list at least two metrics to monitor during rollout.

**Self-assessment:** The PDP uses a new policy denying tenant B report exports, yet a legacy worker still exports them because it trusts `isAuthorized=true` in the queue. The flaw is **inconsistent policy enforcement across access paths**; the job requires a properly scoped PEP/delegation, lifecycle-aware verification, and tenant-restricted queries.

## Key Takeaways

**Policy enforcement is the stage that turns approved, activated rules into actual access control behavior.** The PDP uses policies and attributes from the PIP to decide over **subject–action–resource–context**; the PEP must block whenever there is no valid `Permit` and maintain action, object, tenant, field, state, and time constraints at the execution point. The PAP governs policy changes and releases, while auditing and testing confirm outcomes across deployments, revocations, caching, or rollbacks. A policy only truly protects the system when **every sensitive access path enforces the same permission boundaries and causes no side effects when denied**.
