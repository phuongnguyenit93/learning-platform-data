# Error boundary — Specifying error-handling and isolation boundaries

## 1. Objectives and scope

An error boundary is a designed boundary that intercepts a defined set of failures, terminates or transitions the state of the associated unit of work, releases resources, and produces an appropriate external result. That boundary must preserve security invariants even when the normal processing path does not complete.

In the **Error handling** chapter of the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson applies the concept at the system design level: API requests, background jobs, integration steps, data streams, and user interfaces. Do not assume "error boundary" is solely a frontend framework feature.

The goal is translating threat models into concrete, measurable, and verifiable requirements for:

- Error scope intercepted and which parts of the system must be isolated.
- Authentication, authorization, and tenant context when failures occur.
- Data state, side effects, and public information.
- Resource cleanup, logging, audit, and recovery.
- Evidence showing failures do not breach permitted boundaries.

State names, thresholds, and durations in this lesson are **illustrative designs**. Real deployments must choose values based on risk, load, and system architecture.

## 2. What does an error boundary guarantee?

A `try/catch` block can be part of a boundary, yet by itself it defines neither permission scope, transactions, asynchronous work, nor the state of already-sent data.

For example, a controller catches an exception and returns `500`, while a worker spawned earlier continues exporting data. The HTTP request ended from the client's perspective, yet the sensitive activity was not governed within the same contract.

A boundary must answer at least six questions:

1. Which unit is protected: a request, a job, an attempt, or a publication step?
2. Which errors reach this boundary, and which belong to another boundary?
3. Who owns identity, tenant, deadline, and resources for the unit of work?
4. At what milestones can state and side effects stand when a failure arrives?
5. What information may the boundary return or record?
6. When error handling itself fails, which component takes over next?

### 2.1. Distinguishing from neighboring mechanisms

| Mechanism | Primary responsibility | What it does not guarantee alone |
| --- | --- | --- |
| Catch block | Intercept a failure type in a specific execution scope | Tenant isolation, undoing all side effects |
| Transaction | Atomicity of in-scope state mutations | Retracting already-exported data |
| Circuit breaker | Curb calls to a degraded dependency | Bypassing authorization |
| Concurrency, queue, and resource limits | Curb cascading exhaustion | Public error mapping or identity checks |
| Sandbox or process isolation | Restrict privileges and effects within configured bounds | Business-semantic correctness or sufficient audit |
| Error boundary | Combines termination, state, disclosure, and escalation policies on error | Replacing all the mechanisms above |

An application-level boundary does not become a sandbox just because it catches exceptions. If memory, connections, or pools are shared in-process, additional controls are needed to limit blast radius.

## 3. End-to-end scenario and threat model

A learning platform serves multiple organizations. Each organization is a `tenant`. Authorized users can create progress exports, track jobs, and download files.

The flow spans gateway, API, authorization checker, database, outbox, queue, worker, and file store. Failures can occur at every stage, including before the application finishes authenticating.

| Risk ID | Scenario | Consequence |
| --- | --- | --- |
| R-01 | Parser, middleware, or handler errors escape uncontrolled | Leaks stack traces, configs, tokens, or data |
| R-02 | Boundary treats authn or authz errors as grounds for default permissions | Over-privileged access |
| R-03 | Stale tenant or identity context lingers on reused execution resources | Cross-tenant data reads |
| R-04 | Boundary concludes failure despite committed action and auto-reruns | Duplicate jobs, duplicate releases, or corrupted state |
| R-05 | Resources are leaked or fallbacks keep hitting failing dependencies | Resource exhaustion and cascading failure |
| R-06 | Error logs contain sensitive data or logger itself fails | Disclosure, evidence loss, recursive errors |
| R-07 | Async work escapes the original catch scope | Uncontrolled jobs, missing results, or wrong acks |
| R-08 | Recovery and resets return jobs to stale permission contexts | Resurrects revoked permissions |

Assets to protect include learner data, export files, credentials, state integrity, and processing capacity for other tenants.

Do not ask only "was the exception caught?" Ask whether the failure sends data to the wrong place, alters permissions, leaks resources, or breaks state reconcilability.

## 4. Designing the boundary map

### 4.1. Identifying each execution unit

```mermaid
flowchart LR
    C[Client] --> G[Gateway boundary]
    G --> A[Request boundary]
    A --> P[Permission check]
    A --> D[Transaction and outbox]
    D --> Q[Queue]
    Q --> W[Job attempt boundary]
    W --> S[Unpublished file]
    S --> R[Publication boundary]
    R --> U[Controlled download gateway]
    A --> O[Observability and evidence]
    W --> O
    R --> O
```

Boundaries need not map one-to-one to separate services. This identifies ownership and handoff points rather than mandating splitting a system into multiple processes.

| Boundary | Unit terminated | Inputs to verify | Outcomes to manage |
| --- | --- | --- | --- |
| Gateway | One network-edge exchange | Size, protocol structure, trusted routing metadata | Safe response or protocol-compliant disconnect |
| API request | One request execution | Input, identity, tenant, action | Public result and operation state |
| Transaction | One group of durable mutations | Version, constraints, and permissions at required points | Commit, rollback, or outcome needing reconciliation |
| Job attempt | One run of a logical job | Message, scope, current preconditions | Attempt state, message ack, retry |
| Publication | One decision to open output to recipients | Complete file, recipient, permissions, audit | Unpublished, confirmed, or unknown |
| UI | One defined interaction region | Permitted state and display data | Bounded fallback; never auto-grants rights or spawns new jobs |

### 4.2. Ownership handoffs must have evidence

When the API writes a job to a queue, the request boundary cannot synchronously catch worker exceptions later. Contracts must specify when the work is durably accepted and which new boundary takes ownership.

In the example, the API writes job and outbox records in one transaction. Once commit confirms, the job exists independently of the client connection. Workers have per-attempt boundaries tied back to the same logical job ID.

An HTTP disconnect does not implicitly cancel an accepted job. If the product supports cancellation, define a cancellation protocol with separate conditions, states, and side-effect limits.

### 4.3. Which errors do parent boundaries absorb?

Avoid two extremes: every layer handling all errors, or no layer taking responsibility.

The boundary closest to the work handles failures when it holds sufficient context and safe termination capability. Parent boundaries absorb remaining errors, mapper failures, or crashes preventing child boundaries from completing.

For instance, the API uses a public error mapper. If the mapper fails, the outermost boundary emits a minimal contract response without re-invoking the broken mapper. When processes become untrustworthy, supervisors may isolate and restart them rather than continuing to serve.

## 5. Specifying a boundary's contract

### 5.1. Sample design profile

| Attribute | Example for export-creation request |
| --- | --- |
| Purpose | Terminate request without expanding permissions or leaking data |
| Scope | From receiving API input until response commit |
| Initial identity | Unauthenticated; no default tenant or privileges |
| Execution preconditions | Verified identity and valid allow decision for requested scope |
| Owned resources | Request context, transactions, connections, or streams opened for the request |
| Intercepted failures | Validation, permission denials, dependency failures, unexpected app errors |
| Operation state | Not started, confirmed, or unknown; authoritative source named |
| Output | Success or public error schema; max 2 KiB for error bodies |
| Evidence | Correlation ID, stage, outcome, minimal cause group |
| Escalation | Outermost boundary or supervisor when unable to finish reliably |
| Recovery | Job reconciliation, contract-driven retries, never swap job keys |

Request scope does not cover all OS failures or system-wide side effects. Commitments are meaningful only when explicitly stating what lies beyond the boundary's control.

### 5.2. Four states that must never be mixed

1. **Execution state:** running, finished, or canceled.
2. **Business state:** job created, file completed, or published.
3. **Authorization decision:** allow, deny, or no valid decision.
4. **Certainty level:** confirmed or unknown from the observation point.

A request ending in an error does not prove the business job does not exist. A canceled run does not prove zero data transferred. An authenticated identity does not prove download rights remain active.

## 6. Preserving authentication, authorization, and tenant invariants

### 6.1. Starting from zero privileges

Boundaries initialize new contexts with unestablished identity and scope. Protected operations execute only after authentication and authorization succeed.

If the authorization checker times out or returns invalid data, the boundary must never:

- Reuse permissions from the previous request.
- Switch to a privileged internal account.
- Drop the tenant filter for easier querying.
- Return cached files whose scope can no longer be verified.
- Self-enable emergency access mode.

Responses may indicate a temporary outage or denial per endpoint contract. The key invariant is never executing the protected operation without a valid decision.

### 6.2. Context is a lifecycle-managed resource

In thread pools or reused workers, tenant, identity, correlation ID, and permission contexts may reside in thread-local storage or task attachments.

Requirements must specify:

- Which sources may create or propagate context.
- Which component owns setting and restoring context.
- When context is cleared or restored to prior state.
- How to prevent reusing an execution unit when cleanup fails.

Never clear variables only on the success path. Every controlled exit—validation errors, timeouts, and cancellations—must follow the lifecycle.

Never arbitrarily clear resources or global contexts owned by other components. Boundaries restore what they set and escalate cleanup errors per policy.

### 6.3. Propagating context does not equal granting permissions

Workers may receive identity, tenant, and job ID references from messages, yet must not assume everything remains valid. Verify origin, scope, and current preconditions per requirements.

An old authorization decision may prove only why the job was originally accepted. Reading or publishing later must satisfy current policy, especially after permission revocation.

## 7. Preserving accurate state across side effects

### 7.1. Catch boundaries are not rollback boundaries

| Failure point | Possible state | Boundary behavior to specify |
| --- | --- | --- |
| Before authorization | No protected operation occurred | Return error, create no sensitive side effects |
| In uncommitted transaction | Uncommitted changes inside transaction | Roll back transactional portion |
| Commit outcome unknown | Write may have succeeded | Keep unknown state, reconcile |
| After commit, before response | Durable job may already exist | Do not create new job; use deduplication ID |
| After file write, before publish | Unpublished artifact exists | Keep quarantined, reconcile, or expire on schedule |
| After handoff | Recipient may hold data | Do not claim full reversal; investigate and limit impact |

Adding an outer catch block neither extends transactions nor makes non-transactional external systems atomic.

### 7.2. Idempotency per logical job

Logical job IDs stay constant across attempts. Attempt IDs change to distinguish runs, diagnostics, and retries. Idempotency keys need clear scope, such as caller identity, tenant, and operation type.

Example requirement: within the published deduplication window, concurrent requests with identical keys and payloads never create a second logical job. Returning status or results still verifies current permissions.

Boundaries never swap keys on failure to "start fresh." When outcomes are unknown, reconcile first or reuse the same key per contract.

### 7.3. Intent, execution, and outcome are distinct evidence

For sensitive data releases, durable recording of intent or decisions may be required before opening download access. However, a "permitted to publish" record does not prove the recipient finished downloading.

Designs must separate milestones, operation IDs, and observation points. If a process crashes between milestones, reconcilers reconcile and retain unknown states when evidence is lacking. Never invent fake success events to fill gaps.

## 8. Asynchronous work, cancellation, and streaming

### 8.1. Catching at scheduling does not cover execution

Example lacking a boundary for the actual work:

```text
try:
    executor.submit(createReport)
catch:
    return safeError
```

This catch can handle synchronous submission failures. It does not intercept exceptions thrown later when `createReport` runs on another execution unit.

Provide a boundary at the execution site or an observation mechanism guaranteed to have a handler. Promises, futures, callbacks, or messages need clear termination, failure, and cancellation contracts.

Work detached from a request needs its own ID, owner, durable state, and access policy. Never pass live request objects or implicit permission contexts and keep them indefinitely.

### 8.2. Per-attempt worker boundaries

Each run must follow defined policy:

1. Verify message, logical job, and scope.
2. Establish fresh context, deadline, and resource bounds.
3. Check current permissions and preconditions at required points.
4. Process job, update state, and enforce deduplication.
5. Record outcome appropriately before acknowledging message per contract.
6. Release owned resources, restore context, and decide reusability.

Duplicate messages create no new logical jobs. Schema-invalid or unqualified messages must not retry infinitely merely because the boundary caught an error.

If sending messages to quarantine, define access permissions, retention, and handling owners. Quarantines can also hold personal data or secrets.

### 8.3. Cancellation is a contract state

Boundaries must distinguish user cancellation, deadline expiry, disconnect, and process shutdown. Each cause may dictate different behavior.

Never swallow cancellation or interruption signals and continue calling dependencies normally. Propagate cancellation per the API and runtime in use; already-completed work or side effects still require reconciliation.

For instance, a client disconnecting after durable job acceptance does not mean the user asked to delete the job. UIs must display authoritative state upon reconnect.

### 8.4. Streaming has a point of no return

Before sending headers and body, APIs can return approved error envelopes. Once streaming begins, switching to a new JSON error response is generally impossible.

Contracts must specify stream abort behavior, incomplete-output signaling, and retry conditions. Never append stack traces or error JSON to the end of report files.

For sensitive data, prefer completing artifacts in an unpublished staging area before opening downloads under defined conditions. Partial releases require dedicated data-scope and evidence design; deleting a file later does not retract already-sent bytes.

## 9. Cleanup, resource limits, and boundary failures

### 9.1. Resource ownership

Every resource needs a lifecycle owner: connections, transactions, streams, temp files, semaphores, leases, or execution contexts. Boundaries close or return what they own without arbitrarily closing shared pools.

Cleanup rules must cover success, failure, and cancellation within controlled scope. Inspect more than connections: stale permission contexts or sensitive temp files are also leftover state.

If cleanup fails:

- Preserve original error info and log cleanup failure on appropriate channels.
- Do not reuse execution units whose sensitive context failed safe restoration.
- Hand off isolation, revocation, or restart responsibilities to supervisors or operational mechanisms.
- Reconcile out-of-process resources via leases or scheduled sweeps where applicable.

Never assume `finally` always runs during sudden process kills or severe infrastructure outages.

### 9.2. Cleanup also needs bounds

An unbounded cleanup step can tie up service threads and spread outages. Enforce time budgets, incomplete states, and handoff owners when budgets expire.

Never force a sensitive cleanup action to report "cleaned" just to beat a deadline. For example, a timed-out file deletion must retain a reconciliation reference rather than claiming the file is gone.

### 9.3. Fallbacks must not widen failures

Fallbacks should have minimal dependencies and bounded resources. For instance, when a reporting service fails, the UI displays unavailable status without re-querying the broken service on every render.

Never use fallbacks that read from other tenants, dump unverified cached data, or skip authorization checks. If cached data cannot be verified as belonging to the current identity and scope, do not display it.

Boundaries cannot protect other tenants if the system shares an unbounded queue and one saturated pool. Flows need concurrency limits, deadlines, sizes, and load isolation suited to risk.

### 9.4. Untrustworthy processes

An application error can end within request scope. Failures corrupting the runtime or shared state may require stopping service and restarting.

Never catch every error class and keep running as if healthy. Recovery scope depends on the runtime environment; outermost boundaries and supervisors need clear ownership for unrecoverable local failures.

## 10. Public disclosure, logging, and audit

### 10.1. Public results require contracts

Unexpected error example before response commit:

```json
{
  "error": {
    "code": "COMMON.INTERNAL_ERROR",
    "message": "Unable to complete the request.",
    "requestId": "req_18dca7"
  }
}
```

Never put stack traces, SQL, tokens, file store paths, or raw exception messages into responses. Correlation IDs must come from or be normalized by trusted sources and grant no access rights.

A generic error code does not prove an operation did not run. For write operations, handling guidance links to status, idempotency, and reconciliation.

Outermost boundaries emit minimal responses when primary mappers or serializers fail, within protocol limits. Never recurse infinitely calling the broken error handler.

### 10.2. Minimal per-stage evidence

Internal event example:

```json
{
  "eventType": "BOUNDARY_EXIT",
  "boundary": "REPORT_JOB_ATTEMPT",
  "jobRef": "job_48bc",
  "attemptRef": "try_03",
  "requestId": "req_18dca7",
  "stage": "ARTIFACT_CREATION",
  "outcome": "FAILED_BEFORE_PUBLICATION",
  "cleanupState": "COMPLETED",
  "publicCode": "COMMON.INTERNAL_ERROR",
  "internalReason": "STORAGE_WRITE_FAILED"
}
```

Record `FAILED_BEFORE_PUBLICATION` only with proper evidence about the publication milestone. If unknown, preserve unknown state and reconciliation references.

Log using allowlisted fields; omit full inputs, queue messages, tokens, or report contents. Internal cause sets must be controlled, with lookup permissions scoped by role and tenant where applicable.

A failure-intercepting boundary can emit the authoritative exit event. Inner components can attach diagnostic context, avoiding every layer re-logging the same full stack trace and payload.

### 10.3. Logger failures and mandatory audit

Distinguish:

| Channel | When channel fails | What must hold |
| --- | --- | --- |
| Routine operational telemetry | Use bounded buffers or policy sampling | Avoid error loops or resource exhaustion |
| Sensitive diagnostics | Reduce collection, emit references or health signals | Never push secrets to public channels |
| Mandatory publication audit | Keep unpublished if designed durability evidence is missing | Never open new download access via fallback paths |

Never call the failing logger recursively forever. When unable to write events, emit independent health signals if possible; never equate absence of logs with absence of errors.

Audits of intent, decision, and outcome must be separated. Lost responses from download gateways or external systems require reconciliation rather than recording absolute success or failure automatically.

## 11. Pseudocode boundary structure

```text
runBoundary(rawInput):
    frame = enterIsolatedExecutionFrame()
    candidate = NONE
    cleanupReport = NOT_RUN

    try:
        input = validateWithinLimits(rawInput)
        principal = authenticate(input)
        scope = requireValidAuthorization(principal, input)
        candidate = executeWithDeclaredStateAndSideEffects(frame, input, scope)
    catch ExpectedApplicationFailure failure:
        candidate = classifyKnownFailureWithoutLeakingDetails(failure, frame)
    catch UnexpectedApplicationFailure failure:
        candidate = classifyUnknownFailureWithStateEvidence(failure, frame)
    finally:
        cleanupReport = releaseOwnedResourcesWithoutMaskingPrimaryFailure(frame)
        restoreReport = restorePriorExecutionContext(frame)

    return finalizeOutcomeUnderApprovedPolicy(
        candidate, cleanupReport, restoreReport, frame
    )
```

This is a responsibility model, not runnable code, and does not claim to catch every runtime failure.

Functions require dedicated contracts:

- `enterIsolatedExecutionFrame` sets no default privileged identity or tenant.
- Execution functions define transactions, idempotency, commit points, and publication points.
- Error classification preserves differences between not started, confirmed, and unknown.
- Cleanup and restoration report explicit outcomes without masking root causes.
- Finalization emits only outcomes permitted by actual state; failed post-commit cleanup never counts as proof the transaction rolled back.
- If context restoration fails, the execution unit must not serve subsequent work until safe conditions hold.
- If boundary steps themselves cannot complete, parent boundaries or supervisors take over.

Contract-mandated finalization steps must finish before committing corresponding success responses. For already-streamed data or external side effects, apply milestone contracts rather than promising response rewrites or complete reversals.

## 12. Sample security requirements suite

Requirements apply to the example report-export flow. Owners coordinate implementation and supply evidence; this does not mean only one component participates.

| ID | Requirement and measurable criteria | Risk | Enforcement point, owner |
| --- | --- | --- | --- |
| EB-01 | Every API entry, job attempt, and publication point has a boundary profile stating error scope, context, resources, state, and escalation | R-01, R-07 | Architecture map; design and API teams |
| EB-02 | Without valid allow decisions, do not read report data, create exports, or grant new download rights; dependency errors trigger no default privileges | R-02, R-08 | API, worker, download gateway; authorization team |
| EB-03 | Each work unit establishes its own scope; every controlled exit restores context before reuse; restoration failures quarantine unit | R-03 | Executors, middleware, workers; platform team |
| EB-04 | Boundaries distinguish not started, confirmed, and unknown; never auto-retry with a fresh job key when outcome is indeterminate | R-04 | State store, API, worker; jobs team |
| EB-05 | Return no stack traces, SQL, tokens, or internal paths; API error bodies at most 2 KiB matching approved public schema | R-01, R-06 | Gateway, parser, handlers, serializer; API team |
| EB-06 | Every async task has an execution-site boundary and outcome consumer; duplicate messages keep logical job ID and never duplicate publication | R-04, R-07 | Scheduler, consumer, state store; worker team |
| EB-07 | Boundary-owned resources are released or handed off with tracking on all controlled exits; cleanup errors never mask primary failure | R-03, R-05 | Resource managers and supervisors; platform team |
| EB-08 | Every flow has deadlines, concurrency caps, and bounded queues; fallbacks never drop permissions or hammer failing dependencies infinitely | R-02, R-05 | Pools, queues, adapters; operations and platform teams |
| EB-09 | Exit events link boundary, stage, job/attempt IDs, and outcome; allowlisted fields only, no secrets or full payloads | R-06, R-07 | Loggers, collectors, lookup auth; operations team |
| EB-10 | Missing mandatory durable audit blocks new download access; logger errors never recurse or push secrets to public channels | R-02, R-06 | Release gate, audit store, fallbacks; export team |
| EB-11 | Once streaming begins, errors never append stack traces or JSON envelopes to content; contract enables detecting incomplete output | R-01, R-04 | Download gateway and clients; data and UI teams |
| EB-12 | After resets, rollbacks, or recovery, unreconciled sensitive jobs remain unpublished; verify permissions and external state before reopening | R-04, R-08 | Runbooks, reconcilers, supervisors; operations team |

EB-01 needs an actual entry-point inventory, not just a conceptual diagram. EB-08 must be concretized per environment. For instance, job-submission requests have a **2-second** deadline and job attempts have separate deadlines; never apply that request cap to long file generation.

Concurrency limits must be tested under controlled load. A number detached from configs, tenant scopes, or resource capacity cannot acceptably verify load isolation.

## 13. Acceptance via failure and side-effect observation

Testing must inspect responses, contexts, data state, resources, and outputs. Seeing "exception caught" alone is insufficient.

| Case | Controlled fault induced | Expected result | Requirement |
| --- | --- | --- | --- |
| AT-01 | Parser, middleware, handler, and serializer faults | Each path has a receiver; zero debug pages, tokens, or public stack traces | EB-01, EB-05 |
| AT-02 | Authorization checker times out or returns invalid result | No protected operation or fallback privilege executed | EB-02 |
| AT-03 | Run tenant A then tenant B sequentially on reused execution unit, mixing errors and cancels | B receives none of A's identity, scope, data, or correlation IDs | EB-03, EB-07 |
| AT-04 | Force context restoration to fail | That unit serves no subsequent work until safe conditions are met | EB-03 |
| AT-05 | Commit job then drop response | Job remains reconcilable; no second logical job auto-created | EB-04 |
| AT-06 | Lose connection when commit outcome is unclear | Preserves unknown state until sufficient evidence exists | EB-04 |
| AT-07 | Task throws error after successful scheduling | Execution-site boundary catches error with state and receiver | EB-06 |
| AT-08 | Worker crashes after file write, before message ack; later receives duplicate | Unqualified file stays unpublished; no duplicate publication outside contract | EB-06, EB-10 |
| AT-09 | Connection, stream, or lease cleanup fails | Original error stays traceable; unreleased items have owner and state | EB-07 |
| AT-10 | Prolonged slow dependency and traffic spike from one tenant | Deadlines, queues, and limits hold; impact on other tenants within approved thresholds | EB-08 |
| AT-11 | Logger or mapper fails while handling primary failure | Bounded fallback, zero recursion, zero internal detail leaks | EB-05, EB-09, EB-10 |
| AT-12 | Both audit store and approved buffer fail to write | No new downloads opened without audit preconditions | EB-10 |
| AT-13 | Interrupt mid-file stream | Client detects partial output; no stack trace or JSON error injected into file | EB-11 |
| AT-14 | Restore snapshot prior to permission revocation then replay jobs | No publication under stale permissions; reconcile before reopening | EB-12 |
| AT-15 | Report UI region fails while holding cached data from prior identity | Fallback shows no wrong-identity data or spawns new jobs | EB-02, EB-03, EB-08 |
| AT-16 | Kill process abruptly at critical milestones | External system or reconciler picks up incomplete work; does not rely solely on `finally` | EB-06, EB-07, EB-12 |

AT-10 needs concrete environment, background load, request types, and impact thresholds. For instance, a benchmark may require control-tenant error rates not to exceed approved limits when a test tenant hits its cap. Never generalize single-box test results into absolute multi-tenant isolation guarantees across all infrastructure.

For AT-03, test both sequential reuse and concurrent execution. For lost-response tests, inspect data stores, queues, files, and download permissions; error responses alone do not prove absence of side effects.

Use synthetic data and controlled environments for fault injection. Retain only necessary evidence with matching permissions and retention schedules.

## 14. Operational observability and recovery

### 14.1. Metrics reflecting boundary limits

Operations teams should track:

- Failure counts by boundary, stage, and controlled outcome group.
- Units quarantined due to incomplete context or cleanup restoration.
- Jobs with unknown outcomes and age of jobs awaiting reconciliation.
- Queue depth, wait times, concurrency levels, and deadline-exceeded counts.
- Log drops, mandatory audit status, and freshness of last successful reconciliation.

Never put `requestId`, learner IDs, or free-form exception strings in metric labels. Detailed queries belong in appropriately authorized stores.

Low error rates do not prove safe boundaries if errors are swallowed or background tasks go unmonitored. Health signals are needed for supervisors, loggers, and reconcilers themselves.

### 14.2. Recovery conditions

When a boundary cannot finish reliably:

1. Identify affected units and block unverified sensitive activities.
2. Preserve IDs, state timestamps, and minimal evidence without asking users to resend secrets.
3. Reconcile transactions, outboxes, workers, artifacts, download rights, and current authorization sources.
4. Separate confirmed states from unknowns.
5. Restore resources or restart per runbook.
6. Reopen only after boundary preconditions are verified.

Resetting the UI does not erase server state. Restarting workers does not prove prior messages never ran. Restoring databases does not auto-sync file stores, download rights, or external recipients.

### 14.3. Honest reconstruction

When adding post-incident evidence, document reconstruction source, timestamp, and remaining unknowns. Never fabricate events to make run counts match file counts.

Temporary files and quarantined messages need expiration schedules. Restoring service availability does not permit retaining incident diagnostics indefinitely.

## 15. Common design mistakes

| Mistake | Why risky | Fix |
| --- | --- | --- |
| Treating one big catch as sufficient isolation | Misses cross-thread work, resources, or permissions | Define unit, errors, ownership, and escalation |
| Falling back to system account on authz error | Opens privilege-escalation path | Require valid decision prior to operation |
| Clearing tenant context only on success | Subsequent requests can inherit stale scope | Restore on all exits; quarantine on failure |
| Catching error and re-running whole job | Can repeat committed or handed-off parts | Idempotency and state-driven reconciliation |
| Cleanup masks original exception | Loses root cause and misstates outcome | Preserve primary error alongside cleanup report |
| Fallback hits same failing dependency infinitely | Prolongs outage, exhausts resources | Minimal dependencies and finite budgets |
| Logger failure logs back to itself infinitely | Recursive errors and resource exhaustion | Bounded degraded channel, independent health signals |
| Returning 200 with empty data on any error | Hides failures and misleads client business logic | Public results match contract |
| Treating file deletion as data retraction | Does not retract already-downloaded bytes | Publication milestones, access controls, and incident handling |
| Trusting `finally` always runs | Misses process kills and infrastructure crashes | Reconcilers, leases, and external recovery |
| Boundary reset suffices to resume safely | Permissions, context, or state may be stale | Explicit reopening checks |

## 16. Applied exercise

An API catches all exceptions and returns a generic error. However, it passes tenant via thread context, clears it only on the success branch, and schedules workers inside the same try block. Workers publish files before writing audit. On client timeouts, the UI creates a new job using a fresh key.

Design:

1. A boundary map from gateway to file download, noting units and handoff points.
2. Invariants for identity, tenant, permissions, and data publication.
3. States for pre-commit, post-commit, and indeterminate outcomes.
4. Six requirements with IDs, conditions, behaviors, limits, and evidence.
5. Tests for context reuse, async errors, cleanup failures, logger errors, and duplicate messages.
6. Recovery criteria after process crash between file write and publication.

When self-assessing, check whether boundaries preserve permissions, limit disclosure, manage resources, and truthfully reflect state. Every claim of fault isolation must tie to an enforcement point, observation scope, and verifiable evidence.
