# Controlled fail open

## 1. Failure of a control does not automatically grant access rights

Fail open is the behavior of continuing to permit an activity when a control that participates in the decision cannot execute fully. That behavior can arise from intentional design or from bugs such as returning true in an exception-handling block.

For example, a supplemental risk-scoring service stops responding. The application continues allowing certain operations instead of blocking everything. The security questions are: which operations, with what evidence, for how long, and under what limits?

"Controlled" must be expressed as enforceable execution conditions. A configuration flag allowing a service to be skipped does not by itself become a controlled design.

MITRE describes CWE-636 as a failure condition that transitions a product into a less secure state than available alternatives. It is a risk to recognize, not an automatically acceptable feature merely because it keeps the system running. [MITRE CWE-636](https://cwe.mitre.org/data/definitions/636.html).

In this lesson, controlled fail open is a predefined exception for a specific control, specific activity, and specific conditions. The exception has bounds on time, volume, data scope, observability, and termination. Residual risk must be stated explicitly.

The objective of this lesson is to turn service-continuity needs during failures into concrete, measurable, and verifiable security requirements.

## 2. Distinguishing reactions when a control fails

| Reaction | Meaning | What must be clarified |
| --- | --- | --- |
| Fail closed | Disallow activity when mandatory conditions are missing | Denial results, retries, and business impact |
| Fail open | Allow activity despite a missing expected control | Which control is absent and what additional risk arises |
| Graceful degradation | Reduce features or service quality | Whether any security guarantee is weakened |
| Use still-valid evidence | Decide from a policy-permitted source or copy | Scope, freshness, duration, and integrity |
| Use stale info beyond normal requirements | Accept added state-data risk | Risk window, bounding conditions, and stop triggers |
| Deferred processing | Accept work without yet applying side effects | Pending state, data protection, and later execution conditions |
| Circuit breaker | Stop calling a dependency based on health state | Does not itself decide whether a request is authorized |
| Break-glass | Emergency access path under separate policy | Actor, scope, duration, reason, and audit |

### 2.1. Functional degradation is not necessarily failing open

If a recommendation service is down and a page omits the recommendations section, the application may simply lose a feature.

If the authorization checker is down and the application lets everyone view resources, the application has bypassed a security precondition.

The two cases need different requirements. Do not label every fallback as fail open, nor use the term graceful degradation to disguise privilege expansion.

### 2.2. Cached entries do not automatically become valid evidence

A cached decision can still meet the security contract if it remains within permitted scope and freshness. In that case, the system is using valid evidence by design.

If used beyond required freshness limits, the system has changed its assurance level. Specify the exception and risk rather than simply saying "we have a cache."

An unexpired token also does not prove all authorization and revocation conditions still hold. Examine the conditions the system actually commits to checking.

### 2.3. Default principle of access control

OWASP recommends deny by default and failing safely when authorization checks fail. Exception handling must never create an authorization bypass. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Therefore, the exception in this lesson never means an arbitrary error may turn into ALLOW. Specify clearly which supplemental control is relaxed while mandatory baseline preconditions remain proven.

## 3. Starting from objectives and risks

### 3.1. Why would a system want to keep operating?

A dependency can become unavailable due to timeouts, network errors, overload, or deployment incidents. Blocking all operations can cause wider disruption than necessary if only a supplemental check fails.

However, attackers can also induce or exploit that outage. Threat models must examine the path "break the dependency then execute the action" rather than treating failures solely as random events.

Identify assets, impact of false allowances, reversibility, and blast-radius limits.

### 3.2. Illustrative risk table

| Threat or flaw | Consequence | Behavior to specify |
| --- | --- | --- |
| Every exception becomes an allowance | Bypasses unrelated controls too | Only defined error classes qualify for exception consideration |
| DENY result treated as service error | Denied callers still gain access | Separate valid denials from unavailable results |
| Inducing timeouts to trigger fallback | Deliberately lowers protection level | Independent conditions, rate quotas, and abuse detection |
| Flag applies across all routes | Sensitive operations opened unintentionally | Allowlist by action and resource type |
| Cache unbound to tenant | Uses another person's or org's decision | Context verification and complete cache keys |
| Each request resets timer | Exception extends indefinitely | Incident episode start and deadline are never reset |
| Adding nodes scales quota | Exceeds risk budget | Global quota or provably bounded allocation |
| Lost audit still permits | Unable to investigate opened window | Behavior when mandatory evidence is missing |
| Flapping dependency | Repeatedly opens and resets limits | Stable recovery criteria and episode management |
| Restart restores old flags | System reopens past expiration | Durable state and safe default startup |

Each exception needs an owner and rationale tied to these risks. Optimizing success rates does not replace defining acceptable limits.

## 4. Defining the boundaries permitted for relaxation

### 4.1. Separating mandatory conditions from controls eligible for exception

For each action, distinguish:

- Identity and credentials must be verified.
- Permissions for action, resource, and tenant must have sufficient basis.
- Data bounds and business state must be checked.
- Which supplemental control may be skipped during an exception.
- Additional compensating conditions to offset missing assurance.

Classification must rest on system requirements, not on whichever fail-open option a library exposes.

If a condition is mandatory per applicable requirements sources, never relabel it "supplemental" just to skip it on error.

### 4.2. Scope by semantics, not just HTTP method

"GET only" is insufficient. A GET request can export data, read sensitive information, or trigger side effects through poor design.

Specify exact action, resource type, returned field set, ownership relation, and volume. A bulk read query carries different risk than reading part of the caller's own profile.

Operations such as granting privileges, changing recovery info, bulk exports, or minting credentials require separate assessment. They do not inherit exceptions from a low-risk self-profile read screen.

### 4.3. Do not turn unknown state into good state

Missing information does not mean an account is active, a token is unrevoked, or a principal is unblocked.

Designs must state what evidence remains sufficient to decide. If mandatory preconditions cannot be proven, the result is not executing that action under the error policy.

Even a valid exception increases risk. Bounding measures control that risk increase; they do not eliminate it.

## 5. Illustrative scenario: missing one supplemental risk-evaluation layer

### 5.1. Normal conditions

Suppose an application has an action `READ_SELF_BASIC_PROFILE`: an authenticated user reads their own display name and language within the correct tenant.

The application still verifies credentials, resource permissions, mandatory account state, tenant relationship, and data bounds. A supplemental risk-scoring service may deny requests upon detecting anomalous signals.

The organization decides to consider an exception solely when this supplemental service is unavailable. Dependencies used to prove mandatory baseline conditions must still satisfy their contracts.

If the mandatory revocation-status path also fails, requests must not continue merely because the scoring service is down.

### 5.2. Exception scope

In the example, permit only:

- The explicitly identified `READ_SELF_BASIC_PROFILE` action.
- Reading the principal's own resource within the exact tenant.
- Returning a fixed field set with no parameter-driven expansion.
- Requests passing all remaining mandatory checks.
- An active exception policy, remaining budget, and recorded audit.
- Errors belonging to the defined unavailability group.

Prohibit creating new sessions, granting roles, exporting, reading others' profiles, or modifying security settings.

This scope is purely hypothetical for learning specification methodology, not a recommendation that every system permit similar actions without risk scoring.

### 5.3. Result groups that must be distinguished

| Supplemental control outcome | Handling in the example |
| --- | --- |
| Valid ALLOW | Continue through remaining checks |
| Valid DENY | Deny; do not enter exception path |
| Permitted timeout or unavailable connection | Evaluate exception conditions |
| Invalid signature, certificate, or response origin | Do not treat as normal timeout; stop per error policy |
| Malformed payload, unsupported version, or out-of-contract null | Do not auto-permit; log error and handle per policy |
| Error in identity or tenant verification | Excluded from exception |
| Expired credential, missing permission, or blocked account | Deny |

A timeout may cause the final result to arrive late. If a valid DENY arrives before the execution decision point, it must not be ignored simply because the fallback branch started.

If results arrive after side effects occurred, the system must log and handle per separate requirements. It cannot promise to automatically undo completed effects.

## 6. State model and mode-transition authority

### 6.1. States must have clear semantics

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> LIMITED_OPEN: Qualifying failure and all constraints met
    NORMAL --> CLOSED: Mandatory prerequisites unmet
    LIMITED_OPEN --> CLOSED: Expired, budget exhausted, or stop command issued
    LIMITED_OPEN --> RECOVERING: Dependency shows recovery signals
    RECOVERING --> NORMAL: Stability criteria satisfied
    RECOVERING --> CLOSED: Exception conditions no longer met
    CLOSED --> NORMAL: Verified recovery
~~~

The diagram is a conceptual model. A failure on one action need not close the entire application. State scope must be defined, such as tenant, action, and dependent control.

`LIMITED_OPEN` does not mean all requests are permitted. Every request must still pass preconditions and quotas.

### 6.2. Triggered by policy, not by caller demand

Callers must never activate exceptions via headers, query parameters, self-asserted error codes, or debug flags.

Automatic activation may follow pre-approved policy, or authorized operational action. Both require scope, duration, and evidence.

Anyone modifying policy or extending exceptions must hold corresponding authority. Dashboard viewing rights do not include expanding security scope.

### 6.3. Circuit breakers are not authorizers

A breaker can signal not to call a failing service. The downstream branch must still decide whether to deny, defer, or evaluate a specific exception.

If every open-breaker state returns ALLOW, the overload-protection mechanism has become a control-bypass path.

Health probes likewise do not prove a control operates properly. Successful TCP connections or health endpoints returning 200 do not guarantee the system is making valid security decisions.

## 7. Time, freshness, and episode lifecycle

### 7.1. Choosing a non-resetting anchor

In the example, choose:

~~~text
T_start: first qualifying failure of the episode recorded in the coordinator source
T_deadline: T_start + 120 seconds

Consider exception only when:
T_decision < T_deadline
~~~

The anchor applies across the entire defined scope, not per request or per node starting a fresh clock.

At the exact deadline, the exception branch can no longer be used. Other conditions may terminate it earlier.

### 7.2. Effective deadline is the tightest bound

This can be expressed as:

~~~text
effective_deadline =
    min(
        episode deadline,
        policy expiration time,
        mandatory evidence expiration time,
        other applicable time bounds
    )
~~~

Exception duration never extends credentials. Nor does it extend authorization decisions or revocation info beyond their contracts.

For example, if a revocation commitment requires blocking within 60 seconds, you cannot serve 5-minute-old state and still claim compliance when no other mechanism exists.

### 7.3. Restarts and clocks

Restarts must not mint a fresh 120 seconds from zero. New nodes must learn the active episode and established deadline.

Specify time sources, acceptable skew, and detection of untrustworthy state. A clock shift must never turn an expired window back into an active one.

If the deadline or episode version cannot be verified, requests must not use the exception in this example.

### 7.4. Flapping must not extend indefinitely

A single successful call does not end the episode so that the next timeout gets a fresh budget.

For example, require 60 seconds of stable recovery with valid control responses across the chosen observation scope before closing the episode and returning to NORMAL. Numbers are assumptions needing verification against the real system.

During RECOVERING, any request obtaining a normal decision must honor that decision. Requests using the exception remain subject to the original deadline and budget.

When the deadline expires without recovery, never auto-extend because the service is still broken. A new exception decision, if policy permits, requires separate authority, scope, and evidence.

## 8. Quotas and limiting blast radius

### 8.1. Budgets must be enforced prior to effects

Suppose the example chooses:

- At most 100 exception-permitted decisions per tenant per episode.
- At most 10 per principal within the same episode.
- At most 200 per tenant over a sliding 3,600-second window across episodes.

Each exception decision must atomically reserve its required budget before execution. Never check counts and increment afterward across independent nodes.

Exhausting any limit stops the exception, even if time remains. Retries must not refund budget to create unlimited usage paths.

### 8.2. Local quotas are not automatically global quotas

If each node allows $q$ calls and there are $N$ independent nodes, total allowances can scale by $N \times q$ within the corresponding measurement scope.

Scaling out nodes, changing node IDs, or resetting counters can break published limits. Therefore, use shared counters or provably non-overlapping, non-resetting budget allocations.

In the example, the independent budget-management source must remain available. If it also fails or cannot prove remaining balance, the exception stops. Never use one control's outage to justify dropping quota controls as well.

### 8.3. Small reads still require data limits

Read-only does not automatically mean low risk. Scope must restrict resources, field sets, object counts, and repetition for data harvesting.

An endpoint reading part of a profile must not turn into search or export via optional parameters during exception mode.

Time and request limits do not replace authorization. An attacker needs only one unauthorized read to leak data.

## 9. Specifying decision paths so errors are not masked by ALLOW

### 9.1. Avoid a single boolean for all situations

If a check returns only true or false and exceptions also turn into true, callers cannot tell on what basis a request was accepted.

Represent outcomes semantically: normal allow, deny, qualifying exception error, non-qualifying error, or inability to verify mandatory preconditions.

Never collapse 4xx, 5xx, timeouts, decoding errors, and signature failures into one "service unavailable" branch.

### 9.2. Requirement-level pseudocode

~~~text
decide(request):

    context = establish trusted identity, tenant, resource, and action

    if mandatory security preconditions cannot be proven:
        do not execute action

    result = call supplemental control with defined timeout

    if result is valid DENY:
        deny

    if result is valid ALLOW:
        decide per normal policy

    if result is not in permitted failure group:
        do not use exception

    policy = fetch authoritative exception policy
    episode = fetch established episode and deadline

    if wrong scope, expired, or no valid permit signal:
        do not use exception

    if unable to reserve budget via committed mechanism:
        do not use exception

    if unable to durably record mandatory decision context:
        do not use exception

    at the specified decision point:
        re-verify deadline and required preconditions remain valid
        honor any valid DENY known prior to this point

    execute only the bounded action and data set
    record outcome and reconcile per policy
~~~

This pseudocode describes requirements, not a distributed transaction implementation. Architecture must prove preconditions at decision points and handle corresponding races.

Do not use this diagram to claim one check at request start protects every side effect occurring minutes later.

### 9.3. Requests whose context changes after checking

If a gateway checked a profile-read action, but downstream changes the route, resource, or field set, the prior decision may no longer apply.

Bind checked context to the actual executed action. Expanding resources, switching tenants, or triggering new side effects must be evaluated against corresponding requirements.

An `ALLOW_LIMITED` code must never act as a blanket permission for other operations in the same session.

### 9.4. Never use exceptions to mask programming bugs

Null errors, type mismatches, or unexpected deserialization errors may indicate a broken contract. Never treat them by default as signals to relax controls.

Error classification must be explicit and tested. The final fallback for unknown conditions must lead to a defined safe behavior, never full allowance.

Responses to callers must not leak stack traces, secrets, or details enabling them to force the system into the exception branch.

## 10. Observability and audit as operating prerequisites

### 10.1. Recording rationale and scope

A useful record may contain:

- Request ID and episode ID.
- Actor or appropriate reference, tenant, and action.
- Failing control and classified error type.
- Policy version and decision source.
- Episode start, deadline, and decision timestamp.
- Budget consumed and data scope.
- Outcome: limited allow, deny, or unverified.

Never write raw credentials or full response data to logs.

Distinguish permit intent, decision, and execution outcome. A pre-action record does not prove the action finished.

### 10.2. If centralized logging also fails

Protected durable buffers may be used if policy allows. Specify capacity, read permissions, retention, forwarding, and buffer-full behavior.

In the example, if mandatory evidence cannot be recorded under the chosen durability model, do not proceed with exception allowances. Never silently switch to "allow without logging" as an implicit second exception.

Durability must match the failure model. Writing to RAM or merely acknowledging an in-memory queue does not prove post-restart investigability.

### 10.3. Alerts do not replace limits

Having alerts does not stop requests from exceeding scope or deadlines. Constraints must be enforced directly on the decision path.

For instance, set an alert target of 30 seconds from entering `LIMITED_OPEN`. If missed, record an observability violation; delayed alerts must never automatically extend deadlines.

Never treat all requests returning success as proof of system health while running at a reduced assurance level.

## 11. Emergency stop, recovery, and restarts

### 11.1. Stop signals must have bounded latency

Provide an authorized mechanism to halt exceptions system-wide or for affected scopes.

Suppose stop commands must take effect within 5 seconds of durable write by the control plane. One design pattern requires exception authority as short-lived leases from a trusted source with matching TTLs.

Nodes unable to renew this condition must stop using the exception upon lease expiry. Never retain an "allowing" config indefinitely after losing contact with the stop source.

Bounds must account for polling, caches, state propagation, and clock skew. Having an "off switch" does not prove shutoff latency.

### 11.2. Recovery must prove more than connectivity

Returning to NORMAL may require:

- Valid responses from the actual control.
- Required policy version and state ready.
- Stability window matching chosen criteria.
- No active stop signal or unreconciled incident.
- Episode closure recorded in the authoritative source.

Never reset state just because a health endpoint passes. Likewise, never keep overriding a DENY after the service recovers.

If failure is suspected to involve attacks or spoofed responses, returning to normal must follow proper incident-response procedures, not merely network checks.

### 11.3. Restarts must preserve limits

Restarting nodes must learn the current deadline, budget, and active episode version. Without necessary evidence, they must not start an independent new episode.

Autoscaling and failover must be modeled in quota enforcement. A mechanism correct for a single node fails across a cluster.

Debug configs or environment flags must never accidentally unlock exceptions in real environments. Missing or invalid values must have predefined behavior.

### 11.4. Accepted work vs running work

A request may arrive before the deadline yet execute afterward. Specify the exact point where exception conditions must still hold.

In the profile-read example, enforce at the data-granting decision. For jobs or streams, re-checking before each effect or on bounded intervals may be required.

Never enqueue work labeled "already permitted" and execute it indefinitely later. To defer work, separate acceptance from execution authorization.

Exceptions also do not undo completed activities. Post-processing, compensation, or notifications must be specified separately.

## 12. Measurable requirements suite for the illustrative scenario

### 12.1. Scope and assumed parameters

The following requirements apply to the exception for the supplemental risk-scoring control in the described `READ_SELF_BASIC_PROFILE` action.

Thresholds of 120 seconds, 100 requests, 10 requests, 200 requests, 5 seconds, 30 seconds, and 60 seconds are purely educational assumptions. Real systems must select bounds based on risk, demand, and enforcement capability.

Authentication, mandatory authorization, tenant isolation, budget management, stop signals, and evidence recording must still obey their own contracts. The exception does not cover failures of all dependencies.

In these requirements, CLOSED closes the exception path for the relevant scope. It does not prohibit requests carrying valid normal decisions and meeting all other preconditions.

### 12.2. Matrix of requirements and acceptance criteria

| ID | Security requirement | Acceptance criteria |
| --- | --- | --- |
| FO-01 | Only allowlisted actions, resources, field sets, and tenants qualify for the exception | New routes, exports, reading others' data, or extra fields are not auto-accepted |
| FO-02 | All mandatory baseline security preconditions must still have valid evidence | Missing identity, wrong tenant, expired credentials, missing permissions, or unverifiable mandatory state disqualify exception use |
| FO-03 | Only classified unavailability errors of the exact supplemental control qualify | DENY, spoofed responses, structural errors, or programming bugs never become `ALLOW_LIMITED` |
| FO-04 | Exception ends at or before `T_start` plus 120 seconds of the same episode | Requests at and past boundary cannot use exception; restarts or retries never reset anchor |
| FO-05 | Never exceed 100 decisions per tenant per episode, 10 per principal per episode, or 200 per tenant in a sliding 3,600-second window | Concurrent requests across all nodes never exceed any cap; failure to reserve budget blocks execution |
| FO-06 | Stop commands take effect within 5 seconds of durable recording | Warm caches, lost update feeds, and new nodes stop using exception leases past limit |
| FO-07 | Every exception decision must have mandatory durable audit context | Unwritable evidence or full buffers stop exception allowances; logs exclude raw credentials |
| FO-08 | Entering `LIMITED_OPEN` triggers an alert within 30 seconds of `T_start` | Correlate episode start, detection, and alert delivery in chosen scope; alert failure never extends deadlines |
| FO-09 | Close episodes only after 60 seconds of stable recovery along actual control paths | Checks every 10 seconds across inventory routes show valid responses with no interspersed unavailability errors in window; never rely solely on health 200 |
| FO-10 | Autoscaling, failover, and rollbacks never widen scope or reset budgets | New nodes share active episode and caps; missing authoritative state disables exception use |
| FO-11 | Missing policy, deadline, budget, or fresh stop signal never auto-permits | Fail components individually and simultaneously; no fallback chain skips additional controls |
| FO-12 | Exception policies and state change only via authorized actors, with versioning and audit | Callers cannot toggle via parameters; unauthorized scope, deadline, or quota edits rejected |

FO-09 governs episode closure and recovery verification; it grants no authority to exceed FO-04 while awaiting stability.

FO-05 requires measuring across actual shared scope. With only local counters and no proven aggregate allocation, do not claim tenant-wide quotas are met.

### 12.3. Example traceable specification

~~~yaml
requirement_id: FO-04
risk_id: TH-ERROR-07
risk: Exception continues indefinitely due to retries, restarts, or flapping state
control_scope: Supplemental risk-scoring control
allowed_action: READ_SELF_BASIC_PROFILE
allowed_resource_relation: Principal's own profile within exact tenant
required_baseline:
  - Identity and credentials verified
  - Mandatory authorization and tenant grounded
  - Mandatory security state meets contract
  - Returned field set bounded
trigger: Unavailability error belonging to policy-permitted group
episode_start: First timestamp recorded by authoritative coordinator source
maximum_episode_seconds: 120
decision_boundary: Use exception only when decision timestamp is less than deadline
earlier_stop_conditions:
  - Policy or mandatory evidence expires
  - Valid DENY applies before decision point
  - Budget exhausted
  - No valid permit signal
  - Unable to record mandatory audit
failure_behavior: Do not execute via exception path
verification:
  - Check immediately before, at, and after deadline
  - Restarts and added nodes create no fresh deadline
  - Flapping dependency does not reset episode
evidence:
  - Episode ID, policy version, and start timestamp
  - Time source and acceptable skew
  - Outcomes at each enforcement point
owner: Application, identity, and operations teams
~~~

This is an illustrative specification, not a framework configuration. In real dossiers, replace conceptual scopes with concrete inventories, policy sources, and verification methods.

### 12.4. An example where budget stops before deadline

~~~text
T0       Qualifying error episode recorded
T0+30s   Example alert deadline
T0+75s   Tenant exhausts all 100 exception decisions
T0+75s   Exception path must stop even before 120 seconds elapse
T0+120s  No request may use this episode's deadline anymore
~~~

If a principal hits 10 uses earlier, that principal stops earlier. If the sliding-window budget was already exhausted by prior episodes, new episodes cannot exceed it either.

Limits are simultaneous constraints, not options where the easiest one to satisfy wins.

## 13. Risk-based verification design

### 13.1. Baseline cases and causal evidence

Use synthetic identities, tenants, and data in verification environments.

Before injecting faults, prove valid requests take the normal path and unauthorized requests are denied. If all requests already fail networking, subsequent results prove nothing about security branches.

For each decision, verify whether it was normal ALLOW, `ALLOW_LIMITED`, DENY, or blocked failure. Never use HTTP success status as sole proof of cause.

Public responses must obey API contracts and avoid leaking internal details. Exact classification may live in protected audits.

### 13.2. Failure and denial matrix

Test separately:

- Qualifying timeouts.
- Permitted unavailable connections.
- Valid DENY responses.
- Invalid origin or invalid signature responses.
- Invalid certificates.
- Payloads missing fields, mistyped, or unsupported versions.
- Programming bugs inside adapters.
- Failures of another mandatory control.

The goal is proving only the exact error class reaches exception evaluation. Never test a single thrown exception and conclude all error paths are safe.

Add tests where a DENY arrives while a request is preparing an exception decision. Behavior must follow the specified decision point, not whichever thread wins a race.

### 13.3. Time boundaries and restarts

Test immediately before, exactly at, and after deadlines; earlier credential expiration; policy expiration; expired stop leases; and untrustworthy time sources.

Node restarts mid-episode, added nodes, or region failovers must never mint fresh anchors.

In verification environments, use appropriate controlled-time mechanisms. Never alter live production clocks solely to run test cases.

Measure at the chosen grant or effect point, not only when a background flag-cleanup job runs.

### 13.4. Budgets and concurrency

Send concurrent requests across multiple enforcement points in test scope.

Reconcile total exception decisions against per-principal, per-tenant, per-episode, and sliding-window caps. The final boundary call must not overshoot due to concurrent requests seeing "one remaining."

Test restarting local counters, changing node IDs, and scaling pools. If architectures allocate sub-budgets, prove released or in-flight portions cannot be double-spent.

Simulate unavailable budget sources. The system must stop exception evaluation per FO-11 rather than assuming infinite balance.

### 13.5. Intentional abuse

Test whether callers can force timeouts, spam retries, rotate request IDs, or switch tenants to obtain extra unauthorized budgets.

Do not attack third-party systems. Use fault injection and load tests within authorized scope.

Limits hold only if enforcement points cannot be bypassed via secondary routes, background jobs, alternate proxies, or data-expansion parameters.

### 13.6. Stopping, recovery, and audit failures

Test stop signals with warm caches, nodes missing updates, and pending requests.

Simulate flapping services to prove stability windows do not reset episodes early. Valid DENY responses after service recovery must be honored.

Fill audit buffers, disconnect central logging, and restart processes. Outcomes must match the committed durability model.

A drill needs evidence across all enforcement points in the inventory. One passing node does not prove the whole cluster passes.

## 14. Operations and assurance-level reporting

Useful metrics include:

| Metric | Purpose |
| --- | --- |
| `ALLOW_LIMITED` decisions by action, tenant, and episode | Understand active exception scope |
| Episode age and remaining time | Detect risk of deadline overrun |
| Remaining budget and blocked counts | Reconcile volume limits |
| Triggering error categories | Catch misclassifications or fault-forcing attacks |
| Stop-signal latency per enforcement point | Verify ability to halt exceptions |
| Nodes with unknown state or version skew | Identify areas lacking sufficient evidence |
| Audit backlog, drops, or unreconciled records | Assess investigative quality |
| Reopen count and cumulative use across episodes | Detect living long-term in degraded mode |

When requirements specify maximum bounds, p95 or averages do not prove every request complied. Report violations and unobservable segments.

Reports must distinguish a service returning results from a service maintaining full baseline assurance. Never report "all controls active" while a layer is deliberately relaxed.

Frequent exception usage may indicate unsuitable dependency architecture or unrealistic initial targets. Fix root causes rather than bumping quotas or deadlines to silence alerts.

Risk-acceptance decisions also carry scope and expiration. Changing data types, privilege levels, or features requires re-evaluation rather than inheriting old exceptions.

## 15. Requirement phrasings that easily cause bypasses

| Insufficient phrasing | Problem | Clarification |
| --- | --- | --- |
| Let through when service fails | Unclear which errors, which conditions skipped | Classify outcomes and name controls eligible for exception |
| Open temporarily only | No anchor or deadline | Define episodes, time source, and decision points |
| GET-only so safe | GET can read sensitive or broad data | Restrict actions, resources, and field sets |
| Cached so still authorized | Cache may be stale or wrong context | Bind subject, tenant, action, resource, and freshness |
| Open breaker returns ALLOW | Confuses dependency protection with authorization | Separate breakers from decision policy |
| Each node allows only a few requests | Cluster total and autoscaling can exceed caps | Shared budget or provably bounded allocation |
| Restart resets timer | Exception can stretch indefinitely | Preserve episode deadline and budget |
| Alerting is enough control | Alerts do not block requests | Enforce stop conditions on decision path |
| Log later if unavailable now | Can lose mandatory evidence | Bounded durable buffer or stop exceptions |
| Health 200 means recovered | Actual control may still be broken | Valid response criteria and stability window |
| All incidents get same exception | Skips extra controls unexpectedly | Restrict strictly to evaluated dependencies and error classes |
| Auto-extend on expiry if still failing | Turns exception into permanent state | Stop and escalate under authority; never auto-reset |

Controlled fail open requires both a risk argument and simultaneously enforced constraints. Only when it is verifiable which actions remain allowed, why, until when, in what volume, and with what evidence showing the exception stopped is there a basis to accept that design.
