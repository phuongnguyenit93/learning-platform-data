# Bulkhead — Specifying resource isolation requirements to prevent cascading failures

## 1. What security problem does a bulkhead solve?

A bulkhead is a mechanism that partitions resources or processing capacity into bounded compartments so a failure in one compartment cannot consume all capacity of another. The name evokes watertight compartments on a ship: when one compartment floods, the blast radius must be contained.

In software systems, resources needing isolation may be processing threads, active tasks, database connections, caches, queues, or workers. Isolation boundaries may follow feature types, dependent services, tenants, or task criticality.

For example, an admin portal provides profile lookup and report export. The report storage service slows down, causing export requests to hold threads and connections longer. If both features share unpartitioned resources without separate limits, users who are not exporting reports may also be unable to look up profiles.

Within the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson treats bulkheads as a way to translate resource-exhaustion and cascading-failure risks into concrete security requirements:

- Which functions or principals must be isolated from one another?
- Which resources are capped and where are limits enforced?
- When full, does the system reject, wait boundedly, or switch to asynchronous processing?
- Which functions must continue responding when one compartment saturates?
- How must data, authorization, and auditing remain accurate in degraded mode?
- What evidence proves isolation boundaries genuinely hold?

Bulkheads do not guarantee the system withstands every load level. They cap consumption per design and shrink blast radius under stated assumptions.

## 2. From operational incidents to threat modeling

A legitimate user can generate many resource-intensive tasks. A tenant with large datasets can accidentally cause the noisy neighbor effect. A slow dependent service can also hold system resources long enough to create denial-of-service impact.

We do not need to assume every incident is intentional. Security requirements should cover abuse, deployment bugs, and dependent-service degradation alike.

| Scenario | Affected asset or objective | Requirement direction |
|---|---|---|
| Export feature holds all workers | Lookup and admin capability | Dedicated worker budget for export feature |
| One tenant consumes all shared capacity | Availability for remaining tenants | Per-tenant limits paired with aggregate limits |
| Dependent service is slow | Threads, sockets, and memory held long | Concurrency limits, timeouts, and actual work termination |
| Queue grows unboundedly | Memory, latency, and recovery capability | Bounded queue capacity and wait duration |
| Every failure spawns multiple retries | Recovery load exceeds processing capacity | Retry budgets contained within the same resource limits |
| Client self-declares high priority | Capacity reserved for critical work gets hijacked | Server-side classification grounded in verified identity |
| Under overload, system skips permission checks | Data confidentiality and integrity | Degraded mode never weakens authentication, authorization, or auditing |
| Multiple compartments share one bottleneck | Superficial isolation yet failures still cascade | Inspect the entire resource path |

Objectives should be stated in terms of outcomes, such as:

> When the report export feature saturates within the defined test load scope, the lookup feature allocated dedicated resources must continue meeting approved response targets; over-limit requests must be rejected in a controlled way without causing unbounded resource growth.

This statement still needs scope, metrics, and acceptance criteria before becoming a complete requirement.

## 3. How do bulkheads differ from neighboring mechanisms?

| Mechanism | Primary control | What it does not guarantee alone |
|---|---|---|
| Bulkhead | Work counts and resources held per compartment | Does not automatically cap every resource type or shared bottleneck |
| Rate limiter | Intake rate over a time interval | Slow requests can still accumulate high concurrency |
| Timeout/deadline | Allowed duration of an operation or entire request | Client stop-waiting does not mean underlying tasks stopped |
| Circuit breaker | Restricts calling a failing dependency | Does not pre-partition resources across all work groups |
| Backpressure | Signals senders to slow down when receivers lack capacity | Does not create extra resources and requires sender compliance |
| Quota | Usage cap per principal or period | Daily quotas do not substitute for concurrency limits |

Mechanisms often work together. A dependency with a circuit breaker can still fill a pool before the breaker opens. An API with rate limits can still exhaust threads if processing times spike. Bulkheads cap how much work is held in such situations.

## 4. Choosing isolation boundaries aligned with risk

### 4.1. By function

Separating interactive lookups from data exports or batch processing prevents long tasks from consuming capacity needed by short operations. Boundaries should rest on resource characteristics and criticality, not just endpoint names.

If two endpoints call the same unpartitioned connection pool, placing two semaphores at the HTTP layer may be insufficient to protect the database.

### 4.2. By dependency

Each dependency can have a cap on in-flight calls. When one service slows down, it can hold at most its allocated resource share.

Inspect the entire call chain. If one inbound request fans out into multiple calls, an inbound request limit does not directly equal a limit on downstream connections.

### 4.3. By tenant or principal

Per-tenant limits reduce the risk of one customer exhausting a shared compartment. They typically need pairing with aggregate caps:

```text
tenant_task_count ≤ tenant_limit
total_tasks_in_compartment ≤ compartment_limit
```

Per-tenant limits alone do not stop total tenants from exhausting resources. Aggregate limits alone do not ensure other tenants still get served.

Partition keys must come from verified identities and tenants. Never use client-declared headers directly to grant priority budgets or spawn new compartments.

### 4.4. By criticality

Dedicated capacity may be reserved for incident management or security controls. However, an admin role does not automatically put every task they run into the priority compartment.

Rules must bind to approved operation types. Exporting a massive report remains a report-export job even when run by a high-privilege user.

### 4.5. By technical isolation level

| Implementation option | Impact scope it can bound | What still requires evaluation |
|---|---|---|
| Semaphore / concurrency limit | Tasks holding permits | Real OS threads, CPU, memory, shared connections |
| Dedicated thread or worker pools | Execution capacity per work group | Process memory, scheduler, I/O, and shared resources |
| Dedicated connection pools or guaranteed connection quotas | Connection usage per group | DB CPU/I/O, locks, and server connection count |
| Separate processes or deployments | Partial runtime failure domain and resource allocation | Shared infrastructure, network, DB, and platform services |
| Deeper infrastructure separation | More resource layers and failure domains | Operational cost and unseparated dependencies |

No single technique addresses every risk. Clearly state which resources a bulkhead protects and which remain shared.

## 5. Building resource budgets

### 5.1. Defining limit units

Statements like "max 10" or "small pool" cannot be accepted without units:

- Ten in-flight HTTP requests or ten background tasks?
- Ten calls to one dependency or ten database transactions?
- Limit per instance, per tenant, or cluster-wide?
- Queue measured in item counts, total bytes, or both?
- Do caps cover retries, fan-out, and tasks still running after timeouts?

A good requirement must answer these questions.

### 5.2. Relating arrival rate to concurrent work

Under relatively steady conditions, an estimation relationship can be used:

```text
average_concurrent_work
    ≈ arrival_rate × average_time_in_system
```

For example, 20 requests/second with an average 0.1-second processing time corresponds to roughly 2 concurrent requests on average. If processing time jumps to 5 seconds, average demand can reach roughly 100 concurrent requests.

This is a budgeting tool under suitable conditions, not a formula proving safety during traffic bursts or instability. Consider processing-time distributions, tail latency, data sizes, and representative load tests.

### 5.3. Example per-instance budget

Suppose the admin portal has two compartments:

| Attribute | Interactive lookup | Report export |
|---|---|---|
| Max executing tasks | 24 | 4 |
| Max waiting requests | 8 | 0 |
| Max admission wait time | 100 milliseconds | No waiting |
| End-to-end request deadline | 2 seconds | 8 seconds |
| Max reserved DB connections | 32 | 8 |
| Behavior when compartment full | Controlled rejection | Immediate rejection; never spill to lookup compartment |

In this example, the instance's total DB connection budget is 60, comprising 32 for lookup, 8 for export, 8 for auditing, and 12 for operational tasks. Dedicated allocations must be enforced by suitable mechanisms; four config numbers create no guarantee if every group still competes in the same pool.

Max connection counts must be cross-checked against actual behavior. If an export task opens multiple connections or fans out, prove four tasks cannot exceed the eight connections allocated to this compartment.

Values above are illustrative. Reserving 32 connections does not mean the DB can handle 32 heavy concurrent queries without hurting other groups. CPU, I/O, locks, and queries can still act as shared bottlenecks.

### 5.4. From instance to cluster-wide

With N instances each allowing 4 export tasks, cluster-wide execution limits can reach `4 × N`. Autoscaling must never accidentally multiply DB consumption past approved capacity.

A cluster-level requirement must specify:

- Maximum instance count and total resource budget at that scale.
- Whether tenant limits apply locally or cluster-wide.
- Whether execution-granting ensures appropriate atomicity.
- Behavior when the coordinator or limit state store loses connectivity.
- Conditions to reclaim, expire, or reconcile permits without letting old and new work overlap past limits.

Never treat local limits as cluster-wide tenant caps. If temporary overshoot is chosen, specify error bounds, lifetime, and accepted risks.

## 6. Queues, timeouts, and permit lifecycles

### 6.1. Queues are also resources to limit

Capping workers while allowing unbounded queues can shift outages from thread exhaustion to memory exhaustion. A queue entry can hold payloads, context references, and connection metadata, not just a tiny job ID.

Requirements should stipulate:

- Max item count and retained data size.
- Max wait time before starting execution.
- How expired or canceled items are evicted.
- Full-queue behavior and how information returns to senders.
- For durable queues: storage capacity, job age, retention, and post-recovery drain speed.

With asynchronous report export, separate the intake API, job queue, and workers. Each layer needs its own budget; an API returning a job ID quickly does not prove the downstream pipeline is isolated.

### 6.2. Timeouts do not mean resources were returned

When a client stops waiting, DB queries or network calls may keep running. Returning the permit right at timeout while old work still holds resources allows admitting extra work and breaching real limits.

Principle to specify:

> A permit representing resource-holding work may be returned only when the work and resources counted toward the limit have genuinely ended or been confirmed released.

A timeout response may return to the client earlier, yet still-running work must stay charged against the budget. If work cannot be canceled, compartments may stay full; designs need mechanisms to handle hung tasks or isolate workers appropriately.

Never treat lease expiration as proof work stopped. With distributed limits, handle cases where an old holder loses connectivity yet keeps executing while a new holder receives a permit.

### 6.3. Conceptual processing flow example

```text
handle(request):
    context = verify_identity_and_authorization(request)
    lane = classify_operation_on_server(request.operation, context)
    tenant_key = context.verified_tenant_id

    reservation = try_reserve_tenant_and_lane(tenant_key, lane)

    if reservation is denied:
        record_bounded_rejection_metric()
        return documented_overload_response()

    try:
        task = start_actual_work_with_deadline(request, lane)
    catch start_error:
        reservation.release_once()
        return mapped_failure(start_error)

    on_actual_completion(task):
        release_task_resources()
        reservation.release_once()

    return response_or_timeout_to_client(task)
```

This is pseudocode, not a library API. `try_reserve_tenant_and_lane` needs clear reservation semantics: if unable to hold both conditions, never leak a partially acquired permit. Startup failures must distinguish never-created tasks from tasks already dispatched and still running.

Success, failure, cancellation, and timeout paths must release exactly once. Client wait cancellation must never skip cleanup callbacks or release permits early.

Authentication can also consume resources. Application-layer bulkheads do not automatically protect pre-admission steps. Request-size limits, ingress protections, and suitable budgets for pre-processing are required; never wait until reading a huge payload to think about limits.

## 7. Overload behavior must preserve security controls

### 7.1. Controlled rejection

When a compartment is full, the system must respond per published contract. For instance, tenant limit exceedance may use HTTP 429; capacity exhaustion for a service group may use HTTP 503, depending on approved API semantics.

Requirements must specify response codes, error structure, return deadlines, and retry policy. Never include internal topology, other tenants' info, or sensitive data in messages.

Even when retry guidance is provided, callers still need randomized backoff and retry caps. One rejection response must not automatically spawn multiple out-of-budget internal calls.

### 7.2. Never borrow compartments in boundary-breaking ways

When the export compartment fills, spilling tasks to the lookup pool can erase isolation goals. If spare-capacity sharing exists, specify limits, preemption conditions, and protected minimum capacity.

For security requirements needing reserved capacity, the simpler-to-verify option is forbidding lower-priority compartments from borrowing that allocation.

### 7.3. Degraded modes never bypass permissions or auditing

Examples that must be prohibited in specifications:

- Skipping authorization checks because the authorization service is busy.
- Switching to a cache lacking proper tenant boundaries.
- Temporarily disabling auditing for sensitive operations to boost throughput.
- Serving stale data without evaluating access permissions and freshness requirements.
- Assigning high-priority labels from unverified headers.

If an operation requires durable auditing and the audit path fails to meet it, policy must specify blocking, safe queuing, or approved alternatives. Reserving an audit pool alone does not solve durable persistence and data-loss concerns.

### 7.4. Fairness across tenants does not emerge automatically

A shared compartment with an aggregate cap can still be monopolized by one tenant. Tenant caps block that yet do not guarantee freedom from starvation when multiple tenants contend for remaining capacity.

If fairness guarantees are needed, specify scheduling policies, minimum capacity, or bounded-wait guarantees. Simultaneously cap created compartments/counters; senders must not be able to generate infinite partition keys to exhaust memory.

Key cleanup must avoid deleting counters for still-running tasks and recreating fresh ones to bypass limits. Tenant metrics and labels also require cardinality control; never inject arbitrary identifiers as unbounded monitoring labels.

## 8. Illustrative security requirement set

### 8.1. Test assumptions

The example below uses the admin portal and budgets from Section 5.3. Tests use one instance, fixed synthetic data, a valid user set, and documented infrastructure configurations.

After 60 seconds of warm-up, sustain 20 lookup requests/second for a 5-minute observation window while slowing export dependencies and generating enough export requests to keep the export compartment continuously full. Lookup protection criteria are:

- p95 latency of successful responses at most 300 milliseconds.
- Lookup error rate at most 1% over all sent lookup requests.
- Timeouts, connection errors, and lookup rejections count as errors, never excluded from the denominator.
- Report both successful and failed counts; never use only the p95 of a few successful responses to declare pass.

These are criteria for a scoped acceptance scenario, not commitments for arbitrary data, instance counts, or attack levels.

### 8.2. Requirement matrix

| ID | Verifiable requirement | Owner | Pass evidence |
|---|---|---|---|
| BULK-01 | Each operation is mapped server-side to an approved compartment; tenant and priority derive from verified context. | Application | Operation inventory; header-spoofing tests fail to alter tenant or priority lane. |
| BULK-02 | Per instance, at most 24 lookup tasks and 4 export tasks execute; work still running post-timeout remains counted. | Application | Metrics and worker/dependency observations proving caps across failures, cancels, and timeouts. |
| BULK-03 | Lookup queue holds max 8 requests, max 100 ms wait; export compartment has no in-memory queue. | Application | Under saturation, waits stay within bounds; wait-expired requests do not run later. |
| BULK-04 | Each tenant runs max 2 export tasks per instance in this example while honoring the total cap of 4. | Application | One tenant cannot take all four slots; running tasks never drop from counters. |
| BULK-05 | DB budgets 32/8/8/12 must be enforced; total config stays within 60 connections per instance. | Platform/DB | Effective config and per-group connection measurements; export never uses lookup or audit shares. |
| BULK-06 | When export compartment is full, p95 rejection latency is at most 100 ms in test scenario; tasks never spill to lookup compartment. | Application | Contract-compliant responses and end-to-end timing; zero execution in other pools. |
| BULK-07 | Under Section 8.1 scenario, lookup achieves p95 ≤ 300 ms and error rate ≤ 1% while export is saturated. | Service owner | Valid load report, latency distribution, error denominator, and environment config. |
| BULK-08 | Lookup 2 s and export 8 s deadlines propagate per design; timeouts never release permits before real work stops and counted resources free. | Application | Timeout traces, actual stop timestamps, connections, and permit counts across every termination path. |
| BULK-09 | Retries and fan-outs count against corresponding resource budgets; no execution path bypasses admission. | Application | Dependency fault tests; actual total calls stay within approved limits. |
| BULK-10 | In degraded mode, authentication, authorization, tenant boundaries, and mandatory audit policies remain in force. | Security/Application | Control-service and audit-compartment fault tests; zero unauthorized sensitive operations. |
| BULK-11 | Active usage, waiting, rejections, timeouts, and unstopped tasks are observable per compartment; rejection storms cause no unbounded logs or metrics. | Operations | Dashboards, aggregated metrics, logging policy, and rejection load tests. |
| BULK-12 | Changes to instance count, limits, or resource-sharing policy re-evaluate cluster-wide budgets and test before rollout. | Platform | Max deployment config, dependency budgets, and scaling test results. |

Each row is a requirement or related condition group for illustration. In real projects, split further if independent ownership or test criteria are needed.

BULK-04 is a local limit, not a commitment to "at most two tasks per tenant system-wide." If the business needs cluster-wide caps, add dedicated mechanisms and criteria.

### 8.3. Complete requirement specification template

```text
ID: BULK-02
Objective: limit impact of report export on lookup
Risk: R-AVAIL-03 — export tasks hold resources when dependencies slow
Scope: one API instance under approved configuration
Limits:
  - Lookup: max 24 actually executing tasks
  - Export: max 4 actually executing tasks
  - Retries and work unstopped post-timeout remain counted
When no capacity remains:
  - Obey per-compartment queue and rejection contracts
  - Never route export to lookup pool
Permit release conditions:
  - Resources represented by the permit have been freed
  - Released exactly once on every termination path
Owner: application team
Tests: T-BULK-01, T-BULK-03, T-BULK-04
Evidence: metrics, traces, and actual worker/connection observations
```

Denominators and scopes must remain consistent across configurations, dashboards, and test cases.

## 9. Observability, alerting, and incident response

### 9.1. Minimum signals

| Signal | Question it helps answer |
|---|---|
| Configured limits and running task counts | Is a compartment at or exceeding its budget? |
| Queue depth and item age | Is stale work accumulating? |
| Rejections by reason | Tenant limit exhausted, compartment full, or coordination error? |
| Admission and processing latency | Is time spent queuing or in dependencies? |
| Timeouts, cancellations, and still-running tasks | Did clients stop waiting while resources stay held? |
| Connections, workers, memory, and I/O | Is a shared bottleneck defeating isolation? |
| Throughput and errors of protected compartments | Is the availability we aim to protect genuinely preserved? |

Do not monitor only the saturating compartment. The crucial goal is proving the remaining compartments keep serving.

### 9.2. Example alert conditions

In the illustrative system, alerts may trigger when the export compartment stays at max utilization for 60 continuous seconds, or when lookup violates targets during export saturation. Formal operational criteria must specify calculation windows, minimum sample counts, alert latency bounds, and clear conditions.

A full compartment rejecting properly by design signals a load event to investigate. A full compartment alongside real resource consumption exceeding budgets signals a limit-enforcement bug. The two situations need different priorities and responses.

Bound or aggregate rejection logs to avoid creating a new resource-exhaustion path. This policy must retain sufficient counts and evidence without accidentally dropping mandatory audits for sensitive actions.

### 9.3. Controlled recovery

When dependencies return, queues and retries can create large load surges. Recovery procedures must throttle work intake, cancel expired items, preserve compartment caps, and monitor protected functions.

Never raise limits until alerts clear. Changes must rest on dependency capacity and cluster-wide budgets; merely enlarging API pools can shift the problem to the DB.

For side-effecting tasks, retries or recovery must account for idempotency, execution-time permissions, and task states. Bulkheads do not automatically prevent duplicate updates or stop already-canceled tasks from writing data.

## 10. Acceptance test matrix

Tests run in a controlled environment using synthetic data and documented load bounds. A live attack is unnecessary to prove requirements; inject latency, constrain dependencies, and generate representative load.

| Test ID | Test condition | Expected outcome | Traceability |
|---|---|---|---|
| T-BULK-01 | Hold export tasks on slow dependency; send requests past four slots. | Only four export tasks execute; excess rejected on time; lookup pool unused. | BULK-02, 03, 06 |
| T-BULK-02 | Run lookup and export load per Section 8.1; inspect DB and memory too. | Lookup meets p95 and error rate; shared resources do not break isolation targets. | BULK-05, 07, 11 |
| T-BULK-03 | Force client timeout or disconnect while dependency has not stopped. | Still-running work stays budgeted; no excess intake; permit reclaimed properly on finish. | BULK-02, 08 |
| T-BULK-04 | Inject pre-start errors, runtime errors, cancels, and response errors. | Zero permit leaks or double-releases; active count returns to true level post-test. | BULK-02, 08 |
| T-BULK-05 | Tenant A sends many export tasks; Tenant B simultaneously has valid demand. | A stays within two tasks per instance; B uses remaining capacity per scheduling policy. | BULK-01, 04 |
| T-BULK-06 | Fill lookup queue and let some requests exceed 100 ms wait. | Max eight items; wait-expired items never execute late; memory stays budgeted. | BULK-03, 11 |
| T-BULK-07 | Alter tenant/priority headers; invoke retry and fan-out paths. | Cannot switch compartments unauthorized; zero admission bypasses; total limits hold. | BULK-01, 09, 10 |
| T-BULK-08 | Make authorization or audit-write services unresponsive. | Sensitive operations follow approved policy; checks never skipped and tenant bounds intact. | BULK-10 |
| T-BULK-09 | Scale instances to max allowed while generating export load. | Total connections and tasks stay in cluster budget; local limits not misreported as global. | BULK-05, 12 |
| T-BULK-10 | Recover dependency after slowdown with pending/retry work. | No out-of-budget drain spikes; expired work handled properly; lookup continues meeting criteria. | BULK-07, 08, 09 |
| T-BULK-11 | Generate many rejected requests and invalid partition keys. | Cardinality bounded; no arbitrary pools created; logs/metrics do not exhaust resources. | BULK-01, 11 |

Results need actual counts, not just configuration screenshots. A semaphore reporting four used permits does not prove only four queries are running if permits return early or another call path bypasses it.

Each run should record app version, pool configs, input data, policy version, instance count, fault-injection timeline, and measurement reports. Comparing against baseline load under matching conditions helps spot shared bottlenecks.

## 11. Tracing requirements to risks and architecture

A traceability chain suited to the development lifecycle:

```text
Information security objective
    → Resource-exhaustion or cascading-failure scenario
    → Requirement BULK-xx
    → Architectural boundaries and budgets
    → Config / admission and reclamation implementation
    → Test T-BULK-xx
    → Acceptance evidence and operational metrics
```

| Objective | Risk | Requirements | Architectural decision | Verification |
|---|---|---|---|---|
| Keep lookup up during slow export | Export holds all resources | BULK-02, 05, 07 | Dedicated execution lane and DB budget | T-BULK-01, 02 |
| Curb noisy neighbors | One tenant monopolizes export lane | BULK-01, 04 | Verified tenant key; tenant and aggregate limits | T-BULK-05, 07 |
| Preserve caps during faults | Timeout frees permit while work continues | BULK-02, 08 | Track actual resource lifecycle | T-BULK-03, 04 |
| Keep authz during degradation | Fallback drops controls to keep serving | BULK-10 | Approved degradation and audit policies | T-BULK-08 |
| Avoid post-scaling overload | Per-instance caps multiply with instances | BULK-12 | Cluster-wide budgets and limits | T-BULK-09 |

When adding endpoints, changing queries, increasing fan-out, altering retry policies, or changing max replicas, re-evaluate budgets and tests. Keeping pool names unchanged does not prove risk stayed constant.

Exceptions need scope, rationale, compensating controls, approver, and expiration. Never drop a call path from the inventory just to make metrics look passing.

## 12. Common specification mistakes

| Phrasing or implementation | Why insufficient | How to improve |
|---|---|---|
| "The system must have bulkheads." | Lacks resources, boundaries, and outcomes | Specify isolated groups, budgets, and saturation tests |
| "Each API has its own pool." | May still contend on DB, CPU, or memory | Map resource paths and test shared bottlenecks |
| "Limit four requests." | Unclear if instance, tenant, retries, or still-running work | Define unit, scope, and counter lifecycle |
| "Out of workers goes to queue." | Queues can grow unboundedly | Cap count, bytes, wait time, and full behavior |
| "Return permit on timeout." | Real work may not have stopped | Reclaim only when corresponding resources free |
| "Low lane full borrows high lane." | Can destroy protected capacity | Prohibit or specify bounded, guaranteed sharing |
| "Tenant quota means fairness." | Does not prevent starvation or aggregate overshoot | Add aggregate limits and scheduling policies if needed |
| "Autoscaling solves overload." | Can multiply dependency consumption | Control cluster-wide budgets and dependency tolerance |
| "Turn off audit under overload." | Availability weakens accountability | Specify auditing and safe rejection per operation |
| "Measuring successful p95 suffices." | Can hide high request failure rates | Measure sent, succeeded, failed, timed-out, and rejected together |

## 13. Practice exercise

A platform has three functions: profile lookup, batch data import, and report export. All three share workers and DB. When one tenant imports large data, another tenant's lookup times out. The system plans to scale from two up to six instances.

Perform the following:

1. Write three risk scenarios, including abuse by legitimate users and dependency faults.
2. Choose bulkhead boundaries by function and tenant; identify remaining shared resources.
3. Build worker, queue, DB connection, and deadline budgets on one instance.
4. Calculate total limits at six instances; point out risks of keeping local caps unchanged.
5. Write at least five requirements with ID, scope, threshold, full behavior, owner, and evidence.
6. Design tests for timeout while work continues, canceled requests, and post-saturation recovery.
7. Clarify how to preserve authentication, authorization, tenant boundaries, and auditing when one compartment becomes unresponsive.

A good solution proves which functions stay protected under which conditions, rather than merely drawing more pools. If guarantees depend on DB or task-cancellation mechanics, state how to verify those assumptions.

## 14. Requirement acceptance checklist

- Are compartments defined around risks and security objectives?
- Are all critical resources, including queues and DB, included in budgets?
- Do limits state clear units and instance/tenant/cluster scopes?
- Are retries, fan-out, and work running post-timeout counted?
- Is compartment classification decided server-side from trusted context?
- When full, are bounded behaviors and explicit response contracts defined?
- Is reserved capacity protected from fallbacks or resource borrowing?
- Is permit release exactly-once and bound to actual resources?
- Does degraded mode preserve authorization, tenant boundaries, and auditing?
- Can protected capabilities, error denominators, and shared resources be measured?
- Do tests prove cascading-failure prevention and recovery within defined scope?
- Do config changes and autoscaling re-verify cluster-wide budgets?

Bulkheads become verifiable security requirements when boundaries, budgets, overload behaviors, and protected outcomes are clearly specified and proven through real resource observation during fault scenarios.
