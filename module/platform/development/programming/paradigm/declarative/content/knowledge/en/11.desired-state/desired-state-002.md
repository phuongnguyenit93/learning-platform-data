# Current State, Desired State, and Reconciliation

In **Declarative Programming**, we describe the outcome or state a system needs to reach, while the engine decides which actions to perform to achieve that state. This model appears prominently in infrastructure configuration, container orchestration, service management, and automated operations systems. Instead of writing a sequence of commands like "create server, install package, start process", the operator declares the target configuration; a controller observes the system, compares the actual state with the target state, and makes the necessary changes.

The three core concepts are:

- **Desired state:** the state requested by the system or operator, represented in configuration or declarative resources.
- **Current state:** the state the system currently has at the time of observation, gathered from actual resources and services.
- **Reconciliation:** the process of detecting differences between the two states and taking actions to bring the system closer to the desired state.

For example, configuration desires a service to have three replicas. Currently only two replicas are running. The controller recognizes one replica is missing and requests creating another. Once the new replica is ready, the observed state converges to three. If a replica fails later, the controller detects the discrepancy again and continues recovery.

~~~mermaid
flowchart TD
    A[Desired state] --> C[Reconciliation controller]
    B[Current state<br/>Observed state] --> C
    C --> D[Compare and identify differences]
    D --> E[Execute corrective actions]
    E --> F[System changes]
    F --> B
~~~

This process usually runs repeatedly. A single reconciliation pass may not bring the system to the target because operations take time, depend on other resources, or encounter transient errors. What matters is that each observation and adjustment cycle moves toward the same desired state.

## 1. Desired State: Describing the Target State

Desired state is the authoritative description of what the system needs to maintain. It can be stored in:

- Configuration files or manifests.
- A configuration database.
- An orchestration platform's API.
- A Git repository used as the configuration source.
- A policy or resource management system.

For example, configuring a web service that requires three replicas, uses a specific image version, and exposes port 8080:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:2.4.1
          ports:
            - containerPort: 8080
~~~

The configuration above describes the desired attributes of a Deployment. It does not list individual operations to create Pods, attach networking, start containers, or replace failed replicas. Those operations are the responsibility of controllers and execution components in the platform.

A good desired state should be:

1. **Clear:** each field has a defined meaning and data type.
2. **Validatable:** values must conform to schemas and domain constraints.
3. **Traceable:** it is known who or which system created/updated the configuration.
4. **Versioned:** the currently applied configuration and latest change can be identified.
5. **Scoped by ownership:** it is clear which controller or user is responsible for managing each part of the state.

Desired state can change over time. When an operator changes the replica count from three to five, the controller must recognize the new desired version and adjust the system to the new requirement.

## 2. Current State: The Observed State

Current state describes what the system actually has, not what the configuration says the system should have. Depending on resource type, current state may include:

- Actual number of existing and ready replicas.
- Running image version.
- Service connection status.
- Number of active workers.
- Allocated disk, CPU, or memory capacity.
- Health conditions and active errors.

Example with a Deployment:

| Attribute | Desired state | Observed current state |
|---|---:|---:|
| Desired/existing replicas | 3 | 2 |
| Ready replicas | 3 | 1 |
| Image | `example/web:2.4.1` | `example/web:2.4.1` |
| Rollout status | Complete | In progress |

This table shows that current state is not necessarily a single value. A resource may have created all three Pods, yet only one Pod is ready. The controller needs to know both existence state and readiness state to determine whether convergence has occurred.

### Current State Differs from Observed State

In distributed systems, a controller usually does not read every component directly at the same time. It observes through APIs, caches, events, or telemetry. Therefore, we should distinguish:

- **Actual state:** the real state existing in the system at a given moment.
- **Observed state:** the state the controller has observed through its data sources.
- **Reported status:** the state published by the controller for users or other systems to track.

Observed state may lag behind actual state due to caches, network latency, sync intervals, or lost events. Reported status may also lag by one reconciliation cycle. Therefore, displayed status does not always instantaneously reflect every change that just occurred.

When analyzing incidents, you need to know the timestamp or resource version of the observed data, which data source was read, and the last reconcile time. A conclusion based on a stale snapshot can cause a controller to issue actions that are no longer needed.

## 3. Reconciliation: Comparing and Adjusting

**Reconciliation** is the continuous control loop aimed at reducing discrepancies between desired state and current state. A common cycle has four steps:

1. **Observe:** read the current state and related information.
2. **Compare:** compare the observed state against the desired state.
3. **Act:** create, update, delete, or request a necessary operation.
4. **Re-observe:** observe again on the next cycle to confirm the effect.

A controller does not need to perform all actions in a single run. For instance, to scale a service from two to five replicas, the controller can request creating three more replicas. The system creates them asynchronously; subsequent passes check which replicas are ready and continue if any are still missing.

### The Goal Is Convergence

Let desired state be `D`, observed current state be `C`, and the reconciliation function be `R`. A high-level representation:

\[
C_{t+1} = R(C_t, D)
\]

Where `C_t` is the observed state in the current cycle; `R` computes the action or next state based on current state and desired state. If the environment is stable, resources are available, and operations succeed, repeated iterations bring `C` closer to `D`.

Once converged, the system satisfies the condition:

\[
Converged(C, D) = true
\]

The convergence condition does not necessarily require every byte of current state to match the desired configuration. Some fields are system-generated observed states, such as dynamically assigned IPs, creation timestamps, or restart counts. Those are not fields the controller should force to match desired state. Comparison must focus on attributes managed by the controller and business invariants.

### Reconciliation Is Not a One-Shot Script Run

An imperative script usually executes a sequence of operations in order and then exits. If the script is interrupted midway, the operator must know which steps completed in order to resume safely.

Controller reconciliation works differently:

- Each cycle re-reads the existing state, even if a previous cycle failed.
- Actions are chosen based on the current discrepancy, not solely on assumptions about the previous step.
- It can run repeatedly to keep driving the system toward the same target.
- When desired state changes, the controller shifts to reconciling toward the new target.

This gives the system self-healing capabilities against drift and transient failures, provided the controller is properly designed and can observe sufficient state.

## 4. Step-by-Step Replica Reconciliation Example

Suppose configuration requires three replicas. Initially two replicas are running:

| Cycle | Desired | Observed current | Action |
|---|---:|---:|---|
| 1 | 3 | 2 | Request creation of 1 replica |
| 2 | 3 | 2 | New replica is starting; do not create another yet |
| 3 | 3 | 3, with 2 ready | Wait for remaining replica to become ready |
| 4 | 3 | 3, all 3 ready | Mark as converged |

If in cycle 3 the controller only sees two replicas due to cache lag, it should not immediately create an extra replica if a creation request is already pending. Without tracking in-flight operations or using APIs with proper semantics, the controller could over-provision resources.

This example shows that a controller needs to know not only the current count, but also the status of ongoing operations. Good reconciliation must handle intermediate states, observation delays, and incomplete operations.

### When Resources Are Lost After Convergence

Suppose all three replicas became ready, and then a host failure causes one replica to disappear. Desired state is still three; observed current state drops to two. On the next pass, the controller notices the discrepancy and requests creating a replacement replica.

This is the self-healing mechanism based on desired state. The controller does not need to know exactly which user deleted the replica or which host failed in order to restore the required count; it only needs to observe the current condition and know the adjustment rule.

## 5. Drift: When Actual State Diverges from Configuration

**Configuration drift** occurs when current state changes without a corresponding change in desired state. Common causes include:

- An administrator manually modifies a resource via a UI or CLI.
- Another automated system alters the configuration.
- A process crashes and restarts with default parameters.
- A resource is unintentionally deleted or modified.
- A valid change in another environment is not updated in the canonical configuration source.

For example, desired state specifies three replicas, but an operator directly edits it to one. If the controller owns the replica field, the next reconciliation cycle detects the discrepancy and restores the count back to three.

Drift is not always an error. A manual change might be a valid emergency action. However, if the desired state source is not updated, the controller may revert that change. Therefore, operational procedures should specify how emergency changes are performed, recorded, and reflected back to the source of truth afterward.

### Drift Detection and Drift Correction

- **Drift detection:** identifying differences between desired state and observed state.
- **Drift correction:** taking actions to eliminate or handle the difference.

A system may only alert on drift for operator approval, or automatically remediate drift. The degree of automation depends on the risk level of the resource. For example, automatically restoring replica counts is generally lower risk than automatically overwriting network policies or deleting storage data.

## 6. Idempotence: Re-running Does Not Change the Final Outcome

A controller may be invoked multiple times for the same desired state due to duplicate events, retries, restarts, or periodic reconciliation schedules. Therefore, adjustment operations should be **idempotent**.

An operation `f` is idempotent if:

\[
f(f(x)) = f(x)
\]

This means applying the operation once or multiple times brings the system to the same final result.

For example:

- "Ensure replica count equals 3" can be idempotent: if it is already 3, no change is needed.
- "Increase replica count by 1" is not idempotent: calling it three times could increase from 2 to 5.
- "Ensure configuration has key `timeout=30`" can be idempotent if updated to the target value.
- "Append a new configuration line" may not be idempotent if every retry adds a duplicate line.

A controller should describe actions in terms of target state, such as "ensure resource exists with these attributes", rather than "create resource" without checking state. If a resource creation API returns a conflict because the resource already exists, the controller should re-read and compare rather than assuming it is an unrecoverable error.

### Idempotence Does Not Mean No Side Effects

An operation can bring a resource to the same state while still producing repeated side effects. For example, sending a "successfully updated" email on every reconcile pass even when configuration did not change. The final state does not change, yet recipients could receive hundreds of notifications.

To control this:

- Only emit notifications when meaningful state transitions occur.
- Use event IDs or idempotency keys for external operations.
- Record processed results when deduplication is needed.
- Separate state-maintenance actions from one-time tasks like sending emails, billing, or issuing invoices.

Operations with irreversible side effects must be designed separately, with deduplication mechanisms and handling for uncertain outcomes.

## 7. Eventual Consistency: State Converges Over Time

In distributed systems, changing desired state does not cause every component to transition immediately. A resource creation request may be accepted first, then a scheduler assigns a machine, a container pulls an image, and health checks confirm the service is ready.

**Eventual consistency** describes the situation where components may temporarily observe different values but will converge if no new changes occur and propagation/updates continue to succeed.

Several intermediate states may appear:

- Desired state is updated; the controller has not yet received the event.
- Controller received the request; the resource has not been created yet.
- Resource is created, but not yet ready.
- API returns success, but the backend system has not finished.
- Controller updated status, but the observation cache has not refreshed.

Thus, an API accepting a configuration successfully does not necessarily mean the system has converged. You must distinguish **accepted**, **applied**, **ready**, and **converged** according to the platform's contract.

### Conditions Required for Convergence

Convergence generally requires these conditions:

1. Desired state remains stable long enough for the controller to process.
2. The controller continues to be triggered or has a reconciliation interval.
3. Dependencies eventually become ready.
4. Corrective actions can be safely retried.
5. No other controller or actor continuously overwrites in the opposite direction.
6. Sufficient permissions exist to perform required changes.

If a condition is not met, the system may never converge. For example, configuration requests five replicas, but quota only allows at most three. The controller needs to surface a clear error condition instead of reporting false success.

## 8. Reconciliation Loop and Events

Controllers can be triggered in two main ways:

- **Periodic reconciliation:** periodically re-reading state to detect drift, even without events.
- **Event-driven reconciliation:** receiving notifications when desired state or related resources change.

Many systems combine both. Events provide fast reactions; periodic loops help recover when events are lost or caches lag.

A simple controller can be described with pseudo-code:

~~~text
reconcile(resourceId):
    desired = readDesiredState(resourceId)
    observed = observeCurrentState(resourceId)

    if desired is missing:
        applyDeletionPolicy(observed)
        return

    diff = compare(desired, observed)

    if diff is empty:
        reportConverged(resourceId)
        return

    actions = planCorrections(diff)
    executeSafely(actions)
    reportProgress(resourceId)
~~~

This is a conceptual model. A real implementation must handle read errors, access permissions, write conflicts, in-flight operation status, timeouts, retries, and contention across concurrent reconciliation runs.

### Do Not Hold Locks Across the Entire Convergence Lifecycle

An operation can take seconds or minutes. A controller should generally not hold an exclusive lock for the entire duration of waiting for a resource to become ready. Instead, it records the request, finishes the current cycle, and gets re-triggered when an event arrives or on the next interval.

This helps the controller scale better and avoids long-held locks. However, it also requires designing so two concurrent reconciliation runs do not produce conflicting actions. Optimistic concurrency, compare-and-set, short-lived leases, or per-resource-key work queues can be used depending on the platform.

## 9. Diff: Comparing the Right Managed Fields

Comparing desired and current state seems simple, but not every field should be compared using strict equality.

For example:

- Desired replicas is 3, observed is 2: meaningful discrepancy.
- Dynamically assigned IP is `10.0.0.8`, configuration does not specify an IP: not drift.
- Resource creation timestamps differ: usually no fix needed.
- Element order in a list may not matter if the list is treated as a set.
- Default values populated by the server may be equivalent to omitting the field.

A compare function needs to know:

- Which fields are owned by the controller.
- Which fields are managed by users or other controllers.
- Whether default values are considered equivalent.
- Whether comparison is by value, set, or ordered list.
- Which fields are read-only observed state.

Without clear ownership, a controller may overwrite valid changes managed by another system. On some platforms, field ownership or server-side apply helps track who manages which field and detect conflicts.

### Defaulting and Normalization

Suppose desired state leaves the `protocol` field empty, and the API server defaults it to `TCP`. When reading current state, the controller sees `protocol=TCP`. If a naive comparison treats "no value" as different from "TCP", it may keep updating the same resource without making meaningful changes.

To avoid useless loops, normalize or apply defaulting consistently before comparing. However, normalization must not erase business-meaningful distinctions, such as distinguishing "unconfigured" from "explicitly configured to the default value" if the system needs to differentiate those two cases.

## 10. Retry, Backoff, and Error Handling

Not every corrective action succeeds on the first try. Errors can be:

- **Transient error:** temporary errors like timeouts, network interruptions, or dependent services starting up.
- **Conflict:** the resource was modified by another actor while the controller was processing.
- **Permanent/configuration error:** invalid configuration, missing permissions, or insufficient quota.
- **Dependency error:** another resource does not yet exist or does not meet conditions.

Handling policies should differ:

| Error type | Typically appropriate behavior |
|---|---|
| Timeout / transient network error | Retry with exponential backoff |
| Rate limit | Respect wait duration returned by service; bounded retry |
| Concurrent update conflict | Re-read new version and recompute diff |
| Invalid configuration | Report clear error; wait for desired state to be fixed |
| Insufficient quota/permissions | Publish unmet condition; do not retry aggressively |
| Dependency not ready | Wait for event or retry with backoff |

**Exponential backoff** increases the wait interval between attempts, e.g., 1 second, 2 seconds, 4 seconds, 8 seconds, with a maximum cap. Jitter can be added so multiple controllers do not retry at the exact same moment and cause load spikes.

Retries should have limits or controlled continuation policies. A controller should not loop indefinitely at high speed when an error is permanent. At the same time, avoid marking a resource as converged just because a request was sent; observe the result or rely on an API contract that clearly confirms completion.

## 11. Desired State Changes During Reconciliation

Suppose a controller is scaling a service from two to five replicas. While the operation is running, an operator changes desired state to three. The controller must handle the new target instead of blindly completing the old target.

One design approach is for each desired state version to have a generation or revision. The controller records the revision being processed and re-checks before executing subsequent steps. If the revision has changed, it can abort the old plan and recompute from the current observed state.

In Kubernetes, `metadata.generation` typically represents the user-modified spec version; status may publish `observedGeneration` to indicate up to which generation the controller has processed. This is a concrete example of a progress-tracking technique; not every platform uses the same field names or semantics.

When handling concurrent updates, the controller should:

- Read the current revision or resource version.
- Compute the diff from the read snapshot.
- When writing, use version preconditions if supported by the API.
- If a conflict is received, re-read and recompute.
- Never write a "converged" status for an old generation if desired state has changed.

## 12. Multiple Controllers and State Ownership

In large systems, multiple controllers may act on the same resource or different parts of a resource. Without ownership boundaries, they can create loops:

1. Controller A sets a field to value `x`.
2. Controller B thinks the value should be `y` and changes it.
3. Controller A observes `y` and changes it back to `x`.
4. The two controllers continue overwriting each other.

This phenomenon is called a **reconciliation conflict** or oscillation. Ways to reduce the risk:

- Clearly designate the owning controller for each field or resource.
- Avoid giving multiple desired-state sources write access to the same attribute.
- Use ownership/field manager APIs or lock/version mechanisms if supported by the platform.
- Define precedence rules when multiple policies apply.
- Monitor abnormal repeated update counts.

A controller can read many attributes to make decisions, but should only write attributes within its ownership scope.

## 13. Resource Deletion and the Meaning of Absence

An important case is when desired state no longer contains a resource. What does that mean?

- Actually delete the resource.
- Stop managing it while keeping the resource (orphan).
- Transition the resource to an archived or suspended state.
- Wait for a condition or approval before deleting.

You should not assume "absent from configuration" always means "must delete immediately". For valuable data, deletion may be irreversible. The system needs clear deletion policies, protection for critical resources, and appropriate approval workflows.

Some platforms use finalizers or deletion protection to defer deletion until dependent resources are cleaned up. Controllers need to distinguish "deletion requested" from "fully deleted".

## 14. Desired State and GitOps

**GitOps** is an operational approach where a Git repository holds the desired configuration and controllers continuously synchronize the environment with the approved configuration version.

A typical flow:

1. Developers change manifests in Git.
2. Pull request is reviewed and merged.
3. Controller detects the new revision.
4. Controller fetches configuration and reconciles against the target cluster or environment.
5. Controller publishes sync status, progress, and errors.
6. If drift occurs, the controller can auto-remediate according to configured policy.

Git provides history, review, and configuration rollback capability. The controller handles applying and maintaining state. However, GitOps does not automatically resolve every conflict: out-of-Git changes may be overwritten if auto-correction is enabled; secrets and sensitive data must be managed separately; write permissions to repositories and environments must be controlled.

## 15. Declarative Desired State vs. Imperative Commands

| Aspect | Imperative command | Declarative desired state |
|---|---|---|
| Description | Steps to execute | Outcome to achieve |
| Example | Increase replica count by 1 | Ensure 3 replicas exist |
| Initial state | Author must usually know or check it | Controller observes current state |
| Re-running | May cause repeated effects | Can be safe if reconciliation is idempotent |
| Drift recovery | Requires scripts or operator detection | Controller can automatically detect and fix |
| Changing target | Write/run a new command sequence | Update desired state |
| Side-effect control | Tied to individual commands | Must be explicitly designed for controller-executed actions |

The two approaches are not mutually exclusive. A declarative controller may call imperative APIs to create, update, or delete resources. The difference lies in how actions are decided: actions are derived from state comparison rather than just running a predetermined command sequence.

## 16. Testing Reconciliation

Testing a controller is not just confirming an API call was invoked. Convergence rules and handling of intermediate states must also be tested.

### Unit Tests for Diff and Planner

- Desired and current match: generate no actions.
- Missing resource: plan creation.
- Managed attribute has wrong value: plan update.
- Unowned field: do not overwrite.
- Differing read-only state: do not try to force it to match desired state.
- Absent desired state: apply correct deletion policy.

### Loop and Failure Tests

- Action succeeds: next loop observes new state.
- API timeout after server already processed: retry does not create duplicate resources.
- Conflict: controller re-reads and recomputes diff.
- Desired state changes mid-reconcile: do not continue overwriting the new target.
- Dependency not ready: status reports appropriate progress or error.
- Stale cache: controller does not emit redundant actions.
- Controller restart: can resume from observed state without old in-memory state.

### Property-Based Tests

General properties can be tested:

- When desired state is unchanged and the system has converged, further reconciliation makes no unintended changes.
- Applying the same corrective operation multiple times does not increase discrepancy.
- When dependencies eventually stabilize and actions succeed, state can converge.
- A field not owned by the controller is not modified by it.

### Integration Tests

Run the controller against a simulated API or test environment to verify events, retries, concurrency, status, and real operations. Test data should cover both happy paths and failure scenarios.

## 17. Observing and Operating Controllers

A reconciliation system must provide sufficient signals to know whether it is progressing or stuck:

- **Last reconcile time:** when the most recent run occurred.
- **Observed generation/revision:** which version of desired state has been processed.
- **Conditions:** statuses such as Ready, Progressing, Degraded, or Blocked.
- **Retry count and error reason:** number of retries and causes.
- **Drift metrics:** count and types of existing discrepancies.
- **Action metrics:** create/update/delete counts, processing duration, and error rates.
- **Events/logs/traces:** trace of a reconciliation run and related dependencies.

Status should distinguish "not started", "in progress", "converged", and "cannot converge due to error". A boolean `ready=false` flag is not enough to explain why the system is not ready.

When a resource is stuck, operators need to answer:

1. Which revision is the current desired state?
2. Has the controller observed that revision?
3. Which fields differ in current state?
4. What actions were tried and with what results?
5. Is the error transient or does it require fixing config/permissions/quota?
6. Is another actor overwriting the state?

## 18. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Desired state is current state | Desired state is the target; current state is the existing/observed state. |
| Successful config submission means the system is ready | The API may only acknowledge receiving the request; convergence happens afterward. |
| Reconcile means re-running a fixed script | The controller re-reads state and computes actions from current discrepancies. |
| Idempotent means no side effects | State may be idempotent while notifications or external calls still repeat. |
| Current state is always the latest actual state | The controller may only see a stale snapshot or unrefreshed cache. |
| Drift is always an error | Drift can be a valid emergency change, though it needs recording and policy handling. |
| Every field in a resource is managed by one controller | Fields may belong to users, the API server, or other controllers. |
| Missing from desired state always means delete | A deletion policy is needed to distinguish delete, orphan, archive, or retain. |
| Continuous retries will automatically fix all errors | Configuration, permission, or quota errors need fixing; aggressive retries can worsen the system. |
| Event-driven controllers do not need periodic reconciliation | Events can be lost or delayed; many systems still need periodic reconciliation to self-heal. |

## 19. Self-Check Questions

A service has a desired state of four replicas, image `web:3.2`, and port 8080. Current state has three ready replicas, one starting replica, and one old replica still running image `web:3.1`.

Analyze:

- Which discrepancies must the controller address?
- Why should it not create an additional replica based solely on the ready replica count?
- If an image update timed out after the server already applied it, how should retries be designed?
- If an operator changes desired state to three replicas while a rollout is running, how should the controller recognize the new target?
- If a field is managed by another controller, what should the current controller do when observing a different value?
- When desired state removes a resource from the manifest, which deletion policies need to be defined?
- Which metrics, conditions, or events help operators know the process has converged?

By distinguishing desired state as the target, current state as observed data, and reconciliation as the compare/adjust loop, we can understand how a declarative system maintains configuration over time. The effectiveness of the model depends on observation quality, comparison rules, idempotency of actions, state ownership, and failure handling in distributed environments.
