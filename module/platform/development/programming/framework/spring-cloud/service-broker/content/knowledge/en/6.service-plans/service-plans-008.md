# Adding, Retiring, and Changing Plans While Continuing to Manage Legacy Instances

A service plan describes a service option that a platform can provision for users. With Spring Cloud Service Broker, a service such as PostgreSQL might offer `starter`, `standard`, and `high-availability` plans, each specifying different capacity, performance, availability, usage limits, or support levels. Over time, a broker needs to add new plans, stop accepting provisions for old plans, or change how plans are delivered while continuing to manage service instances created earlier.

The Open Service Broker API (OSB API) separates the service definition from the service instance. The catalog publishes currently available service plans for the platform to discover and select. During provisioning, the platform sends `service_id` and `plan_id`; the broker must store that association to handle updates, bindings, status polling, and deprovisioning later. Therefore, plan lifecycle must be designed alongside resource lifecycle, historical data, and broker compatibility.

## 1. What Is a Service Plan?

A service definition represents a type of service, such as PostgreSQL. A service plan is a named configuration within that service, for example:

| Plan | Illustrative Configuration | Target Audience |
|---|---|---|
| `starter` | 1 vCPU, 1 GB RAM, 5 GB storage, limited backups | Learning or testing |
| `standard` | 2 vCPU, 4 GB RAM, 50 GB storage, daily backups | Medium-load production applications |
| `high-availability` | 4 vCPU, 16 GB RAM, 200 GB storage, multiple replicas and failover | Systems requiring high availability |

These specifications are business examples. The OSB API does not require every broker to calculate CPU, RAM, or storage the same way. The broker defines the actual meaning of a plan and must enforce it consistently with what is published.

In the catalog, a service definition typically has these fields:

- `id`: stable service identifier.
- `name`, `description`: service name and description.
- `bindable`: indicates whether service instances support binding.
- `plans`: list of published plans.
- `plan_updateable`: indicates whether the broker supports changing the plan of a provisioned instance.
- `metadata`, `tags`, `requires`: supplementary information, categorization, and platform capability requirements.

A plan typically has `id`, `name`, `description`, `free`, `bindable`, `metadata`, and optionally parameter schemas. Exact fields depend on the OSB API version published by the broker. Do not use custom metadata to replace a protocol field that already has standard semantics.

Simplified catalog example:

```json
{
  "services": [
    {
      "id": "postgresql-service-v1",
      "name": "postgresql",
      "description": "Managed PostgreSQL service",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "postgresql-starter-v1",
          "name": "starter",
          "description": "For testing environments",
          "free": true,
          "bindable": true
        },
        {
          "id": "postgresql-standard-v1",
          "name": "standard",
          "description": "For medium-load production applications",
          "free": false,
          "bindable": true
        }
      ]
    }
  ]
}
```

`plan_updateable` lives on the service definition and describes whether a service instance's plan can be changed. If the broker publishes `true`, it must implement the corresponding update flow in the OSB API. If the broker does not support plan changes, do not advertise this capability merely so the marketplace displays an option.

## 2. Plan Identifiers and Data to Store

### 2.1. `plan_id` Is an Identifier, Not a Display Name

The platform sends `plan_id` in provision requests and may send a new `plan_id` in update requests. `plan_id` must remain stable throughout the plan's lifecycle. Display names, descriptions, displayed pricing, or metadata can evolve per policy, but changing `name` should not change the meaning of IDs already stored on instances.

Example:

| Attribute | Value |
|---|---|
| `service_id` | `postgresql-service-v1` |
| `plan_id` | `postgresql-standard-v1` |
| `name` | `standard` |
| Display name | `PostgreSQL Standard` |
| Configuration contents | 2 vCPU, 4 GB RAM, 50 GB storage |

In broker data, identify a plan by the `service_id` and `plan_id` pair, and preserve platform scope if the broker serves multiple platform instances. Do not use plan names as keys because names can collide across services or be edited for presentation purposes.

### 2.2. Storing the Selected Plan on the Service Instance

When provisioning succeeds or is accepted for processing, the broker must store enough information to manage the resource later:

| Suggested Data Field | Purpose |
|---|---|
| `platform_instance_id` | Platform scope owning the instance |
| `service_instance_id` | Instance ID sent by the platform |
| `service_id` | Selected service definition |
| `plan_id` | Plan selected at successful provision or update |
| `plan_revision` | Internal configuration version applied |
| `plan_snapshot` or configuration reference | Retains parameters required to operate legacy instances |
| `parameters` | User options sent on provision/update, with sensitive data excluded from logs |
| `status` | Resource and operation state |

`plan_revision` and `plan_snapshot` are internal data modeling suggestions, not mandatory OSB API fields. They are useful when the broker modifies the current plan configuration yet still needs to know the limits or rules under which an older resource was created. Do not store plaintext secrets in snapshots; store references to a secret manager or secure credential store.

Minimal table example:

```sql
CREATE TABLE service_plan_revision (
    service_id       VARCHAR(128) NOT NULL,
    plan_id          VARCHAR(128) NOT NULL,
    revision         INTEGER NOT NULL,
    lifecycle_state  VARCHAR(24) NOT NULL,
    configuration    JSON NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (service_id, plan_id, revision)
);

CREATE TABLE service_instance (
    platform_instance_id VARCHAR(128) NOT NULL,
    service_instance_id  VARCHAR(128) NOT NULL,
    service_id           VARCHAR(128) NOT NULL,
    plan_id              VARCHAR(128) NOT NULL,
    plan_revision        INTEGER NOT NULL,
    status               VARCHAR(24) NOT NULL,
    PRIMARY KEY (platform_instance_id, service_instance_id)
);
```

The DDL above illustrates keeping plan revisions and instance associations. JSON types, timestamp types, and key syntax must be adjusted for the actual database management system.

## 3. Adding a New Service Plan

Adding a new plan is typically a backwards-compatible change as long as existing plans retain their IDs and behavior. For instance, the broker adds `high-availability` for PostgreSQL while `starter` and `standard` instances keep running.

The workflow should include:

1. Define the required configuration and capabilities of the new plan: CPU, RAM, storage, backups, replication, network, or connection limits.
2. Assign a new, stable `plan_id` that has never been used for a plan with different semantics.
3. Update the catalog to publish the new plan with appropriate description, metadata, `free`, `bindable`, and parameter schemas.
4. Verify the broker can provision and bind instances with the new plan on each supported platform.
5. Release the catalog and monitor provision requests, operations, costs, and actual resources.

Adding a plan does not mean automatically migrating old instances to the new plan. Legacy instances remain tied to the `plan_id` selected by the platform. Change an instance's plan only when a valid update request arrives and the broker supports that capability.

Provision request example:

```http
PUT /v2/service_instances/db-prod-17?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-high-availability-v1",
  "organization_guid": "org-42",
  "space_guid": "space-17",
  "parameters": {
    "storage_gb": 200,
    "backup_retention_days": 30
  }
}
```

The broker must validate `service_id` and `plan_id`, verify the plan allows provisioning, validate parameters against schemas, and check platform capabilities. If the operation runs asynchronously, the broker stores the operation along with the requested plan before returning `202 Accepted`.

## 4. Retiring a Plan Without Losing Legacy Instances

Retiring a plan is a catalog and new-provisioning policy decision. For example, the `starter` plan is no longer suitable for production workloads or the provider wants customers to move to `standard`.

An internal lifecycle can use the following states:

| Internal State | Shown for New Provisions? | Manages Existing Instances? |
|---|---:|---:|
| `ACTIVE` | Yes | Yes |
| `DEPRECATED` | Depends on policy and marketplace | Yes |
| `RETIRED` | No | Yes |
| `PURGED` | No | Only after retention policy completes and no references remain needed |

These are internal administrative states. The OSB API does not define such a lifecycle enum for every broker. If you want the marketplace to display a deprecated badge, the broker can use metadata according to platform conventions, though you must not assume every platform understands that key.

When stopping new provisions, the broker can remove the plan from the `plans` list returned in the catalog or apply a compatibility policy suitable for the platform. Either way, the broker must still handle service instances already created from that plan. Never conclude that because a plan is no longer in the catalog, old instances can be dropped or do not require deprovisioning.

Key principles:

- Keep old plan records or configuration snapshots sufficient to read state, bind, update per policy, and deprovision.
- Check plan lifecycle during provisioning to reject creating new instances from retired plans.
- Look up historical plans when handling legacy instances; do not search only the currently public catalog list.
- Never delete `plan_id` from existing instance records.
- Keep deprovision logic functional even when the corresponding service or plan no longer appears in the catalog.
- Provide a communication and migration roadmap for users if a plan needs replacement.

Example: `starter` is retired, and the catalog no longer publishes this plan. An instance `db-lab-01` still stores `plan_id=postgresql-starter-v1`. When the platform sends `DELETE /v2/service_instances/db-lab-01`, the broker looks up the instance and historical plan record to reclaim resources. The broker does not require the old plan to still be active in the catalog to deprovision.

## 5. Changing Plans and Backwards Compatibility

Not all plan changes carry the same impact. Distinguish presentation changes, default configuration changes, and changes that could affect existing resources.

| Change Type | Example | Handling Approach |
|---|---|---|
| Presentation | Edit description, display name, documentation URL | Update metadata while keeping plan ID unchanged |
| Default config for new provisions | New instances receive 14-day backup retention instead of 7 | Assess whether a new revision is needed; old instances keep applied config |
| Existing resource limit changes | Increase RAM, storage, or replica count | Needs an explicit migration/update workflow; do not silently alter all instances |
| Commercial or contractual semantic changes | Major changes to quotas, SLAs, or pricing | Consider a new plan ID and transparent migration policy |
| Retiring a plan | Disallow new provisions from old plan | Hide/flag per policy; continue managing legacy instances |

If a change alters the meaning of a plan, creating a new plan ID is usually clearer and safer than reusing the old ID. A new ID lets the platform distinguish the new offering from previously created instances. Legacy instances retain the old ID until an approved transition workflow executes.

### 5.1. The `plan_updateable` Flag

The OSB API has the `plan_updateable` field on the service definition. This field indicates whether the service supports changing the plan of an already-provisioned service instance. If the broker advertises this capability, it must process update requests carrying a new `plan_id` according to the OSB API contract.

When `plan_updateable` is `false` or omitted, the platform should not assume users can change plans on existing instances. The broker must return an error per OSB API rules if it receives an unsupported plan change request and ensure no partial state is left behind.

When supported, the update endpoint takes the form:

```http
PATCH /v2/service_instances/db-prod-17?accepts_incomplete=true HTTP/1.1
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-standard-v2",
  "parameters": {
    "storage_gb": 100
  }
}
```

The broker must validate the service ID, target plan ID, instance state, update capability, and parameters. It must also check whether transitioning from the current configuration to the new plan is supported. For example, shrinking storage from 200 GB to 50 GB may not be feasible if existing data already exceeds the new limit.

### 5.2. Synchronous and Asynchronous Plan Changes

If a plan change finishes quickly, the broker can return a synchronous update response per the OSB API. If data migration, topology changes, replica creation, or resource resizing on Kubernetes/Cloud Foundry is required, the broker may need to process asynchronously when the platform sends `accepts_incomplete=true`.

Asynchronous flows should explicitly store both the current plan and target plan:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant DB as Operation Store
    participant W as Worker
    participant I as Infrastructure

    P->>B: PATCH instance, new plan_id
    B->>B: Validate plan and migration feasibility
    B->>DB: Save operation, old_plan, target_plan
    B-->>P: 202 Accepted + operation
    P->>B: GET last_operation
    B->>DB: Read state
    B-->>P: In progress
    W->>DB: Read operation
    W->>I: Execute migration/resize
    I-->>W: Result
    W->>DB: Commit new plan_id on success
    P->>B: GET last_operation
    B-->>P: Succeeded or Failed
```

Do not update the service instance's `plan_id` to the target plan right when receiving `PATCH` if the infrastructure has not yet completed the transition. Store `target_plan_id` in the operation; commit the active plan only once migration finishes. On failure, the broker must record the error, keep state consistent, and provide appropriate retry or rollback handling.

Update requests may be retried. The broker must enforce idempotency based on the service instance, operation, and current state; never trigger multiple migrations for the same transition just because the platform retried the request. The operation record should hold `platform_instance_id`, `service_instance_id`, `old_plan_id`, `target_plan_id`, normalized parameters, status, and timestamps.

## 6. Implementing Plan Management with Spring Cloud Open Service Broker

In Spring Cloud Open Service Broker, `Plan` represents a service plan in the catalog. `ServiceDefinition` holds the list of plans and plan update capability. The catalog service builds models from configuration or repositories; the provisioning/updating service uses the plan ID to select resource configurations.

Illustrative example building two plans:

```java
Plan starter = Plan.builder()
        .id("postgresql-starter-v1")
        .name("starter")
        .description("For testing environments")
        .free(true)
        .build();

Plan standard = Plan.builder()
        .id("postgresql-standard-v1")
        .name("standard")
        .description("For medium-load production applications")
        .free(false)
        .build();

ServiceDefinition postgres = ServiceDefinition.builder()
        .id("postgresql-service-v1")
        .name("postgresql")
        .description("Managed PostgreSQL service")
        .bindable(true)
        .planUpdateable(true)
        .plans(List.of(starter, standard))
        .build();
```

Builder names and data types may vary across library versions. Check the Javadoc of the dependency in use, especially for setting `planUpdateable`. The snippet shows the relationship: plans belong to a service definition; plan update capability is published at the service level.

### 6.1. Mapping Plan IDs to Internal Configuration

The provisioning service should use a dedicated component to look up plans and their configurations. Avoid scattering `if (planId.equals(...))` chains throughout controllers.

```java
public record PlanConfiguration(
        String serviceId,
        String planId,
        int revision,
        int cpu,
        int memoryGb,
        int storageGb,
        boolean highAvailability
) {}

@Service
public class PlanConfigurationService {

    private final PlanConfigurationRepository repository;

    public PlanConfigurationService(PlanConfigurationRepository repository) {
        this.repository = repository;
    }

    public PlanConfiguration requireProvisionable(String serviceId, String planId) {
        return repository.findActive(serviceId, planId)
                .orElseThrow(() -> new PlanNotAvailableException(serviceId, planId));
    }
}
```

`findActive` is suitable only for new provisions. For legacy instances, provide a method to look up historical revisions using instance data, even if the plan has retired. Separating these two lookup paths prevents the broker from accidentally rejecting deprovision just because a plan is no longer active.

### 6.2. Handling Update Requests

In the OSB integration controller, the framework converts the update request into the corresponding model and invokes the handling service. The business layer must receive the current service instance, target plan, and parameters to decide whether transition is possible.

Illustrative pseudocode:

```java
UpdateDecision validatePlanChange(
        ServiceInstance instance,
        String requestedPlanId,
        Map<String, Object> parameters) {

    if (!servicePolicy.isPlanUpdateable(instance.getServiceId())) {
        throw new PlanChangeNotSupportedException();
    }

    PlanConfiguration target = planConfigurationService
            .requireProvisionable(instance.getServiceId(), requestedPlanId);

    PlanConfiguration current = planConfigurationService
            .requireRevision(instance.getServiceId(),
                    instance.getPlanId(), instance.getPlanRevision());

    return migrationPlanner.plan(current, target, parameters);
}
```

This is pseudocode illustrating business responsibilities, not a mandatory method signature in Spring Cloud Open Service Broker. Implementing updates must follow the request/response models of the framework and OSB API version the application uses.

## 7. Managing Legacy Instances When Plans Change

This is an area easily overlooked when designing a catalog. The current catalog reflects options published at the present time; it is not the sole source for determining how already-existing resources were created.

Suppose the first release had plan `standard-v1` with 2 vCPU, 4 GB RAM, and 50 GB storage. A new release introduces `standard-v2` with 4 vCPU, 8 GB RAM, and 100 GB storage. After release, some instances still run `standard-v1`, while others run `standard-v2`.

The broker must:

1. Store the applied `plan_id` and revision on each instance.
2. Retain enough historical configuration to bind, update, and deprovision legacy instances.
3. Apply the new plan configuration only to newly provisioned instances or successfully migrated ones.
4. Never automatically alter quotas, pricing, or SLAs of legacy instances merely because the catalog was updated.
5. Have a clear migration plan and notification process if an old plan must be decommissioned.

For bindings, the broker must ensure generated credentials and endpoints match the instance's actual current resources, rather than defaulting to the latest active plan if the instance remains on an old revision. For deprovisioning, the broker must use the stored actual resource details to properly reclaim resources, even if the plan has disappeared from the catalog.

If provider infrastructure no longer supports a legacy configuration version, the broker needs a mandatory migration procedure or controlled exception handling. Deleting old plan records without migration leaves the broker without enough information to operate and reclaim resources.

## 8. Testing the Plan Lifecycle

Tests should cover both the new catalog and legacy resources:

- Catalog returns the right active plans with stable IDs and properly scoped metadata.
- New provision with an active plan succeeds; provision with a retired plan is rejected per policy.
- Instances provisioned before a plan was retired can still be polled for status, bound, and deprovisioned.
- Changing display names or descriptions does not alter stored plan IDs.
- When `plan_updateable=false`, plan change requests are rejected and instances remain untouched.
- When `plan_updateable=true`, `PATCH` with a valid target plan updates configuration properly and records the new revision.
- `PATCH` with a non-existent plan, schema-invalid parameters, or infeasible migration leaves instance state unchanged.
- For asynchronous updates, `last_operation` accurately reflects status; the active plan is committed only after migration succeeds.
- Retrying the same update request does not trigger duplicate migrations or duplicate resources.
- New plans do not interfere with binding or deprovisioning of instances on old plans.
- Catalog after retirement no longer publishes the plan for new provisions while retaining historical resource handling paths.

## 9. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `name` instead of `plan_id` as key | Renaming can break associations | Use stable IDs, store service ID and plan ID |
| Reusing a plan ID for a different configuration | Legacy instances may be misinterpreted | Issue a new ID when plan semantics change significantly |
| Deleting a plan from database upon retirement | Unable to manage or reclaim old instances | Retain historical revisions and instance references |
| Looking up plans only in active catalog | Deprovisioning legacy instances fails | Separate new-provision lookup from historical plan lookup |
| Publishing `plan_updateable=true` without handling PATCH | Platform displays a non-existent capability | Enable only when real migration/update exists |
| Switching plan ID before migration completes | Broker data mismatches infrastructure | Store target plan in operation and commit on success |
| Silently changing plan limits | Existing instances change unexpectedly | Use revisions, new plan IDs, or controlled migration |
| Treating deprecated metadata as a standard field | Other platforms may ignore it | Treat it as a custom convention and manage lifecycle internally |

## 10. Conclusion

Managing service plans means managing the lifecycle of a configuration contract selected by the platform when creating service instances. Assign stable plan IDs, publish active plans in the catalog, set `plan_updateable` to match actual capabilities, and store the applied plan ID and revision on each instance. When adding new plans, do not automatically move legacy instances; when retiring plans, continue supporting historical resources; and when changing plans, enforce controlled synchronous or asynchronous migration with idempotency and rollback support. This organization allows Spring Cloud Service Broker to evolve its catalog over time without losing the ability to operate instances already provisioned by the platform.
