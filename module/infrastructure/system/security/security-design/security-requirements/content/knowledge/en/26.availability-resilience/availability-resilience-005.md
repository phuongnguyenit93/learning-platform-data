# Concurrency limit

## 1. Why is concurrency limiting a security requirement?

A **concurrency limit** caps the number of work units allowed to simultaneously occupy a resource or execute within a defined scope. The goal is to prevent one group of tasks from exhausting shared resources and causing degradation or denial of service for remaining groups.

For example, a service may allow at most 24 heavy search queries running cluster-wide, of which each tenant may occupy at most 6 slots. When slots are exhausted, new work must be rejected or placed into a bounded queue according to a defined contract.

In the **Availability and resilience** chapter of the security requirements module, concurrency limits must be treated as an availability protection measure. Specifiers must translate resource-exhaustion risks into concrete requirements for limit scope, grant and release timing, overload behavior, user isolation, and test evidence.

Concurrency limits can reduce the impact of abuse and legitimate traffic spikes. However, they do not automatically protect every layer. If the system checks the limit only after reading a massive payload into memory or opening a connection to a downstream dependency, resources may already be occupied before the safeguard takes effect.

### Learning objectives

After this lesson, learners can:

1. Distinguish concurrency limits from rate limits, queues, and connection pools.
2. Correctly identify work units, protected resources, and application scopes.
3. Write requirements for permit lifecycles, task cancellation, and error handling.
4. Specify multi-layer limits, fairness, and behavior in distributed systems.
5. Build measurable test criteria, including race conditions and connectivity-loss scenarios.

## 2. Starting from assets and threat scenarios

Do not start with "each user may run 10 requests." First determine which resources can be exhausted, which work consumes them, and which actors can generate load.

| Resource to protect | Risk scenario | Potentially needed limit scopes |
|---|---|---|
| CPU and processing workers | Many compute-heavy requests running concurrently | By task type, instance, and cluster-wide |
| Memory | Many large reports assembling data in RAM simultaneously | By export task, tenant, and memory budget |
| Database connections | Slow queries exhausting the pool | By workload, service, and DB capacity |
| Dependent services | System makes too many concurrent calls to another service | By dependency and operation type |
| Temporary storage | Many upload or file-creation tasks running together | By user, tenant, and occupied capacity |
| Critical processing paths | Low-priority workloads exhausting login or recovery capacity | By work class, with dedicated reserved capacity |

Scenarios to consider include unauthenticated callers, compromised valid accounts, heavy-load tenants, buggy clients looping requests, and self-generating background tasks. Limits applied only to UI users can be bypassed if internal APIs or retry paths skip the same admission mechanism.

Good requirements must link:

```text
Resource → Exhaustion scenario → Limit policy
         → Enforcement point → Overload behavior → Testing
```

## 3. Precisely defining what is being counted

### 3.1. Unit of work

"Active request" can mean several things:

- A request that entered the gateway and is waiting for the backend.
- A request accepted into a queue that has not started running.
- A task currently executing and holding workers or connections.
- A task that returned an accepted response but continues running in the background.
- An open streaming response continuing to hold resources.

Choose the definition matching the resource to protect. A data export task accepted by the API that runs in the background for 10 minutes cannot be treated as finished merely because the job-creation response was sent.

Similarly, limiting concurrent login sessions is a different policy. One session can generate many requests, whereas a background task may keep running after a session expires. Never use session counts as a substitute for running-work counts when the goal is protecting processing capacity.

### 3.2. Permits and invariants

A **permit** is the right to occupy one unit of capacity under policy. With a fixed cap and uniform-weight work, the core invariant is:

```text
0 ≤ active_work(scope, workload, t) ≤ limit(scope, workload)
```

Here `active_work` must accurately count work still occupying resources at time `t`, not merely records whose TTL has not expired in the coordinator store.

If tasks carry different weights, a budget can be used:

```text
sum(weight(job) over all jobs holding resources) ≤ resource_budget
```

Weights must be computed or verified server-side. Never trust client-declared "low cost" values to allow exceeding the budget.

Both forms can coexist. For instance, at most 4 export tasks and total reserved memory not exceeding the budget allocated to the data-export workload.

### 3.3. Scope contract

A limit must fully answer:

| Attribute | Example to clarify |
|---|---|
| Unit | Running queries, processing jobs, or open streams |
| Resource | Search workers, DB connections, or report-building memory |
| Principal | Tenant, account, service identity, or unauthenticated class |
| Deployment scope | Single process, single instance, single region, or cluster-wide |
| Start point | When occupying the protected resource begins |
| End point | When the resource has actually been released |
| Covered paths | Public APIs, internal APIs, retries, and background tasks |
| Exceptions | Special tasks, approvers, and exception expiration |

A statement like "limit = 24" is unverifiable without these attributes.

## 4. Distinguishing related mechanisms

| Mechanism | Controlled quantity | Mechanism limitations |
|---|---|---|
| Rate limit | Starts or submitted requests within a time interval | Long-running requests can accumulate into high concurrency |
| Concurrency limit | Simultaneous work occupying capacity within scope | Does not automatically cap total calls per day |
| Bounded queue | Count or volume of work held waiting to run | Does not determine how many tasks execute |
| Connection pool | Connections of one resource type | Does not cover all work, memory, or CPU at other layers |
| Timeout or deadline | Time permitted for waiting or execution | Frees resources only if stopping execution is genuinely enforced |
| Bulkhead | Dividing capacity into isolated compartments | Needs allocation policies so one compartment does not starve or monopolize shared resources |

Suppose clients initiate 2 tasks per second and each takes roughly 30 seconds. In simple steady state, running tasks may average around 60. This estimate shows how low arrival rates can still build high concurrency; it is not proof of a safe threshold when processing times or load fluctuate.

TCP connection limits also do not equal request limits. One connection can carry many concurrent requests or streams depending on protocol, while one request can fan out into many internal calls. Place limits where the work to control is properly understood.

## 5. Selecting limits from resource budgets

### 5.1. Defining assumptions and headroom

Thresholds must stem from measurements or a capacity model with explicit assumptions. Consider processing time, peak memory, connections, temporary storage, dependency limits, and capacity reserved for critical functions.

Suppose a cluster reserves 1,024 MiB of memory for two controlled workloads:

| Workload | Reserved memory per task | Cluster-wide cap |
|---|---|---|
| Heavy search | 16 MiB | 24 |
| Report export | 128 MiB | 4 |

Maximum reserved budget is:

```text
24 × 16 + 4 × 128 = 896 MiB
Remaining budget headroom: 1,024 - 896 = 128 MiB
```

This example proves only the allocation arithmetic in a hypothetical model. It does not prove the whole system has enough memory: runtimes, network buffers, caches, and other workloads need separate budgets. If 16 MiB or 128 MiB are merely averages rather than enforceable caps, the calculation provides no hard guarantee on peak usage.

A workload can also exhaust CPU or DB before hitting memory limits. Final thresholds must satisfy all relevant resource constraints rather than picking from one convenient chart.

### 5.2. Applying multiple layers

A request may need to satisfy simultaneously:

```text
Cluster-wide limit
AND workload limit
AND tenant limit
AND principal limit, if applicable
AND resource budget at the chosen instance
```

For example:

- Heavy search: up to 24 tasks cluster-wide and 6 tasks per tenant.
- Report export: up to 4 tasks cluster-wide and 1 task per tenant.
- Critical recovery workloads have dedicated capacity; normal export tasks must not consume it by default.

Tenant limits are consumption caps, not automatic guarantees of immediate service. When multiple tenants wait concurrently, scheduling rules and service guarantees are also needed.

If a task needs multiple permits, acquisition must avoid holding a permit at one layer while waiting indefinitely at another. Simultaneous acquisition or deterministic ordering with rollback-on-failure can be used. The chosen implementation must show evidence against permit leaks and deadlocks under stated scenarios.

## 6. Permit lifecycle: accepting work is not running work

A general state model:

```text
RECEIVED → input and permission checks → WAITING or REJECTED
WAITING  → sufficient capacity granted → RUNNING
RUNNING  → finished or genuinely stopped → FINISHED
```

For immediately executed work, the `WAITING` state may not exist. Queues, if present, require separate budgets. Do not count all waiting work as actively executing, yet do not let queues consume unbounded memory or storage.

### 6.1. Atomic permit acquisition

Separating "read counter, see room, increment counter" can allow concurrent requests to overshoot the cap. Requirements must ensure checking and capacity allocation are atomic across the scope promised by policy.

The pseudocode below illustrates responsibilities, not complete implementation code:

```text
handle(request):
    identity = authenticate_and_authorize(request)
    cost = validate_and_estimate_cost(request)
    ticket = admission.try_acquire(identity, workload, cost)

    if ticket was not granted:
        return overload_response(reason)

    try:
        execute_with_deadline(request)
        wait_until_protected_work_has_stopped()
    finally:
        release_after_confirmed_resource_cleanup(ticket)
```

`finally` is merely a control-flow construct. If `execute_with_deadline` spawned background tasks or remote calls that keep running after the function returns, releasing the permit there breaks the invariant. Implementations must tie permit ownership to the actual lifecycle of the protected work.

### 6.2. Releasing exactly once

Each permit needs clear identity and ownership so another request cannot mistakenly release it. Duplicate releases must not artificially inflate counter capacity. Releasing an already-finished ticket must not accidentally release a newer ticket reusing the same slot.

Termination paths requiring specification include success, business error, exception, dependency error, deadline expiration, client cancellation, and worker termination. On process death, reclamation must match the ability to confirm old work stopped—not merely loss of communication.

### 6.3. Timeouts and request cancellation

Three events must be separated:

1. The client stops waiting for a response.
2. The system sent a task-cancellation signal.
3. The task stopped occupying protected resources.

Only the third event provides grounds to release a permit when the goal is limiting work occupying that resource. A DB query or remote job may keep running even after the gateway request times out.

If the system cannot stop work immediately, retain capacity accounting until the work ends or is isolated via verified mechanisms. Simultaneously, establish time limits and handling for unfinishable work to avoid holding capacity forever.

### 6.4. Retries and idempotency

Every retry that creates actual work must pass through admission. Avoid placing a concurrency limit outside a block that spawns multiple parallel retries without accounting for them.

For job-creation APIs, idempotency keys can let retried requests reference the same job. However, this mechanism must specify tenant scope, expiration, payload conflicts, and atomicity at job creation. Merely adding a header does not ensure the backend avoids running two jobs.

## 7. Queuing, backpressure, and overload responses

### 7.1. Deciding to queue or reject

When permits are exhausted, two common choices exist:

- **Reject immediately:** fits non-deferrable work or short deadlines. Clients receive overload outcomes per contract.
- **Bounded wait:** fits deferrable work with queuing budget. Must cap queue depth, storage size, and wait duration.

Do not turn concurrency limits into unbounded queues. When arrival rates exceed completion rates over sustained periods, queues keep growing and become new exhaustion points.

An illustrative contract for report export may stipulate:

```text
Cluster-wide: max 4 executing tasks.
Per tenant: max 1 executing task, max 2 waiting tasks.
Cluster-wide: max 40 waiting tasks.
Maximum wait time: 60 seconds from queue acceptance.
Wait-expired tasks: must not begin executing.
```

These numbers are examples from a hypothetical project. Besides counts, bound stored metadata or payload sizes. Forty queued items can still be huge if each holds an entire uploaded file.

When a queued task expires or is canceled, remove it from the waiting budget. When cancellation races with permit grant, produce a consistent outcome: if work never started, refund the permit; if work started, transition to running-task cancellation and refund only after resource release.

### 7.2. Client responses

Specifications must distinguish rejection reasons: tenant limit exceeded, system-wide capacity exhausted, wait timeout, or coordinator unavailable. Responses should use stable error codes so clients know whether to retry or back off.

With HTTP APIs, a contract might use `429` for principals exceeding consumption policy, and `503` for temporary service capacity shortage or inability to authorize safely. Mappings must align with the project's API contract; a single status code does not express full retry policies.

If returning wait guidance, that duration must be policy-meaningful and never treated as a guarantee a permit will be available when time expires. Clients must avoid hammering or synchronized bursts; retry policies need attempt budgets and suitable backoff.

Messages must not disclose other tenant identities, sensitive internals, or full capacity configurations. Users need to know their request was limited and how to proceed; operators can inspect details under separate privileges.

### 7.3. Backpressure must reach the right layer

When a dependent service is saturated, queuing more tasks at upper layers can merely lengthen response times. Specify dedicated limits on calls to dependencies and how capacity shortages propagate back up to intake layers.

The rejection path itself must also be lightweight and bounded. If rejecting a request runs multiple queries or unbounded logging, load generators can exhaust resources right on the rejection path.

## 8. Tenant isolation and fairness

### 8.1. Choosing trusted identities

Per-tenant or per-account limits must rely on verified identities. Never use an arbitrary client-supplied header as a quota key. With internal APIs, service identity and permission to act on behalf of a tenant must also be verified.

IP addresses can help for certain pre-authentication limits, but are not a suitable sole key for all cases: many users can share one address, while one actor can send from many addresses. Coordinate edge, pre-auth, and post-auth principal limits per threat model.

Authentication cost can also be abused. If password or token verification is heavy enough to exhaust workers, apply protective limits before or right at that step; do not wait until authentication completes to protect all resources.

### 8.2. Consumption caps do not guarantee fairness

Suppose each tenant may use up to 6 slots out of 24 total. Four tenants can fill all capacity, forcing a fifth tenant to wait. This satisfies tenant caps yet makes no service-latency commitment for every tenant.

If starvation prevention is needed, requirements must specify scheduling methods—such as round-robin across tenant queues or reserving capacity for critical classes. Document measurement conditions: active tenant counts, load levels, deadlines, and assumptions that work eventually finishes.

A shared FIFO queue can cause head-of-line blocking if the first task requires more resources than currently available. Allowing smaller tasks to jump ahead can boost throughput but creates starvation risk for large tasks. This trade-off must be decided in scheduling requirements rather than left to random library behavior.

### 8.3. Priority lanes must not become limit-bypass paths

Emergency operational or recovery workloads may have dedicated capacity. Specify who may use it, which operations are permitted, resource caps, and audit trails. Setting `priority=high` from the client must never automatically grant access to priority lanes.

Tenant exceptions also require approver, scope, expiration, and revocation paths. Raising a cap for one tenant must not push the total budget past allocated capacity.

## 9. Distributed systems: enforce where you guarantee

### 9.1. Local vs. global limits

An in-process semaphore controls only work passing through that process. If each instance allows 8 tasks and 3 instances run, total can reach 24. Scaling to 5 instances can reach 40 without adjustment policies.

Common approaches carry different trade-offs:

| Approach | Guarantee scope | What must be specified |
|---|---|---|
| Local limit | Single process or instance | Max instance count, covered call paths, and total capacity that can arise |
| Budget slicing | Sum of granted slices does not exceed shared budget | Safe allocation, reclamation, and slice transfer |
| Shared permit coordination | Scope managed by coordinator | Atomicity, ownership, availability, and network-partition handling |
| Control at target resource | Work actually accepted for execution by resource | Whether target resource can enforce caps and evict old work |

If using fixed budget slices, account for old and new instances coexisting during rolling deployments, including granted slices not yet safely reclaimed. Do not rely solely on target replica counts in configuration.

### 9.2. Coordinator loss

When fresh grants cannot be verified, an explicit policy is needed. For instance, data export stops admitting new runs, keeps validly granted work running, and returns temporary errors for new requests. Stopping new grants does not mean automatically killing all running work.

If local fallback mode is allowed, prove that old slices plus fallback budgets cannot exceed safe budgets. Each instance resetting a full local counter when the shared store disconnects can multiply running work.

A limit permitted an error margin during outages must publish its margin scope and conditions. Do not describe that mechanism as an absolute cluster-wide limit unless guaranteed across committed failure scenarios.

### 9.3. Lease expiration does not prove work stopped

Under lease mechanisms, workers may periodically renew grants. If a lease expires due to network loss while the old worker still runs, reissuing the permit to a new worker can let both consume resources simultaneously.

To commit to hard ceilings, mechanisms are needed to confirm old work stopped consuming resources before capacity reuse, or the target resource must reliably enforce permission revocation. Some systems use fencing tokens so target resources reject stale owners. This only helps for operations where the target resource actually checks and enforces tokens; a new token does not automatically halt running CPU, queries, or old jobs.

If unable to confirm old work stopped, the system may need to hold that budget slice in an unreclaimed state and shrink new intake. Specifications must state reconciliation, alerting, and manual or automated remediation. This is a direct trade-off between continuing service and preserving resource guarantees under failure.

### 9.4. State reconciliation

Distinguish issued permits, work workers report as running, and work target resources confirm. All three sources can diverge after faults. Reconciliation needs rules for orphaned tickets, workers returning after disconnects, and late release responses.

Never "reset the counter to 0" solely because heartbeats are missing if old work could still be running. Doing so makes dashboards look normal while breaking actual limits.

## 10. Configuration, observability, and auditing

### 10.1. Configuration governance

Each policy should have an identifier, version, owner, scope, thresholds, effective time, and change rationale. Policy edits require authorization and audit logging.

Threshold reductions require dedicated semantics. For instance, with 20 running tasks and the cap lowered from 24 to 12, the system may let running tasks finish while halting new grants until active counts drop below 12. During transition, total active work can exceed the new cap; requirements must state the draining state and convergence deadline rather than claiming the new cap takes immediate invariant effect.

If policy demands terminating excess work immediately, specify selection rules, data preservation, and business rollback. Never blindly kill data-writing tasks just to tidy counters.

### 10.2. Operational metrics

Useful metrics include:

- Work actively occupying resources vs. cap, by workload and scope.
- Waiting task counts and sizes; wait times and expirations.
- Rejected requests by reason, including quota exceedance, general overload, and coordination errors.
- Permit hold times; tasks past deadline yet still running.
- Discrepancies between permits and real work; unreclaimed tickets.
- Permit acquisition latency, renewal errors, and active policy version.

Definitions must distinguish cumulative counts, point-in-time gauges, and time windows. Do not use total rejected requests to conclude all are attacks; correlate identities, workloads, and capacity states.

Metric labels must be bounded to avoid infinite time series. Never put tokens, payloads, or arbitrary request identifiers into labels. When detailed per-tenant investigation is needed, use access-controlled channels with appropriate retention.

### 10.3. Auditing and alerting

Audits should cover threshold changes, exception grants, exception revocations, and manual permit-reclamation interventions. Records need actor, scope, before/after values, rationale, version, and outcome.

Alerts should not rely solely on hitting caps. A system can routinely run near its cap by design. Link signals to impact: wait times exceeding targets, critical classes starved, permit leaks, or prolonged coordination errors.

## 11. Illustrative security requirement set

The requirements below use the hypothetical report-export workload. They illustrate concrete specificity, not default thresholds for all services.

| ID | Requirement | Risk link and enforcement point |
|---|---|---|
| CL-01 | Under steady policy mode, at most 4 export jobs occupy execution resources cluster-wide and at most 1 job per tenant | Resource exhaustion; admission on all job-run paths |
| CL-02 | Tenant must come from verified identity; client parameters cannot alter quota scope unauthorized | Quota bypass via tenant spoofing; identity and admission layers |
| CL-03 | Acquiring all needed permits must prevent cap-breaching races; partial acquisition failures must not leak capacity or wait indefinitely | Cap breach and deadlock; permit acquisition mechanism |
| CL-04 | Queue holds at most 40 jobs cluster-wide, 2 jobs per tenant; jobs waiting over 60 seconds must not start running | Waiting-resource exhaustion; queue and scheduler |
| CL-05 | Permits are returned only when work stops occupying protected resources; duplicate or late releases must not inflate capacity | Orphan tasks and miscounting; workers, tickets, and cleanup |
| CL-06 | Retries, internal calls, and background jobs obey corresponding policies; each attempt creating new work must be accounted | Limit bypass via side paths; call sites and workers |
| CL-07 | When permits cannot be granted safely, do not launch new jobs beyond remaining guaranteed budget | Overload via coordination fault; admission and fallback mode |
| CL-08 | Do not reuse capacity solely on lease expiration if old work can still run; require stop proof or resource-side enforcement | Cap breach under network partition; coordinator and target resource |
| CL-09 | Cap changes and exceptions require authorization, versioning, audit, and transition policy when lowering caps | Control bypass via configuration; policy administration |
| CL-10 | Overload responses must carry stable error codes, published retry behavior, and disclose no other tenant's data | Synchronized retry storms and info leaks; API and clients |
| CL-11 | System must expose metrics for active, waiting, rejected, permit hold times, and unreconciled tickets; detailed data is access-controlled | Undetected exhaustion or permit leaks; telemetry and dashboards |

For fairness requirements, add a dedicated objective tied to the scheduler. For instance, in a test with explicitly bounded tenant counts and processing durations, a tenant with continuous valid work is not skipped indefinitely. If a concrete time bound is needed, derive it from assumed capacity and load, then measure under matching conditions.

## 12. Acceptance criteria and fault testing

### 12.1. Testing caps with actively held work

To measure concurrency, use test jobs with synchronization barriers holding them in resource-occupying states. Do not merely send many requests and check success counts, since short jobs can run sequentially without breaching caps.

```gherkin
Given steady policy allowing 4 jobs cluster-wide and 1 job per tenant
And 4 distinct tenants each have 1 job holding resources
And test jobs are held at a synchronization barrier prior to cleanup
When a fifth tenant submits a valid job
Then the new job does not begin execution
And queuing or rejection follows queue policy
And jobs actually occupying resources never exceed 4

When one job finishes and completes cleanup
Then the scheduler may allocate the newly freed capacity
And all tenant and cluster-wide limits remain satisfied
```

Observe job state at workers or protected resources, not solely trusting the limiter's own counters. For hard commitments, sparse sampling can miss brief cap breaches; use start/end traces or suitable instrumentation to reconstruct true concurrency.

### 12.2. Testing concurrent permit acquisition

When only one slot remains, have multiple threads simultaneously attempt permit acquisition across a synchronization barrier. At most one task may receive that slot. Execute across multiple instances when requirements are cluster-wide.

Repeat with multi-layer acquisition, failures after partial acquisition, and concurrent releases. Evidence must show no cap overshoot, no permit leaks, and no mis-released tickets.

### 12.3. Client timeout while work continues

```gherkin
Given a job holding a permit is executing a slow dependency call
When the client disconnects or times out
And the dependency call has not stopped
Then the permit remains accounted for the running work
And new requests cannot use that capacity contrary to policy

When the work is confirmed stopped and cleanup completes
Then the permit is released exactly once
```

Add variants where cancel signals arrive simultaneously with normal completion and where release responses are redelivered. Verify both counter accuracy and actual resources.

### 12.4. Queuing and tenant isolation

Verify a tenant already having 1 running job and 2 waiting jobs. The next job must not push the tenant past its waiting budget. Simultaneously, another tenant with remaining quota can still be admitted if shared budget allows.

Create a job waiting past 60 seconds and then free an execution slot. The expired job must not start afterward. Test races between expiration, cancellation, and permit grant to ensure only one final state takes effect.

Test tenant-header spoofing, generating multiple idempotency keys, and calling worker APIs directly within authorized test scope. Results must reflect specified identity boundaries and admission paths.

### 12.5. Coordinator loss, partitions, and returning workers

Fault tests should include:

1. A running worker loses connectivity to the coordinator while still reaching target resources.
2. A lease expires while old work has not stopped.
3. A new instance joins before old budgets are reclaimed.
4. The coordinator recovers and receives delayed release responses.
5. A worker restarts while remote jobs it created earlier still run.

Expected outcomes must align with chosen guarantees: uphold hard caps and restrict new grants, or clearly report degraded status within approved error margins. Never treat coordinator recovery as proof that all old jobs vanished.

### 12.6. Configuration changes and load testing

Lower caps while many jobs run and verify transition policies. Test unauthorized threshold edits, exception expirations, and invalid configurations.

Load tests must mix work types, durations, tenants, and arrival rates. Measure resource consumption, wait latency, rejection rates, and serving levels for critical workloads. "No cap overshoot" is necessary but insufficient if valid tasks starve or systems exhaust resources ahead of admission.

## 13. Common specification mistakes

| Error-prone phrasing | Consequence | How to clarify |
|---|---|---|
| "Maximum 10 requests" | Unclear if waiting, running, or per second | State unit, lifecycle, resource, and scope |
| Per-instance limit called cluster-wide | Autoscaling or rolling deployments inflate totals | Coordinate shared budgets or truthfully state local scope |
| Return permit on response sent | Background jobs or remote calls keep running | Bind permits to actual resource-holding duration |
| Lease expiry treated as job dead | Old and new jobs run simultaneously | Verify stop or use appropriate resource-side enforcement |
| Add unbounded queue | Shifts outage to memory, disk, and latency | Cap item count, volume, and queued work age |
| Use client-declared tenant | Easy key swapping to bypass quota | Derive scope from verified identity and permissions |
| Admins bypass all limits | One privileged operation exhausts shared resources | Separate business privileges from resource budgets and controlled exceptions |
| Timeout assumed canceled | Counter underreports actual work | Specify cancel signals, stop confirmation, and cleanup |
| Inspect only limiter counters | Misses unaccounted call paths | Reconcile against actual jobs and resources |
| Lower cap and demand instant compliance | Conflicts with letting old jobs run | Define convergence phase or safe termination rules |

## 14. Embedding requirements into the development lifecycle

During analysis, tie denial-of-service risks to specific resources and workloads. Document availability goals, protected work classes, and acceptable impacts when rejecting new requests.

During design, determine where admission sits, which identities are used, how budgets are allocated, and which execution paths must pass through controls. Finalize permit lifecycles and failure models, especially for background jobs and dependencies.

During implementation and acceptance, link requirement IDs to enforcement points, configurations, and tests. Use independent observation data to prove real work never exceeds committed limits under normal operation or in-scope fault scenarios.

During operations, monitor permit leaks, job ages, queues, and user impact. When changing replica counts, workload mixes, timeouts, retry strategies, or dependency limits, re-evaluate budgets and acceptance criteria. Such changes can invalidate old commitments even when concurrency numbers stay unchanged.

## 15. Self-check exercise

A data export service runs 3 instances. Each instance caps at 4 jobs. Product docs state "system-wide max 4 concurrent jobs." Every job-creation request responds immediately; permits return upon sending the response. Real jobs keep running in workers for up to 5 minutes. When the coordinator disconnects, each instance switches to a fresh local semaphore with 4 permits.

Perform the following tasks:

1. Identify contradictions between the requirements and implementation.
2. Redefine the work unit, start point, and end point for holding permits.
3. Write requirements for cluster-wide, tenant, queue, and retry limits.
4. Choose coordinator-loss behavior and explain what budget portion remains safe to use.
5. Write tests for response-returned-but-job-running, lease expiration, and returning workers.
6. Specify the evidence needed before concluding a permit was safely reclaimed.

A complete solution must point out that per-instance semaphores, response-send timestamps, and leases do not by themselves prove how many jobs occupy resources system-wide. Security requirements must define the exact invariant to uphold, conditions guaranteeing that invariant, and verification via real work state.
