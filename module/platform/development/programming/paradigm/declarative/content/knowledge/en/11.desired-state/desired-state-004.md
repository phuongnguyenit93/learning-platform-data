# Convergence, Latency, and Conditions to Reach Requested State

## 1. Declaring Target State Does Not Mean State Is Reached

In the desired-state model, users describe the state a system should have: service replica counts, software versions, network configurations, access permissions, or resource capacity. A controller observes the actual state, compares it with the desired state, and then executes the necessary changes.

For example:

```yaml
service:
  name: checkout
  desiredReplicas: 3
  image: registry.example/checkout:v4
```

This configuration file describes the target. It does not create three replicas by itself, does not guarantee the image can be pulled, and does not prove the replicas are ready to serve traffic. After the configuration is accepted, the controller still must perform work and observe results.

Therefore, distinguish:

- **Desired state:** the state requested by the user or control system.
- **Observed state:** the state the controller observes from actual resources or services.
- **Reconciliation:** the process of comparing the two states and acting to reduce differences.
- **Convergence:** the actual state reaching equivalence with the desired state according to defined criteria.

A request can be accepted successfully while still awaiting convergence. Interfaces and APIs should clearly represent this distinction.

## 2. The Reconciliation Loop

Controllers typically operate in a repeating loop instead of running a single command sequence and exiting:

```text
Read desired state
        |
        v
Observe actual state
        |
        v
Compare and compute delta
        |
        v
Select necessary actions
        |
        v
Call API / create / update / delete resources
        |
        v
Wait for event or next observation
        |
        +--------------------> Repeat
```

A controller does not necessarily know that every change has completed immediately after sending a request. The API may return before the resource finishes creating; underlying services may need time to pull images, allocate IPs, attach volumes, or start processes.

On the next observation, the controller reads the new state and decides whether further action is needed. If the state has reached the target, the loop may need no changes. If the state still differs, the controller continues processing or records blocking conditions.

### State-Driven Reconciliation

A good controller typically computes actions from current state and desired state. For example, if three replicas are needed but only two are ready, it can request creating another replica. If four already exist, it can request scaling down to three per policy.

This differs from a command list like "create one more replica". An increment-by-one command resent multiple times can over-provision resources; a requirement to "ensure total replicas is three" can be re-evaluated multiple times while still driving toward the same target.

## 3. Defining Convergence

Let `D` be desired state, `O(t)` be observed state at time `t`, and `≈` be equivalence under the system's criteria. For a discrete-state system, we can say the system has stably converged if there exists time `t₀` such that:

\[
\forall t \ge t_0,\quad O(t) \approx D
\]

If state is a continuous quantity, progress toward the target can be described by a decreasing distance `d`: `d(O(t), D) → 0`. In operations, systems typically use tolerance conditions or stability windows rather than requiring strict equality.

Not every field needs to match identically. For example, desired state requests three ready replicas; actual state may include platform-generated metadata, resource IDs, or timestamps. Those fields are not necessarily part of convergence criteria.

Thus, each system must define:

- Which fields belong to desired state and which are platform-managed only.
- Which values must match exactly, and which may fall within a range.
- What state is considered ready enough to serve.
- Whether state must be maintained over a period to avoid reporting readiness prematurely.
- What happens if a resource disappears after convergence.

### Immediate Convergence vs. Convergence Over Time

Some operations complete almost instantaneously, such as updating a metadata field. Others take multiple steps and external dependencies. In distributed systems, observed state typically updates with a delay relative to the request.

Therefore, convergence is usually a temporal property: a system may temporarily deviate from the target while progressing toward the end state. A single status read mid-process is insufficient to conclude failure.

## 4. Conditions for a System to Converge

Desired state can only be achieved when multiple conditions hold simultaneously. Common conditions include:

1. **Stable target:** desired state is not continuously modified faster than processing speed.
2. **Active controller:** the control process is running and able to receive events or execute the next reconcile pass.
3. **Observable state:** the controller has permissions and ability to read actual state accurately enough.
4. **Mutation permissions:** the controller identity has permissions to create, update, or delete required resources.
5. **Dependencies ready:** required APIs, networks, registries, storage, schedulers, or services are reachable.
6. **Sufficient resource capacity:** quotas, CPU, memory, disk, addresses, and other limits allow reaching the target.
7. **Effective actions:** operations sent by the controller can actually produce the desired change.
8. **No continuous competing actors:** another controller or operator is not continuously overwriting the same fields in the opposite direction.
9. **Retry and recovery mechanisms:** transient errors do not halt the control loop permanently; work is fairly rescheduled and given chances to run when dependencies recover.

If any condition is unmet, the system may stall in an unconverged state or oscillate between states. Surfacing specific causes helps operators distinguish normal delay from a real blocking condition.

## 5. Where Does Convergence Latency Come From?

The time from when a request is recorded to when state reaches the target typically consists of several components:

\[
T_{converge} = T_{queue} + T_{observe} + T_{plan} + T_{act} + T_{ready}
\]

This is a conceptual breakdown, not a mandatory measurement formula. In real systems, components can overlap or repeat across multiple reconciliation loops.

| Component | Meaning | Example |
| --- | --- | --- |
| Queue delay | Time waiting for controller processing | Queue with many pending requests |
| Observation delay | Time before controller sees new state | Slow cache or API updates |
| Planning delay | Time computing next actions | Resolving dependencies or node selection |
| Actuation delay | Time for underlying API or system to execute request | Creating VM, attaching volume, pulling image |
| Readiness delay | Time for resource to start and pass readiness checks | App warm-up, health checks |

If a controller only reconciles periodically, a change may have to wait until the next sweep. If woken by events, latency can be lower, yet still depends on queues, event delivery latency, and processing capacity.

### Latency Does Not Mean Failure

A resource may be in `Pending` because the scheduler has not found a suitable node yet, or `Starting` because an image is being pulled. If the system is still making progress and has not exceeded time thresholds, this can be a normal intermediate state.

Conversely, a resource stuck in `Pending` for too long due to exhausted quota or a nonexistent image is an issue needing action. Therefore, current state should include last update time, reason, and signs of progress.

## 6. Eventual Consistency vs. Eventual Convergence

These two concepts are related but distinct.

- **Eventual consistency:** data replicas or components will converge to the same value if no new updates occur and synchronization propagation continues to succeed.
- **Eventual convergence:** the control loop will drive actual state to desired state if convergence assumptions and conditions are satisfied.

A system can have eventual consistency at the storage layer yet fail to converge desired state if the controller lacks resource creation permissions. Conversely, a controller may compute correct actions yet observe stale state because the underlying storage layer replicates slowly.

"Eventual" does not mean "guaranteed to happen quickly". It only describes the final outcome under specific assumptions. If timing commitments are needed, the system must define explicit SLAs or SLOs for convergence time.

## 7. Dependency Graphs and Resource Creation Order

A target state can involve multiple interdependent resources. For example, an application needs secrets, volumes, networks, service accounts, and databases before a pod can become ready.

```text
Secret -----+
            |
Volume -----+----> Workload ----> Readiness
            |
Network ----+
            |
ServiceAccount
```

The controller may need to create or verify dependencies before starting the workload. If a dependency does not exist or is not ready, overall state cannot converge yet.

### Circular Dependencies

If A needs B ready while B needs A ready, the dependency graph contains a cycle. A naive controller can wait indefinitely because neither component can start.

During design, explicitly clarify:

- Which dependencies are mandatory before creating the resource.
- Which dependencies are only needed before reporting Ready.
- Whether a resource can be partially created first and completed later.
- Whether cycles can be broken via intermediate states or handshakes.

Not every dependency requires strict serialization. Independent resources can be created in parallel if no conflicting constraints exist.

## 8. Readiness, Liveness, and Serving Availability

A resource existing does not mean it is ready to serve. For example, a process may already be running but unable to connect to the database or still loading data.

Distinguish:

- **Created/Provisioned:** the resource has been created.
- **Running:** the process or component has started.
- **Ready:** the component meets conditions to accept work or traffic.
- **Healthy:** health checks pass according to policy.
- **Available:** the system has enough ready components per overall requirements.

Liveness typically answers whether a process is alive or needs restarting. Readiness answers whether a process should receive traffic yet. A process can have good liveness while not yet achieving readiness.

With desired replicas equal to three, the system might have three created objects but only two Ready objects. If the business goal is three ready replicas, the controller should not report convergence based solely on object existence counts.

### Readiness Conditions Should Measure True Serving Capability

Readiness checks should reflect conditions meaningful to users, such as:

- The application can handle a simple probe request.
- Mandatory dependencies are connected.
- Required configuration and data are loaded.
- The component has joined the cluster or registered with service discovery.
- Error rates or degraded states do not exceed policy thresholds.

Overly shallow checks can report Ready prematurely; overly heavy checks can cause the system to lose Ready status due to a non-critical dependency. Choose conditions matching the serving contract.

## 9. Retry, Backoff, and Jitter

Transient errors like timeouts, dropped connections, or rate limits usually require retrying. Yet retrying continuously with no pause can overload the system further.

Exponential backoff increases the wait interval after each failure:

\[
delay_n = \min(delay_{max}, delay_0 \times 2^n)
\]

Where `delay_0` is the initial delay, `n` is the retry attempt count, and `delay_max` is the upper cap.

Jitter adds a random component so multiple controllers do not retry at the exact same instant. If thousands of resources fail together due to an external service, synchronized retries can cause a "thundering herd" and keep overloading the service.

### Classifying Errors Before Retrying

Not all errors should be retried infinitely:

| Error type | Example | Appropriate handling |
| --- | --- | --- |
| Transient | Timeout, connection reset, HTTP 503 | Retry with backoff and jitter |
| Rate limited | HTTP 429 or temporary quota | Respect Retry-After if present, slow down |
| Invalid configuration | Missing field, wrong type, broken reference | Report clear error; wait for config fix |
| Missing permissions | Not allowed to create or update resource | Stop forbidden action, request permissions |
| Exhausted capacity | Out of quota, insufficient nodes or disk | Report blocking condition, retry on change |
| Missing dependency | Image/tag or secret not found | Verify name/version or wait for dependency creation |

Retrying an invalid configuration error generally only adds load and noisy logs. The controller should record non-self-healing errors and only retry when a relevant change event occurs.

## 10. Idempotency Keeps Repeated Reconciliation Safe

A controller may restart after sending a request but before recording the result. The next reconciliation pass may resend the same action. Thus, operations must be idempotent or have duplicate-prevention mechanisms.

An idempotent operation given the same input state and target will not produce unintended extra changes when repeated. For example:

- "Ensure timeout config is 30 seconds" can be repeated safely.
- "Increase timeout by 5 seconds" is not idempotent if resent.
- "Ensure a resource with identifier X exists" can be idempotent if the API uses stable identifiers and handles create-if-absent.
- "Create a new resource with auto-generated ID" can create duplicates if retries lack an idempotency key.

When underlying APIs are not idempotent, the controller needs request IDs, idempotency keys, pre-send state checks, or progress persistence to avoid repeating side effects.

## 11. Drift: Actual State Diverges from Desired State

Drift is the difference between desired state and observed state. Drift can arise from:

- An operator editing resources directly outside the controller.
- Another process overwriting configuration.
- Resources being deleted or corrupted.
- Automated platform changes.
- Stale observed state data.
- A previous operation succeeding partially while the rest failed.

Controllers need a drift-handling policy:

1. **Revert:** restore the resource to desired state.
2. **Adopt:** accept the current state and update the desired source if permitted.
3. **Report only:** alert only, do not mutate automatically.
4. **Escalate:** require an authorized decision-maker.

Policy depends on criticality and resource ownership. Automatically reverting every manual change can cause data loss or conflict with emergency procedures. Conversely, never fixing drift can leave the system in an unsupported state.

### Avoiding Multiple Contending Writers

If multiple controllers manage the same field, they can continuously overwrite each other. The result is oscillating state rather than convergence.

Define:

- Who owns each resource or field.
- Which fields are shared and under what merge mechanism.
- How update conflicts or optimistic concurrency failures are detected.
- Who is authorized to perform emergency changes and how those changes are reflected back to desired state.

## 12. Oscillation: When the System Is Unstable

Oscillation occurs when a controller continuously flips state back and forth without settling toward a stable target.

For example:

- Controller A requests three replicas, controller B requests four replicas.
- One policy auto-scales CPU up under high load, another scales CPU down when cost exceeds a threshold; the two policies continuously trigger each other.
- A controller updates a field based on observed values, while another actor keeps writing a different value.

Ways to reduce oscillation:

- Assign a single clear owner for each field or resource group.
- Use hysteresis: different thresholds for enabling and disabling to avoid reacting to minor fluctuations.
- Use cooldowns or stabilization periods before applying subsequent changes.
- Rate-limit changes and concurrent rollouts.
- Distinguish transient noise from real drift.
- Record desired/observed history to identify the actor causing changes.

## 13. Hysteresis and Stability Windows

A controller reacting immediately to every minor fluctuation may constantly flip states. Hysteresis uses two distinct thresholds for scaling up and scaling down.

For example, an autoscaler may increase replicas when CPU exceeds 75%, but only decrease when CPU drops below 45% and stays there long enough. The gap between thresholds prevents rapid cycling around a single boundary.

Some convergence criteria also require a stability window. For example, only reporting Available when three replicas have remained Ready continuously for 30 seconds. This window reduces the risk of reporting success based on a fleeting observation.

Hysteresis and stabilization periods increase reaction latency. Choose thresholds and durations based on system sensitivity, change cost, and service requirements.

## 14. Partial Success and Multi-Step Progress

A target state may require multiple resources. Part may succeed while another part fails.

For example, the controller created the network and volume, but the workload is not running because the image could not be pulled. Returning only `FAILED` leaves users unaware of what succeeded. Returning `SUCCESS` is misleading.

Represent overall status alongside component status:

```yaml
status:
  phase: Reconciling
  conditions:
    - type: NetworkReady
      status: "True"
    - type: StorageReady
      status: "True"
    - type: WorkloadReady
      status: "False"
      reason: ImagePullFailed
      message: Image checkout:v4 could not be retrieved
```

This is an illustrative structure, not a standard schema for a specific platform. The goal is to show per-condition status and reasons to help diagnose multi-step progress.

Controllers also need compensating actions when a step fails. Some resources should be retained for retry; temporary resources can be deleted; data-bearing resources must not be deleted automatically. Policies must prioritize safety and recoverability.

## 15. Status Conditions and Generations

A desired-state API can store a version or generation of the desired configuration. The controller records which version it has observed and processed.

Conceptual example:

```yaml
metadata:
  generation: 12
status:
  observedGeneration: 11
  phase: Reconciling
```

This indicates desired configuration has changed to generation 12, while status only reflects processing of generation 11. Readers should not interpret old Ready conditions as proof that the new configuration has been applied.

When the controller finishes processing the new generation, it can update `observedGeneration` and corresponding conditions. Exact field names and update rules depend on the API; define them clearly to prevent stale state from being mistaken for current state.

## 16. Observing Latency and Convergence Progress

To tell whether the system is progressing or stuck, observe both state and timing.

Useful signals:

- Time when desired state was updated.
- Time when controller started reconciling and last reconcile timestamp.
- Observed generation or revision.
- Reconcile cycle count and retry count.
- Age of unmet conditions.
- Count of Ready resources vs. desired count.
- Counts of succeeded, failed, and pending actions.
- Queue time, API call time, and readiness time.
- Common reasons preventing convergence.

### Measuring Time to Converge

`time_to_converge` can be defined as the duration from when a generation is accepted until all mandatory convergence conditions are met.

Track percentiles such as p50, p90, p95, and p99 instead of averages alone. Some requests may finish quickly, while a small tail is delayed by load, dependencies, or quota. High percentiles reveal the cases impacting user experience most.

When measuring, specify:

- Whether the start point is when the API receives the request, persists desired state, or when the controller begins processing.
- Whether the end point is when the resource is created, Running, or Ready/Available.
- Whether time spent waiting for user error fixes is included in the metric.
- If desired state changes mid-reconcile, whether timing resets for the new generation or stays under one job.

## 17. SLOs and Latency Budgets

If convergence time directly impacts users, an SLO can be set, such as "95% of error-free configuration changes will reach Ready within 5 minutes". SLOs must clearly state scope and exclusions.

Do not promise a single uniform duration for all resource types. Creating a config map can be much faster than provisioning a VM, scaling a database, or migrating large datasets.

Latency budgets can be allocated across:

- Ingestion and queuing.
- Controller observation and planning.
- Control API or infrastructure provider.
- Startup, readiness, and final verification.

If one component consumes most of the budget, measure deeper in that component. Increasing reconcile frequency will not help if image pull time or storage provisioning is the bottleneck.

## 18. Designing Clear API States

APIs should distinguish request acceptance from goal achievement. An illustrative state set:

| State | Meaning |
| --- | --- |
| `Accepted` | Request passed admission checks and was recorded |
| `Reconciling` | Controller is working to align observed state with desired state |
| `Ready` | Mandatory convergence conditions are satisfied |
| `Degraded` | Partially operational, but under degraded conditions |
| `Blocked` | A condition is blocking progress, requiring a change or intervention |
| `Failed` | Operation or goal failed per defined terminal policy |
| `Deleting` | Bringing resource toward deleted state |

These names are examples only. What matters is that each state has defined transitions, entry/exit conditions, and error handling.

`Accepted` should not be surfaced as `Ready`. `Degraded` is also not necessarily `Failed`: the system may still be serving, though not at the desired level. `Blocked` should include a reason and which condition must change.

## 19. Protecting the System During Convergence

Driving actual state toward desired state can cause disruption if done too aggressively. For example, replacing all replicas at once can make a service unavailable.

Safe strategies include:

- **Rolling update:** replacing parts gradually to maintain a minimum number of ready replicas.
- **Canary:** directing a small fraction of traffic to the new version before expanding.
- **Blue/green:** maintaining two environments and switching traffic once the new environment is ready.
- **Rate limit:** capping concurrent mutation operations.
- **Disruption budget:** specifying maximum acceptable disruption.
- **Precondition:** checking safety conditions before modifying critical resources.

Controllers need to know when to halt a rollout, when to roll back, and when to hold state for operator decisions. Not every change can be rolled back automatically, especially data schema changes or destructive operations.

## 20. Resource Deletion Is Also a Convergence Process

Desired state may require a resource to no longer exist. In that case, the controller must drive observed state toward absence according to policy.

The deletion process may require:

1. Stopping incoming traffic or preventing new job creation.
2. Waiting for in-flight tasks to finish or drain timeout to expire.
3. Deleting dependent resources in appropriate order.
4. Releasing volumes, IPs, secrets, or access permissions per policy.
5. Confirming the resource no longer exists.

Deleting a resource holding persistent data requires more caution than deleting an ephemeral pod. APIs should distinguish deletion request acceptance from actual resource release.

## 21. Example: Controller Driving a Service to Three Ready Replicas

Suppose desired state requests three replicas of the `checkout` service. A reconciliation pass might proceed as follows:

1. Controller reads requirement `desiredReplicas = 3`.
2. It observes two existing replicas, with only one Ready.
3. It determines one more replica is needed and checks quota.
4. API accepts creation request; status transitions to Reconciling.
5. Scheduler finds a node; runtime pulls image and starts container.
6. Readiness check confirms the new replica can receive traffic.
7. Controller observes three Ready replicas and updates the Available condition.

If the image fails to pull, status can stay in Reconciling or Blocked with reason `ImagePullFailed`. The controller can retry if transient; if the tag does not exist, configuration must be fixed. If quota is exhausted, quota must be freed or increased before convergence is possible.

### Simple Reconcile Pseudocode

```text
reconcile(desired):
    observed = observe_resources(desired.name)

    if not authorized_to_manage(desired):
        report_blocked("Forbidden")
        return

    if not dependencies_available(desired):
        report_waiting("DependenciesNotReady")
        schedule_retry()
        return

    plan = diff(desired, observed)
    apply_idempotently(plan)

    latest = observe_resources(desired.name)
    if satisfies_required_conditions(desired, latest):
        report_ready()
    else:
        report_reconciling_or_blocked(latest)
        schedule_next_reconcile()
```

This pseudocode only illustrates the idea. Real controllers must handle update conflicts, stale state, cancellation, timeouts, partial failures, and desired state changing while actions are in flight.

## 22. Testing Convergence

Testing a single successful API call is insufficient to confirm controller convergence. You must test sequences of changes and recovery capability.

### Steady-State Testing

- Desired state equals observed state: controller generates no redundant changes.
- Missing one replica: controller creates or requests creating the exact missing part.
- Excess replicas: controller scales down per safety policy.
- Ready state lost: controller detects drift and handles it.

### Failure and Retry Testing

- API times out after accepting request.
- API returns 429 or 503.
- Controller restarts between two steps.
- Duplicate actions sent.
- Dependency not ready, then recovers.
- Exhausted quota or missing permissions.

### Concurrent Change Testing

- Desired state changes generation during reconciliation.
- Operator updates the same field.
- Two controllers observe and modify the same resource concurrently.
- Delayed or duplicated events arrive.

### Bounded Convergence Testing

In test environments, set a timeout for convergence. If the timeout expires, inspect final state, conditions, retry count, and reasons. Do not merely assert that the test "threw no exceptions"; verify that the desired state was reached or that the system reported the accurate reason why not.

## 23. Operational Metrics to Track

A convergence dashboard may include:

| Metric | Question answered |
| --- | --- |
| Reconcile duration | How long does one reconciliation loop take? |
| Time to Ready | How long from request acceptance until ready? |
| Queue depth/age | Is pending work backing up? |
| Retry count | Are transient errors or blocking conditions repeating? |
| Desired vs observed | What is the current discrepancy? |
| Ready replicas | Are enough components ready? |
| Condition age | How long has an unmet condition persisted? |
| Conflict count | Are there multiple writers or update conflicts? |
| Failure reason | What common causes are blocking convergence? |

Attach logs, metrics, and traces with request IDs or resource IDs to trace from request receipt to downstream actions. Avoid logging only "reconcile failed" without a reason, error type, and current step.

## 24. Checklist for Evaluating a Desired-State Design

Before putting a controller into operation, answer:

1. Where is desired state stored and does it have a version/generation?
2. Which fields are owned by the controller; which are managed by other actors?
3. From which source is observed state fetched and how stale can it be?
4. What conditions define convergence and Ready?
5. Are dependencies modeled; are there any cycles?
6. Which errors are retried; which require human intervention?
7. How are backoff, jitter, rate limits, and timeouts configured?
8. Are actions idempotent or protected against duplication?
9. How are drift and multiple writers resolved?
10. How are partial success, rollback, and deletion handled?
11. Which start/end points measure convergence latency?
12. Are there ways to test controller restarts, duplicate events, and late-arriving state?

## Conclusion

Desired state describes the target; reconciliation continuously observes, compares, and adjusts actual state. Convergence only occurs when the controller is active, the target is sufficiently stable, dependencies and permissions are ready, resources have enough capacity, actions are effective, and retries can resume after failures.

Convergence latency results from queuing, observation, planning, actuation, and readiness. It must be measured against explicit conditions rather than inferred from API request acceptance. By designing idempotency, backoff retries, field ownership, drift handling, intermediate states, and root-cause observability, a desired-state system becomes predictable and operable.
