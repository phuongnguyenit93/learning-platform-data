# Mapping Plans and Parameters to Provider API Requests

A service broker publishes services and service plans according to the Open Service Broker API (OSB API), yet actual resources are usually created by another system: a cloud provider, managed database, Kubernetes operator, or internal infrastructure platform. The broker must translate the product choice sent by the platform into technical requests that the backend understands. This task is mapping plans and parameters to the provider's API.

In the **SPRING_CLOUD_SERVICE_BROKER** module, it is necessary to keep the meaning of service plans stable in the catalog while allowing each provider to represent resources in its own way. A `production` plan can be implemented as a managed database tier on the cloud, a custom resource managed by a Kubernetes operator, or a database cluster in a private cloud. Consumer parameters are validated against schemas, plan limits, tenant policies, and backend capabilities before becoming fields in provider requests.

## 1. From the OSB Contract to Infrastructure APIs

The platform should not have to know which provider the broker uses or how backend requests are structured. The platform selects a service and plan and sends parameters according to the public contract. The broker is responsible for interpreting that selection and executing provisioning.

Overall flow:

~~~mermaid
flowchart TD
    A["OSB provision request"] --> B["Resolve service_id + plan_id"]
    B --> C["Validate parameters by schema"]
    C --> D["Resolve tenant policy and quota"]
    D --> E["Select provider target and capabilities"]
    E --> F["Build normalized resource specification"]
    F --> G["Map specification to provider request"]
    G --> H["Call provider API / Kubernetes API"]
    H --> I["Track long-running operation"]
    I --> J["Persist resource identity and plan snapshot"]
~~~

Each step has a distinct responsibility:

1. Look up the service and plan published by the broker.
2. Validate parameters against the corresponding schema.
3. Check tenant entitlement, quota, and policy.
4. Select the provider account, region, cluster, or deployment target.
5. Build an intermediate, provider-independent resource specification.
6. Translate the specification into a specific request or manifest.
7. Call the backend, handle the response, and track long-running work.
8. Save the resource ID, effective configuration, and mapping version used.

If the OSB handler directly constructs provider JSON strings from request parameters, business logic becomes tightly coupled to the backend. A provider change could impact the catalog, validation, and lifecycle handlers. Separating the mapping layer allows the broker to swap backends without forcing the platform to change how it selects plans.

## 2. Distinguishing Service Plan, Parameters, and Provider SKU

Three concepts must be kept distinct:

| Concept | Meaning | Example |
|---|---|---|
| Service plan | Service tier the broker publishes to the platform | PostgreSQL Production |
| Parameters | Consumer-supplied options to configure the instance | storage_gb = 500, database_name = orders |
| Provider SKU/profile | How the provider represents infrastructure capacity | db.m6i.xlarge, Premium SSD, storage class premium |

A plan represents the broker's product commitment, such as compute capacity, storage, backup, HA, or connection limits. A SKU is an implementation detail that can vary by provider, region, and time. Parameters are only allowed to customize attributes permitted by the service and plan contract.

For example, the PostgreSQL Production plan may commit to:

- Minimum 4 vCPUs and 16 GiB RAM.
- Default storage of 500 GiB.
- Daily backups with 14-day retention.
- Failover capability or HA topology.
- Storage encryption and TLS connections.

One provider can fulfill this using a specific managed database SKU; another provider can use a node pool, persistent volume, and operator. The broker should not expose internal SKUs as plan IDs if users need a stable product selection across multiple backends.

Parameters such as database name or storage size must not freely exceed plan limits. If the plan only allows 100–500 GiB, a 2 TiB request must be rejected before calling the provider API, even if the provider supports larger storage.

## 3. Designing the Internal Plan Profile

Each public plan should be linked to an internal profile. The profile contains technical attributes and policies for building the resource specification.

Illustrative YAML example:

~~~yaml
service:
  id: svc-postgresql
  plans:
    plan-postgresql-production:
      profileVersion: "2026-01"
      capabilities:
        highAvailability: true
        backup: true
        pointInTimeRecovery: true
        encryptionAtRest: true
      compute:
        minimumVcpu: 4
        memoryGiB: 16
      storage:
        defaultGiB: 500
        minimumGiB: 100
        maximumGiB: 2000
      backup:
        defaultRetentionDays: 14
        maximumRetentionDays: 35
      connection:
        maximumConnections: 500
~~~

This is an illustrative internal configuration, not a standard OSB API schema. Profiles can be stored in a database, configuration repository, or configuration management service. Versioning profiles is necessary because already provisioned instances must continue to be managed using the selections applied to them, even when new profiles are rolled out.

A profile should describe capabilities and limits at the product level and does not necessarily include every provider-specific field. Provider-specific mapping is managed at the next layer.

### Why Are Profile Versions Needed?

Suppose an instance was created with profile version `2026-01` using a 14-day backup retention. Later, the broker releases profile `2026-02` with a 30-day backup policy. A worker processing an older operation should not inadvertently read the new configuration.

When accepting a provision request, the broker saves the profile version and resolved resource specification into the operation or instance snapshot. The worker uses that snapshot to execute the exact accepted request. Subsequent update operations can adopt the new profile version according to a published migration policy.

## 4. Parameter Schemas by Service and Plan

The OSB catalog can publish parameter schemas for create/update operations if the broker supports them. The server must still perform validation; you cannot assume the platform always validates schemas.

Abbreviated schema example:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "database_name": {
      "type": "string",
      "minLength": 1,
      "maxLength": 40,
      "pattern": "^[a-z][a-z0-9_]*$"
    },
    "storage_gb": {
      "type": "integer",
      "minimum": 100,
      "maximum": 2000
    },
    "backup_retention_days": {
      "type": "integer",
      "minimum": 1,
      "maximum": 35
    },
    "region": {
      "type": "string",
      "enum": ["ap-southeast-1", "ap-southeast-2"]
    }
  },
  "required": ["database_name"]
}
~~~

The schema above is an illustrative example. In practice, limits should be generated from the plan profile or corresponding policy so that the catalog and server-side validator do not drift apart.

Validation consists of multiple layers:

- JSON data types and structure.
- Required fields, unsupported fields, and null values.
- Min/max, enum, pattern, and size constraints.
- Cross-field relationship rules.
- Service plan limits.
- Tenant entitlement and quota.
- Capabilities of the selected provider target.

For example, `backup_retention_days` is only valid when the plan enables backups; `storage_gb` must not be smaller than already-used storage during an update operation; `region` must be in the target list allowed for the tenant.

Do not silently coerce the string `"500"` into the integer `500` if the schema requires an integer. Do not blindly normalize every string by lowercasing or trimming, as that can alter case-sensitive data.

## 5. Normalizing Parameters into Typed Commands

After validation, do not pass raw JSON trees directly to the provider adapter. Map them into a strongly typed command.

Java example:

~~~java
public record ProvisionParameters(
    String databaseName,
    Integer storageGiB,
    Integer backupRetentionDays,
    String requestedRegion
) {}

public record ResolvedPlan(
    String serviceId,
    String planId,
    String profileVersion,
    String engine,
    String engineVersion,
    String encryptionProfile,
    int minimumVcpu,
    int memoryGiB,
    int defaultStorageGiB,
    int minimumStorageGiB,
    int maximumStorageGiB,
    boolean highAvailability,
    boolean backupEnabled,
    int defaultBackupRetentionDays,
    int maximumBackupRetentionDays
) {}
~~~

A resolution step can combine the profile and parameters:

~~~java
public DatabaseResourceSpec resolve(
        ResolvedPlan plan,
        ProvisionParameters parameters,
        TenantPolicy tenantPolicy,
        DeploymentTarget target) {

    int storage = parameters.storageGiB() == null
        ? plan.defaultStorageGiB()
        : parameters.storageGiB();

    if (storage < plan.minimumStorageGiB()) {
        throw new InvalidProvisionParametersException(
            "Requested storage is below the allowed plan limit");
    }

    if (storage > plan.maximumStorageGiB()) {
        throw new InvalidProvisionParametersException(
            "Requested storage exceeds the selected plan limit");
    }

    if (parameters.requestedRegion() != null
            && !parameters.requestedRegion().equals(target.region())) {
        throw new InvalidProvisionParametersException(
            "Requested region does not match the selected deployment target");
    }

    int retentionDays = parameters.backupRetentionDays() == null
        ? plan.defaultBackupRetentionDays()
        : parameters.backupRetentionDays();

    if (!plan.backupEnabled() && parameters.backupRetentionDays() != null) {
        throw new InvalidProvisionParametersException(
            "The selected plan does not support backup");
    }

    if (plan.backupEnabled()
            && (retentionDays < 1
                || retentionDays > plan.maximumBackupRetentionDays())) {
        throw new InvalidProvisionParametersException(
            "Backup retention is outside the selected plan limits");
    }

    tenantPolicy.assertRegionAllowed(target.region());
    tenantPolicy.assertStorageAvailable(storage);

    return new DatabaseResourceSpec(
        parameters.databaseName(),
        plan.engine(),
        plan.engineVersion(),
        plan.minimumVcpu(),
        plan.memoryGiB(),
        storage,
        plan.highAvailability(),
        plan.backupEnabled(),
        plan.backupEnabled() ? retentionDays : 0,
        target.region(),
        target.networkProfile(),
        plan.encryptionProfile()
    );
}
~~~

This is pseudocode to illustrate layering. When implementing, also verify retention defaults/maximums, null semantics, quota reservation, and cross-field constraints. The resource specification is created only after all validations succeed.

A typed command lets the compiler and unit tests catch type mismatches early. The provider adapter does not have to guess which fields are strings, integers, or booleans, nor re-read raw HTTP requests.

## 6. Intermediate Resource Specification

A resource specification is a model describing the resource the broker wants to create, independent of any specific provider API.

Example:

~~~java
public record DatabaseResourceSpec(
    String databaseName,
    String engine,
    String engineVersion,
    int vcpu,
    int memoryGiB,
    int storageGiB,
    boolean highAvailability,
    boolean backupEnabled,
    int backupRetentionDays,
    String region,
    String networkProfile,
    String encryptionProfile
) {}
~~~

A specification can contain the following groups:

| Group | Attributes |
|---|---|
| Identity | Internal instance ID, tenant ID, external instance ID |
| Product | Service ID, plan ID, profile version |
| Compute | vCPU, memory, topology |
| Storage | Size, class, IOPS, encryption |
| Network | VPC, subnet, private endpoint, firewall profile |
| Availability | Replica count, zone, failover policy |
| Backup | Retention, schedule, point-in-time recovery |
| Security | Encryption, TLS, key reference, access policy |
| Placement | Provider account, region, cluster |
| Tags | Broker instance ID, tenant reference, managed-by |

Not every field is sent directly to the provider. Some fields are used to select an account or adapter, some are used as tags, and some are internal policies. Clearly classify which fields are provider configuration and which are broker metadata.

### Resource Specifications Must Be Immutable Once Accepted

Once an operation is recorded, the worker should use the exact resolved specification. If the profile or tenant policy changes while waiting, the worker must not silently alter the in-flight request. If a configuration change is mandatory due to a security incident or policy, create a controlled change workflow with its own audit trail.

## 7. The Provider Mapping Layer

Provider mapping converts the resource specification into requests matching each backend's API. An interface can be used:

~~~java
public interface DatabaseProviderAdapter {
    ProviderProvisionResult provision(
        DatabaseResourceSpec specification,
        ProviderOperationContext context
    );

    ProviderOperationStatus getOperationStatus(
        String providerOperationId,
        ProviderOperationContext context
    );

    ProviderResourceState getResource(
        String providerResourceId,
        ProviderOperationContext context
    );
}
~~~

Each adapter is responsible for:

- Selecting the endpoint and API version.
- Mapping compute/storage/network/security to provider fields.
- Selecting the account/project, region, or cluster.
- Building requests and authenticating with appropriate credentials.
- Adding idempotency tokens or correlation tags.
- Calling the API and parsing the response.
- Converting provider errors into categorized internal errors.
- Returning the provider resource ID and operation ID.

The plan resolver should not know field names like `DBInstanceClass` or `storageClassName`. Conversely, the provider adapter should not decide whether a tenant is allowed to use the `production` plan. Each layer maintains its boundary.

## 8. Example Mapping to a Managed Database API

Suppose the resource specification requests:

- Engine PostgreSQL version 16.
- 4 vCPU, 16 GiB RAM.
- Storage 500 GiB.
- HA enabled.
- Backup retention 14 days.
- Region `ap-southeast-1`.

A managed database adapter can translate this into a conceptual request:

~~~json
{
  "engine": "postgres",
  "engineVersion": "16",
  "instanceClass": "db.general.large",
  "allocatedStorage": 500,
  "multiZone": true,
  "backupRetentionPeriod": 14,
  "storageEncrypted": true,
  "region": "ap-southeast-1",
  "tags": {
    "managed-by": "spring-cloud-service-broker",
    "broker-instance": "internal-8f42",
    "tenant-ref": "tenant-commerce"
  }
}
~~~

The field names and SKUs above are illustrative only. Each provider's actual API has its own schema, enums, limits, defaults, and versions. The adapter must use the provider's SDK or OpenAPI models to build valid requests rather than sending assumed payloads directly.

### Mapping Compute

A plan can express CPU and RAM at the product level. A provider may only offer discrete instance classes. The adapter needs to select a SKU that meets at least the committed levels:

| Plan Requirement | Illustrative Provider SKU | Condition |
|---|---|---|
| 4 vCPU, 16 GiB | db.general.large | Meets or exceeds requested capacity |
| 8 vCPU, 32 GiB | db.general.xlarge | Meets or exceeds requested capacity |
| HA | Multi-zone or primary/standby | Backend must support failover |

Do not choose a smaller SKU and treat the request as successful. If the target has no compatible SKU, return a capacity/capability error or choose another target permitted by policy.

### Mapping Storage

500 GiB of storage may need to be translated into:

- Allocated storage capacity.
- Storage type or class.
- IOPS or throughput if specified by the plan.
- Encryption at rest.
- Autoscaling limit.

If the provider enforces storage increments or engine-specific limits, the adapter needs to round according to published rules and record the effective value. Never silently change storage in a way that reduces the plan commitment.

## 9. Example Mapping to the Kubernetes API

If the broker integrates with Kubernetes via an operator, the adapter can create a custom resource instead of directly creating a `StatefulSet`, `Service`, and `PersistentVolumeClaim`. The operator is responsible for managing dependent objects.

Illustrative custom resource example:

~~~yaml
apiVersion: database.example.io/v1
kind: PostgreSQLCluster
metadata:
  name: orders-db-prod
  namespace: data-services
  labels:
    app.kubernetes.io/managed-by: spring-cloud-service-broker
    broker.example.io/instance-ref: internal-8f42
    broker.example.io/tenant-ref: tenant-commerce
spec:
  postgresVersion: "16"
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
  security:
    tls: true
    encryptionAtRest: true
~~~

This is a hypothetical CRD to illustrate mapping. The real schema depends on the operator installed on the cluster. The adapter needs to check the CRD/version and capabilities before creating objects.

### Mapping Kubernetes Fields

| Resource specification | Kubernetes/operator field |
|---|---|
| vCPU | resources.requests.cpu |
| memoryGiB | resources.requests.memory |
| storageGiB | spec.storage.size |
| highAvailability | spec.instances or topology |
| backupEnabled | spec.backup.enabled |
| backupRetentionDays | spec.backup.retentionDays |
| networkProfile | NetworkPolicy, service, or endpoint config |
| encryptionProfile | StorageClass, CSI parameters, or operator policy |
| tenantId | Allowlisted label/reference |

Do not put arbitrary tenant IDs or sensitive data into labels. Kubernetes labels have character and value limits; if you need to store larger metadata, use annotations or records in the state store. Secrets should be created via dedicated APIs with appropriate namespace RBAC, not embedded as plaintext passwords in public custom resources.

## 10. Selecting a Provider Target and Checking Capabilities

The same plan can be deployed across multiple regions or backends. The broker needs to select a target based on policy and actual capabilities.

Factors that may be evaluated:

- Platform registration and allowed regions.
- Tenant entitlement or data residency.
- Provider account/project and quota.
- Supported engine/version.
- Compute/storage capacity.
- HA, backup, encryption, and network capabilities.
- Cost or operational preference if defined by policy.
- Health status of the cluster/provider.

Capabilities can be modeled as:

~~~java
public record ProviderCapabilities(
    Set<String> engines,
    Set<String> engineVersions,
    boolean highAvailability,
    boolean pointInTimeRecovery,
    boolean encryptionAtRest,
    int maximumStorageGiB,
    Set<String> supportedRegions
) {}
~~~

The resolver compares plan requirements against target capabilities:

~~~text
required_capabilities = capabilities(plan_profile)

eligible_targets = targets
    .filter(target is registered)
    .filter(target is allowed for tenant)
    .filter(target supports required_capabilities)
    .filter(target has sufficient quota/capacity)

selected_target = placement_policy.choose(eligible_targets)
~~~

If no target qualifies, the broker must reject with a categorized error or place the operation into a capacity-waiting state according to policy. Do not silently downgrade HA, encryption, or backup just to create the resource.

## 11. Handling Defaults and Effective Values from Providers

Providers may apply their own defaults if a request omits a field. The broker should proactively decide which values to send explicitly and which can be left to the provider.

For example:

- If the broker commits to a 14-day backup retention, explicitly send `14`.
- If the provider chooses its own maintenance window and the plan does not promise a specific hour, the provider's default can be used.
- If encryption is mandatory, do not rely on unverified defaults.
- If the provider auto-assigns an endpoint, retrieve the endpoint from the response/fetch once the resource is ready.

After creation, the broker should store all of the following:

1. **Requested specification:** the configuration requested by the broker.
2. **Effective specification:** the actual backend configuration applied or confirmed by the provider.
3. **Provider resource identity:** provider, account, region, resource ID.
4. **Mapping version:** the adapter/profile version used to create the resource.

If the provider rounds storage or picks a specific SKU, store the effective values for retrieval, updates, and deprovisioning. Do not change the plan ID just because the provider returned a different SKU.

## 12. Managing API Versions and Provider Schemas

Provider APIs can change fields, enums, endpoints, or validation rules. Adapters should isolate version details:

- Select a supported API version for the provider account.
- Use the corresponding SDK/model instead of hand-assembling JSON.
- Validate requests against the provider schema before sending when possible.
- Avoid using deprecated fields without a compatibility reason.
- Track enum/SKU and capability changes.
- Version mapping profiles so older operations continue to run properly.
- Maintain contract tests with sample requests/responses per API version.

Kubernetes also has API versions per resource/CRD. The adapter needs to check that the resource group/version/kind exists and that the schema is compatible. Do not assume every cluster runs the same operator version.

## 13. Security When Building Provider Requests

Provider requests often contain accounts, projects, networks, key references, or secrets. Control the origin of every field:

- Tenant ID and platform scope come from a verified resolver.
- Provider account and region come from a managed deployment target.
- Resource names are generated or validated against naming policies.
- Networks/subnets/security groups must belong to the permitted target and tenant.
- Encryption keys and secrets are referenced from a secret manager or key management service.
- Do not accept arbitrary provider resource IDs from consumers to operate on directly.
- Backend credentials use least privilege and are separated by account/region when needed.
- Request/response logs must redact credentials, tokens, passwords, and sensitive URIs.

Do not interpolate parameters directly into shell commands, SQL, or manifests without typed mapping and context-appropriate escaping. In particular, never allow consumers to overwrite fields such as tenant labels, broker ownership tags, IAM roles, network isolation, or encryption policies.

## 14. Idempotency When Calling Provider APIs

A worker can time out after the provider has created a resource but before the broker receives the response. Retrying with a new request or a new name can create duplicate resources.

Each logical provision attempt should have a stable idempotency key, for example:

~~~text
provider_idempotency_key = hash(
    platform_id,
    internal_instance_id,
    provision_generation,
    provider_target_id
)
~~~

Pass this key in the provider API if the backend supports it. If not, attach a stable correlation tag/label to the resource and look it up by tag before recreating.

The worker needs to persist the operation and mapping version before calling the provider. On timeout:

1. Look up the operation state.
2. Call provider retrieve/list by resource ID or correlation tag.
3. If the resource already exists and belongs to the right instance, continue updating state.
4. If the resource does not exist yet, retry with the same idempotency key.
5. If the outcome is indeterminate, keep the operation in reconciliation state rather than immediately creating a new resource.

Idempotency at the broker alone does not guarantee idempotency at the provider. The adapter must leverage provider features or an equivalent lookup/compensation procedure.

## 15. Tracking Long-Running Provider Tasks

Many providers return an operation ID or provisioning status instead of an immediately ready resource. The broker must distinguish between an accepted HTTP request and a ready resource.

A reference flow:

~~~mermaid
sequenceDiagram
    participant O as OSB Handler
    participant S as State Store
    participant A as Provider Adapter
    participant P as Provider API
    participant W as Worker

    O->>S: Save instance, operation and resource spec
    O-->>O: Return accepted operation to platform
    W->>S: Claim pending operation
    W->>A: Provision(spec, idempotency key)
    A->>P: Create resource
    P-->>A: Provider operation ID
    A-->>W: Accepted by provider
    W->>S: Save provider operation ID
    W->>P: Poll/retrieve operation
    P-->>W: Resource ready
    W->>S: Save resource ID and ACTIVE state
    O->>S: Platform polls last_operation
    S-->>O: Operation succeeded
~~~

Workers must be able to resume after a restart. Persist the provider operation ID, target, resource specification snapshot, and attempt state. Use backoff and jitter when polling; respect provider rate limits.

If a provider operation fails, classify the error into internal categories such as invalid configuration, quota/capacity, permission, transient network, or unknown outcome. An OSB operation is only marked succeeded when the broker has evidence that the backend has reached the ready state per the plan's criteria.

## 16. Translating Provider Errors into Broker Errors

Do not forward raw provider errors verbatim to the platform, as they may expose account IDs, internal endpoints, request tokens, or infrastructure details.

| Provider Error | Internal Classification | Handling Approach |
|---|---|---|
| Invalid field/enum | Mapping/configuration error | Do not retry; fix adapter/profile |
| SKU unavailable in region | Capability/capacity error | Select another target per policy or reject |
| Provider quota exceeded | Quota error | Reject or wait for capacity if supported |
| Provider credential expired | Authentication/configuration error | Refresh credential per procedure; do not retry infinitely |
| Permission denied | Authorization/configuration error | Stop, alert operations |
| Rate limit | Transient throttling | Backoff per provider guidance |
| Timeout before outcome is known | Unknown outcome | Reconcile before recreating |
| Provider 5xx | Transient provider failure | Bounded retry with backoff |
| Resource name already exists | Conflict | Look up resource by correlation tag and verify ownership |

OSB error responses must adhere to the contract and use appropriate status codes. If request parameters are invalid, return a validation error before calling the provider. If the backend fails after the operation has been accepted, mark the operation failed or retry per policy; do not turn transient errors into input errors.

## 17. Mapping for Update and Deprovision

Provider mapping is not only for provisioning. The same resource specification must support other lifecycle operations.

### Update

When the platform requests an update, the broker needs to:

1. Load the instance and its current requested/effective specification.
2. Resolve the target plan and validate update parameters.
3. Build the target specification.
4. Compare current and target to determine the diff.
5. Check whether the provider supports in-place changes or requires migration.
6. Call the update API or initiate a transition workflow.
7. Save the operation and update the effective specification once the provider confirms.

Do not send the entire provider create request to an update endpoint if the API has distinct semantics. Some fields are immutable after creation; others require restarts or migrations.

### Deprovision

When deprovisioning, the broker uses the stored backend resource mapping. Do not recompute the resource ID from the current plan or parameters. If an instance created multiple dependent resources, the adapter needs to delete the exact set of resources belonging to the internal instance ID, retain backups according to retention policy, and reconcile the outcome.

If the mapping profile has changed, deprovision must still use the provider, account, region, and resource IDs saved at provision time. This is why resource mapping snapshots must be retained long enough.

## 18. Provider Adapter Example in Spring

An adapter class can isolate provider request construction:

~~~java
@Component
public class ManagedPostgresAdapter
        implements DatabaseProviderAdapter {

    private final ProviderDatabaseClient client;
    private final ProviderRequestMapper mapper;

    public ManagedPostgresAdapter(
            ProviderDatabaseClient client,
            ProviderRequestMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public ProviderProvisionResult provision(
            DatabaseResourceSpec spec,
            ProviderOperationContext context) {

        ProviderCreateDatabaseRequest request =
            mapper.toCreateRequest(spec, context);

        ProviderCreateDatabaseResponse response =
            client.createDatabase(
                request,
                context.idempotencyKey()
            );

        return new ProviderProvisionResult(
            response.resourceId(),
            response.operationId(),
            response.status()
        );
    }
}
~~~

The mapper only transforms fields; it does not decide tenant permissions or plan entitlements:

~~~java
public ProviderCreateDatabaseRequest toCreateRequest(
        DatabaseResourceSpec spec,
        ProviderOperationContext context) {

    return ProviderCreateDatabaseRequest.builder()
        .engine(spec.engine())
        .engineVersion(spec.engineVersion())
        .instanceClass(context.selectedSku())
        .storageGiB(spec.storageGiB())
        .region(spec.region())
        .highAvailability(spec.highAvailability())
        .backupRetentionDays(spec.backupRetentionDays())
        .encryptionKeyRef(context.encryptionKeyRef())
        .tags(context.ownershipTags())
        .build();
}
~~~

`ProviderCreateDatabaseRequest`, the client, and the response classes are illustrative models provided by the adapter or SDK; they are not Spring Cloud Service Broker APIs. In real projects, use official SDKs or clients with versioned schemas.

For Kubernetes, the adapter can use a client to create CRDs via the API server. The mapper converts the specification into an object of the CRD installed on the cluster. The worker continues watching operator status conditions until the cluster/database is ready.

## 19. Testing Plan and Parameter Mapping

Test both the mapping outputs and behavior when a mapping cannot fulfill the plan commitment.

| Case | Input | Expected Result |
|---|---|---|
| Valid plan | Existing service/plan | Resolves the right profile version |
| Plan does not belong to service | Invalid ID pair | Rejected before provider |
| Valid parameter | Storage within bounds | Builds accurate specification |
| Wrong parameter type | storage_gb is a string | Validation error |
| Parameter exceeds plan | Storage above maximum | Rejected without calling provider |
| Tenant exceeds quota | Valid config but insufficient quota | Rejected or reservation fails |
| Target does not support HA | Plan requires HA | No silent downgrade |
| Missing SKU mapping | No SKU meets compute requirements | Capability/capacity error |
| Disallowed region | Request specifies region outside allowlist | Rejected before provider |
| Provider mapping | Same spec across two adapters | Each adapter builds valid schema-specific request |
| Profile changed | Operation saved old version | Worker uses accepted snapshot |
| Provider timeout | Resource may have been created | Reconcile before retry |
| Provider rate limit | Returns throttling | Bounded backoff |
| Secret handling | Request/response contains token | Logs are redacted |
| Deprovision after mapping change | New adapter profile differs from old | Deletes using stored resource mapping |

Recommended tests:

- Unit tests for parameter validators and plan resolvers.
- Unit tests for resource specification factories.
- Contract tests for provider request mappers.
- Integration tests against a fake provider server or sandbox.
- Serialization tests for Kubernetes CRDs.
- Tests for retries, timeouts, duplicate events, and reconciliation.
- Tests confirming invalid requests neither create operations nor call providers.

Do not merely assert that the mapper produces a non-null object. Verify specific fields, enums, units, regions, ownership tags, idempotency keys, and mandatory plan capabilities.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using plan ID as provider SKU | Catalog becomes coupled to the provider | Keep plans product-oriented, map SKUs separately |
| Passing raw parameters directly to provider | Uncontrolled fields can alter infrastructure | Validate and create typed commands |
| Letting OSB handlers call provider SDKs directly | Lifecycle logic depends on the backend | Use provider adapters |
| Ignoring tenant quota | Creates resources exceeding permissions or budget | Check/reserve quota before calling provider |
| Downgrading capabilities when target lacks features | Violates plan commitments | Choose a qualifying target or reject |
| Not saving profile/resource snapshots | Cannot properly update/deprovision old instances | Store versions and effective specs |
| Relying on ambiguous provider defaults | Effective config differs from commitments | Explicitly send required fields and store confirmed values |
| Retrying create with a new idempotency key | Creates duplicate resources | Use stable keys and reconciliation |
| Marking ACTIVE as soon as API returns accepted | Instance is not ready yet | Track provider operations/conditions |
| Returning raw provider errors | Leaks infrastructure details and credentials | Classify, filter, and map errors |
| Using new profile to delete old instance | Deletes wrong account/region/resource | Use stored backend mapping |
| Not checking API/CRD versions | Requests incompatible with backend | Version adapters and contract tests |

## 21. Principles to Remember

Mapping plans and parameters to provider APIs is the process of translating the broker's product contract into concrete infrastructure configuration. The plan describes the service tier; parameters customize within bounds; the resource specification represents the normalized request; the provider adapter translates it into real API requests.

When implementing with Spring Cloud Service Broker, uphold these principles:

- Use versioned plan profiles to describe product capabilities and limits.
- Validate parameters by service, plan, operation, tenant policy, and backend capability.
- Convert raw JSON into typed commands before building resource specifications.
- Keep resource specifications provider-independent.
- Use dedicated adapters for managed services, Kubernetes operators, or private infrastructure.
- Version provider mappings and store both requested and effective specifications.
- Select targets with sufficient capabilities; never silently downgrade security, HA, or backup.
- Use provider idempotency keys/correlation tags and reconcile on timeouts.
- Track long-running operations until the resource is truly ready.
- Persist provider account, region, resource ID, and mapping version to update/deprovision the right resource.
- Classify provider errors and never leak internal details in responses or logs.

With this layering, the broker can keep the OSB catalog stable while changing providers or deploying the same plan across multiple infrastructure types. The platform simply chooses the service, plan, and parameters per contract; the broker is responsible for turning that choice into safe, observable technical requests managed throughout the resource lifecycle.
