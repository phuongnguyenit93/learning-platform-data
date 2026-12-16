# Resource Ownership and Conflicts Across Multiple Controllers

In declarative systems, a resource is typically described by its desired state. A controller observes the actual state, compares it with the desired state, and then executes changes to bring the system to the required state. This works well when a single controller has clear control over the portion of state it manages.

Problems arise when multiple controllers act on the same resource. If each controller has a different desired source and attempts to write the entire resource, they can continuously overwrite one another. The system oscillates, triggers repeated reconciliations, or fails to reach a stable state.

To coordinate properly, define **who owns which resource, who owns each data field, which controller is permitted to modify which part, and how conflicts between two competing requirements are resolved**. Ownership must be part of declarative system design, rather than relying on execution order or last-write behavior.

## 1. Resources, Desired State, and Controllers

A resource is an entity managed by the system, for example:

- A workload needing to run a certain number of replicas.
- A service with an address, ports, and routing configuration.
- A virtual machine with CPU, memory, and disk.
- An account with roles and access permissions.
- A data resource with schema, storage policy, and retention period.

Desired state describes what the system should achieve. Actual state describes what currently exists. Controllers continuously observe deltas between the two states and take actions to converge.

A high-level reconciliation loop:

~~~text
Read desired state
       |
       v
Read actual state
       |
       v
Compute delta
       |
       v
Check ownership and policies
       |
       v
Apply permitted changes
       |
       v
Re-observe and repeat
~~~

A controller does not necessarily execute a fixed sequence of steps from start to finish. It continuously drives the system toward the target state based on current data. Hence, a single run may not finish all work; the next reconciliation pass continues from the new state.

### Why Is Ownership Needed?

Suppose a workload has these fields:

~~~yaml
spec:
  replicas: 4
  image: app:v2
  resources:
    limits:
      cpu: "2"
      memory: 2Gi
status:
  availableReplicas: 3
~~~

Multiple components may care about the same resource:

- Deployment team manages image and container configuration.
- Autoscaler manages replica count.
- Monitor updates status of ready replicas.
- Policy engine enforces resource limits.

If all of them write the entire object, the deployment controller may set `replicas = 4` while the autoscaler wants 8; the policy controller may adjust CPU limits while the deployment config restores the old value. Continuous writes prevent the system from converging.

Design must determine which component has authority over each field and how requests coordinate.

## 2. Distinguishing Resource Ownership from Field Ownership

The word "ownership" is often used for different concepts. Distinguish at least three layers:

| Concept | Question answered | Example |
|---|---|---|
| Lifecycle ownership | Who creates, manages lifecycle, or is responsible for deleting the resource? | A controller creates child resources and tracks owners |
| Field ownership | Who has authority to manage the value of each field? | Autoscaler manages `replicas`; deployment controller manages `image` |
| Coordination authority | Who arbitrates when multiple parties want to modify the same part? | Precedence policy, coordinator, or administrator |

These three layers can belong to different components. One controller may own an object's lifecycle while managing only a subset of fields; a policy engine may not create the object yet hold authority to enforce bounds on certain fields.

### Owner Reference Is Not Field Ownership

In Kubernetes, an owner reference expresses an ownership relationship between objects, commonly used for garbage collection. It tells the system which parent object a child belongs to so it can be cleaned up when the owner is deleted according to the corresponding policy.

Owner references do not automatically define which controller may write `spec.replicas`, `image`, or other fields. That is a separate concern from field management in Server-Side Apply.

Similarly, a field manager name in `managedFields` does not mean that manager is the object's lifecycle owner. When designing systems, do not conflate the two concepts.

## 3. Common Types of Conflicts

### Two Controllers Writing the Same Field with Different Values

For example:

- Deployment controller desires `replicas = 4`.
- Autoscaler desires `replicas = 8`.

If both apply their values, each reconciliation pass can revert the other's change. The system falls into an overwrite loop:

~~~text
Controller A: replicas = 4
        |
        v
Controller B: replicas = 8
        |
        v
Controller A detects delta and writes replicas = 4
        |
        v
Controller B detects delta and writes replicas = 8
        |
       ...
~~~

This is not merely a concurrency bug. Two controllers are issuing incompatible targets for the same field.

### Two Controllers Writing the Same Value

Two controllers may both apply `replicas = 4`. The system may not show oscillation immediately, yet ownership remains unclear. If one side later changes to 6, a conflict emerges.

Some field-ownership mechanisms allow multiple managers to co-own a field when all declare the exact same value. That does not mean two independent desired sources can freely modify that field. Once values diverge, the system still needs arbitration rules.

### Overwriting the Whole Object When Only Part Needs Changing

A controller may read the current object, modify one field in a stale copy, and write the entire object back. If another controller updated a different field after the read, the full write can erase or overwrite the new change.

This is especially common when using read-modify-write on large objects without proper concurrency control or patching.

### Conflict Between Desired State and Manual Changes

An operator may edit a field directly to mitigate an incident. If a GitOps controller still treats the repository as the sole desired source, the next reconciliation can revert the manual edit.

That may be right per policy, yet clear procedures are needed: how long temporary changes are allowed, who approves them, whether the canonical declarative source must be updated, and whether the controller is allowed to revert immediately.

### Conflict Between Configuration and Policy

A declarative source may request a low memory limit to save cost; a policy controller may require a minimum level to ensure service quality. Both values cannot hold simultaneously. If the system just overwrites back and forth, it is missing a policy merge or arbitration step.

## 4. The Single-Writer Principle Per Field

A simple, operable design principle is that **each field has one primary authoritative source**. Other components may read that field, propose changes, or enforce constraints, but do not concurrently write independent desired values.

Example assignment:

| Field | Authoritative source | What other components may do |
|---|---|---|
| `spec.image` | Deployer | Monitor and read; policy may validate |
| `spec.replicas` | Autoscaler | Deployer stops setting after handoff |
| `spec.template.resources` | Workload configurator | Policy checks bounds and rejects invalid values |
| `status.availableReplicas` | Workload controller | Other components read-only |
| `metadata.annotations.audit` | Audit component | Other controllers do not overwrite |

Single-writer does not mean only one controller may see the object. Multiple controllers can still read and manage distinct fields of the same object. What matters is clear write boundaries.

### Partitioning Ownership by Field

An object can be split into parts:

~~~text
Workload
├── spec.image                 -> Deployment Manager
├── spec.replicas              -> Autoscaler
├── spec.template.resources    -> Resource Policy / Workload Manager
├── metadata.labels.team       -> Platform Team
└── status.*                   -> Workload Controller
~~~

This partition allows each controller to submit only the portion of state it is responsible for. A controller should not re-serialize the entire object from an old snapshot when it only owns a few fields.

### When One Field Needs Inputs from Multiple Sources

Sometimes a value results from multiple inputs. For example, replica count may depend on actual load, cost budget, and capacity limits. Instead of letting three controllers write `replicas` directly, you can:

1. Have each component write its own proposal to a separate input resource or field.
2. Have one coordinator aggregate proposals according to policy.
3. Make the coordinator the sole writer of `replicas`.

Thus, multiple sources contribute data, while only one component decides the final value.

## 5. Shared Ownership and Conditions for Safe Use

Not every system requires a strict single writer across all fields. Some mechanisms let multiple actors co-own a field if they agree on values or if deterministic merge rules exist.

For example, two controllers add independent annotations:

~~~yaml
metadata:
  annotations:
    platform.example.com/cost-center: "team-a"
    security.example.com/scan-status: "passed"
~~~

If each controller manages its own key, they can update metadata concurrently without overwriting each other. Yet if both manage the `cost-center` key with different values, conflict reappears.

Shared ownership is only safe when:

- Parties share identical semantics for the shared field.
- Merge rules or co-ownership conditions are clearly defined.
- Divergent values can be detected.
- Ownership handoff procedures are defined.
- No reconciliation loops cause actors to continuously overwrite each other.

Do not use shared ownership as an excuse to avoid defining who holds final accountability.

## 6. Kubernetes Server-Side Apply and Managed Fields

Kubernetes Server-Side Apply (SSA) provides a declarative mechanism for multiple field managers to manage different parts of the same object. The API server stores field-management info in `metadata.managedFields`.

A field manager represents an actor applying configuration. Managers should have stable names reflecting the controller or deployment tool role, such as `deployment-controller` or `platform-policy`. Do not generate a new manager name per request, as ownership history becomes unreadable and unmanageable.

### Example: Two Managers Managing Different Parts

Suppose the deployment manager applies the image:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  template:
    spec:
      containers:
        - name: app
          image: example/web:v2
~~~

The autoscaler manages `replicas` via a separate apply configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 6
~~~

When each manager only applies fields it owns, they can co-manage the object without rewriting each other's entire configurations. The API server tracks field ownership and can detect when a manager tries to alter a field owned by another manager.

In practice, use the right API, content type, and client version supporting Server-Side Apply; the snippets above illustrate only the relevant configuration parts.

### What Does `managedFields` Record?

`managedFields` is API-server-managed metadata recording the field manager, operation, API version, timestamp, and field set managed by that manager. It is useful when investigating:

- Which manager currently owns a field?
- Which fields did an apply manage?
- Are multiple managers contesting the same configuration section?
- Why did an apply request produce a conflict?

`managedFields` is technical data about field management. It does not replace architectural documentation on business decision authority and should not be manually edited as primary configuration.

### Conflicts When Changing Fields Owned by Another Manager

Suppose the deployment manager owns `spec.template.spec.containers[app].image`. Another manager applies a different image. If the value differs from the owned value, the API server can return a conflict instead of silently overwriting.

Conflicts help surface that two actors disagree on field management authority. Controllers must handle conflicts per policy: adjust field boundaries, coordinate with the current manager, or execute an intentional ownership transfer.

### Force Ownership Is Not the Default Fix

Server-Side Apply has a force option allowing a manager to take ownership of conflicting fields. This is an ownership transfer operation and can alter configuration another manager relies on.

Only use force when:

- A new owner is confirmed.
- The transferred field scope is clear.
- The old owner has stopped managing or a handoff procedure exists.
- Impact checks and recovery paths are in place.

Do not automatically force every conflict. Doing so hides architectural bugs and creates ownership-tug-of-war loops between controllers.

## 7. Transferring Field Ownership

Ownership needs a handoff process, especially when switching controllers or changing architecture.

For example, previously the deployment manager managed `replicas`. After enabling the autoscaler, the autoscaler must become the writer of this field.

A handoff process may include:

1. Identify the field to hand over and the desired value at transfer time.
2. Update the deployment manager so it stops applying the `replicas` field.
3. Confirm the old manager no longer contests or re-writes the field.
4. Let the autoscaler claim ownership and apply valid values.
5. Inspect `managedFields` or equivalent metadata.
6. Monitor subsequent reconciliation cycles to confirm no old controller writes back.

In SSA, a manager can relinquish management of a field by omitting it from its apply configuration. If another manager also co-owns the field, that manager retains ownership. If no manager remains managing the field, behavior for the remaining field value depends on structure, defaulting, and API semantics; check before handing off.

Handoff is not just renaming a manager. The old controller must genuinely stop asserting desired state for that field, otherwise it will keep contesting post-handoff.

## 8. Optimistic Concurrency and Field Ownership Are Distinct Issues

API systems often use optimistic concurrency to prevent overwriting data based on stale snapshots. For example, Kubernetes uses `resourceVersion` to identify object versions. A client reads version V1, another client updates to V2, and then the first client tries writing based on V1. The API server can reject it because the version is stale.

This is a data version conflict (stale write). It differs from a field ownership conflict:

| Conflict type | Question | Handling |
|---|---|---|
| Stale version / optimistic concurrency | Has the object changed since the client read it? | Re-read new state, recompute change, and retry within limits |
| Field ownership conflict | Does another manager own the field the request wants to modify? | Coordinate, fix field scope, or execute intentional ownership transfer |
| Business policy conflict | Do two business requirements contradict each other? | Apply precedence rules, reject, or require decision |

A request can hit both version and ownership issues. Retrying with a new version does not automatically resolve an ownership conflict. Conversely, forcing ownership is not the fix for a stale-read error.

### Retrying Properly

When encountering a stale version error:

1. Re-read the latest object.
2. Recompute changes from desired state and the new actual state.
3. Update only the fields owned by this controller.
4. Retry with backoff and attempt limits.
5. If it still fails, record the conflict and let the next reconciliation pass handle it.

Do not blindly retry the exact same old payload repeatedly. An old payload can overwrite recently updated data or repeat the same error.

## 9. Multi-Controller Coordination Strategies

No single ownership strategy fits every system. Choose from the following approaches.

### Single-Writer Per Field

Each field has one primary writer. Other controllers read or supply inputs in separate fields. This is easy to understand, easy to test, and usually preferred.

### Partitioning by Configuration Region

An object is divided into disjoint field regions. For example, the network controller manages ingress rules; the certificate controller manages certificate status; the app controller manages image and runtime configuration.

Partitions should be stable and documented as contracts. If object structure changes, revisit boundaries.

### Parent-Child Delegation

A parent controller decides policy or bounds, and child controllers decide specific values within those bounds.

For example:

- Policy controller stipulates replicas between 2 and 10.
- Autoscaler selects the current value of 6.
- Workload controller observes `replicas` and creates corresponding pods.

Policy does not continuously overwrite `replicas`; it validates or enforces constraints. The autoscaler owns the control value within the permitted domain.

### Central Arbitration

When multiple sources genuinely must propose values for the same field, create a central arbiter. Sources submit proposals; the arbiter applies priority rules, bounds, weights, or business states to output a single desired value.

For example:

~~~text
Autoscaler proposal -------\
Budget proposal ------------> Policy / Arbitration Engine
Operations proposal -------/             |
                                         v
                               Final desired replicas
                                         |
                                         v
                                    Workload API
~~~

Arbitration policy must clearly define what happens when:

- Two proposals have equal priority.
- No valid proposal exists.
- One source loses connectivity.
- A proposal expires.
- The final value exceeds resource limits.

### Leader Election

Leader election ensures that among replicas of the same controller, only one instance acts as leader at a time. It prevents multiple copies of the same controller from reconciling and writing concurrently.

However, leader election does not resolve conflicts between two different controller types. A leading deployment controller and a leading autoscaler from their own groups can still fight over the `replicas` field. Combine leader election with field ownership and coordination policies.

### Last-Write-Wins

Last-write-wins picks whichever value was written last. This is simple, yet depends on wall-clock ordering, network latency, and scheduling. A slow controller may write an older desired state after a newer controller.

Only use when business semantics genuinely accept newest-wins, reliable timestamps or versions exist, and late writes are handled. Do not treat API request arrival order as a business priority rule.

## 10. Reconciliation Loops Must Respect Ownership

A good controller modifies only the portion of state entrusted to it. The reconciliation loop should follow this structure:

1. Read the object and related state.
2. Determine the controller's own desired state.
3. Identify the field set owned by the controller.
4. Compare actual and desired within that scope.
5. Build a patch/apply containing only the managed fields.
6. Handle conflicts per policy.
7. Re-observe results and emit events if needed.

Controllers should be idempotent: applying the same desired state multiple times creates no unintended changes. If state is already right, reconciliation should do nothing or update only necessary observed info.

### Do Not Use the Whole Old Object as Desired State

An anti-pattern is reading the current object, changing one field, and serializing the entire object back. This carries along unowned fields, including stale values and metadata managed by other components.

Build minimal apply configurations containing only fields owned by the controller. With patches, pick appropriate patch types and preconditions; avoid blindly merging large objects.

### Avoiding Self-Triggering Loops

Controllers typically watch object change events. If every reconcile re-writes the same value or updates unnecessary annotations, it can trigger itself continuously.

Countermeasures:

- Only write when an actual change is needed.
- Normalize values before comparing.
- Ignore events caused by the controller itself if no re-processing is needed, while ensuring meaningful changes are not missed.
- Use retry/backoff on transient errors.
- Instrument metrics for reconcile counts, conflicts, retries, and convergence times.

## 11. Multi-Controller Design Example for a Workload

Suppose a web service has three needs:

- Release team wants to choose the image.
- Autoscaler wants to vary replicas with load.
- Policy controller governs CPU and memory limits.

An ownership design could be:

| Component | Desired state it decides | Coordination approach |
|---|---|---|
| Release controller | Image, env vars, app config | Only applies template fields owned by release |
| Autoscaler | Replica count | Owns `replicas`; computes value from metrics |
| Policy controller | Allowed resource bounds | Validates/admits or enforces constraints; does not continuously overwrite release-owned fields without contract |
| Workload controller | Actual Pods and readiness state | Observes spec, creates pods, and updates status |

Illustrative configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 6
  template:
    spec:
      containers:
        - name: app
          image: example/web:v2
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

In this model, `image` and `resources` belong to the release controller; `replicas` belongs to the autoscaler. The policy controller verifies that requests/limits fall within allowed bounds. The workload controller realizes the spec into pods and updates status.

If policy wants to raise memory limits, use one of these approaches:

- Reject non-compliant config so the release controller fixes the declarative source.
- Emit a recommendation or event for the release controller to update.
- Use an admission mutation step with clear rules reflected back in desired state.

The policy controller should not silently overwrite the value only for the release controller to revert it on the next reconciliation.

## 12. Ownership, Drift, and Source of Truth

Drift is the difference between published desired state and actual state. Not every difference is a conflict:

- Drift from unintended changes: needs reconciliation back to desired state.
- Change owned by another controller: not drift within the current controller's scope.
- Approved manual change: may represent a new desired source or time-bound exception.
- Policy-driven change: must be reflected in the model or handled via admission/arbitration.

Every field should have a clear source of truth. That source may be Git, a management API, an automated controller, or a coordinator. When multiple sources exist, define merging rules:

- Which source takes precedence?
- Which values are inherited?
- Which fields may be overridden?
- When two sources declare the same field, reject or pick one?
- When a temporary override expires, which source is restored?

A layered configuration may use a precedence rule such as:

~~~text
Organization policy
        >
Environment policy
        >
Application defaults
        >
Runtime suggestions
~~~

Yet precedence order only works when enforced consistently with clear explanations. If layers write directly to the same object without a merge step, precedence on paper will not stop write conflicts.

## 13. Observing and Diagnosing Conflicts

When multiple controllers manage one system, you must observe who changed what and why.

Information to record:

- Controller/field manager name.
- Resource ID and affected field path.
- Desired and actual values at reconciliation time.
- Read `version`/`resourceVersion` and written version.
- Conflict type: stale version, field ownership, or policy conflict.
- Reason for retry, force transfer, or rejecting a change.
- Time from desired state change until system convergence.
- Reconciliation counts and no-op write counts.

Useful metrics:

| Metric | Meaning |
|---|---|
| Reconcile duration | Duration of one control loop |
| Reconcile retries | Number of retries |
| Ownership conflicts | Count of field manager conflicts |
| Stale write conflicts | Count of writes based on stale versions |
| Drift age | How long a discrepancy persists |
| Convergence time | Time from desired change until actual reaches target |
| Reconcile churn | Frequency of controller writes or triggers without advancing toward steady state |

When investigating, review both change history and ownership boundaries. Looking solely at current values may not reveal which controller is continuously overwriting.

## 14. Testing Ownership and Multiple Controllers

Testing each controller in isolation is insufficient. You must test how they interact on the same resource.

### Scenarios to Test

| Scenario | Expected outcome |
|---|---|
| Two controllers manage different fields | Both changes are preserved |
| Two managers apply the same value | Ownership behaves according to chosen mechanism |
| Two managers change the same field to different values | Conflict detected and handled per policy |
| Old manager stops managing field | New manager receives authority after handoff procedure |
| Write based on stale `resourceVersion` | Stale write detected; controller re-reads and recomputes |
| Controller restarts | Reconciles from actual state without losing ownership |
| Operator edits manually | Behavior matches defined drift/override policy |
| Object deleted or replaced | Lifecycle ownership and cleanup behave properly |
| A proposal source loses connection | Arbiter applies fallback or holds safe state |
| Multiple controllers reconcile concurrently | No overwrite loops or prolonged oscillating states |

### Convergence Testing

An important test is running multiple reconciliation cycles with all controllers active together:

1. Initialize the object in a starting state.
2. Submit desired state from each controller.
3. Let controllers reconcile on schedule or concurrently.
4. Observe the object after each cycle.
5. Verify state converges to a result satisfying all policies.
6. Run additional cycles to confirm state does not oscillate.

Do not check only the final outcome; also inspect write counts, conflicts, and convergence time. A system that eventually reaches the right value after hundreds of overwrites still has a design flaw.

## 15. Ownership Design Checklist

Before deploying multiple controllers on the same resources, answer:

1. Which fields does the resource have and which must be controlled?
2. What is the source of truth for each field?
3. Who is the primary writer of each field?
4. Which fields are shared and what are the co-ownership rules?
5. When two sources conflict, does the system reject, arbitrate, or transfer ownership?
6. Are owner references, field ownership, and coordination authority clearly distinguished?
7. Does each controller apply only the fields it owns?
8. Are optimistic concurrency and retries based on fresh state in place?
9. Is the ownership handoff process testable and recoverable?
10. Are metrics in place to detect conflicts, drift, and reconcile churn?
11. Do integration tests run multiple controllers concurrently?
12. Are manual edits treated as drift, overrides, or a new desired state source?

## Conclusion

Multiple controllers can safely co-manage a resource when ownership boundaries are clearly defined. Lifecycle ownership, field ownership, and arbitration authority are distinct concepts. Single-writer-per-field designs are typically easier to operate; when multiple sources must contribute, use partitioning, delegation, or an arbitration engine producing a single desired value. Kubernetes Server-Side Apply and `managedFields` help track field managers and catch conflicts, while optimistic concurrency protects against stale writes. Controllers must mutate only what they own, handle conflicts deliberately, and be tested for convergence. Done right, reconciliation loops drive the system to stability instead of creating a tug-of-war among controllers.
