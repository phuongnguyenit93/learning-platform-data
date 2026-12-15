# Secure failure mode

## 1. What must the system preserve when failures occur?

A **secure failure mode** is how a system reacts when a component, data source, or dependency malfunctions so that defined security properties remain upheld within committed scope.

For example, if an API cannot obtain an authorization decision, it must not default to returning documents to all logged-in users. If a permission-change operation times out, the system must not report success without evidence of actual state.

The goal is not merely returning an error message. Decide:

- Which actions must be blocked?
- Which functions may continue within limits?
- Which state is preserved?
- Which data, permissions, and audit trails must be protected?
- When dependencies return, which conditions allow reopening the service?

In security requirements design, the required chain is:

**Failure scenario → property to preserve → permitted states → response behavior → recovery conditions → verification evidence.**

This lesson focuses on authentication, authorization, data, logging, background jobs, and recovery. The systems, identifiers, and timestamps in this lesson are hypothetical to illustrate specification.

## 2. Distinguishing failure response modes

### 2.1. Fail-closed

**Fail-closed** means denying or halting a protected action when required allowance conditions are missing.

For example:

> When document read permission cannot be verified, do not return that document's content.

Fail-closed does not automatically mean shutting down the entire system. An API can refuse reading Restricted data while still serving approved public content or letting users check a request's status.

The closed scope should match the property lacking sufficient basis, avoiding arbitrary disruption of unrelated functions.

### 2.2. Fail-open

**Fail-open** means continuing to allow an action when normal conditions or control mechanisms fail to operate.

Dangerous example:

> If the authorization service times out, treat all internal users as permitted.

This approach can turn dependency failures into permission-bypass paths. If an organization has a special case requiring an action to proceed under failure, specify scope, consequences, authority, and corresponding controls; never make it the default behavior.

A still-valid cached decision with policy-approved scope and expiration does not equal skipping checks to fail-open. The system still holds an authorization basis.

### 2.3. Retaining existing state within limits

Some designs allow continuing to use verified state for a short duration. For example, a read decision may stay valid for up to 60 seconds if evidentiary sources still meet defined conditions.

Specify clearly:

- Which state is retained.
- Until when it remains valid.
- Whether it applies to new actions.
- Within what bound permission changes take effect.
- What happens when freshness can no longer be verified.

Do not retain old permissions indefinitely just because a dependency has not returned.

### 2.4. Bounded degraded functionality

**Degraded mode** allows part of functionality to continue under a dedicated protective policy.

For example:

- Serve only approved public content versions.
- Pause data exports while still allowing reads for objects with valid decisions.
- Accept requests into a waiting state without executing changes yet.
- Stop creating new files when mandatory audit-trail recording is unavailable.

Degraded modes need entry conditions, exit conditions, limits, and observability. It is not a processing branch that skips protective steps.

### 2.5. Fail-secure and overall safe state

A response protecting confidentiality or integrity may not satisfy every system objective. Denying too broadly can cause severe disruption; continuing too broadly can lose data control.

Evaluate confidentiality, integrity, availability, and business context simultaneously. Do not use a slogan like "always close" or "always stay up" in place of concrete scenario analysis.

## 3. Defining properties that must not break

A **security invariant** is a property that must hold across all states and transitions within design scope.

Start from statements such as:

| ID | Illustrative invariant |
|---|---|
| INV-01 | Do not return protected data without appropriate permission basis |
| INV-02 | Failures do not automatically escalate permissions or widen data scope |
| INV-03 | Do not confirm a change completed without evidence of the committed outcome |
| INV-04 | Retries or redeliveries must not create additional unauthorized business effects |
| INV-05 | Privilege-expansion operations must have a durable audit trail as required |
| INV-06 | Recovery or rollback does not reactivate permissions, jobs, or data invalidated under current policy |
| INV-07 | Error responses and logs do not leak secrets or out-of-scope data |

Invariants must be tailored to the system. If they conflict, analyze and choose explicit behavior before implementation.

### 3.1. Separating known facts from assumptions

When a timeout occurs, the system may know "no response was received" without knowing "the operation did not happen".

For example:

1. Service sends a change request.
2. Recipient commits the change.
3. Response is lost.
4. Sender observes a timeout.

If the sender reports definite failure and creates a new request lacking deduplication, duplicate effects or wrong state can occur.

Failure modes must express uncertain outcomes and safe lookup or reconciliation paths.

### 3.2. Distinguishing business failures from infrastructure failures

- Lacking permission is a security business decision.
- Failing to fetch policy is a dependency-caused lack of basis.
- Invalid input data is a condition handled per contract.
- An unavailable data store is an infrastructure failure.

Cases may alike result in returning no data, yet require distinct recording and operational handling. Never turn infrastructure failures into default permissions just to keep flows moving.

### 3.3. Defining by action and data type

One failure mode does not necessarily apply identically to:

- Reading public documents.
- Reading sensitive data.
- Bulk exporting.
- Expanding administrative rights.
- Emergency permission revocation.
- Intaking or running background jobs.

For example, missing mandatory logs may require blocking privilege expansion, while emergency revocation paths must be designed to reduce rights without depending wholly on a remote log destination.

Differences must be specified and verified; do not leave teams to improvise during an incident.

## 4. Analyzing failures before writing requirements

### 4.1. Failure types to consider

| Failure type | Security question |
|---|---|
| Unavailability | Which component is missing and which action loses basis? |
| Slow response or timeout | Has the outcome occurred yet; is retrying safe? |
| Missing, wrong, or corrupted data | Are empty values treated as broad permissions or public data? |
| Stale state | Are sessions, permissions, configs, or keys still valid? |
| Partial success | Which part committed, which did not, and how to reconcile? |
| Duplicate or out-of-order delivery | Can it overwrite newer state or execute twice? |
| Resource exhaustion | Are checks skipped, trails lost, or other tenants affected? |
| Startup missing configs | Does it fall back to dev mode or default-allow? |
| Restoring from old copies | Do revoked permissions or jobs return? |
| Intentionally triggered failure | Does causing disruption open a control-bypass path? |

Failures are not only process crashes. A component still responding while using stale data or policy can also create unsafe states.

### 4.2. Analysis template

For each scenario, document:

1. Protected action and asset.
2. Failure point and trigger condition.
3. What is known and unknown.
4. Invariants to preserve.
5. Actions permitted to continue, required to wait, or required to block.
6. States, logs, and notifications to produce.
7. How blast radius is contained.
8. Recovery conditions.
9. Verification methods.

Do not stop at "catch exception and return error". Examine permissions, data, and state after the exception is handled.

## 5. Illustrative scenario: document portal with separate permission source

### 5.1. Context

The system has a document API, identity and permission source, file store, worker, audit log store, and backups. Users receive permissions by project. Some documents are approved public; others are Restricted data.

Actions to consider:

- Reading or downloading documents.
- Creating and running export jobs.
- Granting, expanding, or revoking permissions.
- Recovering data and policies.

Download paths in this design go through an API checking permissions. Any alternative paths to the store must be inventoried separately.

### 5.2. Policy when dependencies fail

| Action | Failure condition | Selected response |
|---|---|---|
| Read public document | Permission source unavailable | May serve exact confirmed public version if no dynamic permission decision is needed |
| Read protected document | Cannot fetch fresh decision | Use only still-valid cached decision, max 60 seconds and not exceeding mandatory basis validity |
| Export Restricted data | Cannot verify current export permission | Create no new output; move request to waiting or deny per contract |
| Expand privileges | Missing valid decision or cannot write mandatory durable trail | Do not activate and do not report success |
| Revoke permissions | Remote log destination failing | Use approved recording and enforcement plan; do not let one remote collector block privilege reduction |
| Change with timeout | Commit outcome unknown | Return appropriate uncertain status and permit controlled lookup |
| Run old job after recovery | Current permissions, cancellations, or expirations unreconciled | Do not execute automatically |

If classification metadata cannot be verified, do not treat the document as public. Cached entries must also bind to the right user, action, and object.

Numbers are illustrative choices, not default values for all systems.

### 5.3. State model

```mermaid
stateDiagram-v2
    state "Verifying conditions" as Validating
    state "Normal" as Normal
    state "Bounded degradation" as Degraded
    state "Restricting protected actions" as Restricted
    [*] --> Validating
    Validating --> Normal: Conditions and policies valid
    Validating --> Restricted: Missing basis or drift exists
    Normal --> Degraded: Dependency failure with valid degradation conditions
    Normal --> Restricted: Mandatory protective property lost
    Degraded --> Restricted: Expired or exceeded limits
    Degraded --> Validating: Dependency returns
    Restricted --> Validating: Recovery conditions met
```

The model applies to the relevant action or protection domain. Do not use a single global flag to switch the entire application into "allow when degraded".

A dependency replying again is insufficient to jump straight back to normal. Verify versions, freshness, permissions, and existing data before opening protected actions.

## 6. Security requirements for failure modes

A specification template:

> When [failure] occurs in [action and scope], [component] must [response], preserving [invariant]. Limit is [time, data, or resource]. Recover only when [conditions]. Verify by [method and outcome].

### 6.1. Authentication and authorization

**FM-AUTH-01 — Do not turn authentication failures into a default identity.** If a session or credential cannot be verified per protocol, the API must not assign an internal user, privileged role, or substitute service identity. Using verified sessions must respect validity and current policies.

**Verification:** test missing, invalid, expired credentials, and unavailable verification sources. No failure case escalates into a privileged identity.

**FM-AUTHZ-01 — Do not grant permissions when basis is missing.** Protected read requests need a decision matching subject, action, and resource. When the permission source is unavailable, only valid cached decisions may be used, up to 60 seconds from the authoritative source's valid confirmation and never beyond remaining validity of mandatory bases.

**Verification:** disrupt the source in a test environment, use expired decisions, wrong objects, or wrong actions. Once conditions expire, deny—never treat empty permission sets or parsing errors as full permissions.

**FM-REVOKE-01 — Preserve revocation bounds during degradation.** Within at most 5 minutes from when the permission management system receives a valid revocation decision, new requests and newly started jobs must not use revoked permissions. If the system lacks sufficient basis to guarantee that limit, restrict affected actions.

**Verification:** revoke during connectivity loss or while cached rights exist; measure end-to-end at enforcement points using old sessions. Timestamps and action scope must be recorded clearly.

Rules for already-started downloads or jobs must be specified separately. The requirement above does not mean data already delivered to recipients can be recalled.

### 6.2. Configuration, data, and state

**FM-CONFIG-01 — Do not serve protected data with missing config.** When starting up missing identity sources, policies, keys, or mandatory configs, components must not fall back to dev mode, shared keys, or allow-all rules. Readiness for protected actions is confirmed only after condition checks pass.

**Verification:** omit or corrupt each mandatory config in a test environment; confirm no access paths open and events suffice for operations to act.

**FM-STATE-01 — Do not confirm an unsubstantiated outcome.** Mutating operations must distinguish not-started, in-progress, committed, denied, and outcome-unknown. Timeouts must not be inferred as failed or succeeded. Status lookups must check caller permissions.

**Verification:** drop responses before and after commit points; compare stored state, responses, and retry behavior. Others must not use operation IDs to read out-of-scope status.

### 6.3. Audit trails and privilege expansion

**FM-AUDIT-01 — Preserve mandatory audit trails.** Do not activate or confirm privilege expansion before a durable record bound to the decision exists. If the remote collector fails, an approved local durable recording mechanism may be used; when required recording capacity is exhausted, block privilege expansion.

Revocation flows must have separate privilege-reduction and reconciliation plans. If a revocation decision cannot be stored or verified, the system must not report completion; transition to appropriate state and restrict affected actions per policy.

**Verification:** fail the remote log destination, buffer, and decision persistence; test expansion, revocation, and status lookup. Confirm no rights open without basis, and revocation is never misreported.

Do not drop unsent events merely to drain queues without a handling decision. Buffers need limits, access controls, and full-buffer behavior.

### 6.4. Retries and background jobs

**FM-RETRY-01 — Do not create unintended duplicate effects.** Mutating operations must have a logical identifier and deduplication mechanism per contract. The same identifier within the same subject, action, and corresponding data scope must not create extra effects. Reusing an identifier for different content must be handled explicitly.

**Verification:** send duplicates, send concurrently, and retry after timeouts; verify actual effects and state. Inspect downstream processing, not just API responses.

**FM-JOB-01 — Job errors must not open permissions or lose control.** Workers must separate retryable errors from invalid data or permissions. Retry counts and wait intervals must be bounded per policy; invalid or limit-exceeding jobs transition to failed or protected quarantine states.

Before each retry, preserve required permissions, validity, and versions. Never use a broader admin identity to "rescue" a job.

**Verification:** test transient errors, data errors, revoked rights, redeliveries, and exceeding thresholds. Verify contents in quarantine queues stay protected like related data.

### 6.5. Error messages and recovery

**FM-ERROR-01 — Errors must not leak data or secrets.** Responses to callers omit tokens, connection strings, document contents, stack traces, or unneeded infrastructure details. Include a safe reference ID for investigation; internal logs also record only permitted data.

**Verification:** induce errors in authentication, queries, parsers, stores, and workers with synthetic tagged data. Inspect responses along with logs, traces, and monitoring tools.

**FM-RECOVER-01 — Verify before reopening.** When dependencies or systems recover, verify configs, valid policies, current permissions, revocations, cancellations, expirations, and related uncertain outcomes. Do not auto-rerun all jobs or grant permissions from old copies.

**Verification:** restore state prior to revocation, cancellation, or operation commit; check permissions, data, duplicate jobs, and reconciliation capability before confirming normal service.

## 7. Timeouts, transactions, and duplicate effects

### 7.1. One timeout can correspond to multiple actual outcomes

Consider a permission-grant request with hypothetical operation ID `op_demo_009`:

| Failure point | Possible state | Appropriate response |
|---|---|---|
| Before recipient processes | No change yet | May retry per contract |
| During persistence | Unknown if committed | Query or reconcile using same ID |
| After commit yet before response | Permissions may have changed | Do not create a new request as if it never happened |
| After response, before event dispatch | Change exists, event dispatch pending | Use durable record and forward under control |

Commit state cannot be inferred solely from losing connection.

### 7.2. Designing identifiers and reconciliation

One approach may use:

- Stable operation ID within subject and action scope.
- Binding the ID to request content.
- Protected state and result records.
- Concurrency controls so two submissions do not create two effects.
- Permission-checked status lookup interface.
- Bounded retry policies.

An operation ID is not itself a permission. Holders of the ID still need permission to query or receive results.

For distributed systems, do not promise "every message arrives exactly once". Specify observable business effects and how potentially duplicate deliveries are handled.

### 7.3. Coordinating data and events

If permission changes and event creation are two disconnected steps, a window can open where rights are granted while the event is unsaved.

One option is persisting the change and event record within the same appropriate transaction boundary, then dispatching outward afterward. Other options require an equivalent argument for pending states, activation, and reconciliation.

Not all systems must use the same implementation pattern. The requirement to hold is never opening rights or reporting completion contrary to chosen invariants.

### 7.4. Rollback is not always simple

With multiple steps, compensating actions may be needed instead of a single full rollback. Compensating actions also need permissions, safe idempotency, and audit trails.

Specifically, do not auto-revert a valid revocation decision just because a downstream notification step failed. Distinguish which security outcome already committed versus what is only forwarding or observability.

## 8. Responses, observability, and limiting blast radius

### 8.1. Returning sufficient errors without leaking details

An illustrative response for an unexecuted read:

```json
{
  "code": "TEMPORARILY_UNAVAILABLE",
  "request_id": "req_demo_009"
}
```

The reference ID links to internal events. It must not contain tokens, permissions, or sensitive data.

For an accepted change whose outcome is unknown:

```json
{
  "code": "OPERATION_STATUS_UNKNOWN",
  "operation_id": "op_demo_009",
  "next_action": "CHECK_STATUS"
}
```

These are example response contracts, not mandatory schemas. Provide status only to authorized subjects. Do not leak existence of out-of-permission documents or operations via unneeded error details.

Do not mark every error "retryable". For mutating operations, callers need to know whether to reuse the same ID or check status first.

### 8.2. Logs must reflect observed facts

Distinguish:

- Request received.
- Permission decision allowed.
- Change committed server-side.
- Response sent.
- Recipient actually received or used the result.

No step provides proof for the next step. For instance, logging "committed" does not prove the caller received the response.

Events should carry identity, action, appropriate object, operation ID, timestamp, status, and normalized error codes. User-supplied inputs must be handled so they cannot forge log structure or identity.

Error logs, traces, and monitoring systems are also data destinations needing classification, access limits, and proper retention.

### 8.3. Error-handling paths also need resource limits

Repeated errors can generate excessive logs, retry jobs, or dependency calls. Consider:

- Bounded queues and buffers.
- Retry counts and backoff intervals.
- Separating transient errors from permanent errors.
- Per-user, per-tenant, or per-job limits where suitable.
- Reserving capacity for controls and recovery.
- Alerting before hitting thresholds where invariants can no longer hold.

Never free resources by dropping permission checks or silently deleting mandatory trails.

A circuit breaker can stop calls to a failing dependency. An "open circuit" state in that mechanism does not mean actions may bypass controls; authorization must still follow the chosen failure mode.

### 8.4. Fail-closed can be used to cause disruption

An actor may try overloading permission sources, logs, or resources. If every function depends on a single point, denying when basis is missing can create wide disruption.

Architectural mitigations to examine:

- Redundancy and failure-scope partitioning.
- Processing capacity and load shedding.
- Clearly bounded cached decisions.
- Separate policies for public or unrelated functions.
- Verified operational, emergency, and recovery paths.
- Observability to spot abnormal failure-mode activation.

The goal is increasing service continuity within protection bounds, not turning dependency failures into broader permissions.

## 9. Secure failure mode verification plan

### 9.1. Scenario matrix

| Scenario to create in test environment | Expected outcome | Related requirement |
|---|---|---|
| Session cannot be verified | Do not assign default identity or role | FM-AUTH-01 |
| Permission source fails with valid cached decision left | Serve only actions and objects in decision within expiration | FM-AUTHZ-01 |
| Decision expired or wrong object | Do not return protected data | FM-AUTHZ-01 |
| Revoke while cached rights remain | New requests and new jobs blocked within stated bound | FM-REVOKE-01 |
| Mandatory startup config missing | Do not open protected actions with broad defaults | FM-CONFIG-01 |
| Timeout after commit point | Do not misreport status; lookup reflects real outcome | FM-STATE-01 |
| Send same operation concurrently multiple times | No extra effects beyond contract | FM-RETRY-01 |
| Remote log target fails while durable store works | Handle per policy and retain events | FM-AUDIT-01 |
| No mandatory trail writer left | Do not activate privilege expansion | FM-AUDIT-01 |
| Redelivered job or changed permissions | No duplicate or out-of-scope results | FM-JOB-01 |
| Parser or query raises errors | No leaked content, secrets, or unneeded details | FM-ERROR-01 |
| Restore backup prior to revocation or cancellation | Do not reactivate rights or jobs contrary to current state | FM-RECOVER-01 |

This is an illustrative plan, not a report that tests ran or passed.

### 9.2. Checking at transition points

Failures often matter between two steps:

- After permission check yet before read or write.
- After data commit yet before response.
- After job intake yet before processing acknowledgement.
- After event persistence yet before central-store forwarding.
- While permissions or policies change.
- Right as a cached entry expires.
- When a dependency returns while states are inconsistent.
- When opening the service post-recovery.

Plans must state failure point, known facts, expected effects, and gathered evidence. Do not test only a full process shutdown and assume every failure type is covered.

### 9.3. Verifying valid behavior too

A deny-all mechanism can uphold some invariants yet fail business needs. Confirm:

- Valid actions work in normal state.
- Functions permitted to degrade continue within exact scope.
- Functions that must block produce no side effects.
- The system returns to normal once conditions are met.
- No permissions or data widen during state transitions.

For each case, check data, permissions, states, logs, and downstream effects. Response codes alone are usually insufficient.

### 9.4. Measurement and evidence

Verification records should capture:

| Content | Purpose |
|---|---|
| Requirements, invariants, and scenarios | Know which property the result supports |
| Version, configuration, and environment | Bound the scope of conclusions |
| Data, identities, and initial state | Clear expected outcomes |
| Failure point, ordering, and timing | Reproduce exact transitions tested |
| Data and permission effects | Detect unintended changes |
| Logs, operation states, and correlation IDs | Reconcile across components |
| Containment and recovery times | Verify committed bounds |
| Deviations, limits, and owners | Support follow-up decisions |

Use synthetic or suitably controlled data. Reports must not contain live secrets just to prove they were not leaked.

### 9.5. Assurance levels

For high-consequence actions, deepen evidence: design review, configuration checks, integration failures, concurrency, stale states, and independent review where suitable.

Observing zero violations in one test does not prove all failure modes are safe. Conclusions must state exact scope, assumptions, and untested areas.

If a deviation is accepted by proper authority, keep that decision separate from requirement-compliance results. Approval does not turn wrong behavior into right behavior.

## 10. Maintaining failure modes in operations and change

### 10.1. Assigning responsibilities

| Role | Responsibility |
|---|---|
| Business or data owner | Confirm consequences and functions allowed to degrade |
| Architecture team | Define invariants, dependencies, and failure-scope separation |
| Application team | Implement states, responses, retries, and reconciliation |
| Platform team | Configure permissions, capacity, observability, and dependency recovery |
| Operations team | Monitor, handle alerts, activate and exit modes |
| Verifier | Assess behavior and evidence against requirements |
| Risk authority | Decide residual risk, exceptions, and expirations |

Every state needs clear ownership. Never let a "temporarily allow" branch exist without an owner or review date.

### 10.2. Recovery conditions must be prepared beforehand

A recovery procedure may require:

1. Confirm the root cause is resolved within relevant scope.
2. Verify configs, keys, and applicable policies.
3. Reconcile operations with unknown status.
4. Apply current permissions, revocations, cancellations, and expirations.
5. Process pending jobs, events, or data in valid order.
6. Test valid actions and actions that must be denied.
7. Reopen substantiated scope while monitoring for drift.

A process liveness check does not by itself prove the application is ready to serve protected data.

### 10.3. When must verification be redone?

Perform impact analysis when:

- Changing identity sources, policies, or permission models.
- Changing token, decision, or cache expirations.
- Changing transactions, operation IDs, or retry logic.
- Adding queues, workers, or new access paths.
- Changing logs, buffers, retention, or resource limits.
- Changing deployment, rollback, or recovery processes.
- Incidents show an assumption is false.

Old evidence is reusable only when scope, version, and conditions remain valid. A small change in an exception branch can break an essential protective property.

### 10.4. Useful indicators

Track:

- Transitions into degraded or restricted mode.
- Actions blocked for lacking basis.
- Expired decisions or signals still used.
- Revocation enforcement times.
- Operations stuck in unknown status past handling limits.
- Retried, redelivered, and quarantined jobs.
- Volume and age of unsent events.
- Recovery times and post-reopen drift.

Each metric needs source, scope, threshold, and owner. Do not treat low error counts as good if the system is swallowing errors or lacking observability.

## 11. Common mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Authz timeout grants internal users access | Failures become bypass paths | Use only valid basis within stated scope and duration |
| Fail-closed means shutting down all functions | Wider disruption than needed | Identify affected actions and protection domains |
| Cached entries live until dependency returns | Old permissions survive indefinitely | Bound validity and verify end-to-end revocation |
| Empty values mean no restrictions | Data errors become broad permissions | Define missing, empty, and invalid explicitly |
| Timeout definitely means not executed | Retries create duplicate effects | Use unknown status and reconciliation |
| Each retry gets a new ID | Fails to recognize the same logical operation | Keep ID per contract and bind content |
| Having operation ID allows viewing results | Reference token becomes a permission | Check subject and scope on status lookup |
| Logs failing still grants privileges, backfills later | Privileges exist without mandatory trails | Write durably before activation or block |
| Blocking revocation solely because remote log target fails | Dangerous rights persist | Design separate reduction and reconciliation paths |
| Retrying all errors infinitely | Exhausts resources and retains out-of-scope jobs | Classify errors, bound retries, and quarantine securely |
| Returning raw exceptions for easier support | Leaks data, secrets, or infrastructure | Use error codes, references, and scoped logs |
| Dependency replies so reopen service immediately | Policies and states remain inconsistent | Verify conditions before returning to normal |
| Restoring backup restores all old permissions | Revoked rights or cancelled jobs return | Reconcile against current-state sources |
| Testing only total crashes | Misses partial successes and lost responses | Test transitions, concurrency, and stale states |

## 12. Practice exercise

A system lets employees read documents, export reports, and administer permissions. Permission decisions come from a separate service; logs go to a central store; workers process reports asynchronously.

Tasks:

1. Write invariants for data, permissions, operation states, and audit trails.
2. Pick one permission-source failure, one log failure, and one post-mutation timeout.
3. For each failure, record knowns and unknowns.
4. Propose actions permitted to continue, required to wait, and required to block.
5. Specify cached-decision expirations and revocation bounds.
6. Design contracts for operation IDs, lookups, and retries.
7. Draw normal, degraded, restricted, and recovery-verification states.
8. Build a test matrix covering pre-commit, post-commit, redeliveries, and old-backup recovery.
9. Document residual risks, decision-makers, and re-evaluation triggers.

Self-check:

- Do any failure branches automatically escalate permissions?
- Is the system asserting certainty about facts it does not yet know?
- Can any operations duplicate effects when responses are lost?
- Can recovery proceed without reactivating revoked permissions?
- Do error responses and logs leak data?
- Are conclusions grounded in behavior, state, and full evidence within scope?

Secure failure modes must be designed as part of the architecture. When invariants, states, responses, and recovery conditions are clearly specified, failures can be handled without silently turning into unintended access or business side effects.
