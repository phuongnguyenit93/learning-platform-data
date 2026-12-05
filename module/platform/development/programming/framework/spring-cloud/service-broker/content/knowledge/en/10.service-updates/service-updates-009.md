# Maintenance via maintenance_info When Supported by Framework and Platform

A service broker may need to update software, security patches, configuration, or the engine version of a backing service after a service instance has already been provisioned. For example, a PostgreSQL instance running on an older engine version needs to be upgraded to a patched release. This is maintenance on an existing resource, distinct from creating a new instance or moving a user to a different service plan.

The Open Service Broker API (OSB API) includes a `maintenance_info` field on plan metadata so the broker can advertise maintenance versions. When the API version, framework, and platform all support this field, the platform can use it to identify the target maintenance version and send corresponding update requests to the broker. The broker is responsible for executing the work on actual resources, persisting state, and reporting results per the OSB contract.

This lesson explains the meaning of `maintenance_info`, how to advertise it in the catalog, how to accept maintenance requests in the update flow, compatibility conditions across framework and platform, and how to organize safe, retryable, observable maintenance operations.

## 1. What Problem Does maintenance_info Solve?

A service plan describes a service tier such as PostgreSQL small or PostgreSQL production. Over time, the provider may release new engine versions, security patches, or operational configurations. Those changes may need to be rolled out to existing service instances.

If the broker only publishes the initial catalog with no way to express maintenance versions, the platform has difficulty knowing that a plan now has a newer maintenance version. The broker also needs a consistent way to receive maintenance requests without turning every patch into a new service plan.

`maintenance_info` provides maintenance metadata attached to a plan. This metadata tells the platform which maintenance version the broker currently advertises. When maintenance is needed, the platform can forward the target version information to the broker through an update request if all components in the stack support it.

For example, a PostgreSQL production plan can advertise:

~~~json
{
  "id": "postgres-production-plan-id",
  "name": "production",
  "description": "PostgreSQL production",
  "maintenance_info": {
    "version": "2026.11.2",
    "description": "Security patches and PostgreSQL minor update"
  }
}
~~~

In this example, `2026.11.2` is a broker-managed maintenance version string. It can represent a patch, engine version, or a tested maintenance bundle. The broker must clearly define what version values mean in its product.

`maintenance_info` is metadata describing a maintenance version. Changing catalog metadata does not automatically upgrade databases, restart workloads, or alter provider resources. Changes on an instance occur only when the platform sends an appropriate request and the broker executes it successfully.

## 2. Location of maintenance_info in the Catalog

In the OSB API, `maintenance_info` is attached to a service plan. A service may have multiple plans, and each plan can advertise its own maintenance info.

Abbreviated catalog example:

~~~json
{
  "services": [
    {
      "id": "postgres-service-id",
      "name": "postgresql",
      "description": "PostgreSQL database service",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "postgres-small-plan-id",
          "name": "small",
          "description": "Small plan",
          "maintenance_info": {
            "version": "2026.11.2",
            "description": "PostgreSQL security patch"
          }
        },
        {
          "id": "postgres-production-plan-id",
          "name": "production",
          "description": "Production plan",
          "maintenance_info": {
            "version": "2026.11.2",
            "description": "Security patches and minor update"
          }
        }
      ]
    }
  ]
}
~~~

Meaningful fields:

| Field | Meaning |
|---|---|
| `maintenance_info` | Metadata describing the plan's maintenance version |
| `maintenance_info.version` | Maintenance version code advertised by the broker |
| `maintenance_info.description` | Brief summary of the maintenance release's contents or purpose |

Versions should be managed stably and meaningfully within the scope of a plan. Descriptions help operators understand the change, but should not expose sensitive internal details or vulnerability exploit specifics.

Do not use the plan's display name as the maintenance version code. A plan ID identifies the service tier; a maintenance version identifies the maintenance state of that tier. The two values have different lifecycles.

## 3. Distinguishing Maintenance from Plan Changes

Both maintenance and plan changes can travel through the service instance update flow, yet their goals differ.

| Criterion | Maintenance via `maintenance_info` | Plan change |
|---|---|---|
| Goal | Apply a maintenance release or patch | Change service tier or resource sizing |
| Service ID | Usually unchanged | Usually unchanged within same service |
| Plan ID | Can remain unchanged | Changes to another plan |
| Example | Upgrade PostgreSQL from an older minor release to a patched one | Switch from `small` plan to `production` |
| Primary metadata | Maintenance version | Target plan ID and parameters |
| Resource impact | Depends on maintenance contents | Typically changes per plan specs |

A PostgreSQL production instance can remain on the production plan after an engine upgrade. In that case, the plan ID does not need to change; the applied maintenance info updates from the old version to the new version.

Conversely, if a user wants more CPU, memory, or storage from another plan, that is a plan change. The broker must process it under plan update rules and check corresponding quotas.

Avoid creating a new plan for every patch. Doing so bloats the catalog, complicates user choices, and makes managing existing instances harder.

## 4. Compatibility Conditions Across OSB API, Framework, and Platform

`maintenance_info` is useful only when the entire path supports it. Check three layers:

1. Whether the OSB API version used by the platform and broker defines `maintenance_info` in the catalog and update requests.
2. Whether the Spring Cloud Open Service Broker version in use has models and binding support to read and publish maintenance metadata.
3. Whether the platform understands that metadata and has a mechanism to send maintenance update requests.

The `X-Broker-API-Version` header indicates the API version used by the client per the OSB contract. Never assume simply adding a property in YAML will make an older platform understand or send it in requests.

### 4.1. Checking Framework Capabilities

Before implementing, verify the documentation and APIs of the exact Spring Cloud Open Service Broker version in your project:

- Whether the plan model includes a maintenance info field.
- Whether the plan builder or constructor provides a way to set maintenance info.
- Whether the update request model exposes maintenance info to handlers.
- How the framework serializes metadata into the catalog and deserializes the field in update requests.
- Whether limitations or differences exist across library versions.

Class and builder method names may change between library versions. Do not copy snippets from another release without confirming the actual API.

### 4.2. Checking Platform Capabilities

A platform may support basic OSB API operations without implementing maintenance workflows. Verify:

- Whether the platform reads `maintenance_info` from the catalog.
- Which maintenance version the platform stores or compares per instance.
- Whether the platform can send `maintenance_info` in update requests.
- Whether operators can proactively trigger or schedule maintenance.
- How the platform handles asynchronous updates and `last_operation`.
- Whether the platform enforces downtime, retry, or user notification policies.

Do not assume every platform automatically triggers updates as soon as the catalog publishes a new version. How a platform consumes metadata, displays notices, or coordinates maintenance depends on the platform's implementation and operational policies.

### 4.3. Contract Testing Before Enabling

Test in a staging environment with a test plan and test instance. Confirm that the catalog returns the expected metadata, the platform sends the expected request, the broker receives the expected target version, and the handler executes the right action.

If any component does not support this field, use a dedicated maintenance process suited to that platform. Never return false success for a request the broker does not understand or cannot execute.

## 5. Declaring maintenance_info in Configuration

Maintenance versions can be managed alongside the application's catalog configuration. Example using an internal namespace:

~~~yaml
broker:
  catalog:
    services:
      - id: postgres-service-id
        name: postgresql
        description: PostgreSQL database service
        bindable: true
        plan-updateable: true
        plans:
          - id: postgres-production-plan-id
            name: production
            description: PostgreSQL production plan
            maintenance-info:
              version: "2026.11.2"
              description: "PostgreSQL security patch"
~~~

This is an application-chosen YAML structure for configuration storage. The OSB API uses the JSON field name `maintenance_info`; Spring Boot can bind the YAML key `maintenance-info` to Java properties via relaxed binding rules.

A configuration class can represent this metadata:

~~~java
public record MaintenanceInfoConfig(
        String version,
        String description) {
}

public record PlanConfig(
        String id,
        String name,
        String description,
        MaintenanceInfoConfig maintenanceInfo) {
}
~~~

The example shows illustrative DTOs. The application must register and bind these classes with `@ConfigurationProperties` under the active namespace, and validate versions before publishing the catalog.

Do not put per-instance progress info in the catalog. The catalog describes the plan's target maintenance version; which version a given instance has applied must be stored separately in service instance data.

## 6. Mapping Metadata to Spring Cloud Open Service Broker Plans

Once configuration is bound, the broker's `CatalogService` or adapter maps DTOs into the framework's catalog models.

In library versions that include a maintenance info model, mapping logic can be structured like this:

~~~java
// Illustrative example; verify model and builder names
// against the Spring Cloud Open Service Broker version in use.

MaintenanceInfo maintenanceInfo = MaintenanceInfo.builder()
        .version(planConfig.maintenanceInfo().version())
        .description(planConfig.maintenanceInfo().description())
        .build();

Plan plan = Plan.builder()
        .id(planConfig.id())
        .name(planConfig.name())
        .description(planConfig.description())
        .maintenanceInfo(maintenanceInfo)
        .build();
~~~

If your framework version lacks the corresponding model or builder, check whether upgrading the library is feasible or use a compatible adapter. Do not inject an out-of-contract JSON field assuming the framework will serialize it.

After building the catalog, inspect the catalog endpoint response to verify:

- The plan has the correct ID and name.
- `maintenance_info.version` holds the expected value.
- The description accurately reflects the maintenance release.
- Metadata is returned under the right plan.
- No secrets, provider credentials, or sensitive internal data appear in the response.

The catalog advertises the target state. Which instances have received the patch is recorded in the broker's datastore.

## 7. Tracking Applied Maintenance Versions per Instance

The broker should store the applied maintenance version for each service instance. When the catalog moves to a new version, the broker can identify which instances remain on older versions and require action.

Example fields added to the service instance record:

| Field | Purpose |
|---|---|
| `applied_maintenance_version` | Maintenance version confirmed as applied on the resource |
| `target_maintenance_version` | Version currently requested to be applied |
| `maintenance_state` | Current maintenance status |
| `maintenance_operation_id` | Internal maintenance operation ID |
| `maintenance_started_at` | Start timestamp |
| `maintenance_completed_at` | Most recent completion timestamp |
| `maintenance_error_code` | Sanitized error code if failed |

History can be stored in a separate table if tracking multiple maintenance runs is needed:

~~~sql
CREATE TABLE service_instance_maintenance (
    operation_id VARCHAR(255) PRIMARY KEY,
    service_instance_id VARCHAR(255) NOT NULL,
    previous_version VARCHAR(100),
    target_version VARCHAR(100) NOT NULL,
    state VARCHAR(40) NOT NULL,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    error_code VARCHAR(100),
    FOREIGN KEY (service_instance_id)
        REFERENCES service_instance(service_instance_id)
);
~~~

Do not look solely at the current catalog version and assume every instance is up to date. An instance may be mid-maintenance, failed, awaiting a schedule, or blocked from upgrading by specific constraints. Actual state must be tracked per instance.

If versions are arbitrary strings, the broker should check equality against the stored target version rather than assuming lexicographical ordering. If your product needs ordering comparisons, define an explicit version format and comparator.

## 8. Receiving Maintenance Requests via Updates

When the platform sends an update request containing maintenance info, the handler must distinguish a maintenance request from plan or parameter changes.

General processing flow:

1. Receive the instance ID and update request payload.
2. Look up the service instance, verifying tenant and current state.
3. Read target `maintenance_info` if present in the request.
4. Check whether the target version is advertised by the current plan and supported by the broker.
5. Check whether the instance is eligible for maintenance.
6. Create a maintenance operation and save the target version.
7. Execute the maintenance procedure on the provider.
8. Verify the resource operates on the new version.
9. Update `applied_maintenance_version` and instance state.
10. Return a synchronous or asynchronous update response per the OSB contract.

Illustrative request example:

~~~http
PATCH /v2/service_instances/instance-123
Content-Type: application/json
X-Broker-API-Version: <supported-OSB-API-version>
~~~

~~~json
{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-production-plan-id",
  "maintenance_info": {
    "version": "2026.11.2",
    "description": "PostgreSQL security patch"
  }
}
~~~

Actual request structure must align with the OSB API and framework version. In particular, never assume every Spring Cloud Open Service Broker release binds `maintenance_info` identically.

The handler should clearly handle these cases:

- Request without `maintenance_info`: process as a standard update per contract.
- Request with the already-applied version: return a result consistent with an already-completed operation, avoiding rerunning maintenance.
- Request with a valid, newer target version: start or resume a maintenance operation.
- Request with a version not advertised by the plan: reject with an explainable error.
- Instance already running another maintenance operation: do not start a conflicting operation.

## 9. Separating Plan Update Logic from Maintenance Logic

An update request may involve plan changes, parameter changes, or maintenance. The broker must determine which changes are requested and supported.

Examples:

| Current plan ID | Requested plan ID | Maintenance version | Interpretation |
|---|---|---|---|
| `production` | `production` | new version | Maintenance on the same plan |
| `small` | `production` | absent | Plan upgrade |
| `small` | `small` | absent | Parameter update on the same plan |
| `small` | `production` | new version | May combine plan upgrade and maintenance; ordering and support must be explicitly defined |

If a single request combines multiple change types, the broker must define execution order and compensation. For example, scaling compute succeeds while engine maintenance fails; the broker must save step-by-step state rather than marking the entire request succeeded.

In many systems, keeping plan upgrades and maintenance separate reduces complexity. If an OSB request changes multiple fields, the handler must still interpret the full intent and never silently drop a requested change.

## 10. Designing a Safe Maintenance Workflow

Maintenance can cause downtime, disrupt connections, or alter data state. The broker should check preconditions before starting.

Typical required steps:

- Verify the instance is `ACTIVE` with no conflicting operation.
- Confirm the target version is supported for the current plan and provider.
- Check maintenance windows or downtime policies if enforced by the system.
- Check capacity, backups, replicas, and upgrade prerequisites.
- Notify or coordinate with the platform according to integration capabilities.
- Create an operation record before calling the provider.
- Take a backup or snapshot when required by the procedure.
- Apply the patch or upgrade step by step.
- Verify health, connectivity, and data after maintenance.
- Update the applied version only after verification succeeds.

Example internal state machine:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> MAINTENANCE_REQUESTED
    MAINTENANCE_REQUESTED --> PRECHECK
    PRECHECK --> BACKUP
    PRECHECK --> FAILED
    BACKUP --> APPLYING
    BACKUP --> FAILED
    APPLYING --> VERIFYING
    APPLYING --> FAILED
    VERIFYING --> ACTIVE: Verification succeeded
    VERIFYING --> FAILED: Verification failed
    FAILED --> PRECHECK: Retry or recovery
    ACTIVE --> [*]
~~~

State names represent an illustrative internal model. You can add `WAITING_FOR_WINDOW`, `ROLLING_BACK`, or `NEEDS_OPERATOR` if real workflows demand them. The crucial rule is never returning the instance to `ACTIVE` before the provider reaches a ready state.

## 11. Asynchronous Maintenance and last_operation

Database upgrades, cluster changes, or image updates can take several minutes. If the platform permits asynchronous operations, the broker can accept the request, persist an operation, and return an in-progress status.

During maintenance:

- Store the maintenance operation and target version in a durable state store.
- Disallow another conflicting update operation on the same instance.
- Track the provider operation ID if returned by the provider.
- Update progress and error state inside the broker.
- Report status via `last_operation` per the OSB contract.
- Upon completion, verify the provider and update the applied version.

Illustrative status table:

| Operation state | Meaning |
|---|---|
| `ACCEPTED` | Broker received the request |
| `PRECHECK` | Checking preconditions |
| `BACKUP_IN_PROGRESS` | Backing up or taking snapshot |
| `APPLYING` | Applying patch |
| `VERIFYING` | Running post-maintenance verification |
| `SUCCEEDED` | Maintenance completed and verified |
| `FAILED` | Maintenance failed |
| `RECOVERY_REQUIRED` | Requires recovery workflow or operator intervention |

If the platform does not accept asynchronous processing, the broker must execute synchronously within suitable bounds or respond per OSB rules. Never return success while work is still running.

## 12. Idempotency and Retries During Maintenance

The platform may retry an update due to timeouts or dropped connections. The provider may also time out even though maintenance already started. The broker must prevent running the same patch multiple times or recording the wrong version.

An idempotency key can combine:

~~~text
service_instance_id + operation_type + target_maintenance_version
~~~

Example:

~~~text
instance-123:MAINTENANCE:2026.11.2
~~~

For the same instance and target version:

- If the operation already `SUCCEEDED`, return the appropriate result without re-running.
- If the operation is running, continue tracking the active operation.
- If the operation failed at a retryable step, resume from a recoverable state.
- If the version is already applied at the provider before the broker recorded it, reconcile with the provider instead of rerunning.
- If a new request asks for a different version while an older operation runs, handle per conflict policy instead of running in parallel.

Use a provider idempotency key if the API supports one. Otherwise, the broker must persist operation IDs, tags, or metadata to query actual resource state before resending commands.

Do not treat every timeout as a confirmed failure. A timeout only indicates the broker did not receive a response within the wait window. The provider may still be executing maintenance. Before retrying side-effecting commands, query the operation or resource status.

## 13. Rollback and Recovery When Maintenance Fails

Not every patch can be rolled back. Some database upgrades change data formats or internal schemas, making reverting to older releases unsafe.

Before maintenance, determine:

- Whether software rollback is possible.
- Which point in time snapshots/backups can restore to.
- Whether data migration or format conversion is required.
- If only one node in a cluster was upgraded, how to handle the remaining nodes.
- When rollback is impossible, what state the instance enters and what intervention is needed.

If maintenance fails, the broker must not update `applied_maintenance_version` to the target version. It can retain the old version if the provider confirms the resource reverted to the old version; if state is unknown, mark `UNKNOWN` or `RECOVERY_REQUIRED` and block unsafe actions.

Operation records should retain the last completed step, provider operation ID, normalized error, and required recovery metadata. Never write secrets or raw provider logs containing sensitive data into error fields.

## 14. Downtime-Controlled Maintenance and Rolling Maintenance

Some backing services can upgrade without stopping the entire service, such as multi-node database clusters or replicated services. The broker can coordinate with the provider to perform rolling maintenance node by node.

A rolling procedure may include:

1. Identify nodes or replicas eligible for upgrade.
2. Verify remaining replicas can serve traffic.
3. Upgrade one node or switch primary roles per provider procedure.
4. Check replication lag and health.
5. Proceed to the next node.
6. Verify the entire cluster is on the target version.

Not all providers support rolling upgrades or zero downtime. The broker must advertise service characteristics accurately and never promise zero downtime when the provider does not guarantee it.

If a maintenance window is needed, the broker can store a `WAITING_FOR_WINDOW` state or the platform can manage schedules externally. Scheduling and sending requests must follow the platform's real capabilities; the `maintenance_info` field itself is not a scheduler.

## 15. Example Maintenance Handler in Spring Cloud

At the application layer, separate OSB request handling from the maintenance business service. The handler reads request fields, while `MaintenanceService` handles validation, operation persistence, and calling the provider.

Pseudocode example:

~~~java
public Mono<UpdateServiceInstanceResponse> updateServiceInstance(
        UpdateServiceInstanceRequest request) {

    var maintenanceInfo = request.getMaintenanceInfo();

    if (maintenanceInfo != null) {
        return maintenanceService.apply(
                        request.getServiceInstanceId(),
                        maintenanceInfo.getVersion())
                .map(result -> UpdateServiceInstanceResponse.builder()
                        .build());
    }

    return planUpdateService.update(request)
            .map(result -> UpdateServiceInstanceResponse.builder()
                    .build());
}
~~~

This is an illustrative structure, not a signature usable verbatim across all releases. Verify interfaces, response types, maintenance info models, and support in the project's Spring Cloud Open Service Broker version.

`MaintenanceService` should carry these responsibilities:

- Look up the instance and verify ownership.
- Confirm the target version is advertised for the current plan.
- Verify the instance has no conflicting operation.
- Create a durable operation with an idempotency key.
- Invoke the provider adapter to run maintenance.
- Track asynchronous operations if applicable.
- Verify the resource and update the applied version.
- Map errors to responses or `last_operation` per OSB contract.

Do not cram all backup, upgrade, polling, and rollback logic inside the handler method. Layer separation simplifies testing and swapping providers.

## 16. Managing Multiple Plans and Multiple Providers

A service broker may back PostgreSQL with multiple providers or deployment types. The same maintenance version does not necessarily apply across all providers.

Example:

| Service plan | Provider | Maintenance version | Contents |
|---|---|---|---|
| PostgreSQL production | Provider A | `2026.11.2-a` | Engine patch on schedule A |
| PostgreSQL production | Provider B | `16.4-r3` | Minor update on schedule B |
| PostgreSQL small | Kubernetes operator | `16.4-operator-2` | Image and operator update |

If the same service plan is served by multiple providers, the broker must decide how catalog metadata is advertised. You can separate services or plans per provider if users need an explicit choice; or keep a unified plan while having the broker resolve target version policies per instance provider.

Never apply a version from Provider A to an instance running on Provider B if the two systems use different version conventions. The provider adapter should be responsible for checking upgrade feasibility and translating the target version into concrete commands.

## 17. Security and Maintenance Access Control

Maintenance can change engines, restart services, or impact data. Because this is a high-impact operation, the broker must authenticate requests and restrict access.

Principles to enforce:

- Accept requests only from authenticated platforms.
- Verify tenant ownership and instance ID.
- Apply only versions advertised by the broker or permitted by policy.
- Disallow clients from sending arbitrary untested provider versions.
- Audit who or which platform requested it, which instance, and which version.
- Protect provider credentials and secrets during API calls.
- Never write sensitive data to logs or error responses.
- Restrict permissions of the service account executing maintenance.

If an organization has a maintenance approval process, approvals can be required at the platform or governance workflow before sending updates. Never assume every client allowed to provision is allowed to trigger production maintenance.

## 18. Common Mistakes When Implementing maintenance_info

| Symptom | Possible cause | Resolution |
|---|---|---|
| Catalog does not return `maintenance_info` | Framework model or mapper does not yet support it | Check library version and catalog mapping |
| Platform does not recognize new version | Platform or API version does not support the field | Check headers and OSB client capabilities |
| Update request lacks `maintenance_info` | Platform lacks maintenance flow or request violates contract | Inspect actual requests and platform docs |
| Broker receives invalid version | Client sent a version not advertised by the plan | Validate versions at the broker |
| Maintenance runs repeatedly after timeout | Missing idempotency or failing to check old operation | Key by instance and target version |
| Catalog shows new version, instance unpatched | Only metadata changed; no maintenance request arrived | Coordinate updates per platform capabilities |
| Broker reports success while provider stays on old version | State updated before verification | Commit applied version only after health checks |
| Plan update mistaken for maintenance | Handler fails to separate plan changes from maintenance | Branch logic based on request data |
| Provider times out and broker retry starts a second run | Failed to check provider operation status | Store provider operation ID and reconcile |
| Maintenance failed yet applied version updated | Target version persisted too early | Store target separately; commit only after success |
| Concurrent update hits instance | Missing lock or state transition check | Use optimistic locking or operation locks |

## 19. Releasing a Maintenance Version

When releasing a new maintenance version, follow this sequence:

1. Identify affected plans and providers.
2. Define the target version and what it represents.
3. Test the patch in a staging/test environment.
4. Identify compatibility, downtime, backup, and rollback requirements.
5. Update `maintenance_info` in the catalog.
6. Verify the catalog response and confirm the platform reads the metadata.
7. Coordinate with the platform to send update requests per schedule or governance workflow.
8. Broker validates the instance and target version.
9. Execute maintenance synchronously or asynchronously.
10. Verify the provider, update the applied version, and finalize the operation.
11. Monitor errors, unpatched instances, and pending operations.
12. Save audits and close the maintenance wave once completion criteria are met.

Roll out by instance cohorts or tenants if supported by the provider. Phased rollouts reveal errors early and limit blast radius. The catalog can advertise the target version first, while timing and rollout pace are coordinated with the platform and operational policies.

## 20. Implementation Checklist

- [ ] Confirmed OSB API version on platform and broker supports `maintenance_info`.
- [ ] Spring Cloud Open Service Broker version has required models and bindings.
- [ ] Platform can read the catalog and send `maintenance_info` in update requests.
- [ ] Catalog publishes accurate `version` and `description` on corresponding plans.
- [ ] Versions are managed stably with clear comparison conventions.
- [ ] Broker stores applied version per service instance.
- [ ] Handler distinguishes maintenance from plan and parameter changes.
- [ ] Requests are checked for ownership and target version validity.
- [ ] Maintenance operations are durably saved before calling the provider.
- [ ] Retries do not create duplicate maintenance runs.
- [ ] Provider operation ID is stored for asynchronous operations.
- [ ] `last_operation` reflects actual status.
- [ ] Proper backups, prechecks, health checks, and recovery workflows exist.
- [ ] Applied version is updated only after verification succeeds.
- [ ] Audits, metrics, and unpatched-instance reporting are in place.
- [ ] Tested on staging with the exact target platform and framework.

`maintenance_info` allows a broker to advertise plan-bound maintenance versions and provides a clean way to exchange maintenance targets when the OSB API, framework, and platform all support it. The catalog only announces the target version; the broker must still execute work on real resources, track state per instance, handle retries, and verify outcomes. By clearly separating maintenance from plan changes, managing versions durably, and orchestrating operations safely, a service broker can deliver patches and operational updates to running instances in a controlled manner.
