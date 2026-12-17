# Evaluating Design Reviewability Under Economy of Mechanism

A design with many security layers, services, and documents is not necessarily easy to verify as secure. If reviewers cannot determine **who is allowed to do what, which boundaries data crosses, what happens when a component fails, and which mechanism prevents privilege bypass**, the design still carries major risk regardless of modern tooling.

**Economy of Mechanism** is the principle of designing security mechanisms that are **simple and small enough to understand, evaluate, test, and maintain**. "Simple" here does not mean dropping necessary controls; the goal is avoiding needless branches and states, clarifying responsibilities, reducing hidden dependencies, and keeping security decision logic within a verifiable scope.

In the **Secure Design Principles** module, **"Evaluating Design Reviewability"** helps engineering teams inspect architectures *before implementation*, combining **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, identifying **trust boundaries**, and **reducing the attack surface**. The desired outcome is not a rubber-stamped "looked at" review, but **evidence showing that security invariants, permissions, data flows, and failure cases are understood and testable**.

## 1. What Does "Reviewable" Mean?

**Reviewability** is the degree to which qualified engineers with adequate context can **understand, trace, and verify** how a design meets critical requirements, spot unintended paths, and assess impact when the system changes.

For an architecture, reviewers should be able to answer:

1. **Which assets need protection?** E.g., customer data, signing keys, admin rights, payments.
2. **Who are the users or actors?** Individual identities, services, workers, third parties, administrators.
3. **Which policy governs actions?** Subject, permission, action, resource, tenant, conditions, and timing.
4. **Which enforcement point checks the policy?** Gateway, backend, policy engine, database, or a clearly defined combination.
5. **Which data is trusted and why?** Client input versus verified session information and authoritative reference data.
6. **What happens on failure?** Timeouts, misconfiguration, missing data, concurrent requests, worker retries, stale cache.
7. **Are there alternate paths?** Batch jobs, CLIs, admin paths, SDKs, direct database access, webhooks.
8. **Where is the verification evidence?** Requirements, diagrams, contracts, tests, monitoring, ADRs, owners, and accountable parties.

A highly reviewable design **does not have to be short**, yet can point the questions above to **clear, well-structured explanations**, avoiding guesswork across dozens of files or "knowledge remembered by only one person."

### Distinguishing Three Concepts

| Concept | Focus | What Cannot Be Inferred |
| --- | --- | --- |
| **Simplicity** | Fewer unnecessary mechanisms, branches, and states | Fewer lines of code do not prove strong security |
| **Reviewability** | Reviewers can find, understand, and inspect decisions and invariants | Clean documentation does not prove code obeys docs |
| **Verifiability / Testability** | Properties can be proven via tests, analysis, or operational evidence | Passing tests do not prove no unconsidered attack paths remain |

Reviewability **facilitates building confidence**, not an absolute guarantee of zero vulnerabilities. Evaluate **designs on paper** alongside **implementations, configurations, and effective permissions** whenever available.

## 2. Why Does Complexity Make Reviews Hard and Let Bugs Slip Through?

Complexity takes many forms beyond lines of code.

| Complexity Type | Signs | Security Risk and Review Difficulty |
| --- | --- | --- |
| **Conditional branching** | Many feature flags, fallbacks, exception cases, interwoven policies | Hard to prove all branches deny when permission is absent |
| **State** | Many job, cache, session, approval states and transitions | Easy for unintended state transition paths to emerge |
| **Distributed decisions** | Half checked in UI, part in gateway, API, and worker | Reviewers cannot tell final blocking points or bypass routes |
| **Hidden dependencies** | Env configs, globals, headers, shared libraries, cloud IAM | Code review fails to show effective permissions or trusted data sources |
| **Format diversity** | Multiple parsers/serializers and compatibility modes | Same input can be interpreted differently |
| **Asynchrony** | Queues, retries, schedulers, callbacks, eventual consistency | Hard to trace permissions under delayed execution or out-of-order events |
| **Overly broad permissions** | One account can read/write/administer many resources | Blast radius on failure is unclear or massive |
| **Opaque abstractions** | Frameworks "auto-granting" permissions; hard-to-trace decorators/middlewares | Unclear whether default is deny or allow and which routes fall outside |

Multiple security layers sometimes **increase** component count while **reducing** risk—such as API object-level authorization paired with independent tenant bounds at the DB. During review, do not strip protection layers merely to make diagrams look simpler. Evaluate **which failure each layer mitigates**, its independence, and mechanism transparency.

### Example of False Simplicity

```ts
// Short, yet cannot be considered a secure design.
async function allowAction(request: Request) {
  try {
    return await checkAccessFromAnySource(request);
  } catch {
    return true; // When the mechanism fails, opens all permissions.
  }
}
```

A four-line function is not easy to review merely for being brief; it conceals the **policy source**, permission scope, and a **fail-open** choice. A longer interface with explicit input/output contracts, clear failure states, and negative branch tests is usually **far easier to verify**.

## 3. Locate the "Security Core" Requiring Deep Review

The **Trusted Computing Base (TCB)** is the set of components whose **correct behavior** determines system security. In a business system, the TCB can include identity verification, policy engine, permission enforcement, tenant-scoping logic, key management, infrastructure permission configuration, and critical state-transition mechanisms.

**Economy of mechanism aims** to keep security decision mechanisms simple, focused at the right points, and **visible during review**. That does not mean collapsing everything into one service, but limiting the assumptions, privileges, and paths that must simultaneously hold to preserve security.

### TCB and Trust Boundary Map

Example of a multi-tenant reporting application:

```mermaid
flowchart TD
    U["Client / untrusted data"] --> API["API: authenticate and check permissions"]
    API --> ID["Trusted identity source"]
    API --> POL["Policy decision engine"]
    API --> DB["Data store: tenant scoped"]
    API --> Q["Queue: scoped jobs"]
    Q --> W["Worker: verify job / permissions"]
    W --> DB
    W --> STORE["Object storage: narrow permissions"]
    API --> AUDIT["Auditing and monitoring"]
    W --> AUDIT
```

Diagrams are only a starting point. Reviews must interrogate **security-relevant arrows**:

- Can the client pick `tenantId` itself, or is tenant taken from a verified session?
- Does the API trust an `isAdmin` value sent by the UI?
- Can the worker read all tenants or only task scope?
- Can the queue accept messages from sources outside the API?
- Does the DB layer enforce tenant isolation independently of API filters?
- Who can edit policies, alter worker configs, or disable auditing?

To stay reviewable, maintain a **short map per sensitive business path**, recording: entry point, trusted data sources, authorization decision, consequences, side-effect write points, and fail-secure behavior.

### Do Not Confuse "Fewer Components" with "Small TCB"

A 10,000-line monolith using a DB superuser account may have fewer boxes on a diagram yet a massive effective TCB: any bug anywhere in the monolith can compromise data permissions. Conversely, isolating an untrusted parser into a low-privilege worker adds a box while **shrinking which components can touch sensitive data**.

What must shrink is **the logic and privilege that must be trusted completely**, not merely service count.

## 4. Criteria for Assessing Design Reviewability

A reviewable design demonstrates these qualities:

| Criterion | Quick Check Question | Expected Evidence |
| --- | --- | --- |
| **Clear scope** | Are features, resource types, actors, and out-of-scope scenarios clear? | Goals, scope boundaries, use case descriptions |
| **Explicit security invariants** | What must **never be allowed to happen**? | Testable security requirements |
| **Visible trust boundaries** | Where does untrusted data turn into trusted decisions? | Data flow / trust-boundary diagrams |
| **Clear decision and enforcement points** | Where are permissions decided and who enforces results? | AuthN/AuthZ contracts and PEP/PDP mapping |
| **Deterministic defaults and errors** | Where do missing data, timeouts, or odd responses route? | `Permit/Deny/Indeterminate` and error matrix |
| **Bounded state count** | Are there hidden transitions, compatibility modes, or redundant options? | State machine / transition table |
| **Owned dependencies** | Who owns policy, cache, queue, secrets, IAM, and parsers? | Dependency/owner list, clear contracts |
| **Bounded privileges** | Do components hold more permissions than their actual tasks require? | Action/resource/tenant/time matrix |
| **Verification evidence** | Are failure/edge cases, bypass paths, and side effects covered? | Negative tests, fault injection, acceptance criteria |
| **Traceable changes** | Can reviewers tell why an option was chosen and impact of edits? | ADRs, versioned policies, requirement links |

Ten separate documents are unnecessary. One concise architecture doc with diagrams, responsibility tables, security requirements, and links to tests can be **far more reviewable** than lengthy disconnected docs. The goal is reducing **information requiring guesswork**, not cutting helpful explanations.

## 5. Signs a Review Cannot Reach a Conclusion

- Permissions are described as "handled automatically by the framework" without naming which endpoints/workers are actually protected.
- No list of execution paths; only a happy-path diagram is shown, omitting background jobs and admin access.
- A policy result might return `true`, `false`, `null`, throw an exception, or return an object with `allowed`, with no contract for abnormal branches.
- A feature flag can skip authorization, yet nobody knows who can toggle it or when it expires.
- Service accounts have `*` "to avoid errors," and reviewers are not given effective permissions.
- Multiple fallback parsers or permission sources exist; "try the next one on error" without designating trusted sources.
- Reviewers approved an early design doc, yet the final deployment changed logic/config without reconciliation evidence.
- Tests cover happy paths only; failing to prove timeouts, stale caches, cross-tenant resources, retry loops, or errors after side effects.

When these signs appear, rather than merely asking for "more explanation," demand **concrete verification artifacts**: data-path diagrams, error-return contracts, permission matrices, fault-injection tests, or diffs against ADRs.

## 6. End-to-End Scenario: Reviewing Multi-Tenant Report Exports

A SaaS platform serves organizations A and B. Users may view reports matching their role, organization, and classification level. Clicking "Export report" makes the API create a job; a worker reads data, builds a file, and returns a time-limited download link.

### 6.1. Option A: Short Logic Yet Distributed and Hard to Review

The initial design states:

1. Frontend hides the export button if `user.canExport` is false.
2. Gateway checks tokens if the route attaches `auth` middleware.
3. API tries calling the authorization service; on timeout, reads `lastPermission` from cache.
4. Some jobs take `tenantId` from the request, others from tokens or worker config.
5. Worker uses a global data account, reads queue payloads, exports files, and stores them in a bucket.
6. Another route generates presigned URLs given `fileKey`, with a legacy-client compatibility branch.
7. When export fails, the worker retries in `skipAuthorization` mode to "get the job done."

It appears multi-layered, yet reviewers struggle to answer **where permissions are verified**, **which tenant is authoritative**, **whether stale cache opens access**, **whether the compatibility branch bypasses checks**, and **whether failed tasks still emit files**.

Specifically, **having middleware and an authorization service does not replace verifying every execution path**. If the file-download route lacks proper authorization, users can still access outputs they are no longer allowed to see.

### 6.2. Option B: Clear Responsibilities, Fewer Implicit Decisions

The team proposes a path with explicit contracts:

```mermaid
flowchart TD
    USER["Client / untrusted request"] --> ID["Verify session"]
    ID --> BOUND["Fetch resource and tenant<br/>from trusted source"]
    BOUND --> AUTH["Authorize report.export<br/>Permit / Deny / Indeterminate"]
    AUTH -->|"Valid Permit"| JOB["Create job with explicit<br/>scope and state"]
    AUTH -->|"Deny or unverifiable"| REJECT["Deny; create no export"]
    JOB --> QUEUE["Queue / worker"]
    QUEUE --> CHECK["Re-verify job, permissions,<br/>state, and scope"]
    CHECK -->|"Valid"| DB["Read right-tenant data"]
    CHECK -->|"Invalid"| HOLD["Halt or quarantine"]
    DB --> STORE["Save output to private zone"]
    STORE --> LINK["Check file download permission"]
    LINK --> USER
```

Option B **does not necessarily have fewer components**, yet reviewers can follow one clear business path, inspect every boundary, and verify protective conditions. `unknown` is never interpreted as `allow`; worker permissions and scope are modeled separately.

### 6.3. Write Security Invariants Before Evaluating Architecture

| ID | Invariant / Security Requirement | Verification Evidence |
| --- | --- | --- |
| RV-01 | Cannot export another tenant's report by swapping IDs or tenant in requests | Cross-tenant tests across API, worker, and download paths |
| RV-02 | Only a valid `Permit` for `report.export` creates an executable job | Tests for Deny, NotApplicable, Indeterminate, timeout, unexpected values |
| RV-03 | Jobs bind to subject, tenant, report, version/snapshot, and purpose | Inspect job contract and test forged/stale payloads |
| RV-04 | Workers lack read/write/delete access outside task scope | IAM/DB permission matrix and denied-privilege tests |
| RV-05 | When permission is revoked before execution/download, handle per published policy | Revocation, cache, and output-lifecycle tests |
| RV-06 | Never emit unverified files or act when authorization fails | Side-effect tests across DB, queue, and object storage |
| RV-07 | All file-download paths enforce identical data protections | Tests for expired links, wrong users, wrong resources, and legacy routes |

This is a **reviewable contract**, not merely a checklist of "has auth," "has queue," "has logging." Reviewers can point to each step and demand **specific tests or designs** proving the invariant.

## 7. Reviewable Code: Clear Contracts, Failures Never Become Permission

To keep security logic compact and inspectable, separate **authentication**, **authorization evaluation**, **state transitions**, and **side effects**. The pseudocode below illustrates the API decision point.

```ts
type PolicyDecision =
  | { kind: "permit"; policyVersion: string }
  | { kind: "deny"; reasonCode: string }
  | { kind: "not_applicable" }
  | { kind: "indeterminate"; errorCode: string };

// TypeScript pseudocode; helpers represent assumed interfaces and do not
// cover full DB handling, retries, timeouts, and auditing.
async function requestReportExport(request: Request, reportId: string) {
  const principal = await identity.requireVerifiedSession(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  // Never use browser-asserted tenantId / role as proof.
  const report = await reports.findMetadataInTenant(
    reportId, principal.tenantId
  );
  if (!report) return response(404, { code: "NOT_FOUND" });

  let decision: PolicyDecision;
  try {
    decision = await policy.evaluateWithTimeout({
      subjectId: principal.id,
      tenantId: principal.tenantId,
      action: "report.export",
      resourceId: report.id,
      classification: report.classification
    });
  } catch {
    await audit.recordAuthorizationUnavailable(request.id);
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  switch (decision?.kind) {
    case "permit":
      break;
    case "deny":
    case "not_applicable":
      return response(403, { code: "FORBIDDEN" });
    case "indeterminate":
    default:
      await audit.recordAuthorizationUnavailable(request.id);
      return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  // Only valid Permit proceeds to job creation.
  const job = await jobs.createPendingScopedJob({
    requestedBy: principal.id,
    tenantId: principal.tenantId,
    action: "report.export",
    reportId: report.id,
    reportVersion: report.version,
    policyVersion: decision.policyVersion
  });
  return response(202, { jobId: job.id });
}
```

**Immediately reviewable from the code:**

- Only the `permit` branch creates a job; all other outcomes **do not execute**.
- Tenant identification comes from the verified session, not `request.body.tenantId`.
- The policy contract explicitly captures action, resource, and indeterminate cases.
- The job records a concrete scope instead of pushing raw requests or admin credentials onto the queue.

**What the pseudocode does not yet prove:** whether `requireVerifiedSession` validates sessions properly, whether `findMetadataInTenant` isolates tenants, how audit failures behave, when permissions are locked in, whether the worker re-checks at runtime, and whether files can be served before controls complete. These are **follow-up review questions**, never marked safe merely because the function is readable.

### Contract at the Worker

A reviewable worker needs a clear state chain:

```text
PENDING
  → verify job is in scope, uncancelled, valid version
  → verify enforcement policy at required point
  → read permitted data
  → write output file to private zone
  → mark READY only after file creation and protection succeed

If verification or authorization fails:
  → HOLD / REJECTED
  → emit no download links or data
```

Reviewers need to know **who may change states**, whether retries are idempotent, which states can appear after timeouts, and which permissions must be re-checked at download time. Queue jobs are not authorization proof; service-account privileges never make payloads trustworthy.

## 8. Include Failure Paths in Reviews, Not Happy Paths Alone

Failure paths are often where complexity hides. A reviewable design includes a **failure-behavior table** independent of happy-path diagrams.

| Failure | Safe State | Questions Reviewers Must Verify |
| --- | --- | --- |
| No valid session | Do not execute; require authentication | Do all entry points block unauthenticated callers? |
| PDP timeout or `Indeterminate` | Halt or pause sensitive operation | Are there `allow` fallbacks or stale permission caches? |
| Cross-tenant object | Do not read/write or export data | Where does tenant come from; does DB enforce extra bounds? |
| Queue receives forged or scope-tampered message | Worker rejects job | Are jobs authenticated and from trusted sources? |
| Permission revoked before worker runs | Follow revocation policy; never exceed rights | Is there re-checking or bounded authorization time/scope? |
| File created yet DB status write fails | Never expose publicly; allow cleanup/recovery | Which side effects can occur before failure is reported? |
| Worker retries the same job | Never create extra tasks or out-of-scope files | Are idempotency and intermediate states defined? |
| Stale cache or policy config | Never widen permissions beyond allowed scope | Are versions, TTLs, and invalidations checked? |
| Mandatory audit fails to write | Follow defined audit requirement; never bypass controls | How are mandatory vs. best-effort audits distinguished? |
| Legacy route skips middleware | Still cannot bypass permissions | Have all data-serving paths been inventoried and tested? |

A review stating simply **"on error return HTTP 500"** is inadequate. The system might have already written files, sent messages, or mutated records before returning an error. State explicitly **which side effects may occur, how they are detected, and how they are remediated**.

## 9. A Repeatable Review Process

Reviewability is strong when **someone else can apply the same method and artifacts** to reach similar conclusions, rather than relying entirely on the engineer who wrote the design.

### Step 1: Define Scope, Risk Level, and Exit Criteria

State the feature or change under review, target release, sensitive assets, system boundaries, third-party assumptions, and intentionally out-of-scope areas. Define **required review outcomes**: approve for implementation, request design additions, or block release until a critical requirement is proven.

Do not review an entire vague product in one session; pick a **risky business operation** and trace it end-to-end from request to side effects and recovery paths.

### Step 2: Assemble a Lean, Sufficient "Evidence Pack"

An effective input set usually includes:

1. **Business goals and assets:** which data and actions need protection.
2. **Data flow and trust-boundary diagrams:** who controls inputs, components, and trust sources.
3. **Security invariants:** what must never be allowed to happen.
4. **Actor – action – resource – condition matrix:** permissions for users, services, ops, and pipelines.
5. **State machines and failures:** states, transitions, fail-secure branches, and recovery.
6. **Key contracts:** APIs, policy decisions, job schemas, idempotency, and identity propagation.
7. **Verification evidence:** positive/negative tests, fault injection, effective privilege configs, audits/alerts if available.
8. **Architectural decisions:** alternatives weighed, rationale, trade-offs, and residual risks.

These are **categories of information**, not eight mandatory separate documents. If one diagram or table already covers multiple items cleanly, do not duplicate files just to tick boxes.

### Step 3: Walk Through Actual Data Flows

The designer walks through a sensitive task end-to-end. Reviewers verify in sequence:

- Which inputs may appear and which parser interprets them.
- When identity, tenant, and permissions are verified.
- How long decisions are cached or reused.
- Which system **actually writes data or triggers actions**.
- Whether tasks traverse queues, schedulers, webhooks, or other tools.
- Where outputs are returned or published to users.

Note ambiguities directly on diagrams and contracts. Specifically ask **"is there an alternate direct call path?"** to check for bypasses.

### Step 4: Replace Each Assumption with a Failure Case

Proactively examine non-ideal conditions:

- Policy service unresponsive; tenant attribute missing; user changes role.
- Two requests modify a resource concurrently; job runs after permission revocation.
- Queue payload tampered or message redelivered multiple times.
- A service credential is compromised; a middleware layer is bypassed.
- A config change alters framework route matching.

For each case, determine: **which state ensues, who detects it, what is blocked, what might already have happened, and which test evidence proves it**.

### Step 5: Issue Decisions and Track Actions

Each finding should include: ID, impact, trigger condition, affected invariant, owner, remediation, expected evidence, and status. Avoid issuing `Approved` while a critical requirement remains unproven; you can grant conditional approval ("release only after test X and fixing permission Y").

A review lacking **decisions, owners, and re-verification methods** is just a discussion, not a repeatable architectural control.

## 10. Evaluating Trade-Offs: Fewer Mechanisms or More Protection Layers?

Economy of Mechanism is sometimes misread as "fewer layers or less validation is always better." In secure design, distinguish:

- **Beneficial simplification:** removing unused parsers, deleting permission shortcuts, unifying policy contracts, dropping an ambiguous fallback.
- **Dangerous reduction:** dropping worker authorization because the API checked, dropping DB tenant bounds because a gateway exists, running as root to avoid permission errors, turning off auditing because "it complicates the system."
- **Intentional added controls:** adding an independent DB protection layer, pre-commit version checks, download URL revocation policies, splitting service account privileges.
- **Helpful abstractions:** a shared policy check function with explicit outcomes, tests, and clear ownership.
- **Review-hindering abstractions:** "magic" frameworks auto-detecting roles by naming conventions, multi-level inheritance hiding deny points, or wrappers swallowing exceptions and returning `true`.

### Comparison Matrix of Two Options

| Evaluation Question | Cosmetic Minimalism | Simple Enough to Review |
| --- | --- | --- |
| How permissions are granted | One `isAllowed` flag with unclear source | Explicit contract by actor/action/resource |
| Number of decision points | Few, yet hidden inside shared helpers | Explicit decision and enforcement points |
| Common-cause risk | One all-powerful service account | Independent, task-bounded privilege scopes |
| Failure behavior | Catch-all "so requests don't crash" | Explicit Deny/Indeterminate/timeout; side effects blocked |
| Config guesswork | High, many hidden flags | Cataloged configs with owners |
| Testability | Happy-path request tests only | Failure-path, boundary, and denied-permission tests |
| Operational cost | Looks low initially | May add upfront cost, yet cuts defects and speeds investigation |

The right choice is not always the one with **fewer lines of code** or **fewer services**. Choose the approach creating **the fewest hidden assumptions and best-bounded impact**, while satisfying business requirements.

### When to Split and When to Consolidate?

**Split** when a parser, worker, conversion service, or maintenance task needs privileges, lifetimes, and trust boundaries significantly different from the rest. Splitting shrinks the TCB and bounds impact.

**Consolidate rules** when multiple endpoints share an authorization contract and letting each team write its own causes diverging defaults, error behavior, and policy interpretations. Consolidate into a component with clear ownership, tests, and interface; yet **never grant that component global admin rights** or assume a single checkpoint suffices.

**Keep independent layers separate** when they guard against different failures—like API object-level permissions paired with DB tenant bounds. Reviewers must understand each layer's purpose and independence rather than calling everything "duplicate code."

## 11. Reviewing with Diagrams, Tables, and Code: Use the Right Artifact

| What Needs Proof | Artifact to Use | Mistake of Relying on One Artifact Alone |
| --- | --- | --- |
| Which components data traverses | Data flow and trust-boundary diagrams | Diagrams cannot capture every error branch |
| Which actor holds which rights | Effective permission matrix | Role tables do not prove code behavior |
| Which states a workflow can visit | State machine / transition table | Neat sequential flows can miss retries and race conditions |
| Which formats parsers or APIs accept | Contracts, schemas, bounds, and tests | Clean JSON examples omit malformed inputs |
| How an error is handled | Failure-mode table and fault-injection tests | Writing "returns error" does not verify zero side effects |
| Why an architecture was chosen | Short ADR with options and residual risks | Diagrams omit why alternatives were rejected |
| Whether implementation actually complies | Contract/integration tests, configs, and code-review evidence | Design docs may have gone stale |

A practical technique is **bidirectional traceability**: for every security requirement, point to its enforcement point and tests; for every piece of special code or privilege, point to the business requirement or control justifying its existence.

If a `skipValidation` branch or `Administrator` permission cannot trace back to an approved requirement, flag whether it **can be removed or narrowed**.

## 12. Turning Reviewability into Test Criteria

A design is well-reviewed when critical invariants can be **deliberately tested**, rather than trusting assurances that the mechanism "will block it."

### 12.1. Test Matrix from Requirements to Failure Paths

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| R01 | Tenant A user exports an allowed report | Job created with tenant A and exact resource |
| R02 | User A swaps ID to a tenant B report | No export created, no tenant B content returned |
| R03 | Unauthorized user with a valid session | Denied; distinct from unauthenticated |
| R04 | PDP timeout or 5xx error | No export task created; error recorded |
| R05 | PDP returns `null` or `Indeterminate` | Never interpreted as Permit |
| R06 | Queue receives malformed or wrong-tenant job | Worker does not execute; errors/quarantines job properly |
| R07 | User permission revoked while job waits | Handles per revocation policy at execution time |
| R08 | Output file created yet metadata/job uncommitted | File never published unauthorized; cleanup/recovery runs |
| R09 | Worker retries after timeout | Never generates duplicate outputs or sends out-of-scope data |
| R10 | Access file via legacy download path or old URL | Still verifies permissions, scope, and expiration |
| R11 | Worker account tries deleting bucket or altering IAM | Effective privileges deny |
| R12 | Export route middleware disabled in test env | Remaining controls bound access per design |
| R13 | Client sends self-asserted role or tenant | System never accepts it as permission evidence |
| R14 | Policy/config changes during a deployment | Contracts and tests stay synced with approved version |

When testing failures, inspect **databases, queues, published files, outbound notifications, and audit events**, not merely HTTP status codes. A `403` or `503` can still mask a file export that already happened beforehand.

### 12.2. Pseudocode Verifying Permission Decisions

```ts
// Business-level pseudocode; fixtures/test doubles need implementation.
test("PDP timeout does not create a report export job", async () => {
  policy.stubTimeout();
  const before = await jobs.count();

  const result = await api.requestReportExport(
    fixtures.verifiedUser("tenant-A"), "report-1"
  );

  expect(result.status).toBe(503);
  expect(await jobs.count()).toBe(before);
});

test("cannot read another tenant's report even if API receives valid ID", async () => {
  const userA = fixtures.verifiedUser("tenant-A");
  const reportB = await fixtures.report("tenant-B");

  const result = await api.requestReportExport(userA, reportB.id);

  expect(result.status).not.toBe(202);
  expect(await jobs.countForReport(reportB.id)).toBe(0);
});

test("forged job does not cause worker to publish file", async () => {
  const fakeJob = fixtures.untrustedJob({ tenantId: "tenant-B" });

  const result = await worker.tryExecute(fakeJob);

  expect(result.kind).not.toBe("ready");
  expect(await publishedExports.countFor(fakeJob.id)).toBe(0);
});
```

Reviewers also need to check whether **test doubles accurately model effective privileges, database transactions, and external service states**. A test passing through a mocked `policy.canExport` returning `DENY` proves that code branch ran, yet does not prove production IAM/RLS and other routes are safe.

### 12.3. Reviewing with Someone Outside the Design Authors

A useful test is asking a qualified engineer **who is not the author** to trace a security requirement:

- Find where the system obtains a trusted tenant.
- Find the condition for creating jobs.
- Find the policy-failure handling branch.
- Find where the worker decides a file may be published.
- Find tests proving unauthorized actions are blocked.

If answering requires asking multiple people or hunting through code/configs without signposts, documentation and separation of responsibilities are not clear enough. Treat that as a signal to **improve reviewability**, not criticize the reviewer.

## 13. Measuring Reviewability Carefully

Reviewability has qualitative elements; no single line threshold, service count, or overall score proves "secure." A **readiness rubric** can describe maturity, without replacing risk assessment.

| Category | Insufficient to Review | Reviewable with Assumptions | Clear Evidence |
| --- | --- | --- | --- |
| Trust boundaries | Cannot point out trusted sources | Diagram exists, yet some data sources ambiguous | Critical flows labeled with provenance/trust transitions |
| Authorization | Only states "permissions checked" | Policy exists, yet missing errors/bypass paths | Explicit contract, PEP, scope, and negative tests |
| State and side effects | Only happy path drawn | State machine exists without retry/race analysis | Transitions, idempotency, and failures tested |
| Infrastructure privileges | Unknown which credentials are used | Role list exists without effective-privilege verification | Action/resource matrix and test evidence |
| Dependencies and failures | No owner or failure behavior | Generic timeouts only | Error contracts, owners, fail-secure, and observability |
| Changes and decisions | Unknown why option was chosen | ADR omits trade-offs | ADR links requirements, options, and residual risks |

One **"insufficient to review"** item affecting a critical asset is usually grounds **not to approve**. Never average rows to mask a critical gap—such as "6 good items, 1 unclear authorization item still equals 86%."

### Supporting Improvement Indicators

- **Sensitive execution paths lacking an owner or negative test:** aim for 0 within the reviewed feature scope.
- **Exceptions/fallbacks lacking ADRs or expirations:** reflects design debt that can silently open access.
- **Configs/feature flags able to skip security checks:** require explanation, bounds, and controls.
- **Share of security requirements with linked tests and enforcement points:** uncovers invariants written down yet unverified.
- **Open review questions and time to produce evidence:** reflects discoverability and traceability.
- **Incidents from divergence between design and production config:** highlights need to review both effective privileges and deployment changes.

These indicators can be gamed if teams merely close questions, rename features, or write shallow tests. Always cross-check against **real risk scenarios and live system checks**.

## 14. Reviewability as Designs Evolve

A design can be clear today yet become unreviewable after adding several feature flags, parsers, routes, and service permissions.

A change process should require:

1. **Identify affected invariants:** does this change introduce new actors, actions, resources, tenants, or states?
2. **Update enforcement points and trust boundaries:** are there new data flows, queues, webhooks, or admin paths?
3. **Verify effective privileges:** are there new roles, wildcards, secrets, assume-role paths, or broader data access?
4. **Define new failure branches:** if a newly added dependency times out, what halts or falls back?
5. **Compare against existing ADRs:** does the old rationale still hold? Can unneeded mechanisms be deleted?
6. **Update tests and approvers:** who verifies invariants before release?

Small changes outside security boundaries can follow a lighter review. Changes to untrusted-data parsers, global IAM, tenant policies, payment handling, or privilege-granting steps require deeper targeted review and **concrete evidence**.

### Reviewers Should Question Changes, Not Just Overall Diagrams

For example, adding `X-Export-Format: PDF` support:

- Does it introduce new parser/renderer libraries or file-write permissions?
- Does the new worker gain unneeded access to secrets or networks?
- Could the new format render dynamic content or embed out-of-scope data?
- Does an `EXPORT_FAILED` state lead to a retry branch skipping permission checks?
- Do existing tests for tenant data and file download permissions cover the new path?

Under economy of mechanism, reviewers ask not only "does the new feature work?" but also **"how many new states and assumptions requiring protection does the mechanism add?"**.

## 15. Sample ADR for a Decision Increasing Reviewability

Example short **Architecture Decision Record** for a report-export SaaS:

> **Title:** Unify authorization contract for report export API and worker.  
> **Context:** Multiple routes used different permission helpers, a Permit cache lacked clear lifecycle rules, and workers received jobs containing client-asserted tenants. Reviewers could not point to one shared invariant across the chain.  
> **Goal:** Prove zero cross-tenant exports, zero execution when permissions are unverifiable, and worker privileges bounded to tasks.  
> **Option A:** Keep existing helpers and add more per-route checks. Fewer upfront changes, yet increases review surface and failure-branch divergence.  
> **Option B:** Standardize `Permit/Deny/Indeterminate` contract, create scoped jobs from trusted sources, have workers re-check per policy, and restrict storage privileges.  
> **Decision:** Choose B. Separate parse/validate, authorization, queuing, and execution into clear responsibilities; disallow Permit fallback when permission service fails.  
> **Constraints:** Adding an evaluation step at worker execution can add latency; design retries and PDP availability without widening access.  
> **Invariants:** Tenant never accepted as permission source from client; only valid Permit creates executable work; output files never published when permissions are no longer valid.  
> **Verification:** Run tests R01–R14; review worker effective privileges, storage configs, legacy download paths, and fault injection.  
> **Residual Risk:** Bugs in shared identity authentication or broad admin privileges can affect multiple layers; requires independent controls and periodic monitoring.  
> **Re-evaluation Triggers:** Adding export formats, data sources, delegation methods, or changing revocation policies.

ADRs need not be long; what matters is that **decisions are explainable and verifiable**, including conditions under which they stop holding. Never substitute an ADR for tests or production config evidence.

## 16. Hands-On Exercise: Reviewing an Error-Prone Design

**Context:** A team builds an "Approve and export all transactions" feature for a multi-organization finance platform. Each user has a distinct role; requests carry `tenantId` and `reportId`. The planned system:

- Frontend hides the button if the user lacks permission.
- Gateway checks JWTs, though legacy routes may accept a different cookie.
- API reads `tenantId` from body and calls a `getAccess` helper that can return `true`, `false`, `null`, or throw.
- When the helper errors, the API uses cached permissions with no stated expiration.
- Worker holds read access across all tenants and bucket admin rights to avoid deployment errors.
- Exported files are saved at URLs predictable from `reportId`; the download API checks login only.
- Logs record only successful exports; failed jobs auto-retry until completion.

### Learner Tasks

1. **Assess reviewability:** point out at least **six hidden decisions or assumptions**, explaining why they make proving security difficult.
2. **Identify TCB and trust boundaries:** draw request → API → policy → worker → data → output store → recipient, marking tenant sources and components that truly must be trusted.
3. **Write four testable security invariants** covering tenant, export rights, error states, and file download rights.
4. **Propose an alternative design:** reduce ambiguous permission contracts, remove dangerous fallbacks, limit worker rights, and protect exported files.
5. **Build a failure-mode table:** examine timeouts, stale cache, wrong-tenant requests, worker retries, predictable URLs, and lost permissions while jobs wait.
6. **Write eight test scenarios:** at least four must be **denial or failure** tests verifying zero side effects in queue/storage.
7. **Compare two options:** does adding a DB tenant-scoping layer complicate architecture? If so, how does it reduce risk and which independent assumptions must be reviewed?
8. **Draft a short ADR:** which decision was picked, why, evidence required before release, and residual risks.

### Reference Guide

A solid answer detects that `tenantId` in the body is not proof of permission; `null` or exceptions from the helper must never become Permit; caches can serve revoked rights; a global worker account widens blast radius; predictable URLs do not replace authorization; and unbounded retry loops risk resource exhaustion or duplicate tasks.

A more reviewable design specifies: identity and tenant verified from trusted sources, clear authorization contracts, fail-secure error branches, scoped jobs, minimal worker rights, download-time file checks, deterministic job states/idempotency, and failure-branch tests. If adding an independent data layer, verify **whether DB accounts can bypass policy, whether DB tenant context is trustworthy, and whether layers share common failure causes**.

**What must be proven:** at least one valid path works, and unauthorized/failure paths **never create exports or serve unauthorized data**. Proposing fewer boxes on a diagram while letting workers read all data fails the goal of economy of mechanism in secure design.

## 17. Economy of Mechanism Design Review Checklist

Before approving, ask:

1. **Can the permission model be summarized in a few clear rules?** Where are those rules enforced?
2. **Where is the TCB?** Which components genuinely must be trusted to protect each asset?
3. **Can trust boundaries be pointed out on the diagram?** Where are identity, tenant, resource, policy, and payload origins verified?
4. **Are there states, formats, configs, or fallbacks not truly needed?** What happens if they are deleted?
5. **Is the happy path concrete enough?** Who reads/writes data, enqueues tasks, serves files, or calls external services?
6. **Do all key error branches have explicit behavior?** How are timeouts, stale caches, missing data, parser failures, and odd policy outputs handled?
7. **Can one actor or credential bypass multiple layers?** Have service, pipeline, and admin tool privileges been examined?
8. **Do mechanisms include complementary layers without pointless duplication?** Which failure does each layer guard against?
9. **Can tests proving each invariant be located?** Do tests verify final state as well as side effects?
10. **Can the design be explained to an independent reviewer?** Are assumptions and bypass paths captured in clear artifacts?
11. **Are future changes traceable?** Are ADRs, owners, policy versions, and re-review criteria complete?
12. **Are residual risks stated accurately?** Do claims avoid absolutes like "less code" or "behind a gateway" equaling secure?

## Takeaways

**Evaluating design reviewability** is not grading pretty diagrams or counting lines of code. Under **Economy of Mechanism**, a secure design needs **fewer unnecessary mechanisms and assumptions**, while protecting critical invariants via **clear trust boundaries, authorization contracts, states, and failure behavior**. Good reviews pinpoint **who has permissions, where permissions are checked, what happens on error, which paths might bypass controls, and which evidence proves unauthorized actions are blocked**. Keep valuable protection layers, eliminate purposeless complexity, test side effects, and record decisions so others can re-verify them as the system evolves.
