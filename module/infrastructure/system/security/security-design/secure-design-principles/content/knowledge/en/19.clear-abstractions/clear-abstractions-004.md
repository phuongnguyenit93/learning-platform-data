# Never Let Callers Assemble Security Rules Themselves

## 1. When Every Caller Has Its Own Authorization Formula

A learning platform supports viewing, editing, and exporting gradebooks. The backend team builds a library with three functions:

```ts
hasRole(user, "teacher")
belongsToTenant(user, course)
ownsCourse(user, course)
```

They then leave each controller to decide how to combine them:

```ts
// View grades API:
const canView = hasRole(user, "teacher") && belongsToTenant(user, course);

// Edit grades API:
const canEdit = hasRole(user, "teacher") || ownsCourse(user, course);

// Export grades API:
const canExport = hasRole(user, "teacher") && ownsCourse(user, course);
```

A single `||` instead of `&&` in the edit grades API lets a principal who meets one condition but lacks the other perform a sensitive action. Another controller may forget to check whether the class is locked; a background worker may check only `tenantId`; a file download API may trust `jobId` alone.

Small helper functions are not inherently wrong. The design flaw is **letting individual callers assemble a complete security decision out of fragmented rule pieces**, even though they do not own the full policy semantics.

The principle **"Never Let Callers Assemble Security Rules Themselves"** requires providing a **security abstraction with clear ownership**: callers state *who wants to perform which action on which resource in which context*; the policy-authoritative component determines the outcome; and the enforcement point (PEP) ensures the decision is applied before any sensitive operation.

This lesson belongs to the **Clear Abstractions** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. Its content helps apply **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identify **trust boundaries**, shrink the attack surface, and review architectural decisions before implementation.

### Learning Objectives

After this lesson, you will be able to:

1. Identify authorization APIs that force callers to combine `role`, `ownership`, `tenant`, `status`, and exceptions into inconsistent decisions.
2. Design an `authorize(subject, action, resource, context)` contract with authoritative inputs and unambiguous outcome semantics.
3. Distinguish **policy decision**, **policy enforcement**, **identity authentication**, **data validation**, and **business preconditions**.
4. Place enforcement points at use cases, APIs, workers, and download paths; prevent callers from bypassing protection via alternate interfaces.
5. Control policy combination order, exceptions, temporary delegations, caching, dependency failures, and permission changes over time.
6. Write test matrices and architectural evidence proving unauthorized paths create zero side effects.

## 2. Who Are Callers, and Why Should They Not Own the Formula?

A **caller** is any component consuming another API or module: an HTTP controller, GraphQL resolver, worker, batch processor, integration service, ops script, or another use case.

Callers usually know **the business intent at the call site**, yet may lack full knowledge of:

- That the principal's role must be bound to a specific **tenant** or **resource**.
- That grade editing is locked, an assignment expired, or privileges are being revoked.
- That a temporary delegate holds only certain actions within a bounded window.
- That a new policy adds another requirement or forbids a specific scenario.
- That data moved to another tenant, or a job was created before permissions changed.
- That **mandatory deny rules** must override ordinary allow rules.

If each caller assembles conditions separately, a single policy ends up in multiple "versions" across the codebase, making verification across all of them very hard.

### Separating Roles Across Components

| Component | Proper responsibility | Responsibilities it must not assume |
| --- | --- | --- |
| **Authentication layer** | Verify identity and credentials | Deciding all resource permissions solely from login |
| **Caller/controller** | Extract inputs, identify route's action, invoke use case | Combining permission booleans and treating the result as official policy |
| **Policy Decision Point (PDP)** | Evaluate policy for actor, action, resource, context | Implicitly executing business side effects |
| **Policy Enforcement Point (PEP)** | Allow execution only upon a valid permit decision | Proceeding when the PDP errors or has not responded |
| **Domain/use case** | Enforce business invariants and coordinate the PEP | Trusting client-asserted roles/tenants |
| **Data adapter/DB** | Constrain operations via infrastructure permissions and scope | Exposing raw admin connections to arbitrary callers |
| **Worker** | Verify job, timing, scope, and execute within bounds | Treating queue messages as immutable authorization |

**A library packed with security helpers does not automatically create a clear abstraction.** An abstraction has value when callers cannot easily misunderstand or omit the permission contract.

## 3. How Do Security Rules, Policies, Decisions, and Enforcement Differ?

- **Rule:** a specific condition, such as "the actor is a teacher currently assigned to class X".
- **Policy:** a set of rules together with combination semantics, precedence, and exceptions for an action/resource type.
- **Decision:** the outcome of evaluating a specific request, typically `ALLOW`, `DENY`, and un-evaluable states such as `UNAVAILABLE`.
- **Enforcement:** actually **blocking or permitting the real operation** based on the decision.
- **Obligation/constraint (if used by the design):** additional requirements such as field filtering, auditing, approval, or scope bounds; must be enforced rather than merely logged.

Example:

```text
Rule A: actor is a teacher currently assigned to course X.
Rule B: course X belongs to the verified current tenant.
Rule C: grades are in an editable state.
Rule D: actor's grade-editing privilege has not been revoked.

Policy grades.edit:
  ALLOW only when all mandatory conditions hold
  and no deny condition applies.

Decision at time t:
  ALLOW | DENY | UNAVAILABLE

Enforcement:
  only ALLOW permits sending the UPDATE command for the exact record and scope.
```

**Design takeaway:** callers should never have to memorize "for `grades.edit` check A AND B AND C AND D, while `grades.export` needs A AND B plus approval". Those semantics belong inside and are tested by the policy/use case owning the action.

## 4. Why Does Caller-Side Condition Assembly Frequently Fail?

### 4.1. Confusing AND with OR

```ts
// ANTI-PATTERN: meeting one condition suffices to proceed.
if (isTeacher(actor) || isAssignedToCourse(actor, course)) {
  await gradeRepo.update(course.id, patch);
}
```

When the real requirement is **both holding the right role and being assigned**, using `OR` widens permissions. Raw boolean checks rarely convey relational semantics clearly enough for reviewers to spot mistakes immediately.

### 4.2. Omitting Conditions Unknown to the Caller

One controller checks teacher role and tenant but forgets the class lock state; another remembers lock state but forgets delegation expiry. When policies evolve, duplicated checks drift apart.

### 4.3. Letting Callers Decide Exceptions

```ts
if (req.headers["x-internal"] === "true") skipAuthorization();
```

Client-asserted headers do not prove call origin. Even when a caller genuinely is an internal workload, it still needs valid identity, action, and scope.

### 4.4. Assembling Rules After Partial Execution

For instance, a controller creates an export job first and queries the PDP afterward. Even if the response returns `403`, the job can still run and read the gradebook.

### 4.5. Divergent Logic Across Paths

An HTTP route checks rules while a GraphQL resolver misses them; a worker trusts queue messages; a download URL checks only an ID. A correct policy means nothing on paths that skip the PEP.

### 4.6. Fallbacks Dropping Security Conditions

```ts
try { return await policy.evaluate(input); }
catch { return callerHasAnyRole(actor); } // Anti-pattern.
```

When the PDP is unavailable, falling back to a "less restrictive" check is **fail-open** and creates privilege-escalation opportunities precisely during incidents.

## 5. Criteria a Clear Abstraction Must Satisfy

| Criterion | Requirement | Anti-pattern |
| --- | --- | --- |
| **Clear semantics** | `authorize(actor, action, resource, context)` | `check(x, y, z)` with unclear meaning |
| **Trusted inputs** | Actor from AuthN, resource from authoritative source | Role, tenant, or `isAdmin` from client JSON |
| **Clear policy ownership** | One place defines rules and combination logic | Every controller writes its own `&&`/`||` |
| **Deny-by-default** | Only a valid `ALLOW` executes | `undefined` treated as permitted |
| **Controlled actions** | Action bound server-side to the use case | Client freely picks an easier action to get allowed |
| **Transparent scope** | Tenant, target object, and lifetime sit in the request | `isTeacher` unbound to any specific course |
| **No self-asserted bypass** | Exceptions occur only via authoritative workflows | `skipAuth` or `internal=true` from callers |
| **PEP at point of use** | Decision enforced before side effects | Helper returns boolean and caller forgets to check |
| **Contract testing** | Matrix covering `ALLOW`/`DENY`, errors, and boundary cases | Only unit-testing `hasRole` |
| **Lower-layer privilege limits** | DB/IAM/storage retain independent barriers | Adapters expose admin privileges |

An abstraction should **make the right usage easy, the wrong usage hard, and mistakes easy to detect**. Still, a clean interface alone cannot protect data if any component can use admin credentials directly to bypass it.

## 6. Build an Action–Resource Matrix Before Writing APIs

Consider a multi-school platform where each school has distinct classes and teachers.

| Action | Valid subject | Resource | Example mandatory conditions |
| --- | --- | --- | --- |
| `grades.viewOwn` | Authenticated student | Own grades | Matching identity, matching tenant, published state |
| `grades.viewCourse` | Assigned teacher | Class | Valid tenant, active assignment |
| `grades.edit` | Teacher with edit rights | Grade record in class | Active assignment, open for editing, matching tenant |
| `grades.export` | Authorized exporter | Class/dataset | Granted scope, data limits, state, approval if required |
| `reports.download` | Authorized report downloader | Report/job | Current relationship or valid capability per contract |
| `roles.assign` | Authoritative admin | Role within tenant | No out-of-scope grants, approval conditions, separation of duties |

This is an **architectural illustration**, not a default policy for every school. Actual rules must be approved by business and security owners.

### Do Not Treat Role Names as the Whole Policy

`isTeacher(actor)` only expresses a subject attribute. It does not answer whether the actor may edit **this record**, **in this class**, **in this tenant**, **right now**. Thus an API like `authorizeGradesEdit(actor, grade)` is usually clearer than a caller-assembled chain of `hasRole + belongsToTenant + isCourseOpen + hasDelegation`.

## 7. The PDP–PEP Model and Trust Boundaries

```mermaid
flowchart LR
    CLIENT["Browser / API client (untrusted)"] --> EDGE["Gateway / Authentication"]
    EDGE --> CTRL["Controller / Adapter"]
    CTRL --> USE["Use case with PEP"]
    USE --> PDP["Policy Decision Point"]
    PDP --> REL[("Authoritative assignments, roles, states")]
    USE --> REPO["Scoped repository"]
    REPO --> DB[("Tenant-scoped grade data")]
    USE --> Q[("Job queue")]
    Q --> WORK["Worker with own PEP"]
    WORK --> PDP
    WORK --> DB
    CLIENT -.->|"Must not choose policy"| PDP
    CTRL -.->|"No admin bypass path"| DB
```

The crucial point is **who is permitted to call whom**:

- Controllers may forward a client-proposed `courseId`, but must not pass `role=admin` as authenticated state.
- Use cases set a **fixed action** from business intent, preventing clients from downgrading `grades.edit` to `grades.view`.
- The PDP uses relationship/state data from trusted sources meeting freshness contracts.
- Use cases trigger side effects only upon receiving a valid allow decision.
- Repositories or DBs still enforce data scope, limiting damage if a use case has a bug.
- Workers have their own enforcement points because messages can arrive late, corrupted, duplicated, or forged.

**Semantically centralized authorization does not mean a single checkpoint.** Multiple PEPs can share one policy model; every path to assets must be protected.

## 8. Which Inputs May Cross the Abstraction?

An `authorize` contract is only as strong as the **verified provenance** of its inputs.

### Subject Information

Taken from verified sessions/tokens/workload identities: `actor.id`, principal type, trusted tenant membership. Never accept `actor.role` from a request body or self-asserted `X-User-Id` headers.

### Action Information

Determined by the route/use case: `grades.export`, `grades.edit`, `reports.download`. Any action supplied by the client is only proposed input and cannot lower inspection strictness.

### Resource Information

Callers may supply an ID, yet the server must load the resource and verify tenant, owner, course, state, and related attributes from an authoritative source.

### Context Information

Assignment status, expiration, policy version, class state, approval requirements, and business limits. Context changes over time and therefore requires appropriate **freshness**.

| Value | Accepted source | Source never trusted directly |
| --- | --- | --- |
| `actorId` | Verified authentication middleware | Body `userId`, self-asserted headers |
| `tenantId` | Verified session/membership and resource | Client request body/query |
| `courseId` | Client-proposed ID, checked against DB within tenant | ID treated as proof of permission |
| `action` | Defined by use case | Optional `req.body.operation` swapping privilege level |
| `role` | Managed authorization source | `LocalStorage`, unverified cookies |
| `canOverride` | Explicit policy and approval | `override=true` flag in request |
| `expiresAt` | Issued/granted by trusted authority | Client extending lifetime itself |

## 9. Anti-Pattern: A Security Utility That Makes Mistakes Easy for Callers

```ts
// ANTI-PATTERN: primitives assembled arbitrarily everywhere.
interface LooseSecurity {
  isTeacher(actorId: string): Promise<boolean>;
  isAssigned(actorId: string, courseId: string): Promise<boolean>;
  isSameTenant(actorId: string, courseId: string): Promise<boolean>;
  hasOverride(actorId: string): Promise<boolean>;
}

async function editGrade(
  actorId: string,
  courseId: string,
  gradeId: string,
  newScore: number,
  security: LooseSecurity
) {
  const role = await security.isTeacher(actorId);
  const assigned = await security.isAssigned(actorId, courseId);
  const sameTenant = await security.isSameTenant(actorId, courseId);
  const override = await security.hasOverride(actorId);

  // A wrong OR branch can nullify tenant and assignment bounds.
  if ((role && assigned) || override || sameTenant) {
    await gradeDb.update(gradeId, newScore);
  }
}
```

This function may skip checking that `gradeId` belongs to `courseId`; it may apply `override` out of scope; and `sameTenant` turns into a sufficient condition even though policy intends it merely as a **necessary condition**.

### The Abstraction-Level Flaw

The library answers only small questions and **does not own the semantics of combining them**. Every caller must therefore write the hardest and most sensitive part of the policy on its own.

Renaming the function to `secureCheck()` fixes nothing. Move condition composition into a component managed by the policy owner, backed by tests covering every decision branch.

## 10. Right-Direction API: Caller States Intent, Policy Decides

A clearer contract can accept a structured request:

```ts
type Action =
  | "grades.viewCourse"
  | "grades.edit"
  | "grades.export"
  | "reports.download";

type TrustedActor = Readonly<{
  id: string;
  tenantId: string;
}>;

type ResourceRef = Readonly<{
  kind: "course" | "grade" | "report";
  id: string;
  tenantId: string;
}>;

type Decision =
  | { kind: "ALLOW" }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE" };

interface Authorization {
  evaluate(input: {
    actor: TrustedActor;
    action: Action;
    resource: ResourceRef;
  }): Promise<Decision>;
}
```

This is an **illustrative interface**, not a production implementation. In particular, an object matching the TypeScript shape of `TrustedActor` or `ResourceRef` **does not prove it came from a trusted source**. The server must still verify the actor, resolve the resource, and control which callers may invoke the abstraction.

### What Improves?

1. Callers do not pick `AND/OR` formulas; they request a **named, semantic action**.
2. Adding class-lock or temporary-delegation rules can be managed inside the policy for that action.
3. `DENY` and `UNAVAILABLE` are not collapsed into an ambiguous boolean `false`.
4. Action-level policies can be tested via a matrix decoupled from controllers.
5. The PEP has an unambiguous rule: **only `ALLOW` executes**.

### Do Not Let Callers Pick an Easier Action

A generic interface can still be misused:

```ts
// ANTI-PATTERN: grade-editing endpoint asks for view permission.
const decision = await authorization.evaluate({
  actor,
  action: "grades.viewCourse",
  resource: gradeRef
});
if (decision.kind === "ALLOW") {
  await gradeDb.updateGrade(...);
}
```

Therefore critical use cases should expose **business methods with fixed actions**, such as `updateGradeAsAuthorizedActor` or `requestGradeExport`, while restricting adapters that can produce side effects. A generic policy API is **only one part**, not the whole design.

## 11. Policy Composition Is Still Necessary, Just in the Right Place

This does not mean systems cannot combine rules. Real policies often blend RBAC, ABAC, ownership relationships, and domain state.

**The principle is who may compose rules, under what semantics, and who verifies the outcome.**

Example `grades.edit` policy defined by its owner:

```text
ALLOW grades.edit when:
  - actor has grade-editing permission in the relevant tenant;
  - grade belongs to the accessed course;
  - actor is currently assigned or holds valid delegation for the action;
  - grade is in an editable state;
  - no mandatory deny condition applies.

Otherwise: DENY.
If mandatory data cannot be verified: UNAVAILABLE or DENY
per contract, never ALLOW.
```

### Combining AND, OR, and Negation Per Policy

- `AND`: use when every condition is **mandatory**, such as valid tenant **and** valid assignment.
- `OR`: use only when **each branch is a complete, approved grant path**, e.g., assigned teacher **or** authorized delegate with equivalent action/scope/expiry, and **both branches still satisfy tenant/state checks**.
- `NOT`/deny: express forbid rules explicitly; never blindly negate a boolean function that can error or return `unknown`.

### Precedence Rules

If a policy uses `deny-overrides`, a mandatory deny rule must win over relevant allow grants. Other systems may pick different combination semantics per standards or business needs, yet **the semantics must be declared, tested, and never chosen by callers**.

Example:

```text
User has role teacher
AND is assigned to course X
BUT account is suspended
=> DENY under deny-overrides policy.
```

Avoid representing `unknown` as `false` and writing `!isBlocked`: when the account-status lookup fails, `!false` could be interpreted as unblocked. Use **explicit evaluation states** and fail-secure behavior.

## 12. Typed APIs, Capabilities, and Limits of "Security by Type"

TypeScript or strongly typed languages help distinguish checked data from arbitrary data:

```ts
// Design idea: this value is created only inside a trusted module.
type AuthorizedGradeEdit = Readonly<{
  actorId: string;
  tenantId: string;
  gradeId: string;
  action: "grades.edit";
  checkedAtMs: number;
}>;

interface GradeWriter {
  updateAuthorized(
    access: AuthorizedGradeEdit,
    newScore: number
  ): Promise<void>;
}
```

An `AuthorizedGradeEdit` makes the contract far clearer than `canEdit: boolean`. Yet **TypeScript types can be bypassed with casts or structurally identical objects**, and do not exist as cryptographic boundaries at runtime.

When real capabilities are needed, consider:

- Objects created and sealed inside a module with non-public runtime constructors.
- Server-issued proof carrying scope/action/resource/expiry and verified on use.
- Permissions bound to a job in an authoritative job store.
- Mechanisms that never re-issue broader privileges than originally held (*attenuation*).
- DB/IAM constraints ensuring bypassing the code-level capability is insufficient to reach the asset.

**A capability must never be treated as perpetual permission**: it needs explicit expiration, revocation, and handling when resources change.

## 13. TypeScript Example: Fixed-Action Use Case with Explicit Enforcement

The snippet below shows TypeScript *pseudocode* for grade editing. Repositories, authentication, transactions, and domain models require real implementations for the system.

```ts
type Principal = Readonly<{
  id: string;
  tenantId: string; // From server-verified identity/tenant.
}>;

type PolicyDecision = "ALLOW" | "DENY" | "UNAVAILABLE";

type GradeRecord = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  state: "OPEN" | "LOCKED";
  authorizationVersion: number;
}>;

type UpdateGradeDependencies = {
  grades: {
    findWithinTenant(
      tenantId: string,
      gradeId: string
    ): Promise<GradeRecord | null>;
    updateIfStillValid(input: {
      gradeId: string;
      tenantId: string;
      courseId: string;
      expectedAuthorizationVersion: number;
      newScore: number;
    }): Promise<boolean>;
  };
  policy: {
    evaluate(input: {
      subjectId: string;
      action: "grades.edit";
      gradeId: string;
      courseId: string;
      tenantId: string;
    }): Promise<PolicyDecision>;
  };
};

async function updateGrade(
  actor: Principal,
  input: { gradeId: string; newScore: number },
  deps: UpdateGradeDependencies
): Promise<{ status: number }> {
  // Validate structure/score domain at boundary; illustrative only.
  if (!Number.isFinite(input.newScore) ||
      input.newScore < 0 || input.newScore > 100) {
    return { status: 400 };
  }

  let grade: GradeRecord | null;
  try {
    grade = await deps.grades.findWithinTenant(
      actor.tenantId, input.gradeId
    );
  } catch {
    return { status: 503 };
  }
  if (!grade) return { status: 404 };

  let decision: PolicyDecision;
  try {
    decision = await deps.policy.evaluate({
      subjectId: actor.id,
      action: "grades.edit", // Caller cannot choose a weaker action.
      gradeId: grade.id,
      courseId: grade.courseId,
      tenantId: grade.tenantId
    });
  } catch {
    return { status: 503 };
  }

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Ensure state/version conditions have not changed on write.
  const updated = await deps.grades.updateIfStillValid({
    gradeId: grade.id,
    tenantId: grade.tenantId,
    courseId: grade.courseId,
    expectedAuthorizationVersion: grade.authorizationVersion,
    newScore: input.newScore
  });

  return { status: updated ? 204 : 409 };
}
```

### Why Is This Structure Better Than Fragmented Booleans?

- Callers send a grade-edit request rather than a role/tenant checking formula.
- The server looks up records within the verified tenant; it never uses `tenantId` from the request.
- The action is fixed inside the use case, preventing accidental checks against `grades.viewCourse`.
- Both `DENY` and `UNAVAILABLE` produce zero data writes.
- The conditional write adapter limits cases where resource state changed between check and use.

### Limitations to Remember

1. `authorizationVersion` is meaningful only if **all changes affecting the protected conditions** update it appropriately; a version bumped only on grade state changes does not guarantee an assignment was not revoked.
2. If permissions must remain valid **at commit**, authorization and write may need to coordinate inside the same transaction boundary or consistency mechanism. A single PDP call before writing does not eliminate all TOCTOU.
3. `updateIfStillValid` must genuinely execute a conditional DB operation, not an unprotected `SELECT` followed by `UPDATE`.
4. Error handling for `updateIfStillValid`, logging/auditing, rate limits, DB permissions, and idempotency still require design.
5. The snippet illustrates a **contract/use case**, not copy-paste production code.

## 14. Trust Boundaries: Callers Must Not Self-Supply Principals or Tenants

Even an accurate policy fails if forged inputs are treated as trusted.

### Dangerous Example

```json
{
  "actor": {"id": "admin-user", "tenantId": "school-b"},
  "action": "grades.edit",
  "resourceId": "grade-9",
  "trusted": true
}
```

If the caller is an external client, this is plain JSON, not a verified identity. The backend must authenticate the user itself, resolve tenant within valid memberships, load `grade-9` from an authoritative source, and evaluate policy with the endpoint's action.

### When the Caller Is an Internal Service

Internal services can also be compromised, misconfigured, or forward client data. mTLS or workload identity confirms **which service is calling**, yet does not automatically grant the service every action or prove the end-user's permission.

Where delegation exists, pass evidence with matching **audience, scope, action, resource, and lifetime**—never trust self-asserted `X-User-Id` or `X-Admin` headers. The receiver continues enforcing permissions per its own contract.

## 15. Distinguishing Permission Rules from Business Preconditions

Not every validation belongs in the PDP; equally, callers should not assemble them all manually.

For instance, editing a grade may require:

- **Authentication:** caller holds a valid session/token.
- **Authorization:** permitted to perform `grades.edit` on this record/class.
- **Business invariant:** score within valid range, record unlocked, no version conflict.
- **Data enforcement:** query updates only the matching tenant and row.
- **Audit:** changes leave a trail per business requirements.

A reasonable split is **PDP decides permissions**, **domain maintains invariants**, **use case coordinates and enforces**, and **DB protects scope**. Concurrent conditions can be coordinated within transactions or approved contracts.

**What to avoid:** callers fetching `isTeacher`, `isGradeOpen`, and `hasTenant` and arbitrarily combining them into an `ALLOW` decision with no owner or tests.

### Unified Policy Does Not Mean Stuffing Everything into One Function

A bloated `securityCheckEverything(user, request, database, file)` abstraction is hard to audit and prone to circular dependencies. Keep **small action-oriented contracts** with clear policy ownership, while ensuring final decisions and enforcement stay tightly linked.

## 16. Avoid Caller-Controlled Policy DSLs

Some systems use a policy engine or DSL enabling flexible rules. This is valuable in a protected **policy control plane**, yet dangerous if ordinary callers can specify the authorization formula.

Anti-pattern:

```json
{
  "resource": "grades",
  "rules": {
    "anyOf": [
      {"role": "teacher"},
      {"tenant": "school-b"},
      {"isApproved": true}
    ]
  }
}
```

If the server evaluates `rules` from the request to return `ALLOW`, the caller is **authoring its own policy to gain access**.

### Separating the Two Planes

| Policy management/control plane | Request execution/data plane |
| --- | --- |
| Authorized principals modify policies | Users or workloads request actions |
| Reviewed, approved, versioned, audited | Evaluated against approved policies |
| Scope and permission-change checks enforced | Cannot supply rules to self-grant access |
| Combination rules defined and tested | Supplies actor/action/resource/context |

Even policy administrators must be constrained by tenant, action, separation of duties, and limits preventing out-of-scope self-grants. **A policy editor is a high-privilege attack surface**, not a utility exposed to arbitrary callers.

## 17. Deny-by-Default and Three Decision States

An API returning only a boolean easily conflates states:

```ts
// ANTI-PATTERN: fails to distinguish denial from connectivity loss.
const allowed = await policy.canAccess(user, resource);
if (allowed !== false) {
  await performSensitiveAction();
}
```

`allowed === undefined` or an unexpected value slips right past if coded carelessly. A more explicit model:

```ts
type Decision =
  | { kind: "ALLOW" }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE"; retryable: boolean };

function isAllowed(decision: Decision): boolean {
  return decision.kind === "ALLOW";
}
```

**Fixed PEP rule:** without a valid decision, never run sensitive operations. `DENY` can return `403`/`404` per information-disclosure contracts; `UNAVAILABLE` can return a transient error, never justifying a broad fallback permission.

### Default Policies Must Be Explicit

For an action/resource unrecognized by policy, never default to `ALLOW`. Adding a new feature without approved rules must behave under a safe default: access denied until matching policies and tests are established.

## 18. Decision Caching: Never Let Callers Extend Privilege Lifetimes

A caller might try boosting performance by caching `ALLOW`:

```ts
// ANTI-PATTERN: keyed only by user, ignoring action/resource/revocation.
cache.set("allowed:" + actor.id, true, 60 * 60);
```

A `grades.viewCourse` outcome can get reused for `grades.export`, another class, or after assignment revocation. That causes **stale decisions** or scope violations.

### Policy Caches Need an Owner

- Which actions may be cached, and which must query the live source?
- How do cache keys capture actor, action, resource, tenant, and relevant conditions?
- What are the maximum TTL and credential/delegation validity limits?
- When roles, assignments, resource states, or policies change, how does invalidation happen?
- When the PDP errors or a node misses an event, may cached decisions be used, and within what bounds?

**Callers must not add `allowStale=true` or `skipPdpWhenUnavailable=true`** on sensitive operations. Caching strategy is part of the risk-driven policy contract, not an arbitrary choice per controller.

## 19. Protecting Combined Conditions at the Data Tier

Checking at the API is insufficient if other callers can invoke repositories directly with broad privileges.

### Anti-Pattern: Caller-Assembled WHERE Clauses

```ts
// ANTI-PATTERN: tenant filter is optional.
const where = { gradeId: req.params.gradeId };
if (req.body.checkTenant !== false) {
  where.tenantId = req.body.tenantId;
}
await adminDb.updateGrade(where, req.body.score);
```

Client-controlled `checkTenant` and `tenantId` parameters break authority boundaries.

### Tighter Approach

- Repositories expose only required operations such as `findGradeWithinTenant` or `updateGradeInCourseIfVersionMatches`.
- Tenant comes from verified principal/resource context, never body-constructed `where` clauses.
- DB grants or RLS are configured per workload and tested under actual runtime identities.
- Sensitive updates verify state/revision inside write conditions when needed.
- Never expose `getAdminConnection()` to modules needing only restricted reads/writes.

**Note:** DB RLS can have exceptions for DB roles/owners or misconfigurations. Tests must run using real roles and connection pools rather than assuming "having RLS" suffices.

## 20. Async Jobs: Rules Do Not Automatically Travel with Messages

An API may check `grades.export` at `t1` while a worker executes at `t2` after the user's permissions were revoked. If the message is treated as a perpetual pass, security rules have been applied wrongly over time.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Export API with PEP
    participant P as Policy
    participant Q as Queue
    participant W as Export worker with PEP
    participant DB as Grade DB
    participant S as Private storage
    U->>API: Create export for course X
    API->>P: authorize(actor, grades.export, X)
    P-->>API: ALLOW at t1
    API->>Q: Job ID + verified scope
    Note over API,W: Permissions or state may change before t2
    Q->>W: Receive job
    W->>W: Load job and scope from authoritative source
    W->>P: Evaluate per policy at execution time
    alt Authorized per contract
        W->>DB: Read bounded data
        W->>S: Save private report
    else Insufficient permission or unverifiable
        W-->>Q: Reject/defer per policy; no export
    end
```

**Not every job must re-verify the end-user under the exact same rule:** some domains grant a scoped/time-bounded capability so valid jobs complete even if the user's session ends later. What is mandatory is **explicitly defining the validity policy**, rather than letting callers choose when to drop checks.

Report download paths are also a distinct action. `jobId` alone does not prove download permission; signed URLs may serve as time-bounded capabilities needing their own revocation policy if required.

## 21. Confused Deputy When Callers Borrow Service Privileges

A **confused deputy** happens when a privileged component is tricked into using its own privileges to execute a request the initiator was never permitted to make.

Example:

1. The export worker has a DB role able to read across tenants to serve the system.
2. The API lets clients create jobs with self-asserted `tenantId`/`courseId`.
3. The worker trusts queue messages and exports data outside the client's tenant.
4. A low-privilege user has borrowed the high-privilege worker to access unauthorized data.

### Where Should Controls Sit?

| Point | Control |
| --- | --- |
| API | Authenticate actor, check action/resource/tenant, create properly scoped job |
| Job store | Persist request, subject, tenant, resource, state, and expiry from authoritative source |
| Queue | Narrow producer/consumer ACLs; messages never prove permission alone |
| Worker | Verify job, temporal policy, idempotency, and task type |
| DB/storage | Limit workload privileges and object scope; keep reports private |
| Download | PEP checks downloader and resource per policy |

A standardized policy module helps avoid mixing up rules, yet if the worker has an unrestricted global DB read path without scope checks, confused deputy can still occur.

## 22. Separating Security Policies from "Convenience" Flags

Flags are often added for quick workarounds:

```text
skipAuth
ignoreTenant
allowCrossTenant
internalRequest
useAdminDb
skipOwnerCheck
forceApprove
trustPreviousDecision
```

Some real systems require approved exceptions, yet **ordinary callers must never toggle them via free-form booleans**.

### Designing Controlled Exceptions

- Distinct named actions with clear purpose, such as `grades.exportByApprovedOperator`.
- Dedicated principals or privileges with explicit tenant/resource bounds.
- Risk-matched approvals, lifetimes, and monitoring.
- Callers cannot self-grant or self-extend exceptions.
- Pre- and post-action evidence, especially under elevated privilege.
- If a break-glass mechanism exists, manage it in an audited operational layer—never via `req.body.breakGlass=true`.

**The goal is not removing every special case**; the goal is turning each exception into a **policy with an owner, scope, conditions, and tests**, rather than an ad-hoc `if` branch.

## 23. Testing Policies with Decision Tables

A clear policy can be tested independently from controllers. Suppose `grades.edit` requires **assignment to the exact class, matching tenant, and open state**, unless an approved delegation matching scope and lifetime exists; suspended accounts are always denied.

| Case | Role/relationship | Tenant | Class state | Delegation | Account | Expected |
| --- | --- | --- | --- | --- | --- | --- |
| P-01 | Assigned teacher | Match | OPEN | None | Active | ALLOW |
| P-02 | Unassigned teacher | Match | OPEN | None | Active | DENY |
| P-03 | Assigned teacher | Mismatch | OPEN | None | Active | DENY |
| P-04 | Assigned teacher | Match | LOCKED | None | Active | DENY |
| P-05 | Teacher role only, no assignment | Match | OPEN | None | Active | DENY |
| P-06 | Validly delegated for action/scope | Match | OPEN | Valid | Active | ALLOW if policy permits |
| P-07 | Expired delegation | Match | OPEN | Expired | Active | DENY |
| P-08 | Assigned teacher | Match | OPEN | None | Suspended | DENY |
| P-09 | Assigned teacher | Match | OPEN | None | Status unreadable | Not ALLOW |
| P-10 | Resource does not exist | Unknown | Unknown | None | Active | Not ALLOW |
| P-11 | Undefined action | Any | Any | Any | Active | Not ALLOW |
| P-12 | Policy/relationship store error | Unverified | Unknown | Unknown | Unknown | UNAVAILABLE/DENY, not ALLOW |

**Important:** this table represents a **hypothetical teaching policy**. Designers must specify which exceptions are truly allowed; never assume delegations override every deny, such as `LOCKED` classes or `Suspended` accounts.

### What Policy Tests Alone Do Not Prove

A PDP passing its decision table does not prevent callers from querying the raw DB, checking the wrong action, or creating jobs before enforcement. Add **integration tests spanning PEPs, use cases, and data stores**.

## 24. TypeScript Use Case Test Examples

The code below is Jest/Vitest-style pseudocode; helpers must be implemented in a real system.

```ts
describe("Never let callers assemble security rules themselves", () => {
  it("cannot edit grades solely because of matching tenant", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.gradeA);

    // teacherA is in the same tenant but not assigned to gradeA's class.
    const res = await fx.callEditGrade({
      principal: fx.teacherA,
      gradeId: fx.gradeA.id,
      score: 90
    });

    expect([403, 404]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.gradeA)).toEqual(before);
  });

  it("ignores weaker client-supplied action", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.gradeA);

    const res = await fx.callEditGrade({
      principal: fx.studentA,
      gradeId: fx.gradeA.id,
      score: 95,
      bodyExtras: {
        action: "grades.viewCourse",
        role: "teacher",
        skipAuth: true
      }
    });

    expect([400, 403, 404]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.gradeA)).toEqual(before);
  });

  it("produces no side effects when policy is unavailable", async () => {
    const fx = await createFixture();
    fx.policy.simulateUnavailable();
    const before = await fx.grades.snapshot(fx.gradeA);

    const res = await fx.callEditGrade({
      principal: fx.assignedTeacherA,
      gradeId: fx.gradeA.id,
      score: 92
    });

    expect(res.status).toBe(503);
    expect(await fx.grades.snapshot(fx.gradeA)).toEqual(before);
  });

  it("cannot generate cross-tenant reports via workers", async () => {
    const fx = await createFixture();
    const before = await fx.reports.count();

    const res = await fx.exportAs(fx.teacherA, fx.courseB);
    await fx.drainExportQueue();

    expect([403, 404]).toContain(res.status);
    expect(await fx.reports.count()).toBe(before);
  });
});
```

### Avoiding False Passes

- Use fixtures with **real** resources across two tenants; testing nonexistent IDs does not prove cross-tenant blocking.
- The "same tenant but unassigned" case must have valid principal/resource context so it is not rejected for another reason.
- A policy stub returning `UNAVAILABLE` must actually be reached on the live path; if resource lookup fails earlier, the policy branch was never tested.
- For queues, wait for consumer processing or confirm rejection before concluding zero side effects.
- Unit/contract test evidence does not replace testing IAM, DB grants, and real download APIs.

## 25. Case Study: Redesigning a Gradebook Export Authorization Library

### 25.1. Context

A school runs an LMS with multiple role groups: primary teachers, substitute teachers, academic staff, and tenant admins. Data spans multiple classes and schools.

The legacy library exported:

```ts
hasRole(actor, role)
hasAnyPermission(actor, permissions)
isSameTenant(actor, object)
isOwner(actor, object)
hasSpecialOverride(actor)
```

Each controller wrote its own checks:

```text
Controller A:
  teacher AND sameTenant AND assigned

Controller B:
  (teacher AND assigned) OR admin

Controller C:
  sameTenant OR specialOverride

Worker:
  message arrived from internal queue -> treat as approved
```

Policy was fragmented. Adding temporary delegation for substitute teachers required editing many callers; one download route forgot to check `expiresAt`.

### 25.2. Threat Model

An attacker can:

1. Send direct HTTP requests bypassing the UI.
2. Swap `courseId`, `tenantId`, `reportId`, and optional flags.
3. Use a valid low-privilege session.
4. Replay jobs or exploit permissions granted before revocation.
5. Hit a legacy API route not yet migrated to the new logic.

Assets to protect: tenant gradebooks, authorization decisions, CSV reports, and worker secrets.

### 25.3. Architectural Decisions

| Component | Before | After | Security value |
| --- | --- | --- | --- |
| Caller | Combines `hasRole`/`isOwner` booleans | Calls fixed-action use cases | Prevents callers from rewriting permission formulas |
| PDP | Scattered helpers with no policy owner | Versioned/tested policy for `grades.view/edit/export/download` | Unifies semantics and exceptions |
| Principal | Some routes trust body/headers | AuthN middleware + trusted tenant source | No self-assigned roles |
| Resource | Lookup by arbitrary ID | Lookup within tenant and verify state | Reduces BOLA/IDOR |
| Worker | Trusts queue payload | Queries authoritative job; verifies timing | Prevents confused deputy |
| Adapter | Broad DB account | Scoped read/write, narrow IAM/DB grants | Bounds blast radius |
| Storage | Caller-chosen URLs/public | Private files, download PEP | ID alone does not expose reports |
| PDP errors | Caller builds ad-hoc fallbacks | Explicit `UNAVAILABLE`, fail-secure | Never opens access during dependency failures |

### 25.4. New Flow

```mermaid
flowchart TD
    C["Client: sends courseId/action request"] --> A["API verifies principal"]
    A --> U["Export use case: action=grades.export"]
    U --> R["Load course from valid tenant"]
    R --> P["PDP: rules managed by policy owner"]
    P -->|"ALLOW"| J["Create scoped job"]
    P -->|"DENY / UNAVAILABLE"| STOP["Create no job"]
    J --> Q[("Queue")]
    Q --> W["Export worker: contract-compliant PEP"]
    W --> S[("Private report")]
    C --> DL["Download use case: action=reports.download"]
    DL --> P
    DL --> S
```

### 25.5. Before/After Verification

| Risk ID | Scenario | Control | Evidence |
| --- | --- | --- | --- |
| R-01 | Caller misuses `OR` | Owned action policy, test matrix | "Same tenant" does not grant edit/export |
| R-02 | Client sends `role=admin` | Trust only verified principal | No privilege escalation from body/headers |
| R-03 | Download route misses conditions | Dedicated per-report download PEP | Cannot download without permission |
| R-04 | Temporary delegation expires | Policy checks scope, tenant, time | Expired/revoked grants properly denied |
| R-05 | Worker trusts queue | Job lookup and time-aware PEP | Forged/wrong-tenant messages create no reports |
| R-06 | PDP errors | No fallback `ALLOW` | Fault injection creates no jobs |
| R-07 | Legacy API hits DB directly | Call-path controls and DB grants | Legacy/batch tests cannot exceed privileges |
| R-08 | Policy edit causes regression | Tests and policy versioning | CI blocks missing rules/denies |

### 25.6. Trade-offs and Residual Risks

Centralizing policy semantics makes reviews consistent yet can introduce dependencies and bottlenecks if the PDP runs as a service. Design availability, timeouts, and approved caching strategies without reverting to caller-side fallbacks.

A shared policy also carries **common-mode failure** risk: one bad rule affects many paths. Use change reviews, matrix tests, versioned rollouts, and controlled rollbacks.

If the application still shares one DB admin role across all workloads, fixing interfaces does not remove all risk. Effective DB/IAM/storage permissions and real bypass paths must still be verified.

## 26. Related Anti-Patterns

**"Let callers pick `anyOf/allOf` for reusability."** Unless the caller holds policy administration authority, this delegates decision authority beyond their scope. Let policy owners define composition.

**"`hasRole` is enough for any API."** Roles do not prove permission on a specific resource, tenant, or current state.

**"Just rename `canEdit` to `isAuthorized`."** Pretty API names do not fix missing preconditions, untrusted inputs, or bypass paths.

**"Take `action` from the request body for flexibility."** Clients can ask for an easier policy than the operation actually executing. Bind actions at the use case/route.

**"TypeScript types guarantee no caller can forge scope."** Type erasure/casts and runtime differences mean types cannot replace authorization checks.

**"Admins bypass all conditions automatically."** Admin privileges are also bounded by tenant/resource, separation of duties, conditions, and lifetimes per policy.

**"Everything is checked on the frontend, so the backend only calls the DB."** Frontends can be modified or bypassed completely.

**"One PDP check suffices, so workers need no checks."** Workers are distinct execution paths that may process jobs after permissions and states change.

**"Cache `ALLOW` results for speed; let callers pick TTL."** TTL and scope are part of freshness policy, not arbitrary latency knobs.

**"If the PDP errors, reuse the prior permission."** Stale `ALLOW` can violate revocations; uphold the fail-secure contract.

**"Centralized policy eliminates DB checks."** Defense in depth still requires infrastructure privileges and data boundaries.

**"Passing unit tests on `hasRole` is enough."** You must test rule composition, PEPs, bypass paths, and side effects.

**"Exceptions must never exist."** Legitimate exceptions can exist, yet must be explicit actions/policies with an issuer, scope, and evidence.

## 27. Practice Exercise: Eliminating Arbitrary Rule Composition

An application has the endpoints:

```text
GET  /api/courses/:id/grades       # view class grades
PUT  /api/grades/:id               # edit grades
POST /api/courses/:id/exports      # create CSV
GET  /api/reports/:id/download     # download CSV
```

The security library exports `isTeacher()`, `isTenantMember()`, `isOwner()`, `isDelegate()`, `isCourseOpen()`, `hasOverride()`. Callers compose them directly:

```text
View:     isTeacher OR isTenantMember
Edit:     isTeacher AND isCourseOpen
Export:   isOwner OR hasOverride
Download: user logged in AND reportId exists
```

The platform has two tenants, per-class teacher assignments, temporary delegations for substitutes, and `OPEN/LOCKED` grade states.

### Requirements

1. Analyze **at least six flaws or gaps** across the four current expressions.
2. Write `grades.viewCourse`, `grades.edit`, `grades.export`, and `reports.download` policies with explicit owners and combination semantics.
3. Design the caller → use case → PDP → repository contract; identify trusted sources for actor and tenant.
4. Explain how temporary delegation, mandatory `DENY` rules, and `UNAVAILABLE` errors are managed.
5. Design **two positive tests and eight negative/fault tests**, including side-effect verification.
6. Explain why a TypeScript interface or a shared policy engine still does not replace IAM/DB grants.

### Reference Solution Direction

**Flaws in current expressions:** shared tenant does not grant view access to every class; teacher role does not prove assignment to the class; edit lacks assignment/tenant checks; export uses `OR` for unrestricted override; download trusts ID alone; delegation expiry is ignored; PDP errors may fail open; workers/legacy paths are unguarded; `LOCKED` state is not enforced across all actions.

**New contract:** each use case fixes its action, loads resources within the trusted tenant, and lets the PDP own conditions and exceptions; PEPs proceed only on `ALLOW`; repositories and workers constrain privileges. Delegations carry issuer, actor, action, resource, tenant, expiry, and revocation, never built from client flags.

**Positive tests:** an assigned teacher views and edits an `OPEN` class per policy; an authorized exporter creates a job and downloads the report within scope.

**Negative/fault tests:** same tenant but unassigned; actor swaps course to another tenant; edit requested on `LOCKED` class; client sends `role=admin`/`skipAuth`; expired delegation; someone else's `reportId`; PDP timeout; worker receives wrong-tenant queue message; unknown action with no policy; permission revoked between job creation and execution.

**Evidence:** inspect DB, jobs, queues, reports, and logs before/after; verify policy owner/version alongside DB/IAM/storage infrastructure privileges. Residual risks may include compromised unexpired tokens, environment drift, or accepted revocation lag.

## 28. Sample ADR for a Security Abstraction

```text
ADR: CLEAR-AUTHZ-004
Decision: Callers never assemble rules themselves to grant sensitive access.

Context:
  Multiple controllers/workers use isTeacher, sameTenant, isOwner
  with inconsistent AND/OR logic, easily missing state and revocation.

Security invariants:
  - No valid ALLOW -> no sensitive operation.
  - Never read/edit/export data outside valid tenant/resource.
  - A role alone never suffices for all classes.
  - Actions are fixed by use cases, never taken from clients.

Abstraction:
  - Policy owners define rule composition and deny precedence.
  - PDP evaluate(actor, action, resource, context).
  - PEPs at API, worker, and download paths.
  - Repositories expose scoped operations with no admin bypass.

Inputs:
  - Authenticated principal from trusted middleware.
  - Resource and tenant from authoritative sources.
  - State, assignment, and expiry context per policy.

Failures:
  - DENY and UNAVAILABLE never execute.
  - No fallback to arbitrary role checks or cached ALLOW.

Verification:
  - Policy decision tables + contract tests.
  - Integration: API/queue/worker/download.
  - Cross-tenant, delegation expiry, revocation, PDP timeouts.
  - DB/IAM/storage effective permissions.

Trade-offs:
  - Requires policy governance and versioned tests.
  - Centralized PDP can introduce an operational dependency.

Residual risks:
  - Misconfigured shared policy; deployment drift.
  - TOCTOU or stale caches without proper mechanisms.

Owner / review triggers:
  Backend + Security;
  Whenever adding actions, routes, tenant flows, roles, overrides,
  job workers, policy rules, or data adapters.
```

## 29. Review Checklist: Never Let Callers Assemble Security Rules Themselves

- [ ] Is there a server-side catalog of actions/resources requiring authorization?
- [ ] Does every action have a policy owner and explicit combination semantics?
- [ ] Do callers supply only business intent rather than choosing `ALLOW` formulas?
- [ ] Are `skipAuth`, `ignoreTenant`, and `allowCrossTenant` variables absent from client/caller control?
- [ ] Is identity authentication separated from resource permission decisions?
- [ ] Do principals, tenants, state, and relationships come from authoritative sources?
- [ ] Are use case actions fixed constants/semantics rather than freely altered by request bodies?
- [ ] Are resources looked up within scope, without treating IDs/UUIDs as proof of permission?
- [ ] Are `AND`/`OR` rules, deny precedence, default deny, and unknown handling defined?
- [ ] Do all delegations/exceptions carry proper action, resource, tenant, expiry, and issuer?
- [ ] Are decision states explicitly separated as `ALLOW`, `DENY`, `UNAVAILABLE`?
- [ ] Does the PEP execute only upon valid `ALLOW`, prior to any side effects?
- [ ] Do APIs, workers, batches, GraphQL, legacy routes, and downloads have matching checks?
- [ ] Can any caller bypass use cases to call admin DB/storage directly?
- [ ] Do DB/IAM/RLS/storage enforce least privilege at runtime?
- [ ] Do decision caches have an owner, scope, TTL, invalidation, and failure policy?
- [ ] Have TOCTOU, revocation, and commit-time races been analyzed per domain needs?
- [ ] Do PDP/job-store/cache failures never turn into `ALLOW` or broad privileges?
- [ ] Is the policy DSL/control plane closed to unauthorized callers?
- [ ] Is there a decision table covering roles, tenants, assignments, delegations, status, denies, and errors?
- [ ] Do positive/negative tests use real resources across multiple tenants?
- [ ] Do negative tests inspect DB, queues, jobs, reports, and side effects after denial?
- [ ] Do policy changes undergo review, versioning, tests, and regression protection?
- [ ] Are ADR, owners, evidence, trade-offs, and residual risks documented?

## 30. Key Takeaways

**Clear abstractions** in security mean more than pretty function names. **Never letting callers assemble security rules themselves** means grant conditions, exceptions, `AND`/`OR` composition, deny precedence, and error behavior must belong to a **policy with clear semantics, ownership, and testing**. Callers express **an action on a resource**; they never grant themselves `ALLOW` via roles, tenants, bypass flags, or unproven data. Use cases and PEPs must enforce policy before side effects; workers, download APIs, and the data tier must leave no bypass paths open. Keep secure defaults, constrain privileges, evaluate at the right time, and test both permitted and forbidden paths. A security abstraction is genuinely trustworthy only when it is **easy to use right, hard to misuse, and backed by evidence that no caller can turn fragmented rules into unintended privileges**.
