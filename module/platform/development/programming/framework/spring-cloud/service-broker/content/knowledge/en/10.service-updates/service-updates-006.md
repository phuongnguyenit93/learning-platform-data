# In-Place Updates vs. Resource Replacement and Data Migration

## Background

When a Platform sends a request to update a service instance per the Open Service Broker API (OSB API), the broker must translate that request into concrete changes on resources managed by the provider. The change may be as simple as increasing storage, adjusting configuration, or applying a patch. Other times, the broker must provision a new resource, migrate data from the old resource, switch applications over to the new resource, and only then decommission the old resource.

Two common strategies are:

- **In-place update:** modifying configuration or version directly on the existing resource serving the instance.
- **Replace-and-migrate:** provisioning a new resource, copying or synchronizing data, shifting traffic to the new resource, and then cleaning up the old resource.

The OSB API preserves a single Platform-side service instance identifier throughout the instance lifecycle. The underlying provider resource ID may remain unchanged or change depending on the strategy. The broker must manage that distinction safely so the Platform continues operating on the same instance while application data and connectivity are neither lost nor left in an inconsistent state.

In the `SPRING_CLOUD_SERVICE_BROKER` module, this topic connects to service instance updates, state management, asynchronous processing, idempotency, security, and Cloud Foundry or Kubernetes integration adapters.

## 1. Where Updates Sit in the OSB API Contract

The Platform requests a service instance update using HTTP PATCH to the endpoint:

~~~http
PATCH /v2/service_instances/{instance_id}
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

The request may contain service ID, new plan ID, parameters, and `previous_values`. `previous_values` describes pre-update values known to the Platform; the broker should cross-check them against its own stored state rather than treating them as the sole source of truth.

Abbreviated request example:

~~~json
{
  "service_id": "postgres-service",
  "plan_id": "postgres-ha",
  "parameters": {
    "storage_gb": 200,
    "maintenance_window": "sun-02:00-04:00"
  },
  "previous_values": {
    "service_id": "postgres-service",
    "plan_id": "postgres-standard",
    "organization_id": "org-123",
    "space_id": "space-456"
  }
}
~~~

This request may represent a plan change from `postgres-standard` to `postgres-ha` plus parameter changes. It does not dictate whether the provider must update in place or replace the resource. That decision belongs to the broker, based on provider capabilities, plan policies, current data, and operational requirements.

At the catalog layer, the service's `plan_updateable` attribute informs the Platform of plan-change support per the OSB API contract. The broker must still validate each specific change: whether the target plan is valid, whether parameters are allowed to change, whether the current resource can transition safely, and whether the caller is authorized on the instance.

A synchronous update result is typically returned with HTTP `200 OK`. If the Platform allows incomplete operations and the broker needs time to process, the broker may return HTTP `202 Accepted` with an operation reference. Exact responses must conform to the OSB API version and response models used by the Spring Cloud Open Service Broker application.

## 2. In-Place Update

With an in-place update, the broker instructs the provider to modify the existing resource. Resource ID, connection addresses, and most of the topology can remain intact, though this depends on the provider and change type.

Examples:

- Expanding volume or database storage capacity.
- Changing connection limits or configuration parameters.
- Increasing CPU/RAM of a workload when the platform permits resizing.
- Applying minor patches that support direct upgrades.
- Changing backup policies or maintenance schedules.

### Processing Flow

1. Load the instance by Platform scope and instance ID.
2. Verify that current state permits updates.
3. Compare current plan/parameters with the new request.
4. Check resource limits, upgrade capability, and dependent conditions.
5. Persist an operation or update state before calling the provider if long-running processing is needed.
6. Call the adapter to modify the existing resource.
7. Re-read state from the provider and confirm the desired configuration is active.
8. Update the instance record, finish the operation, and return the OSB API response.

Simple diagram:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant DB as Instance Repository
    participant A as Provider Adapter
    participant R as Existing Resource

    P->>B: PATCH service instance
    B->>DB: Read instance and current state
    B->>B: Validate plan, parameters and policy
    B->>DB: Mark UPDATING
    B->>A: Update existing resource
    A->>R: Resize or change configuration
    R-->>A: Provider result
    A-->>B: Normalized update result
    B->>A: Verify actual resource state
    A-->>B: Desired state confirmed
    B->>DB: Persist new plan/parameters
    B-->>P: 200 OK
~~~

### Advantages and Limitations

| Aspect | Characteristics |
|---|---|
| Duration | Usually shorter since full data copying is avoided |
| Cost | Potentially lower since running two resources concurrently is unnecessary |
| Provider identifier | Typically preserved |
| Endpoint and credentials | Potentially preserved, but must be verified per provider |
| Downtime | May be zero downtime, brief downtime, or require a restart |
| Rollback feasibility | Depends on provider; many changes cannot safely scale back down |
| Risk | Provider may partially change state or an operation may be interrupted |

Do not assume in-place updates are always simple or safe. Major database version upgrades, data format changes, or storage conversions may not support downgrades. Before picking this strategy, the broker must know which operations the provider supports, whether backups or snapshots exist, and how post-failure state can be recovered.

### When to Use?

In-place updates fit when the provider supports direct modification, data formats are compatible, operation duration meets requirements, and results can be verified. For irreversible changes, ensure restorable backups and a forward-recovery plan are in place before starting.

## 3. Resource Replacement and Data Migration

Replace-and-migrate provisions a new resource to replace the existing one. The broker keeps the old resource running while preparing the new resource, migrating data, and verifying results. Once ready, the broker switches endpoints or internal pointers to the new resource. Only after a confirmation window does the broker decommission the old resource.

Examples:

- Moving a database from an old storage class to a new storage class.
- Upgrading across major database versions without in-place upgrade support.
- Moving a workload to a different cluster or region.
- Replacing one managed database with a different provider service.
- Changing topology from single-node to high availability.

### General Flow

~~~mermaid
flowchart TD
    A[Receive PATCH update] --> B[Validate instance, plan, and policy]
    B --> C[Record operation and lock update]
    C --> D[Provision target resource]
    D --> E[Verify target resource]
    E --> F[Copy initial snapshot or data]
    F --> G[Sync ongoing changes]
    G --> H[Block or pause writes during cutover window]
    H --> I[Sync final delta]
    I --> J[Verify data integrity]
    J --> K[Switch endpoint or active resource pointer]
    K --> L[Verify application and bindings]
    L --> M[Retain old resource during rollback window]
    M --> N[Decommission old resource]
    N --> O[Mark update as succeeded]
~~~

The actual sequence may vary by database engine and provider. The core principle is that the broker must not shift traffic to the new resource before data reaches the required consistency level, and must not delete the old resource before the cutover is verified.

### Main Phases

**1. Prepare**

- Identify current resource, version, data size, and dependencies.
- Check quota to ensure temporary capacity for both old and new copies.
- Confirm permissions, maintenance windows, backups, and rollback feasibility.
- Create an operation recording `sourceResourceId` and target configuration.

**2. Provision target**

- Create the new database/cluster/volume per the target plan or configuration.
- Set up networking, firewall rules, encryption, identity, and monitoring.
- Create empty schemas or databases following standard procedures.
- Verify the target is reachable from the broker and required components.

**3. Initial data copy**

- Take a consistent snapshot or data dump.
- Restore into the target or use native replication.
- Preserve encoding, collation, extensions, indexes, sequences, and necessary privileges.
- Record checkpoints so a worker can resume if interrupted.

**4. Continuous synchronization**

If applications continue writing to the source during copying, the broker must synchronize incremental changes. Options include native replication, change data capture (CDC), transaction logs, or provider-supported sync mechanisms. The broker must monitor replication lag and never treat the initial copy as up-to-date while writes remain active.

**5. Cutover**

- Notify or coordinate the cutover window with the Platform/operator.
- Pause writes or switch the application to read-only mode if needed.
- Wait for replication lag to drop within acceptable thresholds and sync final changes.
- Check row counts, checksums, or business invariants.
- Switch endpoints, proxy routes, DNS, or the active resource pointer in a controlled manner.
- Verify applications connect and pass read/write checks.

**6. Stabilize and cleanup**

- Monitor connection errors, latency, error rates, and data integrity.
- Keep the old resource during the agreed rollback window.
- Once the rollback window closes, decommission the old resource and obsolete credentials.
- Transition the instance to `READY` and the operation to `succeeded`.

## 4. Data Migration and Consistency

Data migration is the hardest part of replacing a resource. The broker must choose an approach based on data size, provider capabilities, acceptable downtime, and application consistency requirements.

| Method | How it works | Suitable when | Risks/caveats |
|---|---|---|---|
| Snapshot/backup and restore | Captures source state and restores onto target | Write pauses are acceptable or consistent snapshots exist | Writes occurring after snapshot must still be synced |
| Logical dump/import | Exports schema and records, then imports to target | Engine/version changes or schema filtering/transformation needed | Can be slow on large data; must handle sequences, extensions, and grants |
| Native replication | Provider/database replicates transaction logs | Database engine supports compatible replication | Must monitor lag, version compatibility, and replication privileges |
| CDC | Reads change logs and applies deltas to target | Minimizing downtime on active systems | Must handle ordering, duplicate events, schema evolution, and deletes |
| Dual-write | Application writes to both source and target concurrently | Application can be modified and strong reconciliation exists | Hard to ensure cross-system atomicity; prone to drift |

### Snapshot and Restore

Snapshots must match the application's consistency needs. For a running database, a storage-level snapshot is not always equivalent to a consistent logical backup. Use backup mechanisms supported by the database/provider and store metadata on timestamp, checkpoint, encryption key, and engine version.

After restoring, run checks on schemas, indexes, sequences, constraints, users/roles, extensions, and permissions. A completed restore does not automatically mean data is ready to serve traffic.

### Replication and CDC

When using replication or CDC, the broker needs to track the last synced position. For instance, a database might use a log sequence number (LSN), binlog position, or a provider-specific checkpoint. Switch traffic only once the target has received every change prior to the cutover point and the source no longer accepts new writes.

CDC consumers must process duplicate messages idempotently. Transaction ordering must be preserved wherever data depends on it. If schemas evolve during migration, define compatible schema versions across source, pipeline, and target.

### Dual-Write

Dual-write does not automatically guarantee consistency. If writing to source succeeds while writing to target fails, the two systems diverge. Use it only with a transactional outbox, retries, idempotency keys, reconciliation, and explicit conflict resolution rules. For many applications, replication or CDC is easier to control than requiring every caller to write to two databases.

## 5. Cutover, Endpoints, and Bindings

The new resource may have a different hostname, port, certificate, or credentials than the old resource. The broker must decide how applications transition to the new endpoint.

Several models:

- **Stable proxy endpoint:** applications always connect to a stable endpoint; the broker switches the backend target at the proxy/gateway.
- **Stable DNS alias:** hostname stays fixed while the underlying record switches to the new target; account for DNS caching and connection pools.
- **Binding rotation:** the broker generates new credentials, updates binding state, and helps applications obtain new configuration per platform workflows.
- **Explicit rebinding:** requires the Platform/operator to recreate bindings or redeploy applications according to platform capabilities.

Do not assume the Platform automatically refreshes all environment variables or secrets when the broker changes an endpoint. Binding is a separate part of the OSB API. The broker must know whether the Platform supports retrieving/recreating bindings and document behavior when an update rotates credentials.

If the broker can preserve a stable endpoint, that typically minimizes application impact. When endpoints or credentials must change, plan the cutover timing, distribution of new secrets, grace period for old credentials, and safe revocation ahead of time.

With Kubernetes, endpoints can be abstracted via a Service, Ingress, or proxy; for managed databases outside the cluster, DNS aliases or gateways can help. With Cloud Foundry, binding credentials are typically delivered to applications through the platform's service binding mechanism. In both cases, the broker must still manage binding state and coordinate so applications pick up new connection details.

## 6. Keeping the OSB Identifier Stable While Provider Resources Change

The Platform operates on the Platform-assigned service instance ID. When the broker replaces a provider resource, it should not create a new OSB service instance just because the internal resource ID changed. Instead, the instance record can maintain:

~~~text
ServiceInstance
  platformId
  instanceId
  serviceId
  planId
  activeProviderResourceId
  lifecycleState
  currentOperationId

ServiceUpdateOperation
  operationId
  instanceId
  strategy                 # IN_PLACE or REPLACE_MIGRATE
  sourceResourceId
  targetResourceId
  sourcePlanId
  targetPlanId
  sourceVersion
  targetVersion
  phase
  checkpoint
  state
  startedAt
  completedAt
~~~

`activeProviderResourceId` points to the resource currently serving the instance. Under the replace-and-migrate strategy, the broker updates this pointer only at cutover after the target is ready and data is verified. `sourceResourceId` remains stored in the operation for rollback or cleanup.

Updating the pointer must be guarded by a transaction or compare-and-set so two workers cannot simultaneously switch the instance to two different targets. Use version numbers/optimistic locking or fencing tokens to stop stale workers from overwriting newer state.

## 7. State Machine for Updates

Complex updates should be modeled as a state machine. For example:

| State | Meaning | Transition condition |
|---|---|---|
| `READY` | Instance is serving normally | Valid update request received |
| `UPDATE_REQUESTED` | Broker recorded intent | Policy and quota confirmed |
| `PREPARING` | Creating target or preparing in-place change | Provider accepts operation |
| `COPYING` | Snapshotting/restoring/replicating data | Target reaches checkpoint |
| `CUTOVER_PENDING` | Ready to shift traffic | Final sync and validation pass |
| `CUTTING_OVER` | Switching endpoint or active pointer | Health checks succeed |
| `VERIFYING` | Running post-cutover verification | Invariants and connectivity pass |
| `CLEANUP_PENDING` | Retaining old resource during rollback window | Retention window expires or operator confirms |
| `SUCCEEDED` | Update complete | Final result returned |
| `ROLLBACK_PENDING` | Need to revert to source or recover | Rollback conditions verified |
| `FAILED` | Update failed and cannot self-recover | Needs retry, reconciliation, or intervention |

Not every update passes through all states. An in-place update can skip `COPYING` and `CUTOVER`. The state machine must reflect the provider's real phases and store checkpoints so workers can resume after restarts.

### Locking and Concurrency

The broker should serialize updates on the same instance. If two PATCH requests change the plan or parameters concurrently, the second must wait, be rejected with a conflict, or be handled per policy. Never allow two operations to mutate the active resource pointer simultaneously.

In-memory locking within one process is insufficient when the broker runs multiple replicas. Use database locks, optimistic versions, distributed locks with leases, or fencing mechanisms. Lease expiration does not prove the old worker stopped; fencing tokens reject state updates coming from a worker that lost ownership.

## 8. Asynchronous Processing and Failure Recovery

Data migration and resource replacement typically run for a long time, making them a natural fit for OSB asynchronous operations when the Platform sends `accepts_incomplete=true`. The broker returns `202 Accepted` with an operation ID, and the Platform polls `last_operation` per contract.

A durable workflow should:

1. Write the operation and `UPDATE_REQUESTED` state in a single transaction.
2. Write an outbox event in the same transaction so the job is never lost.
3. Have a publisher dispatch the event to a queue.
4. Have a worker pick up the job and verify the operation is still the instance's active operation.
5. Have the worker run each phase and save a checkpoint after every meaningful step.
6. Update operation state and instance state transactionally.
7. Let Platform `last_operation` polling observe progress or terminal failure.

### Failure Handling Table

| Failure point | Risk | Recovery action |
|---|---|---|
| Target provisioning fails | No new resource yet | Clean up partial resources; keep source active |
| Restore fails | Target incomplete | Delete/recreate target or resume from checkpoint |
| Replication interrupted | Target falls behind source | Reconnect replication; check lag and checkpoint |
| Final sync fails | Cannot cut over safely | Keep traffic on source; retry or abort migration |
| Cutover fails | Routing may point wrong or partially | Check active pointer, routes, and health; restore source if safe |
| Target fails after cutover | Application disruption possible | Execute controlled rollback or forward recovery |
| Source cleanup fails | Extra cost and lingering old resource | Keep cleanup pending; perform idempotent retry |
| Broker restarts | Worker might re-run | Read checkpoint/provider state before repeating side effects |

### Rollback and Forward Recovery

Rollback is easiest before cutover: the source remains the primary resource and the target can be discarded. After cutover, if applications already wrote new data to the target, reverting to the source could lose newly written data. Therefore, post-cutover rollback needs a reverse-sync strategy or write blocking during recovery.

For irreversible changes, forward recovery may be safer: retain the target, fix configuration errors, or continue migration until the target reaches the desired state. The broker must classify which phases can be retried, which have non-repeatable side effects, and which require operator intervention.

## 9. Idempotency and Handling Duplicate Requests

The Platform may retry PATCH when it does not receive a response. Workers may redeliver events because queues typically deliver at-least-once. The broker must guarantee the same update intent does not provision multiple targets or run duplicate migrations.

An update fingerprint can be built from:

- Platform ID and instance ID.
- Source plan/resource version.
- Target plan and normalized parameters.
- Update strategy type.
- Operation ID or request identity if available.

Processing rules:

- If the same target configuration already completed, return the existing result per contract.
- If the same operation is running, return the active operation instead of creating a new one.
- If a new request conflicts with a running operation, return an appropriate conflict error.
- If a worker re-runs after the provider executed a step, inspect provider state and checkpoints before calling again.
- If a target resource already exists with the matching operation tag, reuse or resume it per policy instead of creating another.

Provider resources should be tagged with internal metadata such as broker instance ID, operation ID, and generation to assist lookup, reconciliation, and cleanup. These tags do not replace the broker's durable record, yet they help recover when connectivity drops between a provider call and a database commit.

## 10. Integrating with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for service instance updates. The application implements the update handler/service matching its library version, receiving a request model containing service ID, plan ID, parameters, and previous values, then returning a synchronous or asynchronous response model per the supported API.

Responsibilities should be separated as:

| Component | Responsibility |
|---|---|
| OSB update handler | Receives requests and forwards data to application service |
| Update application service | Chooses in-place or replace-and-migrate, enforces policy, and coordinates operations |
| Plan/parameter policy | Verifies update capability and target limits |
| Instance repository | Stores state, active resource ID, and version |
| Operation repository/outbox | Persists progress and dispatches durable jobs |
| Provider adapter | Executes resize, snapshot, restore, replication, cutover, or cleanup |
| Binding service/state | Manages endpoints and credentials associated with bindings |

Illustrative pseudocode for strategy selection:

~~~java
UpdateResult update(UpdateCommand command) {
    var instance = instances.lockAndLoad(
            command.platformId(), command.instanceId());

    updatePolicy.validate(instance, command);

    var strategy = strategySelector.select(
            instance.currentProviderType(),
            instance.currentPlan(),
            command.targetPlan(),
            command.parameters());

    return switch (strategy) {
        case IN_PLACE -> inPlaceUpdater.start(instance, command);
        case REPLACE_MIGRATE -> migrationCoordinator.start(instance, command);
    };
}
~~~

This is pseudocode depicting business boundaries, not exact method signatures of Spring Cloud Open Service Broker. In real applications, use the exact interfaces and response types of your installed dependency version. Do not create controllers colliding with endpoints already registered by the framework.

### Mapping Update Outcomes to the OSB API

- If the provider finished the update synchronously and the broker verified state, return a synchronous response per contract.
- If work continues and the Platform accepts incomplete operations, save the operation and return an async response with the operation reference.
- If the request is invalid, the caller lacks permissions, the plan is unsupported, or state conflicts, map the error to the appropriate OSB API response.
- Do not report success merely because the provider accepted the command; verify resource state and persist results durably.

## 11. Testing Update Strategies

Testing must verify not only HTTP responses but also resources, data, endpoints, and broker state.

| Test category | Scope |
|---|---|
| Policy | Selects in-place vs. replace-and-migrate accurately per change |
| In-place success | Resource ID preserved as expected; provider and instance states updated |
| In-place failure | Partial failures detected; state is not falsely marked `READY` |
| Target provisioning | New resource has correct configuration, networking, and security |
| Data migration | Snapshot/restore or replication preserves data and invariants |
| Cutover | Active pointer/route switches only after final sync and validation |
| Binding | Endpoints/credentials stay stable or rotate per policy |
| Rollback | Can stay on source or recover per defined phase |
| Async operation | 202, operation polling, and final state are accurate |
| Idempotency | PATCH retries and duplicate queue events do not spawn duplicate targets |
| Concurrency | Two concurrent updates do not overwrite active resource pointer |
| Cleanup | Source is deleted only after retention window and verification checks |

For data migration, test data should include updates, deletes, concurrent transactions, large datasets, indexes, sequences, and schema evolution cases. Comparing row counts alone is insufficient; verify checksums or key business invariants. Cutover tests should simulate active application writes to confirm zero lost transactions.

## 12. Production Deployment Checklist

- [ ] Broker clearly distinguishes changes supported in-place from changes requiring resource replacement.
- [ ] Policy checks `plan_updateable`, parameters, quotas, and provider capabilities.
- [ ] Source resource stays intact until target is ready and cutover is verified.
- [ ] Backups/snapshots and checkpoints match the chosen migration method.
- [ ] Ongoing changes are synchronized while the source still accepts writes.
- [ ] Cutover windows and replication lag/integrity thresholds are clearly defined.
- [ ] Endpoints and binding credentials stay stable or have a rotation plan.
- [ ] OSB instance ID remains unchanged even when the provider resource ID changes.
- [ ] Active resource pointer updates atomically or with optimistic locking/fencing.
- [ ] Operations and outbox events are durably saved before returning `202`.
- [ ] Workers support checkpoints, idempotency, and post-restart reconciliation.
- [ ] Pre/post-cutover rollbacks are defined; know when forward recovery is required.
- [ ] Old resources are cleaned up only after the rollback window closes.
- [ ] Audits, metrics, alerts, and operator intervention procedures are in place.

## Conclusion

In-place updates fit when the provider supports direct changes and data state can be safely preserved on the same resource. Resource replacement and data migration fit when changing engines, storage, topology, or platforms that cannot safely upgrade in place. Whichever strategy is chosen, the broker must keep the OSB instance identifier stable, persist update state durably, and verify data and endpoints before reporting success. With replace-and-migrate, the source is decommissioned only after cutover and the rollback window; with in-place updates, the broker must know how to recover when the provider only completes partway. This forms the foundation for a service broker to execute reliable updates across providers integrated via Spring Cloud.
