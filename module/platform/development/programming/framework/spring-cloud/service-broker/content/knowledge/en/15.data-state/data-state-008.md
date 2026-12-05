# Periodic State Reconciliation and Detecting Resource Drift

Spring Cloud Service Broker stores service instance, binding, and operation states in the broker's database, while actual resources are created and managed in backing systems such as Cloud Foundry, Kubernetes, or a cloud service. Over time, the two sides can diverge. For example, the broker records an instance as provisioned but the Pod or database was manually deleted; the broker records deprovision as succeeded but a volume still remains; or a worker created the resource and stopped before updating the database.

Periodic state reconciliation is the process of comparing the broker's desired state with the observed state from the provider, detecting discrepancies, and acting according to safe policies. This process helps uncover orphaned resources, stuck operations, instances missing underlying resources, and invalid bindings. It complements request handling and retries; it does not replace OSB API operations or idempotency mechanisms.

## 1. Why can broker and provider states drift apart?

An OSB action typically updates multiple systems: the broker database, queue, workers, and the provider's control plane. No single distributed transaction wraps all components. Therefore, failures can occur between any two steps.

Common scenarios:

- The broker saved the service instance and dispatched a provision command, but the worker stopped before calling the provider.
- The provider created the database or Kubernetes workload successfully, but the broker timed out before saving the external resource ID.
- An operator deleted a Pod, database, or volume directly on the provider without notifying the broker.
- The provider self-healed or replaced a resource, changing the external resource ID or observed attributes.
- Deprovision was marked succeeded in the broker, but a dependent resource such as a snapshot, IP, or volume still remains.
- An operation stays in `RUNNING` or `RETRY_WAIT` too long because a worker lost its lease, the queue lost a message, or the provider repeatedly errored.
- A binding record remains `READY`, while the principal or credentials on the provider were revoked.
- A resource was created outside the broker yet bears labels or metadata making it look broker-managed.

Some discrepancies are temporary and valid. For example, Kubernetes takes time for the scheduler to place a Pod, attach a volume, or update controller status. If reconciliation runs too early and treats intermediate states as errors, the broker might create duplicate resources or delete resources currently being processed by the provider. Hence, reconciliation must understand each provider's lifecycle and eventual consistency latency.

## 2. Desired state and observed state

Reconciliation must distinguish two types of state:

- **Desired state** is the state the broker wants according to accepted business records. For example, the service instance is `READY`, plan is `standard`, and two bindings are active.
- **Observed state** is the state the broker reads from the provider at inspection time. For example, the database still exists, the Pod is Ready, the principal can log in, or the volume is attached.

The two states do not necessarily match at every instant. While an operation is running, observed state may reflect only partial progress. Reconciliation must compare both the operation state and the elapsed time since the last change.

Model examples:

| Component | Desired state in broker | Observed state at provider |
|---|---|---|
| Service instance | `READY`, external ID `db-781` | Database `db-781` is running |
| Service instance | `DEPROVISIONED` | Database `db-781` still exists |
| Service instance | `READY`, external ID `db-781` | Database not found |
| Binding | `READY`, principal `app_42` | Principal `app_42` has been deleted |
| Operation | `SUCCEEDED` | Provider operation is still `RUNNING` or resource has not reached target |
| Operation | `RUNNING` | Resource reached final state, but broker has not committed result |

The broker database is the source of truth for business intent and service instance ownership; the provider is the source of truth for physical resource existence and state. Do not treat one side as always right in every situation. When the two sides disagree, the broker must determine the root cause and apply handling rules rather than blindly overwriting one side.

## 3. Types of drift to detect

Drift (state divergence) can be classified into categories to pick appropriate actions:

| Drift type | Example | Severity and handling direction |
|---|---|---|
| Missing resource | Broker says `READY`, provider cannot find database | Verify account/region and latest operation; then mark needing recovery or failed |
| Orphan resource | Broker says `DEPROVISIONED` or has no instance, provider still has database | Check ownership and deletion intent; clean up if resource definitely belongs to broker |
| Configuration drift | Plan requires 4 replicas, but provider only has 2 | Compare managed attributes; repair or alert per policy |
| Binding drift | Binding `READY`, but user/route registration is gone | Recreate, mark binding failed, or require rotation per policy |
| Operation drift | Broker operation `SUCCEEDED`, but provider has not finished | Investigate and reconcile; do not trust a lone success flag |
| Identity drift | External resource ID no longer matches label/owner metadata | Pause automatic repairs; verify ownership and mapping |
| Stale operation | Operation in `RUNNING` longer than deadline | Check worker lease, provider operation, and side effects before retrying |

Distinguish real drift from converging states. A Pod still `Pending` a few seconds after provision is not necessarily drift. A Pod still `Pending` past the timeout while the operation has exhausted its retry budget is a sign requiring investigation.

## 4. Data sources and resource identifiers

To reconcile accurately, the broker must store enough information to locate the exact resource on the provider. Do not store only a display name or platform service instance ID and infer the resource by naming convention.

A service instance record should include fields such as:

| Field | Purpose |
|---|---|
| `platform_instance_id` | Platform scope that created the instance |
| `service_instance_id` | Instance ID sent by the platform |
| `service_id`, `plan_id`, `plan_revision` | Service definition and applied configuration |
| `provider_type` | Provider type, e.g., Kubernetes or database service |
| `provider_account_ref` | Reference to account, cluster, project, or tenant |
| `provider_resource_id` | Actual resource ID at the provider |
| `provider_resource_name` | Resource name if needed for lookup |
| `desired_state` | Broker's intended business state |
| `last_observed_state` | Most recently observed provider state |
| `last_reconciled_at` | Timestamp of most recent successful reconciliation |
| `version` | Record version to detect concurrent updates |

Broker-created resources should carry ownership metadata or tags on the provider if the platform supports them. For example, Kubernetes labels can contain a broker ID, normalized platform instance ID, service instance ID, or a non-sensitive ownership code. Avoid placing secrets or personal data into labels because labels can be broadly visible.

When looking up resources, prefer the stored external resource ID. If the ID was lost due to a crash, use ownership metadata or the idempotency key to find it again. Do not search solely by user-supplied name, because names can collide or be reused.

## 5. Periodic reconciliation architecture

A system can split reconciliation into components:

1. **Scheduler:** triggers reconciliation cycles by schedule or event.
2. **Candidate selector:** picks instances, bindings, or operations due for inspection.
3. **Reconciliation coordinator:** claims each candidate, determines the provider adapter and inspection policy.
4. **Provider adapter:** reads actual state from Cloud Foundry, Kubernetes, or vendor APIs.
5. **Drift classifier:** compares desired/observed state and classifies discrepancies.
6. **Remediation handler:** auto-repairs permitted discrepancies or raises alerts/tickets for cases requiring operators.
7. **Audit and metrics:** stores outcomes, attempt counts, timing, and drift types.

```mermaid
flowchart TD
    A[Scheduler / Trigger] --> B[Select due candidates]
    B --> C[Claim candidate with lease]
    C --> D[Load desired state]
    D --> E[Query provider observed state]
    E --> F{Operation still active or within grace period?}
    F -- Yes --> G[Record observation and defer]
    F -- No --> H[Classify drift]
    H --> I{Safe automatic remediation?}
    I -- Yes --> J[Apply idempotent repair]
    I -- No --> K[Create alert / manual review]
    J --> L[Verify provider state]
    L --> M[Persist result and audit]
    G --> M
    K --> M
```

The scheduler should not execute every provider call in one long loop. It should emit candidates or messages for workers to process in batches, bounding concurrency and allowing independent retries. That way, one slow provider does not stall the entire reconciliation cycle.

## 6. Selecting resources to reconcile

It is not necessary to inspect every resource on every cycle. Candidates can be selected based on:

- Instances or bindings past due since their last reconciliation.
- Operations in `RUNNING`, `RETRY_WAIT`, or `ACCEPTED` exceeding a time threshold.
- Resources that recently experienced provider errors or retries.
- Instances with recent plan, parameter, or binding changes.
- Critical resources requiring more frequent checks per SLA.
- Provider events indicating a resource changed or was deleted.

A common strategy combines scheduled checks with event-driven reconciliation. Events catch drift faster; periodic scans catch missed events or out-of-band state changes.

The candidate selector should paginate using stable keys, such as `next_reconcile_at` and the primary key. Never load the entire instance table into memory. Once a candidate is chosen, a worker must claim it using a lease or optimistic locking to avoid two workers reconciling and repairing the same resource simultaneously.

Example candidate selection query:

```sql
SELECT platform_instance_id,
       service_instance_id,
       provider_resource_id,
       desired_state,
       version
FROM service_instance
WHERE next_reconcile_at <= CURRENT_TIMESTAMP
  AND state IN ('READY', 'DEPROVISIONING', 'RECONCILIATION_REQUIRED')
ORDER BY next_reconcile_at, platform_instance_id, service_instance_id
FETCH FIRST 100 ROWS ONLY;
```

This is illustrative SQL; pagination syntax and locking depend on the database. On large systems, use `FOR UPDATE SKIP LOCKED`, a lease column, or a queue to distribute candidates across multiple workers.

## 7. Distinguishing running operations from real drift

One of the most important rules is never to repair a resource while a valid operation controls it. For instance, a worker is scaling a Kubernetes Deployment from 2 to 4 replicas; for a few seconds, the observed replica count remains 2. If reconciliation automatically scales again or overwrites the target, conflicts can arise.

Before classifying drift, check:

1. Is a mutating operation currently active on the instance?
2. Does the operation still hold a valid lease or await retry?
3. Did the provider return its own operation ID, and is that operation still running?
4. Has the time since the last change exceeded the grace period?
5. Does the provider have documented intermediate states or eventual consistency?

If an operation is still active, reconciliation typically just records the observed state and schedules another check. If the operation is terminal yet observed state still differs from desired state, a drift finding can be raised. If the operation lost its lease or state is unknown, move the instance to `RECONCILIATION_REQUIRED` before permitting any new mutations.

The grace period should depend on resource type. A small database may be ready quickly; a large cluster or volume may take several minutes. Do not use a single global duration for all providers and plans.

## 8. Classifying and handling drift safely

Not all drift should be auto-repaired. Policies are needed per resource type and per discrepancy type.

| Drift | Auto-repairable? | Suggested action |
|---|---|---|
| Provider resource exists, broker state `READY`, observed attributes consistent | No need | Update `last_observed_state` and reconciliation timestamp |
| Provider resource temporarily does not reflect new config during active operation | Not yet | Defer to next inspection |
| Resource missing while broker state is `READY` | Usually do not reprovision immediately | Verify manual deletion vs provider outage; alert or run approved recovery |
| Orphan resource with clear ownership marker and completed deletion intent | Possible | Clean up per retention policy and verify no valid owner exists |
| Binding principal missing while service instance is active | Policy-dependent | Recreate the exact principal per binding key or mark binding needing rotation |
| Plan/configuration differs from desired state | Depends on change type | Apply idempotent repair if policy allows; otherwise alert |
| External resource ID does not match ownership | No | Quarantine finding and require manual inspection |
| Broker operation terminal but provider operation still running | Do not auto-mark complete | Synchronize operation state or open investigation |

Automated actions should have clear boundaries:

- **Observe only:** simply record and emit alerts.
- **Safe repair:** fix discrepancies recoverable without data loss, such as re-adding a missing management label after verifying ownership.
- **Retry operation:** resume an already-accepted idempotent operation.
- **Compensate:** clean up partial side effects according to a predefined plan.
- **Manual remediation:** require an operator decision when repair could lose data or violate the contract.

Do not automatically recreate a missing database solely because desired state says `READY`; that action could create an empty database and mislead users into thinking old data was recovered. Critical data requires backups/restores or explicit recovery procedures.

## 9. Implementing with Spring Scheduling and workers

In Spring, `@Scheduled` can trigger candidate selection. The scheduler should stay lightweight: only create batches or publish events. Provider calls and repairs run in dedicated workers to bound concurrency and avoid tying up scheduler threads.

Scheduler example:

```java
@Component
public class ReconciliationScheduler {

    private final ReconciliationDispatcher dispatcher;

    public ReconciliationScheduler(ReconciliationDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @Scheduled(fixedDelayString = "${broker.reconciliation.scan-delay:60000}")
    public void dispatchDueCandidates() {
        dispatcher.dispatchNextBatch();
    }
}
```

`fixedDelay` measures time from when the previous run finishes to when the next begins on the same scheduler. In multi-replica deployments, `@Scheduled` runs on every replica unless distributed coordination/leader election is configured. Therefore, candidate claims and leases must be protected in the database or queue; never assume only one scheduler exists.

### 9.1. Provider adapter

Define a common interface so reconciliation does not depend directly on a Kubernetes client or a single vendor's API:

```java
public interface ProviderResourceInspector {

    ObservedResource inspect(ProviderResourceReference reference);

    RepairResult repair(RepairCommand command);
}
```

`ProviderResourceReference` contains provider type, account/cluster reference, and external resource ID. Each adapter translates provider responses into a unified observed state model. Do not embed tokens or secrets in the reference; adapters obtain credentials from the secret manager by account reference.

### 9.2. Comparing desired and observed state

A drift classification service can accept two snapshots:

```java
public record ReconciliationSnapshot(
        String serviceInstanceId,
        DesiredResource desired,
        ObservedResource observed,
        boolean mutationInProgress,
        Instant lastMutationAt
) {}

public interface DriftClassifier {
    DriftFinding classify(ReconciliationSnapshot snapshot);
}
```

The classifier should not call providers or modify the database directly. It only determines drift type and safety level. The remediation handler receives the finding and acts according to policy.

### 9.3. Processing a candidate

Illustrative pseudocode:

```java
@Service
public class ReconciliationWorker {

    private final ReconciliationRepository repository;
    private final ProviderResourceInspector inspector;
    private final DriftClassifier classifier;
    private final RemediationPolicy remediationPolicy;

    public void reconcile(ReconciliationCandidate candidate) {
        ClaimedCandidate claimed = repository.claim(candidate.id());
        if (claimed == null) {
            return;
        }

        try {
            if (claimed.hasActiveMutation()) {
                repository.defer(claimed.id(), "mutation-in-progress");
                return;
            }

            ObservedResource observed = inspector.inspect(
                    claimed.providerReference());
            DriftFinding finding = classifier.classify(
                    claimed.toSnapshot(observed));

            if (remediationPolicy.isAutomaticRepairAllowed(finding)) {
                remediationPolicy.repair(finding);
                repository.verifyAndComplete(claimed.id());
            } else {
                repository.recordFindingAndDefer(claimed.id(), finding);
            }
        } finally {
            repository.releaseLeaseIfOwned(claimed.id(), claimed.leaseToken());
        }
    }
}
```

This is an architectural example; add exception handling, transactions, timeouts, and retries per provider. When `repair` has side effects, it must be idempotent and have its own operation record. Never hold a database transaction open while calling a slow provider API.

## 10. Reconciling Kubernetes and Cloud Foundry

### 10.1. Kubernetes

For Kubernetes, observed state can be fetched from the API server:

- Deployment: desired replicas, available replicas, generation, and observed generation.
- Pod: phase, readiness condition, restart count, and owner references.
- PersistentVolumeClaim: phase, capacity, storage class, and volume binding.
- Service/Ingress/Gateway: selector, endpoints, listener, or route status.
- Secret: existence and metadata; do not read or log secret values unnecessarily.

For example, the broker expects a Deployment with 3 replicas. The API server returns `spec.replicas=3` but `status.availableReplicas=2`. This may be a converging state if a rollout just began. Classify drift only after the grace period and when no operation is active. If the Deployment was completely deleted while the broker instance remains `READY`, check owner metadata, namespace, and cluster before deciding on recovery.

When cleaning up orphan resources, use ownership labels and stored external IDs. Never delete every resource in a namespace merely because its name resembles a service instance. Kubernetes controllers can recreate Pods automatically; observe higher-level resources like Deployments or StatefulSets rather than treating each Pod as independent if the broker does not own Pods directly.

### 10.2. Cloud Foundry

For Cloud Foundry, observed state can include service instances, service bindings, route service registrations, and operation status exposed by the platform/provider. The broker should reconcile service instance/binding GUIDs with stored data alongside organization/space context when relevant.

If the broker integrates with a service provider behind Cloud Foundry, distinguish the service instance state in Cloud Foundry from the backend resource managed by the broker. A service instance may exist in the platform while the backing database was deleted; conversely, the backend may still hold a resource after the platform deleted the service instance. Reconciliation should inspect both layers if the broker has the permissions and APIs to do so.

Exact APIs, permissions, and observable fields depend on the Cloud Foundry version and service provider. Adapters should normalize them into a common observed state instead of letting business logic depend directly on platform-specific responses.

## 11. Reconciling bindings and operations

Reconciliation does not check only service instances. Bindings and operations can also drift.

### 11.1. Binding drift

For example, the broker stores a `READY` binding with provider principal `orders_app_42`, yet that principal was deleted or its credentials expired. The broker can:

- Mark the binding `RECONCILIATION_REQUIRED`.
- Check whether the binding is still used by the platform.
- Recreate the principal if policy allows and the original credentials contract can be preserved.
- If credentials must change, coordinate rotation with the platform; never silently swap passwords during GET binding.
- Record a finding for operations to handle if safe recovery is impossible.

For route bindings, verify that the route registration or intermediate endpoint still exists. Do not generate a new route service URL while the platform still uses the old URL unless there is an explicit update procedure.

### 11.2. Operation drift

Broker operations stuck in `RUNNING` too long must be checked against worker leases, queues, and provider operations. An operation may have finished on the provider before the broker wrote `SUCCEEDED`. Reconciliation can then confirm the result and commit state if the operation/version is still valid.

Conversely, a broker operation marked `SUCCEEDED` while the provider has not reached final state is a serious sign. Do not merely edit the broker database to match a failing provider. Identify where the action was falsely confirmed, then resume the operation, compensate, or transition to a state requiring intervention.

## 12. Concurrency, leases, and safety during repair

Reconciliation can run concurrently with provision, update, or deprovision. Every candidate must be claimed atomically via lease or optimistic locking. Before repairing, the worker re-checks the instance version and active operations.

Principles:

- Never run remediation mutations while the instance has another active mutating operation.
- Leases are time-bounded and renewed while the worker continues working.
- Each claim carries a fencing token or generation so an old worker cannot commit after its lease expires.
- Remediation must have an idempotency key or state precondition before creating/deleting resources.
- Before destructive actions, verify ownership across multiple attributes such as provider account, external ID, and ownership marker.
- After remediation, re-read provider state to confirm the outcome; do not treat an HTTP 2xx API response as sole proof if the provider acts asynchronously.
- If the provider outcome is undetermined, keep reconciliation pending instead of releasing the lock and letting new mutations run immediately.

A finding may be created in one cycle and handled in the next. Storing findings separately from resource state helps prevent repeating identical alerts every minute without new information. You can build a fingerprint from resource ID, drift type, and desired version to deduplicate repeated findings.

## 13. Schedules, system load, and scalability

Reconciliation frequency is an operational decision. Running too often loads provider APIs and the database; running too rarely lets drift linger. Multiple schedules can be used:

- New or recently failed operations: re-check after a short interval with backoff.
- Healthy active instances: inspect on a longer cadence.
- Critical or high-SLA resources: shorter cadence per policy.
- Deprovisioned resources: check for orphans within the retention window before final cleanup.

To scale:

- Batch by provider account, cluster, region, or partition key.
- Enforce per-provider concurrency limits to avoid rate limits.
- Use pagination and incremental scans instead of listing all resources every run.
- Add jitter to schedules so all instances are not inspected at the same instant.
- Cache slowly changing metadata, but do not cache resource state too long.
- Use circuit breakers and backoff during provider outages; avoid creating an unbounded retry backlog.
- Monitor queue depth, candidate age, and reconciliation duration.

If the provider offers an API to list resources by tag, you can run two-way reconciliation: broker-to-provider to find missing resources and provider-to-broker to find orphan resources. When scanning provider-to-broker, verify the ownership marker before raising findings or cleaning up; never import unfamiliar resources into the broker database based on name alone.

## 14. Auditing, alerting, and metrics

Every reconciliation pass should produce a traceable result:

| Audit field | Meaning |
|---|---|
| `reconciliation_id` | Inspection run identifier |
| `resource_type` and `resource_id` | Resource type and ID |
| `platform_instance_id` | Platform scope |
| `desired_version` | Desired state version compared |
| `observed_at` | Timestamp when provider was read |
| `drift_type` | Category of discrepancy |
| `action` | `OBSERVE`, `RETRY`, `REPAIR`, `ALERT`, or `MANUAL` |
| `result` | Processing outcome |
| `provider_request_id` | Provider request ID if available |
| `started_at`, `finished_at` | Execution timestamps |

Useful metrics:

- Number of due candidates and reconciled candidates.
- Drift counts by type and severity.
- Remediation successes and failures.
- Age of unresolved findings.
- Number of stuck or overdue operations.
- Provider API latency, error rate, throttling, and circuit breaker state.
- Time from drift onset to detection and resolution.

Do not place high-cardinality service instance IDs, binding IDs, or operation IDs into metric labels. Use logs/traces for detailed identifiers and aggregate metrics by provider, resource type, drift type, and outcome. Never write secrets, credentials, or sensitive payloads into audit records.

## 15. Testing reconciliation

Tests should cover normal states, real drift, intermediate states, and mid-step failures:

1. Desired and observed states match; reconciliation updates only `last_reconciled_at`.
2. Provider has not converged while operation is active; worker defers and does not modify resources.
3. Provider resource is missing while broker says `READY`; raises finding and does not auto-reprovision database without a recovery policy.
4. Broker says `DEPROVISIONED` while provider resource exists; cleans up only after ownership and retention policy are verified.
5. Binding record is `READY` while provider principal does not exist; detects binding drift and handles per policy.
6. Broker operation `RUNNING` while provider operation succeeded; reconciliation commits result if version/fencing token remain valid.
7. Broker operation `SUCCEEDED` while provider has not reached desired state; raises alert and enters reconciliation.
8. Two workers select the same candidate; only one worker claims the lease.
9. Expired-lease stale worker cannot commit results after a new worker takes over.
10. Provider returns `429` or `503`; worker respects retry/backoff without exhausting resources.
11. Pagination is interrupted; next cycle resumes from a safe checkpoint without skipping candidates.
12. Provider API times out with unknown outcome; worker re-checks state before retrying side effects.
13. Ownership metadata mismatches; does not auto-delete the resource.
14. Remediation succeeds but verification does not yet see new state; finding stays pending until observation confirms.
15. Scheduler running on multiple replicas does not trigger duplicate mutations or exceed provider rate limits.

## 16. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating broker database as sole proof a resource exists | Misses resources deleted out-of-band | Read observed state from provider |
| Treating provider state as sole source of business truth | Loses broker intent, plan, and ownership | Compare desired state with observed state |
| Repairing immediately whenever two states differ | Duplicate create/delete during active operations | Check active operations and grace periods |
| Auto-recreating a missing resource | Can create an empty resource and lose old data | Require explicit recovery/restore policies |
| Deleting orphans based solely on resource name | Accidentally deletes another tenant's resource | Verify external ID, account, and ownership markers |
| Running scheduler on multiple replicas without claiming candidates | Multiple workers repair the same resource concurrently | Leases, unique claims, and fencing tokens |
| Scanning entire provider inventory every minute | Increases load, rate limits, and costs | Batching, pagination, incremental scans, and tiered schedules |
| Marking operation succeeded from HTTP 2xx alone | Provider operation may still be running | Poll or check provider's final state |
| Not persisting findings and audit history | Recurring drift lacks handling history | Store findings, actions, and results each cycle |
| Putting granular IDs into metric labels | High cardinality explosion | Use logs/traces for specific IDs |

## 17. Conclusion

Periodic state reconciliation helps Spring Cloud Service Broker detect divergence between broker-stored intent and actual provider resources. Store external resource IDs and ownership metadata, select candidates on schedules or events, check running operations before classifying drift, and apply observe, retry, repair, or manual remediation policies. Every repair must be idempotent, guarded by leases/fencing, ownership-verified, and followed by re-reading provider state. When combined with auditing, metrics, and two-way reconciliation, the broker can catch orphaned resources, missing instances, drifted bindings, and stuck operations without introducing extra risk from premature repairs.
