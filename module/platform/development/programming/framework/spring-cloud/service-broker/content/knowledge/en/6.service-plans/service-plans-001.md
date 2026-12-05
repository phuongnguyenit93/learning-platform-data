# Service Plan Modeling and Mapping Plans to Infrastructure Resources

In the Open Service Broker API (OSB API), a **service plan** is a provisioning option belonging to a service that the broker publishes in its catalog. A plan describes the configuration tier, features, or limits that a consumer can select. When the platform requests provisioning, the broker uses the `service_id` and `plan_id` pair to identify the exact service option, then maps this public option to the actual configuration and resources on the underlying infrastructure.

In the `SPRING_CLOUD_SERVICE_BROKER` module, a plan is a critical boundary between the product contract and the technical implementation. Users need to see stable, understandable choices such as `starter`, `standard`, or `production`; the broker needs to translate each choice into CPU, RAM, storage, backup policies, availability levels, and limits suited to the backend. Good design preserves the meaning of a plan across deployments while allowing infrastructure providers or SKUs to change without altering the contract with the platform.

## 1. Service Plans in the OSB API Catalog

A service definition represents a type of service that the broker provides, such as PostgreSQL or Redis. The service definition contains a list of selectable plans. Each plan has a stable ID and metadata describing that option.

Simplified catalog example:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database service",
      "bindable": true,
      "plan_updateable": true,
      "plans": [
        {
          "id": "plan-postgresql-starter",
          "name": "starter",
          "description": "For development environments",
          "free": true
        },
        {
          "id": "plan-postgresql-standard",
          "name": "standard",
          "description": "For general-purpose applications",
          "free": false
        },
        {
          "id": "plan-postgresql-production",
          "name": "production",
          "description": "For systems requiring high availability",
          "free": false
        }
      ]
    }
  ]
}
~~~

In the example:

- `service_id` identifies the PostgreSQL service definition.
- `plan_id` identifies a specific option within that service.
- `name` and `description` help users understand the option.
- `free` is metadata indicating whether the plan is advertised as free; it is not a billing mechanism or a quota enforcement substitute for the broker.
- `bindable` describes whether the service supports binding.
- `plan_updateable` advertises the ability to change an instance's plan after provisioning. The broker must still validate the request and actual transition feasibility.

A plan is not a standalone service. A plan only has meaning in relation to the service that contains it. Therefore, the broker must validate both IDs when receiving a request. Do not look up a plan solely by display name or assume a globally unique plan ID if the catalog and internal data allow services to have separate namespaces.

## 2. Plans Describe Product Options, Not Server Names

A plan can represent one or more attributes of a service:

| Attribute Group | Examples | Resource Impact |
|---|---|---|
| Compute capacity | vCPU, RAM, CPU limits | Select appropriate node or VM tier |
| Storage | Capacity, disk type, IOPS | Select storage class or volume profile |
| Availability | Replicas, multi-zone, failover | Create topology or HA configuration |
| Backup and recovery | Backup schedule, retention, PITR | Enable corresponding backup policy |
| Performance | Connection count, throughput, IOPS | Apply service quotas and limits |
| Security | Encryption, network isolation, audit | Select security policy or profile |
| Operational support | Monitoring, maintenance window | Configure agents and maintenance schedules |

For example, a `production` plan might have 4 vCPU, 16 GB RAM, 500 GB storage, daily backups, and HA. However, you should not name a plan `db.m6i.xlarge` or `disk-premium-500` if that name only reflects a single provider's SKU. When switching cloud providers, that SKU may no longer exist even though the `production` product commitment remains unchanged.

A plan should describe **the service level the broker commits to**, while the mapping layer decides how to fulfill that commitment on a specific infrastructure. Some attributes may be hard limits, while others are targets or enabled features. Plan documentation should state this clearly so users do not mistake an illustrative value for an SLA guarantee.

## 3. Distinguishing Plans from Parameters and Quotas

These three concepts are related but serve different purposes.

| Concept | Role | Example |
|---|---|---|
| Service plan | Service tier option published and managed by the broker | PostgreSQL `standard` |
| Provision parameters | Per-instance customization within plan limits | Database name, collation, extension configuration |
| Tenant quota/entitlement | Permissions or limits a tenant is allowed to use | Max 5 instances, 2 TB total storage |

If the `standard` plan provides a default storage capacity of 100 GB and allows scaling up to 250 GB, `storage_gb` can be an optional parameter in the service schema. The broker must verify that this value does not exceed plan limits or the tenant quota.

Parameters should not be used to replace plans. If users can arbitrarily send `cpu=64`, `memory=256Gi` without the broker checking them against the plan, the catalog is no longer a trustworthy contract. Conversely, you should not create a new plan for every database name or minor setting when they are merely customization parameters.

The execution rule can be expressed as:

~~~text
effective_configuration =
    merge(
        service_defaults,
        selected_plan_profile,
        validated_provision_parameters,
        tenant_policy_overrides
    )
~~~

The precedence order and which fields are allowed to be overridden must be clearly defined. Tenant policy should not permit bypassing security or capacity limits that the broker has committed to.

## 4. Plan Data Model and Internal Configuration

The broker should separate public plan metadata from the internal configuration used to provision resources.

### Public Metadata

Information in the catalog may include:

- A stable ID for the plan.
- User-facing name and description.
- Display metadata such as category, icon, documentation, or supplementary details.
- Free status if advertised.
- Parameter schemas supported for provision/update, depending on capabilities and API version.
- Attributes related to service capabilities published at the service level.

This metadata is part of the contract with the platform. Do not expose infrastructure credentials, internal node names, management addresses, cloud accounts, or implementation details not intended for consumers.

### Internal Configuration

Internal configuration maps a plan ID to a technical profile:

~~~yaml
service:
  id: svc-postgresql
  plans:
    plan-postgresql-starter:
      profile: postgres-dev
      limits:
        cpu: "1"
        memory: 2Gi
        storage: 20Gi
        connections: 30
      features:
        highAvailability: false
        backup: false

    plan-postgresql-standard:
      profile: postgres-general
      limits:
        cpu: "2"
        memory: 8Gi
        storage: 100Gi
        connections: 150
      features:
        highAvailability: false
        backup: true

    plan-postgresql-production:
      profile: postgres-ha
      limits:
        cpu: "4"
        memory: 16Gi
        storage: 500Gi
        connections: 500
      features:
        highAvailability: true
        backup: true
        pointInTimeRecovery: true
~~~

This is an illustrative configuration. In a real application, profiles can be stored in a database, environment-specific configuration files, a configuration service, or a policy module. Avoid duplicating values across multiple places without synchronization rules.

Separating metadata from profiles provides three benefits:

1. The catalog can keep names and semantics stable while backend profiles are tuned for the infrastructure.
2. The broker can select different profiles by region, platform, or tenant while still validating the same plan ID.
3. Permission to read the catalog does not imply permission to read deployment configurations or internal secrets.

## 5. Mapping Plans to Infrastructure Resources

Basic mapping flow:

~~~mermaid
flowchart TD
    C["OSB provision request"] --> V["Validate service_id + plan_id"]
    V --> E["Check tenant entitlement and quota"]
    E --> P["Resolve plan profile"]
    P --> O["Apply region/platform overrides"]
    O --> A["Build effective resource specification"]
    A --> D["Backend adapter"]
    D --> R["Cloud / Kubernetes / Database infrastructure"]
    R --> S["Persist resource ID and plan snapshot"]
~~~

Each step has a distinct responsibility:

1. **Validate selection:** confirm the service exists, the plan belongs to the service, and the plan is permitted for use.
2. **Check entitlement:** determine whether the tenant or platform has permission to provision this plan.
3. **Resolve profile:** look up the technical configuration bound to the plan ID.
4. **Apply environment variants:** select the corresponding region, zone, storage class, or SKU.
5. **Validate parameters:** apply user-requested values within profile and quota limits.
6. **Build resource specification:** produce a provider-independent intermediate model.
7. **Invoke backend adapter:** translate the specification into concrete APIs or manifests.
8. **Persist result:** save the backend resource ID, plan ID, applied configuration, and operation status.

### Example: PostgreSQL Across Different Backends

The same `plan-postgresql-production` plan can be deployed in different ways:

| Environment | Illustrative Technical Mapping |
|---|---|
| Cloud provider A | Managed PostgreSQL tier with HA, 500 GB disk |
| Cloud provider B | Database cluster with primary/standby, encrypted storage |
| Kubernetes | Operator creates StatefulSet/cluster, 500 GiB PVC, replicas, and backup policy |
| Private cloud | VM profile, volume profile, and internal backup system |

These configurations do not have to be identical at the SKU level, but they must meet the same product criteria published by the plan. If a backend cannot fulfill the HA or backup requirements of the production plan, the broker should not silently downgrade features. It must choose another backend, reject provisioning, or publish a catalog/capability matching that environment.

### One Plan Can Map to Multiple Profiles

In multi-region or multi-platform environments, mappings may include additional conditions:

~~~yaml
mappings:
  plan-postgresql-production:
    defaultProfile: postgres-ha-standard
    targets:
      aws-ap-southeast-1: postgres-rds-ha
      azure-southeastasia: postgres-flex-ha
      kubernetes-cluster-a: postgres-operator-ha
~~~

Internal target names should not be embedded in public plan IDs. The broker can use `platform_id`, region, backend capability, and tenant policy to select the mapping. Selection rules must be deterministic and auditable so the same request does not unexpectedly pick backend A at one time and backend B at another.

## 6. Resource Specification as the Boundary Between Plan and Backend

If plan logic calls each provider's API directly, the application quickly accumulates conditional branches and becomes difficult to test. A good approach is to create an intermediate resource specification model.

Java example:

~~~java
public record DatabaseResourceSpec(
    String engine,
    String version,
    int cpu,
    int memoryGiB,
    int storageGiB,
    int maxConnections,
    boolean highAvailability,
    BackupPolicy backupPolicy,
    String region,
    String networkProfile
) {}
~~~

A configuration service is responsible for transforming the validated service/plan/parameters into a specification:

~~~java
DatabaseResourceSpec resolveDatabaseSpec(
        PlanProfile profile,
        ProvisionParameters parameters,
        TenantPolicy policy,
        DeploymentTarget target) {

    int storage = parameters.storageGiB() != null
        ? parameters.storageGiB()
        : profile.defaultStorageGiB();

    if (storage < profile.minimumStorageGiB()
            || storage > profile.maximumStorageGiB()) {
        throw new InvalidProvisionParametersException(
            "storage_gb is outside the selected plan limits");
    }

    policy.assertStorageAllowed(storage);

    return new DatabaseResourceSpec(
        profile.engine(),
        profile.engineVersion(),
        profile.cpu(),
        profile.memoryGiB(),
        storage,
        profile.maxConnections(),
        profile.highAvailability(),
        profile.backupPolicy(),
        target.region(),
        target.networkProfile()
    );
}
~~~

This is a modeling example, not a built-in Spring Cloud Service Broker API. Class and field names should be adapted to the broker's domain.

The backend adapter receives the specification and translates it into concrete commands:

~~~java
public interface DatabaseProvisioner {
    ProvisionedDatabase provision(
        DatabaseResourceSpec specification,
        String idempotencyKey
    );

    void update(
        String backendResourceId,
        DatabaseResourceSpec targetSpecification
    );

    void deprovision(String backendResourceId);
}
~~~

With this approach, the plan resolution layer does not need to know which REST API, Kubernetes CRD, or database management command the provider uses. The adapter is responsible for mapping the specification to the backend and translating errors into business error types that the orchestrator understands.

## 7. Handling Plans During Provisioning

When receiving a provision request, the broker does not merely store `plan_id`. It needs to resolve and persist enough data to manage the resource later.

A reference sequence:

1. Authenticate platform and tenant.
2. Look up the service definition.
3. Verify that the plan ID belongs to the selected service.
4. Check that the tenant has entitlement and quota.
5. Resolve the plan profile by target and configuration version.
6. Validate parameters against schema and limits.
7. Build the resource specification.
8. Create the operation and record the idempotency key.
9. Call the backend or enqueue an asynchronous job.
10. Persist the backend resource ID, plan snapshot, and result.

Request example:

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-postgresql-standard",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 150,
    "backup_retention_days": 14
  }
}
~~~

Suppose the standard plan allows storage from 50 to 250 GB and retention up to 30 days. The request is valid if the tenant has sufficient quota. If the user requests 1,000 GB or 365-day retention, the broker must reject it with an appropriate validation error, even if the backend is capable of creating larger resources.

### Storing the Plan Snapshot

When provisioning completes, the instance should retain:

- Selected service ID and plan ID.
- Metadata or profile version used.
- Actual resource specification created.
- Backend provider, region, and resource ID.
- Normalized parameters, excluding sensitive values if any.
- Tenant ownership and operation state.

The snapshot helps the broker know what configuration an existing instance was created with even if the current plan profile changes. You should not simply look up the latest configuration on every update or deprovision, as that could cause the broker to misinterpret running resources.

## 8. Changing Plans and Configuration Compatibility

A service can advertise plan update support through its service metadata. However, advertising that capability does not guarantee that every pair of plans can be transitioned between.

Examples:

| Current Plan | Target Plan | Possible Required Handling |
|---|---|---|
| starter | standard | Increase CPU/RAM, expand storage, enable backup |
| standard | production | Switch topology to HA, create replicas, configure PITR |
| production | standard | Reduce resources, check storage/connection counts and HA requirements |
| production | starter | May be unsupported due to feature loss or capacity reduction |

The broker should maintain a transition matrix or policy engine to decide:

- Which plan pairs are allowed to transition.
- Whether the transition can be performed in place or requires migration.
- Whether downtime is involved.
- Whether a backup is required before transitioning.
- The order of backend changes and state updates.
- How to roll back or compensate when a step fails.

Do not simply change `plan_id` in the database before the backend actually satisfies the target configuration. In an asynchronous operation, the instance may enter an `UPDATING` state and the operation must reflect progress to the platform. Only after backend confirmation should the broker update the active plan and new snapshot.

### Plan Versioning

Plan IDs should be stable and not reused for a different meaning. If a change significantly alters configuration, limits, or product commitments, consider creating a new plan ID/version.

Examples:

- `plan-postgresql-standard-v1`: 2 vCPU, 8 GB RAM, 100 GB storage.
- `plan-postgresql-standard-v2`: changed backup policy or connection limits.

You can keep the display name `standard` in the catalog if internal versioning supports it, but the broker must have clear migration rules for existing instances. Removing a plan from the catalog does not mean deleting the historical configuration needed to manage existing resources.

## 9. Plans, Entitlements, and Per-Tenant Quotas

Not every tenant is allowed to use every plan. The broker can enforce entitlements at the tenant, organization, platform, or commercial contract level.

Examples:

| Tenant | Allowed Plans | Quota |
|---|---|---|
| Development | starter, standard | Max 10 instances, 1 TB storage |
| Business | standard, production | Max 30 instances, 10 TB storage |
| Enterprise | All plans | Custom limits per contract |

The catalog can publish a shared plan list or filter by platform/tenant if the integration model allows. Regardless of the approach, the broker must verify entitlement at provision and update time. Do not rely on a plan appearing in the catalog to conclude that the caller is authorized to use it.

Quotas may cover instance count, total CPU, RAM, storage, binding count, connection count, or projected cost. Include resources currently being created or updated so two concurrent requests do not both see available quota and exceed the limit. You can hold a reservation within the same transaction as the operation, then confirm or release it when the operation completes or fails.

## 10. Mapping Plans to Kubernetes and Managed Services

### Kubernetes

A plan can be mapped to a resource profile for an operator:

~~~yaml
apiVersion: database.example.io/v1
kind: PostgreSQLCluster
metadata:
  name: orders-db
spec:
  instances: 3
  resources:
    requests:
      cpu: "4"
      memory: 16Gi
  storage:
    size: 500Gi
    storageClass: premium-encrypted
  backup:
    enabled: true
    retentionDays: 14
~~~

The broker does not necessarily create a StatefulSet or PVC directly. If the backend uses an operator, the adapter can create the custom resource and wait for readiness. The `production` plan will map to replica count, resource requests, storage class, and backup policy. Illustrative fields must be adjusted to match the actual CRD.

### Managed Databases

For managed databases, the adapter can translate the specification into API parameters such as compute tier, storage, availability zone, backup retention, and encryption. The concrete SKU should be chosen in the per-region/provider mapping. The broker persists the provider resource ID so it can retrieve, update, and deprovision later.

### When a Backend Cannot Fulfill a Plan

If a target does not support a required feature, the broker has several options:

- Do not publish that plan in that target's catalog.
- Reject provisioning with an understandable error.
- Select another approved backend that fulfills the same commitment.
- Only use a fallback if product policy permits and the user is clearly informed.

Do not silently map a production plan to a smaller configuration just to make the request succeed.

## 11. Plans, Asynchronous Processing, and Idempotency

Provisioning or updating resources can take several minutes. The broker must record the selected plan and profile before enqueuing the job.

An operation record may contain:

~~~json
{
  "operation_id": "op-7831",
  "instance_id": "orders-db-prod",
  "service_id": "svc-postgresql",
  "plan_id": "plan-postgresql-production",
  "plan_profile_version": "2026-03",
  "target": "kubernetes-cluster-a",
  "status": "PENDING"
}
~~~

The worker processing the operation must use the same plan snapshot and resource specification that were resolved. If it only stores the plan ID and reads the latest configuration when the job runs, a configuration change while queued could cause the request to execute with a different profile than the one confirmed.

The idempotency key should combine tenant/platform scope, operation type, instance ID, and a fingerprint of the service/plan/parameters selection. When a duplicate request arrives, the broker returns the saved operation or result. If the same ID arrives with a different plan or parameters, the broker must detect the conflict and apply API rules rather than creating a second resource.

When the backend successfully creates a resource but the broker loses connection before persisting the result, the adapter needs to support reconciliation via the idempotency key, external resource tag, or another stable identifier. This ensures retries do not create duplicate databases or clusters.

## 12. Securing Plan Configuration

Plan profiles often contain sensitive information about infrastructure or policies. The broker must separate catalog read permissions from internal configuration administration permissions.

- Do not include credentials, tokens, management endpoints, or secret account IDs in the catalog.
- Do not allow parameters to override security fields such as network isolation, encryption, or tenant ownership.
- Enforce entitlement and quota server-side, even if the catalog already filters plans.
- Grant backend credentials only the minimum required permissions.
- Store secrets in a secret manager; resource specifications and snapshots must not store passwords or tokens.
- Audit changes to plan profiles, provider mappings, quotas, and entitlements.
- Support rolling back profile configuration, while assessing the impact on already-provisioned instances.
- Restrict permissions to modify plan configurations in production environments.

If a profile includes attributes such as network, encryption key, or backup destination, verify they belong to the right tenant and do not allow clients to pass another tenant's resource ID as a replacement.

## 13. Structuring Implementation in Spring Cloud Service Broker

A Spring application can separate responsibilities into components:

~~~text
broker/
  catalog/
    CatalogConfiguration
    ServiceDefinitionProvider
  plans/
    PlanProfile
    PlanResolver
    PlanEntitlementService
    PlanCompatibilityService
  lifecycle/
    ServiceInstanceOrchestrator
    ProvisionOperationHandler
    UpdateOperationHandler
  resource/
    DatabaseResourceSpec
    ResourceSpecFactory
  backend/
    DatabaseProvisioner
    KubernetesDatabaseAdapter
    ManagedDatabaseAdapter
  persistence/
    ServiceInstanceEntity
    PlanSnapshotEntity
    OperationEntity
~~~

Key responsibilities:

- Catalog provider builds service definitions and plan lists for the platform to query.
- Plan resolver finds the profile corresponding to the service/plan and deployment target.
- Entitlement service checks whether the tenant is permitted to use the plan.
- Resource spec factory combines the plan profile with valid parameters.
- Orchestrator manages state and idempotency.
- Backend adapter creates or modifies concrete resources.
- Persistence stores the plan selection, snapshot, and backend resource reference.

Spring Cloud Service Broker provides abstractions for integrating the catalog and OSB API lifecycle handlers. Exact class names, catalog configuration approaches, and interfaces depend on the library version. Therefore, place plan domain logic in a dedicated service and use an adapter to connect to the request model of the version in use, rather than coupling mapping logic directly to framework details.

A conceptual provision flow:

~~~mermaid
sequenceDiagram
    participant Platform
    participant Broker as Spring Cloud Broker
    participant Plan as Plan Resolver
    participant Store as State Store
    participant Adapter as Backend Adapter
    participant Infra as Infrastructure

    Platform->>Broker: PUT service_instances
    Broker->>Plan: Resolve service_id + plan_id
    Plan-->>Broker: Plan profile + version
    Broker->>Plan: Check entitlement, quota, parameters
    Plan-->>Broker: Effective resource specification
    Broker->>Store: Save operation + plan snapshot
    Broker-->>Platform: Accepted / operation token
    Broker->>Adapter: Provision specification
    Adapter->>Infra: Create resource
    Infra-->>Adapter: Backend resource ID
    Adapter-->>Broker: Provision result
    Broker->>Store: Save resource ID + active plan
    Platform->>Broker: GET last_operation
    Broker-->>Platform: Operation succeeded
~~~

## 14. Testing the Plan Model and Mapping

Testing should focus on the correctness of the plan contract and the resulting created resources.

| Case | Test Data | Expected Result |
|---|---|---|
| Valid plan | Service and plan exist, plan belongs to service | Profile is resolved |
| Plan does not belong to service | Send plan ID from another service | Reject request |
| Non-existent plan | ID not in catalog | Valid selection error |
| Tenant lacks entitlement | Tenant selects restricted production plan | Reject before calling backend |
| Parameter within limits | 150 GB storage with plan allowing 50–250 GB | Valid specification created |
| Parameter exceeds limits | 1 TB storage when plan max is 250 GB | Reject without calling backend |
| Region-based mapping | Same plan in two regions | Appropriate profile chosen while preserving plan meaning |
| Backend lacks capability | Target does not support required HA | Do not silently downgrade |
| Profile changes while job queued | Operation recorded old profile version | Worker uses saved snapshot |
| Provision retry | Same ID and fingerprint | No duplicate resource created |
| Valid plan update | Plan pair with supported migration | Update follows defined workflow |
| Unsupported plan update | Plan pair without transition path | Reject before changing state/backend |
| Mid-way backend failure | Resource partially created then times out | Safe retry/compensation and reconcilable |

Both unit tests for PlanResolver/ResourceSpecFactory and integration tests with a simulated backend adapter should be written. For every published plan, test data should verify that the profile resolves, parameters are bounded, and the generated specification satisfies the documented features.

## 15. Common Design Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Using provider SKU as public plan ID | Hard to switch providers or regions | Use product-meaningful plan IDs, map SKUs internally |
| Mixing plans with parameters | Catalog no longer bounds options | Separate service tier from instance customization |
| Storing only current plan ID | Cannot reconstruct old instance config after profile changes | Persist profile version and snapshot |
| Checking permissions only in catalog | Direct requests can bypass entitlement | Enforce checks at provision and update |
| Mapping production plan to lower config | Violates feature and performance commitments | Verify capabilities, reject or choose suitable target |
| Changing plan by editing metadata | State and backend out of sync | Use update workflow and operations |
| Allowing parameters to exceed plan limits | Tenant may consume beyond quota | Validate server-side and reserve quota |
| Using new config for old jobs | Result mismatches original selection | Capture snapshot when creating operation |
| Deleting a plan still used by instances | Loses ability to manage existing resources | Unpublish while retaining necessary historical metadata |

## 16. Principles to Remember

A service plan is a product option published by the broker to the platform. It needs a stable ID, a clear description, and verifiable limits. During provisioning, the broker maps the service/plan pair to a technical profile, combining validated parameters, entitlements, quotas, and target to produce a resource specification for the backend.

Keep these boundaries clear:

- The catalog publishes the meaning and capabilities of a plan.
- The plan profile describes the internal technical configuration.
- Parameters customize an instance within plan limits.
- Entitlements and quotas determine whether a tenant may use a plan.
- The resource specification serves as the contract between the business layer and the backend adapter.
- The plan snapshot enables managing existing resources when configurations or providers change.
- The update workflow manages plan transitions and asynchronous state.

With this separation, Spring Cloud Service Broker can maintain a stable OSB API contract while mapping plans to managed databases, Kubernetes operators, or private infrastructure. Users select an understandable service tier; the broker is responsible for turning that choice into resources within the right limits that can be safely tracked, updated, and reclaimed.
