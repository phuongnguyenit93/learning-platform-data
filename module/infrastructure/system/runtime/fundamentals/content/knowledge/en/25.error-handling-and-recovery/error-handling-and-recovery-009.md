# Local Recovery, Degraded Mode, and Restarts

When part of a program encounters an error, the runtime and application must decide how to proceed without letting the incident spread. Some errors only need retrying an operation; some require switching to a fallback data source or temporarily disabling a feature; some leave a component's state untrustworthy and require restarting that component. Choosing too heavy a recovery disrupts healthy parts. Choosing too light a recovery lets errors repeat, leak resources, or infect other components.

Three core strategies in this lesson:

- **Local recovery:** handling errors directly at the affected operation or component, such as bounded retries, rollbacks, resetting a connection, or re-reading state.
- **Degraded mode:** continuing to serve the safe subset of functionality when a dependency or feature becomes unavailable.
- **Restart:** recreating a component, worker, or process when current state cannot be safely recovered via local operations.

This lesson belongs to the **Error Handling and Recovery** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to any single programming language. These strategies apply to services, workers, processes, event loops, devices, background jobs, and multi-component systems; exact mechanisms depend on the deployment platform.

## 1. Recovery Is Part of the Runtime Lifecycle

An error need not terminate the entire program. Runtimes can keep healthy components running while recovering faulty ones.

For example, an ordering service may comprise:

- Request-receiving API.
- Validation module.
- Inventory service.
- Payment service.
- Notification worker.
- Data store and queues.

If the notification service temporarily goes down, the system can enqueue notifications and keep processing orders. If a worker's database connection breaks, the worker can close the bad connection and open a new one. If a worker enters an inconsistent internal state, a supervisor can replace it with a fresh instance.

The goal of recovery is restoring safe serviceability while bounding time, resources, and functional loss.

## 2. Determine Error Scope Before Recovering

Before acting, identify where the error lives and how far its impact reaches.

| Scope | Example | Recovery Level to Consider |
| --- | --- | --- |
| Single operation | One read times out | Bounded retry, fallback, or return error |
| Single resource | One broken socket/connection | Close and recreate connection |
| Single worker/task | Hung worker or corrupted worker state | Cancel task, replace worker, or requeue job |
| Single component | Cache or module unavailable | Reset/reinitialize component, degrade mode |
| Single process | Heap corruption or unbreakable deadlock | Restart process |
| Single host/machine | Kernel, device, or host outage | Fail over or start on another host |
| Entire system | Critical dependency or control plane failure | Maintenance mode, failover, or runbook recovery |

Never restart an entire process over one malformed request. Conversely, never just retry an operation when evidence indicates process-internal state is corrupted.

### 2.1. Distinguishing Transient vs. Persistent Errors

- **Transient failure:** may resolve on its own after time passes, e.g., brief network reset or momentary dependency spike.
- **Persistent failure:** persists until something changes, e.g., bad configuration, revoked permissions, or corrupted data files.
- **Permanent failure:** operation cannot succeed with current input/state, e.g., validation violation.
- **Unknown outcome:** caller cannot tell whether the remote operation created side effects, e.g., timeout after sending an RPC.

Retries help mainly with transient errors on safely repeatable operations. Retrying permanent errors wastes cost. Unknown outcomes need reconciliation or idempotency before trying again.

## 3. Local Recovery: Handling Near the Error Source

Local recovery keeps the blast radius small. Common tactics:

- Retrying an operation within bounded attempts and deadlines.
- Closing and reopening a socket or connection pool entry.
- Resetting a connection's parser or state machine.
- Rolling back uncommitted transactions.
- Re-reading data from a trusted source.
- Dropping a bad message into a dead-letter queue.
- Failing over to a valid replica or cache.
- Releasing held resources post-error.

Local recovery fits when the component preserves invariants and can accurately establish pre/post-error state.

### 3.1. Bounded Retries

A retry loop requires:

- Retryable/non-retryable error classification.
- Overall operation deadline.
- Maximum attempts or retry budget.
- Backoff between attempts.
- Jitter to avoid synchronized caller retries.
- Cancellation and shutdown checks.

Pseudocode:

```text
attempt = 0
deadline = monotonic_now() + total_timeout

while true:
    result = perform_operation()
    if result.success:
        return result

    if not is_retryable(result.error):
        return result

    if attempt >= max_attempts:
        return RETRY_EXHAUSTED

    delay = backoff_with_jitter(attempt)
    if monotonic_now() + delay >= deadline:
        return TIMEOUT

    wait_or_cancel(delay)
    attempt += 1
```

This is a conceptual model. Exact timeout, cancellation, and retry behavior must follow the operation's contract.

### 3.2. Backoff and Jitter

Immediate retries can add heavier load onto an already failing dependency. Exponential backoff gradually stretches intervals between tries; jitter adds randomness so clients do not retry in lockstep.

Backoff needs a maximum cap and deadline. Never let a request hold resources indefinitely merely because retry attempts remain.

### 3.3. Do Not Blindly Retry Operations With Side Effects

If a caller times out after submitting a payment request, the remote server may have charged the account while the response was lost. Sending a new charge command risks double billing.

Before retrying:

- Attach stable idempotency keys or operation IDs.
- Query transaction status if possible.
- Enforce transactions or deduplication on the receiver.
- Reconcile unknown outcomes.

## 4. Rollback and Compensation

When an operation spans multiple steps, mid-way errors leave partial state.

**Rollback** reverts state prior to changes within a supporting transaction or mechanism. **Compensation** executes a counter-action when direct rollback is impossible.

Booking example:

1. Reserve inventory/seat.
2. Confirm payment.
3. Send confirmation to customer.

If payment fails after reserving, the system can release the reservation. If payment succeeds yet a later step fails, refunds or manual intervention workflows may be needed.

### 4.1. Compensation Is Not Atomic Rollback

A compensating action is itself a new operation that can fail. For example, a refund call might time out or be rejected. Therefore:

- Persist every step and status.
- Track operation IDs/correlation IDs.
- Retry compensation per policy.
- Reconcile unknown outcomes.
- Route unrecoverable cases to manual-review queues.

Never mark a workflow complete simply because compensation was requested; wait for confirmed outcome or keep explicit pending status.

## 5. Degraded Mode

**Degraded mode** is a state where the system continues offering partial functionality when a dependency or component is unavailable.

Examples:

- Return a default avatar when profile images fail to load.
- Read from the database with rate limits when cache fails.
- Serve basic search results when the recommendation service is down.
- Queue notification emails for delayed sending when email delivery fails.
- Temporarily hide secondary analytics dashboards when metrics stores fail.

Degraded mode preserves core experiences, yet you must clearly identify what stays accurate and what is degraded.

### 5.1. Degraded Mode Needs an Explicit Contract

For each degradable feature, define:

- Which capabilities may be disabled or substituted.
- Freshness and accuracy guarantees of fallback data.
- Which actions are forbidden while the dependency is missing.
- How clients observe degraded status.
- When the system probes to restore full capability.
- When it must switch to fail-closed or reject requests.

Not every feature should fall back. For authentication, authorization, or payments, overly broad fallbacks introduce security holes or accounting errors. When safety cannot be verified, rejecting the operation may be right.

### 5.2. Fail-Open vs. Fail-Closed

- **Fail-open:** permit continuation under relaxed policy when a dependency fails.
- **Fail-closed:** deny the operation when required conditions cannot be verified.

For instance, a secondary dashboard may fail-open using stale cache. Access-control checks typically require fail-closed if identity/permissions cannot be reliably verified.

Base this decision on risk and business invariants rather than solely chasing availability.

## 6. Circuit Breakers: Stopping Calls to Failing Dependencies

When a dependency fails continuously, retries from every caller overload it further. A **circuit breaker** monitors call outcomes and temporarily stops sending new requests once failures cross a threshold.

Three common states:

| State | Behavior |
| --- | --- |
| Closed | Permits requests through and tracks failures |
| Open | Rejects quickly or uses fallback without calling dependency |
| Half-open | Lets a few probe requests through to test recovery |

Flow:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Errors exceed threshold
    Open --> HalfOpen: Open timeout elapsed
    HalfOpen --> Closed: Probe succeeded
    HalfOpen --> Open: Probe failed
```

Circuit breakers differ from retries:

- Retries re-attempt a single operation.
- Circuit breakers decide whether to dispatch new operations to the dependency at all.

They pair naturally: brief retries inside a request, while persistent dependency failures trip the breaker to protect the system.

### 6.1. Half-Open Must Bound Probes

If all callers probe simultaneously when the breaker turns half-open, they slam the recovering dependency. Allow only a small probe count and update breaker state based on results.

### 6.2. Avoid Overly Sticky or Flapping Breakers

Failure thresholds, rolling windows, and open durations must fit the dependency. Too sensitive, and brief blips trip it; too lax, and the system keeps hammering a dead service.

## 7. Bulkheads: Isolating Faults and Limiting Blast Radius

**Bulkheads** partition resources into independent pools so one bottleneck does not stall the entire system.

Examples:

- Separate pools for database queries vs. external API calls.
- Dedicated concurrency limits per dependency.
- Separate queues for high-priority vs. low-priority jobs.
- Dedicated image-processing workers isolated from API request workers.
- Per-tenant or per-workload memory/connection caps.

If all workloads share one worker pool, a slow dependency ties up all workers and starves unrelated tasks. Bulkheads enforce resource boundaries and cap propagation.

### 7.1. Bulkheads Do Not Eliminate Errors

They only contain blast radius. The failing partition still requires retries, fallbacks, restarts, or intervention. Also, slicing pools too fine wastes idle capacity and raises queueing delays.

## 8. Restarting Components

When a component's state becomes untrustworthy, restarting restores a clean initial state.

Examples:

- Restarting a stuck or leaking worker.
- Rebuilding a connection pool after severe faults.
- Restarting a crashed child process.
- Reinitializing a device or driver per platform procedures.
- Replacing a service instance with a fresh one.

Restarts fit when:

- The component can reinitialize independently.
- Required state is persisted durably or reconstructible.
- Old instance resources are safely reclaimed.
- A supervisor or lifecycle manager governs it.
- The root trigger is not a deterministic config/data bug guaranteed to recur immediately.

### 8.1. Restarts Do Not Fix All Errors

Restarting clears temporary memory leaks or stuck internal state. It will not fix:

- Misconfiguration.
- Crash-inducing input payloads.
- Unavailable databases.
- Full disks.
- Deterministic bugs.
- Incompatible schemas or protocols.

While the trigger remains, endless restarts only fuel restart loops and add load.

## 9. Restart Scope: Task, Worker, Component, or Process

Pick the smallest scope capable of recovering safely:

| Target | When to Consider | What Must Be Guaranteed |
| --- | --- | --- |
| Operation/task | Task fails independently; state unshared or cancelable | Cleanup and clear terminal status |
| Connection/session | Broken connection while process stays healthy | No operations still referencing old handle |
| Worker | Hung worker or corrupted local state | In-progress jobs cleanly recorded/requeued |
| Component | Module reinitializes independently | Interfaces and dependencies remain valid |
| Process | Runtime/process state untrustworthy | Durable state, supervisor, graceful handoff |
| Host/instance | Host loses serving capability | Failover, fencing, preventing dual writers |

Larger restart scopes disrupt more active work. Smaller scopes demand strict ownership boundaries and strong isolation.

## 10. Supervisors and Restart Policies

A **supervisor** monitors worker/process lifecycles and decides actions upon abnormal termination.

A supervisor can:

- Detect process exits or failed health checks.
- Collect exit codes and termination reasons.
- Decide to restart, stop, or swap instances.
- Apply backoff and restart caps.
- Reinitialize dependencies in order.
- Track restart counts and instance uptimes.

### 10.1. Restart Policies

A policy must define:

- Restart only on crash vs. also on clean exit.
- Whether specific exit codes suppress restarts.
- Maximum restarts within a time window.
- Minimum/maximum backoff intervals.
- When to mark the service unhealthy/permanently failed.
- When to escalate for operator intervention.

Never restart every exit unconditionally. A batch process exiting cleanly after finishing its job should stay stopped.

### 10.2. Crash-Only and Controlled Restarts

Some designs favor keeping components simple so they restart fast whenever invariants break. However, crash-only designs are safe only when:

- Necessary state lives externally or is reconstructible.
- Side effects use idempotency/transactions.
- In-flight work is tracked and recovered.
- Supervisors enforce restart caps.
- Restarts do not lose uncommitted data.

Fast restarts never substitute for state recovery engineering.

## 11. Backoff, Jitter, and Restart Storms

If many workers or processes crash together due to a failing dependency, supervisors may restart them simultaneously. They reconnect to the struggling dependency, crash again, and generate traffic spikes.

This is a **restart storm**.

Mitigations:

- Exponential backoff.
- Jitter across instances.
- Restart caps within a time window.
- Health gates before taking traffic.
- Concurrency limits during startup.
- Circuit breakers around unready dependencies.
- Halting restarts and alerting when persistent/permanent config errors appear.

Restart backoff policies may differ from operation retry policies. Process restarts are costlier and need stabilization windows to verify health.

## 12. State Recovery After Restarts

A fresh process does not inherit what the old process held in RAM. Continuing work requires durable state recovery.

Techniques:

- **Checkpoints:** periodically persist progress or state snapshots.
- **Write-ahead logs/journals:** log intents or mutations before committing.
- **Durable queues:** retain jobs until explicitly acknowledged.
- **Replay:** rebuild state from logs/events.
- **Externalized state:** store sessions, vital caches, or workflow state outside the process.
- **Idempotency/deduplication:** safely reprocess jobs without duplicating side effects.

### 12.1. Checkpoints and Replay

A batch worker can checkpoint after every chunk of records. On crash, the new worker loads the latest checkpoint and resumes there.

Checkpoints must be persisted in proper order relative to side effects. Saving a checkpoint before side effects complete skips work on restart. Saving it afterward while losing the ack causes replay to duplicate work. Use transactions, idempotency, or explicit commit protocols.

### 12.2. In-Flight Jobs

When a worker crashes, an in-flight job may be:

- Pre-side-effect: safe to requeue.
- Post-side-effect, pre-ack: requires deduplication or reconciliation.
- Unknown outcome: keep pending and verify via operation ID.
- Unsafe to retry: route to dead-letter/manual review.

Never blindly mark all in-flight jobs either failed or succeeded upon process death.

## 13. Health Checks: Deciding When to Recover

Health checks help supervisors or load balancers evaluate instance status. Distinguish:

- **Liveness:** is the process alive and able to make progress?
- **Readiness:** is the instance ready to serve traffic?
- **Startup:** has the instance finished initialization?

A process may be live yet unready while loading data or replaying journals. Restarting simply because readiness is false during startup causes pointless restart loops.

### 13.1. Health Checks Must Match Failure Domains

If a liveness probe calls an external dependency and that dependency blips, every instance fails liveness and restarts simultaneously—amplifying the outage.

Liveness should focus on internal process progress. Readiness can evaluate dependencies strictly needed to serve requests, while auxiliary dependencies use degraded mode.

### 13.2. Avoid Self-Inflicted Health Check Load

Overly frequent probes or heavy probe queries strain overloaded dependencies. Use lightweight probes, sensible short timeouts, proper intervals, and hysteresis to prevent state flapping.

## 14. Graceful Restarts and Rolling Replacements

Restarting does not have to sever active requests abruptly.

A graceful restart flow:

1. Start new instance and check startup/health.
2. Wait for new instance readiness.
3. Shift new traffic or jobs to the new instance.
4. Old instance stops accepting new work.
5. Drain running requests/jobs within a grace period.
6. Cancel or hand off remaining work per protocol.
7. Clean up and shut down old instance.

In rolling replacements, instances swap sequentially to preserve capacity. Avoid restarting too many instances concurrently or replacing nodes when dependencies lack headroom.

### 14.1. Handoff and Fencing

If two instances might simultaneously believe they own a job or file, enforce ownership/lease/fencing mechanisms. Shifting traffic alone does not guarantee the old instance stopped issuing side effects.

Monotonically increasing fencing tokens or generations let downstream stores reject stale operations from old instances when supported.

## 15. Choosing Between Retries, Degraded Mode, and Restarts

A guide for selecting recovery levels:

| Situation | Potentially Appropriate Priority Action | Rationale |
| --- | --- | --- |
| Transient error, idempotent operation | Bounded retry | Keeps scope minimal |
| Single broken connection | Recreate connection | Process stays healthy |
| Auxiliary dependency unavailable | Degraded mode/fallback | Preserves core functionality |
| Core dependency persistently failing | Circuit breaker, drop readiness, or fail-fast | Prevents overload and unbounded queues |
| Corrupted single worker state | Cancel/replace worker, recover job | Isolates failure |
| Process deadlock/heap corruption | Restart process | Internal state untrustworthy |
| Host loses serving capability | Fail over to another host | Failure domain exceeds process |
| Permanent config or data error | Stop and report error | Retries/restarts do not fix cause |
| Side effect with unknown outcome | Reconcile/idempotency | Avoids duplicate execution |

This is decision guidance, not absolute law. Weigh safety, potential data loss, recovery time, and isolation capability.

## 16. Example: Order Service Under Dependency Failure

An order service depends on a database, a payment service, and a notification service.

### 16.1. Notification Service Fails

- Persist notification events into a durable queue.
- Return order confirmation once business state commits.
- Mark notification status pending.
- Worker retries delivery with backoff.
- On prolonged failure, open circuit breaker and alert.

This is degraded mode: orders succeed while notifications ship later.

### 16.2. Payment Service Times Out

- Do not assume payment never occurred.
- Query status using payment operation ID/idempotency key.
- If outcome stays unknown, hold the order in `pending reconciliation`.
- Never blindly issue a new charge command.

This is local recovery and reconciliation, not a service-wide restart.

### 16.3. Job Worker Deadlocks

- Supervisor detects missing worker progress.
- Stops dispatching new jobs to that worker.
- Issues cancel/terminate per policy.
- Identifies in-flight jobs and side-effect states.
- Spawns a replacement worker.
- Requeues safely retryable jobs; reconciles unknown-outcome jobs.

### 16.4. Process State Corruption

If heap corruption or process-wide deadlock appears, the supervisor restarts the process. The new instance recovers from durable state and takes traffic only after passing readiness.

```mermaid
flowchart TD
    A["Error detected"] --> B{"Failure domain?"}
    B -->|Operation/connection| C["Local retry/reset/rollback"]
    B -->|Auxiliary dependency| D["Degraded mode + queue/fallback"]
    B -->|Dependency failing persistently| E["Circuit breaker / readiness"]
    B -->|Corrupted worker state| F["Replace worker + recover job"]
    B -->|Corrupted process state| G["Supervisor restarts process"]
    C --> H["Verify outcome and invariants"]
    D --> H
    E --> H
    F --> H
    G --> I["Restore state / health checks"]
    I --> H
    H --> J{"Safely recovered?"}
    J -->|Yes| K["Continue serving"]
    J -->|No| L["Escalate / fail closed / operator"]
```

## 17. Measuring and Diagnosing Recovery

Metrics to track:

| Metric | Meaning |
| --- | --- |
| Recovery attempt count | Recovery attempts by type |
| Recovery success rate | Share of recoveries succeeding |
| Time to recover (TTR) | Elapsed time from detection to resumed service |
| Retry count and exhaustion | Retries issued and operations exhausting budgets |
| Circuit breaker state/duration | Breaker state and open durations |
| Degraded request rate | Share of requests served in degraded mode |
| Restart count/restart loop | Restarts and loop indicators |
| Process uptime after restart | Lifespan of fresh instances |
| Startup/readiness duration | Time to initialize and become ready |
| In-flight job recovery count | Jobs needing recovery after worker/process crashes |
| Reconciliation backlog | Unknown-outcome operations awaiting reconciliation |
| Cleanup/rollback failure count | Secondary recovery steps that also failed |

### 17.1. Symptoms and Causes

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Retries worsen failures | Unbounded retries or missing backoff/jitter | Retry budgets, downstream load, and deadlines |
| Service restarts constantly | Persistent error, unready startup dependency, or bad probe | Exit reasons, startup logs, liveness/readiness |
| New instance crashes immediately | Crash-inducing data/config or incompatible migration | Crash loops, versions, and recovery inputs |
| Requests succeed missing secondary features | Silent/unmonitored degraded mode | Degraded request rates and fallback states |
| One dependency outage stalls whole system | Missing bulkheads/circuit breakers | Pools, queues, and dependency isolation |
| Jobs execute twice post-restart | Requeued before checking side effects | Idempotency, acks, and in-flight state |
| Restarts lose progress | Insufficient checkpoints/journals or wrong commit order | Recovery points, replay, and durability |
| Breaker flaps open/closed | Overly sensitive threshold/window or flaky dependency | Error windows, probe counts, and hysteresis |
| Shutdown/restart hangs | Infinite drain or uncancelable tasks | Grace periods, pending operations, and cleanup |

### 17.2. Investigation Workflow

1. Identify failure domain and error class (transient/persistent/permanent/unknown).
2. Capture operation, dependency, and resource state at failure time.
3. Check what local recovery ran and whether retry budgets were exceeded.
4. Determine which features can safely degrade.
5. Inspect circuit breakers, bulkheads, and queue depths.
6. If restarted, verify the old instance stopped and side effects reconciled.
7. Inspect checkpoints, journals, durable queues, and idempotency.
8. Verify health checks before admitting traffic.
9. Measure TTR, restart counts, degraded rates, and recovery backlogs.
10. Escalate when state safety cannot be proven.

## 18. Safe Design Principles

- **Pick the smallest scope sufficient to recover:** avoid restarting broader than the failure domain unnecessarily.
- **Budget retries:** classify errors, enforce deadlines, backoff, and jitter.
- **Protect side effects:** use idempotency, deduplication, or reconciliation.
- **Degrade by contract:** explicitly define fallback data, disabled features, and fail-closed triggers.
- **Isolate resources:** use bulkheads so one dependency cannot starve all workers.
- **Cut off failing dependencies:** circuit breakers and backpressure avoid amplifying incidents.
- **Supervise restarts:** cap restart loops and record termination reasons.
- **Recover state:** checkpoints/journals/queues must align commit ordering.
- **Target health checks properly:** separate liveness, readiness, and startup.
- **Drain before stopping:** let active work finish or hand off cleanly per protocol.
- **Verify ownership:** old instances must stop creating side effects after new instances take over.
- **Escalate uncertainty:** never claim recovery succeeded until invariants and data state are verified.

## 19. Common Misconceptions

**"When an error happens, restarting is the cleanest fix."** Not always. Broad restarts disrupt healthy components and fail to fix bad config, bad data, or failing dependencies.

**"More retries mean higher odds of success."** False. Unbounded retries overload dependencies and hold resources indefinitely.

**"Degraded mode is always better than rejecting requests."** False. For authentication, access control, or payments, unsafe fallbacks create severe errors.

**"Circuit breakers replace retries."** False. Retries handle individual operations; breakers govern whether to keep calling the dependency.

**"Bulkheads stop dependencies from failing."** False. They only contain blast radius and preserve resources for other groups.

**"Process restarts recover all running jobs."** Not automatically. Durable state, checkpoints, replay, idempotency, and in-flight handling are needed.

**"Once a new process is healthy, it can take traffic immediately."** Not necessarily. Startup warm-up, state restoration, or dependencies may still be unready.

**"Timeouts prove side effects never occurred."** False. Reconcile unknown outcomes before retrying.

**"Supervisors should restart endlessly until it runs."** Unsafe. Use backoff, restart budgets, and halt to alert on persistent/permanent errors.

## 20. Self-Check

**Question 1.** When a network read fails transiently while the operation remains valid, which recovery level should be considered first?

**Answer:** Local recovery via bounded retries, deadlines, and backoff; no need to restart the whole process if state stays trustworthy.

**Question 2.** When recommendations go down while basic search works, which strategy fits?

**Answer:** Degraded mode: disable or fall back the recommendation feature, continue serving core search, and monitor degraded request rates.

**Question 3.** How do circuit breakers differ from retries?

**Answer:** Retries re-attempt a single operation; circuit breakers temporarily halt new requests to a persistently failing dependency and probe selectively in half-open state.

**Question 4.** Why are bulkheads necessary?

**Answer:** To partition resources across workload groups, preventing a slow dependency from exhausting workers/queues needed by unrelated features.

**Question 5.** When is a process restart justified?

**Answer:** When process state is no longer trustworthy or cannot recover locally, provided supervisors, cleanup/fencing, and job/state recovery exist.

**Question 6.** Why must in-flight jobs not be immediately requeued after a worker crash?

**Answer:** The worker might have executed side effects before crashing without acking. Idempotency, deduplication, or reconciliation is needed to avoid duplicates.

**Question 7.** How do liveness and readiness differ?

**Answer:** Liveness indicates the process is still making progress; readiness indicates the instance is ready to serve traffic. An instance starting up or restoring state can be live yet unready.

**Question 8.** Why do restart policies require backoff and limits?

**Answer:** To prevent restart storms and crash loops when persistent errors or unavailable dependencies remain.

**Takeaway:** Recovery should start at the smallest provably safe scope: retry operations, reset resources, or roll back locally. When auxiliary dependencies fail, degraded mode preserves core capabilities; circuit breakers and bulkheads curb fault propagation. Restart workers, components, or processes only when current state is untrustworthy, backed by supervisors, backoff, health checks, and job/state recovery. Retries and restarts do not guarantee single execution of side effects; idempotency, checkpoints, journals, and reconciliation are indispensable parts of recovery. These principles apply to program and software runtimes in general, independent of programming language.
