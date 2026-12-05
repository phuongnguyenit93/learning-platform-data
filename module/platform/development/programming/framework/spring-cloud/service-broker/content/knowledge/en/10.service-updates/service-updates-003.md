# Distinguishing Plan Changes, Parameter Changes, and Context Updates

In the **SPRING_CLOUD_SERVICE_BROKER** module, a service broker receives service instance update requests according to the Open Service Broker API (OSB API). An update request may involve three different types of data: the selected service plan, broker-specific configuration parameters, and platform-provided context. These three types of data have distinct purposes, ownership, and operational impact.

Changing a plan can alter the service tier, quota, pricing, or resource type. Changing parameters can adjust settings such as storage size, backups, or connection limits without necessarily changing the plan. Context describes the platform environment or scope attached to the instance, such as organization, space, cluster, or namespace. If all three are lumped into a single configuration block, the broker can easily overwrite ownership data, apply the wrong migration, or lose metadata required to handle future requests.

This lesson focuses on how to parse an update request, accurately determine which parts changed, verify plan and platform capabilities, and implement a controlled update workflow in Spring Cloud Service Broker.

## 1. Three Types of Changes Have Different Meanings

Before processing the update endpoint, classify the incoming data:

| Change type | Representative data | Who decides | Common impact |
|---|---|---|---|
| Service plan change | **plan_id** | User or platform chooses target plan | Changes service tier, quota, features, pricing, or resource profile |
| Parameter change | **parameters** | User or client sends configuration per broker schema | Modifies instance attributes like storage, backup, retention, or connection limit |
| Context update | **context** | Platform supplies per integration environment | Adds or refreshes metadata about tenant, organization, space, cluster, namespace, or environment |

A single request may change only one type of data or combine multiple types. For example, a user transitions from a small plan to a standard plan while also increasing storage and enabling backups. A platform may also send the current context in an update request even when the user did not alter service configuration.

Do not assume that every update request implies a plan change. Nor should context be treated as a parameter set freely editable by end users. The broker must classify changes based on stored current state, request data, and OSB API rules.

## 2. Updating a Service Instance in the OSB API

The endpoint for updating a service instance is:

~~~http
PATCH /v2/service_instances/{instance_id}
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

If the broker needs to run the operation asynchronously, the platform may send the query parameter **accepts_incomplete=true** to indicate it accepts asynchronous workflows:

~~~http
PATCH /v2/service_instances/instance-7f3a?accepts_incomplete=true
~~~

An update request typically includes the following fields:

| Field | Meaning | How it is used |
|---|---|---|
| **service_id** | ID of the service offering | Identifies the instance's offering; must match the existing instance |
| **plan_id** | ID of the target plan | Sent when requesting a plan transition; broker verifies update capability |
| **parameters** | Configuration parameters | Validated against the plan's update schema and business rules |
| **context** | Platform context | Provides integration context associated with the update operation |
| **previous_values** | Certain pre-update values | Helps the broker see the prior state known to the platform, especially when handling plan transitions |

Specific optional fields and required conditions must be checked against the OSB API version supported by the broker. In business logic, the broker should clearly distinguish an absent field, a field present with an empty object, and a field present with new values.

Example request combining a plan change and parameters:

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "storage_gb": 100,
    "backup_enabled": true
  },
  "context": {
    "platform": "kubernetes",
    "cluster": "prod-cluster",
    "namespace": "payments"
  },
  "previous_values": {
    "service_id": "service-postgresql",
    "plan_id": "plan-small"
  }
}
~~~

Example changing only parameters while keeping the same plan:

~~~json
{
  "service_id": "service-postgresql",
  "parameters": {
    "backup_enabled": false,
    "connection_limit": 40
  }
}
~~~

In the second example, there is no new target plan ID. The broker must keep the current plan and select the update schema corresponding to that plan. Do not choose a default plan simply because the request omits a plan ID.

## 3. Changing the Service Plan: Changing the Service Tier

A service plan describes a tier or service configuration advertised in the catalog. Two plans may differ in CPU, RAM, storage capacity, connection count, backups, SLA, deployment region, or pricing.

Example:

| Attribute | Plan small | Plan standard |
|---|---:|---:|
| vCPU | 1 | 2 |
| RAM | 2 GB | 8 GB |
| Initial storage | 20 GB | 100 GB |
| Max connections | 50 | 200 |
| Automated backup | Optional | Included |
| Support scope | Development | Production |

When a user selects the standard plan for an instance currently running the small plan, the platform sends the target plan ID. The broker must verify whether the service offering advertises plan update capability.

### 3.1. plan_updateable Is a Capability for Plan Changes

In the catalog, a service can declare:

~~~json
{
  "id": "service-postgresql",
  "name": "postgresql",
  "bindable": true,
  "plan_updateable": true,
  "plans": [
    {
      "id": "plan-small",
      "name": "small"
    },
    {
      "id": "plan-standard",
      "name": "standard"
    }
  ]
}
~~~

**plan_updateable: true** indicates that the broker supports plan changes for the service offering per OSB API rules. Only declare this capability when the broker can genuinely execute and manage plan transitions.

Two things must be distinguished:

- **Parameter change:** modifies configuration per the instance's schema; does not necessarily change the plan.
- **Plan change:** moves the instance from its current plan to another plan; requires plan update support per the advertised capability.

A broker may support parameter updates without supporting plan transitions. In that case, the broker should not advertise **plan_updateable: true** merely because the update endpoint exists. Conversely, if it advertises plan update capability, the broker must properly handle plan transition requests and corresponding errors.

### 3.2. Checking Transition Compatibility

Not every pair of plans can transition between each other. The broker should maintain a compatibility matrix or per-offering policy:

| Current plan | Target plan | Illustrative decision | Reason |
|---|---|---|---|
| small | standard | Permitted | Resources can be scaled up in place |
| standard | enterprise | Conditionally permitted | Requires quota check and migration |
| enterprise | small | Rejected | Cannot shrink storage currently in use |
| region A plan | region B plan | Rejected or separate migration | Changing data locality carries high risk |

These are the broker's product rules, not a predefined transition list in the OSB API. The broker must determine which plans can transition, along with prerequisites, downtime, cost, and recovery procedures.

### 3.3. previous_values Helps Identify Prior State

**previous_values** may contain pre-update values known to the platform, such as service ID, plan ID, and certain platform context identifiers in relevant integrations. It helps the broker compare state before and after the update.

Do not treat **previous_values** as a complete repository of all prior configuration. Broker-custom parameters may not be present there. If old parameters need to be compared with new ones, the broker must read the stored instance state from its own database.

The broker also needs to verify whether the old values match the current record. If the platform sends a **previous_values.plan_id** that differs from the plan stored by the broker, a concurrent request, stale state, or synchronization issue may have occurred. Handle conflicts deliberately instead of silently overwriting.

## 4. Changing Parameters: Updating Instance Configuration

Parameters are custom configuration data defined by the broker. They can affect actual resources without necessarily changing the service plan.

For instance, within the same standard plan, a user might enable/disable backups, change the connection limit, or adjust log retention duration. These parameters are described in the catalog under the plan's update schema.

~~~json
{
  "schemas": {
    "service_instance": {
      "update": {
        "parameters": {
          "type": "object",
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 100,
              "maximum": 500
            },
            "backup_enabled": {
              "type": "boolean"
            },
            "connection_limit": {
              "type": "integer",
              "minimum": 10,
              "maximum": 200
            },
            "log_retention_days": {
              "type": "integer",
              "minimum": 1,
              "maximum": 90
            }
          },
          "additionalProperties": false
        }
      }
    }
  }
}
~~~

The update schema may differ from the create schema. For example, a region is chosen at instance creation and cannot be changed once data resides in that region. Storage may only be allowed to grow, not shrink below current usage. Therefore, never reuse the create schema verbatim for updates without reviewing lifecycle constraints and provider capabilities.

### 4.1. Do Not Conflate Parameters with Plans

Suppose an instance is on the standard plan with 100 GB of storage. The user asks to increase it to 150 GB via parameters. If the standard plan permits a range of 100 to 500 GB, the broker can keep the same plan and update the parameter.

If the user asks to switch to the enterprise plan, the plan ID must indicate the target plan. The broker checks plan transition capability, the new plan's limits, and any accompanying configuration changes.

A simple classification table:

| User request | Primary request field | Does the plan change? |
|---|---|---|
| Enable backups | **parameters.backup_enabled** | No |
| Increase storage within plan limits | **parameters.storage_gb** | No |
| Raise connection limit within same plan | **parameters.connection_limit** | No |
| Switch small to standard | **plan_id** | Yes |
| Switch plan and enable backups | **plan_id** and **parameters** | Yes |
| Change platform-managed namespace/tenant | **context** | Not inferred automatically |

### 4.2. Merge Rules and Omitted Values

The OSB API does not automatically define merge policies for every broker-custom parameter. The broker must explicitly specify how the **parameters** object is interpreted during an update.

A common policy is to update only the properties present in the request while preserving omitted properties. However, if the broker adopts this merge strategy, it must handle edge cases explicitly:

- An omitted field means keep existing value.
- A field sent with a new value means change it.
- A field sent as **null** is meaningful only if schema and business rules allow it.
- An empty object must not automatically mean clearing the entire configuration.
- Schema default values must not automatically overwrite current configuration during an update.

For example, a request containing only **backup_enabled** must not accidentally reset **storage_gb** to its default. The broker can store the normalized configuration in the instance record and apply a controlled patch to the existing record.

## 5. Updating Context: Platform-Owned Metadata

Context is an object provided by the platform to describe the environment or scope in which a service instance is created and managed. It can contain details like platform, organization, space, cluster, namespace, project, or tenant depending on the integration model.

Context serves a different role from parameters:

| Criterion | Parameters | Context |
|---|---|---|
| Source | User/client per broker-advertised schema | Platform per integration contract |
| Purpose | Configure the service | Describe platform environment and scope |
| Examples | storage, backup, connection limit | organization, space, cluster, namespace |
| Schema | Can publish JSON Schema in plan | Platform-specific structure |
| Ownership | Defined and validated by broker | Defined by platform; consumed by broker per contract |
| Impact | Resource configuration | Tenant scoping, policy, audit, or integration |

The OSB API treats context as platform-specific data. Brokers should avoid assuming all platforms share the same context structure. Cloud Foundry may send organization/space; a Kubernetes integration may send cluster/namespace or its own tenant metadata.

### 5.1. Context in an Update Request Is Not Parameters

If an update request includes a **context** field, the broker needs to understand that the platform is supplying context for this operation. Context may be used for routing, ownership scope validation, audit logging, or configuring provider-side integration.

Users must not be allowed to edit context as a way to transfer instance ownership. For example, changing namespace from `payments` to `finance` does not automatically mean the instance moves tenants. The broker must verify caller identity and stored ownership relationships while adhering to the platform adapter's semantics.

If the request omits context, the broker should retain stored context metadata per its policy. Do not replace context with an empty object or wipe out prior context just because the field was omitted. If the request sends a new context, the broker must determine whether it is the platform's current context, supplementary metadata, or an authorized change per the integration. Never infer meaning solely from the presence of a field.

### 5.2. Normalizing Context via a Platform Adapter

Context from multiple platforms can be translated into a single internal model:

~~~java
public record PlatformContext(
    String platform,
    String tenantId,
    String organizationId,
    String spaceId,
    String clusterId,
    String namespace
) {}
~~~

This is an illustrative model. Not all fields are present on every platform. The adapter can map relevant fields and preserve required raw metadata per retention policy.

Examples:

| Source | Possible context fields | Internal model |
|---|---|---|
| Cloud Foundry | organization GUID, space GUID | organizationId, spaceId |
| Kubernetes integration | cluster, namespace | clusterId, namespace |
| SaaS platform | tenant identifier, project | tenantId, project metadata |

The lifecycle coordinator should use the normalized context model for policy and auditing. It should not contain sprawling conditional branches keyed directly on raw field names from individual platforms.

## 6. Analyzing the Update Request Before Modifying Data

An update request can contain a plan ID, parameters, and context at the same time. The broker should translate the request into an explicit change description before calling the provider.

A workflow can follow these steps:

1. Authenticate the platform and check the OSB API version header.
2. Load the service instance by instance ID and verify caller authorization.
3. Verify `service_id` in the request matches the instance's offering.
4. Determine the current plan and target plan; treat it as a plan change only when the target plan ID differs from the stored plan.
5. If changing plans, check **plan_updateable**, target plan existence, and compatibility.
6. Select the appropriate update schema and validate parameters.
7. Normalize and inspect context via the platform adapter; verify tenant/ownership.
8. Compute the effective diff between the current state and requested state.
9. Check quota, provider capacity, downtime, migration requirements, and security policies.
10. Persist an operation or execute synchronously depending on capabilities and duration.

The analysis output can be an internal command:

~~~java
public record ServiceInstanceUpdateCommand(
    String instanceId,
    String currentPlanId,
    String targetPlanId,
    Map<String, Object> parameterChanges,
    PlatformContext platformContext,
    boolean planChanged,
    boolean parametersChanged,
    boolean contextChanged,
    long expectedVersion
) {}
~~~

The **planChanged**, **parametersChanged**, and **contextChanged** flags are the result of state comparison and should not be taken directly from whether the request included a field. For example, a platform resending the identical current context does not necessarily produce an actual change.

## 7. Provider-Safe Update Workflow

After analyzing the request, the broker must determine the order of provider changes. A plan change may require upgrading compute nodes, moving storage tiers, migrating data, or changing endpoints. A parameter change may only require updating configuration and reloading the service. A context update may only require refreshing internal metadata.

A typical workflow:

~~~mermaid
flowchart TD
    A["Receive PATCH update"] --> B["Authenticate and load instance"]
    B --> C["Compare plan, parameters, context"]
    C --> D["Validate schema and policy"]
    D --> E{"Plan changed?"}
    E -->|Yes| F["Check plan_updateable and compatibility"]
    E -->|No| G["Keep current plan"]
    F --> H["Build Update Command"]
    G --> H
    H --> I{"Long-running operation?"}
    I -->|No| J["Call provider and save result"]
    I -->|Yes| K["Persist operation and enqueue worker"]
    K --> L["Worker updates provider"]
    J --> M["Update instance state"]
    L --> M
    M --> N["Return OSB result"]
~~~

Do not update **currentPlanId** in the database to the new plan right upon receiving the request if the provider has not completed the migration. Store **desiredPlanId** or the target plan separately in the operation, while **currentPlanId** continues reflecting the effective state. Only when the provider confirms completion does the broker transition the instance state to the new plan.

If the provider partially succeeds and then fails, the broker must record the completed steps and decide on retry, compensation, or operator intervention. Never report the update as succeeded merely because the request was recorded.

## 8. Synchronous and Asynchronous Updates

A minor update can finish quickly—for example, changing a configuration parameter that takes effect immediately. A plan change or data migration may take a long time. The OSB API allows asynchronous workflows when the platform sends **accepts_incomplete=true** and the broker opts to process asynchronously.

### 8.1. Synchronous Update

When the operation finishes within the request, the broker returns a success response per the OSB API contract, typically **200 OK** with the appropriate update response body. The broker updates the final state only after the provider and internal metadata are consistent per product guarantees.

### 8.2. Asynchronous Update

When the platform accepts async, the broker can return **202 Accepted** along with an operation identifier. The platform polls the last operation endpoint:

~~~http
GET /v2/service_instances/{instance_id}/last_operation?operation=update-001
~~~

Operation states can be managed internally by the broker as follows:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> VALIDATING
    VALIDATING --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> RETRYING
    RETRYING --> IN_PROGRESS
    IN_PROGRESS --> FAILED
    RETRYING --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

Internal states must be mapped to OSB states understood by the platform, such as **in progress**, **succeeded**, or **failed**. Never expose custom internal states to the platform if they are not part of the response contract.

### 8.3. Idempotency and Duplicate Requests

The platform may resend an update on timeout or when no response is received. The broker must recognize the same operation by instance ID, operation type, request payload, and active operation.

Key principles:

- The same in-progress update request must not spawn two parallel migrations.
- A retry after the provider finished before the broker recorded the result must have a way to query provider state.
- A new request with a different target plan while a previous update is running should be blocked or queued per policy.
- A duplicate update request with the same desired state should return the appropriate result instead of repeating side effects.
- Use optimistic locking or version numbers to prevent two concurrent requests from overwriting each other.

## 9. Storing State Before, During, and After Update

To handle crashes and retries, the broker must store both the current state and update progress.

A simple model:

| Field | Purpose |
|---|---|
| **instance_id** | Platform-assigned instance identifier |
| **current_plan_id** | Currently effective plan |
| **desired_plan_id** | Target plan of the active operation, if any |
| **configuration** | Normalized and applied parameters |
| **platform_context** | Context needed for policies and integration |
| **version** | Record version for optimistic locking |
| **operation_id** | Current or most recent update operation |
| **lifecycle_state** | Lifecycle state of the instance |
| **updated_at** | Timestamp of last update |

An operation record should store the change type and outcome:

- Old plan and target plan.
- Sanitized changed parameters.
- Context needed for processing or auditing.
- Step-by-step provider status.
- Retry count, normalized error, and correlation ID.
- Start, completion, or failure timestamps.

Do not store secrets in operation payloads or logs unnecessarily. If the provider requires secrets to run a migration, reference a secret store using a secure ID or key.

## 10. Real-World Scenario: Upgrading PostgreSQL from small to standard

An application is running PostgreSQL on the small plan with 20 GB of storage. The operations team wants to upgrade to the standard plan, increase storage to 100 GB, and enable automated backups. The platform sends an update request containing the target plan, parameters, and current context.

The broker processes it in steps:

1. Load the instance by instance ID and confirm the owning tenant.
2. Identify the current plan as small and the target plan as standard.
3. Verify the service advertises **plan_updateable: true**.
4. Verify the standard plan exists and permits transitions from small.
5. Validate parameters against the target plan's update schema or defined migration rules.
6. Verify tenant quota and provider capacity in the deployment region.
7. Compare context with stored context; if it is merely the existing context resent, do not treat it as an ownership change.
8. Save the operation with current plan = small and desired plan = standard.
9. The worker calls the provider to scale resources and enable backups.
10. Once the provider confirms completion, the broker updates current plan, configuration, and version.
11. The platform polls `last_operation` until it receives **succeeded**.

If scaling storage succeeds but enabling backups fails, the broker must not mark the operation as succeeded. It needs to retry the backup step, run compensation if possible, or mark failure with the actual state so an operator can intervene. Broker state must accurately reflect what the provider actually did.

## 11. Context Updates in Cloud Foundry and Kubernetes Integrations

### 11.1. Cloud Foundry

Cloud Foundry context may contain organization and space identifiers along with platform-supplied metadata. During updates, the broker needs to preserve the link between the instance and its original platform scope for caller authentication and auditing.

If a request carries new context, the broker must interpret semantics per the Cloud Foundry integration in use. Do not automatically treat a change in organization or space as a request to move the service instance to another tenant. Ownership transfers, if supported by the product, must be a separate workflow with permission checks, data policies, and auditing.

### 11.2. Kubernetes

In a Kubernetes integration, context may carry cluster, namespace, or tenant identifiers. The broker can use those values to route provider adapters, determine quotas, or enforce policies.

If the namespace changes, the broker must verify that the calling controller or principal has permission on both the instance and the target scope according to a designed workflow. A namespace field in JSON is insufficient to prove authorization. Context should also never be used to carry passwords, tokens, or credentials.

### 11.3. Keeping Context Traceable

Regardless of platform differences, the broker should store the identifiers needed to answer:

- Which tenant or namespace was the instance created in?
- Which platform sent the update request?
- Is the caller authorized on that instance?
- Which context was used during provisioning?
- Does the context in the update differ from stored context?
- Was the change authorized and audited?

Normalizing context prevents the lifecycle coordinator from depending directly on the raw structure of individual platforms.

## 12. Mapping Updates to Spring Cloud Service Broker

Spring Cloud Open Service Broker provides abstractions to implement service instance update handling. Depending on the library version, the service layer may receive an **UpdateServiceInstanceRequest** and return the corresponding response. The request model supplies values such as service ID, plan ID, parameters, context, and previous values per the contract of the version in use.

A clean architecture should split into:

| Component | Responsibility |
|---|---|
| OSB API adapter | Receives PATCH requests, checks protocol, and maps requests |
| Catalog service | Looks up services, plans, capabilities, and schemas |
| Update application service | Classifies plan/parameter/context changes |
| Context adapter | Normalizes context per platform |
| Policy service | Checks permissions, quotas, and plan compatibility |
| Operation repository | Persists operations and states |
| Provider adapter | Executes changes at the provider |
| Instance repository | Stores current state and version |

Illustrative pseudocode:

~~~java
public UpdateResult update(UpdateServiceInstanceRequest request) {
    ServiceInstance instance =
        instanceRepository.requireById(request.getServiceInstanceId());

    authorization.requireCanUpdate(request.getContext(), instance);

    if (!instance.getServiceId().equals(request.getServiceDefinitionId())) {
        throw new InvalidServiceForInstanceException();
    }

    UpdateAnalysis analysis = updateAnalyzer.analyze(instance, request);

    if (analysis.planChanged()) {
        catalogPolicy.requirePlanUpdateable(analysis.serviceDefinition());
        planPolicy.requireCompatible(
            instance.getPlanId(),
            analysis.targetPlanId()
        );
    }

    parameterValidator.validateUpdate(
        analysis.targetPlan(),
        analysis.parameterChanges()
    );

    return updateCoordinator.execute(instance, analysis);
}
~~~

This is pseudocode demonstrating responsibilities, not fixed API signatures across all library versions. Getter names, response types, and sync/async mechanics must be verified against actual dependencies.

The key point is that the update analyzer distinguishes the three change groups. The update coordinator receives a validated plan and then chooses synchronous execution or creates a background operation. The provider adapter should not decide whether the caller is allowed to change plans or context; those decisions belong to the policy and application layers.

## 13. Testing the Change Matrix

Service instance updates have many request combinations. Test each change type individually as well as combined scenarios.

| Scenario | Expected result |
|---|---|
| No plan change, no parameter change, identical context | No unnecessary provider changes triggered |
| Valid parameter-only change | Keep current plan and apply configuration accurately |
| Parameters violate schema | Reject before creating operation or calling provider |
| Plan change when capability is unsupported | Reject per OSB contract |
| Compatible plan change | Execute migration and update plan upon success |
| Incompatible plan change | Return descriptive error |
| Both plan and parameters change | Validate against target plan and migration rules |
| Context omitted | Keep stored context per policy |
| Same context resent unchanged | Not treated as an ownership change |
| Context changes tenant/namespace | Check authorization and dedicated policy |
| Duplicate request while operation is running | Do not execute two updates in parallel |
| Two concurrent updates | One request proceeds or conflicting request is rejected cleanly |
| Provider fails midway | Record actual state, retry, or compensate |
| Provider succeeds but broker crashes before persisting state | Reconciliation recovers state without repeating side effects |

Essential tests to include:

- **Unit tests:** classify `planChanged`, `parametersChanged`, and `contextChanged`.
- **Schema tests:** validate parameters against the right plan and operation.
- **Policy tests:** plan compatibility, quota, tenant ownership, and capabilities.
- **Contract tests:** PATCH requests and responses per OSB API.
- **Async tests:** 202, operation key, last operation, and retries.
- **Concurrency tests:** optimistic locking and preventing parallel updates.
- **Recovery tests:** crash window between provider side effects and database commit.

## 14. Design Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Treating every update as a plan change | Falsely rejects parameter updates or runs wrong migrations | Compare old plan ID and target plan ID |
| Using **plan_updateable** to gate all update types | Wrongly restricts parameter updates | Apply capability only to plan changes |
| Reusing the create schema for updates | Permits immutable fields or rejects valid ones | Advertise and validate a separate update schema |
| Treating context as parameters | Users could pass out-of-scope platform data | Handle context via platform adapter and policies |
| Overwriting context with empty object when omitted | Loses ownership or audit metadata | Distinguish absent, empty, and populated |
| Trusting **previous_values** as the sole authoritative state | Stale requests can overwrite newer data | Cross-check with state store and version |
| Updating current plan before provider completes | Broker database reports inaccurate state | Store desired state in operation; commit current state on success |
| Running two migrations in parallel | Resource corruption or data loss | Lock per instance and use optimistic locking |
| Non-idempotent retries | Creates duplicate side effects | Use operation keys and provider reconciliation |
| Not persisting step-by-step state | Hard to recover when provider fails mid-flight | Persist operation progress and compensation state |

## 15. Pre-Release Checklist for Update Functionality

Before advertising the broker's update capability, verify:

- [ ] The catalog declares **plan_updateable** accurately reflecting real plan-change support.
- [ ] The broker distinguishes plan changes, parameter changes, and context updates.
- [ ] `service_id` in the request matches the instance's service offering.
- [ ] The target plan exists and has compatibility rules with the current plan.
- [ ] Parameters are validated against the update schema of the right plan.
- [ ] Policies for absent, empty, null, and default values are defined.
- [ ] `previous_values` is used for cross-checking, not as a replacement for the state store.
- [ ] Context is normalized and validated per platform; changing tenants solely by editing JSON is disallowed.
- [ ] Quotas, provider capacity, downtime, and migrations are checked before side effects.
- [ ] Update requests are protected by idempotency and concurrency control.
- [ ] Async operations have durable state and a `last_operation` endpoint.
- [ ] The current plan transitions to the new plan only when the provider update reaches a guaranteed succeeded state.
- [ ] Mid-flight failures have retry, compensation, or reconciliation strategies.
- [ ] Logs and audits include correlation IDs without exposing secrets.
- [ ] Unit, contract, async, concurrency, and recovery tests are in place.

Plan changes, parameter changes, and context updates can all appear in the same update request, but each must be handled according to its true meaning. When the broker compares the request with stored state, checks capabilities and schemas, validates context per platform, and orchestrates the provider through recoverable operations, update functionality preserves consistency across the platform, service broker, and actual resources.
