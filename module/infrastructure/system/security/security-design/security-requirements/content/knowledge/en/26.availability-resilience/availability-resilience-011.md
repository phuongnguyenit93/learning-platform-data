# Load shedding

## 1. What is load shedding?

**Load shedding** is proactively rejecting, dropping, or halting intake of part of the workload when a system cannot process all load within safe limits. The objective is preserving serving capacity for prioritized work, protecting resources, and avoiding cascading overload.

For example, when a service saturates, the system can reject optional report-creation requests before impacting transaction-confirmation flows. Rejected requests receive contract-defined responses rather than waiting indefinitely and occupying resources.

In the **Availability and resilience** chapter of the security requirements module, load shedding must be specified as an availability control. From information security goals and threat models, designers must establish:

- Which resources and business flows require protection.
- Which signals permit concluding the system must shed load.
- Which work is accepted, queued, degraded, or rejected.
- How priority permissions are verified.
- How clients, dependent systems, and operators must respond.
- Which evidence proves the policy works properly under overload and faults.

Avoid generic requirements like "the system must automatically shed load when needed." That phrasing fails to define activation timing, impact scope, business consequences, or test criteria.

### Learning objectives

After this lesson, learners can:

1. Distinguish load shedding from rate limiting, concurrency limits, graceful degradation, and autoscaling.
2. Translate resource-exhaustion scenarios into verifiable load-shedding policies.
3. Specify overload signals, priority tiers, enforcement points, and recovery conditions.
4. Protect transaction correctness, access permissions, and identities while shedding load.
5. Build metrics and test cases that do not conceal real failure rates.

## 2. Linking to security risks

Load exceeding capacity can stem from legitimate users, buggy clients, internal tasks, or intentional resource exhaustion. Systems cannot always determine sender intent before needing self-protection.

| Risk scenario | Affected asset or objective | Load-shedding decision to specify |
|---|---|---|
| Many heavy search queries | CPU, memory, DB connections | Reject new work before launching expensive queries |
| One tenant creates high volume | Shared capacity across tenants | Limit per-tenant consumption and allocate fairly |
| Slow dependent service | Waiting workers, connections, and queues | Curb new calls, shrink buildup, return clear outcomes |
| Clients retry concurrently | Intake and processing load amplified | Return overload signals and enforce retry budgets |
| Background tasks consume capacity | Interactive business flows slow down | Throttle or halt background intake per policy |
| Actor spoofs priority privilege | Capacity reserved for critical work | Verify priority tiers server-side |
| Rejection path emits excessive logs | CPU, I/O, and log storage | Keep rejection handling lightweight, bounded, yet observable |

Load shedding helps contain impact once load reaches the control point. It does not automatically protect network bandwidth or resources consumed at earlier layers. If threats target connection intake, payload bounds, or input decoding, apply corresponding controls at those layers.

Requirements must also state acceptable consequences. Rejecting a product-recommendation view differs from dropping an order already recorded as a succeeded transaction. Availability controls must never silently break business commitments.

## 3. Distinguishing related mechanisms

| Mechanism | Controlled quantity or behavior | Relationship to load shedding |
|---|---|---|
| Rate limiting | Requests by principal and time window | Can enforce quotas even while system is idle; can also support shedding |
| Concurrency limit | Work simultaneously occupying resources | Rejecting extra work when full is one form of load shedding |
| Bounded queue | Count, size, and age of queued work | Absorbs short bursts; when full or expired, shedding decisions apply |
| Circuit breaker | Calls to a dependency by failure state | Stops calling troubled dependencies; does not allocate all workloads |
| Graceful degradation | Result quality or features | Lowers serving cost; needs separate contracts on degraded outputs |
| Autoscaling | Deployed capacity | Adds capacity with delay and bounds; never replaces instant self-protection |
| Load shedding | Portion of work accepted when capacity falls short | Picks which work to reject to protect remaining targets |

Mechanisms combine naturally. For instance, an API has fixed tenant quotas, per-dependency concurrency caps, short queues, and policies dropping low-priority classes under degradation.

Specifications must distinguish rejection reasons. A user exceeding quota does not mean the whole system is overloaded. Similarly, one dependency failing does not prove app CPU is saturated. Distinguishing causes helps clients and operators choose appropriate responses.

## 4. Identifying what gets shed

### 4.1. Unit of work

Clarify whether policies apply to requests, background tasks, messages, streams, or sub-tasks inside requests. One request can spawn many queries or jobs; counting requests solely at the gateway may miss true cost.

For job-creation APIs, an "accepted" response carries a different commitment than immediate rejection. Once work is durably saved and intake-confirmed, never silently delete it claiming the system is shedding load. Honor job-state, failure, cancellation, or retry contracts.

For messages, define ack-on-receipt, retention, return-to-queue, or failure marking. Acking a message and dropping the work without matching business state risks data loss.

### 4.2. Decision timing

Prefer placing load-shedding decisions ahead of resource-heavy operations or side effects. Yet some decisions need caller identity and permissions. Multiple layers may be needed:

```text
Edge layer: connection, size, and intake-cost bounds
    ↓
Identity verification with dedicated resource budget
    ↓
Workload classification and authorization checks
    ↓
Admission by tenant, priority, and capacity
    ↓
Task execution and dependency calls
```

This diagram shows logical responsibilities, not mandatory separate services. The key is preventing unaccepted work from consuming major protected resources.

### 4.3. Do not confuse shedding with arbitrary cancellation

Load shedding is generally safer when rejecting unstarted work. If policies also allow stopping running tasks, specify safe abort points, rollbacks, re-runnability, and client-facing states.

A timed-out request may still be writing data. Returning an error does not prove zero side effects occurred. Outcome determination, status lookups, or idempotency are needed so retries do not create duplicate transactions.

## 5. Priority tiering via trusted policies

### 5.1. Priority tied to business goals and risks

A hypothetical system might classify work as:

| Class | Example | Policy under overload |
|---|---|---|
| A — critical | Essential business confirmations, authorized recovery actions | Protected reserved capacity and dedicated ceiling |
| B — standard | Valid interactive queries | Served from remaining capacity under fairness policy |
| C — deferrable | Optional report generation, non-urgent background sync | Reduce intake first, bounded queuing, or reject |

These labels are examples. Business and security teams must decide which operations truly need protection. Never assume every administrative operation outranks every user operation.

Every class still needs caps. If Class A has unbounded resources, a compromised privileged account can exhaust the entire system through the priority lane itself.

### 5.2. Never trust client-declared priority

Priority must derive from operation type, verified identity, and permissions. Client fields like `priority`, `tenant_id`, or `internal_call` never grant rights to reserved capacity.

If the gateway forwards priority metadata to backends, define trust boundaries and verification mechanisms. Backends must never accept identical headers from both trusted gateways and external clients without source verification.

Exceptions require approver, scope, expiration, budget, and audit trail. A persistent "bypass shedding" flag lacking an owner is a control bypass to avoid.

### 5.3. Fairness across tenants

"Drop 30% of requests randomly" reduces total load yet ensures no fairness. A heavy-sending tenant can still capture most served slots. Pair with tenant ceilings or fair schedulers when customer isolation is required.

Conversely, one identical cap for every tenant may conflict with differing service commitments. Specifications must publish approved allocation rules rather than leaving behavior to arrival-order chance.

## 6. Choosing overload signals and recovery conditions

### 6.1. Signals must track the bottleneck

No single metric fits all systems. Identify signals reflecting capacity shortages of protected resources.

| Signal | Usefulness | Limitations to note |
|---|---|---|
| Running task counts | Detects saturated execution capacity | Requires lifecycle and counting-scope definitions |
| Queue depth or size | Detects accumulating work | One giant job vs. many small jobs carry different costs |
| Queued work age | Detects latency and starvation risk | Percentiles can hide a few very old items; track max age when appropriate |
| CPU under real allocated budget | Detects compute saturation | Low CPU still occurs during DB or I/O bottlenecks |
| Memory and temp storage | Detects exhaustion risk | Delayed measurements; require safety headroom |
| Dependency call counts and waits | Detects downstream bottlenecks | Must separate capacity wait from execution time |
| Business latency and errors | Detects user impact | Measuring only completed requests misses hung tasks |

Units and scopes must be clear. "CPU 80%" can mean one core, whole host, or process quota. Wrong-scoped signals trigger too late or shed unnecessarily.

### 6.2. Avoiding open-close oscillation

If shedding engages the moment a metric crosses a threshold and disengages as soon as it dips slightly, policies flap continuously. Commonly needed parameters include:

- Aggregation windows and evaluation intervals.
- Entry threshold into shedding and lower exit threshold.
- Consecutive samples or minimum dwell duration for state changes.
- Ramp-up rate for re-admitted traffic.
- Immediate switch to emergency protection near hard limits.

For example, in a hypothetical model, enter shedding when queued work age exceeds 200 ms across 3 consecutive 1-second samples; start recovering only when queued work age stays under 80 ms and other safety conditions hold for 10 continuous seconds.

These thresholds illustrate specification style, not defaults. Define precisely whether age is maximum or a percentile, behavior on empty queues, and max metric staleness.

### 6.3. Missing telemetry does not mean healthy

If metrics are stale or unavailable, never default them to 0 and turn load shedding off. Specifications need fallback policies, such as enforcing verified static caps and halting load increases until valid signals return.

Fallback policies require expiration, scope, and alerting. Never open full admission solely because the controller or monitoring system went down.

## 7. From measured capacity to shedding policy

Suppose tests establish the system sustainably serves roughly 800 work units per second under recorded resources, dependencies, and processing costs. To illustrate, assume normalized-cost jobs arriving at admission:

| Class | Arrival load/sec | Admitted load in illustrative plan | Shed load |
|---|---|---|---|
| A | 150 | 150 | 0 |
| B | 750 | 650 | 100 |
| C | 300 | 0 | 300 |
| Total | 1,200 | 800 | 400 |

The illustrative plan sheds roughly 33.3% of arriving work at admission and prioritizes keeping Class A intact. This split explains allocation; it does not by itself build a safe controller.

In real application, re-verify:

1. Are rejection, authentication, and measurement costs accounted in the budget?
2. Do workloads genuinely share equal costs, or are weights and separate resource caps needed?
3. Do processing times climb when dependencies degrade?
4. Can the system absorb short bursts without breaching memory or concurrency caps?
5. If Class A alone exceeds capacity, what are Class A's ceiling and rejection behaviors?

Never treat a healthy-state throughput number as a fixed commitment under all conditions. Intake capacity must reflect real resources and active degradation. Hard limits on concurrent work, queues, or memory remain essential if dynamic controllers react slowly.

## 8. Response contracts and client behavior

### 8.1. Rejections must be clear

When requests are not admitted for execution, responses should state capacity-policy rejection, retry eligibility, and a correlation ID for investigation. Never return fake success or empty results indistinguishable from valid business outcomes.

For HTTP APIs, a contract might use `503` for temporary service capacity shortage and `429` for a principal exceeding its quota. Mappings must align with the project's API; do not assume every `503` means load shedding.

Illustrative response structure:

```json
{
  "code": "TEMPORARY_CAPACITY_REJECTION",
  "message": "Unable to accept task at this time.",
  "retryable": true,
  "requestId": "req-example-17"
}
```

`retryable: true` means eligible to retry per policy, not a directive to retry immediately. Responses must avoid leaking which tenant holds resources, secret capacities, or how to bypass priority checks.

### 8.2. Budgeted retries

Specifications must state who retries, max attempts, total deadlines, and backoff growth. If multiple layers retry independently, backend executions can surge despite a user sending one action.

Useful requirements include:

- Using backoff and suitable jitter to avoid synchronized client storms.
- Never retrying after business deadlines expire.
- Never breaching quotas or retry budgets merely because responses say retryable.
- Routing every attempt that creates real work through corresponding admission.
- For side-effecting operations, enforcing idempotency contracts or outcome lookups before resending.

If returning wait guidance like `Retry-After`, define semantics and client behavior. Wait expiry creates no guarantee capacity is free. Systems must still maintain safe ceilings when clients ignore guidance.

### 8.3. Deadlines and work past value

Tasks expiring before execution should be evicted from queues per policy instead of consuming capacity to produce useless results. Client-supplied deadlines must be bounded and validated; clients must never request infinite deadlines to hold resources.

For running tasks, cancellation must respect safe abort points. If requests terminate yet background jobs or remote calls linger, the system must keep charging those resources until truly released.

## 9. Quality reduction and preserving security guarantees

Instead of rejecting an entire request, systems can sometimes return reduced quality. For instance, temporarily omit optional recommendations or serve cached data within permitted staleness. This is an explicit policy needing approval per data type and operation.

| Degraded behavior | Conditions to specify |
|---|---|
| Drop optional features | Core result stays accurate and users notice omissions when needed |
| Serve cached data | Max age, permission scope, and cache-invalidation conditions |
| Reduce report detail | Permitted omitted fields and completeness indicators |
| Defer background work | Deferral bounds, waiting storage, and job status |
| Switch to read-only mode | Blocked operation scope and in-flight transaction behavior |

Never cut costs by dropping authentication, tenant authorization, integrity verification, or enforcing revoked permissions. Likewise, serving sensitive data from cache without permission checks is never a valid availability preservation option.

For operations requiring mandatory audits, define behavior when auditing fails. Per business requirements, systems may reject the operation or write to designed durable alternatives. Never let overload mode silently drop audit trails without a contract.

Intentional load shedding must preserve outcome semantics: succeeded, degraded, pre-execution rejected, accepted, execution failed, and undetermined must stay distinct where business-meaningful.

## 10. Distributed scope and recoverability

### 10.1. Local policies do not automatically become cluster-wide

Each instance knows its local resources and can shed load for self-protection. However, tenant caps or shared dependency capacity require broader scope for cluster-wide commitments.

If a tenant gets 10 tasks per instance, three instances can admit 30 tasks for that tenant. Never describe this config as "max 10 system-wide." Autoscaling and rolling deployments alter totals further.

Specifications must pick budget allocation methods: shared coordination, controlled capacity slices, or target-resource caps. If permitting errors during faults, state scope and consequences; never declare hard caps the mechanism cannot guarantee.

### 10.2. Controller or policy-store failures

Define which policy applies when new configs fail to load, versions mismatch, or coordinator contact drops. One approach holds the last valid config within a bounded lifetime alongside pre-allocated safe local caps.

Never let instances independently re-grant the whole shared budget on coordination loss. Capacity used by other workers still counts. If safe remaining capacity cannot be proved, curb new grants per fallback contract.

### 10.3. Health checks and operational capacity

Reserve enough capacity for health measurements, controls, and recovery, protecting these paths with proper permissions and limits. Endpoints labeled "health" must not become paths for unbounded expensive work.

Distinguish process alive, able to accept more load, and actively shedding. If high load gets interpreted as a dead process causing repeated restarts, the system loses more capacity right when trying to recover.

Removing an instance from traffic rotation must coordinate with the rest. If all instances pull themselves out simultaneously due to one slow dependency, routing layers run out of backends. Requirements must coordinate state and reactions across layers rather than letting them amplify each other.

### 10.4. Gradual recovery and reloading work

When signals return to safe zones, do not necessarily open full traffic or release all queued jobs simultaneously. Define ramp-up rates, evaluation steps, and conditions to return to shedding.

Deferred tasks, redelivered messages, and client retries all consume capacity during recovery. They must remain bound by limits and priorities. Avoid treating recovery traffic as privileged work exempt from controls.

If work was dropped per policy, state and consequences must be traceable. If committed to hold work for later, verify it still exists and neither runs twice nor vanishes upon system recovery.

## 11. Observing effectiveness without hiding failures

### 11.1. Minimum metrics

| Group | Metrics to define |
|---|---|
| Input | Requests reaching measurement point, work class, scope, validity state |
| Admission | Executed, queued, and rejected counts by reason |
| Resources | Active tasks, queue depth/bytes, wait age, remaining resources |
| Outcomes | Succeeded, failed, timed out, canceled, undetermined, and degraded outcomes |
| Policy | Current mode, version, trigger reason, and duration in each state |
| Recovery | Ramp-up load, remaining deferred work, re-overload transition counts |

Separate admission decisions from final outcomes. An admitted request is not yet a succeeded request; a queued job is not yet business-complete.

Example shedding ratio at an admission point:

```text
shedding_ratio = capacity-based rejections
                 / eligible requests evaluated at that point
```

Metric contracts must define "eligible," time windows, retry counting, and other rejection reasons. Counting attempts separately describes attempts, not unique affected users or transactions.

When the denominator is 0, display no samples or N/A per context rather than showing 0% as proof of good serving. Requests lost ahead of the measurement point must be observed at their respective layers; app metrics do not automatically cover them.

### 11.2. Never beautify SLOs by excluding shed requests

Latency of admitted requests can drop while shedding heavily. That is a useful signal yet does not prove overall experience improved. Place it alongside admission rates, success rates, and per-class outcomes.

For legitimate-request availability goals, do not automatically drop shed requests from evaluation denominators merely because rejection was intentional. Exclusions must be written in SLO contracts. Simultaneously track:

- Latency targets of admitted work.
- Outcome targets across all eligible requests within committed scope.
- Dedicated protection levels for critical flows under defined input load.

Metrics counting only completed requests can miss hung tasks. Track active counts, task ages, and deadlines to avoid misreading the system as healthy simply because only fast requests finished.

### 11.3. Budgeted logging and auditing

Writing detailed logs for every rejected request during a surge can add overload. Pair full counters with sampled or aggregated events, publishing policy so investigators do not mistake log samples for total counts.

Never log tokens, secrets, or sensitive payloads in shedding logs. Metric labels require bounds to avoid uncontrolled series explosion from attacker inputs.

Changes to thresholds, priority tiers, exceptions, forced modes, and operational interventions require policy-compliant auditing. Records should capture actor, scope, before/after versions, rationale, timestamp, and outcome.

## 12. Illustrative verifiable requirement set

Suppose a service has three classes A, B, and C as earlier. The requirements below illustrate connecting risks, architecture, and test criteria. Numbers need validation against project capacity profiles before becoming real commitments.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| LS-01 | Policy defines workloads, resources, instance or cluster scope, owner, and version | Cross-check config with admission points and risk docs |
| LS-02 | Requests rejected pre-execution never start heavy queries, create jobs, or cause protected business effects | Traces at workers, DB, or job creators under overload tests |
| LS-03 | Priority class derives server-side from operation and verified permissions; metadata spoofing cannot promote classes | Send identical operations with varying priority and tenant headers |
| LS-04 | Within committed execution scope, never exceed 80 running tasks and 200 waiting items; queued items hold only budgeted metadata | Reconcile real tasks, queues, and sizes during burst load |
| LS-05 | Dynamic shedding activates when max queued wait age exceeds 200 ms across 3 consecutive valid 1 s samples; hard caps hold even before 3 samples | Control inputs and measurement intervals; verify transitions vs. hard caps |
| LS-06 | Begin recovery only when max wait age stays under 80 ms and designated resource signals stay safe for 10 continuous seconds; empty queue has wait age 0 if telemetry valid | Boundary-oscillation tests and recovery sample sequences |
| LS-07 | Never treat stale samples as healthy; staleness bounds and static fallback policy are configured with visible status and alerts | Halt telemetry updates under load |
| LS-08 | Response contracts distinguish capacity shortage, quota exceedance, and undetermined business outcomes; retries have budgets | Verify API, clients, and backend attempt counts |
| LS-09 | Never silently drop intake-confirmed jobs or messages; all cancel, fail, and defer states obey business contracts | Reconcile durable data before, during, and after overload |
| LS-10 | Shedding mode never bypasses authn, authz, tenant isolation, or mandatory audits for sensitive actions | Unauthorized access and audit-system failure tests during shedding |
| LS-11 | During recovery, intake ramp-up and deferred-work reload follow approved rates; all work stays subject to resource caps | Traffic-reopen tests alongside retries and backlogs |
| LS-12 | Reports display dropped, admitted, final outcomes, and policy version over aligned time scopes | Reconcile counters, traces, and identifiable request batches |

For LS-04, finalize metadata size limits before acceptance rather than writing "small." For LS-06 and LS-07, config profiles must list safe signals, max sample age, and concrete fallback policies. These are mandatory implementation-spec parameters, not gaps for systems to guess.

If demanding minimum service levels for Class A, add success rates or latencies paired with load profiles and dependency conditions. You cannot promise all Class A requests succeed under unbounded Class A load.

## 13. Acceptance criteria and test cases

### 13.1. Proving rejection ahead of expensive work

```gherkin
Given the system is in the defined load-shedding mode
And policy rejects unstarted Class C work
When a valid Class C request reaches admission
Then the request receives the capacity-shortage code per contract
And no heavy query or new job is created for that request
And shedding counters record the accurate class and reason
And the response leaks no activity of other tenants
```

Observe at execution points or protected resources. Inspecting HTTP status codes alone does not prove requests spawned no backend work.

### 13.2. Preventing priority spoofing

```gherkin
Given an identity authorized only to perform Class C operations
When the client adds header priority=A or internal_call=true
Then priority remains determined by actual permissions
And the request cannot use reserved capacity unauthorized
And tenant filters do not alter from unverified metadata
```

Repeat across relevant internal APIs, gateway paths, and direct access paths included in test scope. Operational exceptions must also be tested for permissions, expiration, and auditing.

### 13.3. Threshold and recovery evaluation

For LS-05's example, feed three consecutive valid samples with max wait ages of 210 ms, 230 ms, and 240 ms. Verify the system enters shedding after the third sample per configured cadence.

Next, feed samples below 80 ms while injecting one violating sample before 10 seconds elapse. Recovery counters must follow the defined continuous policy; never re-open merely because the interval average is low. Once a safe sequence completes, verify ramp-up pace rather than checking only a single boolean flag.

With sudden spikes before three trigger samples accumulate, hard ceilings must still hold. Test empty-queue-with-valid-telemetry separately from missing-telemetry, as they carry different meanings.

### 13.4. Testing integrity of accepted work

Create a job and receive intake confirmation before activating shedding. Then induce overload, client timeouts, and service recovery. Reconcile job state, business side effects, and execution counts against idempotency contracts.

Results must prove accepted jobs did not vanish silently, states were not falsely marked succeeded, and resent requests produced no out-of-policy duplicates. Where cancellation is permitted, require state and matching completion or rollback evidence.

### 13.5. Testing retries and cascading failures

Slow down dependencies and check concurrent calls, retries, and task ages. Clients ignoring wait directives must also fail to push systems past committed caps.

Trace whether gateways, applications, and workers retry the same operation together. Upon dependency recovery, run backlogs and retries concurrently to verify load ramp-up causes no secondary overload spikes.

### 13.6. Testing effectiveness of protecting critical flows

Test profiles must lock deployment config, data, workload ratios, processing-time traits, dependency health, ramp durations, and sustain times. The 1,200 units/second model earlier can serve as a starting point, yet real costs must be measured before locking acceptance thresholds.

In the same test, compare per-class success rates and latencies against resource ceilings and drop rates. Do not prove only that admitted latency dropped. Without quantitative targets for Class A and matching load profiles, you cannot conclude the policy meets Class A protection commitments.

### 13.7. Testing controller and telemetry faults

Minimum scenarios include lost metrics, delayed samples, corrupt configs, version skew across instances, coordinator loss, and new instances joining while already overloaded.

Verify the system does not open full admission, multiply shared budgets, or use stale data as recovery proof. Operators must see fallback modes, reasons, and active versions.

## 14. Common specification mistakes

| Error-prone specification | Consequence | How to clarify |
|---|---|---|
| "Return errors when CPU is high" | May trigger at wrong scope or too late | Tie signals to resources, sample intervals, and transition rules |
| "Drop 30% randomly is enough" | Ensures neither tenant isolation nor critical-class service | Define allocations, caps, and fairness policies |
| "Request returned 503 so zero side effects" | Work may already have run or written data | Separate pre-execution rejections from undetermined outcomes |
| "High-priority class has no limits" | Priority paths can exhaust the system | Cap both dedicated capacity and aggregate resources |
| "Queues hold all requests until free" | Memory, storage, and wait times grow unbounded | Cap counts, sizes, wait ages, and full behavior |
| "Autoscaling solves overload" | Capacity lags or dependencies stay bottlenecked | Maintain independent shedding while waiting |
| "No metrics means load cleared" | Policies re-open right while blind | Use unknown states and fallback bounds |
| "Shed requests excluded from availability" | Reports hide user impact | Specify SLO samples and report both intake and final outcomes |
| "Log everything for debugging" | Rejection path becomes an I/O bottleneck | Use counters, aggregation, and policy-guided sampling |
| "Recovery means open 100% immediately" | Backlogs and retries cause another overload wave | Ramp gradually, keep caps, and re-evaluate signals |

## 15. Embedding load shedding into the development lifecycle

In analysis, identify critical business flows, exhaustible resources, and consequences of rejecting each work type. Link policies to threat scenarios, tenants, and service commitments.

In design, finalize priority tiers, admission points, response contracts, hard limits, dynamic controllers, and fallback behaviors. Clearly assign responsibilities across gateways, apps, workers, clients, and monitoring.

In implementation and acceptance, tie requirements to versioned configs and tests for load, access control, data integrity, dependency faults, and recovery. Reconcile evidence between admission decision points and real execution points.

In operations, track per-class impact, drop rates, degraded durations, and post-recovery stability. Any change to workloads, retries, instance counts, data schemas, or dependencies can alter capacity; re-evaluate thresholds rather than keeping them forever.

Emergency exceptions require accountable owners, expirations, and return paths to approved policies. Turning off shedding to appease one user complaint can impact the entire system, requiring capacity grounds and decision trails.

## 16. Self-check exercise

A service has the policy "if CPU exceeds 85%, return 503 for 40% of requests." Every request is fully read into memory and permission-queried from the DB before checking CPU. Clients self-set a priority header; requests with this header are never dropped. On every 503, three layers retry immediately. When telemetry drops, the controller treats CPU as 0 and opens full traffic. Dashboards measure only latency of successful requests.

Perform the following:

1. Identify resources and priority paths that can still be exhausted.
2. Rewrite pre-auth and post-auth checkpoints along accurate trust boundaries.
3. Define work classes, resource ceilings, and behavior when the critical class itself exceeds capacity.
4. Specify activation triggers, recovery conditions, and policies when metrics are invalid.
5. Write rejection and retry contracts for both clients and internal layers.
6. Identify metrics needed to evaluate the experience of all valid requests.
7. Write two test cases: priority spoofing and recovery concurrent with backlogs plus retries.

A complete solution connects shedding decisions to actual resources, authorized priority, business state, and measurement evidence. Load shedding satisfies security requirements when it preserves committed guarantees within defined load bounds while truthfully representing unserved work.
