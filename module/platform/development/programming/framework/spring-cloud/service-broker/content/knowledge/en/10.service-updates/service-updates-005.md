# Validating Plan Transitions, Quotas, and Provider Capabilities

When a platform requests a plan change for a service instance, the broker must determine whether the change is valid for the current instance, falls within permitted transition paths, meets resource limits, and is supported by the provider in the running environment. Seeing the target plan in the catalog or having a provider update API is not enough to conclude that any instance can transition to that plan.

In the **SPRING_CLOUD_SERVICE_BROKER** module, pre-update checks prevent the broker from accepting a request guaranteed to fail, exceeding quotas, or leaving resources in an inconsistent state. This lesson focuses on three validation groups: **plan transition paths**, **quotas and capacity**, and **actual provider capabilities**; then combines them into a preflight verification workflow per the Open Service Broker API (OSB API).

## 1. Why Validate Before Changing Plans?

A plan typically represents a bundle of limits and service policies: CPU, memory, storage capacity, connection count, replica count, backup level, availability tier, deployment region, or operational support level. Changing plans can alter many properties simultaneously.

For example, a database is on the `small` plan with a 50 GB storage limit. The user wants to switch to the `standard` plan with 200 GB capacity. This may be a valid scale-up operation if the provider supports in-place storage expansion and sufficient quota remains.

The reverse direction is not necessarily valid. If the database is using 80 GB, moving back to `small` would exceed the target plan's limit. Even if current usage is under 50 GB, the provider might not support shrinking volumes in place, or shrinking might require creating a new resource and migrating data.

An update request should be evaluated against at least four questions:

1. Does the service allow updates, and does the target plan belong to that service?
2. Is the current instance allowed to transition to the target plan under broker policy?
3. Do current state and usage fit within the target plan's limits?
4. Does the provider support that exact operation for the current resource type, region, account, and version?

The broker begins changing resources only after required conditions are confirmed or an appropriate asynchronous workflow is in place.

## 2. Reading the Update Request per the OSB API Contract

OSB API v2 defines the service instance update operation via a PATCH request to an endpoint shaped like:

~~~http
PATCH /v2/service_instances/{instance_id}?accepts_incomplete=true
Content-Type: application/json
~~~

An illustrative request:

~~~json
{
  "service_id": "postgres-service",
  "plan_id": "postgres-standard-v2",
  "parameters": {
    "storage_gb": 120,
    "backup_retention_days": 14
  },
  "context": {
    "platform": "cloud-foundry"
  }
}
~~~

Depending on the specification and library version, the request may include `previous_values` to describe certain pre-update values. Use the request object provided by Spring Cloud Open Service Broker in your project's exact version and do not assume all fields are always present.

Data to extract for validation includes:

| Data | Meaning during validation |
|---|---|
| `instance_id` | Look up the current instance and acquire update concurrency lock |
| `service_id` | Confirm the target service still matches the instance's service |
| `plan_id` | Identify the target plan |
| `parameters` | Requested configuration changes |
| `context` | Platform or tenant context per contract |
| `previous_values` (if present) | Pre-update info to cross-check or detect stale requests |

Authoritative information about the current plan must come from stored broker state and/or the provider, not solely from client-supplied `previous_values`. Request data is input to be validated; it does not replace the instance's actual state.

### Catalog Capability Is Only a General Condition

In the catalog, the `plan_updateable` field indicates whether the service supports plan update capability per the OSB API. If this field is false, the broker must not treat plan transition requests as an advertised capability.

If `plan_updateable` is true, that still does not mean every pair of plans can transition. This is a service-level general capability; the broker must still inspect individual transition paths and instance conditions. For instance, a service might support upgrading from `small` to `standard` without supporting downgrading from `standard` to `small`.

## 3. Modeling Plan Transitions as a Directed Graph

Do not assume plans can transition freely in size order. Each transition is a distinct action that may have different preconditions and costs.

You can model plans as vertices in a graph and supported transitions as directed edges:

~~~mermaid
flowchart LR
    Small["small"] --> Standard["standard"]
    Standard --> HA["high-availability"]
    Small --> HA
    Standard -. "direct downgrade not supported" .-> Small
    HA -. "requires separate migration" .-> Standard
~~~

The diagram illustrates a policy where upgrading from `small` to `standard` or `high-availability` is allowed, while direct downgrades are unsupported. Another system may have a different graph based on provider capabilities.

Each edge should carry metadata about conditions:

| Field | Example | Purpose |
|---|---|---|
| `sourcePlanId` | `postgres-small-v1` | Current plan |
| `targetPlanId` | `postgres-standard-v2` | Target plan |
| `direction` | `upgrade` | Transition category |
| `strategy` | `in-place` | How the provider executes it |
| `minCurrentStorageGb` | `0` | Current usage requirement |
| `maxCurrentStorageGb` | `50` | Current data ceiling |
| `requiresMaintenance` | `true` | Whether a maintenance window is required |
| `supportsAsync` | `true` | Whether it can run asynchronously |
| `estimatedDowntime` | `5m` | Estimate for coordination |
| `enabled` | `true` | Whether the transition is permitted |

This metadata is an internal broker model, not mandatory standard fields in the OSB API catalog.

An internal transition definition can be represented in Java:

~~~java
public record PlanTransition(
    String sourcePlanId,
    String targetPlanId,
    UpdateStrategy strategy,
    Long maximumCurrentStorageGb,
    boolean maintenanceRequired,
    boolean asynchronous
) {}

public enum UpdateStrategy {
    IN_PLACE,
    EXPAND_ONLY,
    RECREATE_AND_MIGRATE,
    PROVIDER_MANAGED
}
~~~

Upon receiving a request, the broker looks up the exact source-to-target edge. Not finding an edge means the broker does not permit that transition. Never infer the reverse direction from an existing edge: if `small` can upgrade to `standard`, that does not prove `standard` can downgrade to `small`.

### Distinguishing Transition Types

- **In-place**: the provider alters the existing resource without replacing its identity.
- **Expand-only**: only allows increasing capacity or limits; shrinking is disallowed.
- **Recreate and migrate**: creates a new resource, migrates data or configuration, and then switches connections.
- **Provider-managed**: the provider has its own upgrade workflow, potentially requiring operation polling or maintenance windows.

Each strategy has different requirements for backups, downtime, endpoints, credentials, rollbacks, and when broker state transitions occur.

## 4. Validating Target Plan Limits

The target plan may constrain resources along multiple dimensions. Do not check only a single CPU or storage number; identify all limits affecting the instance.

Example database plan:

| Attribute | Plan standard | Current instance value |
|---|---:|---:|
| vCPU | 4 | 2 |
| Memory | 16 GB | 8 GB |
| Storage | Max 150 GB | 120 GB |
| Connections | Max 300 | 180 |
| Backup retention | Max 30 days | 14 days |
| Replicas | Max 2 | 1 |

When moving to this plan, current values all fall within illustrative limits. However, the broker must still confirm the provider can apply the new limits and that requested parameters do not violate policies.

Common conditions:

- Current storage in use does not exceed the target plan's storage limit.
- Current connection count does not exceed the new limit.
- Configured replica count fits the target plan.
- Engine version or installed extensions are compatible.
- Backup, retention, and encryption policies can be maintained.
- Update parameters contain no unsupported fields or out-of-schema values.
- The resource is not currently restoring, failing over, migrating, or running another incompatible operation.

Distinguish **configured limits** from **actual usage**. A 100 GB provisioned volume using only 30 GB might still be unshrinkable if the provider only supports expansion. Conversely, actual usage below a limit does not by itself prove a resize operation is safe.

### Do Not Use Schema in Place of Runtime Checks

The catalog schema describes parameter structure and certain constraints. It helps platforms pre-validate before sending a request, but the broker must still validate at update time.

Example schema for storage parameters:

~~~json
{
  "type": "object",
  "properties": {
    "storage_gb": {
      "type": "integer",
      "minimum": 10,
      "maximum": 150
    },
    "backup_retention_days": {
      "type": "integer",
      "minimum": 1,
      "maximum": 30
    }
  }
}
~~~

A schema cannot verify actual storage consumed on the provider, remaining tenant quota, or whether another operation is concurrently mutating the same resource. Those conditions must be checked against broker state and the provider.

## 5. Distinguishing Quota, Limit, and Capacity

These three concepts are often lumped together as "are resources available?", yet they have distinct meanings.

**Limit** is a cap applied to an instance, plan, or tenant. For example, a plan allows at most 150 GB of storage, or an organization can create at most 10 databases.

**Quota** is the budget or maximum consumption granted to a management scope. Quotas may be enforced per provider account, subscription, project, region, tenant, or organization.

**Capacity** is the physical or logical resource actually available at the provider or deployment region at request time. Remaining quota does not guarantee the region has enough capacity to allocate or expand a resource right away.

Example:

- A tenant has a 1,000 GB storage quota.
- The tenant currently uses 900 GB.
- An update requests an additional 80 GB.
- Remaining quota is 100 GB, so quota-wise the request appears feasible.
- However, the region may lack capacity or the provider may enforce a separate cap for that volume type.

A verification matrix:

| Scope | What to check | Data source |
|---|---|---|
| Instance | Limits on CPU, memory, storage, connections | Plan definition and provider state |
| Service/plan | Whether target plan permits requested configuration | Catalog and internal policy |
| Tenant/organization | Total quota and current usage | Broker usage/quota service |
| Provider account/project | Account resource quotas | Provider quota API |
| Region/zone | Capacity and available resource types | API/provider scheduler |
| Update time | Reservations held by in-flight operations | Operation database and quota reservations |

Do not simply read quota and execute the update without reserving capacity. Two concurrent requests could both observe 100 GB remaining and each ask for 80 GB. Without reservation or synchronization, combined demand exceeds quota.

## 6. Reservations and Handling Quota Contention

To prevent two updates from consuming the same slice of quota, the broker needs to manage reservations. A reservation records the projected resources to be consumed while an operation is running.

A typical workflow:

1. Read current quota and usage.
2. Compute the increase or decrease caused by the update.
3. Inside a transaction, lock or atomically update the quota record.
4. Create a reservation tied to `instanceId` and `operationId`.
5. Call the provider only after the reservation succeeds.
6. When the provider confirms success, update actual usage and release the reservation.
7. When the update definitely fails, release the reservation.
8. If the provider outcome is unknown, keep the reservation in a pending state until reconciliation determines the result.

For example, a tenant has 100 GB of quota left. Two instances concurrently request increases of 80 GB and 40 GB. If each request merely reads quota, both could be accepted. If the broker uses atomic updates, the 80 GB request reserves first; the subsequent 40 GB request sees only 20 GB left and is rejected or queued.

Do not release a reservation just because an HTTP request to the provider timed out. The provider might have applied the change while the response was lost. The broker must query the operation or resource state before concluding failure and refunding quota.

For changes that reduce usage, decrease quota usage metrics only after the provider confirms the resource has actually shrunk. Receiving a shrink request at the broker does not mean the provider has reclaimed the storage.

## 7. Verifying Actual Provider Capabilities

Provider capability is more than whether an API exposes an update endpoint. Actual capability depends on a combination of conditions:

- Active resource type and engine.
- Source plan and target plan.
- Provider API version or service version.
- Region, zone, and storage/compute tier.
- Service account permissions.
- Current resource state.
- Maintenance windows or downtime requirements.
- Active operations and API rate limits.

For example, a provider may support expanding storage for PostgreSQL but not shrinking it. It may support changing CPU/memory for some instance classes while requiring restarts for others. One region may support high-availability while another lacks the necessary topology.

Therefore, the adapter should expose a context-aware capability check rather than a single global boolean.

An internal result could include:

~~~java
public record ProviderCapabilityResult(
    boolean supported,
    String reasonCode,
    UpdateStrategy strategy,
    boolean requiresMaintenance,
    boolean asynchronous,
    Duration estimatedDuration
) {}
~~~

This is an illustrative application model. The provider adapter can obtain data from resource-description APIs, capability APIs, verified configurations, or version-based policies. If the provider lacks a dedicated check endpoint, the broker can combine a tested capability matrix with the resource's current state.

### Time-Bounded Capability Checks

A previously verified capability can go stale when a provider updates its API, a region runs out of capacity, or account permissions are revoked. Check results can be cached briefly, provided you:

- Key the cache by provider, account/project, region, resource type, source plan, and target plan.
- Record the check timestamp and data version.
- Set an appropriate TTL.
- Refresh on capability errors or when the provider reports an invalid state.
- Re-verify critical preconditions right before executing changes if the provider supports it.

Avoid hitting capability APIs excessively on every request if caching or verified configuration works. However, never treat an old cache entry as a guarantee of current capacity.

## 8. Preflight Pipeline Before Updating

Pre-update checks can be structured as a pipeline:

~~~mermaid
flowchart TD
    Request["Update request"] --> Load["Load instance and current state"]
    Load --> Service["Verify service and target plan"]
    Service --> Transition["Check source -> target edge"]
    Transition --> Limits["Check usage and plan limits"]
    Limits --> Quota["Check and reserve quota"]
    Quota --> Capability["Check provider capability"]
    Capability --> Conflict["Check operation/maintenance conflict"]
    Conflict --> Ready["Preflight passed"]
    Ready --> Execute["Execute update"]
    Transition --> Reject["Reject with reason"]
    Limits --> Reject
    Quota --> Reject
    Capability --> Reject
    Conflict --> Reject
~~~

Some steps can run in parallel if independent, but quota reservation, instance locking, and state changes require strict ordering. Never execute provider side effects before knowing whether the request exceeds limits or lacks a valid transition path.

### Recommended Verification Order

1. **Load instance**: identify service, current plan, provider resource ID, region, and state.
2. **Check state**: the instance must be in an updatable state; no conflicting update, restore, or deprovision is active.
3. **Check service and plan**: service ID matches, target plan exists and permits transitions.
4. **Check transition graph**: an edge from current plan to target plan exists and policy permits it.
5. **Check parameters**: schema, defaults, limits, and business rules.
6. **Check usage/limits**: current usage fits within target plan.
7. **Reserve quota**: atomically reserve additional resources.
8. **Check provider capability**: confirm resource type, region, account, and strategy.
9. **Check maintenance/conflicts**: verify maintenance windows and active operations.
10. **Record operation**: persist operation record and update state before calling the provider.

If the capability check needs current quota data from the provider, you may need to adjust the ordering between quota and capability. What matters is that every reservation can be rolled back or reconciled, and no resource mutation happens before preflight completes.

## 9. Example Implementation of `PlanTransitionValidator`

An internal validator can separate transition validation from the OSB handler:

~~~java
@Service
public class PlanTransitionValidator {

    private final PlanTransitionRepository transitions;
    private final PlanRepository plans;

    public PlanTransitionValidator(
            PlanTransitionRepository transitions,
            PlanRepository plans) {
        this.transitions = transitions;
        this.plans = plans;
    }

    public Mono<ValidatedTransition> validate(
            ServiceInstance instance,
            String targetPlanId,
            Map<String, Object> parameters) {

        return plans.findById(targetPlanId)
            .switchIfEmpty(Mono.error(
                new UnknownTargetPlanException(targetPlanId)))
            .flatMap(targetPlan ->
                transitions.find(
                        instance.getPlanId(),
                        targetPlanId)
                    .switchIfEmpty(Mono.error(
                        new UnsupportedPlanTransitionException(
                            instance.getPlanId(),
                            targetPlanId)))
                    .flatMap(transition ->
                        validateCurrentUsage(
                            instance, targetPlan, transition)
                            .thenReturn(new ValidatedTransition(
                                targetPlan,
                                transition,
                                parameters))
                    )
            );
    }

    private Mono<Void> validateCurrentUsage(
            ServiceInstance instance,
            ServicePlan targetPlan,
            PlanTransition transition) {

        return usageService.getUsage(instance.getProviderResourceId())
            .flatMap(usage -> {
                if (usage.storageGb()
                        > targetPlan.maxStorageGb()) {
                    return Mono.error(
                        new TargetPlanLimitExceededException());
                }

                if (transition.maximumCurrentStorageGb() != null
                        && usage.storageGb()
                        > transition.maximumCurrentStorageGb()) {
                    return Mono.error(
                        new UnsupportedDowngradeException());
                }

                return Mono.empty();
            });
    }
}
~~~

The example above is an illustrative skeleton; repositories, models, `usageService`, and exceptions are internal components. Add validation for other resource dimensions, nullability, instance state, parameters, and provider-specific policies. If the usage API fails to return reliable data, the validator must follow an explicit policy rather than assuming usage is 0.

After the validator, a coordinator can proceed with checking quota, provider capabilities, reserving quota, and creating the operation. Keeping pure validation steps separate from side-effect steps simplifies unit testing and makes rejection reasons easy to explain.

## 10. Handling Asynchronous Updates and State Transitions

Some providers finish updates immediately; others return a provider operation ID and require polling. If the OSB client accepts asynchronous processing, the broker can return an async response per contract and allow the platform to poll `last_operation`.

An internal operation may store:

| Attribute | Purpose |
|---|---|
| `operationId` | Broker-side update operation identifier |
| `instanceId` | Instance being updated |
| `sourcePlanId` | Pre-update plan |
| `targetPlanId` | Target plan |
| `providerOperationId` | Provider-side operation ID |
| `state` | `PRECHECKED`, `RUNNING`, `SUCCEEDED`, `FAILED`, or equivalent internal states |
| `quotaReservationId` | Active reservation held |
| `transitionStrategy` | Selected update strategy |
| `startedAt`, `updatedAt` | Execution timestamps |
| `failureCode` | Sanitized failure code |

Processing flow:

1. Lock or reserve the instance to block concurrent updates.
2. Save the operation and quota reservation.
3. Call the provider adapter.
4. If the provider finishes immediately, verify the new state and commit the target plan.
5. If the provider returns an operation ID, save the ID and return an async response if the client accepts it.
6. The worker polls or receives callbacks according to the mechanism supported by the provider.
7. Upon success, update plan, usage, and instance state; release reservation.
8. Upon confirmed failure, apply rollback or keep a state requiring reconciliation; release reservation once certain the resource did not change or was restored.
9. If state is indeterminate, keep operation and reservation pending; do not record either target plan or old plan as definitive.

Never update the internal `planId` to the target plan as soon as the provider request is sent. Only update after the provider confirms the resource actually transitioned. While running, store `targetPlanId` separately in the operation for tracking.

If the strategy is recreate-and-migrate, rollback may not be trivial. Store checkpoints, backups, old and new endpoints, traffic shift status, and criteria verifying whether reverting to the old resource is safe.

## 11. Idempotency and Concurrency Locking for Updates

The platform may retry an update if a response is lost. The broker must recognize the same request so it does not trigger multiple plan transitions.

A fingerprint can be derived from `instanceId`, source plan, target plan, normalized parameters, and context values that affect the change. Same instance and same active fingerprint returns the existing operation. Same instance with a different request while an earlier operation is still running must be rejected or queued per policy.

You can use:

- A unique constraint for active update operations per instance.
- Optimistic locking using the instance record version.
- A short-lived distributed lock or database row lock for reserving.
- A stable idempotency key when calling the provider.
- Reconciliation when a timeout leaves the provider outcome unclear.

Do not hold a distributed lock for the entire duration of a multi-hour operation. Use operation state and time-bounded leases/heartbeats so another worker can take over if a processing node fails, while still protecting the resource against two competing updates.

## 12. Mapping Preflight Errors to Actionable Responses

Validation errors need codes and messages clear enough for callers to understand the cause without exposing internal data.

| Reason | Example | Actionable resolution |
|---|---|---|
| Target plan does not exist | `plan_id` is unrecognized by catalog | Choose a valid plan |
| No transition path | Source plan has no edge to target | Choose a supported transition |
| Exceeds plan limit | Current usage exceeds max storage | Reduce usage or choose a larger plan |
| Exceeds quota | Tenant lacks sufficient quota | Free quota or request quota increase |
| Insufficient capacity | Region lacks resources at update time | Retry later or choose another region/strategy if allowed |
| Unsupported by provider | Instance type does not support resizing | Choose another strategy or plan |
| Maintenance required | Update requires a maintenance window | Schedule per policy |
| Conflicting operation | Instance is restoring or updating | Wait for the current operation to finish |
| Indeterminate state | Provider timed out after receiving update | Reconcile before retrying |

Validation errors must not return stack traces or sensitive information. Log correlation ID, `instanceId`, `operationId`, and provider request ID alongside sanitized error codes.

For transient errors such as rate limits or temporary capacity shortages, the broker must distinguish them from non-retryable configuration errors. Never infinitely retry a request that is definitively invalid.

## 13. Testing Plan Transitions, Quotas, and Provider Capabilities

A test suite should cover both valid conditions and race cases:

| Case | Expected result |
|---|---|
| Transition `small` → `standard` exists | Preflight allows proceeding |
| No transition `standard` → `small` | Rejected before calling provider |
| Instance usage exceeds target plan limit | Rejected with appropriate reason |
| Parameters exceed schema | Rejected; no executable operation created |
| Sufficient quota | Reservation is created |
| Insufficient quota | Provider is not called |
| Two updates consuming quota concurrently | Atomic reservation prevents over-quota allocation |
| Provider does not support resource type | Rejected before side effects |
| Capability cache expired | Refreshed per policy |
| Provider times out after receiving command | Retain indeterminate state and reconcile |
| Update requires maintenance | Operation scheduled or rejected per policy |
| Retry of same request | Return existing operation/result |
| Different request while update runs | Rejected or queued per policy |

Test validators independently of the provider using test doubles. Quota tests should simulate two concurrent requests. Provider adapter tests should cover success responses, authorization errors, rate limits, and timeouts both before and after the provider may have applied changes.

Integration tests should verify OSB API responses, operation states, database-persisted plans, usage/quota reservations, and actual provider state. Checking HTTP status alone is insufficient to prove updates are safe.

## 14. Common Mistakes

**Assuming a larger plan is always a valid upgrade path.** Two plans may differ in engine, topology, or region. Check the transition graph and provider capabilities.

**Assuming `plan_updateable` enabled means every transition is permitted.** This capability only indicates general service-level plan update support. Internal policy must still check source-target pairs.

**Comparing plan definitions without reading actual usage.** An instance may use more storage or connections than the target plan's cap. Inspect current resource state.

**Treating remaining quota as guaranteed capacity.** Quota and capacity are separate concepts. The provider can still reject due to regional resource shortages.

**Checking quota without reserving.** Two concurrent requests can both consume the same remaining quota. Use reservations and atomic updates.

**Trusting cached capability results for too long.** Permissions, regions, and provider APIs change. Caches need explicit scope and proper TTL; critical conditions must be re-verified at execution time.

**Updating the internal plan before the provider completes.** If the provider fails, the broker will misreport instance state. Commit the target plan only after confirming the result.

**Releasing quota immediately on timeout.** A timeout does not prove the provider left the resource untouched. Reconcile before refunding quota.

## 15. Implementation Principles in Spring Cloud Service Broker

In a Spring Cloud Open Service Broker application, let the update handler receive the OSB request and pass it to a coordinator responsible for validation, operation creation, and orchestrating the provider adapter. The transition graph, plan limits, quota policies, and provider capabilities should be modeled as independently testable components.

The catalog advertises general update capability; the broker verifies concrete transition paths at runtime. The target plan must be compatible with current usage and parameters. Quotas must be safely reserved prior to side effects. Provider capabilities must be evaluated by resource type, account, region, API version, and instance state. For long-running updates, persist operations durably, support idempotent retries, and reconcile when outcomes are unclear.

Mark the update as succeeded and change the current plan only after the provider confirms the target state. If the operation fails or remains indeterminate, retain sufficient data to recover and report accurate status to the platform. Doing so ensures every advertised plan transition path has clear execution preconditions aligned with quotas and true provider capabilities.
