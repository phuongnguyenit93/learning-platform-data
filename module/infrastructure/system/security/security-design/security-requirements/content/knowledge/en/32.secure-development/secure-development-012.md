# Security acceptance criteria

## 1. Objectives and role

Security acceptance criteria define the behaviors and evidence required for a change to meet security requirements within a selected scope.

An objective like "protect customer data" does not tell developers what to build or testers when to mark it complete. Criteria must state subjects, resources, conditions, permitted or prohibited behaviors, and how outcomes are observed.

Example:

> When a user belonging to Tenant A requests downloading Tenant B's data export result, the system rejects per API contract, returns no file content, and provides no usable alternate download path.

This criterion ties directly to a risk: cross-tenant data access. It also yields concrete test cases and architectural checkpoints.

In the Secure development chapter, the goal is embedding criteria into development early, linking them to design, and retaining evidence until release. Security acceptance criteria must span success behaviors, denial behaviors, dependency failures, and critical state transitions.

Services, identifiers, thresholds, and timelines in this lesson are illustrative design choices. Tailor them to your threat model and real product capabilities.

## 2. Distinguishing objectives, requirements, design, and acceptance criteria

| Information layer | Question | Example |
| --- | --- | --- |
| Security objective | What must be protected? | Data must not be accessed across tenants |
| Risk | What could defeat the objective? | User swaps job ID to download another tenant's file |
| Security requirement | Which property must the system uphold? | Every export result access must be authorized by tenant and principal |
| Control design | Which component enforces the requirement? | Download service reads tenant from verified context and checks permissions before opening object |
| Acceptance criteria | What observation proves behavior meets requirements in test scope? | Changing job ID to another tenant returns no data or valid download URL |
| Test case | Which concrete data and actions test it? | Principal P-A calls download API for job J-B, verifying response and side effects |
| Definition of Done | Which workflow activities must finish? | Reviews, testing, documentation, and evidence per process |

"Ran SAST" is a process condition. It does not prove a file-download flow verified tenant permissions.

"Must use a specific library" is an implementation constraint if chosen by architecture. Acceptance criteria still need to identify the tested property and expected outcome.

Good criteria retain meaning when implementation changes, unless the requirement mandates a specific mechanism. If a mechanism is mandatory, record the rationale and how to test that exact mechanism.

## 3. Starting from threat model and change scope

Before writing criteria, identify:

1. Sensitive assets and data.
2. Subjects, permissions, and tenant scopes.
3. Entry points and trust boundaries.
4. Behaviors capable of causing side effects or exposing data.
5. Dependencies and mutable states.
6. Risks introduced or heightened by the new change.

Example change: adding an order-export-to-file feature.

| Risk | Requirement to specify | Intended enforcement point |
| --- | --- | --- |
| R-EXP-01: create or download another tenant's export | Isolate tenants at every step | API, worker, file storage, and download path |
| R-EXP-02: permissions revoked while job waits | Check permissions at defined usage points | Worker before reading data, before publishing, and download service |
| R-EXP-03: audit fails yet export publishes | Mandatory events must persist durably per contract | Job creation gate and publication step |
| R-EXP-04: retries or concurrent requests spawn excess jobs | Explicit idempotency contract and resource caps | Job creation API and state management |
| R-EXP-05: expired file downloaded via alternate route | Enforce expiration on every path opening new downloads | Download service, storage policy, and related caches |
| R-EXP-06: error logs contain tokens or exported data | Protect data across all diagnostic outputs | Loggers, error handlers, and audit schemas |

A UI change can impact older APIs or asynchronous flows. Criterion scope follows data and permission flows, not merely modified source files.

If a feature has multiple access paths—UI, API, batch, or admin tools—list all in-scope paths. Testing the UI alone does not prove direct APIs are protected.

## 4. Structure of a verifiable criterion

Reference template:

```text
ID:
Related risks and requirements:
Scope and contract version:

Given:
  Initial state, subject, permissions, and data.

When:
  Action or event under test.

Then:
  Observable outcome required.
  Prohibited or mandatory side effects.
  Behavior when dependencies fail to meet conditions.

Measurement and boundary conditions:
Evidence to retain:
Confirming owner:
```

Not every criterion needs a long form. Necessary details can live in tables or specs as long as implementers and testers share one exact meaning.

### 4.1. Given must suffice to make results meaningful

"Unauthorized user" must be made concrete:

- Unauthenticated, expired session, or authenticated lacking role?
- Same tenant or different?
- Permissions revoked before or after job creation?
- Does the target resource exist?
- Which configs and dependencies are active?

Without stating these, two tests both named "unauthorized" can end up verifying two completely different properties.

### 4.2. Then must describe side effects too

An error response does not prove an operation did not happen.

For exports, checks may include:

- No new job accepted.
- No file published.
- No data content or usable download URL returned.
- No business success event emitted.
- Denial audit recorded per policy.

Avoid writing "no database writes occur" if the system must still write audit logs or rejection states. Specify which business effects are prohibited and which operational traces remain mandatory.

### 4.3. Criteria must detect insufficient-evidence outcomes

If a request times out, never assume it was safely rejected. The server might have accepted the task.

Criteria should designate extra observation points like job state, published objects, events, or audits. When uncheckable, the result is inconclusive—never passing.

## 5. End-to-end scenario: per-tenant data export

Suppose a service exposes:

```text
POST /tenants/{tenantId}/exports
GET  /tenants/{tenantId}/exports/{jobId}
GET  /tenants/{tenantId}/exports/{jobId}/download
```

Illustrative contract:

- Creators must be authenticated, hold export permission, and belong to an allowed tenant.
- Path tenant must match the verified authorization context.
- Jobs process only data within authorized scope.
- Workers check permissions before reading data and before publishing results.
- Download services check permissions on each decision to open a new download.
- Files download only through access-controlled paths, never directly public.
- Results have a 15-minute window to open new downloads starting from READY.
- Mandatory audits cover specified actions.
- Retries have an explicit idempotency contract.

Role names, durations, and API shapes are example choices. Real systems may differ while preserving the underlying invariants.

### 5.1. Baseline behavior matrix

| Subject and conditions | Action | Expected outcome in example |
| --- | --- | --- |
| Unauthenticated or invalid credentials | Call protected API | 401; creates no job and returns no data |
| Authenticated, right tenant, lacks export permission | Create export | 403; creates no new job |
| Authenticated, unauthorized for target tenant or job | Query or download job | 404 with generic message per contract, zero data returned |
| Authorized with valid input | Create export | 202 with scoped job ID |
| Job READY, unexpired, downloader has current permission | Open new download | Returns exact permitted data |
| Job expired | Open new download | Rejected per contract; file not opened for that download |
| Current permissions unmet | Worker or download service checks | Denied at corresponding enforcement point |

Using 404 for unauthorized resources preserves a consistent existence-hiding contract within that scope. Inspect response bodies and metadata fields, not status codes alone.

If limiting side-channel leakage via response timing or sizes is required, write separate measurable criteria. Identical status codes do not eliminate all inference channels.

## 6. Writing criteria for critical boundaries

### 6.1. AC-EXP-01: rejecting cross-tenant access

```text
Given:
  Principal P-A is authorized only for Tenant A.
  Job J-B belongs to Tenant B and is READY.
  P-A knows or guesses J-B's ID.

When:
  P-A calls query or download APIs for J-B across in-scope paths.

Then:
  Responses obey the generic denial contract.
  No file contents, object locations, or valid download URLs are returned.
  No accepted download opens for J-B.
  Denial audit records policy-permitted metadata.
```

Test suites need both existing and nonexistent jobs to verify response contracts. Check defined alternate paths too, such as direct object access if architecture permits any.

### 6.2. AC-EXP-02: exporting only the authorized dataset

```text
Given:
  Test data tagged as belonging to Tenant A and Tenant B.
  P-A has permission to export a defined dataset within Tenant A.

When:
  P-A's job finishes and P-A downloads the valid result.

Then:
  Output contains only records and fields within P-A's granted scope.
  Contains zero Tenant B records.
  Contains zero fields excluded by data classification policy.
  Record counts and identifiers match the expected dataset.
```

A cross-tenant rejection test does not prove happy-path exports avoid mixing data. Include criteria verifying valid export contents.

### 6.3. AC-EXP-03: permissions revoked in asynchronous flows

Suppose policy requires permission updates to take effect for new decisions within at most 60 seconds.

```text
Given:
  P-A created a job while still authorized.
  The job is queued pending execution.
  Permission revocation commits at the authoritative source at t0.

When:
  The worker checks permissions before reading data at time t >= t0 + 60 seconds.

Then:
  The worker rejects the stale permission.
  Does not begin reading data for that export.
  Transitions the job to denied state per contract.
  Zero downloadable READY results are produced from that job.
```

Measurement targets the worker's decision before reading data, not when clients receive notifications.

For jobs already running prior to revocation, the example adds a permission check before publishing results. Download services also verify current permissions when opening new downloads. If policy demands canceling mid-flight jobs too, write dedicated criteria for cancel signals and execution bounds.

When using permission caches, define exact behaviors for authority-source connection failures and cache age. When contracted freshness cannot be assured, workers must never rely on stale data to allow.

### 6.4. AC-EXP-04: when audit cannot be guaranteed

```text
Given:
  An action requires durable audit prior to acceptance.
  The mandatory audit writer cannot confirm durable persistence.
  No approved compliant buffer mechanism remains available.

When:
  The system processes that action.

Then:
  Do not accept job creation or result publication at the protected point.
  Return an operational error per contract.
  Never report success and silently drop the audit.
  Emit an operational signal over an available channel per design.
```

If design permits durable buffering, criteria must specify capacity, backlog limits, and full-buffer behavior. Sending a log call without error does not prove durable persistence requirements were met.

### 6.5. AC-EXP-05: no secrets leaked in logs or errors

```text
Given:
  Test requests contain unprivileged canaries,
  representing tokens or protected data.
  Auth, validation, worker, and storage error branches are triggered.

When:
  The system processes test requests and jobs.

Then:
  In-scope error outputs and logs contain zero raw canary values.
  Never log full requests or export file contents outside policy.
  Audits still retain permitted required fields,
  such as action, outcome, relevant identifiers, and correlation ID.
```

Evidence checks multiple channels: app logs, proxy logs if in scope, telemetry, error reports, and diagnostic artifacts. Never use real tokens or real customer data for leak tests.

## 7. Writing measurable criteria for time, retries, and limits

### 7.1. Expiration needs a start anchor and enforcement point

"File expires after 15 minutes" is vague. Specify:

- Measured from job creation, READY, or first download?
- Measured by which clock?
- Checked when opening a download or throughout streaming?
- Are caches or direct storage paths in scope?

Contract example:

```text
readyAt is the server timestamp when the job transitions to READY.
expiresAt = readyAt + 15 minutes.

Every decision to open a new download at t >= expiresAt must be denied.
Requests just before and right at the boundary are tested separately.
```

This criterion governs opening new downloads. Limiting open streams requires defining matching behaviors and controls rather than inferring from job TTL.

Access expiration and physical deletion are separate measurable requirements. Cleanup timelines for objects, replicas, and backups need scope and policies per storage tier.

### 7.2. Idempotency must bind to context

Example job-creation contract:

- Keys bind to tenant, principal, and operation type.
- Within 24 hours, identical keys and canonicalized payloads return the same job ID.
- Identical keys with differing payloads return 409 without creating a second job.
- Concurrent requests with the same key create at most one accepted business job.
- Retries after client timeouts query status or reuse the same key per contract.

Never require "worker runs strictly once" if queue infrastructure can redeliver messages. Focus criteria on business effects: never publishing extra out-of-contract results or creating duplicate jobs on retry.

If keys expire after 24 hours and become reusable, document that behavior explicitly. Never assume perpetual deduplication.

### 7.3. Rate limits require units and counting rules

Example:

> Per tenant–principal pair, accept at most 5 new jobs in any sliding 60-second window. Valid retries returning the same job do not count as new jobs.

Test criteria must cover:

- Requests just under and at threshold.
- Requests exceeding threshold.
- Concurrent requests.
- Events just before and after window boundaries.
- Behavior when counter storage is unavailable.
- Rejection outcome, e.g., 429 per API contract, creating zero extra jobs.

If actual algorithms use fixed windows or token buckets, specify those exact semantics. Never use a sliding-window description to accept an algorithm behaving differently without evaluation.

### 7.4. Statistical thresholds vs. hard invariants

"P95 response time meets threshold" is a statistical condition under a load model. "Never return another tenant's records" is a hard security invariant.

Never let an aggregate success rate mask data-isolation failures. Likewise, all measured samples passing timing limits gives evidence only for observed scope; design and monitoring remain necessary to sustain commitments in operations.

## 8. From criteria to test plans

One criterion may require multiple tests across layers:

| Test layer | What it can prove | Example |
| --- | --- | --- |
| Pure rule or policy check | Decisions on specific condition combos | Roles, tenants, job states, and expirations |
| Service testing | Enforcement points and business side effects | No job created when lacking permission |
| Integration testing | Coordination of API, worker, storage, audit, and cache | Revoking permissions while job waits |
| API testing | External caller-observable contract | Status, body, data, and URLs |
| Fault, timing, and concurrency testing | Behavior under dependency failure or parallel ops | Interrupted audits, retries, and expiry |
| Design and config review | Paths not fully visible in a single run | Storage lacks public paths outside service |

Each layer should have a clear purpose. Avoid duplicating identical checks across every layer just to inflate test counts.

### 8.1. Designing subject–resource–action matrices

For authorization, combine:

- Unauthenticated, valid, expired, revoked.
- Same tenant, other tenant, no membership.
- Has role, lacks role, role altered.
- Resource exists, nonexistent, deleted, expired.
- Create, status check, download, cancel actions.
- Direct API, worker, relevant storage paths.

Select equivalence classes and edge cases by risk. Never claim full state-space coverage simply because each role got one case.

### 8.2. Test data must enable discrimination

Data should carry fields and records tagged by tenant, permission, and sensitivity. If both tenants share identical records, a test may miss data mixing.

For audits, check both presence of mandatory events and absence of prohibited fields. For async jobs, observe states, object contents, and emitted events.

### 8.3. Testing test strength

In controlled test environments, use a config or variant intentionally violating a criterion to verify the test genuinely fails.

For example, if tenant-isolation tests still pass when the check is disabled in a test fixture, the evidence is too weak.

The goal is verifying violation-detection capability, not writing tests coupled to internal implementation wiring.

## 9. Managing evidence and acceptance statuses

### 9.1. Evidence must bind to the target under review

Record appropriate identifiers:

- Criteria and specification version.
- Inspected source candidate and artifact.
- Policy version, configuration, and influencing dependencies.
- Environment, test data, execution method, and timestamp.
- Required outcomes, logs, or observed artifacts.
- Person or mechanism issuing the conclusion.

A report for candidate A does not prove candidate B satisfies criteria. Edits to source, configs, permissions, or deployment paths can invalidate prior evidence.

### 9.2. Separating test results from decisions

Illustrative model:

```text
testExecution:
  PASSED | FAILED | INCONCLUSIVE | NOT_RUN

criterionAssessment:
  VERIFIED | VIOLATED | INCONCLUSIVE | NOT_APPLICABLE

releaseDecision:
  READY | NOT_READY | NEEDS_EVIDENCE | READY_WITH_EXCEPTION
```

A PASSED test does not make a criterion VERIFIED if mandatory paths remain untested.

NOT_APPLICABLE requires scope justification, never substituting for unexecuted tests. INCONCLUSIVE must never flip to VERIFIED just because no failure evidence appeared.

Risk exceptions are separate decisions. If a criterion is VIOLATED yet a valid exception permits release, preserve the true assessment and record READY_WITH_EXCEPTION per policy.

### 9.3. Measuring coverage by criteria

Track:

```text
Verification coverage =
  Count of applicable VERIFIED criteria
  / Total applicable criteria in scope
```

Report alongside:

- Criteria untested or lacking sufficient evidence.
- Violated criteria.
- Exempted criteria.
- Non-applicable criteria with rationale.
- Environment or access-path gaps.

Never report only test pass rates. A thousand passing functional tests do not compensate for missing one mandatory tenant-isolation criterion.

## 10. Release blocking conditions and exceptions

An illustrative policy:

| Condition | Decision |
| --- | --- |
| All applicable mandatory criteria VERIFIED with valid evidence | READY |
| Any non-exemptible criterion violated | NOT_READY |
| Any mandatory criterion lacking sufficient evidence | NEEDS_EVIDENCE |
| Valid exception for an exemptible condition | READY_WITH_EXCEPTION |
| Expired, wrong-candidate, or wrong-environment exception | Exception inapplicable; evaluate against true status |

Non-exemptible criteria tiers must be defined by organizational policy and product risk. Never let tools infer risk-acceptance authority solely from a ticket label.

Minimum exception records state:

- Related criteria and requirements.
- Violation or missing evidence slice.
- Candidate, environment, and active duration.
- Residual risk and compensating controls.
- Remediation owner and approving authority.
- Re-evaluation triggers and exit plan.

Never edit criteria after test failures just to turn results green. If original requirements were unsuitable, make justified change decisions, update risk models, and preserve history.

Tightening or adjusting criteria is part of requirements management. It must reflect impacts on design, testing, and affected releases.

## 11. Compact criterion set and traceability chain

Example tracking table for the export feature:

| ID | Criterion | Risk | Enforcement point | Primary evidence |
| --- | --- | --- | --- | --- |
| AC-EXP-01 | No cross-tenant access to results | R-EXP-01 | API and download service | Permission matrix, responses, and zero usable data/URLs |
| AC-EXP-02 | Results hold only authorized dataset | R-EXP-01 | Query and export builder | File contents reconciled against classified dataset |
| AC-EXP-03 | Revoked permissions apply at specified points | R-EXP-02 | Worker, publish step, and download | Cache, timing, and pending-job tests |
| AC-EXP-04 | Reject auditable actions when audit cannot be guaranteed | R-EXP-03 | Job creation gate and publication | Fault injection and business state |
| AC-EXP-05 | Zero secrets leaked via diagnostic outputs | R-EXP-06 | Loggers and error handlers | Canaries, logs, and output schemas |
| AC-EXP-06 | Same-context retries create no extra jobs | R-EXP-04 | API and idempotency manager | Concurrency, timeout, and payload-conflict tests |
| AC-EXP-07 | Job creation caps apply per contract | R-EXP-04 | Counters and job acceptance decision | Window-boundary, race, and counter-failure tests |
| AC-EXP-08 | No new downloads opened past expiresAt | R-EXP-05 | Download service and storage paths | Pre-, at-, and post-boundary tests, including alternate paths |

Reference traceability chain:

```mermaid
flowchart LR
    R[Risk] --> Q[Security requirements]
    Q --> A[Acceptance criteria]
    A --> T[Test cases and reviews]
    T --> E[Candidate-bound evidence]
    E --> D[Release decision]
    D --> O[Monitoring and re-evaluation]
```

If a criterion lacks an architectural enforcement point, address that design gap before assuming adding tests suffices.

If a test links to no criterion, it may still hold other value, yet its count cannot prove a security requirement is complete.

## 12. Specification quality check matrix

| Scenario | What to observe | Expected conclusion |
| --- | --- | --- |
| Missing or invalid credentials | API, jobs, and returned data | Protected actions rejected |
| Same-tenant principal lacking permission | Decisions and side effects | Denied per contract, creates zero jobs |
| Swapped tenant or job ID | Body, object, URL, and audit | Zero cross-tenant data |
| Valid export with multi-tenant dataset | File contents | Only permitted records and fields |
| Permissions revoked while job waits | Check timestamps and data read | Selected effective deadline enforced |
| Stale permission cache or authority error | Decisions at worker/download | Never permits using out-of-contract data |
| Audit cannot confirm durable persistence | Creation/publish state and errors | Never reports success against requirement |
| Two concurrent requests with identical key | Job ID and business side effects | One job accepted per contract |
| Identical key with different payload | Response and job count | Conflict; creates no extra job |
| Client times out after sending request | Status lookup and retry | Never assumes zero impact from timeout alone |
| Job creation threshold exceeded | Decisions and counters | Denied within scope, no excess jobs |
| Download right before and at expiresAt | Clock and download-opening point | Accurate boundary handling |
| Alternate storage or cache paths used | Permissions and data | Never bypasses expiration or authorization |
| Errors induced across layers | Logs, telemetry, and error outputs | Zero leakage of secret-representing canaries |
| Skipped test or broken environment | Acceptance report | Never auto-concludes VERIFIED |
| Candidate altered after evidence | Revision, artifact, and config | Re-evaluate affected scope |
| Expired exception | Gate and decision rationale | Cannot reuse exception to bypass policy |
| Restore or rollback of older build | Policy, permissions, and active controls | Historical decisions do not apply unconditionally |

This matrix uncovers missed branches before writing detailed tests. It also highlights observations needed beyond status codes.

For operational criteria like recovery or key rotation, conduct drills fitting permitted environments and scopes. Process descriptions alone do not prove teams can meet deadlines under execution.

## 13. Common mistakes when writing criteria

| Weak phrasing or practice | How to strengthen |
| --- | --- |
| "Feature must be secure" | State assets, risks, actions, and observable outcomes |
| "Only authorized users may access" | Specify subject, resource, tenant, action, and permission state |
| Happy paths only | Add denials, dependency errors, permission changes, and boundary cases |
| Checking status codes only | Check data, jobs, objects, events, and related audits |
| "Comprehensive logging" | Specify events, required fields, forbidden data, and durability |
| "Immediate revocation" | Choose measurable time bounds, event sources, and enforcement points |
| "Retries must not duplicate" | Specify effect unit, key context, lifetime, and concurrency behavior |
| "Deleted after 15 minutes" | Separate download access expiry, object cleanup, and replica/backup scope |
| "Security tools ran" | Link tool results to specific criteria and examine gaps |
| Skipped tests counted as passing | Keep NOT_RUN or INCONCLUSIVE and apply corresponding gates |
| Exceptions recorded as passed | Keep true outcomes and display decisions with exceptions |
| Editing wording post-failure without basis | Govern requirement changes, risks, and decision history |
| Reusing old candidate reports | Bind evidence to exact revision, artifact, and configuration |

Not every criterion needs a number. For an invariant like zero cross-tenant data leakage, precision lies in scope and prohibited outcomes. For durations or resource caps, numbers carry meaning only when units, anchors, and measurement methods are defined.

## 14. Maintaining criteria across the development lifecycle

During requirements analysis, product and security teams convert risks into mandatory properties. During design, engineering defines enforcement points and failure behaviors. During implementation, developers and testers share one contract to build code and evidence. Prior to release, accountable roles review outcomes, gaps, and exceptions.

Post-release, shifts in permissions, caches, workers, storage, or deployment models can render old criteria incomplete. Incidents and new findings should feed back into scoped criteria or regression tests.

Other requirement groups follow the same approach:

- Authentication: when credentials are accepted, rejected, or revoked.
- Authorization: who may affect which resources and at which points.
- Data: which data is returned, stored, transmitted, or deleted within which scope.
- Logging: which events must exist and which data must not be recorded.
- Recovery: which security states must hold after restore or rollback.

Clear security acceptance criteria establish shared agreement across development, testing, security, and operations. Every acceptance decision must connect protection goals to observable conditions, concrete evidence, and residual risks for the exact candidate under review.
