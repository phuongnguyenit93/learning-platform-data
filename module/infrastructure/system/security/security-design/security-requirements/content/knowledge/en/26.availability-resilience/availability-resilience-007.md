# Circuit breaker

## 1. From availability goals to security requirements

A circuit breaker is a mechanism that temporarily stops forwarding additional calls to a dependency showing signs of failure, then permits bounded trial calls to evaluate recovery. It prevents an outage in an external service from continuing to drain the caller's resources. The model typically has three states: `CLOSED` permits calls, `OPEN` blocks calls, and `HALF_OPEN` allows a limited number of trials. This is central to the [Circuit Breaker pattern in Azure Architecture Center](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker).

In the Availability and Resilience chapter of the security requirements module, the learning objective is turning "the system must survive dependency outages" into an explicit contract covering scope, timing, resources, security decisions, and test evidence. Installing a library and keeping default settings does not define that contract.

A circuit breaker can protect availability, yet its fallback can also create a control-bypass path. If the authorization service slows down and the application returns `ALLOW` to avoid errors, the application turns an infrastructure incident into unauthorized data reading. If the application returns fast yet sent a payment transaction twice, integrity is likewise compromised.

A complete requirement must answer:

- Which dependency and operations are protected? Do failure boundaries align with tenant, region, and resource boundaries?
- Which failures are recorded? How many samples, over what interval, and with what comparison operators trigger opening?
- When the circuit is open, what result do users receive and which tasks actually execute?
- How are timeouts, concurrency, retries, and queues bounded before the circuit opens?
- What conditions permit returning to normal operation? What is total trial traffic across multiple instances?
- How can we prove that degradation neither grants extra permissions, loses data, nor hides incidents?

Numbers, requirement IDs, and policies below are design examples for a hypothetical learning platform. They must be calibrated to measurements and risk acceptance of the specific system, and are not standard thresholds for all services.

## 2. Running scenario and risks to control

A learning platform has an API serving multiple organizations. When loading a lesson, the API checks access permissions via a policy service. The homepage calls a content recommendation service. When receiving assignments, the system calls a malware scanner before letting instructors download files. Some administrative actions require MFA via an identity provider.

Suppose the recommendation service stops responding for 20 seconds. If each request holds a thread and a connection throughout the wait, the homepage can exhaust the pool needed by the login API too. On the other hand, when the policy service stops responding, continuing to serve private documents violates access conditions. The same type of network error requires different permitted degradation outcomes.

| Risk ID | Progression | Affected asset or property | Requirement direction |
|---|---|---|---|
| R-CB-01 | Hanging dependency exhausts shared pool | Availability of other APIs | Timeouts, bulkheads, circuits scoped to failure domain |
| R-CB-02 | Policy fallback self-allows | Private data, tenant isolation | Never execute operations without a valid permission decision |
| R-CB-03 | Retries and probes from many instances surge simultaneously | Dependency recovery capability | Retry budgets, probes, jitter, and bounded load ramp-up |
| R-CB-04 | One tenant triggers many errors to open a shared circuit | Availability of remaining tenants | Error classification, abuse limits, appropriate circuit scope |
| R-CB-05 | Timeout after task already processed, followed by resend | Transaction integrity, provisioning, or tuition recording | Idempotency and reconciliation of undetermined outcomes |
| R-CB-06 | Cache fallback uses wrong tenant or revoked permissions | Confidentiality and authorization | Cache constraints, freshness, permitted operations |
| R-CB-07 | Uncontrolled force-close or threshold edits | Operational control, resources | Authorization, auditing, and override expiration |
| R-CB-08 | Dashboards record only successful fallback responses | Incident detection and investigation capability | Separate dependency outcomes, fallbacks, and business outcomes |

Threat modeling must cover both unintentional faults and intentional error generation. A user can send bad requests to generate `403`; operators may set overly large timeouts; a compromised dependency may return bad data while still using HTTP `200`. Circuit breakers observe configured technical signals; they do not prove correctness or trustworthiness of every response.

## 3. State contract and what opening the circuit means

Two uses of "open" must be distinguished. Circuit `OPEN` means stopping further calls to a dependency. In security, "fail open" usually means continuing to permit an action when a security control fails. An open circuit can fully pair with a policy denying access to protected resources.

The diagram below is this lesson's illustrative contract, not imposed verbatim on every library:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Sufficient samples and >= threshold
    OPEN --> HALF_OPEN: Cooldown elapsed and eligible trial arrives
    HALF_OPEN --> CLOSED: Enough trials pass recovery policy
    HALF_OPEN --> OPEN: Trial fails or evaluation times out
```

| State | Dependency call permission | Outcome for uncalled requests | Conditions to specify |
|---|---|---|---|
| `CLOSED` | Further evaluated by deadlines, quotas, and bulkheads | May be blocked by other controls | Sampling, outcome recording, and state transitions |
| `OPEN` | Start no new calls through this circuit | Permitted fallback or temporary error | Open duration, timer, which request triggers trial step |
| `HALF_OPEN` | Only slots holding trial permits | Do not wait indefinitely for permits | Trial count, concurrency, timeout, and close/re-open criteria |

Opening a circuit typically does not abort already-started calls. Therefore, "zero requests reach the dependency after open time" is overly broad if counting in-flight calls. Requirements should measure **new calls started after the circuit denies a permit**, while specifying timeouts and resource cleanup for old calls.

Handling late-arriving responses must also be defined. A response from a request started in an older state generation must not arbitrarily flip an open or half-open circuit back to `CLOSED`. This is a race-condition and synchronization requirement on the implementation, requiring verification with the chosen tool.

`CLOSED` only means the mechanism currently allows trial calls per policy. It does not mean the dependency is certainly healthy. `OPEN` only reflects circuit policy and local observations there. It does not by itself prove the entire dependency cluster is down.

## 4. Placing circuits along failure and trust boundaries

Before picking thresholds, build a dependency inventory. Each row needs owner, operation, failure domain, data type, fallback decision, and related resource limits.

| Dependency and operation | Illustrative scope | When circuit is open | Security invariant |
|---|---|---|---|
| Public content recommendations | Provider, region, read operation class | Return approved popular list or omit recommendations | Never put private content into shared fallbacks |
| Policy for permission-edit actions | Policy cluster, region, sensitive operation group | Return temporary service error; make no permission edits | Never fabricate `ALLOW` in place of a missing verdict |
| Assignment file scanning | Scanner pool and storage region | Hold files pending scan if quarantine store has intake capacity | Unverified files must not be downloaded via normal serving paths |
| Routine notification emails | Provider and account quota | May persist in bounded durable queue | Never record email delivered solely for queuing |
| Admin MFA verification | Appropriate issuer/provider and region | Do not complete step-up without valid verdict | Never skip MFA or fabricate verification evidence |

Do not share one circuit across an entire HTTP client if destinations do not share failure domains. Recommendation service failures must not block the policy service. Conversely, creating circuits per URL containing user parameters can explode in-memory object counts.

Circuit keys should come from a finite, system-controlled attribute set, such as `dependency + region + operation_class + quota_domain`. Never use raw URLs, tokens, emails, or client-supplied headers as circuit names. If isolating tenants, cap circuit counts and define creation, eviction, and new-tenant handling. Do not turn isolation into a memory-exhaustion point via unbounded cardinality.

Splitting circuits by tenant helps only when matching how errors and quotas occur. A shared outage can still affect all tenants. Conversely, one tenant exhausting its own quota does not prove all tenants exhausted quotas. Describe both provider-wide shared controls and quota-scoped isolation rather than assuming one split suffices.

Resource authorization must still occur in the right place across both primary and fallback paths. The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default) recommends deny-by-default and checking permissions on every request. In this design, that translates into a concrete requirement: circuits must never become an excuse to skip authorization or convert an unknown result into an allow.

## 5. Classifying outcomes before computing thresholds

"Open after five errors" is insufficient because "error" may include situations not reflecting dependency health. Map technical/business outcomes to circuit recording and application-layer actions.

| Observed outcome | Illustrative circuit policy | Other required actions |
|---|---|---|
| Deadline exceeded mid-call, connection reset, upstream `503` | Record availability failure per defined adapter | Stop waiting, free resources, and choose valid fallback |
| Dependency replies slowly yet validly | Record success sample; mark slow if exceeding slow threshold | Track latency and saturation risk |
| Wrong password login, invalid user token | Not counted in availability samples in example policy | Track authentication and anti-abuse via separate metrics |
| Policy returns valid `DENY` | Not treated as availability failure; excluded from illustrative window | Enforce denial; log appropriate security business event |
| Client sends bad payload blocked pre-outbound | No dependency call sample | Return validation error per API contract |
| Circuit rejects request itself | Do not re-record as a new dependency error | Increment dedicated short-circuit counter |
| Local bulkhead/quota rejects pre-call | Do not attribute as dependency failure | Track local saturation or quota |
| `429` from a single account/tenant quota | Handle per defined quota scope | Stop ramping load; honor provider-contract retry delay |
| Invalid TLS cert or mismatched target identity | Never downgrade TLS; block connection, emit security alert | May cut call path per policy; never blindly retry to less secure targets |
| `200` response violating schema or missing mandatory signature | Reject data; classify protocol/integrity error separately | Investigate, keep integrity checks, apply safe fallback |

HTTP status alone is inconclusive. `401` from expired service credentials differs from a user entering a wrong password. `404` as a normal search outcome differs from misconfigured routing errors. Adapters must understand each dependency contract and never let untrusted data pick classification labels.

Three options exist: record as failure, record as success, or ignore from both numerator and denominator. For instance, excluding thousands of `DENY` verdicts from the availability window avoids diluting error rates for measured calls. Another design might treat valid `DENY` responses as proof the dependency responds. Explicitly document the choice; never document "ignore" while leaving the library counting it as success.

[Resilience4j CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker#failure-rate-and-slow-call-rate-thresholds) distinguishes recorded errors from ignored exceptions; windows also are not concurrency limits. That is why policies must map directly to actual library behavior rather than guessing from config names. Tables in this lesson are design requirements for the example, not Resilience4j defaults.

Deliberate load or denial signals require separate security-layer analysis. Circuit breakers do not replace rate limiting, credential-stuffing defense, input validation, or behavioral monitoring. A request ignored from the circuit window still consumes CPU and must still be bounded.

## 6. Defining measurement windows and verifiable thresholds

For time window `W`, define:

```text
N = completed calls admitted into window W
F = calls in N classified as availability failures
S = calls in N exceeding the slow duration threshold

failure_rate = F / N       when N > 0
slow_rate    = S / N       when N > 0

Consider automatic rate-based opening only if N >= minimum_samples.
Open if failure_rate >= failure_threshold
     or slow_rate >= slow_threshold.
```

A call that is both slow and failed can belong to both `F` and `S`. Do not sum these two rates into a "total error rate." Ignored samples do not enter `N`; requests blocked because the circuit is open also do not enter `N`. Before minimum samples are reached, metrics should indicate "insufficient data" rather than showing `0%` as proof of zero failures.

Example requirement for the recommendation dependency: 30-second sliding window; minimum 20 samples; 50% failure threshold; slow when outbound duration exceeds 400 ms; 60% slow threshold; 800 ms per-attempt deadline. Call outcomes enter the window at completion time. Systems must document bucket granularity and decision timing so testers do not assume non-existent precision.

An independent initial batch of 20 outcomes with 10 availability failures must qualify the circuit to open at the 50% boundary. With 20 samples having 9 failures and 11 slow calls, both rates remain below threshold. With 12 slow calls out of 20, the slow threshold is reached despite zero failures. With 19 samples all failing, rate conditions still lack minimum sample count under this policy. Build these cases from clean windows and deterministic completion order to avoid tripping early during test setup.

A 20-sample minimum also means under low traffic the mechanism may not open as quickly as desired. Do not fix that by claiming the circuit always protects. Timeouts and bulkheads must still operate; if fast opening after critical errors or consecutive failures is needed, specify it as an explicit separate rule with its own scope and tests.

Under high traffic, many requests can obtain permits before the first failing calls complete. Thus `minimum_samples` cannot serve as a limit on concurrent in-flight requests. Connections and active tasks still need independent caps. When evaluating detection latency, consider sample-collection latency, scheduling, window granularity, and actual load distribution.

Choose thresholds from latency percentiles, error budgets, fallback costs, and dependency capacity. Overly sensitive thresholds cause unnecessary rejections; overly slow ones defeat isolation. Changing thresholds alters operational behavior and requires versioned configs traceable to change rationale.

## 7. Constraining time, resources, and retries

A circuit breaker decides only whether to attempt a call right now. Timeouts cap wait duration; bulkheads isolate concurrent resources; rate limiters cap intake pace; queues absorb bounded work. These mechanisms must be described as one unified budget.

Suppose the homepage endpoint has a 1,200 ms end-to-end budget and permits up to two attempts to the recommendation service. An illustrative split is 150 ms local work, up to 400 ms per attempt, one backoff up to 100 ms, and 150 ms response serialization. This is a planning bound, not proof the system meets SLOs. Bulkhead waits, DNS, TLS, and data transfer/reads must fit within the effective deadline; retries must never reset the entire budget.

For a dedicated pool, a requirement may specify at most 32 concurrent calls per instance, zero permit-wait queuing, and an 800 ms outbound deadline for non-retried paths. At standard test-profile load, circuit-rejected requests must pass through local handling with p99 at most 50 ms, measured from adapter entry to adapter result, excluding client RTT. If the fallback makes network calls, it needs its own budget and protections; never treat its duration as zero.

Wait-layer timeouts do not ensure background work stopped. Requirements must state what client cancellation actually does, when connections/permits return, and the cap on tasks still running after the upper request finishes. Never release semaphores early and keep spawning unstopped background tasks past the real concurrency limit.

AWS's [Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) notes that timeouts do not prove side effects did not happen, retries can amplify load, and jitter spreads retry waves. Applied here: retry only operations proven safe, cap attempts, check remaining deadline, and stop retrying when the circuit denies calls.

Wrapping order changes measurement meaning:

```text
Retry outside Circuit:
  One request may produce multiple attempts.
  Each attempt is permitted and recorded individually by the circuit.

Circuit outside Retry:
  The circuit sees the outcome of the entire attempt chain.
  Observed durations and failure rates differ from per-attempt measurement.
```

This lesson adopts the contract measuring **each accepted outbound attempt**, with retries outside the circuit when permitted. Before each attempt, evaluate remaining deadline and fresh permits. Circuit rejections must not trigger immediate retries. Short-circuit outcomes go to termination or fallback, never to a different client calling the same destination directly.

Inventory retries across SDKs, HTTP clients, gateways, service meshes, and workers. If three layers each permit up to three attempts, one request can trigger up to 27 attempts if every layer exhausts retries, excluding probes and background tasks. Pick one retry owner per flow and measure true outbound counts. Attempt counts must clarify whether the initial call is included or only retries.

## 8. Designing fallbacks that preserve security invariants

Fallbacks are risk-approved business behaviors, not mere `catch` blocks. Before allowing a fallback, document input data, user scope, alternative data source, max staleness, side effects, and caller status presentation.

For the recommendation service, personalization can be omitted to return an approved public lesson list. Output must still pass output validation; never pull another tenant's private list just because that cache is warm. The endpoint may succeed overall yet must internally mark fallback usage to measure true service quality.

For the policy service on permission-edit operations, this example forbids cached decisions. Without a valid permission verdict, the application modifies no data, dispatches no worker commands, and returns a temporary error per API contract. Never return `401` implying bad user credentials simply because policy timed out; nor record a failed login that locks the account. "Unverified" must stay separate from "verified and denied."

| Scenario | Fallback allowed in example | Prohibited behavior |
|---|---|---|
| Cannot fetch public recommendations | Hide widget or serve curated public list | Serve private content from shared cache |
| Cannot verify permission to edit roles | Halt operation, return temporary error with no internal leaks | Allow because user previously held the permission |
| Cannot complete admin MFA | Keep session at current auth level; block step-up actions | Fabricate MFA success claims or skip step-up |
| Scanner unavailable | Accept into quarantine if quota and controls hold | Mark file clean or offer normal download links |
| Cannot send routine notifications | Enqueue durably if design allows; show pending | Claim recipient received the email |
| Cannot write mandatory audit for sensitive action | Follow audit contract: proven durable write or halt action | Drop events silently to boost success rate |

Where low-sensitivity reads may use caches, requirements must define exact keys containing tenant, principal or access group, resource, operation, and relevant policy version. State max age, invalidation upon permission revocation, integrity verification, and behavior when freshness cannot be determined. "Short TTL" does not prove revoked permissions are blocked immediately within that TTL. If risk requires instant revocation without a supporting verification channel, do not use cache for allow decisions.

Fallback paths remain bound by traffic, payload size, logging, and resource-access limits. Never use shared admin credentials to call fallback services. Never disable TLS verification, downgrade to HTTP, or route data through unapproved regions to raise success rates. Circuits protect primary paths, yet fallback paths themselves also require fault evaluation and resource bounds.

Client outputs should use stable error codes like `DEPENDENCY_TEMPORARILY_UNAVAILABLE`, an appropriate request ID, and bounded retry guidance. Never leak circuit names, internal hostnames, stack traces, provider credentials, or other tenants' states. If the API uses HTTP `503`, review the full contract and client behavior; that status code alone does not ensure every client backs off properly.

## 9. Controlled recovery and multi-instance challenges

For example, the policy dependency profile sets a randomized cooldown of 15 to 20 seconds per circuit open. After cooldown, the next eligible request can trigger `HALF_OPEN`. Without traffic, no synthetic calls are made just to gather samples. If active probes exist, specify them as a distinct traffic source subject to shared budgets.

During one `HALF_OPEN` evaluation, the profile permits at most three trial attempts, at most one running per instance. It closes only when all three meet defined technical criteria; one availability failure, one slow call, or expiring the five-second evaluation timeout re-opens it. An ignored outcome must not count as success to close the circuit; permit counters stay bounded, and if three valid results are not gathered, wait until expiry and re-open. This policy is intentionally conservative and requires supporting adapters/libraries or verified custom additions.

Probes for sensitive operations must have safe semantics. Never create real transactions or modify real permissions solely to probe. Real authorized requests in live traffic or dedicated safe read operations may be used. A health endpoint returning `200` proves only what it checks; it does not prove real policy, data, and access-control paths fully recovered.

With up to 20 instances calling one dependency domain, three probes per instance can create up to 60 trial attempts in a concurrent cycle; trial concurrency can reach 20 even when each instance holds only one permit. Autoscaling adds to this count. Requirements must therefore tie to max instance counts or domain-level budget mechanisms.

Implementation options include, with stated trade-offs:

- Local probe limits paired with instance caps and jitter; prove peak aggregate load remains within dependency budget.
- Allocate probe budgets across instances; specify permit reclamation and avoid duplication on scale/restart.
- Coordinate via shared mechanisms if truly needed; coordinator dependencies also need timeouts, access protection, and disconnected policies.

Never assume one process's local circuit represents cluster-wide state. Two instances may see different network paths and transition differently. Broadcasting an unscoped global `OPEN` flag can spread a local outage to healthy regions; letting every instance recover uncoordinated can trigger probe storms. Decisions must match the modeled failure domain.

Once the circuit closes, full normal traffic can rush back immediately without extra controls. If the dependency only partially recovered, a separate ramp-up plan is needed, such as staged quotas driven by error rates and saturation. Returning to `CLOSED` does not create ramp-up automatically. Account for new requests, retries, workers, and backlogs in recovery rates.

Cooldown and deadline durations must use suitable monotonic time sources rather than depending on wall-clock shifts. UTC timestamps for auditing serve a different purpose. Tests must cover clock jumps and late outcomes; never let an old timer or previous cycle's response close a fresh cycle's circuit.

## 10. Protecting side effects and undetermined outcomes

Circuit breakers are not transaction managers and do not undo remote work. Suppose an API calls a tuition system to post a charge. The provider records the charge, then the response drops. The API sees a timeout while the real business outcome is unknown. A fallback "re-create at backup provider" could double-charge.

Contracts for side-effecting operations must add:

1. Idempotency keys bound to authorized principal, tenant, and business operation; same key with different payload must be caught per contract.
2. Durable state storage, retention durations, and result lookup permissions spanning possible retry/replay windows.
3. `PENDING` or `UNKNOWN` states when outcomes are undetermined; never claim terminal failure when execution may have occurred.
4. Reconciliation channels using appropriate business identifiers; never resend non-idempotent tasks simply because the circuit closed.
5. Re-checking required permissions and policies at re-execution time, especially when permissions may have been revoked while waiting.

If queuing when the circuit opens, "accepted" means only that work was saved per queue guarantees, not that the dependency executed. Return asynchronous acceptance only when durable persistence truly succeeds and the API protocol carries that semantics. Require quotas, job expirations, backlog caps, deduplication, ordering if needed, cancellation permissions, encryption, and expired-job handling.

Backlogs must not drain all at once upon one successful probe. Workers need dedicated rate limits and deadlines, obey appropriate circuits, and avoid unbounded contention with interactive requests. When waiting storage is full or durability fails, report the truth rather than continuing to "accept" and dropping work.

For files awaiting scan, durable states must distinguish at least `QUARANTINED`, `SCANNING`, `CLEAN`, `REJECTED`, and failure/retry-pending states per design. Opening or closing the circuit only affects decisions to call the scanner; it never directly marks files `CLEAN`. File-download paths must verify state and permissions even while workers recover.

## 11. Processing flow and control placement

The following is pseudocode describing the contract, not a Java library API and not production circuit-breaker code:

```text
handle(request):
    validateRequestAndAdmissionLimits(request)
    establishRequiredLocalIdentityContext(request)
    # Check permissions per policy where business logic requires.
    # If the dependency itself is the policy service, ALLOW must come from a valid verdict.

    deadline = inheritedDeadlineOrConfiguredLimit(request)
    dependency = resolveFromTrustedBoundedConfiguration(request)

    if deadline.hasInsufficientBudget():
        return permittedFallbackOrTemporaryFailure(request)

    permit = circuit.tryAcquire(dependency)
    if permit.isRejected():
        observeShortCircuitWithoutDependencyFailureSample()
        return permittedFallbackOrTemporaryFailure(request)

    outcome = NOT_EXECUTED
    bulkheadLease = NONE
    startedAt = NONE
    try:
        bulkheadLease = bulkhead.tryAcquireWithoutWaiting(dependency)
        if bulkheadLease.isRejected():
            observeLocalSaturation()
            return permittedFallbackOrTemporaryFailure(request)

        if deadline.hasInsufficientBudget():
            return permittedFallbackOrTemporaryFailure(request)

        startedAt = monotonicNow()
        result = outboundCallWithEnforcedDeadline(dependency, request, deadline)
        validateRequiredResponseProperties(result)
        outcome = classifyForCircuit(result)
        return applyBusinessAndSecurityDecision(result)
    catch error:
        outcome = classifyExecutedAttemptOrLocalFailure(error, startedAt)
        return handleWithoutFabricatingAuthorizationOrCompletion(error)
    finally:
        # Finish permit exactly once per actual API semantics.
        # NOT_EXECUTED must cancel/return the permit without creating a fake success sample.
        # Attempt duration measures only the specified outbound portion.
        circuit.finishOnce(permit, outcome, measuredAttemptDuration(startedAt))
        releaseResourcesWhenUnderlyingAttemptActuallyEnds(bulkheadLease)
```

Implementation code must separate outbound errors, response validation errors, local processing errors, and fallback errors. If an error occurs serializing a response after a successful dependency call, do not record the dependency as failed. If the fallback throws an error, likewise do not record another outbound error. Adapters should finalize attempt outcomes once sufficient info exists rather than letting an overly broad `catch` skew stats.

With retries, each attempt passes deadline, circuit, and bulkhead checks in the chosen order. Trial permits must not leak if requests cancel, fail to call outbound, or hit local saturation. Conversely, releasing resource permits before background tasks genuinely finish turns concurrency limits into dashboard-only numbers.

This flow must make actual call counts observable. A unit test checking that a fallback function ran does not prove HTTP requests did not fire elsewhere. Integration tests must observe mock servers or egress points, counting SDK retries, background tasks, and fallback paths.

## 12. Logging, metrics, and operational authority

Circuit observability must serve both reliability and security investigations. Separate at least: dependency success, dependency failure, dependency slow, short-circuit, local rejection, fallback used, fallback error, and business outcome. Never collapse all endpoint `200` responses into "dependency healthy."

Illustrative state-transition event:

```json
{
  "event_type": "circuit_state_changed",
  "occurred_at": "2026-11-27T04:00:00Z",
  "service": "learning-api",
  "dependency_id": "policy-primary",
  "operation_class": "sensitive-write-authorization",
  "region": "region-a",
  "instance_id": "api-07",
  "previous_state": "CLOSED",
  "new_state": "OPEN",
  "reason": "failure_rate_threshold",
  "window_seconds": 30,
  "eligible_completed_calls": 20,
  "failed_calls": 10,
  "config_version": "cb-policy-v3"
}
```

This record does not need access tokens, cookies, assignment payloads, emails, or URLs containing secret query strings. Tenant identifiers, if genuinely needed for investigation, must follow data policies and log access controls; never put tenant or user IDs into every metric label by default. Metric labels should have bounded cardinality to avoid adding another memory-exhaustion vector.

Metrics must answer: how many requests were circuit-rejected; how many real attempts occurred; time in each state; open reasons; probe counts; open instance counts; end-to-end latency; fallback usage counts; rate of sensitive actions halting safely; backlogs; and active resources. Insufficient-sample windows, lost telemetry, and zero traffic must be distinguishable.

In the example, alert when the policy circuit stays open continuously for 60 seconds or opens three times within five minutes. Alert content must identify dependency, scope, and config version. This threshold is an illustrative alerting rule; do not delay incident response during severe outages merely because 60 seconds have not elapsed. Alerts also require grouping so an outage does not trigger unbounded per-request notifications.

Permissions to force-open, force-close, reset, edit thresholds, or disable circuits belong strictly to explicitly granted operational roles. Every override requires actor, reason, scope, start time, expiration, and audit outcome. For example, cap overrides at 15 minutes before expiry or require workflow renewal. Admin endpoints must not be publicly exposed or share privileges with business API callers.

Force-close does not fix a dependency. It can wipe statistics and immediately restore full load. After restarts or redeployments, local circuits may also start with blank data. Specify startup behavior and burst-limiting rules rather than assuming prior protection state persists.

## 13. Writing specifications traceable to risks

A good requirement states principal, conditions, behavior, scope, measurable limits, and evidence. "The system must have a circuit breaker" only selects a mechanism; it does not define what the system must do when the mechanism triggers.

| ID | Verifiable requirement in example | Primary risk | Expected evidence |
|---|---|---|---|
| CB-01 | Create circuits only from managed dependency and operation-class inventories; cap circuits per instance with defined full behavior | R-CB-01, R-CB-04 | Inventory, input checks, cardinality tests |
| CB-02 | Adapter classifies outcomes per approved table; short-circuits and local rejections emit no dependency failure samples | R-CB-04, R-CB-08 | Classification test suite and observed sample counts |
| CB-03 | For policy profile: 30 s window and min 20 samples; open at 50% error or 60% slow, slow > 400 ms | R-CB-01 | Threshold-boundary and window tests |
| CB-04 | When policy circuit denies permit, start no new policy calls via adapter and execute no role edits without valid verdict | R-CB-02 | Egress counts and post-test data state |
| CB-05 | Each policy attempt has 800 ms deadline, max 32 real concurrent attempts per instance, no bulkhead waiting | R-CB-01 | Load measurements, wait times, and running resources |
| CB-06 | Policy profile does not auto-retry; retrying paths need separate attempt budgets and deadlines, never retrying circuit rejections | R-CB-03, R-CB-05 | Outbound counts and retry configs across all relevant layers |
| CB-07 | HALF_OPEN per profile allows max 3 attempts, concurrency 1, 5 s timeout; never closes if missing valid results or any fail/slow | R-CB-03 | Recovery, cancellation, and late-result tests |
| CB-08 | With 20-instance deployment cap in example, one concurrent trial cycle issues max 60 attempts; raising instance cap re-evaluates budget | R-CB-03 | Multi-instance drills and scaling configs |
| CB-09 | Fallbacks execute only approved matrix behaviors; never skip authn, MFA, authz, or quarantine state | R-CB-02, R-CB-06 | Tests per fallback branch and returned-data inspection |
| CB-10 | Side-effecting writes require separate idempotency/reconciliation contracts; never replay solely because circuit closed | R-CB-05 | Post-commit response-loss scenarios and business counting |
| CB-11 | States, short-circuits, fallbacks, config versions, and missing telemetry are observed separately; secrets stripped from logs/metrics | R-CB-08 | Sample records, dashboards, and sensitive-data checks |
| CB-12 | Overrides are authorized, audited, and expiring; startup/reset load limits are verified | R-CB-07, R-CB-03 | Admin permission, expiration, and restart tests |

Specifying a core requirement in YAML can look like this. This is an illustrative requirement document, not a config file to load into Resilience4j or Spring Boot:

```yaml
id: CB-04
scope: sensitive-role-change
risk_refs: [R-CB-02]
preconditions:
  - identity_context_established_by_required_local_controls
  - policy_decision_required_for_requested_action
trigger:
  - policy_circuit_permit_rejected
required_behavior:
  - do_not_start_policy_outbound_attempt_for_this_request
  - do_not_create_or_modify_role_assignment
  - do_not_enqueue_a_role_change_command
  - do_not_substitute_cached_or_default_allow
  - return_temporary_dependency_failure_per_api_contract
  - emit_short_circuit_metric_without_sensitive_request_data
measurement:
  boundary: policy_adapter_entry_to_adapter_result
  local_rejection_latency_p99_ms_max: 50
  api_contract: sensitive-write-v2
acceptance:
  - protected_state_unchanged_for_all_test_requests
  - new_policy_outbound_attempts_for_rejected_permits_equal_zero
  - request_results_distinguish_unavailable_from_valid_policy_deny
load_profile:
  fixture: documented_in_verification_plan
owner: learning_api_team
```

The `fixture` field must be populated in real verification plans: instance count, concurrency, hardware, request distribution, warm-up duration, fault injection, and sampling method. A p99 requirement lacking load conditions and measurement boundaries is hard to accept. Local limits must pair with end-to-end measurements and business service levels; returning fast errors does not prove overall capability availability.

## 14. Test plan from single branches to full-flow incidents

Test plans must verify data states, resources, and real outbound counts, not merely an in-memory state variable. Use mock dependency servers capable of slowing down, hanging connections, erroring, dropping responses, and counting requests. Set up test environments and datasets free of real personal data.

| Test case | Stimulus | Outcome to prove |
|---|---|---|
| T01 — Normal | Valid results, latency below threshold | Does not transition to OPEN; accurate business outcome |
| T02 — Insufficient samples | 19 error samples in clean window of policy profile | Does not open by rate; timeouts/bulkheads remain effective |
| T03 — Error boundary | 20th sample brings failure rate to 50% | Transitions to OPEN per defined timing/granularity |
| T04 — Slow boundary | 20 non-error samples, 12 exceeding 400 ms | Opens via slow rate; samples at exactly 400 ms are not treated as greater |
| T05 — Expired samples | Old results leave the 30 s window | Rates and sample counts update properly; no infinite stale mixing |
| T06 — Business outcomes | Many valid DENYs or bad inputs | Does not open due to excluded classes; anti-abuse stays active |
| T07 — OPEN | Send many requests while circuit denies permits | Starts no new outbound calls through blocked branch; responds per fallback |
| T08 — In-flight calls | Circuit opens while several attempts are running | Separates old attempts from new; old resources finish within limits |
| T09 — Healthy HALF_OPEN | Three valid, non-slow trial results | Closes per profile without exceeding trial concurrency |
| T10 — Failed/slow HALF_OPEN | One probe fails or exceeds slow threshold | Re-opens; no infinite probing until success |
| T11 — Missing outcome | Probe hangs, cancels, or outcome is ignored | Never stuck in HALF_OPEN indefinitely; evaluation timeout behaves properly |
| T12 — Race condition | Stale response returns after reset or new cycle | Never falsely closes circuit or double-records samples |
| T13 — Resources | Dependency hangs under high concurrent load | Real attempts, pools, queues, and background tasks stay within caps |
| T14 — Retries | Enable planned retry configs across components | Outbound counts match budget; rejections never trigger retry loops |
| T15 — Tenant/quota | One tenant generates errors or hits private quota | Does not corrupt other tenants' circuit scope; bounded circuit count |
| T16 — Authz fallback | Policy unavailable on sensitive operation | No grants, no enqueued commands, protected data unmodified |
| T17 — Cache/quarantine | Wrong-tenant or expired cache; scanner stops | No cross-tenant leaks and uncleaned files never served |
| T18 — Unknown outcome | Provider commits then drops response | No duplicate side effects; accurate state and reconciliation path |
| T19 — Multi-instance | Up to 20 instances open and simultaneously qualify for trials | Probes stay within budget; retries and backlogs avoid recovery storms |
| T20 — Operations | Unauthorized override; expired override; restart | Unauthorized access blocked, full audits, no out-of-budget bursts |
| T21 — Observability | Telemetry drops or endpoint returns fallback 200 | No false healthy dependency reporting; distinguishes fallbacks and missing data |

Beyond deterministic cases, run a chained drill: recommendations slow down, policy loses local connectivity in one region, one tenant spikes traffic, then dependencies recover while backlogs remain large. Measure detection time, time in degraded state, impact on other functions, running task counts, mis-executed sensitive operations, and total recovery load.

A critical security criterion is **no sensitive operation is ever allowed merely because a dependency control failed**. Resilience criteria must also inspect remaining service levels, recovery times, and resource bounds. Do not use fast `503` response rates as proof that functionality meets user needs.

Acceptance evidence should include app/config versions, environment, timestamps, fault-injection scripts, real request counts at dependencies, before/after data states, and resource metrics. Load tests or chaos drills require authorized scope and stop conditions; these cases are verification plans, not claims of completed execution in educational material.

## 15. Maintaining requirements across the development lifecycle

In the requirements phase, identify critical dependencies, risks, security invariants, and permitted degradation outcomes. In design, choose circuit domains, outcome classifications, resource budgets, multi-instance policies, and recovery paths. In implementation, map that contract onto actual libraries/clients and inspect decorator ordering, timeouts, cancellation, hidden retries, and circuit object lifecycles.

In operations, maintain config versions and dependency owners, track fallback rates, and test recovery in suitable environments. When swapping providers, changing topology, adding tenants, raising autoscaling caps, adding SDK retries, or changing access policies, revisit specification assumptions. A once-reasonable threshold may no longer protect the same failure domain after such changes.

Easy-to-miss design bugs include: treating OPEN as a signal to skip authorization; counting every exception as a dependency error; mistaking window size for max threads; setting wait-layer timeouts while letting background tasks run indefinitely; opening a shared circuit due to a private quota; using health pings to declare business paths healthy; resetting circuits to clear alerts; and closing circuits then draining entire backlogs at once.

A valuable specification tells testers what conditions to induce, where to observe, and which outcomes count as violations. For circuit breakers, the overarching question is: when dependencies misbehave, does the system contain the impact, uphold mandatory security conditions, and recover under bounded load? The mechanism fulfills its role only when all three are specified and evidenced.
