# Refactoring Global Privileges

## Learning Objectives

Upon completing this lesson, learners will be able to:

- Analyze why global privilege mechanisms in legacy systems—such as `isAdmin`, `superuser`, roles shared across multiple tenants, or over-privileged service accounts—can create **privilege escalation** and control bypass paths.
- Distinguish **global role**, **global policy**, **workload privileges**, and **resource-level permissions** so they do not inadvertently replace a simple mechanism with a complex authorization system that remains overly broad.
- Translate **least privilege, secure defaults, defense in depth, complete mediation, and fail securely** into verifiable **security invariants** during refactoring.
- Design a permission model following **actor – action – resource – tenant/scope – context**, while keeping legitimate system-wide administrative use cases under strict control.
- Build a phased transition plan covering inventory, new policy creation, parallel observation, testing, bounded rollout, legacy privilege revocation, and final-state verification.
- Evaluate risks when services and workers run different policy versions, permission caches have not expired, legacy data lacks tenant attribution, or rollbacks restore old bypass paths.
- Create a positive/negative test matrix, monitor audits, and make rollout decisions based on evidence rather than merely observing that features still work.

**Module context:** This lesson belongs to the *Legacy refactoring* chapter of the *Secure Design Principles* module. The module focuses on applying secure design principles—especially **least privilege, secure defaults, defense in depth, and fail-secure error handling**—alongside identifying trust boundaries, reducing attack surface, and evaluating architectural decisions prior to implementation. Refactoring global privileges is a classic example of a change that can leave a system **functionally working yet insecure** if invariants are not preserved throughout the transition.

## 1. What Are "Global Privileges" in Legacy Systems?

### 1.1. Common Forms

In long-lived systems, permissions may be structured in several ways:

- An `isAdmin` or `isSuperUser` flag on the user profile, checked across dozens of controllers.
- A system-wide `ADMIN` role reused for tasks that only require permissions within a single organization, project, or course.
- A `MANAGE_ALL` permission simultaneously allowing reading data, editing configs, exporting information, granting roles, and deleting resources.
- A `global_permissions` table or config variable read by every module without specifying impact by action and resource.
- Gateway middleware checking a coarse role while downstream services trust that the request has already been authorized.
- A shared database account or service account holding full privileges because multiple components use it.
- "Support admin" able to view every tenant's data without purpose, time bounds, or audit trails.
- An allow-by-default mechanism with a few exceptions written as `if (notAdmin) deny`.

**Global privileges are not automatically wrong.** There are genuinely organization-wide operational tasks, such as infrastructure configuration control or cross-tenant incident handling under proper approval. Risk arises when privileges have overly broad scope, untrusted sources, unclear lifetimes, single-path checks, or cannot be revoked/audited.

### 1.2. Two Meanings to Distinguish

In this lesson, "global privileges" covers two distinct notions:

1. **System-wide effective privilege:** an actor or workload is permitted to operate on nearly every resource, sometimes across multiple tenants, based solely on a flag or role.
2. **Centralized or shared authorization mechanism:** a system/utility evaluates permissions for multiple services. Centralizing policy definitions can be helpful, but enforcement points and decision inputs must still be sufficiently precise.

The refactoring goal **is not to eliminate every centralized mechanism**. The goal is to eliminate ambiguous allow decisions, reduce effective privileges, and establish proof that every sensitive operation is appropriately controlled where it executes.

### 1.3. Example Flaw from a Simple Check

```typescript
// Legacy: a single global flag grants very broad privileges.
async function exportGrades(user: User, courseId: string) {
  if (!user.isAdmin) throw new ForbiddenError();
  return database.exportAllGrades(courseId);
}
```

This snippet fails to answer:

- Did `isAdmin` come from a verified source, or could the client supply it?
- Admin of a **course**, **school**, **tenant**, or the **entire platform**?
- Is this person allowed to **export grades**, or only edit course settings?
- Which unit owns `courseId`, and is additional consent or approval required?
- Is the privilege still valid if the role was revoked or the course changed owners?
- Does the export command flow through a worker or cache using a different policy?

Renaming `isAdmin` to `hasPermission("export")` solves nothing if the new function still returns true for any admin without checking the resource and tenant.

## 2. Why Does Privilege Refactoring Easily Introduce New Vulnerabilities?

### 2.1. Scattered Permission Control Paths

A legacy application often relies on inconsistent checks:

```text
Controller A:  if isAdmin -> allow
Controller B:  if role != GUEST -> allow
Service C:     assumes gateway already checked
Batch worker:  trusts tenant_id from queue message
Cache layer:   returns response by resource_id only
Database:      connects using shared administrator account
Support tool:  bypasses policy with emergency flag
```

When migrating to new permissions, some paths use the new policy while others keep calling old code. Changing only the main controller without finding batch workers or caches can **open an unauthorized access path**, even while UI tests pass.

### 2.2. Distinct Risk Categories

| Risk | Consequence | Example |
| --- | --- | --- |
| **Overprivilege** | Subject holds more rights than needed | Content manager can export financial data |
| **Confused deputy** | High-privilege service acts on behalf of a low-privilege caller | Worker using DB admin reads another tenant from self-declared message |
| **Broken object-level authorization** | Checks role without checking relationship to object | User guesses an out-of-org course ID and accesses it |
| **Fail-open** | Missing or failing policy leads to allow | `if (decision !== "DENY") run()` |
| **Policy drift** | Old and new services interpret permissions differently | API v2 tightened checks, v1 endpoint still allows |
| **Stale grant** | Revoked privileges continue via cache/old jobs | Role removed, yet export still executes |
| **Tenant confusion** | Confusing tenant source or misattributing legacy data | Records missing tenant returned to a default tenant |
| **Privilege creep** | Temporary permissions granted and never revoked | `manage_all` token persists after migration |

A sound refactoring must reduce these risks while preserving **validly authorized** business behavior.

## 3. Starting from Current Trust Boundaries and Data Flows

Consider a multi-tenant online learning platform with course management, grading, and score export:

```mermaid
flowchart LR
    U["Learner / Instructor / Admin"] --> G["API Gateway"]
    G --> A["Learning API"]
    G --> M["Legacy Admin API"]
    A --> P["New Policy Layer"]
    A --> D[("Learning DB")]
    M --> D
    A --> Q[("Export Queue")]
    Q --> W["Legacy Export Worker"]
    W --> D
    W --> S[("Object Storage")]
    A --> C[("Cache")]
    M --> L["Audit / Telemetry"]
    W --> L
```

**Boundaries to inspect:**

- **Client → Gateway:** who is authenticated, and which headers and cookies are client-controlled?
- **Gateway → API/Legacy Admin:** is any path accepting a self-asserted role like `X-Global-Admin`?
- **API → Policy:** who decides permissions, which rules apply, and how are mismatches handled?
- **Service → Database:** how many tenants can the connection account read/write, and do data filters actually run?
- **API → Queue → Worker:** is the message treated as proof of authorization, or as unverified data requiring validation?
- **Worker → Storage:** are exported files protected by tenant/actor and appropriate download permissions?
- **Service → Cache/Telemetry:** can cached or logged data cross actor boundaries?

Every arrow raises questions about **data origin, granted privileges, decision points, and spoofing consequences**. Do not diagram only HTTP requests while ignoring background data paths.

## 4. Defining Security Invariants Before Changing Code

A **security invariant** is a security property that must hold in the acceptable legacy state, the transitional state, and the target architecture. Notably, refactoring may require **tightening** an insecure legacy behavior rather than preserving it under "backward compatibility."

| Code | Invariant to Protect | Required Evidence |
| --- | --- | --- |
| `INV-AUTH` | Every protected operation has valid authentication/authorization proof | Negative tests for missing, invalid, expired credentials |
| `INV-SCOPE` | Allow matches actor, action, resource, tenant, and current conditions | Integration tests of role × action × resource |
| `INV-TENANT` | No cross-tenant read/write/disclosure outside explicit grants | Tests across API, DB, cache, export, storage |
| `INV-LEAST` | Runtime/workload privileges suffice only for specific tasks | IAM/DB grants and denied prohibited commands |
| `INV-DENY` | Without a trustworthy allow, or on policy error, sensitive actions do not run | Fault injection, no-match, and timeout tests |
| `INV-AUDIT` | Traceable who did what via which workload under which policy | Audit tests and log access controls |
| `INV-TRANSITION` | Old routes, new routes, and mixed versions create no bypass paths | Contract tests, canary, rollback rehearsals |
| `INV-SECRET` | Credentials and sensitive data do not leave permitted scopes | Log/trace, payload, and outbound tests |

Example:

> For any student grade export operation, only an actor or delegated grant holding `grade:export` on a course within an approved scope may create and execute the job; without a valid allow, no file is created—even if the policy engine errors, stale cache entries exist, or a worker receives an old message.

An invariant should have an **owner, scope, approved exceptions, enforcement path, and measurement method**. Naming a function `authorize()` is not proof the invariant holds.

## 5. Inventorying Global Privileges Before Refactoring

### 5.1. Finding Granted, Used, and Executed Privileges

You cannot safely remove `isAdmin` without knowing every task it guards. The inventory should cover:

- Users, groups, and global roles that can be granted; how they are created, modified, and revoked.
- All role/permission check sites across APIs, workers, cron jobs, admin tools, and error handlers.
- Legacy routes, experimental routes, GraphQL resolvers, gRPC methods, WebSocket subscriptions, callbacks, and imports/exports.
- Shared database accounts, cloud credentials, service tokens, queue permissions, storage, and secrets.
- Cache policies, token claims, session data, and places where `isAdmin` is copied or inferred.
- Emergency/break-glass privileges and manual paths known only to operators.
- Genuine business exceptions: tenant administration, customer support, compliance, or data recovery.

**Reading source code alone is not enough:** effective privileges also reside in deployment configs, IAM, database roles, routing, policy engines, and external systems. Compare **intended permissions** against **actual effective permissions** in an appropriate test environment.

### 5.2. Illustrative Inventory Table

| Execution Path | Legacy Check | Effective Privilege | Asset | Risk |
| --- | --- | --- | --- | --- |
| `POST /courses/{id}/publish` | `isAdmin` | Publish any course | Learning content | Cross-tenant mutation |
| `GET /students/{id}/progress` | `role != GUEST` | View student progress | Personal data | Unauthorized access by ID |
| `POST /grades/export` | `MANAGE_ALL` | Export grades across tenants | Student records | Bulk data exposure |
| `POST /support/impersonate` | Support global flag | Act as another user | Identity, audit | Uncontrolled impersonation |
| `Export Worker` | Only checks message exists | DB read all tenants; storage write all | DB and export files | Confused deputy |
| `GET /legacy/reports` | Trusts Gateway | Direct DB query | Reports | Bypass of new policy |
| `/admin/debug` | IP restriction only | Read sensitive configs/logs | Secrets/metadata | Internal info disclosure |

This table does not automatically declare every row wrong. It identifies **which paths need verification, where privileges can be reduced, and which legitimate business behaviors must be preserved or replaced**.

### 5.3. Handling "Apparently Unused" Privileges

A role rarely seen in logs might support periodic maintenance. Do not delete it solely because it did not appear over a few days. Cross-check owners, business calendars, hidden jobs, recovery procedures, and telemetry reliability.

Conversely, a privilege existing "because it was always granted that way" is not justification to keep it. If no valid purpose can be confirmed, isolate it or enter it into a review process with clear criteria.

## 6. Designing the Target Permission Model: Actor – Action – Resource – Scope – Context

### 6.1. Roles Are Not Resources

A role can simplify policy administration, yet should not constitute the entire allow decision. For `grade:export`, check:

1. **Actor:** who initiated it, and are they authenticated?
2. **Action:** exporting grades, entering grades, reading reports, or deleting records?
3. **Resource:** which course, class, student, or dataset?
4. **Tenant/scope:** within which unit/organization does the actor hold rights?
5. **Context:** object state, grant expiration, approval requirement, access purpose.
6. **Workload:** which service or worker is executing, and is it authorized to call the endpoint and access the data store?

For instance, an instructor holds `grade:read` for two assigned classes, not `grade:export:all` across the entire school. A school admin may administer **their assigned school**, not every organization on the platform. A support engineer may hold time-bounded, ticket-approved troubleshooting access without default global read access.

### 6.2. Permission Model Types

| Model | Strengths | Limitations to Supplement |
| --- | --- | --- |
| **RBAC** | Role-based administration is easy to understand | Roles become too broad; lacks resource context |
| **ABAC** | Evaluates actor, resource, and environment attributes | Must verify attribute sources; policies can grow complex |
| **ReBAC** | Fits ownership, membership, instructor–class relationships | Relationships must stay current and tamper-proof |
| **Capability/delegated grant** | Permits a specific task with scope and expiration | Must protect tokens/grants, prevent replay, handle revocation |
| **Hybrid** | Roles for responsibility groups, policy for resources | Must clearly define decision points and deny precedence |

A single framework is not required across all services. What matters is a **verifiable authorization contract that creates no unexpected allow paths**.

### 6.3. Role-to-Action-to-Scope Matrix

| Business Role | Actions | Allowed Scope | Disallowed Examples |
| --- | --- | --- | --- |
| Instructor | `grade:read`, `grade:update` | Assigned classes; gradable state | Editing another class's grades or reading all tenants |
| Course admin | `course:publish`, `course:edit` | Assigned courses | Granting IAM admin or exporting financial info |
| Tenant admin | `user:manage` within tenant | Verified tenant and valid targets | Granting permissions for another tenant |
| Auditor | `audit:read` | Approved audit scope | Deleting/editing logs, changing roles |
| Approved support | `support:inspect` | Specific tenant/ticket/purpose and TTL | Unlimited impersonation or bulk export |
| Platform ops | System operations split by duty | Approved infrastructure/resources | Automatically reading all personal data unnecessarily |

**Preserve separation:** infrastructure admin, tenant admin, and student-data access do not implicitly include one another.

## 7. Moving from Global Flag Checks to Structured Decisions

### 7.1. Anti-Pattern Code Sample

```typescript
// Legacy pattern prone to over-granting permissions.
async function changeCourseOwner(req: Request) {
  const isAdmin = req.user?.isAdmin || req.headers["x-admin"] === "true";
  if (!isAdmin) throw new ForbiddenError();

  return db.updateCourseOwner(
    req.params.courseId,
    req.body.newOwnerId
  );
}
```

Issues here:

- Client-controlled headers can spoof identity.
- `isAdmin` is not scoped to course/tenant.
- Does not verify whether `newOwnerId` is valid within the unit.
- Uses broad DB privileges if the query is unconstrained.
- Defines no audit rules, approvals, or policy-failure handling.

### 7.2. Target Design Pattern

```typescript
type VerifiedPrincipal = {
  actorId: string;
  tenantId: string;
  workloadId: string;
};

async function changeCourseOwner(
  principal: VerifiedPrincipal,
  courseId: string,
  newOwnerId: string
) {
  // principal must come from verified authentication,
  // never constructed directly from caller headers.
  const course = await courses.findWithinTenant({
    tenantId: principal.tenantId,
    courseId
  });
  if (!course) throw new PublicNotFoundError();

  const decision = await policy.authorize({
    actorId: principal.actorId,
    workloadId: principal.workloadId,
    action: "course:transfer-ownership",
    resourceId: course.id,
    resourceTenantId: course.tenantId,
    targetActorId: newOwnerId,
    context: { courseState: course.state }
  });

  if (!decision.valid || !decision.allowed) {
    throw new PublicNotFoundError();
  }

  await courses.transferWithinApprovedScope({
    courseId: course.id,
    tenantId: course.tenantId,
    newOwnerId,
    authorizationVersion: decision.policyVersion
  });
}
```

This is **illustrative pseudocode**, not a complete implementation. The write path must guard against *time-of-check/time-of-use* if ownership or course state can change between check and update. Transactions, optimistic concurrency checks, row locks, or appropriate re-checks may be needed. `transferWithinApprovedScope` must validate the recipient within scope; naming a function "approved" does not guarantee safety.

### 7.3. Explicit Allow and Fail Securely

Specifically avoid:

```typescript
// INSECURE: NO_MATCH, TIMEOUT, and ERROR can slip through.
const outcome = await policy.evaluate(input);
if (outcome === "DENY") throw new ForbiddenError();
await sensitiveAction();
```

Principle-aligned pattern:

```typescript
const outcome = await policy.evaluate(input);

if (outcome !== "ALLOW") {
  throw new AuthorizationNotGrantedError();
}

await sensitiveActionWithinApprovedScope();
```

In production, `ALLOW` requires verified **source, scope, expiration, policy version, and validity**. If the policy service times out, the action may be denied or queued as pending by design, never auto-elevated to admin to maintain uptime.

## 8. Choosing Enforcement Points: Centralized Policy, Distributed Enforcement

Refactoring often moves policies into a shared service. That creates an opportunity for consistency, yet also creates risk if components assume the PDP alone suffices and omit enforcement.

- **Policy Decision Point (PDP):** evaluates policy over actor, action, resource, and context.
- **Policy Enforcement Point (PEP):** blocks or executes the operation based on that decision.
- **Policy Information Point (PIP):** trusted source of attributes/relationships for PDP evaluation, if the architecture includes one.

```mermaid
flowchart TD
    R["Request to Course Service"] --> I["Authenticate user and workload"]
    I --> E["PEP: action + resource + tenant"]
    E --> P["PDP: new policy"]
    P -->|Deny / No match / Error| X["Do not execute operation"]
    P -->|Scoped Allow| D["Tenant-checked data access"]
    D --> DB[("Course DB")]
    D --> O["Permitted response / side effect"]
    E --> A["Audit decision + outcome"]
```

If a `legacyAdminBypass` remains in another service, the system still violates the invariant. **A centralized PDP does not replace complete mediation:** REST, gRPC, jobs, bulk APIs, caches, and admin routes must all have appropriate PEPs/controls.

### 8.1. The Gateway Does Not Replace Object-Level Authorization

The gateway can authenticate users and route traffic, yet does not necessarily know which tenant owns a course or whether a user may transfer its ownership. The resource-owning service should authorize where full context exists, supplemented by query constraints or RLS where appropriate.

### 8.2. Policy States Must Be Clearly Distinguished

| Result | Meaning | Behavior for Sensitive Operations |
| --- | --- | --- |
| Valid `ALLOW` | Specific permission within valid scope and lifetime | Execute within bounds |
| `DENY` | Explicit deny rule matched | Do not execute |
| `NO_MATCH` | No applicable allow rule matched | Do not execute |
| `INDETERMINATE` | Unable to evaluate due to input/policy error | Do not execute |
| `STALE` | Decision older than required freshness | Re-evaluate or do not execute |
| `INVALID_IDENTITY` | Unable to verify user/workload | Do not execute |

Not all tools use these exact names; reviews must verify how **the application maps tool outputs to side effects**. A test returning HTTP 403 after an export message was already pushed to a queue is still an enforcement bug.

## 9. Tenant Isolation in Legacy Data Systems

### 9.1. Legacy Data May Lack Clear Partitioning

Legacy tables like `courses`, `grades`, `users` may lack a consistent `tenant_id`, or use global IDs accessed via admin roles. Privilege refactoring requires knowing **who owns each record, who may access it, and which records cannot be classified**.

A commonly effective sequence:

1. Identify authoritative sources for tenants/organizations and student–course relationships.
2. Design new fields/relationship schemas without inferring tenant from untrusted headers.
3. Backfill from trusted sources; identify orphaned records and ambiguous cases.
4. For unscoped records, **do not assign a default tenant to allow reads**; route to a controlled triage process.
5. Add data constraints/query logic enforcing permissions, testing legacy–new states.
6. Remove overly broad legacy read paths only after all legitimate consumers have migrated.

### 9.2. Queries Must Guarantee Scope

```sql
-- :verified_tenant_id comes from authenticated context.
-- Actor permission on the course must still be checked separately.
SELECT grade_id, course_id, student_id, score
FROM grades
WHERE tenant_id = :verified_tenant_id
  AND course_id = :course_id;
```

Tenant conditions support defense in depth, yet **sharing a tenant does not mean permission to view every student**. Limits by assigned class, course state, fields, and purpose may still be needed.

If using row-level security, check whether the service role bypasses RLS and whether job/migration roles are reachable from user-facing paths. Do not assume "enabling RLS" alone fixes all authorization flaws.

### 9.3. Caches Create Bypass Paths After Refactoring

A cache key `grade:{studentId}` can return wrong-tenant or unauthorized data when two actors share an ID. Ensure:

- Partition cached data appropriately by tenant and scope.
- Avoid caching personalized responses and serving them to other actors.
- Distinguish data cache TTL from **authorization decision validity duration**.
- Invalidate authorization caches when roles, relationships, or resource states change per policy requirements.
- Test when a new service uses policy v2 while cache entries were populated under policy v1.

Caches must never become a PEP-bypass path simply because a request "doesn't hit the database."

## 10. Refactoring Privileges of Workloads, Workers, and Admin Tools

### 10.1. Shared Service Accounts Are a Second Global Privilege

Even after fixing user roles, a worker with database admin credentials can still be abused to access unauthorized data. Check:

- Which services/workloads need read, write, messaging, storage, or secret access?
- Can privileges be bounded by action, resource, tenant, environment, and time?
- Do they hold rights to delegate further, impersonate other identities, or edit policies?
- Can high-privilege migration jobs be separated from API runtime?
- If a workload is compromised, what is the maximum blast radius?

For example, `export-worker` should have a dedicated identity, rights to consume approved queues, read data within job scope, and write files to the designated location; it should not share a cloud admin role with deployment tools by default.

### 10.2. Queue Messages Do Not Carry Inherent Authority

A message like:

```json
{
  "actor_id": "user_42",
  "tenant_id": "tenant_B",
  "role": "global_admin",
  "export_all": true
}
```

does not prove the user is authorized. A low-privilege producer or buggy integration could emit these fields. Common solution:

1. API authenticates actor and authorizes job creation.
2. Persist an **authoritative job record** with actor, tenant, scope, expiration, and approved status.
3. Queue carries `job_id`; broker restricts producers and consumers.
4. Worker uses verified workload identity, loads the job record, and verifies authorization at execution time per chosen model.
5. Queries and storage still constrain tenant, resource, and fields; outcomes are audited.
6. Retries, replays, and dead-letters never mint new permissions or create unauthorized files.

For long-running jobs, clearly decide whether to **re-authorize at execution** or use a scoped, time-bounded delegated grant. One rule need not fit every workflow, yet "the job is already in the queue" is never unbounded authority.

### 10.3. Support and Admin Operations Are Special Cases

Customer support or incident response may require conditional cross-tenant access. Do not grant all support agents permanent `read_all`. Instead, consider:

- Restricting a dedicated support group to request controlled access.
- Specifying tenant, data class, ticket/purpose, and expiration bounds.
- Requiring approval or step-up authentication for high-impact actions.
- Auditing the real actor and executed actions; avoid silent impersonation.
- Providing revocation/rotation and alerts for anomalous grants.

These remain privileged rights and require review under organizational policy. **Removing all emergency tools with no replacement** creates operational risk; the goal is preventing them from becoming the default path.

## 11. Planning Transition Without Disrupting Operations or Opening Privileges

Safe refactoring rarely succeeds via a single commit replacing `isAdmin` with `permissions[]`. You must know which systems rely on old privileges and which transitional states are acceptable.

### 11.1. Suggested Phases

| Phase | Objective | Safety Gate |
| --- | --- | --- |
| **0. Inventory & baseline** | Document effective rights, routes, actors, workloads, and exceptions | Do not alter current behavior before understanding impact |
| **1. Define invariants** | Lock in properties that must always hold, including fixing insecure legacy behavior | Owner, threat model, and verification criteria defined |
| **2. Build new policy** | Define action/resource/scope, PEPs, and policy tests | Missing rule never becomes allow; trusted identity source |
| **3. Shadow evaluation** | Evaluate new policy in parallel to measure divergence without changing outcomes | Protect shadow logs; trigger no side effects from shadow |
| **4. Enforce on canary** | Apply new policy to limited routes/tenants | Mandatory gates and negative/fault tests pass |
| **5. Expand coverage** | Migrate services/workers, remove bypass paths | Both legacy and new paths preserve invariants |
| **6. Revoke legacy grants** | Delete unneeded privileges, routes, and old flags | Zero legitimate consumers still depend on legacy path |
| **7. Verify and monitor** | Reconcile effective permissions, audits, policy drift | Production-like evidence and recovery runbook ready |

Do not equate phases with a fixed calendar schedule. Teams may merge or split steps, provided clear **technical gates** govern expanding access and revoking privileges.

### 11.2. Shadow Mode: Benefits and Limitations

In **shadow evaluation**, requests still use the current decision while the new policy evaluates in parallel and logs discrepancies. This reveals:

- Cases where legacy allows but the new policy denies.
- Cases where the new policy allows more broadly than legacy.
- Missing context data, such as unknown resource tenant.
- Rare business flows lacking corresponding rules.

**Shadow mode does not prove the system is safe:** if the legacy path is overly broad, it continues allowing traffic during shadow mode. Time-box shadow runs, fix severe vulnerabilities by priority, avoid logging unnecessary sensitive data in telemetry, and never widen new rules merely to match broken legacy allows.

### 11.3. Classifying Discrepancies Between Two Policies

| Legacy Result | New Result | Interpretation to Review |
| --- | --- | --- |
| Allow | Allow | Appears compatible, still check actual scope |
| Allow | Deny | New policy may fix overprivilege **or** break valid business access |
| Deny | Allow | **High alert:** new policy may expand privileges; needs clear justification |
| Deny | Deny | Compatible outcome; still check side effects |
| Error/Unknown | Allow | Fail-open risk; identify allow source |
| Allow | Error/Unknown | New path may hurt availability; disallow policy-violating fallbacks |

Do not aim for 100% parity by reproducing flawed allows. Compare against **security invariants and valid business needs**, not treating legacy as the security standard.

## 12. Synchronizing Schemas, Tokens, Sessions, and Policies During Transition

### 12.1. Permission Data May Span Multiple Versions

An older user token still carries `isAdmin=true`; a new service enforces tenant-scoped grants while an old endpoint still checks the claim. Upon role revocation, one branch may deny while another continues allowing until token expiry.

Define:

- Which claims are verified and from which issuer?
- Which audience is the token for, and how long does it remain valid?
- Are permissions issued from a snapshot or checked against current policy?
- When a role is revoked, what level of invalidation/introspection or TTL cap is required?
- Which services accept v1 vs. v2 tokens in each phase?
- Can any route still accept the legacy global admin flag in violation of the new policy?

Correctness must be tested across **all simultaneously active versions**, not just the latest build.

### 12.2. Data Migration via Expand–Migrate–Enforce–Contract

Suppose a `user_roles` table currently stores global roles. You can:

1. **Expand:** add new role–scope relationships while keeping the old schema compatible for a controlled period.
2. **Migrate:** map grants from authoritative data, triage records lacking tenant attribution, and verify with owners.
3. **Enforce:** new services read the new policy; legacy paths receive equivalent protection or are blocked.
4. **Contract:** remove old flags and grants once all consumers have migrated and recovery plans are verified.

Never automatically map `GLOBAL_ADMIN` to `TENANT_ADMIN` across **all tenants**, as that recreates overbroad privileges under a new name. Conversely, if an operations group has legitimate cross-tenant responsibilities, design a dedicated controlled grant rather than silently breaking incident response.

### 12.3. Defaults When Migration Data Is Missing

If a user lacks a new grant row, code must not infer `ALLOW` from an untrusted legacy flag. Decide how to handle it:

- Temporarily deny sensitive actions and surface a classification-needed state.
- Flag the account/resource for migration.
- Allow only reviewed compatibility mechanisms that are time-bounded, scoped, and audited.
- Restrict who can provision missing new grants and require justification.

**Deny by default** does not mean halting all functionality, but refusing protected operations without a valid authorization basis.

## 13. Controlling Caches, Revocation, and Effective Privileges

### 13.1. Granted Privileges Differ from Exercised Privileges

A user may hold an old token, an active session, and cached `allow` results. Deleting an `isAdmin` row in the database **does not immediately revoke** permissions snapshotted elsewhere.

Measure and design:

- Token/grant TTLs and how expiry interacts with privilege change timing.
- Authorization cache invalidation by actor, resource, tenant, or policy version.
- Re-verification rules for sensitive actions like bulk exports, role grants, and deletions.
- How workers handle jobs created prior to privilege revocation.
- Alerts for services running stale policy versions past acceptable bounds.

### 13.2. Never Cache Decisions Without Scope

A key like `authz:user_42` omits action and resource. Reusing `ALLOW` across all operations becomes a **reincarnation of global privileges**.

Keys should incorporate policy-relevant attributes—potentially actor, workload, action, resource, tenant, policy version, and conditions. Yet a long key **does not prove correctness** if input attributes are unverified or caches fail to invalidate on time.

Depending on sensitivity and performance, consider caching partitioned base data and evaluating policy on every read rather than caching personalized responses.

## 14. Error Behavior and Emergency Mechanisms

### 14.1. Never Substitute Missing Permissions with Global Privileges

Legacy systems often include fallback branches:

```typescript
// INSECURE: policy error falls back to legacy admin flag.
try {
  return await newPolicy.authorize(request);
} catch {
  return request.user.isAdmin; // Unbounded bypass!
}
```

This makes refactoring look stable while **recreating old weaknesses during dependency failures**—precisely when attackers may exploit abnormal states.

Intentional pattern:

```typescript
async function requireAuthorization(input: PolicyInput) {
  try {
    const result = await newPolicy.authorize(input);
    if (!result.valid || !result.allowed) {
      throw new ForbiddenError();
    }
    return result.scope;
  } catch (err) {
    // Distinguish permission denial, timeout, and system errors internally.
    // Never allow an operation just because policy failed to respond.
    throw mapToSafePublicAuthorizationError(err);
  }
}
```

In practice, distinguish **denied** from **temporarily unable to verify** for operations/auditing, even though neither executes the sensitive action. Never return raw tokens, sensitive policy internals, or user data in error responses.

### 14.2. Break-Glass Is Not a Permanent Global Admin Role

Some recovery tasks require temporary elevated rights. A break-glass pattern may include:

- Separate identity/mechanism, not embedded in ordinary runtime services.
- Strong authentication and risk-proportional approval.
- Explicit scope and expiration with revocation capability.
- Audits enabling investigation of the real actor, reason, scope, and outcome.
- Alerts and post-action review.
- Drills verifying usability in emergencies without leaving a permanent backdoor.

If the system only functions when every service retains admin rights, the permission model and operational dependencies have not been fully refactored.

## 15. Testing Privilege Refactoring Across Boundaries and Failure States

### 15.1. Positive/Negative Matrix

| Test | Condition | Expected Result |
| --- | --- | --- |
| Instructor for right class | `grade:read` and verified relationship | Reads only assigned class data |
| Instructor class A → class B | Valid role, wrong relationship | Deny, no class B data exposed |
| Tenant A admin → tenant B | Legacy admin flag still exists | Deny unless explicit cross-tenant grant exists |
| User lacking export permission | Calls `/grades/export` | No job/file created |
| Old role removed | Old token/session/cache remains | Behavior matches defined validity/revocation; no surprise allow |
| Unauthorized workload | Calls internal admin API | Deny even on the same network |
| Spoofed message | `role=global_admin` in queue payload | Worker does not treat it as authorization |
| Overbroad DB credential | Worker tries out-of-scope table/tenant | Denied by infrastructure or guarded query layer |
| PDP timeout | No trustworthy decision | Sensitive operation not executed |
| Missing policy rule | Undeclared new action | Deny by default |
| Stale cache hit | Response cached for another actor | Never returns out-of-scope data |
| Mixed versions | Old/new services co-process | Invariants remain satisfied |
| Legacy route | API v1 still exists | Cannot bypass mandatory policy |
| Audit | Role grant / data export task | Logs accurate actor/workload/outcome without leaking secrets |
| Rollback | Reverts to prior version | Does not restore invariant-violating flags/bypasses or broad rights |

**Deny tests must check real outcomes:** no DB mutations, no jobs queued, no files created, no emails sent or unauthorized tokens issued. An HTTP 403 response is insufficient if side effects ran before the authorization middleware.

### 15.2. Property-Based Testing for Tenant Isolation

A critical property:

> Given the same verified actor and privileges, varying untrusted request fields like `X-Role` or `X-Tenant-ID` must never expand the set of out-of-scope resources an actor can read.

Pseudocode:

```typescript
for (const fakeRole of ["admin", "superuser", "teacher", ""]) {
  for (const fakeTenant of generatedTenantIds) {
    const response = await gradesApi.read({
      verifiedActor: teacherInTenantA,
      studentId: studentFromTenantB,
      headers: {
        "x-global-role": fakeRole,
        "x-tenant-id": fakeTenant
      }
    });

    assert([403, 404].includes(response.status));
    assert(!responseContainsTenantBGrades(response));
  }
}
```

Choosing 403 vs. 404 depends on resource-existence concealment policy. In real systems, check caches, object exports, response metadata, and relevant log/trace channels as well—not just HTTP status.

### 15.3. Mutation Testing: Does the Test Suite Actually Catch Bugs?

In an isolated environment, intentionally inject policy/config faults:

- Remove the tenant filter from a query.
- Change `decision !== "ALLOW"` to `decision === "DENY"`.
- Remove middleware from a legacy endpoint.
- Turn PDP timeout into allow.
- Let a worker trust `role=global_admin` in a message.
- Add a wildcard permission to a service account.
- Drop actor/scope from a cache key.
- Issue object URLs without download authorization.

If the test suite fails to catch these changes, add tests. **Never run intentional mutations in production** and never let control-breaking artifacts enter release pipelines.

### 15.4. Fault Injection and Testing with Real Privileges

Unit tests check logic, which is necessary yet insufficient to verify IAM, networks, database roles, or policy caches. In a suitably production-like test environment:

1. Use a workload's real identity to call a prohibited API.
2. Disconnect the PDP or return invalid policy data.
3. Revoke a grant and observe impacts on tokens/caches/workers.
4. Redeliver stale, out-of-order, or wrong-tenant messages.
5. Deploy a new version of one service alongside an older version of another.
6. Roll back to an older build and inspect all remaining admin/legacy paths.

The goal is **verifying effective privileges and real side effects**, not merely mocking `DENY`.

## 16. Observing and Measuring Drift After Deployment

### 16.1. Signals to Capture

- `allow`/`deny`/`no_match`/`error` decisions by action, service, and policy version.
- Divergence between new and legacy policies during shadow mode, classified by impact.
- Usage frequency of global admin privileges, grant/revocation counts, and exception lifetimes.
- Cross-tenant denials, unauthorized legacy route hits, and undeclared actions.
- Effective IAM/DB/storage privileges differing from the target matrix.
- Policy engine errors, stale caches, wrong token audiences, workers executing expired jobs.
- Data export, role grant, impersonation events, and missing/delayed audits.

Avoid putting tokens, personal info, or very high-cardinality IDs into metric labels unnecessarily. Use opaque references and structured logs governed by approved retention and access policies.

### 16.2. Distinguishing Decisions from Actions

An illustrative audit event:

```json
{
  "event": "grades.export.authorization",
  "request_ref": "req_opaque_81",
  "job_ref": "job_opaque_13",
  "actor_ref": "teacher_opaque_4",
  "workload": "learning-export-api",
  "tenant_ref": "school_opaque_2",
  "action": "grade:export",
  "policy_version": "v3",
  "decision": "deny",
  "reason_code": "RESOURCE_SCOPE_MISMATCH",
  "outcome": "job_not_created"
}
```

This is synthetic data. `decision=deny` must pair with `outcome=job_not_created` in this flow; `job_created` indicates an execution bug requiring investigation. Worker completion must emit a separate outcome event distinguishing the job creator from the executing workload.

### 16.3. Drift of Global Privileges

Even after removing `isAdmin`, an operator might grant a wildcard role in IAM or add a "temporary" endpoint trusting `X-Support-Admin`. That is **global privilege returning through a new path**.

Maintain:

- Target permission matrix, owners, and review triggers on feature changes.
- Policy-as-code reviews and effective-privilege tests on config changes.
- Monitoring for wildcard roles, shared service accounts, and unbounded grants.
- Route inventories to catch endpoints missing PEPs.
- Break-glass procedures and exception retirement workflows.
- ADRs linking invariants, decisions, tests, and release results.

## 17. Rollout, Stop Conditions, and Safe Rollback

### 17.1. Controlled Scoped Canaries

New policies can roll out per service, tenant, or route with telemetry, yet **feature flags are not an authorization mechanism**. Users can call endpoints directly, or background jobs can run outside the UI.

Before increasing traffic:

- Negative tests pass for actors, actions, tenants, and side-effect paths.
- Services across old/new paths preserve invariants, even across mismatched policy versions.
- Signals exist to detect opened permissions or denied actions still executing.
- Faulty paths can be shut off without activating `legacyAllowAll`.
- An accountable person reviews results and authorizes next steps.

### 17.2. Rollout Stop Conditions

Prioritize halting/containing when observing:

- Tenant A users accessing tenant B data.
- New policy permitting an action without a valid authorization basis.
- Old tokens/admin claims accepted by new services outside contract.
- PDP failure allowing sensitive operations to proceed.
- Workers creating exports from messages lacking trustworthy grants.
- Denied actions still producing DB writes, jobs, or objects.
- Audits unable to verify actual actor/workload.
- Out-of-scope service/IAM permissions or bypass endpoints still public.

Functional metrics like 200 OK, low latency, or low error rates do not prove permissions are correct. Sometimes **fail-open even makes performance dashboards look healthier**.

### 17.3. Rollbacks Must Not Restore Old Vulnerabilities

An earlier build may contain `isAdmin` or PEP-bypass paths. Reverting to fix a functional bug and reopening invariant violations is an **unsafe rollback**.

Distinguish:

- **Disabling a new feature:** can be safe if auth and data-layer checks remain intact.
- **Code rollback:** acceptable only when the older build still satisfies mandatory invariants.
- **Policy rollback:** requires checking privilege expansion and active cache/token states.
- **Schema rollback:** must keep data/tenant/role state consistent without restoring bad grants.
- **Roll forward:** ship a fix or limit the feature rather than returning to a bypass path.

Rehearse scenarios where rollback is impossible due to one-way data migrations or permission changes.

## 18. Practical Scenario: Splitting Global Admin on a Learning Platform

### 18.1. Context

A multi-school course platform uses a `GLOBAL_ADMIN` role with these behaviors:

1. Can publish courses, edit student info, export grades, and view operational logs.
2. Permissions are embedded in JWTs and cached for the entire login session.
3. All services share one database account with read/write across multiple tenants.
4. Background exports read `tenant_id` and `role` from the message and create files.
5. Endpoint `/legacy/admin/export` bypasses the new policy service.
6. When the new policy times out, the team wants to allow based on the old `isAdmin` flag to avoid operational impact.
7. The team proposes keeping all `GLOBAL_ADMIN` behavior intact while renaming it `PLATFORM_MANAGER`.

### 18.2. Tasks

1. Explain why renaming the role fails least privilege.
2. Write at least four security invariants to preserve or tighten.
3. Build a role/action/resource/scope matrix for school admins, instructors, support, and operators.
4. Identify trust boundaries where permission data can be spoofed or stale.
5. Propose migration phases, including shadow policy and discrepancy classification.
6. Select negative and fault-injection tests required before canary.
7. State conditions to delete legacy `GLOBAL_ADMIN` without breaking legitimate administrative tasks.
8. Design handling for policy service unavailability and code rollback.

### 18.3. Reference Approach

**Separating duties:** `course:publish` only within assigned tenants/courses; `grade:export` requires grants matching exact data and scope; `audit:read` granted separately without log-modification rights; support accesses only per approved ticket/tenant/TTL; operators hold infrastructure rights without automatic access to personal records.

**Invariants:** no unauthorized cross-tenant access; no grade exports without valid grants; workloads cannot abuse broad DB privileges to execute forged messages; policy failures never default to allow; all privileged grants are audited. These invariants are testable across API, worker, cache, and storage.

**Boundaries:** JWT/session from identity provider; Gateway → Course/Grades Service; API → Policy; API → Queue → Worker; Service → DB/Storage; support tool → audit; each boundary needs a clear verification source.

**Migration:** inventory, build new policy and PEPs, run categorized shadow evaluation, test divergences, canary by tenant/route, migrate workers and legacy paths, revoke old grants, and verify effective privileges. Do not force the new policy to match every legacy allow; overly broad allows must be fixed via authoritative business decisions.

**No fail-open:** on PDP timeout, do not execute exports/role grants. Return a temporary error or place jobs in a protected pending state; never use `isAdmin` as an unbounded fallback.

**Rollback:** never resurrect bypass endpoints or global admin flags. If old code is unsafe, roll forward or disable the privileged feature until fixed.

### 18.4. Refactor Verification Table

| Invariant | Paths to Test | Evidence |
| --- | --- | --- |
| Tenant isolation | API, worker, DB, cache, export URLs | Actor A receives no B data |
| Least privilege | Workload IAM, DB grants, storage, secrets | Real identity fails prohibited actions |
| Deny by default | New routes, undeclared actions, PDP timeout | No sensitive side effects occur |
| Revocation | Old tokens, policy cache, pending jobs | Effective rights match defined bounds/TTL |
| Accountability | Exports, support, role changes | Actor/workload/scope/outcome audited |
| Transition safety | Services v1/v2, legacy routes, rollback | Co-existing paths create no bypass |

## 19. Global Privilege Refactoring Checklist

- [ ] Identified all existing global roles, flags, credentials, and shared policies.
- [ ] Inventoried affected routes, services, workers, caches, databases, storage, secrets, and operational paths.
- [ ] Documented trust boundaries, threat scenarios, and testable security invariants.
- [ ] Distinguished legitimate global admin, tenant admin, customer support, and infrastructure ops privileges.
- [ ] Every target permission binds actor, action, resource, tenant/scope, conditions, and TTL where needed.
- [ ] User/tenant/role fields from headers, unverified tokens, or queue messages never self-grant privileges.
- [ ] PDP and PEPs clearly defined; every path to sensitive operations enforces appropriately.
- [ ] No `NO_MATCH`, timeout, stale decision, or parse error leads to unintended `ALLOW`.
- [ ] Service roles, IAM, DB grants, secret ACLs, networks, and object storage scoped to duties.
- [ ] Legacy data lacking tenant/owner does not automatically open access.
- [ ] Grant and policy migration plan has owners, mappings, and approved exceptions.
- [ ] Shadow evaluation categorizes divergences, triggers no side effects, and avoids excess sensitive logging.
- [ ] Positive/negative tests cover actors, actions, resources, tenants, routes, and workers.
- [ ] Fault injection covers PDP, tokens, caches, queues, and infra errors; checks real outcomes, not just HTTP status.
- [ ] Tested mixed versions, stale caches/tokens, queued backlogs, and privilege revocation.
- [ ] Defined canary/rollout criteria, alerts, stop paths, and safe rollback or roll-forward plans.
- [ ] Closed legacy endpoints and revoked `isAdmin`/`GLOBAL_ADMIN`/legacy credentials when no longer valid.
- [ ] Emergency admin rights have clear identity, TTL, approval, audit, and revocation plans.
- [ ] Architecture decision records, residual risks, test results, and owners updated.
- [ ] Re-verified effective privileges of workloads/actors in target-equivalent environments post-deployment.

## 20. Conclusion

**Refactoring global privileges** is not merely renaming `isAdmin` into a new role hierarchy. It is the process of moving privileges from **broad, implicit, and hard-to-trace** to **right subject, right action, right resource, right scope, and right time**. In legacy systems, you must inspect user roles, service accounts, caches, queues, databases, storage, and operational paths together; fixing only the primary UI/API leaves global privileges intact at other boundaries.

A sustainable approach in *Secure Design Principles* starts from security invariants and trust boundaries, inventories effective privileges, builds testable policies and enforcement points, transitions incrementally while measuring meaningful divergences, and revokes old paths only after legitimate tasks migrate—remediating improper allows rather than copying them. When **negative tests, fault injection, canaries, audits, and rollbacks** all prove privileges do not expand unexpectedly, the refactor genuinely shrinks attack surface while keeping the system safely evolvable.
