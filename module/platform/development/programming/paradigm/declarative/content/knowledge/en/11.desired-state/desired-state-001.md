# Declaring Desired State Instead of an Update Command Sequence

In a long-lived system, describing individual commands to create a state is often not enough. A service may start successfully today, but tomorrow a machine may fail, a configuration may be edited manually, or a dependency may not be ready. If a program only runs a sequence of commands once, the desired state can quickly diverge from the actual state.

The desired-state model solves this problem by declaring **what state the system should be in**. A controller or engine observes the actual state, compares it with the target state, and performs the necessary changes. When a failure or external change occurs, the reconciliation process continues to bring the system back to the desired state.

This is a form of declarative programming: the user specifies the outcome and constraints, while the controller decides the specific operations to reach that outcome. The controller still executes imperative actions internally; the difference is that actions are chosen based on the delta between the actual state and the target state.

## 1. From Command Sequence to Target State Description

Suppose we need to operate the `checkout` service with three replicas, running application version `v4`, and only receiving traffic when replicas are ready.

An imperative procedure might describe the steps:

```text
1. Create three instances of checkout.
2. Install version v4 on each instance.
3. Configure the service port.
4. Start the application.
5. Wait for the health check to succeed.
6. Add ready instances to the load balancer.
```

This sequence of commands states how to execute once. If an instance is deleted after step 6, the command sequence does not automatically re-run to create a replacement instance. If the entire procedure is re-run without designing safe repeatable operations, it may create duplicate resources or cause disruption.

With desired state, the user describes the target state:

```yaml
service: checkout
spec:
  replicas: 3
  image: registry.example/checkout:v4
  port: 8080
  readiness:
    path: /health/ready
    initialDelaySeconds: 5
```

This is illustrative YAML for a hypothetical DSL, not the schema of a specific platform. The configuration states that the service needs three replicas running version `v4`, listening on port 8080, and passing readiness checks. The declarer does not need to specify which instance is created first or how many start commands must be called.

If a replica is lost, the controller detects that the actual replica count is below three and creates a replacement. If the desired version changes from `v4` to `v5`, the controller plans an update so the system progresses to the new version according to the deployment policy.

## 2. Distinguishing Desired State, Actual State, and Status

A desired-state system usually needs to distinguish three concepts:

| Concept | Meaning | Example |
|---|---|---|
| Desired state | The state requested by the user | 3 replicas, using image `v4` |
| Actual state | The state currently observed in the environment | Currently 2 healthy replicas, both using `v4` |
| Status | Report of reconciliation progress and results | Observed new config version; 1 replica still missing |

`spec` usually contains the user's intent. `status` is usually updated by the controller to report what it has observed and accomplished. Users should change `spec` through the supported interface; they should not write directly to `status` if the controller owns it.

An example status report might look like:

```yaml
status:
  observedGeneration: 12
  readyReplicas: 2
  availableReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: ReplicasNotReady
      message: "2 of 3 replicas are ready"
```

The fields above are an example following common API design conventions. Not every platform uses these exact names or this structure. The general idea is that status should indicate which spec version the controller has observed and what the current actual state is.

## 3. Controllers Operate via a Reconciliation Loop

The central component of desired state is usually the controller. It continuously reconciles the target state with the observed state.

```text
       User declares spec
                 |
                 v
        Persist desired state
                 |
                 v
        Controller receives event
                 |
                 v
       Read desired state and actual state
                 |
                 v
       Compute delta / plan actions
                 |
                 v
       Execute necessary changes
                 |
                 v
       Re-observe actual state
                 |
                 +------> Update status
                 |
                 v
       Desired state reached?
             /          \
            No          Yes
            |            |
            v            v
       Retry / wait    Continue observing
       for new event   and periodic reconciliation
```

The high-level loop consists of these steps:

1. **Read intent:** fetch the latest spec along with its metadata and version.
2. **Observe reality:** query the relevant resources, processes, or services.
3. **Compare:** determine which attributes are already correct, missing, incorrect, or transitioning.
4. **Plan:** choose the necessary actions, taking dependencies and safety policies into account.
5. **Execute:** create, update, start, stop, or delete appropriate resources.
6. **Re-observe:** confirm the changes have taken effect and update status.

A controller can be triggered by events such as a spec change, resource creation, or a failed operation. It can also run periodic reconciliation to detect drift that events do not report. A single reconcile pass often performs only part of the work; the controller may need multiple loop iterations to reach a stable state.

## 4. Reconciliation Is Not Re-running the Same Command Sequence

A good controller does not assume the previous run completed all work. Each reconciliation pass must read the current state and decide what still needs to be done.

For example, the spec requests three replicas:

| Actual state | Possible action needed |
|---|---|
| No replicas yet | Create replicas according to deployment limits |
| 2 healthy replicas | Create 1 more replica |
| Exactly 3 healthy replicas | No count change needed |
| 4 replicas | Scale down to 3 according to safety policy |
| 3 replicas, but 1 uses an old version | Update the old replica according to deployment strategy |

Specific actions also depend on transitional states, resource capacity, rollout policies, and availability levels. The table only describes adjustment direction, not a rule that a replica must be deleted immediately whenever four exist.

The key point is that the controller makes decisions based on the current state. If a replica creation command succeeded but the response was lost, the next loop observes that the replica already exists and does not unintentionally create a fourth replica.

## 5. Idempotence Makes Repeated Reconciliation Safe

Reconciliation is often invoked multiple times, even when the state has not changed. Therefore, operations must be designed so that repetition does not produce unintended changes.

An idempotent operation has the property that applying the same request multiple times to the same state leads to the same final state as applying it once.

For example, the operation:

```text
ensure replica count = 3
```

can check the existing replica count and create or remove the difference. Once three matching replicas exist, subsequent calls do not need to create more replicas.

Conversely, the operation:

```text
create one replica
```

creates another replica every time it runs. If the controller calls it again after a timeout without knowing whether the previous attempt succeeded, the replica count may exceed the target.

Idempotence does not mean every action has no side effects. Creating resources, sending notifications, or writing audit logs are still side effects. Stable identifiers, existence checks, deduplication locks, or idempotency keys must be used so retries do not create unintended duplicate effects.

## 6. Convergence: The System Progresses Toward the Target State

A controller aims for convergence: after a number of reconciliation loops and when operational conditions permit, the actual state progresses toward the desired state.

This can be described intuitively using distance:

\[
\Delta = distance(Actual, Desired)
\]

The controller selects actions to reduce `Δ`. When all managed attributes reach their desired values, the distance under the comparison model is 0 and the system is in a steady state.

This is a conceptual model. In practice, not every attribute has a numerical distance. An engine may compare resource sets, versions, readiness conditions, or dependency relationships. Some states may oscillate or fail to converge if the environment changes continuously.

Convergence usually requires certain assumptions:

- The spec is valid and feasible in the current environment.
- Required resources will eventually become available.
- The controller has permissions to perform the requested changes.
- Operations can be retried and re-observed after failures.
- Multiple controllers do not continuously overwrite each other.
- Error handling and dependency policies do not create infinite loops.

If the spec requests ten replicas but the resource quota only allows six, the controller cannot converge to that exact state. It must report an insufficient-resource condition instead of continuously claiming success.

## 7. Drift: Actual State Diverges from Configuration

Drift is the difference between the actual state and the state managed in the spec. Drift can occur when:

- Someone edits a configuration or resource directly outside the controller.
- A process stops or a host fails.
- Another tool modifies an attribute managed by the controller.
- A resource is deleted manually.
- A platform policy or default changes.

For example, the spec requests three replicas, but an operator manually scales down to two. On the next reconcile pass, the controller can detect the drift and recreate the third replica.

Not all drift should be auto-remediated. In some systems, the controller may:

1. Automatically restore managed attributes to their spec values.
2. Only alert for an operator to review.
3. Ignore fields not owned by the controller.
4. Refuse to overwrite if a conflict with another managing party is detected.

This policy must be clearly documented. If an operator can edit an attribute directly while the controller always reverts it, the operational interface must help them understand where the source of truth lives and which spec needs to be changed.

## 8. Desired State Does Not Mean All Operations Run Simultaneously

A configuration may declare many resources: networks, disks, databases, and applications. The order of lines in the configuration file does not necessarily dictate the resource creation order.

If an application needs a database first, the model must express dependencies or readiness conditions. Merely knowing the database has been created is not enough; the application typically needs the database to accept connections and the schema to be ready.

Example dependency relationship:

```text
Database provisioned
        |
        v
Database accepts connections
        |
        v
Schema migration completed
        |
        v
Application rollout
        |
        v
Traffic enabled after readiness
```

This is usually a partial order: dependent steps must follow a before-after relationship, while independent resources can be processed in parallel. Expressing dependencies clearly helps the controller optimize time while preserving required conditions.

If resources form a dependency cycle, the system may be unable to find an execution order. Cycles must be detected and reported as configuration errors, or redesigned so a resource can initialize in an incomplete state and converge once the remaining component appears.

## 9. Distinguishing Created, Ready, and Available

A resource being created successfully does not mean it is ready to serve. For example, a container may already be running while the application has not opened its port; a database may exist while data recovery is still incomplete.

Therefore, desired state should also describe readiness conditions if required by the workload:

- **Created:** the resource has been created in the management system.
- **Running:** the process or workload is executing.
- **Ready:** the application's readiness check has succeeded.
- **Available:** the resource meets availability policy, which may include a minimum number of healthy replicas.

Exact names and definitions depend on the platform. When designing a controller, specify clearly what condition makes a resource considered ready and when traffic may be routed to it.

## 10. Spec and Status Need Observed Versions

A controller may be processing an old spec while a user has already submitted a new spec. If status only says "succeeded" without indicating which version it corresponds to, readers may mistake an old state for the result of the new request.

An API can attach a generation number that increments each time the spec changes. The controller records the observed generation in status. When `observedGeneration` is less than `metadata.generation`, it indicates that status does not yet fully reflect the latest spec.

Conceptual example:

```yaml
metadata:
  generation: 13
spec:
  replicas: 4
status:
  observedGeneration: 12
  readyReplicas: 3
```

The controller has only observed spec generation 12, while the current intent is generation 13. Applications should not report convergence to the new spec based solely on `readyReplicas: 3`.

`observedGeneration` is a common design pattern, not a mandatory field in every API. The key idea is that status should clearly indicate how up to date the reconciliation process is.

## 11. Omitted Fields, Null, and Empty Collections Can Differ

In desired-state configurations, an omitted field does not necessarily mean an empty value. Depending on the API, the following cases may differ:

| Representation | Possible meaning |
|---|---|
| Omit `members` field | Use default, keep current value, or do not manage this field |
| `members: null` | Clear value, set to null, or be rejected by schema |
| `members: []` | Explicitly declare an empty collection |
| `replicas: 0` | Request zero running replicas |
| Omit `replicas` field | Use default replica count or API behavior |

There is no universal rule for all YAML/JSON APIs. You must read the schema and update contract to know whether an omitted field is defaulted, preserved, or treated as unmanaged. When using patches, `null` may also mean deleting the field depending on patch type and API.

This is why you should not automatically convert every missing field into `0`, `false`, `null`, or an empty collection. Data normalization must preserve the intent the declarer wanted to express.

## 12. Multiple Controllers or Users Managing One Resource

A resource may have multiple components trying to modify it at the same time. For example, a deployment controller manages replica count and image, while an autoscaler adjusts replica count based on load. If both overwrite `replicas`, they may continuously pull the state in opposite directions.

To avoid conflicts, the system must define field ownership or divide responsibilities:

- One source manages static replica counts; the autoscaler must not write that field.
- The autoscaler owns the replica count within min/max bounds, while the app configuration only declares the bounds.
- Different controllers manage images or separate policies without modifying each other's fields.
- When concurrent updates occur, the API can use optimistic concurrency/versioning to detect conflicts.

Some platforms support field ownership or server-side apply to track which party manages each field. Specific mechanisms vary, but the general principle is that there must be one authoritative source for each controlled attribute, or a clear coordination rule.

## 13. Partial Failures, Retries, and Backoff

Reconciliation often consists of multiple external operations, each of which can succeed or fail independently. For example, a controller creates two replicas, but the third replica fails due to insufficient resources.

In that case, the controller should not mark the entire service as Ready. It needs to record the partial state, the failure reason, and continue retrying when appropriate.

Retries should be designed carefully:

- Before recreating a resource, observe whether the previous attempt actually succeeded.
- Use stable identifiers so repeated operations do not create duplicate replicas.
- For transient errors, use exponential backoff and jitter to avoid many controllers retrying at once.
- For permanent configuration errors, report a clear condition instead of retrying uselessly in a tight loop.
- Limit concurrent operations and rate of change to avoid overloading the system.

Not all errors should be treated as transient. Permission errors, invalid schemas, or impossible configurations must be resolved by fixing the spec or permissions, not just waiting for retries.

## 14. Spec Changes, Rollouts, and Rollbacks

When a spec changes from application version `v4` to `v5`, the controller must transition the system from the old state to the new state. A rolling update strategy may replace replicas one by one, keeping a minimum number available and waiting for readiness before continuing.

Desired state generally favors **roll forward**: operators declare the new target version, and the controller converges toward that version. If a rollback is needed, the common approach is to re-declare a previous known-good version and let the controller perform the reverse state transition.

Rollback is not always straightforward. Database migrations may not be backward-compatible; schema or data changes may not be safely reversible. Before updating, determine:

- Which fields can be updated in place and which require recreating the resource?
- Is there a requirement to maintain a minimum number of available replicas?
- Is the new version compatible with existing data and APIs?
- Is it possible to revert to the previous version without losing data?
- If a rollout stalls midway, will the controller continue, pause, or automatically roll back?

These rules belong to deployment policies and resource lifecycles and cannot be inferred solely from an image field changing.

## 15. Resource Deletion Is Also Part of Desired State

If a resource no longer appears in a spec, controller behavior depends on the management contract. It may delete resources it owns, retain resources marked as retain, or require a cleanup step before deletion.

Some resources need cleanup: draining traffic, backing up data, releasing addresses, deleting DNS records, or releasing locks. Systems may use finalizers or deletion hooks to defer deletion until cleanup steps complete.

You must distinguish:

- **Controller-managed resources:** can be deleted when no longer in the target state, according to lifecycle policy.
- **External or shared resources:** should not be deleted merely because they do not appear in a local spec.
- **Resources with data to preserve:** require explicit retention or backup policies.

A desired-state configuration missing fields or objects may cause deletion if the API uses replace semantics. Therefore, understand apply/update/replace operations and ownership boundaries before submitting changes.

## 16. Comparing Desired State with Other Declarative Approaches

Desired state shares declarative ideas with SQL, Java Streams, logic rules, and constraint solving, but has a different lifecycle:

| Form | What is described | How the engine processes it |
|---|---|---|
| SQL | Rows to query and result conditions | Query planner chooses a plan; database executes and returns results |
| Java Stream | Filtering and transformation pipeline | Runtime processes the pipeline when a terminal operation is called |
| Logic rules | Relations and conditions to infer outcomes | Engine unifies, infers, and finds variable bindings |
| Constraint solving | Variable domains and constraints/objectives | Solver propagates, branches, and finds solutions |
| Desired state | Target state to maintain | Controller continuously observes, reconciles, and adjusts |

SQL typically answers a query at a point in time. Java Stream processes a data source in a pipeline. Logic and constraints find solutions according to a model. Desired state typically manages a live system: after reaching the target state, the controller continues observing to detect drift and handle changes.

## 17. Testing Controllers by State and Loop Behavior

Testing a controller is not just verifying that a command was called. You need to test final states and behavior across multiple reconciliation passes.

| Test type | What to verify |
|---|---|
| Validation | Invalid types, missing required fields, or limit violations are rejected |
| Basic reconcile | When actual state lacks resources, controller creates the missing parts |
| Idempotence | Repeated reconcile when already converged produces no unintended changes |
| Drift correction | Out-of-band changes are detected and handled per policy |
| Partial failure | Some failed operations do not cause status to falsely report Ready |
| Retry | Transient errors are retried in a controlled way without creating duplicates |
| Dependency | Tasks only run when dependency conditions are met |
| Concurrent update | Spec changes during reconcile do not cause old version to be applied as latest |
| Deletion | Cleanup, retention, and resource deletion follow policy |
| Convergence | When environment meets requirements, multiple reconcile loops bring system to target state |

An important test is running reconcile multiple times with the same desired state and the same converged actual state. Subsequent runs should not keep making changes. Another test simulates manual changes to actual state and confirms the controller reacts according to the drift policy.

## 18. Observing and Operating Desired-State Systems

Operators need visibility into not only the spec but also convergence progress. A useful interface or API should show:

- Current spec generation and the generation observed by the controller.
- Overall state such as Reconciling, Ready, Degraded, or Failed.
- Specific conditions, reasons, and human-readable messages.
- Desired, existing, healthy, and ready resource counts.
- Last reconcile time, latest error, and next retry time.
- Which resources are owned by the controller or experiencing write conflicts.

Metrics and events help detect controllers that are stuck, retrying excessively, or repeatedly creating/deleting resources. Logs should include object identifiers and spec versions to correlate reconciliation loops.

## 19. Design Principles for Desired State

- Describe target state with business-meaningful fields; avoid forcing users to list every internal command.
- Separate user-managed `spec` from controller-reported `status`.
- Build reconciliation based on observed state, not assumptions that the previous run completed.
- Design operations to be safe when repeated and use stable identifiers.
- Define real Ready conditions and dependencies; do not infer readiness solely from resource creation.
- Clearly specify which drift is auto-remediated, which triggers alerts, and which fields are unmanaged.
- Partition ownership when multiple controllers act on the same resource.
- Distinguish omitted fields, null, default values, and empty collections.
- Handle partial failures, retries, backoff, and transparent status reporting.
- Establish clear policies for rollouts, rollbacks, retention, and deletion.
- Test convergence across multiple loops, including failures and out-of-band changes.

## 20. Questions for Reading a Desired-State Configuration

When reviewing a state declaration document, ask:

1. What is the exact target state and which fields are managed?
2. Which component is the controller responsible for reconciliation?
3. Where is actual state observed from and how stale can it be?
4. What conditions count as Ready or Available?
5. When actual state diverges from spec, does the controller auto-fix, alert, or reject?
6. Where are dependencies and ordering preconditions declared?
7. Are operations safe to retry after a timeout or partial failure?
8. If multiple controllers manage a field, who has authority?
9. When a field is omitted or a resource is removed from the spec, how does the API interpret it?
10. Can we roll back to a previous state without losing data?

Declaring desired state shifts focus from dictating individual operations to defining the outcome to maintain. The controller handles the loop of observing, comparing, acting, and verifying so the system moves toward the target state, even after failures or drift. For this model to be reliable, the spec must be clear, ownership consistent, operations safe to repeat, and status must faithfully reflect convergence progress.
