# `previous_values` and Reconciling Configuration Before Changes

## Why Must We Know the Prior State Before Updating?

In the Open Service Broker API (OSB API), a platform uses `PATCH /v2/service_instances/{instance_id}` to ask a broker to update a provisioned service instance. An update may change the service plan, adjust configuration parameters, or apply a new maintenance version. Before executing it, the broker must determine what state the instance is currently in and what prior state the request assumes.

The `previous_values` field in the request provides partial information that the platform knows about the service instance prior to the update. The broker uses this information to cross-check against stored data, detect requests based on stale state, and avoid applying changes onto the wrong configuration version.

The `SPRING_CLOUD_SERVICE_BROKER` module uses Spring Cloud Open Service Broker to build brokers managing catalogs, plans, and resource lifecycles. Therefore, handling `previous_values` must tie into the broker's state store, plan compatibility rules, parameter management, idempotency, and concurrency control for incoming update requests.

## Update Endpoint and Request Structure

The service instance update endpoint has the form:

```http
PATCH /v2/service_instances/{instance_id}
```

`instance_id` is in the path and identifies the service instance to modify. The body contains the referenced service, the target plan if changing, new parameters, and `previous_values` describing certain pre-update values.

Abbreviated request example:

```http
PATCH /v2/service_instances/inst-orders-001?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
X-Broker-API-Version: 2.17
```

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-ha",
  "parameters": {
    "storage_gb": 100,
    "backup_enabled": true
  },
  "previous_values": {
    "service_id": "svc-postgresql",
    "plan_id": "plan-standard",
    "organization_id": "org-100",
    "space_id": "space-orders"
  }
}
```

In this example, the platform wants to transition instance `inst-orders-001` from `plan-standard` to `plan-ha`, while sending the target configuration. `previous_values.plan_id` describes the pre-update plan recorded by the platform; `plan_id` at the top level of the body is the requested target plan.

ID values are purely illustrative. The broker must use stable IDs published in the catalog and look up by the platform-assigned `instance_id`.

## Distinguishing New Data from `previous_values`

The two data groups serve different purposes:

| Data | Meaning | How the broker uses it |
|---|---|---|
| `service_id` | Service offering referenced by the update request. | Confirm the service matches the instance and current service catalog. |
| `plan_id` | Target plan if the request asks for a plan change. | Verify the plan exists, belongs to the service, and can transition from the current state. |
| `parameters` | New configuration parameters sent by the platform. | Validate schema, normalize, and compute the configuration delta to apply. |
| `previous_values` | Certain pre-update values sent by the platform. | Cross-check against the broker's stored instance record to detect stale state or inconsistent requests. |

`previous_values` is not a complete copy of the entire instance configuration. Per the OSB API contract, this object carries prior values such as `service_id`, `plan_id`, `organization_id`, `space_id`, and possibly `maintenance_info` when maintenance workflows are used. It does not replace the broker's internal datastore and does not hold all previous parameters.

In particular, if the broker needs to compare old parameters with new `parameters`, it must read stored parameters from the instance record or actual configuration from the provider. Never assume `previous_values` contains every field submitted during provisioning.

## Meaning of Each Field in `previous_values`

| Field | Pre-update information | How to cross-check |
|---|---|---|
| `service_id` | Service offering used during provisioning or prior update. | Verify the instance belongs to the service referenced by the request. |
| `plan_id` | Current plan before applying the target plan. | Confirm the platform and broker agree on the same plan state. |
| `organization_id` | Organization in which the instance was created within platform context. | Cross-check tenant/quota and ownership scope when stored by the broker. |
| `space_id` | Space or logical scope the instance belongs to. | Cross-check deployment context and isolation policies. |
| `maintenance_info` | Prior maintenance info if used in the catalog/plan. | Identify the current maintenance version expected by the platform. |

Fields in `previous_values` reflect data sent by the platform per the contract and API version. Not every platform supplies every field in every situation. The broker must handle optional fields according to the supported specification, and never infer a missing value as a default value.

## Cross-Checking Against Stored Broker State

The broker needs to maintain a service instance record after provisioning. A minimal record might contain:

```text
instance_id
service_id
plan_id
organization_id
space_id
parameters
maintenance_version
provider_resource_id
instance_state
revision
updated_at
```

These fields are an illustrative internal model; real systems may use different names or store data across multiple tables. `revision` is an internal version managed by the broker to control concurrent updates.

Upon receiving an update request, the broker can follow this sequence:

1. Look up the instance by `instance_id` in the state store.
2. Verify the instance exists and is in a state that allows updates.
3. Compare `previous_values.service_id` against the stored service.
4. Compare `previous_values.plan_id` against the current plan if sent.
5. Compare `organization_id`, `space_id`, and `maintenance_info` when present in the request and stored in the broker model.
6. Read the old configuration from the state store or provider to compare with new `parameters`.
7. Determine the exact requested changes, checking authorization and transition feasibility.
8. Record the update operation and execute the change synchronously or asynchronously.

Example verification logic:

```java
StoredInstance current = instanceRepository.findById(instanceId)
        .orElseThrow(InstanceNotFoundException::new);

PreviousValues previous = request.getPreviousValues();

if (previous.getServiceId() != null
        && !previous.getServiceId().equals(current.serviceId())) {
    throw new StaleInstanceStateException("service_id does not match");
}

if (previous.getPlanId() != null
        && !previous.getPlanId().equals(current.planId())) {
    throw new StaleInstanceStateException("plan_id does not match");
}

UpdatePlan target = resolveTargetPlan(request, current);
validateTransition(current, target, request.getParameters());
```

This is pseudocode illustrating principles, not fixed API signatures of Spring Cloud Open Service Broker. Actual getter names, `PreviousValues` types, and exceptions depend on the library version and application domain classes.

## `previous_values` Is Not Absolute Authoritative Data

The platform sends `previous_values` so the broker understands the state the platform is referencing. However, this data is still request input. The broker must compare it against its own managed record and provider state when needed.

For example, the broker has stored:

```json
{
  "instance_id": "inst-orders-001",
  "service_id": "svc-postgresql",
  "plan_id": "plan-ha",
  "revision": 8
}
```

Yet the request sends:

```json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-large",
  "previous_values": {
    "service_id": "svc-postgresql",
    "plan_id": "plan-standard"
  }
}
```

The broker sees that `previous_values.plan_id` is `plan-standard`, while stored state is `plan-ha`. This could be a request based on stale data, another update that just finished, or a platform synchronization mismatch. The broker must handle this according to conflict policy and never assume the current plan is still `plan-standard` and overwrite existing state.

Similarly, do not trust `organization_id` or `space_id` in the request to grant access. Those values may help identify scope, but caller authorization and ownership relationships must be verified using authentication credentials and trusted broker data.

## Controlling Plan Changes

An update can change the plan, though not every service permits it. The catalog can advertise the `plan_updateable` capability to inform the platform whether plan changes are supported.

When a request contains a target `plan_id`, the broker must:

- Confirm the target plan exists and belongs to the right service.
- Confirm the service/plan supports plan updates per the catalog and actual policies.
- Compare the current plan in the state store with `previous_values.plan_id`.
- Check transition direction, such as whether upgrading from a smaller plan to a larger plan is allowed.
- Check quotas, resource limits, downtime conditions, and rollback feasibility.
- Update the plan in broker state only after the provider confirms the change succeeded.

Never change `plan_id` in the broker database first and then call the provider without an intermediate state. If the provider rejects or times out, broker data would indicate a new plan while actual resources still run on the old plan. Use an `UPDATING` state, an operation record, and reconciliation to manage the transition window.

## Comparing and Merging `parameters`

`parameters` in an update request describe the values the platform wants to apply. They may be a partial configuration or a new parameter set depending on the service schema. The broker must define the semantics of each parameter: full replacement, partial update, or defaulted.

A safe approach:

1. Read the current configuration from the state store.
2. Normalize request parameters against the target plan's schema.
3. Compare each field to identify added, modified, or unchanged values.
4. Check cross-field constraints, such as `storage_gb` not exceeding quota or backups requiring a specific storage type.
5. Produce a complete target configuration and save a fingerprint to detect duplicate requests.
6. Send the update command to the provider.
7. Only promote the new configuration as effective state after receiving proper confirmation.

Example current vs. target configuration:

| Property | Stored | New request | Handling |
|---|---:|---:|---|
| `storage_gb` | 20 | 100 | Check quota and capacity scaling support. |
| `backup_enabled` | `false` | `true` | Verify plan supports backups and enable backup policy. |
| `database_name` | `orders` | Not sent | Preserve if schema defines this as immutable on update. |

Not all parameters can be changed after provisioning. Some are creation-only, some require restarts or migrations, and some are irreversible. The broker must document updatability clearly in service/plan docs and return appropriate errors if a request asks for an unsupported change.

## Detecting Stale Updates and Handling Concurrency

`previous_values` helps catch requests constructed from prior state, but it does not create a synchronization lock by itself. Two update requests might read the old plan together and concurrently request two conflicting changes.

Example:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Broker state
    A->>DB: Read plan=standard, revision=8
    B->>DB: Read plan=standard, revision=8
    A->>DB: Update to plan=ha, revision=9
    B->>DB: Update based on previous_values=standard
    DB-->>B: Detect state already changed
    B-->>B: Reject or ask platform to resync
```

One or more mechanisms should be used:

- **Optimistic locking:** update only if `revision` still equals the read value; otherwise abort the overwrite.
- **Pessimistic lock or per-instance lock:** serialize changes targeting the same `instance_id`.
- **Unique operation / request fingerprint:** detect duplicate requests and avoid starting the same update multiple times.
- **Reconciliation:** inspect provider state after a timeout to learn whether the change took effect.

Example conditional update:

```sql
UPDATE service_instance
SET plan_id = :target_plan,
    revision = revision + 1,
    state = 'UPDATING'
WHERE instance_id = :instance_id
  AND revision = :expected_revision;
```

If the number of updated rows is 0, the state changed or the instance no longer matches the query condition. The broker must re-read and return an appropriate conflict result. This SQL statement only illustrates the optimistic locking technique; exact schema and transactions depend on the storage engine.

## Synchronous and Asynchronous Processing

If the update finishes quickly, the broker can process synchronously and return a success response once the provider confirms. If the operation takes a long time, the platform may send `accepts_incomplete=true`; the broker accepts it, records an operation, and returns `202 Accepted` per contract.

```mermaid
flowchart TD
    R["PATCH update request"] --> V["Validate and read instance"]
    V --> C["Compare previous_values with current state"]
    C --> D{"Valid change present?"}
    D -->|"No"| N["Return appropriate result / no-op"]
    D -->|"Yes"| A{"Long-running processing needed?"}
    A -->|"No"| SY["Call provider synchronously"]
    SY --> OK["Save new state and return success"]
    A -->|"Yes, accepts_incomplete=true"| AS["Save operation and durable job"]
    AS --> AC["Return 202 Accepted"]
    A -->|"Yes, async not allowed"| ER["Return AsyncRequired error"]
```

During an asynchronous update, the broker should store both the prior state and target configuration, operation ID, revision, and latest error. When polling `last_operation`, the response must reflect true progress. When the operation succeeds, the broker promotes the effective configuration to the target values; when it fails, the broker must know whether the provider holds the old configuration, a partial new configuration, or an indeterminate state in order to recover.

## Integrating Update Handling with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions for applications to handle service instance updates, typically via `ServiceInstanceService` and the framework version's request model. The handler receives requests from the protocol layer; the application's domain service is responsible for comparing state, validating transitions, and calling the provider.

Pseudocode example:

```java
@Service
public class PostgresUpdateService {

    private final InstanceRepository instances;
    private final UpdateCoordinator coordinator;

    public Mono<UpdateResult> update(
            String instanceId,
            UpdateRequest request) {

        return instances.findById(instanceId)
                .switchIfEmpty(Mono.error(new InstanceNotFoundException()))
                .flatMap(current -> {
                    verifyPreviousValues(current, request.previousValues());
                    UpdateTarget target = resolveTarget(current, request);
                    validateTarget(current, target);
                    return coordinator.apply(current, target, request);
                });
    }
}
```

This is pseudocode for the domain layer, not fixed framework interface signatures. `UpdateRequest`, `UpdateResult`, repositories, coordinator, and exceptions are application-defined classes. Inside the Spring Cloud Open Service Broker adapter, map the framework request to the domain request and the domain result to the response model matching your library version.

Separate the following responsibilities for testability:

- `PreviousValuesVerifier`: checks pre-update data against the broker record.
- `UpdatePolicy`: determines which plans/parameters may change.
- `UpdateCoordinator`: manages synchronous, asynchronous, and operation lifecycles.
- `InstanceRepository`: persists state, revision, and configuration.
- `InfrastructureAdapter`: applies changes to databases, cloud APIs, or Kubernetes operators.
- `ReconciliationService`: reconciles after timeouts, retries, or indeterminate errors.

## Error Cases to Handle

| Scenario | Cause | Handling approach |
|---|---|---|
| Instance does not exist | `instance_id` is not managed by the broker. | Return error per update contract. |
| `service_id` mismatch | Request references a different service than the stored instance. | Reject request and record conflict. |
| Stale `previous_values.plan_id` | Another update already changed the plan previously. | Re-read state; do not apply onto stale data. |
| Target plan missing or belongs to wrong service | Request violates catalog. | Return appropriate validation error. |
| Plan does not permit update | Capability or policy does not support plan changes. | Reject before calling provider. |
| Parameters violate schema | Missing values, wrong types, or exceeding quota. | Return actionable parameter error. |
| Provider timeout | Unknown whether changes were applied. | Reconcile state before retrying. |
| Two concurrent update requests | Both rely on the same old revision. | Use locks or optimistic concurrency control. |
| Update fails midway | Provider applied partial changes. | Save intermediate state and run rollback/reconciliation as possible. |

Do not return success simply because the broker recorded the request. For synchronous operations, confirm completion. For asynchronous operations, return accepted only after the job and operation have been durably persisted for continued execution.

## `previous_values` Verification Checklist

1. Update request includes valid `instance_id`, `service_id`, and `previous_values` per contract.
2. Broker locates the exact instance and compares service ID before making changes.
3. Old plan in `previous_values` is checked against the broker's stored plan.
4. Organization, space, and maintenance fields are handled properly when present.
5. Broker does not treat `previous_values` as a full snapshot of old parameters.
6. Target plan is checked for capability and transition compatibility rules.
7. New parameters are validated and diffed against current configuration.
8. Requests based on stale state are detected without overwriting newer changes.
9. Two concurrent requests on the same instance are serialized or flagged as conflicts.
10. Timeouts and retries do not accidentally apply the same change multiple times.
11. Asynchronous updates durably persist the operation and intermediate state.
12. Logs and responses do not leak secrets or sensitive data.

## Conclusion

`previous_values` helps the broker understand the pre-update state that the platform is referencing. This information is most useful when cross-checked against the service instance record and actual configuration retained by the broker. By verifying service/plan, validating parameters, using revisions or locks to control concurrency, and persisting operations durably, the broker can execute updates safely, detect stale requests, and maintain consistent state across the platform, Spring Cloud Open Service Broker, and the underlying infrastructure.
