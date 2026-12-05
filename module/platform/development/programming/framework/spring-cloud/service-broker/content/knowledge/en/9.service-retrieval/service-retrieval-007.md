# Reconciling Stored State with Actual Provider State

A service broker manages service instances via the Open Service Broker API (OSB API), yet actual resources typically reside in an external system: a database service, Kubernetes cluster, storage provider, or SaaS platform. The broker persists IDs, plans, configurations, and operation states in its own repository; the provider manages the runtime state of those resources. The two systems can diverge when requests time out, workers crash, providers process slowly, or operators modify resources directly.

**Reconciliation** is the process of comparing the state persisted by the broker against the state observed at the provider, classifying discrepancies, and bringing the system back into a consistent state according to policy. The goal is not to blindly overwrite one side with the other in every scenario. The broker must distinguish desired state, recorded state, observed provider state, and active operations before deciding on remediation.

For example, the broker stores instance `pg-orders-01` in `ACTIVE` state with provider resource ID `db-93a1`. A worker calls the provider to expand the database and succeeds, but the broker restarts before recording the outcome. The next reconciliation finds that the database still exists with increased capacity. The broker can update metadata after verifying the operation; it should not create a new database or mark the instance lost merely because its internal record has not yet reflected the change.

## 1. Why Can Broker and Provider States Diverge?

The broker and provider do not share a single database transaction. When the broker calls the provider API, the two systems may complete work at different times. Common causes include:

1. **Lost response:** the provider created the resource, but the response was lost in transit. The broker does not know whether the operation succeeded.
2. **Broker restart:** the provider finished the operation, but the broker process stopped before updating its repository.
3. **Asynchronous operation:** the provider returned a job ID upfront; the broker or worker has not yet recorded the final state.
4. **Delayed or lost events:** webhooks/events from the provider were missed or arrived out of order.
5. **Out-of-band changes:** an operator modified, deleted, paused, or resized the resource directly at the provider.
6. **Eventual consistency:** the provider read API does not yet reflect a recent write even though creation or update was accepted.
7. **Data sync bugs:** ID mappings, plans, tenants, or parameters in the repository were not updated alongside the operation.
8. **Orphaned resources:** the provider retains a resource without a corresponding broker record, or the broker retains a record after the provider resource has vanished.

A broker that only reads its own repository will miss out-of-band resource deletions. Conversely, a broker that only queries the provider cannot tell which OSB instance, platform, or operation a resource belongs to without durable mappings.

## 2. Distinguishing Desired, Recorded, and Observed State

Do not use a single `status` column to represent all information. Distinguish at least three concepts:

| Concept | Source | Examples | Question Answered |
|---|---|---|---|
| Desired state | OSB requests and broker policies | `PRESENT`, `ABSENT`, plan `standard` | What state do the broker/platform want the resource to be in? |
| Recorded state | Broker's repository and operation store | `PROVISIONING`, `ACTIVE`, `DELETING` | What has the broker recorded so far? |
| Observed state | Provider API or inventory | `AVAILABLE`, `CREATING`, `DELETED`, `UNKNOWN` | What state is the provider reporting for the resource? |

Desired state expresses intent. Recorded state expresses the business progress persisted by the broker. Observed state is a point-in-time snapshot of provider state, which may be stale or incomplete. Reconciliation decisions come from comparing all three values, not just comparing two status strings.

For instance, if desired state is `ABSENT` because the platform sent a deprovision, recorded state is `DELETING`, and the provider reports `AVAILABLE`, this may simply be an unfinished deletion. The broker must not revert recorded state back to `ACTIVE` just because the provider still sees the resource. Conversely, if desired state is `PRESENT`, recorded state is `ACTIVE`, and the provider reports `DELETED`, that is drift requiring investigation or handling under the lost-resource policy.

### 2.1. Which System Is Authoritative for Which Data?

No single source is authoritative for every field:

- The platform owns the service instance and binding IDs it sends to the broker, along with platform-side management state.
- The broker owns the mapping among OSB IDs, service definitions, plans, tenants, operations, and provider resource IDs.
- The provider owns the runtime state of provider-managed resources, such as whether a database exists, a cluster is ready, or a volume was deleted.
- Broker policy governs transitions when data across systems is inconsistent.

Thus, a provider reporting `AVAILABLE` does not prove the platform still wants to keep the instance. The broker must check desired state and delete intent. Likewise, a repository showing `ACTIVE` does not prove the database still exists; the broker must reconcile with the provider on signals or on a schedule.

## 3. Common Types of Drift

Drift is a discrepancy between the state expected/recorded by the broker and the state observed from the provider. It can be classified as follows:

| Situation | Recorded State | Observed State | Initial Interpretation |
|---|---|---|---|
| Normal resource | `ACTIVE` | `AVAILABLE` | Consistent |
| Provider still creating | `PROVISIONING` | `CREATING` | Operation in progress |
| Provider finished creating, broker not updated | `PROVISIONING` or `UNKNOWN` | `AVAILABLE` | Likely succeeded creation with lost response/state update |
| Broker shows active, provider cannot find | `ACTIVE` | `NOT_FOUND` | Resource may have been deleted out-of-band or mapping is wrong |
| Broker shows deleting, provider still available | `DELETING` | `AVAILABLE` | Deprovision pending or provider unfinished |
| Broker shows deleted, provider retains resource | `DELETED` | `AVAILABLE` | Possible orphaned resource or stale provider read |
| No broker record, provider has broker-tagged resource | None | `AVAILABLE` | Orphan candidate requiring ownership verification |
| Plan/config in broker differs from provider | `ACTIVE`, plan A | `AVAILABLE`, plan B | Out-of-band modification or broker missed update |
| Provider unresponsive | Any | `UNKNOWN` | Insufficient evidence to conclude drift |

Classification is only the first step. Before remediating, check the latest operation, update timestamps, provider request IDs, resource tags, tenant, and provider consistency behavior.

## 4. Reconciliation Architecture

A common design separates reconciliation into distinct components:

```mermaid
flowchart TD
    TRIGGER[Scheduler / event / operator request]
    SELECT[Reconciliation candidate selector]
    LOCK[Per-resource lease / version check]
    REPO[(Broker repository)]
    USECASE[Reconciliation use case]
    ADAPTER[Provider adapter]
    API[Provider API / inventory]
    COMPARE[State comparison and drift classifier]
    POLICY[Repair policy]
    UPDATE[Update state / operation / audit]
    ALERT[Retry queue / alert / manual review]

    TRIGGER --> SELECT
    SELECT <--> REPO
    SELECT --> LOCK
    LOCK --> USECASE
    USECASE --> REPO
    USECASE --> ADAPTER
    ADAPTER --> API
    API --> ADAPTER
    ADAPTER --> COMPARE
    REPO --> COMPARE
    COMPARE --> POLICY
    POLICY --> UPDATE
    POLICY --> ALERT
    UPDATE --> REPO
```

Each component has a clear responsibility:

- **Candidate selector:** chooses instances to inspect, such as active instances overdue for reconciliation or timed-out operations.
- **Lease/lock:** prevents multiple workers from mutating the same instance simultaneously.
- **Repository:** supplies desired state, recorded state, version, and provider resource ID.
- **Provider adapter:** calls provider APIs and normalizes provider-specific responses into a common observation model.
- **Drift classifier:** determines consistency, in-progress work, missing data, or actual discrepancy.
- **Repair policy:** decides whether to update metadata, continue polling, retry, clean up, mark lost, or escalate to manual review.
- **Audit/metrics:** records observations, decisions, and remediation outcomes.

Do not let a scheduler call provider APIs directly and mutate entities inline. Encapsulating logic in a use case allows the same workflow to run from scheduled jobs, webhooks, operational actions, or fetch paths when needed.

## 5. Choosing When and What to Reconcile

Reconciliation can be triggered in three ways:

| Trigger | When Appropriate | Considerations |
|---|---|---|
| Scheduled (periodic) | Periodically checks active instances, overdue operations, and pending cleanups | Must limit provider load and avoid duplicate runs across replicas |
| Event-driven | Provider sends webhooks on resource state changes | Events may be delayed, duplicated, or out-of-order; still verify against provider |
| On-demand | Operator or business flow needs to inspect a specific instance | Prevent user requests from triggering unbounded provider calls |

A practical strategy combines event-driven triggers with periodic sweeps. Events detect changes quickly; sweeps catch missed events and unsynchronized states. On-demand reconciliation is useful when investigating a specific instance.

Avoid calling provider APIs on every fetch request unnecessarily. Fetch should generally read the broker's persisted state for predictable latency. Reconciliation can run separately, update state, and let fetch serve the latest verified data. If the product requires fetch to verify the provider directly, enforce strict timeouts and handle provider unavailability gracefully.

### 5.1. Bounded Scheduling

When managing many instances, you cannot inspect all of them at once. The candidate selector can prioritize:

1. `PROVISIONING`, `UPDATING`, or `DELETING` operations past their expected deadline.
2. `ACTIVE` instances whose `last_reconciled_at` is older than a configured threshold.
3. Instances that just received a provider event.
4. `CLEANUP_PENDING` or `DRIFTED` records needing retries.
5. Resources flagged for inspection by an operator.

Use bounded batch sizes and concurrency. Spread check times with jitter so workers do not hit the provider in synchronized bursts. For providers with API quotas, rate-limit per account/region/tenant.

## 6. Per-Instance Reconciliation Flow

A reconciliation run should execute the following steps in order:

1. **Read broker record:** fetch platform scope, instance ID, provider resource ID, desired state, recorded state, plan, version, and latest operation.
2. **Check eligibility:** skip fully purged records, records with non-expired active operations, or records currently leased by another worker.
3. **Query provider:** invoke the adapter using the persisted provider resource ID or correlation tags.
4. **Normalize outcome:** map provider responses to `AVAILABLE`, `CREATING`, `UPDATING`, `DELETING`, `DELETED`, `NOT_FOUND`, `UNKNOWN`, or equivalents.
5. **Classify drift:** compare desired, recorded, observed, and operation intent.
6. **Apply policy:** update state, continue polling, retry, raise an alert, or enqueue a cleanup operation.
7. **Persist atomically:** use optimistic versioning or transactions to avoid overwriting newer mutations.
8. **Record audit and metrics:** persist timestamp, provider request ID, drift type, applied policy, and outcome.

```mermaid
flowchart TD
    START[Select instance]
    READ[Read desired, recorded, version, operation]
    ELIGIBLE{Eligible to reconcile?}
    SKIP[Skip / retry later]
    INSPECT[Call provider inspect]
    RESULT{Provider result}
    UNKNOWN[UNKNOWN / transient error]
    COMPARE[Compare all three states]
    REPAIR{Repair policy}
    SAFE[Update metadata or state]
    RETRY[Retry with backoff]
    MANUAL[Manual review / alert]
    SAVE[CAS update + audit]
    END[Done]

    START --> READ --> ELIGIBLE
    ELIGIBLE -->|No| SKIP
    ELIGIBLE -->|Yes| INSPECT --> RESULT
    RESULT -->|Timeout / 429 / 5xx| UNKNOWN --> RETRY
    RESULT -->|Valid observation| COMPARE --> REPAIR
    REPAIR -->|Safe repair| SAFE --> SAVE --> END
    REPAIR -->|Wait for provider| RETRY
    REPAIR -->|Insufficient evidence| MANUAL --> SAVE
```

If the provider returns a network error, rate limit, or server error, treat the result as `UNKNOWN`, not `NOT_FOUND`. A single failed inspection is not sufficient evidence to mark an instance lost or delete resources.

## 7. Remediation Policies by Discrepancy Type

Not all drift should be repaired automatically. The table below is a reference policy; each broker must decide based on resource type, criticality, and recoverability.

| Drift | Safe Initial Action | Action to Avoid |
|---|---|---|
| `PROVISIONING` yet provider is `AVAILABLE` | Verify provider operation ID and resource mapping; if matched, complete operation and update to `ACTIVE` | Creating another new resource |
| `ACTIVE` yet provider consistently `NOT_FOUND` | Check tenant, resource ID, latest operation, and confirm via a second read; mark `LOST` or escalate to manual review | Recreating a fresh database and overwriting old data |
| `DELETING` yet provider still `AVAILABLE` | Check delete job; resume or re-trigger idempotent deletion | Reverting instance to `ACTIVE` just because provider still sees resource |
| `DELETED` yet provider retains resource | Verify ownership tags and tombstone; schedule cleanup task if confirmed to belong to deleted instance | Deleting all resources sharing the same name or tenant |
| Provider resource exists with no broker record | Move to orphan candidate/quarantine; inspect tags, tenant, and resource age | Immediately deleting any unmapped resource |
| Plan or parameters differ | Distinguish completed updates, out-of-band changes, and provider normalization differences | Automatically overwriting parameters or downgrading plans |
| Provider `UPDATING` longer than SLA | Inspect operation/job, retry polling, and alert if overdue | Sending a second concurrent update |
| Provider returns `UNKNOWN` | Keep recorded state, increment error count, and retry with backoff | Marking `DELETED` or `FAILED` solely from query errors |

### 7.1. When the Provider Cannot Find the Resource

`NOT_FOUND` must be distinguished from authentication errors, wrong regions, wrong accounts, or unsynchronized APIs. Before concluding a resource is lost, the broker should:

- Verify the provider account and region stored in the instance record.
- Verify the resource ID was not altered or mismapped.
- Check whether the latest operation is creating, restoring, or migrating regions.
- If the provider has eventual consistency, wait a grace period and re-read.
- Use inventory/tag queries if supported by the provider to locate resources by correlation ID.
- Only mark `LOST` or raise an incident once sufficient evidence exists.

Do not automatically provision a replacement resource for a lost one if prior data cannot be recovered. With a database, creating an empty database under the same instance ID can trick the platform into believing original data remains intact. Decisions to restore, recreate, or fail must follow the service's recovery policy.

### 7.2. When the Provider Retains a Resource After Deprovision

If desired state is already `ABSENT` yet the provider still reports `AVAILABLE`, the broker must inspect the delete operation. If the operation never ran or failed transiently, recreate a cleanup task using the same resource ID. If the provider indicates the resource was transferred to another account or ownership is unclear, escalate to manual review.

Broker-applied tags such as `broker-instance-id`, `platform-id`, and `tenant-id` help verify ownership. Tags are supporting evidence only; also verify account, region, and repository mappings.

## 8. Data Model Supporting Reconciliation

An instance record can store the following fields:

| Field | Purpose |
|---|---|
| `platform_instance_id` | Partitions data by platform if the broker serves multiple platforms |
| `service_instance_id` | Platform-assigned ID in OSB API |
| `service_definition_id`, `plan_id` | Selected offering and plan |
| `provider_account_id`, `provider_region` | Scope for provider API calls |
| `provider_resource_id` | Actual resource ID at the provider |
| `desired_state` | `PRESENT` or `ABSENT` per accepted intent |
| `recorded_state` | Latest internal broker state |
| `provider_observed_state` | Provider state from the most recent reconciliation |
| `provider_observed_at` | Timestamp of the last successful provider read |
| `last_reconciled_at` | Timestamp of the latest reconciliation |
| `reconcile_version` | Version used for optimistic locking |
| `last_operation_id` | Currently running or latest operation |
| `last_reconcile_error` | Normalized error code, containing no secrets |

Persisting `provider_observed_state` is not strictly required if it can be read from an audit/observation table. However, storing the latest observation timestamp and outcome helps operators assess data freshness. Do not overwrite `recorded_state` with `provider_observed_state` when the two states carry different semantics.

A similar model applies to bindings, adding `binding_id`, `consumer_id`, provider credential ID or secret reference, volume/log resource ID, and a separate desired state. An instance may remain `ACTIVE` while a binding becomes `LOST`; never conflate the states of both resource types.

## 9. Implementing the Provider Adapter

The provider adapter hides API differences across providers and returns a unified observation model. The reconciliation use case should not contain logic specific to AWS, Kubernetes, PostgreSQL, or a particular SaaS.

Example application-defined types:

```java
public enum ProviderResourceState {
    CREATING,
    AVAILABLE,
    UPDATING,
    DELETING,
    DELETED,
    NOT_FOUND,
    UNKNOWN
}

public record ProviderObservation(
        String resourceId,
        ProviderResourceState state,
        String providerOperationId,
        String planCode,
        Map<String, Object> publicAttributes,
        Instant observedAt) {
}

public interface ProviderResourceClient {
    Mono<ProviderObservation> inspect(String providerResourceId);
}
```

The `ProviderObservation`, `ProviderResourceClient`, and enum types above are application models, not classes provided by OSB or Spring Cloud Open Service Broker. Specific adapters map provider status codes to the common enum, normalize errors, and avoid exposing credentials in exceptions.

Example adapter distinguishing errors:

```java
public Mono<ProviderObservation> inspect(String resourceId) {
    return providerApi.describe(resourceId)
            .map(this::toObservation)
            .onErrorMap(ProviderNotFoundException.class,
                    ex -> new ResourceAbsentException(resourceId))
            .onErrorMap(ProviderRateLimitException.class,
                    ex -> new ProviderTemporarilyUnavailableException("rate_limited"))
            .onErrorMap(ProviderTransportException.class,
                    ex -> new ProviderTemporarilyUnavailableException("transport_error"));
}
```

`providerApi`, `toObservation()`, and the exceptions are illustrative abstractions. If the provider returns `403`, the broker must distinguish expired credentials, missing permissions, or resources belonging to another account; never map `403` to `NOT_FOUND`.

## 10. Example Reconciliation Use Case with Reactor

The use case reads a snapshot from the repository, invokes the provider adapter, classifies drift, and updates conditionally by version. Abstractions in the example are application-defined.

```java
@Service
public class InstanceReconciliationService {

    private final InstanceRepository repository;
    private final ProviderResourceClient provider;
    private final ReconciliationPolicy policy;

    public InstanceReconciliationService(
            InstanceRepository repository,
            ProviderResourceClient provider,
            ReconciliationPolicy policy) {
        this.repository = repository;
        this.provider = provider;
        this.policy = policy;
    }

    public Mono<ReconciliationResult> reconcile(
            String platformInstanceId,
            String serviceInstanceId) {

        return repository.findSnapshot(platformInstanceId, serviceInstanceId)
                .switchIfEmpty(Mono.error(
                        new ServiceInstanceDoesNotExistException(serviceInstanceId)))
                .flatMap(snapshot -> {
                    if (!policy.isEligible(snapshot)) {
                        return Mono.just(ReconciliationResult.skipped("not_eligible"));
                    }

                    return provider.inspect(snapshot.providerResourceId())
                            .flatMap(observation -> policy.evaluate(snapshot, observation)
                                    .flatMap(decision -> repository.applyIfVersionMatches(
                                            snapshot, decision)))
                            .onErrorResume(ResourceAbsentException.class,
                                    error -> policy.handleNotFound(snapshot)
                                            .flatMap(decision -> repository.applyIfVersionMatches(
                                                    snapshot, decision)))
                            .onErrorResume(ProviderTemporarilyUnavailableException.class,
                                    error -> repository.recordReconcileFailure(
                                            snapshot, error.getCode())
                                            .thenReturn(ReconciliationResult.retry("provider_unavailable")));
                });
    }
}
```

`InstanceRepository`, `ReconciliationPolicy`, `ReconciliationResult`, `ResourceAbsentException`, and `ProviderTemporarilyUnavailableException` are custom components. `applyIfVersionMatches()` must perform conditional updates by version; if the version changed due to a newer OSB request, the stale decision must be rejected and reconciliation rerun against the fresh snapshot.

In production code, add:

- Per-platform/instance leases or distributed locks to reduce duplicate work.
- Provider API timeouts and bounded retries.
- Clear distinction between confirmed provider not-found and account, region, permission, or eventual-consistency errors.
- Audit records for both consistent results and remediated drift.
- Concurrency limits during batch processing.
- Zero `.block()` calls on reactive request paths.

### 10.1. Running Batch Reconciliation

A batch job can fetch candidates from the repository and process them with bounded concurrency:

```java
public Mono<Void> reconcileBatch(int batchSize, int concurrency) {
    return repository.findReconciliationCandidates(batchSize)
            .flatMap(candidate -> reconciliationService.reconcile(
                    candidate.platformInstanceId(),
                    candidate.serviceInstanceId()), concurrency)
            .then();
}
```

`findReconciliationCandidates()` should order by priority and `last_reconciled_at` while using atomic leases/claims so replicas do not pick up the same candidate. A scheduler or job runner calls this method on a configured cadence. Never run an unbounded scan across the entire instance table.

## 11. Avoiding Race Conditions and Overwriting Newer State

While reconciliation is calling the provider, the platform might submit an update or deprovision. The snapshot read at the start may already be stale by the time the provider responds. If the worker writes state directly from the stale snapshot, it could overwrite `DELETING` with `ACTIVE`.

Safeguards:

1. **Optimistic locking:** every instance has a `version`; updates succeed only when the current version matches the snapshot version.
2. **Per-resource leases:** a worker holds a short-lived lease with expiration and owner ID.
3. **Operation intent:** if a newer operation exists or desired state changed, discard decisions derived from the stale snapshot.
4. **Idempotent provider calls:** inspect calls produce no side effects; repair/delete calls carry correlation IDs or idempotency keys when supported by the provider.
5. **Recheck before repair:** if an action is destructive, re-read desired state and ownership immediately before execution.

Example race condition:

```mermaid
sequenceDiagram
    participant R as Reconciliation worker
    participant P as Platform request
    participant DB as Broker repository
    participant V as Provider

    R->>DB: Read version=12, desired=PRESENT, state=ACTIVE
    R->>V: Inspect resource
    P->>DB: Deprovision, desired=ABSENT, state=DELETING, version=13
    V-->>R: Provider state=AVAILABLE
    R->>DB: CAS update with version=12
    DB-->>R: Conflict, current version=13
    R->>R: Discard stale decision and do not write ACTIVE
```

Do not hold a database transaction open while making network calls to the provider. Instead, read the snapshot, call the provider outside any transaction, and commit via CAS/short transaction. If locking is needed, use durable leases with timeouts to avoid stuck locks if a worker dies.

## 12. Retries, Eventual Consistency, and Circuit Breakers

Providers may not immediately reflect recently completed operations. If the broker reads right after receiving a create response, the provider might still report `CREATING` or temporarily `NOT_FOUND`. Hence, reconciliation requires appropriate grace periods and retries.

- Use exponential backoff and jitter for transient failures.
- Honor `Retry-After` or rate-limit signals returned by the provider.
- Enforce timeouts on individual API calls and deadlines on the full reconciliation run.
- Use circuit breakers to avoid hammering a provider experiencing a widespread outage.
- Never infinitely retry permanent configuration errors such as invalid credentials or insufficient permissions.
- Increase intervals between checks for stable instances; shorten intervals for in-progress operations that have not exceeded their deadline.
- Record `last_reconcile_error` as a normalized code without storing access tokens or responses containing secrets.

`NOT_FOUND` also warrants a grace period if the provider is eventually consistent or the resource is undergoing migration. Only after verifying account, region, and mapping should the broker conclude the resource is truly absent.

## 13. Reconciliation with Spring Cloud Open Service Broker

Reconciliation is internal broker logic, not a mandatory OSB endpoint. Spring Cloud Open Service Broker provides service interfaces for OSB operations such as provision, update, deprovision, fetch instance, and binding. The application can share the same repositories/use cases across those services and reconciliation jobs.

One way to divide responsibilities:

| Component | Responsibility |
|---|---|
| `ServiceInstanceService` | Receives OSB provision/update/deprovision/fetch requests and invokes the corresponding use case |
| `ServiceInstanceBindingService` | Manages bindings and credential/volume/log binding state |
| Reconciliation service | Compares recorded state against provider observations |
| Provider adapter | Reads actual state and executes provider operations |
| Repository/operation store | Stores desired state, recorded state, resource mappings, operations, and versions |
| Scheduler/event handler | Triggers reconciliation on schedule or events |

For instance, `getServiceInstance()` can read the latest snapshot from the repository and return `GetServiceInstanceResponse` from broker-verified data without calling the provider every time. If the snapshot is too stale or the instance is drifting, the service can trigger policy-driven reconciliation; avoid prolonging fetch requests with unbounded provider operations.

When reconciliation detects that an instance is lost, the broker should not return a successful response with stale data as if the resource were still operational. Depending on policy and operation state, the broker can mark the instance `LOST`, return an appropriate fetch error, or alert an operator for recovery. Marking `LOST` does not mean the OSB platform has deleted the instance; the platform may still need to issue deprovision to complete the lifecycle.

## 14. Reconciliation for Service Bindings

Bindings also have provider-side resources: database users, tokens, ACLs, log drain endpoints, volume attachments, or route registrations. Therefore, do not reconcile only service instances.

Examples:

| Recorded Binding | Provider Observation | Action |
|---|---|---|
| `ACTIVE` | User/token still exists | Retain state |
| `ACTIVE` | User/token revoked out-of-band | Mark binding `LOST` or schedule regeneration per policy |
| `CREATING` | Credential already created | Verify binding ID/consumer and complete operation |
| `DELETING` | Credential still exists | Continue revocation |
| `DELETED` | Credential still valid | Cleanup candidate; verify ownership before revoking |
| No binding record | Provider has token carrying binding tag | Orphan candidate; quarantine before cleanup |

While an instance is `DELETING` or `LOST`, do not create new bindings. If a volume is shared across multiple bindings, reconciliation must verify ownership/reference counts before detaching or deleting the physical volume. A lost binding does not imply the parent instance is also lost.

## 15. Security When Reconciling Providers

Reconciliation often holds read metadata permissions and sometimes modify/delete permissions. Restrict privileges carefully:

1. Use dedicated service accounts or credentials for the broker; grant only required inspect permissions and repair permissions scoped by account/region.
2. Verify provider account, tenant, region, and ownership tags before modifying or deleting anything.
3. Never use resource names as the sole key; prefer immutable provider resource IDs and correlation IDs.
4. Never write credentials, secrets, connection strings, or user data to logs/audits.
5. Protect webhooks with signature verification, timestamps, and anti-replay checks.
6. Require separate authorization for manual repair actions; audit actor, reason, and resource ID.
7. For data-destructive cleanups, require operational approval or explicit policy checks if ownership is uncertain.

## 16. Observability and Operations

A reconciliation system must show operators how fresh data is, what drift exists, and which cleanups are stuck. Useful metrics:

| Metric | Purpose |
|---|---|
| `reconciliation_runs_total` | Count of reconciliation runs by outcome |
| `reconciliation_drift_total` | Count of drift detections by type and severity |
| `reconciliation_errors_total` | Provider/API errors by normalized code |
| `reconciliation_duration_seconds` | Processing duration per reconciliation run |
| `reconciliation_candidates` | Number of records awaiting reconciliation |
| `reconciliation_oldest_unchecked_seconds` | Age of the oldest unchecked candidate |
| `reconciliation_conflicts_total` | Count of CAS/lease conflicts from concurrent requests |
| `reconciliation_repairs_total` | Count of repair actions by policy |

Audit records should capture resource ID, platform/tenant scope, prior recorded state, observed state, desired state, decision, operation ID, provider request ID, and timestamp. Avoid storing entire provider responses as they may contain sensitive data.

Operators need to distinguish:

- **Healthy:** latest check succeeded and state is consistent.
- **Stale:** no successful check within the defined threshold window.
- **Drifted:** observation succeeded, yet state differs from expectations.
- **Unknown:** provider did not supply sufficient information to conclude.
- **Repair pending:** repair decision made, not yet completed.
- **Manual review:** ownership or recovery path is unclear.

## 17. Testing Reconciliation

Use mock/stub provider adapters to deterministically reproduce states and failures. Key test cases:

| Test Case | Expected Result |
|---|---|
| Broker `ACTIVE`, provider `AVAILABLE` | Result `CONSISTENT`, no resource mutation |
| Broker `PROVISIONING`, provider `AVAILABLE`, matching operation ID | Completes operation and updates state if version remains valid |
| Broker `ACTIVE`, single provider `NOT_FOUND` | Records observation; waits grace period or re-verifies |
| Broker `ACTIVE`, consistent provider `NOT_FOUND` with valid mapping | Marks drift/`LOST` per policy; does not recreate database |
| Provider timeout or 5xx | `UNKNOWN`, preserves recorded state and retries |
| Provider 403 | Reports permission/account error, does not mark resource missing |
| Provider 429 | Honors rate limit/backoff |
| Broker `DELETING`, provider `AVAILABLE` | Continues or retries deprovision, does not revert to `ACTIVE` |
| Broker `DELETED`, provider retains resource with matching ownership tag | Creates cleanup candidate and handles per policy |
| Provider resource with no broker record | Quarantines, does not delete without verified ownership |
| Platform update arrives mid-reconciliation | CAS fails; does not overwrite newer version |
| Two workers reconcile the same instance | Lease/claim ensures only one worker mutates at a time |
| Duplicate or out-of-order provider events | Reconciles from provider state rather than blindly applying events |
| Broker crashes between provider call and state update | Next reconciliation recovers from persisted operation/mapping |

Beyond unit tests, run integration tests against real repositories or Testcontainers to verify optimistic locking, transactions, and lease expiration. Do not assert merely that the provider API was called; verify final state and idempotency of side effects.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating the repository as authoritative for runtime state | Fails to detect out-of-band modifications or deletions | Reconcile against provider on schedule/events |
| Treating the provider as authoritative for desired state | Might revert an instance to ACTIVE even after platform requested deprovision | Maintain desired state and operation intent separately |
| Mapping timeout/5xx to NOT_FOUND | Falsely marks resources lost and risks duplicates | Use UNKNOWN state for query failures |
| Recreating database immediately upon provider 404 | Loses data or creates a different resource than original instance | Verify multiple times, mark LOST, and follow recovery policy |
| Deleting unmapped provider resources immediately | Risk of deleting resources owned by others | Quarantine and verify ownership tags/scope |
| Writing outcomes from stale snapshots | Overwrites DELETING with ACTIVE | Use version/CAS and check latest desired state |
| Calling provider on every fetch request | Increases latency and couples availability to provider uptime | Serve recent snapshot, reconcile per policy |
| Running unbounded sweeps | Overloads provider and database | Apply batching, concurrency limits, rate limits, and jitter |
| Not persisting operation ID/provider resource ID | Cannot resume after restart or timeout | Persist mappings and operations durably |
| Reconciling instances while ignoring bindings | Leaves orphaned tokens, users, or volume attachments | Reconcile bindings independently of instances |

## 19. Implementation Checklist

- [ ] Separate desired state, recorded state, and provider observed state.
- [ ] Persist mappings of platform ID, service instance ID, and provider resource ID.
- [ ] Provider adapter normalizes states and errors into a common model.
- [ ] Distinguish `NOT_FOUND` from `UNKNOWN`, timeouts, 403, 429, and 5xx.
- [ ] Configure candidate selector, batch size, concurrency, and cadence.
- [ ] Use leases or optimistic locking to avoid overwriting newer operations.
- [ ] Verify operation intent before applying repairs or cleanups.
- [ ] Apply a grace period for provider eventual consistency.
- [ ] Never recreate or delete resources when ownership is unverified.
- [ ] Reconcile both instances and bindings.
- [ ] Emit audits, metrics, and normalized errors without logging secrets.
- [ ] Test drift, provider outages, race conditions, retries, and broker restarts.

## 20. References

- [Open Service Broker API v2.17 Specification](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md)
- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [Spring Framework — Reactive Programming with Reactor](https://docs.spring.io/spring-framework/reference/web/webflux-reactive-spring.html)
- [Kubernetes — Controllers and Reconciliation](https://kubernetes.io/docs/concepts/architecture/controller/)
- [Kubernetes API Concepts — Resource Versions and Optimistic Concurrency](https://kubernetes.io/docs/reference/using-api/api-concepts/)

The `ProviderResourceClient`, repository, policy, and state interfaces in these examples are application-defined abstractions. Spring Cloud Open Service Broker provides the OSB communication layer; the reconciliation loop and drift remediation are broker business responsibilities that must be designed around each provider's consistency guarantees, APIs, and permissions.
