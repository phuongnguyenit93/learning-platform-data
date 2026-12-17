# Permission Caching and the Risk of Stale Decisions

## 1. When Yesterday's “Allowed” Decision Is No Longer True Today

Instructor An has permission to view and export grade sheets for class `A-C101`. To reduce calls to the authorization service, the API caches `ALLOW` results for 30 minutes. At 09:00, An is permitted to export grades; at 09:05, academic operations revokes An's assignment; at 09:06, An resends the request using a still-valid session. The API reads `ALLOW` from the cache and continues exporting data even though **current permission no longer exists**.

A system does not necessarily err by *storing* an authorization decision; the flaw lies in **treating a past decision as proof of current permission without a freshness and revocation policy**.

```text
09:00   PDP confirms An may export class A-C101    -> cache ALLOW (30 min TTL)
09:05   An–A-C101 assignment is revoked            -> permission source changed
09:06   An calls grade export API                  -> cache still holds ALLOW
09:06   API generates report with sensitive data   -> violates active policy
09:30   Cache entry finally hits TTL               -> risk window too long
```

This is a **stale decision**: a cached result that may once have been valid, yet no longer reflects current policy, identity, relationship, or resource state at the time of use.

This lesson belongs to the **Complete mediation** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The topic connects the principles of **checking authorization on every protected access**, **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling** with identifying **trust boundaries**, reducing attack surfaces, and reviewing architectural decisions prior to deployment.

### Learning Objectives

After completing this lesson, you will be able to:

1. Explain the relationship between **complete mediation** and `ALLOW`/`DENY` decision caching.
2. Distinguish authorization decision caches, data caches, claim-bearing tokens, and attribute caches used for authorization.
3. Identify stale decisions caused by TTLs, permission revocations, policy changes, tenant transfers, resource state changes, and sync errors.
4. Select risk-appropriate caching strategies: no caching, bounded revocation lag, invalidation, version/epoch, or re-checking at the source.
5. Design safe execution paths when the policy service fails, jobs run asynchronously, or download URLs remain valid.
6. Write a test matrix covering allow/deny, timing, concurrency, and permission changes before deployment.

## 2. What Does Complete Mediation Mean When Caching Exists?

**Complete mediation** requires every access to a protected object to be governed by an appropriate authorization decision. The goal is not forcing every request to make a network call to the same policy service; the goal is ensuring **no access path bypasses the authorization mechanism**.

A decision must consider at least:

```text
subject + action + resource + context + effective time
                  ↓
        ALLOW | DENY | UNAVAILABLE
```

- **Subject:** authenticated identity, together with trusted relationships and attributes.
- **Action:** view grades, download report, edit grades, grant permissions, etc.
- **Resource:** specific class, record, job, file, or tenant.
- **Context:** publication status, assignment, environment, business conditions, and session info.
- **Effective time:** the moment these conditions apply, including expirations, revocations, and policy updates.

### Does Caching Violate Complete Mediation?

**Not automatically.** A cache can form part of the decision mechanism if the stored result **remains valid under the system's timing and permission-change policies**. However, “was checked once before” is not enough to assert “this access is permitted too.”

For example, a system might accept a maximum revocation lag of 10 seconds for reading a low-sensitivity internal summary page; a short-lived `ALLOW` cache may then be an approved trade-off. Conversely, granting admin privileges or bulk-exporting personal data may require a fresh check at the source without using an `ALLOW` cache.

**Key point:** when reusing a decision, the PEP (policy enforcement point) must prove that the decision still falls within the **approved scope, lifetime, and consistency model**. If it cannot prove that, do not use the stale result to open a sensitive operation.

### Related Concepts

| Component | Function | Mistakes to avoid |
| --- | --- | --- |
| **PDP – Policy Decision Point** | Evaluates policies to return `ALLOW`, `DENY`, or an undecidable state | Treating every past answer as a permanent decision |
| **PEP – Policy Enforcement Point** | Blocks/allows at the actual access point | Checking only in the UI while skipping download APIs or workers |
| **Decision cache** | Stores `ALLOW`/`DENY` outcomes for a context | Overly broad cache keys, excessive TTLs, no revocation handling |
| **Attribute cache** | Stores roles, assignments, resource states, etc. | Stale attributes causing the PDP to make a fresh yet wrong decision |
| **Data cache** | Stores grade sheet or report contents | Returning sensitive cached data before checking current permissions |
| **Token/claim** | Carries authenticated info under its own mechanism | Treating an unexpired token as proof that permissions never changed |

A system might evaluate permissions “completely” at the API yet still serve data from a public CDN or an active signed URL without fresh controls. Complete mediation must therefore consider **all paths to data**, not only PDP calls.

## 3. Why Do Cached Decisions Become Stale?

### 3.1. User Permission Revocation or Change

An instructor moves classes, an employee leaves, an account is locked, a group is deleted, or grade-export permission is revoked. The `ALLOW` cache still holds the old relationship.

### 3.2. Authorization Policy Changes

A new policy requires grade exporters to have additional approval. A cached decision created under the previous policy version does not automatically enforce the new requirement. Policy version is a critical component when evaluating cache freshness.

### 3.3. Resource Attribute and State Changes

A class moves to another tenant, a report is marked sensitive, grades revert from published to draft, or a job is canceled. Decisions based on old state may no longer apply.

### 3.4. Session, Token, or Time-Condition Expiration

An `ALLOW` result must not continue to be used after the expiration tied to the identity or permission. Cache TTL must never extend the underlying lifetime of a credential or assignment.

### 3.5. Cache Desynchronization Across Nodes

API node A receives a revocation event; node B loses connectivity and keeps its stale entry. Pub/sub drops events, queues lag, failover regions have not received updates yet, or CDN edge caches keep serving stale content.

### 3.6. Cache Keys Missing Information

An's `ALLOW` result for `courseId=A-C101` gets reused for `A-C102` because the cache keys only on `userId`; or tenant A's result applies in tenant B due to colliding resource IDs. This is not merely “time-based staleness,” but **wrong scope of a cached decision**.

### 3.7. Request Accepted Now, Executed Later

The API checked permissions when creating a job. The worker actually reads grade sheets 20 minutes later, after permissions changed. “The job is in the queue” is not a permanent license to read data.

## 4. Risk Modeling and Trust Boundaries

Suppose:

```mermaid
flowchart LR
    U["User / client"] --> API["API: PEP"]
    API --> C[("Authorization decision cache")]
    API --> PDP["PDP / policy source"]
    PDP --> ENT[("Assignments, roles, policies")]
    API --> Q[("Job queue")]
    Q --> W["Export worker: PEP"]
    W --> PDP
    W --> DB[("Multi-tenant DB")]
    W --> OBJ[("Private report store")]
    U --> DL["Report download API: PEP"]
    DL --> PDP
    DL --> OBJ
    ENT -.->|"Change / revocation events"| C
```

**Boundary 1 – Client → API:** clients can send `courseId`, `jobId`, session data, and other parameters, but must never have self-asserted roles or tenants trusted.

**Boundary 2 – API/worker → PDP/cache:** cached decisions are trustworthy only if provenance is verified, keyed on full context, and still within freshness limits.

**Boundary 3 – API → queue → worker:** there is time lag; permission states can change between job creation and execution. Workers must enforce policy at the appropriate point in time.

**Boundary 4 – Download API → file store:** if files can be read directly via URL, access may exist outside API enforcement checks.

**Boundary 5 – Tenant A ↔ tenant B:** shared caches or powerful service accounts must not break data isolation.

### Risk → Control → Verification Table

| Risk ID | Scenario | Design control | Evidence |
| --- | --- | --- | --- |
| **R1** | Revoked user still uses old `ALLOW` | Do not cache sensitive permissions or bound revocation lag per policy | Tests revoking before and after request |
| **R2** | `ALLOW` for class A used for class B | Cache key includes actor, action, resource, tenant, and required conditions | Tests swapping `courseId`, same-tenant and cross-tenant |
| **R3** | New rules fail to invalidate old cache | Version/epoch or invalidation with appropriate guarantees | Tests changing policy while cache is warm |
| **R4** | Node misses revocation event | TTL bounds blast radius; sync-loss detection; fallback policy | Tests dropped events/inter-node partitions |
| **R5** | Worker runs job after permission loss | Check at execution time per policy | Tests job held in queue then revoked |
| **R6** | Signed URL still downloads post-revocation | Short lifetime, auth-checking proxy, or dedicated revocation design | Tests old URL from revoked client |
| **R7** | PDP timeout → system uses expired `ALLOW` | Never use stale ALLOW as default fallback | Timeout fault injection; no data generated/downloaded |
| **R8** | Data cache returns grades without checks | PEP checks permissions before returning cached objects | Tests returning cached data to unauthorized user |

## 5. Freshness Requirements Must Be Explicitly Defined

No single TTL fits every system. Before designing a cache, classify operations and write a **revocation contract**.

| Operation type | Asset/impact | Reference policy |
| --- | --- | --- |
| Reading genuinely public docs | Data needing no user permissions | Content may be cached per public rules; never put private docs into public cache |
| Reading low-sensitivity internal data | Limited impact, lag tolerable | Short TTL may be considered when business accepts stale window |
| Viewing personal grades | Personal data | Define required revocation level; avoid caching `ALLOW` unless needed freshness can be proven |
| Bulk exporting grade sheets | Sensitive data across many people | Typically requires fresh decision at creation, execution, and download |
| Editing grades, granting privileges, moving tenants | High-impact changes, high risk | Prefer authoritative permission check at execution point rather than old `ALLOW` |
| High-privilege emergency tasks | Broad capability, short window | Current check, session/permission limits, and usage logging |

These are **risk-oriented** examples, not standard SLA numbers. Real systems must answer: **after revocation, for at most how long can a new request still be accepted by design?** If the answer is “it must stop immediately,” an `ALLOW` cache independent of the permission source cannot satisfy that requirement.

### A Quick Calculation to Clarify the Risk

Suppose an `ALLOW` cache entry has a 120-second TTL, populated at `t0`. Permission is revoked at `t0 + 1 second`. Without reliable invalidation, the cache can continue to be used for nearly **119 seconds** after revocation. That figure is the **theoretical stale window of one cache entry**, excluding slow jobs, signed URLs, or other caches.

TTL only bounds the age of **one** record; it does not automatically guarantee end-to-end revocation time. With `stale-while-revalidate` or `stale-if-error` modes, the window can stretch beyond TTL if configured that way.

## 6. Cache Key Design: Which Decisions May Be Reused?

A decision cache must be keyed on the exact context evaluated:

```text
DecisionKey = (
  authenticated_principal_id,
  credential_or_session_scope, if it affects the decision,
  tenant_id,
  action,
  resource_type,
  resource_id,
  policy_revision,
  relevant_attribute_or_relation_revision,
  other_context_that_changes_authorization
)
```

The list above is a **model**, not a mandate to concatenate every field into a single string. If no reliable revision exists for a mutable condition, appropriate TTLs, invalidation, and cache-bypass policies must be evaluated.

### Anti-Example of an Overly Broad Cache Key

```ts
// ANTI-EXAMPLE: do not use for resource-level authorization.
const key = `permission:${actor.id}`;
const allowed = await cache.get(key);
if (allowed === "true") return exportGrades(courseId);
```

An `ALLOW` result for one class can be used for another class; a read permission can also be reused for an export action.

### Example of a Better-Scoped Key

```ts
// Pseudocode illustrating part of a key for a class-level policy.
type Scope = {
  actorId: string;
  tenantId: string;
  action: "grades.view" | "grades.export";
  resourceType: "course";
  resourceId: string;
  policyRevision: string;
};

function decisionCacheKey(s: Scope): string {
  return JSON.stringify([
    "authz-decision-v1",
    s.actorId,
    s.tenantId,
    s.action,
    s.resourceType,
    s.resourceId,
    s.policyRevision
  ]);
}
```

**Warning:** adding `policyRevision` does not automatically guarantee freshness. If the revision changes only when policies are edited, **not when assignments are revoked**, results remain stale. Every attribute affecting permissions must be factored into the validity strategy.

Never treat `tenantId` or `role` taken from client-supplied queries/headers as the source of truth. Values must originate from authoritative identity, resource, and policy data.

## 7. Ways to Control Stale Decisions

### 7.1. Do Not Cache `ALLOW` for Sensitive Actions

This is the easiest option to reason about under strict revocation requirements: check current decisions before each sensitive operation. If the authorization source is unavailable, do not perform the action. PDP availability must be engineered to minimize disruption.

**Limitation:** calling the PDP every time still does not guarantee atomicity with data mutations. If permissions can be revoked between check and write, **race conditions/TOCTOU** must still be addressed.

### 7.2. Short TTL with Accepted Staleness

When data is sufficiently low sensitivity and the business tolerates delayed revocation over a defined window, `ALLOW` may be cached with a short maximum age. Explicitly document the **residual risk window** and never extend TTL on PDP failures.

TTL must not exceed the shortest lifetime of the underlying credential, assignment, or backing decision info.

### 7.3. Proactive Invalidation on Permission Changes

When roles, assignments, class status, or policies change, the system emits signals clearing relevant cache entries. This shrinks typical staleness, but ask:

- Are events emitted within a reliable transaction or can they be dropped?
- Does every node/cache/region receive the event?
- When a node goes offline and returns, does it detect missed updates?
- Is there a replay or revision-comparison mechanism?
- If invalidation fails, how are sensitive actions handled?

**Best-effort event invalidation is insufficient to guarantee instant revocation.** A bounded TTL can narrow the damage if events are lost, yet a stale window still exists.

### 7.4. Authoritative Revision/Epoch

An organization can assign `policyRevision` or `authorizationEpoch` and check it before using cached decisions. For instance, permission changes increment the instructor–class relationship version; stale decisions are rejected on version mismatch.

However, this works reliably only if **every permission-affecting change updates the revision**, reading the revision meets contract freshness, and a policy exists when it cannot be read. If the revision itself is cached too long, the staleness problem is simply **shifted to another cache**.

### 7.5. Bound Tokens and Require Re-Verification

Self-contained claim tokens reduce permission lookups, yet an unexpired token may continue representing revoked permissions. Short-lived tokens, controlled refresh, introspection, or appropriate revocation policies can be used.

**Do not equate:** a token valid in signature and expiry only proves the attributes encoded in the token under its contract; it does not necessarily prove assignments or resource permissions remain up to date in real time.

### 7.6. Hybrid Approaches

Some systems use short-lived caches for low-sensitivity reads while requiring fresh decisions for actions like editing grades, generating bulk reports, granting permissions, or downloading sensitive data. Every action class must have tests and an owner for its freshness policy.

## 8. Is Caching `DENY` Safer Than Caching `ALLOW`?

Caching `DENY` generally does not cause **over-privilege** like stale `ALLOW`, yet it is not trouble-free:

- After a user is granted permission, a cached `DENY` can cause **false denials**, hurting availability.
- A `DENY` produced due to missing attributes or infrastructure errors **should not** be stored as a long-term policy denial.
- Wrong cache keys can apply `DENY` to other subjects/resources.
- Caching `DENY` too long can delay urgent newly granted access.

Therefore, keep three distinct states clear:

```text
ALLOW       -> evidence shows permitted under policy
DENY        -> policy determines not permitted
UNAVAILABLE -> no trusted decision available
```

Never cache `UNAVAILABLE` as `ALLOW`. If transient errors are cached to relieve pressure on the PDP, that is an **operational circuit breaker/backoff**, never to be used to grant unintended access.

## 9. Fail-Secure When the PDP or Invalidation System Fails

Common anti-example:

```ts
// ANTI-EXAMPLE: bypasses revocation policy when dependency fails.
async function unsafeAuthorize(ctx: Context) {
  try {
    return await policyService.evaluate(ctx);
  } catch {
    return await cache.getLastAllow(ctx.actorId); // ignores age/scope
  }
}
```

This path causes two bugs: retrieving a stale `ALLOW` and keying too broadly on actor. It turns an authorization service outage into uncontrolled access.

### Error-Handling Matrix

| State | High-risk action | Low-sensitivity read with approved cache |
| --- | --- | --- |
| PDP healthy, returns `ALLOW` | Execute within exact scope | May use/write cache per policy |
| PDP returns `DENY` | Deny | Deny or short-lived `DENY` cache |
| PDP timeout, no cache | Do not execute | Do not execute without permit evidence |
| PDP timeout, cached `ALLOW` still within valid age | **Do not use** if policy requires fresh decision | Use only when revocation lag is accepted and cache conditions still hold |
| PDP timeout, `ALLOW` expired | Do not execute | Do not use stale `ALLOW`; report outage |
| Invalidation channel lost | Rely on fresh decision per sensitivity policy | Evaluate whether cache still qualifies; if unprovable, do not use |
| Unable to verify tenant/resource | Do not execute | Do not infer default tenant or reuse another resource's decision |

Not every authorization query must return HTTP `503` on PDP failure: the API contract may define another error code or degraded mode. The invariant is **never performing a sensitive operation without permit evidence**.

## 10. TypeScript Example: Scoped Cache with Explicit Risk Policy

The following example is **TypeScript pseudocode** for an internal data-reading service allowed a short revocation lag; sensitive grade exports always call a fresh PDP. Functions like `currentTrustedContext`, `policyClient.evaluate`, `cache.get`, and `cache.set` must be implemented and verified separately.

```ts
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";
type Action = "course.readSummary" | "grades.export";

type TrustedContext = {
  actorId: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  // Revision must come from an authoritative source with a clear freshness contract.
  policyRevision: string;
  credentialExpiresAtMs: number;
};

type CachedDecision = {
  decision: "ALLOW" | "DENY";
  expiresAtMs: number;
  policyRevision: string;
};

const CACHE_ALLOW_MAX_AGE_MS = 10_000; // Example, not a standard baseline.
const CACHE_DENY_MAX_AGE_MS = 3_000;

function keyOf(ctx: TrustedContext): string {
  return JSON.stringify([
    ctx.actorId,
    ctx.tenantId,
    ctx.action,
    "course",
    ctx.resourceId,
    ctx.policyRevision
  ]);
}

function mayCacheAllow(action: Action): boolean {
  return action === "course.readSummary";
}

async function decide(ctx: TrustedContext, nowMs: number): Promise<Decision> {
  // System must ensure ctx comes from trusted identity/resources,
  // policyRevision is sufficiently fresh, and session is unexpired.
  if (nowMs >= ctx.credentialExpiresAtMs) return "DENY";

  const key = keyOf(ctx);

  if (mayCacheAllow(ctx.action)) {
    try {
      const cached: CachedDecision | null = await cache.get(key);
      if (
        cached !== null &&
        cached.policyRevision === ctx.policyRevision &&
        nowMs < cached.expiresAtMs &&
        nowMs < ctx.credentialExpiresAtMs &&
        (cached.decision === "ALLOW" || cached.decision === "DENY")
      ) {
        return cached.decision;
      }
    } catch {
      // Cache failure: do not turn into ALLOW; try fresh PDP.
    }
  }

  let decision: Decision;
  try {
    decision = await policyClient.evaluate({
      actorId: ctx.actorId,
      tenantId: ctx.tenantId,
      action: ctx.action,
      resourceId: ctx.resourceId
    });
  } catch {
    return "UNAVAILABLE";
  }

  if (decision !== "ALLOW" && decision !== "DENY") {
    return "UNAVAILABLE";
  }

  if (mayCacheAllow(ctx.action)) {
    const maxAge =
      decision === "ALLOW" ? CACHE_ALLOW_MAX_AGE_MS : CACHE_DENY_MAX_AGE_MS;
    const expiresAtMs = Math.min(
      nowMs + maxAge,
      ctx.credentialExpiresAtMs
    );
    if (expiresAtMs > nowMs) {
      try {
        await cache.set(key, {
          decision,
          expiresAtMs,
          policyRevision: ctx.policyRevision
        }, expiresAtMs - nowMs);
      } catch {
        // Cache loss affects only performance, never opens access.
      }
    }
  }
  return decision;
}
```

**Intentional limitations of the example:**

- `grades.export` does not use the `ALLOW` cache; actual execution paths proceed only if `decide` returns exact `ALLOW`.
- `course.readSummary` **may still honor old permissions for nearly 10 seconds** post-revocation if change signals arrive late, even when the cache has no errors; suitable only if that risk is accepted.
- `policyRevision` does not protect against assignment or resource-state changes unless those changes update the corresponding revision source.
- `ctx` must be verified from an authoritative source; if credentials expire, never use old decisions.
- Reading malformed cache values must never become `ALLOW`. Caches and clocks need appropriate trust mechanisms; multi-node systems require careful design around clock skew and real lifetimes.
- Read/decision and side effects are not atomic. Sensitive mutations require additional **TOCTOU** controls at the data/business layer.

The example clarifies **what is allowed to be cached**, not a recipe to copy into production while ignoring threat models, context checks, and revocation policies.

## 11. Race Conditions and TOCTOU: Checked Properly, Used Too Late

**Time-of-check to time-of-use (TOCTOU)** arises when permission conditions are checked at `t1`, but the sensitive action happens at `t2` after conditions changed.

```mermaid
sequenceDiagram
    participant U as Instructor
    participant A as API
    participant P as PDP
    participant R as Permission Source
    participant D as Grade DB
    U->>A: Request grade edit
    A->>P: Check edit permission on class X
    P-->>A: ALLOW at t1
    R->>R: Revoke permission at t1 + 1
    A->>D: Write change at t2
    Note over A,D: Without coordination, permissions may have changed
```

Reducing TTL to 0 or always querying the PDP can **shrink the stale window but does not solve TOCTOU by itself**. If requirements demand valid permissions at commit time, appropriate mechanisms must be designed, for example:

- Verify conditions and apply mutations within the **same transaction boundary** when the permission/data store permits.
- Use permission/resource versions with conditional writes (optimistic concurrency), rejecting if revisions changed.
- Use designed synchronization mechanisms ensuring clear ordering between revocation and completion of started operations.
- Explicitly document the definition: may an operation accepted prior to revocation finish afterward?

No universal atomic solution exists when the PDP resides in a separate service from the business database. That is a consistency decision to document in architecture and test accordingly.

## 12. Permissions for Asynchronous Jobs and Download URLs

### 12.1. Creating a Job, Running a Job, and Downloading Results Are Three Distinct Actions

In grade exporting:

1. **Create job:** is the instructor allowed to request a report at submission time?
2. **Worker execution:** was permission revoked before the worker reads data? Which policy applies?
3. **Download result:** is the caller allowed to download the report and current underlying data?

One cannot assume that checking step 1 grants permanent authorization for steps 2 and 3. Each step is a boundary requiring explicit **permissions, evaluation timing, and invalidation conditions**.

### 12.2. Job Payloads Are Not Permission Sources

```json
{
  "jobId": "job-92",
  "requestedBy": "teacher-a",
  "tenantId": "tenant-a",
  "courseId": "A-C101",
  "createdAt": "2026-12-03T02:00:00Z"
}
```

The payload above describes only context. If arriving from a queue or insufficiently verified source, it can be wrong, duplicated, or stale. Workers must fetch jobs from controlled sources, verify execution identity, check data scope, and enforce the authorization mechanism chosen for that moment.

If business logic allows workers to finish jobs approved before revocation, document that explicitly as **scoped/time-bound execution delegation**, never implicitly letting all old jobs run. If immediate revocation is required, the worker must re-verify via a mechanism capable of meeting that requirement.

### 12.3. Signed URLs Are Time-Bounded Capabilities

A **pre-signed URL** can let anyone holding the valid URL download the exact object during its validity window without returning to the API to check user permissions. Revoking access in the policy service does not automatically invalidate that URL.

Design must specify:

- Maximum URL lifetime and exact granted object.
- Whether downloads must be proxied through an auth-checking API per request.
- Whether emergency object/key/URL revocation mechanisms exist.
- How to prevent CDN/proxy caches from continuing to serve sensitive copies.
- Residual risk when a legitimate user already downloaded and saved a copy.

**An unguessable or signed URL does not solve complete mediation for current-permission requirements.** It fits only when the permission model allows issuing temporary capabilities within defined bounds.

## 13. Designing Multi-Node Invalidation at Scale

An API with multiple instances and shared/local caches needs more consistent permission-change handling than a single-process model.

### Options and Trade-Offs

| Option | Benefit | Limitation |
| --- | --- | --- |
| Short TTL | Easy to implement, caps entry age | Revocation can still lag up to full TTL |
| Event-driven invalidation | Shrinks stale time when events arrive cleanly | Events can be delayed, dropped, or arrive out of order |
| Version/epoch check before each use | Rejects stale entries upon detecting revision changes | Reading epochs also needs freshness, possibly adding latency/dependencies |
| Direct PDP check | Fits actions needing fresh decisions | Increases load/latency and requires high availability |
| TTL + events + version check | Defense in depth, narrows normal error window | Operational complexity; must prove layers are truly independent |
| Do not cache `ALLOW` for sensitive actions | Simplifies reasoning about fresh permissions | Does not exempt TOCTOU or alternate access paths |

### An Invalidation Flow Requiring Verification

```mermaid
sequenceDiagram
    participant Admin as Administrator
    participant Source as Assignment Source
    participant E as Event Stream
    participant CA as Cache Node A
    participant CB as Cache Node B
    Admin->>Source: Revoke An's assignment
    Source-->>Admin: Confirm commit
    Source->>E: Change event with revision
    E->>CA: Invalidate
    E--xCB: Node B misses event
    Note over CB: Cache B may retain old ALLOW
    Note over Source,CB: TTL/revision check/fail-secure governs risk bound
```

Never assume that “publishing an event” means every node dropped its entry. Under tight revocation requirements, define **when a revocation command is considered effective**, what happens to nodes failing to acknowledge updates, and whether they may keep serving requests.

### Note on Event Ordering

If event `grant revision=5` arrives after `revoke revision=6`, nodes must not blindly overwrite newer state with older state. Monotonic version numbers and ordering rules help reduce bugs; still ensure versions are generated and stored by an authoritative source.

## 14. Case Study: Revoking Grade Export Permission While Cache Remains Warm

### Context and Requirements

A learning platform has 3 API nodes, an authorization service, a Redis cache, a queue, and export workers. Instructor An can export grades for class X in tenant A. The team wants to reduce PDP load by caching `ALLOW` for 15 minutes.

The system requires that **a newly revoked user must not start new exports** and **must not download reports post-revocation**. This is stricter than “at most 15 minutes lag.”

### Initial Design Fails Requirements

```text
R-01: API nodes hold old ALLOW and create new jobs.
R-02: Worker checks only jobId, executing despite lost assignment.
R-03: Download API trusts anyone holding jobId to read.
R-04: Signed URL lives 1 hour after user loses permission.
R-05: Node B misses invalidation event, still uses Redis/local cache.
R-06: Cache key uses only userId, mixing decisions across classes.
```

### Proposed Architectural Decisions

1. **Do not cache `ALLOW` for `grades.export` and `grades.download`** on the authorization decision path. Each new request must check current actor, action, resource, tenant, and assignment status.
2. **Define semantics when revocation overlaps processing:** may require verification at worker run time and permission at download time; for atomic commit needs, design corresponding synchronization.
3. **Jobs are not proof of permission:** store request origin and scope, constrain worker identity; re-verify before processing per policy.
4. **Do not issue long-lived signed URLs that bypass revocation:** use API downloads with a PEP or capability issuance meeting the agreed revocation contract.
5. **Provide PDP redundancy and load shedding:** if the PDP fails, return temporary outage rather than old `ALLOW`.
6. **Cache only where appropriate for low-sensitivity features:** short TTLs, hit monitoring, event invalidation, versions, and alert thresholds; accept separately approved stale windows.

### Acceptance Criteria

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| C-01 | An holds permission, requests export X | Valid `ALLOW` decision, job created strictly for X/tenant A |
| C-02 | Revoked, then An requests export X | No new job created |
| C-03 | An requests export for unassigned class Y | No job created, no data leaked |
| C-04 | An's job is queued, permission revoked | Worker handles per re-verification policy; never exceeds scope |
| C-05 | Report already exists, An revoked then downloads | Download API returns no data per current requirements |
| C-06 | Node B misses revocation event | Does not use local `ALLOW` to export/download sensitive data |
| C-07 | PDP times out while Redis holds old `ALLOW` | Does not perform export/download operations |
| C-08 | Tenant B user sends tenant A's `jobId` | Does not download tenant A's file |

### Trade-Offs and Residual Risks

Skipping `ALLOW` caching for sensitive functions increases authorization evaluations and PDP dependency. Set availability targets, monitoring, and recovery plans for the PDP. Data already downloaded by an authorized user prior to revocation cannot automatically be “revoked off their device” via policy changes alone; data policies and complementary controls are needed.

## 15. Testing Stale Decisions: Timing and Failure Matrix

Testing permission state requires stepping through **sequences of changes**, not merely firing single isolated requests.

| Test case | Scenario | What to observe |
| --- | --- | --- |
| T-01 | `ALLOW` cached, then permission revoked | Subsequent requests comply with committed staleness bound |
| T-02 | New permission granted while cache holds `DENY` | Does not falsely deny beyond policy |
| T-03 | `policyRevision` changes | Old results are not reused across wrong versions |
| T-04 | Assignment revoked while policy stays unchanged | Cache also handles relationship/attribute changes |
| T-05 | Resource moves tenant | Decisions from before tenant move are not reused |
| T-06 | Session/token expires before cache TTL | Cached ALLOW no longer grants access |
| T-07 | Node A gets invalidation, node B drops event | Outcome meets TTL/version/fail-secure strategy |
| T-08 | Events arrive out of order | Old permission decisions are not resurrected |
| T-09 | PDP times out, ALLOW cache expired | Stale ALLOW is not used as fallback |
| T-10 | Cache errors or returns malformed data | Never auto-allows; calls PDP or denies safely |
| T-11 | Job queued then permission revoked | Re-verification/handling matches contract |
| T-12 | Signed URL still unexpired after revocation | Measure exact agreed access window; never claim instant revocation without mechanism |
| T-13 | Valid request swaps `resourceId` or `action` | Cache does not reuse decisions across scopes |
| T-14 | Concurrent grant/revoke changes | Outcome follows authoritative order without mixing revisions |

### Test Outcomes, Not Just HTTP Codes

When an operation is denied, check:

- No unauthorized new report/job was created.
- No grade records were modified.
- No cross-tenant data was read or returned.
- No new file or download capability was issued.
- No subsequent worker or async event side effects occur.

An endpoint returning `403` after already creating a job still fails security testing. Isolated test data, controlled environments, and side-effect observability are required.

## 16. Testing Example with a Simulated Clock

The code below is **Vitest/Jest-style pseudocode**, not directly runnable tests because `createFixture`, `policyStub`, `clock`, `invokeExport`, and `jobRepo` are helpers requiring implementation.

```ts
describe("Complete mediation and stale decisions", () => {
  it("does not use stale ALLOW to export grades after revocation", async () => {
    const fx = await createFixture();
    const actor = fx.teacherA;
    const course = fx.courseA;
    const before = await fx.jobRepo.count();

    await fx.policyStub.allow(actor, "grades.export", course);
    await fx.invokeExport(actor, course); // first time valid
    const afterAllowed = await fx.jobRepo.count();
    expect(afterAllowed).toBe(before + 1);

    await fx.policyStub.revoke(actor, "grades.export", course);
    // Simulate a node still holding stale ALLOW; sensitive actions must ignore it.
    await fx.cache.seedAllow(actor, "grades.export", course, 60_000);

    const result = await fx.invokeExport(actor, course);
    expect([403, 404]).toContain(result.status); // Pick exact code matching real API.
    expect(await fx.jobRepo.count()).toBe(afterAllowed);
  });

  it("does not extend ALLOW past TTL on PDP failure", async () => {
    const fx = await createFixture();
    await fx.cache.seedAllow(
      fx.teacherA, "course.readSummary", fx.courseA, 10_000
    );
    fx.clock.advanceBy(10_001);
    await fx.policyStub.timeout();

    const decision = await fx.evaluateSummaryPermission(
      fx.teacherA, fx.courseA
    );
    expect(decision).toBe("UNAVAILABLE");
  });
});
```

In real test code, use consistent response code policies and configure the policy stub, cache, and clock in exact sequence. If `seedAllow` sets only a relative TTL, the simulated clock and cache must share the same time contract. A test on a single policy function does not replace integration tests spanning API–worker–DB–storage.

## 17. Common Mistakes

**“Complete mediation means having any cache is wrong.”** Caching itself does not violate the principle; the issue is whether the cached decision remains valid under the current access's policy.

**“A 5-minute TTL is definitely safe.”** There is no universal lifetime. For permissions requiring immediate revocation, 5 minutes is far too long. For low-sensitivity features, an appropriate bound must be explicitly approved.

**“With invalidation events, nothing can go stale.”** A node can drop events, ordering can go wrong, and replicas can lag. Behavior when events fail to arrive must be defined.

**“Adding policyVersion to the cache key solves everything.”** Relationship, attribute, or tenant changes might not update `policyVersion`; the version itself might also be read from a stale cache.

**“A properly signed token guarantees fresh permissions.”** Signatures protect claim authenticity/integrity under the protocol, not automatic updates when permissions are revoked post-issuance.

**“Caching DENY causes no harm.”** It can falsely deny newly granted users; persisting `UNAVAILABLE` errors as permanent `DENY` also breaks functionality.

**“The API checked at job creation, so workers don't need to care.”** Jobs can run after permission changes, be duplicated, or run with wrong scope. Explicit execution-time policies are needed.

**“Pre-signed URLs still pass through user permissions.”** Once issued, storage may accept the URL without asking the API again. Treat it as an independent capability with lifetime and revocation risks.

**“Disabling caches solves all races.”** Permissions can change between check and execution; TOCTOU/commit contracts are still needed for sensitive operations.

**“Returning HTTP 403 means we are safe.”** Insufficient if jobs, files, or data mutations already happened before returning the error.

## 18. Hands-On Exercise: Choosing Cache Policies by Risk

An academic results system has four functions:

1. Reading the public course catalog.
2. Viewing low-sensitivity internal instructor progress info.
3. Exporting a CSV of grades for an entire class.
4. Granting school-wide administrative privileges.

Currently all four use an `ALLOW` cache with a 30-minute TTL, cache key is just `userId`, and Redis receives no revocation events from the assignment source.

**Tasks:** propose a policy for each function; define appropriate cache keys; pick a revocation approach; identify two failure types needing fail-secure behavior; write at least six test cases and describe residual risks.

### Reference Solution Approach

| Function | Design direction | Rationale |
| --- | --- | --- |
| Public course catalog | Cache **public data** per publication policy | Independent of personal permissions; ensure no private data enters cache |
| Low-sensitivity internal progress | Consider short-TTL ALLOW cache, scoped key, invalidation | Only with approval for revocation lag and relevant attributes |
| Class grade CSV export | Do not reuse old ALLOW; check at creation, execution, download per contract | Multi-person data, broad scope, high leak impact |
| Granting admin privileges | Fresh authoritative decision at operation; TOCTOU controls | High privilege, strict timing requirements |

Keys must distinguish `subject, tenant, action, resource` alongside permission-changing factors. Without a reliable relationship/assignment update channel, `policyVersion` alone cannot prevent staleness. When the PDP times out or tenant cannot be verified, never continue sensitive operations on stale cached `ALLOW`.

**Minimum six tests:** swap class in same tenant; cross-tenant; revoke then export CSV; PDP timeout with warm ALLOW cache; grant permission after cached DENY; node drops invalidation event. Add tests for queued jobs post-revocation, signed URLs, and commit-time races.

**Residual risks:** choosing a short TTL for low-sensitivity reads still leaves a brief window where revoked permissions work. Document limits, monitoring, and how to tighten the design if business rules become stricter.

## 19. Authorization Decision Cache Review Checklist

- [ ] Distinguished decision cache, data cache, attribute cache, and claim-bearing tokens?
- [ ] Have a `subject–action–resource–context–time` matrix for protected actions?
- [ ] Reuse cached decisions strictly within the evaluated scope?
- [ ] Class, tenant, job, and action permissions never mix due to missing key dimensions?
- [ ] Explicit contract exists for maximum revocation time per operation type?
- [ ] Identified which permissions **must never cache ALLOW**?
- [ ] TTL never extends beyond underlying credential lifetimes or permission conditions?
- [ ] Invalidation policies exist for role, relationship, resource, and policy changes?
- [ ] Design covers dropped, delayed, out-of-order events, or offline nodes?
- [ ] Revision/epoch mechanisms cover critical changes and stay sufficiently fresh?
- [ ] Cached DENY has appropriate TTL without conflating `UNAVAILABLE` errors?
- [ ] On PDP/cache failures, stale ALLOW is never used as fallback for sensitive actions?
- [ ] Every access point (APIs, workers, file downloads, replicas/CDN) has appropriate check policies?
- [ ] Semantics defined for permission changes between check and execution/commit?
- [ ] Queued jobs, signed URLs, and cached data have explicit revocation or risk-bounding controls?
- [ ] Tests cover revocation, new grants, TTL, policy revisions, cross-tenant, multi-node, and fault injection?
- [ ] Denial tests verify **no unauthorized side effects**?
- [ ] Cache policy has an owner, cache-hit rate alerts, invalidation error tracking, and documented residual risks?

## 20. Key Takeaways

**Permission caching and stale decision risk** represent a trade-off between speed, availability, and temporal correctness of authorization. Under **complete mediation**, each access path must be protected by a decision **still valid for the exact actor, action, resource, tenant, context, and point in time**. An old `ALLOW` does not automatically become current permission merely because a token is unexpired or a cache TTL has not elapsed. Select freshness policies by risk, constrain cache keys/TTLs, manage revocation and invalidation, address TOCTOU for sensitive operations, and test both failure paths and side effects. When sufficiently fresh permission proof is unavailable, the safe choice is **not expanding access**, while engineering control availability rather than bypassing it.
