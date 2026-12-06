# Controlling Multiple Automated Systems Acting on the Same Resource

Inside a cluster, a single resource can be modified by multiple automated systems simultaneously: GitOps synchronizing manifests, CI/CD updating images, HPA adjusting replica counts, Operators tuning configurations, autoscalers adding nodes, and human operators executing emergency commands. Each system may be performing its own task correctly, yet when multiple actors write to the same field or trigger the same side effect, they can overwrite one another, induce oscillation, or execute an action multiple times.

For example, GitOps continually sets a Deployment to three replicas while HPA wants to scale up to eight replicas. HPA increases the Pod count, only for the next sync cycle to push replicas back to three. Both controllers are healthy, yet the system fails to converge because ownership of the `spec.replicas` field was never defined.

Controlling multiple automated systems acting on shared resources requires defining who owns each resource or field, how to detect competing updates, how to serialize operations when needed, and how to handle retries without duplicating side effects. Kubernetes provides mechanisms such as `resourceVersion`, Server-Side Apply, and `Lease`; applications and workflows can also employ transactions, compare-and-swap, idempotency keys, or fencing tokens.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, this topic bridges desired state, controller reconciliation, GitOps, autoscaling, Operators, and deployment workflows. The goal is to help learners design clear ownership boundaries so multiple automations cooperate without write contention or corrupting shared state.

## 1. Why Multiple Automations Conflict

A resource often has several interested actors:

- CI/CD updating images or issuing releases.
- A GitOps controller syncing manifests from a repository.
- HPA updating replica counts based on metrics.
- An Operator adjusting application configuration based on a custom resource.
- Cluster autoscaler or node provisioners modifying capacity.
- Backup, migration, or maintenance jobs operating on data.
- Human operators running `kubectl`, Terraform, or administrative tools.
- Another service calling an API to update the same record or out-of-cluster resource.

Conflicts arise at several levels:

1. **Same resource:** two automations update the same Deployment or database record.
2. **Same field:** one system updates `spec.replicas` while another writes to that same field.
3. **Same side effect:** two Jobs send the same payment, create duplicate snapshots, or send duplicate notifications.
4. **Same out-of-cluster state:** a Kubernetes Operator and Terraform manage the same cloud resource.
5. **Same dependency chain:** workflow A updates a Secret while workflow B rolls out a workload consuming that Secret.

~~~mermaid
flowchart TD
    A["GitOps controller"] --> R["Shared Deployment"]
    B["CI/CD pipeline"] --> R
    C["HPA controller"] --> R
    D["Operator"] --> R
    E["Human operator"] --> R
    R --> F["Observed cluster state"]
    F --> G{"Ownership and conflict policy"}
    G --> H["Single owner per field"]
    G --> I["CAS / resourceVersion"]
    G --> J["Lock / Lease / fencing"]
    G --> K["Idempotent operation"]
~~~

An update succeeding at the API server does not guarantee the overall workflow is healthy. If controllers continually overwrite each other back and forth, the resource remains present yet never converges to a stable state.

## 2. Mapping Resources and Ownership

Before selecting locks or retry mechanisms, identify exactly which resources are shared and who is authorized to modify each part.

### Resource- and Field-Level Ownership

Ownership can be partitioned at the resource level or field level:

| Resource / Field | Recommended Owner | Other Systems |
|---|---|---|
| Deployment image/tag | Release pipeline or GitOps | Read/query only |
| Deployment `spec.replicas` | HPA when autoscaling is enabled | GitOps does not overwrite runtime values |
| Deployment Pod template | GitOps or a single release controller | Other tools propose changes via the owner's source |
| Deployment `status` | Kubernetes Deployment controller | No direct writes |
| Service selector/port | GitOps or platform owner | Consumed by applications |
| HPA `spec` | GitOps/platform owner | HPA controller updates status and scales target |
| PVC/PV binding status | Kubernetes/storage controller | Operators manage only their assigned spec fields |
| Database schema | Migration workflow | Runtime APIs do not run ad-hoc DDL |
| Business record | Transaction/service owning the aggregate | Consumers send commands or events |

This table acts as an operational contract. Specify the owner, writable fields, source of truth, emergency change process, and how changes return to the standard workflow.

### Single Authoritative Writer per Field

A helpful rule is **single writer per field**: one system holds authority over a given field's value at a time. Other systems may propose changes through the owner's API or repository.

This does not mean only one controller may ever touch a resource. Kubernetes naturally relies on multiple controllers updating different sections of the same object. What must be avoided is two systems claiming ownership of the same field and continually writing conflicting values.

### Distinguishing Desired State from Observed State

- **Desired state:** configuration declared by users or controllers to achieve.
- **Observed state:** current system state actually observed.
- **Status:** section where a controller reports reconciliation progress and outcomes.

Avoid having external automation write directly into another controller's `status` or feeding controller-owned runtime values back into the desired-state source. Separating `spec`/`status` and field ownership enables reconciliation loops to cooperate.

## 3. Controller Reconciliation and Convergence

Kubernetes controllers generally operate in a loop:

1. Watch objects and change events.
2. Read desired state alongside actual state.
3. Compute the difference.
4. Execute required actions.
5. Update `status` or emit events.
6. Reconcile again on changes or retries.

Controllers must not assume an event is delivered exactly once or strictly in order. Watches can drop; work queues can re-enqueue the same key; a reconciliation run can retry after timing out even if the previous attempt already performed a side effect.

### Reconciliation Must Be Idempotent

An idempotent operation can run multiple times with the same inputs without multiplying unintended outcomes. Examples:

- Ensure a Service exists with the desired selector.
- Ensure a ConfigMap holds deterministic content.
- Ensure a child resource uses a stable name.
- Update `status` only when content actually changes.

Never generate a randomly named child resource on every reconciliation, or send a notification every time a controller observes the same state.

### Desired State Must Not Be Pulled Back and Forth

If GitOps sets `replicas=3` and another script sets `replicas=5`, two loops will continually undo each other. Increasing retries or reconciliation frequency will not fix the root cause. Assign ownership or route change requests through one authoritative interface.

### Do Not Use `status` to Store User Intent

`status` is meant for controllers to report observed facts. If a workflow writes to an Operator's `status` to request work while the Operator also updates `status`, data can be lost or overwritten. Place intent into `spec` or a dedicated custom resource/API per controller design.

## 4. Optimistic Concurrency with `resourceVersion`

When two clients read the same object, both may act on the same stale version:

1. Client A reads the object at version X.
2. Client B also reads version X.
3. A updates the object and the server saves a new version.
4. B submits an update based on version X.
5. The API server detects B is writing against a stale version and may return `409 Conflict`.

This is optimistic concurrency: no upfront lock; conflicts are detected at write time.

### `resourceVersion`

Kubernetes attaches `metadata.resourceVersion` to objects to support concurrency control and watches. Clients should treat this value as an opaque token—never parse, increment, or compare it as an integer. For updates based on an older object, the API server rejects the write if `resourceVersion` has changed.

Example read-modify-write update pattern:

~~~text
GET resource
  -> read current spec and metadata.resourceVersion
  -> compute desired change
  -> UPDATE using the version that was read
  -> if 409 Conflict: GET again, recompute, retry with backoff
~~~

Never blindly resend the stale payload after a `409 Conflict`. Re-read the latest state, recompute the change, and check invariants before writing.

### Distinguishing `resourceVersion` from `generation`

- `resourceVersion` changes whenever the object updates in API storage; it supports concurrency and watches.
- `generation` increments when `spec` changes per Kubernetes API semantics.
- `status.observedGeneration` indicates which `generation` the controller has processed.

Do not use `generation` as an optimistic concurrency token. When verifying whether a controller processed a new spec, compare `observedGeneration` against `generation`; when handling concurrent writes, use `resourceVersion` or appropriate API patch mechanisms.

### Bounded Retries

When encountering transient conflicts:

- Re-read the latest object.
- Recompute only your intended changes against current data.
- Preserve fields owned by other actors.
- Use exponential backoff and jitter.
- Cap maximum retries or set a deadline.
- Emit metrics/logs on repeated conflicts.

Frequent conflicts often indicate broken ownership or two automations competing for the same field. Never mask that with infinite retries.

## 5. Server-Side Apply and Field Ownership

Server-Side Apply (SSA) lets clients submit declarative configurations while the API server tracks which field manager owns each field via `metadata.managedFields`.

Each manager should have a stable name reflecting the managing system, such as `gitops-controller`, `platform-operator`, or `release-pipeline`.

Example:

~~~bash
kubectl apply --server-side --field-manager=gitops-controller -f deployment.yaml
~~~

If another manager currently owns a field and a client attempts to set a conflicting value, SSA can return a conflict error. This surfaces cases where multiple systems manage the same field.

### Resolving Field Conflicts

When a conflict occurs:

1. Identify the exact contested field.
2. Inspect `managedFields` to see which manager currently owns the field.
3. Determine which system should be the owner per the ownership matrix.
4. Adjust manifests or controller config so only the owner writes that field.
5. Use force ownership only when intentionally transferring ownership after evaluating impact.

`--force-conflicts` forces a takeover of field ownership. Using it indiscriminately can strip ownership from another controller and cause drift or reconciliation loops. It is not a default fix for apply errors.

### `managedFields` Is Not an Authorization Mechanism

`managedFields` tracks field ownership for Server-Side Apply; it does not replace RBAC. Any client permitted to update objects must still be governed by authorization, admission, and policies. Nor is a field manager name an authenticated identity.

## 6. Example Conflict Between GitOps and HPA

Suppose GitOps stores a Deployment with:

~~~yaml
spec:
  replicas: 3
~~~

HPA monitors CPU and scales replicas up to 8. HPA updates the Deployment's scale subresource. On the next sync cycle, GitOps re-applies `replicas=3`. Pod counts bounce up and down, even though both HPA and GitOps report healthy reconciliations.

### How to Separate Ownership

When HPA owns the replica count:

- GitOps manages image, Pod template, labels, probes, resources, and other configuration fields.
- HPA manages runtime replica counts via the scale subresource.
- GitOps manifests omit fixed `replicas` values once ownership is handed over.
- GitOps tooling is configured not to revert replica drift in ways that conflict with HPA.
- Changes to HPA min/max bounds or metric targets flow through the platform/GitOps-managed config source.

Example HPA:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

When transferring ownership, check whether the GitOps tool retains old values in last-applied state or drift policies. Confirm afterward that HPA adjusts replicas freely and GitOps sync cycles do not reset them.

### Do Not Let Two Autoscalers Manage the Same Scale Target

Avoid configuring both HPA and another custom autoscaler to modify the scale subresource of the same Deployment without explicit coordination. If multiple scaling signals are required, combine them inside a single authoritative controller or autoscaling policy.

## 7. Locks, Leases, and Leader Election

Optimistic concurrency fits when conflicts are infrequent. When an operation requires exclusivity over a time window, locks or leases can be used.

### Pessimistic Locking

Pessimistic locking acquires exclusive access before performing work. For example, a database can use row locks:

~~~sql
BEGIN;

SELECT resource_id, state
FROM shared_resource
WHERE resource_id = :resource_id
FOR UPDATE;

-- Validate current state and apply the change.
UPDATE shared_resource
SET state = :new_state
WHERE resource_id = :resource_id;

COMMIT;
~~~

Transactions hold locks until commit or rollback. Keep transactions short to prevent long lock waits, deadlocks, and reduced throughput. Never open a transaction and wait on slow network calls or human input.

### Distributed Locks and Leases

When processes run across multiple nodes or clusters, locks must reside in a shared store with consistent semantics. Leases carry a duration: the holder must renew periodically; if it fails to renew before expiration, another holder can acquire the lease.

Leases are useful for controller leader election. Kubernetes provides the `Lease` resource in the `coordination.k8s.io` API group; many components use Leases to elect one leader among replicas.

~~~yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: workflow-controller-leader
  namespace: platform-system
spec:
  holderIdentity: controller-pod-a
  leaseDurationSeconds: 30
  acquireTime: "2026-12-02T10:00:00Z"
  renewTime: "2026-12-02T10:00:20Z"
  leaseTransitions: 4
~~~

This structural example illustrates Lease fields; in practice, use Kubernetes' standard leader-election libraries rather than implementing acquire/renew manually via YAML writes.

### Leases Do Not Automatically Protect External Side Effects

A process can pause longer than the lease duration, lose connectivity to the API server, yet continue executing. Another process acquires the lease and becomes leader; the stalled old process then resumes and attempts to write to a database or cloud API.

Thus, a lease only coordinates holders over time and cannot by itself stop a stale holder from performing side effects after losing leadership. For critical resources, add fencing tokens or conditional writes at the destination system itself.

### Fencing Tokens

A fencing token is a monotonically increasing number issued by an authoritative coordinator upon each lock/lease acquisition. The target system records the highest accepted token and rejects operations carrying older tokens.

Example:

1. Worker A receives token `41`.
2. A pauses; its lease expires.
3. Worker B receives token `42` and writes successfully.
4. A resumes and sends a write with token `41`.
5. The target resource rejects token `41` because it already accepted `42`.

Crucially, fencing only works if the target resource checks the token on every write. Generating a token on the client without validating it at the storage layer does not stop stale writers.

### Leader Election Does Not Replace Idempotency

Leader election minimizes the number of replicas actively running a task. However, failovers, retries, network partitions, or crashes after side effects can still cause tasks to execute more than once. Operations still require idempotency or deduplication even with a single intended leader.

## 8. Idempotency and Handling Duplicate Operations

In distributed systems, a timeout does not prove an operation failed. A client may send a request, the server commits the data, and the response is lost. On retry, the server receives the same operation a second time.

### Idempotency Keys

The client generates a unique key for a business intent and sends that key across every retry. The server stores the result keyed by that identifier with a unique constraint or equivalent mechanism.

Example table:

~~~sql
CREATE TABLE idempotency_record (
    idempotency_key TEXT PRIMARY KEY,
    request_hash TEXT NOT NULL,
    response_body JSONB,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Processing flow:

1. Receive the request and idempotency key.
2. Atomically look up or insert a record for the key.
3. If the key is already completed with the same request, return the stored response.
4. If the key is reused with a different payload, reject with a conflict error.
5. If the key is currently in progress, return an appropriate status or instruct the client to retry later.
6. Commit the side effect and result within a recoverable transaction or workflow.

Never store idempotency keys solely in a single Pod's RAM; retries can land on a different Pod or after a Pod restarts.

### Distinguishing Idempotency from Deduplication

- Idempotency ensures repeating the same intent does not alter the outcome unexpectedly.
- Deduplication detects and skips already-processed messages or events.

Both mechanisms often work together. Consumers can record event IDs under a unique constraint before applying side effects.

### Never Assume Exactly-Once Delivery

Distributed queues and workflows usually provide at-least-once delivery or replay after failures. Design consumers to be idempotent, track event IDs, and save checkpoints only after side effects commit. Exactly-once guarantees inside a single system do not automatically extend across multiple databases, brokers, and external APIs.

## 9. Transactions, Outbox, and Sagas

When multiple automations modify business data, transactions preserve invariants within a single database.

### Single-Resource Transactions

When updating multiple tables in the same database, wrap atomic updates into a single transaction. Use unique constraints, foreign keys, and `CHECK` constraints to protect invariants even under concurrent writes.

### Transactional Outbox

A service often needs to update a database and emit an event. If the database commits yet publishing fails, systems diverge. If the event publishes first and the database rolls back, consumers receive events for changes that never occurred.

The transactional outbox pattern writes both business state and the outbox event in the same transaction:

~~~mermaid
flowchart TD
    A["Business request"] --> B["Database transaction"]
    B --> C["Update business row"]
    B --> D["Insert outbox event"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Message broker"]
    G --> H["Idempotent consumer"]
~~~

The publisher may resend an event if it crashes after publishing but before marking the outbox row sent. Consumers must deduplicate by event ID or perform idempotent operations.

### Sagas Across Multiple Systems

When a workflow spans multiple services or external systems, a single shared ACID transaction is usually infeasible. A Saga breaks work into independently committed steps paired with compensating actions if a downstream step fails.

Example order flow:

1. Create order in `Pending` state.
2. Reserve inventory.
3. Authorize payment.
4. Transition order to `Confirmed`.
5. If payment fails, release inventory and transition order to `Failed`.

Each step requires an idempotency key, recoverable workflow state, timeouts, and retry policies. Compensation is not a perfect physical rollback; it is a forward business action that restores the system to an acceptable state.

## 10. Coordinating CI/CD, GitOps, Operators, and Terraform

A platform may use multiple tools managing resources across layers. Clarify sources of truth and prevent two systems from managing the same field or external object.

| System | Appropriate Responsibility | Conflicts to Avoid |
|---|---|---|
| CI build pipeline | Build, test, sign, and publish immutable images | Multiple pipelines overwriting the same mutable tag |
| Release pipeline | Select image digest and initiate release | Directly writing fields owned by HPA/Operators |
| GitOps | Reviewed desired state in repository | Drift correction overwriting runtime-owned fields |
| HPA | Metric-driven replica counts | Competing with manifests declaring fixed replicas |
| Operator | Manage domain resources and child resources | Another Operator modifying the same child fields |
| Terraform | Cloud infrastructure via state and plan | An Operator also managing the same cloud resource |
| Human operator | Audited break-glass actions | Manual edits unexpectedly reverted by GitOps |

### Immutable Artifacts

Build an image once and promote the exact same digest across environments. Never let multiple pipelines overwrite shared mutable tags like `latest` or `stable` while Deployments reference those tags. Immutable digests identify the exact deployed artifact.

### Serializing Releases by Environment or Resource

If two releases alter a database schema or shared cluster concurrently, pipelines can use concurrency groups/locks keyed by scopes like `production/orders-api` or `production/database-migration`. Locks must be narrowly scoped and released if a job is canceled.

Do not lock the entire pipeline when only a database migration needs serialization; overly broad locks throttle throughput and create unnecessary queues.

### Terraform and Operators

Avoid letting Terraform and a Kubernetes Operator manage the same external resource. For instance, if an Operator owns a cloud database declared via a Custom Resource, Terraform should not concurrently manage the same database attributes in its own state.

If sharing is unavoidable, define strict field/resource boundaries, import state properly, and document ownership handoffs. Drift detection must distinguish intentional edits by the authorized owner from unauthorized changes.

## 11. Selecting the Right Coordination Mechanism

Not every contention problem needs a distributed lock. Choose mechanisms matching resource characteristics and contention levels.

| Scenario | Appropriate Mechanism | Rationale |
|---|---|---|
| Two clients rarely update the same object | Optimistic concurrency / `resourceVersion` | Avoids lock overhead when conflicts are rare |
| A field has a clear owner | Single-writer + Server-Side Apply | Detects managers competing for ownership |
| A controller needs a single leader | Kubernetes `Lease` / leader election | Elects one coordinating replica |
| Updating multiple rows in one database | Transactions and row locks | Protects invariants within one database |
| Multiple workers processing the same key | Partitioning or per-key lock + idempotency | Serializes at the right granularity |
| Requests may retry after timeout | Idempotency keys | Prevents duplicate side effects |
| A workflow updates multiple services | Outbox/Saga | Manages state across independent commits |
| Two systems manage the same cloud resource | Clarify ownership or transfer owner | Avoids drift and reconciliation loops |

### Optimistic or Pessimistic?

Prefer optimistic concurrency when conflicts are rare, operations are brief, and updates can be recomputed. Use locks when operations are long-lived or invariants cannot be protected via simple CAS/transactions. For distributed locks, handle lease expiration, stale holders, and fencing.

### Scoping Lock Keys Appropriately

Overly broad locks make unrelated resources block each other. Overly narrow locks fail to protect required invariants. Examples:

- `cluster/prod-a` locks all changes across the cluster—usually too broad.
- `namespace/shop/deployment/orders-api` serializes only releases for that Deployment.
- `database/orders/schema-migration` serializes schema migrations on the `orders` database.
- `customer/12345` serializes operations on a specific aggregate.

Keys must be stable, clearly namespaced, and used consistently by every participating writer.

## 12. Handling Conflicts, Retries, and Mid-Flight Failures

When a workflow fails, determine where it stopped and whether side effects already occurred.

### Handling Matrix

| Outcome | Action |
|---|---|
| `409 Conflict` from Kubernetes API | Re-read object, identify field owners, recompute change, and retry with limits |
| SSA field ownership conflict | Identify owner; fix field boundaries or intentionally transfer ownership |
| Lock currently held | Wait with timeout, report holder status, and retry with backoff |
| Lease expired | Halt old holder's side effects; validate fencing token at destination resource |
| Timeout after sending request | Query idempotency key/state before resending |
| Duplicate event | Deduplicate via event ID or unique constraint |
| Saga step fails | Retry per policy or run defined compensation |
| Controller continuously reconciling | Check ownership, desired state, and `spec`/`status` differences |

### Exponential Backoff and Jitter

When multiple workers retry immediately in lockstep, they can create traffic spikes against the API server or database. Exponential backoff increases wait intervals gradually; jitter adds randomness so workers spread out retries.

Retries must include:

- A maximum attempt count or deadline.
- Classification between transient and permanent errors.
- No retries on validation/authorization errors that cannot self-resolve.
- Idempotency for any side-effecting operations.
- Logs/metrics for retry counts and causes.

### Crashes After Side Effects

A worker may commit to a database and crash before recording a checkpoint. The next run sees unfinished work and may re-execute. Place side effects and checkpoints inside the same transaction when using the same database; otherwise use idempotency keys, outbox tables, or reconcilable workflow state.

## 13. Avoiding Deadlocks and Stuck Locks

Locks reduce concurrency and can cause deadlocks if multiple actors acquire multiple locks in different orders.

Preventive measures:

- Always acquire multiple locks in a consistent order.
- Keep critical sections short.
- Never make slow network API calls while holding a database transaction lock.
- Enforce timeouts on lock waits and transactions.
- Monitor lock holders, hold durations, and wait queues.
- Use expiring leases for distributed processes, paired with fencing if stale holders could write.
- Provide cleanup procedures when jobs are canceled or nodes die.

Do not manually delete a lock record simply because it looks old. First verify the holder has stopped and lease/expiration mechanics are functioning properly. Deleting an active lock can allow two concurrent writers.

## 14. Observing and Diagnosing Contention

To spot competing automations, monitor both the control plane and workflows.

### Kubernetes Signals

- API `409 Conflict` error rates by resource, verb, and client.
- SSA field ownership conflicts.
- Abnormal churn in `managedFields`.
- Deployment `generation` and `observedGeneration` failing to converge.
- Replica counts oscillating between values.
- Rising controller reconciliation errors/retries.
- Lease holder flapping or renewal failures.
- Events showing repeated patches/updates or resources repeatedly created/deleted.

### Workflow Signals

- Lock wait duration and lock hold duration.
- Acquire/renew/release failure counts.
- Stale fencing token rejections.
- Idempotency hits, duplicate events, and request replays.
- Outbox backlog, consumer lag, and retry counts.
- Saga compensation counts.
- GitOps drift-correction counts on the same field.

### Correlated Logging

Every workflow should log:

- `workflow_id` or `run_id`.
- Normalized `resource_key`.
- `actor`/field manager.
- `operation` and modified fields.
- Prior/new `resourceVersion` when applicable.
- Lock/lease owner and fencing token if used.
- Non-sensitive or tokenized idempotency key.
- Outcome, retry count, and error code.

Never log credentials or full sensitive payloads to debug conflicts. Use controlled resource IDs and field paths.

## 15. Testing Concurrent Automation Behavior

Do not test controllers only in isolation. Test how they behave when running concurrently against shared resources or events.

### Concurrent Update Test

1. Create an object with a known initial state.
2. Have two clients read the same `resourceVersion`.
3. Submit competing updates with different changes.
4. Verify one succeeds while the other receives a conflict or merges per API semantics.
5. Have the failing client re-read, recompute, and retry.
6. Verify final invariants remain intact.

### Ownership Test

- Run GitOps sync while HPA scales.
- Verify GitOps does not reset replicas.
- Modify an Operator-owned field from another client.
- Verify SSA detects a field conflict or policy rejects the edit.
- Verify controller-owned `status` is not overwritten by other workflows.

### Lease and Fencing Test

- Let leader A acquire the lease and token N.
- Pause A past the lease duration.
- Let leader B acquire the lease and token N+1.
- Have B perform a write.
- Resume A and attempt a write with token N.
- Verify the target resource rejects A's stale operation.

### Idempotency and Outbox Test

- Send the same request repeatedly with the same idempotency key.
- Crash a worker after its side effect but before writing its checkpoint.
- Replay the same event from the broker.
- Verify only one business effect occurs and the consumer recovers cleanly.

### Controlled Fault Injection

Test API server timeouts, network partitions, worker restarts, lock holder crashes, Lease renewal failures, and database failovers in test environments. Define blast radius, deadlines, stop conditions, and recovery steps beforehand. Never induce contention or kill leaders arbitrarily in production.

## 16. Runbook When Detecting Resource Oscillation

Suppose `orders-api` replicas continuously bounce between 3 and 8.

1. Record timestamps, resource name, namespace, and oscillating values.
2. Inspect the Deployment, HPA, and recent update events around those timestamps.
3. Identify which automations are writing `spec.replicas`: GitOps, HPA, CI/CD, or operational scripts.
4. Check whether the GitOps source declares a static `replicas` field.
5. Check HPA targets, desired replicas, and metrics.
6. Inspect `managedFields` and relevant managers if using SSA.
7. Designate one owner for the replica field; update manifests or drift policies.
8. Sync once intentionally and observe across multiple reconciliation cycles.
9. Verify replica counts converge, Service endpoints stabilize, and service SLIs remain healthy.
10. Document the ownership matrix to prevent recurrence.

Observation commands:

~~~bash
kubectl get deployment orders-api -n shop -o yaml
kubectl get hpa orders-api -n shop -o yaml
kubectl describe hpa orders-api -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
kubectl rollout status deployment/orders-api -n shop --timeout=180s
~~~

When suspecting field ownership conflicts, inspect `metadata.managedFields` in the object output to identify the active managers. Do not use force ownership before confirming which system should retain ownership.

## 17. Common Misconceptions

**"If two controllers edit one object, Kubernetes automatically merges everything."** The API server has distinct semantics for update, patch, and apply. Two reconciliation loops can overwrite the same field or cause persistent drift.

**"`resourceVersion` is a sequence number clients can increment."** It is an opaque token managed by the API server. Clients must never fabricate or interpret it as an integer.

**"On `409 Conflict`, just resend the old payload."** A payload built from stale state can overwrite newer updates. Re-read, recompute, and validate invariants.

**"`managedFields` controls who is allowed to update."** `managedFields` tracks Server-Side Apply field ownership; it does not replace RBAC or admission control.

**"`--force-conflicts` is the fix for SSA conflicts."** Forcing steals field ownership from another manager and can trigger unintended changes. Determine the rightful owner first.

**"Having a Lease guarantees two leaders can never write."** An old holder can continue running after its lease expires. Target resources need fencing or conditional writes to block stale operations.

**"Leader election guarantees a task runs only once."** Failovers and retries can still re-execute tasks. Side effects must be idempotent or deduplicated.

**"Retries make workflows self-healing."** Unbounded retries amplify load and hide ownership conflicts. Use limits, backoff, error classification, and telemetry.

**"Exactly-once delivery eliminates all duplicates."** Exactly-once within a single broker or transaction does not automatically guarantee end-to-end exactly-once across multiple systems. Use idempotency and appropriate transaction boundaries.

## 18. Coordination Workflow Design Checklist

| Question | Required Safeguard |
|---|---|
| Which resources are shared? | Clear resource keys and scopes |
| Who is the owner? | Resource/field ownership matrix and source of truth |
| Are multiple writers touching the same field? | Single writer or explicit conflict mechanism |
| How are competing updates detected? | `resourceVersion`/CAS/SSA or transactions |
| Is exclusivity needed for a duration? | Lock/Lease with timeouts, expiry, and fencing where needed |
| Can retries cause duplicate side effects? | Idempotency keys, deduplication, or outbox |
| What if the workflow crashes mid-way? | Checkpoints, transaction boundaries, and compensation |
| Can contention be observed? | Conflict/retry/lock/leader metrics and correlated logs |
| Is concurrency tested? | Concurrent updates, stale leaders, replays, and controller overlaps |
| Who handles break-glass? | Audited override procedure returning ownership to the canonical source |

## 19. Self-Check

1. Why can GitOps and HPA cause replica counts to oscillate even when both reconcile successfully?
2. Distinguish desired state, observed state, and `status` in a controller.
3. How does `resourceVersion` detect competing updates?
4. Upon receiving `409 Conflict`, why must you re-read and recompute the change?
5. What does Server-Side Apply use `managedFields` for, and how does it differ from RBAC?
6. Why does a Lease not automatically stop an old leader from writing after expiration?
7. Where must a fencing token be validated to be effective?
8. Distinguish idempotency keys, deduplication, and leader election.
9. How does the transactional outbox pattern solve non-atomic database commits and event publishing?
10. Design an ownership matrix for a Deployment managed by GitOps and autoscaled by HPA.

Controlling multiple automated systems acting on the same resource starts with defining resource- and field-level ownership. Combining single-writer rules, optimistic concurrency, Server-Side Apply, locks/Leases with fencing when required, idempotency, transactions/outbox, and observability ensures coordinating workflows remain predictable, recover cleanly from failures, and converge to the desired state.
