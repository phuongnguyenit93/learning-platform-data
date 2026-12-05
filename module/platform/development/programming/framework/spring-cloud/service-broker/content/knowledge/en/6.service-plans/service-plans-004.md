# Declaring `plan_updateable` and Plan Transition Limits

A service broker can allow the platform to change a service instance's plan after provisioning. For example, a database running on a `basic` plan might be upgraded to `standard` when application load increases. This capability is published in the catalog using the `plan_updateable` attribute of the service definition. In Spring Cloud Open Service Broker, applications typically configure this attribute via the Java builder using `planUpdateable(true)`.

This attribute is a service-level commitment: whether the broker supports plan change requests for that service. It does not mean every pair of plans can be transitioned between, that every instance is eligible, or that the backend can modify resources instantaneously. The broker must still apply concrete transition policies, verify instance state, and check infrastructure capabilities before accepting each request.

## 1. Meaning of `plan_updateable` in the Catalog

In the OSB API, `plan_updateable` is a capability of `ServiceDefinition`. When the broker publishes its catalog, the platform reads this attribute to know whether the service supports changing plans after provisioning.

| Value | Meaning | Platform Behavior Expected |
|---|---|---|
| `true` | Service supports plan updates | May offer plan change operations for instances, subject to broker rules and conditions |
| `false` or omitted | Broker does not advertise plan change capability | Should not offer a plan change flow for that service |

In catalog JSON, the attribute name uses snake case `plan_updateable`. In the Spring Cloud Open Service Broker Java builder, the camel case method name is `planUpdateable(...)`.

This capability must be understood within its exact scope:

- It belongs to the service definition, not as an individual flag per plan.
- It indicates that the broker supports plan updates in general; the broker may still permit only certain transition directions.
- It does not replace implementing the service instance update handler in the application.
- It does not automatically grant permission to specific users, tenants, or instances.
- It does not guarantee synchronous update completion; the broker may need asynchronous processing if the backend takes time.

Do not enable `plan_updateable` merely so the platform UI shows an extra option. Enable it only when the broker has a real update workflow, a transition policy, and the ability to keep state consistent on both success and failure.

## 2. Declaring with the Java Builder

The attribute is set when constructing `ServiceDefinition`. The example below publishes a PostgreSQL service with two plans and plan update support:

```java
import org.springframework.cloud.servicebroker.model.catalog.ServiceDefinition;
import org.springframework.cloud.servicebroker.model.catalog.Plan;

import java.util.List;

public final class DatabaseServiceCatalog {

    private DatabaseServiceCatalog() {
    }

    public static ServiceDefinition postgres(List<Plan> plans) {
        return ServiceDefinition.builder()
                .id("8f2f1f8a-5c7b-4d0a-9f30-000000000001")
                .name("postgresql-database")
                .description("PostgreSQL database service")
                .bindable(true)
                .planUpdateable(true)
                .plans(plans)
                .build();
    }
}
```

When serialized to the OSB catalog, the framework renders this capability as `plan_updateable: true`. If the service does not support plan changes, set `planUpdateable(false)` or leave the default according to the API version in use. The catalog will then not advertise plan transition support.

If only one service in the catalog supports plan updates, set the flag on that exact `ServiceDefinition`. Do not use a global configuration to toggle it on for all services at once, because capabilities across databases, caches, and object storage can differ.

## 3. Distinguishing Plan Changes from Parameter Changes

OSB provides a service instance update endpoint. An update request may contain `service_id`, `plan_id`, `parameters`, `previous_values`, and context fields according to the API version. Changing `plan_id` is a plan change; changing `parameters` is an instance configuration update. Both types of changes can appear in the same request but should not be conflated.

| Case | Meaning | What the Broker Must Verify |
|---|---|---|
| Only `parameters` changed | Configuration update within the same plan | Whether the service supports updatable parameters, schemas, and immutability of each parameter |
| `plan_id` changed | Switching instance to another plan | `plan_updateable`, source/target plan pair, instance state, and backend capability |
| Both `plan_id` and `parameters` changed | Plan switch with new configuration | Validate both the plan transition policy and the target plan's parameter schema |
| `plan_id` unchanged or omitted | Keep current plan | Handle parameter changes if permitted by the endpoint and service |

`plan_updateable` describes the ability to change plans. It does not automatically mean every parameter can be modified. A parameter such as database name or deployment region may be immutable after creation; a parameter such as connection limit may be updatable. The broker must separately define parameter schemas and update rules.

`previous_values` provides information about prior values in the update request. This is helper data per the OSB contract; the broker's state store remains the authoritative source of truth about the current service instance. Do not use client-supplied `previous_values.plan_id` as the sole evidence of the currently active plan.

## 4. Declaring the Capability Does Not Mean Allowing Every Transition

Suppose a PostgreSQL service publishes three plans:

| Plan | Illustrative Resources | Purpose |
|---|---|---|
| `basic` | 1 vCPU, 2 GB RAM, 10 GB storage | Development and light workloads |
| `standard` | 2 vCPU, 8 GB RAM, 100 GB storage | General production applications |
| `high-availability` | Primary/standby, 4 vCPU, 16 GB RAM, 500 GB storage | High load and redundancy requirements |

The broker might allow upgrading from `basic` to `standard`, and from `standard` to `high-availability`. However, the reverse direction may be restricted if currently used data exceeds the target plan's capacity, if standby architecture cannot be safely dismantled, or if the infrastructure does not support shrinking resources in place.

An illustrative transition matrix:

| Current Plan | `basic` | `standard` | `high-availability` |
|---|---:|---:|---:|
| `basic` | Keep unchanged | Allowed | Allowed |
| `standard` | Rejected by default | Keep unchanged | Allowed |
| `high-availability` | Rejected | Rejected or requires separate procedure | Keep unchanged |

This matrix is an example policy, not a mandatory OSB rule. A real product might allow downgrades after capacity checks, within a maintenance window, or upon operator approval. What matters is that the broker produces a consistent result for each plan pair and can explain the reason for rejection.

## 5. Building Transition Policy in the Domain

Do not place the transition matrix directly in a controller or scatter `if` conditions on plan names inside handlers. Put the policy into an independent business component. The simple example below represents allowed transitions by plan ID:

```java
import java.util.Map;
import java.util.Set;

public final class PlanTransitionPolicy {

    private static final String BASIC = "plan-basic";
    private static final String STANDARD = "plan-standard";
    private static final String HIGH_AVAILABILITY = "plan-ha";

    private static final Map<String, Set<String>> ALLOWED = Map.of(
            BASIC, Set.of(STANDARD, HIGH_AVAILABILITY),
            STANDARD, Set.of(HIGH_AVAILABILITY),
            HIGH_AVAILABILITY, Set.of()
    );

    public void validate(String currentPlanId, String targetPlanId) {
        if (currentPlanId.equals(targetPlanId)) {
            return;
        }

        Set<String> targets = ALLOWED.getOrDefault(currentPlanId, Set.of());
        if (!targets.contains(targetPlanId)) {
            throw new UnsupportedPlanTransitionException(
                    currentPlanId, targetPlanId);
        }
    }
}
```

`UnsupportedPlanTransitionException` is an application-defined domain exception. In real systems, the policy usually needs instance and tenant context rather than comparing only two IDs:

```java
public record PlanChangeContext(
        String instanceId,
        String tenantId,
        String currentPlanId,
        String targetPlanId,
        long allocatedStorageGb,
        long usedStorageGb,
        String region,
        InstanceStatus status) {
}
```

The policy can check:

- The instance is in a state that permits updates, typically `ACTIVE`.
- The target plan exists in the right service definition and is still permitted for provisioning.
- The source and target plans form a supported transition pair.
- Currently used storage does not exceed the target plan's limit.
- Deployment region, storage type, engine version, or network configuration are compatible.
- The tenant has remaining quota and entitlement to use the target plan.
- No other provision, update, or deprovision operation is currently running on the instance.
- Existing bindings are compatible with the change or must follow a separate handling flow.

Dynamic conditions must be checked against the state store and authoritative quota source. The catalog only publishes general capabilities; it does not contain the live state of individual instances.

## 6. Update Processing Flow in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides extension points for the service instance lifecycle. The application implements update handling in the corresponding service, then translates the framework request into an internal command. Exact class names and method signatures depend on the library version; keep protocol translation in the adapter and enforce rules in the application service.

A plan update processing flow may include:

1. Receive the update request and extract `instance_id`, `service_id`, target `plan_id`, and parameters.
2. Read the current instance from the state store; confirm it belongs to the matching service ID and is not in a state disallowing updates.
3. Determine the current plan from stored broker data.
4. If the target plan differs from the current plan, confirm the service publishes `plan_updateable=true` and invoke `PlanTransitionPolicy`.
5. Validate parameters against the target plan's schema; reject immutable or invalid parameters.
6. Persist the update request and operation state to prevent two concurrent operations on the same instance.
7. Invoke the business port/infrastructure adapter to modify resources.
8. On success, update the current plan and instance state; on failure, record the outcome and apply recovery policy.

Sequence diagram:

```mermaid
sequenceDiagram
    participant Platform as Platform
    participant OSB as OSB Update Handler
    participant App as Application Service
    participant Store as Instance State Store
    participant Policy as Plan Transition Policy
    participant Infra as Infrastructure Adapter

    Platform->>OSB: PUT service_instances/{id}
    OSB->>App: Update command
    App->>Store: Read current instance and plan
    Store-->>App: Instance state
    App->>Policy: Check currentPlan -> targetPlan
    Policy-->>App: Allow / reject
    App->>Store: Save operation and UPDATING state
    App->>Infra: Apply resource changes
    Infra-->>App: Update result
    App->>Store: Persist new plan and ACTIVE
    App-->>OSB: Update result
    OSB-->>Platform: OSB response
```

If the policy rejects the transition, the broker does not invoke the adapter and does not alter the current plan. Error responses must reflect that the request cannot be fulfilled under current policy or data, following the error mapping supported by the OSB version and framework.

## 7. Asynchronous Update Processing

Changing a plan may require expanding volume capacity, creating replicas, migrating data, reconfiguring a database, or performing failover. Such tasks can exceed HTTP request timeouts. When both the service and the platform support asynchronous operations, the broker can accept the request, persist an operation, and let a worker execute it.

A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> UPDATE_VALIDATING: receive update request
    UPDATE_VALIDATING --> ACTIVE: validation failed
    UPDATE_VALIDATING --> UPDATING: validation succeeded
    UPDATING --> ACTIVE: update succeeded
    UPDATING --> UPDATE_FAILED: backend reported error
    UPDATE_FAILED --> UPDATING: retry or reconcile
    UPDATE_FAILED --> ACTIVE: rollback completed
```

In real implementations, operation state can be tracked separately with `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, and `FAILED` while keeping instance state distinct. Do not immediately set the target plan as the current plan upon receiving the request. Store separately:

- `currentPlanId`: the plan currently confirmed as active;
- `targetPlanId`: the plan the operation is attempting to apply;
- `operationId`: identifier of the update operation;
- `previousPlanId`: the plan prior to the operation to support reconciliation or rollback;
- `status`, `attempt`, start/end timestamps, and normalized error details.

Only when the backend confirms completion should the broker update `currentPlanId` to the target plan. If the backend may have applied partial changes, the worker needs to query actual backend state before retrying or rolling back. Avoid relying solely on an HTTP timeout to conclude the backend made no changes.

For asynchronous operations, the initial response and the last operation polling endpoint must conform to the OSB version advertised by the broker. If the request does not permit asynchronous processing or the platform does not support it, the broker must respond according to the contract rather than silently offloading to a worker.

## 8. Idempotency, Concurrency, and Recovery

The platform may resend an update request after a timeout. A worker may also rerun an operation after a process restart. Therefore, plan updates must be idempotent and concurrency-controlled.

Common measures:

- Associate the operation with the instance ID and a stable request/correlation key; retain records of processed requests.
- Use optimistic locking or a version column so two requests cannot concurrently update an instance based on the same stale state.
- Enforce a constraint allowing only one active lifecycle-mutating operation per instance at a time.
- Forward an idempotency key to the backend if its API supports one; otherwise, the adapter must inspect current configuration/resources before re-executing.
- Persist operation state before dispatching work to a worker; a transactional outbox prevents losing work between the state transaction and the queue.
- Classify errors into retryable, rollback-required, and operator-intervention-required.

Example: an instance is on `basic`, and a transition request to `standard` already created a new volume before the worker lost connection prior to recording the result. On retry, the worker must check the backend volume and configuration by operation ID. If the volume already exists, the worker resumes from the appropriate step without creating a second volume or updating `currentPlanId` twice.

## 9. Downgrade Limits and Irreversible Changes

Downgrades are usually more complex than upgrades because they can reduce capacity or remove capabilities on which existing data depends. Certain constraints must be clearly defined:

| Risk | Example | Applicable Policy |
|---|---|---|
| Insufficient capacity | Database currently uses 80 GB while target plan only allows 50 GB | Reject downgrade or require data reduction first |
| Loss of availability | Switching from primary/standby to single node | Require maintenance window or controlled transition procedure |
| Incompatible features | Target plan does not support current backup retention | Validate parameters and report limits before updating |
| Tenant quota | Tenant has exhausted quota for the target plan | Reject or wait for quota to be freed |
| Plan-dependent bindings | Application relies on plan-specific endpoints or credentials | Maintain compatibility or require binding recreation per policy |
| Backend does not support shrinking | API only allows growing volumes | Do not advertise or disallow automated downgrades |

Do not perform a downgrade by updating plan metadata in the database first and trying to shrink resources afterward. Broker state must reflect actual resources. If data migration is needed, treat it as a workflow with dedicated preparation, cutover, verification, and compensation steps.

## 10. Plan Lifecycle and Compatibility with Existing Instances

The catalog can change across deployment versions. A plan may be retired for new instances while still being used by existing ones. Therefore, distinguish among:

- **Published plans:** selectable by the platform for new provision requests.
- **Plans supported for existing instances:** the broker can still read state, update according to policy, or deprovision instances created under those plans.
- **Allowed target plans:** target plans permitted by the active transition matrix.

Hiding a plan from the catalog does not mean deleting plan data from the system. The broker should store the service ID, plan ID, and required configuration version details alongside the instance. When receiving an update, the broker can recognize the legacy plan and apply clear migration rules. When receiving a deprovision request, the broker must still reclaim the instance's resources even if that plan has been removed from the current catalog.

If changing a plan ID, treat it as a breaking contract change affecting the platform and existing instances. Normally, keep IDs stable, adjust display metadata, or add a new plan when a distinct option is needed. If removing a plan is unavoidable, establish a compatibility period and policy for legacy instances.

## 11. Testing Capabilities and the Transition Matrix

Tests should verify both the published catalog and actual update behavior:

| Scope | Test Case | Expected Result |
|---|---|---|
| Catalog | Service with `planUpdateable(true)` | Catalog JSON publishes `plan_updateable: true` |
| Catalog | Service not supporting plan changes | Capability is not advertised as true |
| Policy | Plan pair in allowlist | Permitted to proceed to instance/backend checks |
| Policy | Disallowed plan pair | Rejected before calling infrastructure adapter |
| Policy | Target plan does not belong to service | Request rejected |
| Instance state | Instance is `UPDATING` or `DEPROVISIONING` | Rejects competing operations |
| Resource constraint | Current storage exceeds target plan limit | Rejects downgrade or requires dedicated migration |
| Async worker | Backend succeeds but worker stops before saving state | Retry/reconcile does not create duplicate resources |
| Failure | Backend update fails | Preserves active plan or records clear reconciliation-needed state |
| Compatibility | Old plan unpublished while instances exist | Instances can still be read and deprovisioned per policy |

In addition to unit tests for `PlanTransitionPolicy`, include contract tests against the catalog endpoint and integration tests for `ServiceInstanceService` updates. Backend tests should cover timeouts, partial failures, retries, quotas, and downgrade constraints. Do not merely assert that `planUpdateable(true)` is present in code; verify the JSON serialized by the framework and the actual behavior of the update endpoint.

## 12. Common Mistakes

- Enabling `plan_updateable` without implementing the update handler.
- Treating `plan_updateable=true` as allowing arbitrary transitions between all plan pairs.
- Relying on plan names or display names instead of stable IDs.
- Updating the plan in the database before the backend completes the operation.
- Failing to check storage usage, quotas, instance state, and dependent bindings.
- Validating capabilities only in the platform UI without re-validating in the broker.
- Failing to lock concurrent operations or handle duplicate requests.
- Deleting a plan from the catalog and losing the ability to handle legacy instances.

## Conclusion

`plan_updateable` tells the platform whether a service supports changing plans after provisioning. In Spring Cloud Open Service Broker, declaring the capability via `ServiceDefinition.builder().planUpdateable(true)` is only the step of publishing the contract. The broker must still validate source/target plans, instance state, quotas, data, bindings, and backend capabilities for each request. A clear transition matrix, an operation-tracked state machine, idempotency mechanisms, and compatibility policies for legacy plans ensure resource upgrades and downgrades occur under control without desynchronizing the state visible to the platform.
