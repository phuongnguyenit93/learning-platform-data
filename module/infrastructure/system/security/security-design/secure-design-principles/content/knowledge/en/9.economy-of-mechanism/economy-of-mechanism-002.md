# Keeping Security Mechanisms Simple

## 1. Why Do Tangled Security Mechanisms Become Harder to Protect?

A learning platform has APIs to view grades, download gradebooks, and export reports. Initially, each API checks permissions with a few statements. After many feature additions, the engineering team ends up with rules like:

- The grade-viewing API checks `role === "teacher"`.
- The CSV export API accepts `teacher` or `manager`, except for a special list of classes.
- The file-download endpoint uses `jobId` as proof of access without checking the class.
- Background workers assume every job in the queue was already authorized.
- When the policy service fails, some endpoints deny requests while others use cached permissions indefinitely.
- A `skipPermissionCheck` flag was added for quick operational incident fixes.

Each exception once had its own rationale, yet **there is no longer a clear rule answering "who can do what on which data?"**. Reviewers must read multiple places, guess condition ordering, and test increasingly complex state combinations. A new endpoint can easily miss a check step.

**Economy of mechanism** encourages designing security mechanisms that are **compact, clear, consistent, and easy to analyze**. Each rule should have a defined purpose; minimize special branches, duplicate paths, and differing treatments when evaluating the same permission.

This **does not mean** dropping authentication, keeping only one protection layer, or writing custom security algorithms "for brevity." The goal is to reduce **unnecessary complexity** while upholding security invariants.

This lesson belongs to the **Economy of mechanism** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. It connects directly to designing with **least privilege**, **secure defaults**, **defense in depth**, **fail securely**, identifying **trust boundaries**, and reducing the **attack surface** before writing code.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why simplicity improves the inspectability and maintainability of security mechanisms.
2. Recognize dangerous complexity in policies, roles, exceptions, fallbacks, processing flows, and operations.
3. Design an authorization mechanism with unified semantics that still enforces checks at necessary boundaries.
4. Compare a truly simple approach against a "less code by dropping controls" approach, including trade-offs.
5. Use permission matrices, test cases, and configuration evidence to prove a new mechanism does not widen privileges.

## 2. Definition and Scope of Economy of Mechanism

In security design, a **mechanism** is how the system enforces a policy or protective condition: authentication, authorization checks, session management, data access limits, key protection, webhook source verification, error handling, and so on.

Economy of mechanism recommends **reducing the complexity of those mechanisms to the level necessary to achieve the goal**. A simple mechanism typically has:

- **Clear inputs:** authenticated identity, action, resource, and verified context.
- **Few confusing states:** no proliferation of temporary flags, exception roles, or hidden rules.
- **Clear result meanings:** allow, deny, and unable-to-verify are never mixed up.
- **Traceable execution paths:** clarity on where decisions are made and where they are enforced.
- **Defined failure behavior:** timeouts, missing data, or misconfiguration do not open access.
- **Verifiable evidence:** every requirement and invariant can be turned into test cases.

### Simplicity Does Not Mean Superficiality

| Interpretation | Appropriate? | Why |
| --- | --- | --- |
| Use one consistent permission evaluation approach across the same resource type | **Yes** | Reduces semantic discrepancies across endpoints |
| Deny by default when a trusted permission decision is unavailable | **Yes** | Fewer ambiguous exceptions and safe under failure |
| Hide admin buttons instead of checking permissions at the API | **No** | Less backend code, but loses the security boundary |
| Merge all permissions into a single `admin` role | **No** | Simpler naming, but needlessly expands privileges |
| Check once at login and allow all subsequent operations | **No** | Ignores per-resource permissions and post-login permission changes |
| Write custom crypto because standard libraries are "too complex" | **No** | Reduces dependency code, but increases risk and verification difficulty |
| Remove debug routes, obsolete legacy mechanisms, and excess permissions | **Yes** | Reduces interaction paths without losing needed functionality |

Simplicity must be evaluated **across the entire system**, not merely by lines of code. A `return true` function is the shortest possible, yet could be the worst security mechanism.

## 3. Types of Complexity That Make Security Error-Prone

### 3.1. Complexity from Multiple Places Independently Deciding Permissions

If the UI, API, worker, and file download service each interpret permissions differently, the system can develop inconsistencies:

- The UI hides the export grades button, yet the API still allows it.
- The job-creation API checks permissions, while the worker trusts `tenantId` sent by the client.
- The file download API fails to recheck permissions when a user's assignment is revoked.

**Remediation:** unify the permission model and place enforcement points at **every necessary access path**. Do not confuse "one policy definition" with "checking literally once."

### 3.2. Complexity from Ad-Hoc Growth of Roles and Exceptions

As new needs arise, teams create `teacherPlus`, `teacherPlusTemp`, `adminReadOnlyExceptA`, or hardcode special user lists. Combinations grow, rules overlap, and determining effective permissions becomes difficult.

**Remediation:** name permissions by action, model relationships between principals and resources, and separate business conditions from role types. Keep only genuinely approved exceptions and define expiration times.

### 3.3. Complexity from Many Hidden Toggle Flags

Flags like `legacyMode`, `skipAuth`, `allowOnError`, and `temporaryAdmin` can alter security properties without clarity on who may enable them. A flag meant solely for testing can make it into production.

**Remediation:** eliminate unnecessary bypass paths; control configuration at build/deployment time; never let clients toggle flags affecting authorization decisions.

### 3.4. Complexity from Error Paths Diverging from Normal Paths

When a dependency times out, the system may read stale permission caches, use a default tenant, switch storage backends, or skip checks. If each place has its own fallback, reviewers struggle to know which invariants still hold.

**Remediation:** explicitly define `ALLOW`, `DENY`, and `UNAVAILABLE` behavior; specify which functionality may run in degraded mode and never grant permissions when evidence is missing.

### 3.5. Complexity from Integrations and Custom-Built Mechanisms

A custom-designed token scheme, homegrown signature checker, or non-standard encryption mechanism can be harder to verify than a well-evaluated trusted library. Multiple variants of the same protocol also raise maintenance overhead.

**Remediation:** use maintained standards and libraries suited to the context; configure properly, test properly, and keep only necessary modes. Never assume a popular library is automatically secure if misused.

## 4. Start from Security Invariants, Not Lines of Code

Before simplifying, write down what must never change. For a multi-tenant learning platform:

1. Only subjects with valid permissions may view, export, or edit data for the **exact resource and tenant**.
2. Read, export, edit, and admin capabilities are distinct and do not imply one another.
3. An existing ID, URL, or job does not by itself prove access permission.
4. When permissions cannot be verified, sensitive operations must not default to allow.
5. Workers and service accounts hold only permissions needed for their task and cannot self-escalate.
6. Sensitive files do not become public simply by passing through an alternate processing path or fallback.

If a "simplification" violates any of these, it is **stripping controls**, not applying economy of mechanism.

### Protection Requirements Matrix

| Principal | Action | Resource | Expected Outcome |
| --- | --- | --- | --- |
| Learner | View own published grades | Own record | ALLOW |
| Learner | View entire class gradebook | Any class | DENY |
| Instructor A | Export gradebook for assigned class X | Class X in tenant A | ALLOW |
| Instructor A | Export unassigned class Y | Class Y, same tenant | DENY |
| Instructor A | Export tenant B gradebook | Class in tenant B | DENY |
| Report export worker | Read data required for verified job | Valid job scope | ALLOW within scope |
| Report export worker | Edit grades or manage IAM | Any data/user | DENY |

This matrix bounds the cases a policy must describe and clarifies required test cases. You do not need a new exception per user; you can use the **user–class relationship** and well-defined actions.

## 5. Designing an Understandable Policy and Consistent Enforcement Path

### 5.1. Distinguish Where Decisions Are Made from Where Requests Are Blocked

There are two responsibilities:

- **Policy Decision Point (PDP):** evaluates identity, action, resource, and context to return a decision.
- **Policy Enforcement Point (PEP):** blocks or allows the operation according to that decision at the actual access point.

A policy centralized in **semantics** can be enforced at multiple points: grade-viewing API, job-creation API, report-download API, worker, and data layer. That avoids having every component invent its own permission version.

```mermaid
flowchart LR
    UI["Client"] --> A["API: enforcement"]
    A --> P["Policy decision: actor + action + resource + context"]
    A --> Q[("Scoped job queue")]
    Q --> W["Worker: job enforcement"]
    W --> P
    W --> D[("Tenant-scoped data")]
    UI --> T["Download API: enforcement"]
    T --> P
    T --> O[("Private report store")]
```

Do not interpret this diagram as requiring a network call to a policy service on every request. A small system can use an in-app policy library; a large system may choose a separate component. **The criteria are consistency, testability, safe error handling, and suitability for availability requirements.**

### 5.2. A Clear Decision Contract

Example contract:

```text
Input:
  subject: authenticated identity
  action: action name from defined catalog
  resource: object retrieved from trusted source
  context: tenant, assignment, business state, time

Output:
  ALLOW: sufficient evidence and policy permits
  DENY: policy denies
  UNAVAILABLE: decision could not be verified

Enforcement:
  Only ALLOW executes the sensitive operation.
```

This eliminates using `null`, `undefined`, or an ambiguous exception as another way of saying "allowed." Separating `DENY` from `UNAVAILABLE` also helps operations diagnose root causes without altering the security boundary.

## 6. TypeScript Example: Before and After Simplification

### 6.1. Error-Prone Authorization Check Path

```ts
// ANTI-PATTERN: fields and permissions are not properly verified.
async function unsafeCanExport(req: Request): Promise<boolean> {
  if (req.user?.role === "admin") return true;
  if (req.query.override === "yes") return true;
  if (req.user?.role === "teacher") {
    return req.body.tenantId === req.user.tenantId;
  }
  try {
    return await legacyPolicy.check(req.user, req.params.courseId);
  } catch {
    return true; // timeout turns into permission
  }
}
```

This anti-pattern has multiple independent flaws: using a global role to bypass per-resource checks, trusting a client-sent flag, trusting `tenantId` in the body, and treating a check failure as permission. It is short yet **hard to reason about correctly** because branches do not follow a shared invariant.

### 6.2. Check Flow with Clear Data Sources and Decision States

```ts
// Pseudocode: not a complete application.
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

async function exportGrades(req: Request, res: Response) {
  const actor = requireAuthenticatedPrincipal(req);
  if (!actor) return res.sendStatus(401);

  // Resource is looked up within the authenticated tenant.
  const course = await courses.findInTenant(
    actor.tenantId,
    req.params.courseId
  );
  if (!course) return res.sendStatus(404);

  const decision: Decision = await policy.evaluate({
    subjectId: actor.id,
    tenantId: actor.tenantId,
    action: "grades.export",
    resourceType: "course",
    resourceId: course.id
  });

  if (decision === "DENY") return res.sendStatus(403);
  if (decision !== "ALLOW") return res.sendStatus(503);

  const job = await jobs.create({
    requestedBy: actor.id,
    tenantId: actor.tenantId,
    courseId: course.id
  });
  return res.status(202).json({ jobId: job.id });
}
```

In a real system, resource lookup failures and `policy.evaluate` exceptions must also resolve to a non-granting state rather than allowing exceptions to lead down a path that continues execution. The example assumes the policy component normalizes errors to `UNAVAILABLE`. You must further verify job persistence and enqueuing, duplicate job handling, worker permission limits, and re-checking at the download path.

**Semantic simplicity** lies in:

1. Permissions are queried in the same `actor–action–resource–context` form.
2. There are no client-controlled bypass flags.
3. Tenant comes from trusted context; no fallback tenant is guessed.
4. Only `ALLOW` opens the report-creation path.
5. Class conditions and teaching assignments belong to a single testable policy rather than duplicated `if` statements.

### 6.3. Avoid Turning a "Unified Policy" into a Blind Spot

If an API calls `policy.evaluate` yet forgets to pass assignment status or resource ID, the policy can still evaluate wrongly. If the download API skips calling the authorization check, a correct policy will not help. Therefore, input contracts, integration tests, and access-path reviews are essential.

A centralized policy service can also become a **single point of failure**. Design for availability, timeouts, monitoring, evidenced contingency plans, and fail-secure states; never solve availability with `catch { return true; }`.

## 7. Simplifying Permissions Without Widening Them

### 7.1. Do Not Create a Role for Every Exception

Suppose an organization has 100 classes and 60 instructors. Creating separate roles for every person–class pair produces an unmanageable policy count. Instead, use:

```text
role = TEACHER
AND action = grades.export
AND teacher is assigned to resource.courseId
AND principal.tenantId = resource.tenantId
```

This is an easily explainable rule. Relationships live in an authoritative source, and when assignments change, permissions update accordingly. Fewer roles is not inherently better; what matters is **not creating overly broad roles or opaque exceptions**.

### 7.2. Split Permissions by Action

Instead of `grades.all`, use `grades.viewOwn`, `grades.viewClass`, `grades.export`, `grades.edit`, and `grades.approve`. Each action has a single meaning and clear resource bounds.

However, do not create thousands of near-identical permissions without business value. Choose a granularity that can be explained, operated, and tested.

### 7.3. Temporary Permissions Must Have a Simple Expiration Path

Access granted for incident support should have an owner, expiration, and revocation mechanism. Avoid special "temporarily enabled" flags that nobody knows are still active. If break-glass is needed, design a separate mechanism with strong authentication, scoped limits, and auditing; do not mix it with everyday permissions.

## 8. Do Simplicity and Defense in Depth Conflict?

**Not necessarily.** Economy of mechanism avoids needless complexity; defense in depth places multiple layers with independent protective value. The two principles can complement one another.

For example, with gradebook data:

| Protection Layer | Role | Why It Is Not Pointless Duplication |
| --- | --- | --- |
| API checks class permission | Prevents users from requesting out-of-scope resources | Enforces business policy at entry point |
| Queries always bind tenant | Limits blast radius if an API path checks wrongly | Constrains data at storage boundary |
| Worker uses read-only account | Prevents worker from altering grades or granting permissions | Reduces blast radius if background component is compromised |
| Private file store | Prevents direct access via public URL | Protects access paths outside job-creation API |
| Monitor anomalous export requests | Detects abuse slipping past preventive layers | Supports response; does not replace permission checks |

Avoid two filters that merely copy the same flawed assumption—such as both reading an unverified `tenantId` from the client. An additional layer is only valuable when it **mitigates a specific failure or abuse scenario**.

**Practical rule:** reduce the number of **ways a policy is interpreted**, not necessarily the number of **points where controls are enforced**.

## 9. Keeping Things Simple During Errors and Operations

A security mechanism is verifiable when its failure states are unambiguous:

| Scenario | Required Response | What to Avoid |
| --- | --- | --- |
| Caller cannot be authenticated | Do not create a privileged identity | Assuming logged in because a header is present |
| Resource not found in tenant | Do not return data | Searching globally to "retry" |
| Policy service timeout | Do not execute sensitive action | Treating timeout as `ALLOW` |
| Missing role/action configuration | Deny by default, log configuration error | Assigning `admin` or broad role as default |
| Permission cache expired | Evaluate per freshness and revocation policy | Extending `ALLOW` indefinitely |
| Job missing resource scope | Reject/quarantine job before reading data | Worker using global rights and guessing tenant |
| Private file store fails | Do not substitute a public download path | "Temporarily opening" the bucket to serve users |

Operationally, a simple policy also requires **an owner, change process, and version control**. If the team must edit permissions manually in production and maintain undocumented rules, the architecture remains complex even if the code is short.

### Avoiding Mechanism Overload During Incidents

A centralized policy service may need multiple instances, monitoring, and recovery plans. Adding redundancy is reasonable when it lowers unavailability risk; however, every fallback path must uphold invariants and have dedicated tests. There is no security benefit in adding fallback branches nobody understands or can failure-test.

## 10. Case Study: Simplifying a Multi-Tenant Report Export Flow

### 10.1. Initial Design

The learning platform implemented:

- `POST /courses/:id/exports` checks a generic role.
- `GET /exports/:id/download` trusts anyone holding `jobId` to download.
- Worker reads `tenantId` from payload and connects to DB with a high-privilege account.
- Three exception tables handle "special admin" requests.
- When the policy service fails, the API uses an unbounded-TTL cache.

The team hit a bug: an instructor no longer assigned to a class could still download a previously generated report. A quick fix added a condition to the download endpoint, yet the new condition differed from the rule in the job-creation API.

### 10.2. Proposed Design

1. Define **a clear set of business permissions**: `grades.export`, `grades.download`, `grades.view`, `grades.edit`.
2. Use a single `principal–action–resource–tenant–relation` policy model where class assignments come from an authoritative source.
3. Every API that reads or creates rights on reports enforces the policy on the exact resource.
4. Jobs store server-determined `requestedBy`, `courseId`, and `tenantId`; the worker verifies the job and scopes queries accordingly.
5. The worker has its own identity with minimal DB/storage privileges; it cannot alter grades or make buckets public.
6. Remove bypass flags and unbounded `ALLOW` caching; if caching is needed, design explicit TTL, scope, and revocation policies.
7. Truly necessary administrative exceptions are modeled as separate scoped permissions with expiration, auditing, and owners.

```mermaid
sequenceDiagram
    participant U as Instructor
    participant A as Job Creation API
    participant P as Permission Policy
    participant W as Worker
    participant T as Download API
    U->>A: Request export for class X
    A->>P: export(actor, X, tenant)
    P-->>A: ALLOW / DENY / UNAVAILABLE
    A-->>U: Return jobId only on ALLOW
    A->>W: Job with verified scope
    W->>P: Verify request if policy requires re-check
    Note over W: Read only in scope, write private file
    U->>T: Download jobId
    T->>P: download(actor, job, source data)
    P-->>T: Current decision
    T-->>U: File or denial
```

This is a **design-intent diagram**. The download API, worker, and policy must be implemented with appropriate verification and error handling; a job ID is not by itself a download license. Whether to re-verify before the worker builds the report must align with permission revocation policies and business consistency requirements.

### 10.3. What Was Simplified

| Before | After | What Improved |
| --- | --- | --- |
| Multiple places inferring roles and tenants | One decision contract by resource/tenant | Fewer conflicting rules |
| `jobId` substituted for download permission | Download path evaluates permission on job/source data | Easier to state invariants |
| Worker trusted arbitrary payload | Job bound to scope; narrow worker privileges | Reduced state and blast radius on failure |
| Many flags and unbounded exception tables | Exceptions have owner, expiration, and specific conditions | Easier to review and revoke |
| Timeout led to stale `ALLOW` forever | `UNAVAILABLE` has deterministic behavior | Avoids opening permissions on error |

**Trade-off:** a unified policy may require updating multiple endpoints and investing in testing/observability; a centralized policy service needs availability engineering. That is a reasonable cost if it lowers inconsistent authorization risks, and must be documented in an architecture decision.

## 11. Safe Step-by-Step Simplification

Do not replace all permission logic at once without equivalence evidence. A transition process can include:

1. **Inventory existing behavior:** endpoints, workers, roles, bypass branches, caches, fallbacks, and download paths. Document which paths are actually used.
2. **Define target behavior:** based on the business matrix and security invariants, without assuming all legacy behavior is right.
3. **Create a unified policy model:** name actions, resources, tenants, relationships, and failure outcomes.
4. **Write parallel tests:** allow cases, deny cases, cross-tenant, permission revocation, and dependency failures.
5. **Migrate execution paths incrementally:** job-creation endpoint, worker, download API, batch/export jobs, and admin tools.
6. **Compare old/new decisions in a controlled environment:** surface discrepancies; investigate before switching live enforcement.
7. **Remove legacy paths and bypass flags:** avoid leaving two mechanisms running indefinitely "just in case."
8. **Verify effective permissions post-deployment:** including IAM, databases, file stores, tokens/caches, and environment configs.

### Do Not Use Shadow Mode to Open Permissions

You can log results from the new policy mechanism in test or observation mode to compare against the old path. However, handle sensitive data safely and **never let a weaker mechanism make access decisions merely because migration is underway**. Discrepancies must have an assigned owner to explain them.

### Separate Logic Bugs from Valid Changes

If the old mechanism allowed an instructor to export an unassigned class and the new mechanism denies it, that may be **fixing a vulnerability**, not a feature regression. Conversely, if the new mechanism denies all legitimate instructors, review the permission matrix. Evaluate every difference against approved business requirements.

## 12. Verification: Is the Mechanism Truly Simple and Correct?

### 12.1. Testing Invariants Across Every Access Path

| Test Case | Expected Result |
| --- | --- |
| Instructor exports assigned class | ALLOW; job bound to correct tenant/class |
| Instructor changes `courseId` to another class in same tenant | DENY; no job created |
| Instructor in tenant A uses class ID from tenant B | No tenant B data read or exported |
| Learner calls report export API | DENY, even when UI hides the button |
| User knows another user's `jobId` | Cannot download file or view data |
| User loses permission after job is created | Download behavior matches active revocation policy |
| Worker attempts to edit grades or grant permissions | Denied at actual DB/IAM layer |
| Permission service times out or returns malformed data | No job created and no sensitive data returned |
| Resource has no rule or unknown role | Deny by default |
| Legacy endpoint, batch job, or internal tool | Cannot bypass policy on the same resource |

**Important:** every denial case must inspect **side effects**, not just HTTP status. An API returning `403` after already creating a report or emitting a data-bearing event is a failure.

### 12.2. Table-Driven Decision Testing

```ts
// Policy test pseudocode; fixtures represent real relationships.
const cases = [
  { actor: "teacherA", action: "grades.export", course: "A-X", expected: "ALLOW" },
  { actor: "teacherA", action: "grades.export", course: "A-Y", expected: "DENY" },
  { actor: "teacherA", action: "grades.export", course: "B-Z", expected: "DENY" },
  { actor: "studentA", action: "grades.export", course: "A-X", expected: "DENY" },
  { actor: "teacherA", action: "grades.edit", course: "A-X", expected: "DENY" }
];

for (const c of cases) {
  it("evaluates policy accurately for each defined combination", async () => {
    const actual = await evaluateScenario(c.actor, c.action, c.course);
    expect(actual).toBe(c.expected);
  });
}
```

Table-driven tests keep policies readable with low duplication, yet do not replace API/worker integration tests or verifying actual permissions in infrastructure. For complex permission outcomes, expand tests for assignment states, expired sessions, and data conditions.

### 12.3. Testing Failure States and Fallback Paths

Test `timeout`, `500`, `null`, missing config, expired cache, stale jobs, and revoked permissions. When an approved fallback path exists, verify it remains properly scoped/TTL-bounded; never treat unbounded cached results as valid permission proof.

### 12.4. Verifying at Trust Boundaries

Policy functional tests will not catch all misconfigurations in buckets, IAM, or databases. Effective permissions must be tested using the appropriate workload identity in staging and verified at production entry points per authorized procedures.

## 13. Measuring Complexity to Inform Decisions, Not Chase Vanity Numbers

Several indicators help teams spot mechanisms becoming hard to manage:

| Indicator | Sign to Re-evaluate | Limitation of the Indicator |
| --- | --- | --- |
| Number of places implementing custom permission logic | Each endpoint defines different rules | Multiple PEPs can be valid if sharing policy semantics |
| Number of bypass flags and exceptions | `skipAuth`, `allowOnError`, special permission lists exist | A necessary exception can be valid if properly managed |
| Number of overlapping roles and policies | Hard to explain an account's effective permissions | Multiple roles can be reasonable in complex business domains |
| Number of permission-related fallback paths | Permissions shift by timeout, cache, and secondary data sources | Necessary redundancy must still be designed and tested |
| Time to answer "why was this allowed?" | Cannot trace from permission to resource | Time depends on tooling and team familiarity |
| Test coverage of invariants | Missing cross-tenant, revocation, or download path tests | High coverage does not prove correctness if tests are shallow |
| Excess workload permissions | Services have `*` or overly strong shared accounts | Reading policy alone may not reflect effective permissions |

A good design is one where reviewers can answer: **why is it allowed, why is it denied, what happens on failure, and where is the verification evidence?** If answering requires tracing many branches and unowned exceptions, that is a signal to simplify.

## 14. Common Mistakes

**"A simple mechanism means authentication only."** Successful login does not prove the caller is authorized for a resource. Dropping authorization to cut code increases risk.

**"Lumping everything into an admin role is easier to manage."** This breaks least privilege, widens impact if an account is compromised, and hides real access needs.

**"Checking permissions once at the gateway is enough."** A gateway can authenticate and enforce general controls, yet does not always know class ownership, submission state, or per-record permissions; business APIs must still enforce appropriately.

**"Having a policy service is enough."** If workers, file downloads, or legacy APIs can bypass the PEP, a correct policy still fails to prevent unauthorized access.

**"Multiple protection layers are needless complexity."** Different layers mitigate independent risks. Remove pointless duplication, not valuable defense in depth.

**"Using a standard library is automatically safe."** Libraries must be configured properly, updated, scoped, and tested. Simplifying integration does not excuse ignoring the security contract.

**"Allowing when the policy fails keeps the system more stable."** That is fail-open and can break access control. Address availability of the permission component without granting wrong access.

**"Deleting every exception is always better."** Legitimate exceptions exist, such as emergency support or legal requirements. Model them transparently with limits and audits rather than hiding them in unmanaged flags.

## 15. Hands-On Exercise: Evaluating an Exception-Heavy Authorization Mechanism

**Context:** A platform has a submission download API, a grade export API, and a grading webhook. The team proposes:

```text
If role == admin: allow everything.
If role == teacher and courseId matches tenantId in request: allow.
If request has header X-Internal: skip permission check.
If policy service errors: use latest ALLOW in cache, no time limit.
If caller is worker: trust all courseId and tenantId from job.
If using /download-legacy path: only require jobId.
```

**Tasks:**

1. Find at least five assumptions or exceptions that make the mechanism hard to verify.
2. Rewrite permission invariants for `grades.export` and `submission.download`.
3. Propose a shared policy contract and identify mandatory enforcement points.
4. Identify defense-in-depth layers that must be kept, even if simplified.
5. Write six test cases, including cross-tenant, revoked permission, and dependency failure scenarios.

### Reference Solution Guide

**Points to remove or fix:** unbounded global admin role, trusting client-sent `tenantId`, spoofable `X-Internal` header, infinite `ALLOW` cache, worker trusting unverified payloads, and legacy path skipping download permissions. All create inconsistent meanings of "allowed."

**Invariants:** class data may be exported only with `grades.export` permission on a class in the right tenant with a valid assignment; submissions may be downloaded only while `submission.download` on the specific resource remains valid. Admin or special support access must have explicit scopes and conditions.

**Shared contract:** evaluate `subject–action–resource–context` from trusted sources; return `ALLOW/DENY/UNAVAILABLE`; only `ALLOW` performs sensitive operations. Enforcement points include the export API, download API, remaining legacy APIs, worker, and data/storage permissions.

**Keep useful layers:** tenant-scoped queries, private buckets, narrow-privilege workers, webhook source verification, and anomalous access monitoring. These serve complementary functions rather than arbitrary copies of one `if`.

**Tests:** instructor exports own class; instructor exporting another class in same tenant is denied; user in tenant A cannot download tenant B resources; request adding `X-Internal` header does not escalate privileges; revoked permission results in denial per policy; policy timeout neither creates jobs nor serves data. Add tests for the legacy path and rejecting worker grade edits.

## 16. Security Mechanism Review Checklist

- [ ] Does the mechanism have clear protection goals and invariants, rather than just "less code"?
- [ ] Are decision inputs taken from trusted sources, not client-asserted fields?
- [ ] Are actions, resources, tenants, relationships, and states represented consistently?
- [ ] Is there one shared policy interpretation across every path to the same asset type?
- [ ] Does every API, worker, file download, and integration path have an appropriate control enforcement point?
- [ ] Are permissions bounded by action, resource, time, and environment?
- [ ] Do `ALLOW`, `DENY`, and `UNAVAILABLE` decisions have distinct semantics and safe error handling?
- [ ] Are there bypass flags, exception roles, or unbounded caches that must be removed or explicitly governed?
- [ ] Have maintained standards/libraries been preferred over custom-built sensitive mechanisms?
- [ ] Do remaining defense layers provide independent value rather than repeating the same flawed assumption?
- [ ] Are there tests for allow/deny, cross-tenant, revocation, dependency failure, and side effects?
- [ ] Have effective permissions at DB/IAM/file stores and deployment configs been verified?
- [ ] Does every valid exception have an owner, rationale, expiration, and review trigger?
- [ ] Do simplification decisions document trade-offs, residual risks, and transition plans?

## 17. Key Takeaways

**Keeping security mechanisms simple** means reducing unnecessary branching, duplication, and exceptions so systems are easier to **understand, enforce, test, and maintain**. Simplicity must start from inviolable invariants, then use consistent policies, trusted data sources, clear failure states, and least privilege at the right boundaries. Never sacrifice authorization or defense in depth to shorten code. A sound design lets the team accurately answer **who may do what, on which resource, why it is allowed, what happens on failure, and where the verification evidence resides** before deploying to production.
