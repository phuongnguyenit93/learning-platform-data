# Data Keying by Platform, Tenant, and OSB Identifiers

A service broker can serve multiple platforms, multiple customers, and multiple service instances simultaneously. Platforms can generate identical identifier strings across different scopes; a tenant can also have multiple organizations, spaces, projects, or namespaces. If the broker uses only an external ID to look up a record, a request may access another customer's resource by mistake or create duplicate data.

In the **SPRING_CLOUD_SERVICE_BROKER** module, the data keying model needs to clearly distinguish platform identity, internal tenant, resource scope, and Open Service Broker API (OSB API) IDs. Every identifier must have a uniqueness scope defined by the integration contract; internal keys must be stable enough to link instances, bindings, operations, and backend resources. Designing proper keys and data constraints helps the broker isolate tenants, handle duplicate requests, scale across multiple platforms, and recover state after failures.

## 1. Why define the scope of a key?

Suppose a broker integrates with two different Cloud Foundry platforms. Both might send the same instance ID string, for example **orders-db-prod**. If the service instance table only has an `instance_id` column and the broker assumes this value is globally unique, a request from the second platform could collide with the first platform's record.

Similarly, Kubernetes cluster A and cluster B both have a namespace **orders**; a single cluster can also have multiple tenants using the same project or workload names. Display names or platform-assigned IDs are only meaningful within the scope guaranteed by that platform.

Examples of different scopes:

| Identifier | Applicable scope | Risk if used alone |
|---|---|---|
| platform ID | A broker registration or an authenticated platform | Mixing data from two platforms |
| organization GUID | A Cloud Foundry foundation | Duplicate GUID in another foundation or losing source context |
| space GUID | A foundation, usually belonging to an organization | Wrong scope when querying by space alone |
| cluster ID | A Kubernetes management system | Confusing clusters or registrations |
| namespace | Inside a cluster | Identical names across multiple clusters |
| tenant ID | Internal scope managed by the broker | Confusing tenants if taken directly from the request |
| service instance ID | Per the ID scope agreed between platform and broker | Collision or accessing the wrong instance |
| binding ID | Per the binding scope defined by the broker | Overwriting another consumer's binding |
| backend resource ID | Backend/provider system | Confusing resources across providers, regions, or accounts |

A good key answers two questions: **what is this object?** and **which scope does this object belong to?** When an ID does not have global meaning, the lookup key must combine it with the appropriate platform, tenant, or parent resource.

## 2. Distinguishing external identifiers from internal keys

The broker receives IDs from the OSB API and from the integrated platform, but should not use all of them as primary keys across every table. It is better to have a stable internal key, typically a UUID or database-managed key type, and store external IDs in columns with scoped unique constraints.

They can be classified into three groups:

1. **Catalog identifiers:** `service_id` and `plan_id` published by the broker. They are part of the catalog contract and must remain stable across deployments.
2. **OSB lifecycle identifiers:** instance ID, binding ID, and operation token used in provision, bind, update, unbind, deprovision, and last operation endpoints.
3. **Infrastructure identifiers:** backend resource ID, provider account, cluster UID, database identifier, cloud resource ARN, or Kubernetes object UID. They identify the actual resources behind the broker.

Example mapping table:

| ID | Source | Stored in | Purpose |
|---|---|---|---|
| service_id | Broker catalog | Service definition / instance | Select service type |
| plan_id | Broker catalog | Plan definition / instance | Select service configuration |
| instance_id | OSB platform | External identity of instance | Identify instance via OSB endpoints |
| binding_id | OSB platform | External identity of binding | Identify consumer relationship |
| operation_id | Broker | Operation record | Track asynchronous work |
| internal_instance_id | Broker/database | Instance primary key | Link internal data |
| internal_binding_id | Broker/database | Binding primary key | Link binding and secrets |
| backend_resource_id | Backend/provider | Instance/backend mapping | Call API to manage actual resource |

Do not use service ID or plan ID as the instance key. Many instances can use the same service and plan. Do not use backend resource ID instead of instance ID, because an instance may be deployed across multiple backend resources and backend IDs may change during migration.

## 3. Determining platform identity from a trusted source

Platform ID is used to distinguish platforms registered with the broker. This value should be determined from the authenticated principal, such as dedicated credentials, mutual TLS identity, or gateway registration. Do not use a self-declared field in the request body as the authoritative platform identity.

Example request with context:

~~~json
{
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-123",
    "space_guid": "space-456"
  }
}
~~~

The `platform` field in JSON is just metadata. The broker must authenticate the caller first, then use the corresponding registration to interpret the organization and space. If the principal belongs to Cloud Foundry foundation A but the context declares foundation B or a scope not belonging to that registration, the broker must reject it.

A platform registration model may include:

| Field | Purpose |
|---|---|
| platform_id | Stable internal key for the platform registration |
| platform_type | Adapter type, e.g., cloud-foundry or kubernetes |
| external_platform_key | External foundation, cluster, or registration ID |
| auth_principal_ref | Reference to authenticated identity/certificate/credential |
| status | Status: active, suspended, or retired |
| created_at / updated_at | Audit trail of registration changes |

If an organization operates multiple Cloud Foundry foundations or multiple Kubernetes clusters, create separate platform registrations or a hierarchical model with stable IDs. That way, the same organization GUID or namespace across two platforms will not be merged into a single scope.

## 4. Mapping platform scope to internal tenant

Tenant ID is the internal identifier the broker uses to enforce quotas, entitlements, ownership, and authorization. Tenant ID does not necessarily equal organization GUID, space GUID, project ID, or namespace.

One tenant may have multiple external scopes:

- A customer has multiple organizations or spaces on Cloud Foundry.
- A customer deploys workloads across multiple Kubernetes clusters.
- A tenant can use multiple platform adapters.
- A namespace may represent a technical environment rather than a customer unit or billing boundary.

Therefore, the broker should have a separate mapping table:

~~~sql
CREATE TABLE platform_scope_mapping (
    mapping_id UUID PRIMARY KEY,
    platform_id UUID NOT NULL,
    scope_type VARCHAR(80) NOT NULL,
    external_scope_key VARCHAR(255) NOT NULL,
    tenant_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_platform_scope
        UNIQUE (platform_id, scope_type, external_scope_key)
);
~~~

Examples:

| platform_id | scope_type | external_scope_key | tenant_id |
|---|---|---|---|
| cf-prod-a | organization | org-123 | tenant-commerce |
| cf-prod-a | space | org-123/space-456 | tenant-commerce |
| k8s-cluster-1 | namespace | orders | tenant-commerce |
| k8s-cluster-2 | namespace | orders | tenant-commerce |

The values in the table are illustrative only. The external scope key should be constructed according to adapter semantics. For Kubernetes, the namespace name should be combined with the cluster identity or namespace UID; for Cloud Foundry, the space GUID should be tied to the foundation/platform identity and can store the organization GUID to verify parent relationships.

Do not automatically create a new tenant just because a request carries an unknown organization or namespace. Registering mappings must go through a trusted administration or provisioning workflow with authentication and auditing.

## 5. Keys for service and service plan

Service ID and plan ID are published by the broker in the OSB API catalog. They are not IDs chosen independently by each tenant. The broker should keep IDs stable and never reuse an ID with a different meaning.

An internal catalog model:

~~~sql
CREATE TABLE service_definition (
    service_id VARCHAR(120) PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    bindable BOOLEAN NOT NULL,
    active BOOLEAN NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE service_plan (
    plan_id VARCHAR(120) PRIMARY KEY,
    service_id VARCHAR(120) NOT NULL,
    name VARCHAR(160) NOT NULL,
    active BOOLEAN NOT NULL,
    profile_version VARCHAR(80) NOT NULL,
    CONSTRAINT fk_plan_service
        FOREIGN KEY (service_id) REFERENCES service_definition(service_id),
    CONSTRAINT uq_service_plan_name
        UNIQUE (service_id, name)
);
~~~

A plan belongs to a service. Upon receiving a provision request, the broker must verify that the `(service_id, plan_id)` pair is a valid relationship. Do not just check that the plan ID exists and ignore the submitted service ID.

If the catalog has versions or plan profiles that change, already-provisioned instances need to retain the snapshot or version that was used. Do not delete historical metadata that older instances need for update, retrieve, or deprovision.

## 6. Keys for service instance

A service instance is the resource the platform requests to create from a service and a plan. Instance ID typically appears in the path of OSB lifecycle endpoints. The broker needs to define the uniqueness scope of the ID according to the platform contract.

There are two common scenarios:

- If the broker and platform guarantee that instance IDs are unique across the entire broker, you can place a global unique constraint on `instance_id`.
- If the broker supports multiple platform registrations and IDs are only unique within each platform, place a unique constraint on `platform_id` together with `instance_id`. If the contract permits duplicate IDs across tenant scopes within the same platform, add the appropriate scope key.

Do not add `tenant_id` to the key merely out of a desire to be safer if doing so allows the same instance ID to appear twice within the same platform when the contract forbids it. The unique constraint must accurately reflect the agreed ID scope.

Illustrative schema:

~~~sql
CREATE TABLE service_instance (
    internal_instance_id UUID PRIMARY KEY,
    platform_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    platform_scope_id UUID NOT NULL,
    external_instance_id VARCHAR(255) NOT NULL,
    service_id VARCHAR(120) NOT NULL,
    plan_id VARCHAR(120) NOT NULL,
    lifecycle_state VARCHAR(40) NOT NULL,
    backend_provider VARCHAR(120),
    backend_resource_id VARCHAR(255),
    request_fingerprint VARCHAR(128) NOT NULL,
    profile_version VARCHAR(80) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_platform_instance
        UNIQUE (platform_id, external_instance_id),
    CONSTRAINT fk_instance_service
        FOREIGN KEY (service_id) REFERENCES service_definition(service_id),
    CONSTRAINT fk_instance_plan
        FOREIGN KEY (plan_id) REFERENCES service_plan(plan_id)
);
~~~

This is an example for a contract where instance IDs are unique within a platform registration. If the actual scope differs, adjust the unique key and lookup logic accordingly. You can add a composite foreign key or domain validation to ensure the plan belongs to the right service, not just that it exists independently.

The internal primary key allows binding, operation, resource mapping, and audit tables to reference the instance without depending on external IDs. When the platform changes naming conventions or an adapter needs to migrate IDs, the internal ID remains stable.

## 7. Keys for service binding

A binding is a relationship between an instance and a consumer. One instance can have multiple bindings, so a binding must have its own key and reference the internal instance ID.

A binding ID can be generated by the platform within a specific scope. The broker needs to define the unique key according to the supported contract, usually at least tying the binding ID to the instance and platform. Do not assume a binding ID is globally unique if the platform does not guarantee it; nor should you omit the parent instance since a binding only makes sense in relation to an instance.

Reference schema:

~~~sql
CREATE TABLE service_binding (
    internal_binding_id UUID PRIMARY KEY,
    internal_instance_id UUID NOT NULL,
    platform_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    external_binding_id VARCHAR(255) NOT NULL,
    consumer_id VARCHAR(255),
    binding_state VARCHAR(40) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    backend_principal_id VARCHAR(255),
    secret_reference VARCHAR(500),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_binding_instance
        FOREIGN KEY (internal_instance_id)
        REFERENCES service_instance(internal_instance_id),
    CONSTRAINT uq_instance_binding
        UNIQUE (internal_instance_id, external_binding_id)
);
~~~

If the platform can reuse the same binding ID across different instances, the key `(internal_instance_id, external_binding_id)` is appropriate. If the contract has a broader scope, add the corresponding platform or scope. Importantly, look up by both parent instance and binding ID, then verify platform/tenant ownership.

Do not use `consumer_id` as a key instead of `binding_id`. One application may create multiple distinct bindings to the same instance or to different instances. Consumer ID is an attribute describing the consuming subject; binding ID identifies the managed relationship.

## 8. Keys for operation and asynchronous tasks

Operation ID is typically generated by the broker for the platform to query the progress of provision, update, deprovision, or binding. It must be persisted durably and linked to the right resource and action type.

An operation table may include:

~~~sql
CREATE TABLE broker_operation (
    operation_id VARCHAR(160) PRIMARY KEY,
    platform_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    internal_instance_id UUID,
    internal_binding_id UUID,
    operation_type VARCHAR(40) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    operation_state VARCHAR(40) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    error_code VARCHAR(120),
    safe_error_description TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP
);
~~~

An operation needs a clear target resource: instance or binding. Do not store only the operation ID without the resource relationship, because a worker will not know which object to continue acting on after a process restart.

Operation ID should not contain tenant names, emails, or sensitive information. If a token is used as a predictable identifier, ensure the last operation endpoint still authenticates the platform and checks ownership; an operation ID is not a bearer authorization token unless the contract is explicitly designed that way.

## 9. Idempotency keys and request fingerprinting

An OSB platform can retry a request upon timeout. The broker needs to distinguish:

- A retry of the same logical request.
- A new request using the same external ID but different content.
- A request from another platform or tenant with an overlapping ID string.

The idempotency key should be based on the authenticated identifier and operation target:

~~~text
idempotency_key = hash(
    platform_id,
    tenant_id,
    resource_type,
    external_resource_id,
    operation_type,
    lifecycle_generation
)
~~~

The request fingerprint represents the content that affects the outcome:

~~~text
request_fingerprint = hash(
    service_id,
    plan_id,
    canonical_parameters,
    resolved_platform_scope,
    selected_profile_version
)
~~~

Do not include timestamps, trace IDs, or JSON key ordering in the fingerprint. Canonicalize parameters before hashing so two semantically identical requests produce the same fingerprint. Do not put raw passwords or secrets into logs; if secrets need to be compared, use HMAC or an equivalent secure mechanism.

Processing rules:

| Existing record | New request | Result |
|---|---|---|
| No matching key yet | Valid ID | Create instance/binding and operation |
| Same key, matching fingerprint | Equivalent retry | Return stored result or operation |
| Same key, different fingerprint | Conflicting request | Conflict; keep existing data untouched |
| Same ID, different platform | Different scope | Look up record under separate platform scope |
| Same ID, different tenant in same platform | Ownership conflict | Reject; do not transfer resource tenant |

Idempotency keys need to be stored alongside the operation or in a request ledger. Do not compute them only in memory, because retries may hit another broker instance or arrive after a process restart.

## 10. Always query by scoped keys

A serious flaw is looking up an instance by external ID first and checking the tenant only at the controller layer. This approach can return another tenant's data or create a side channel for ID enumeration.

Queries should restrict scope directly in the database condition:

~~~sql
SELECT *
FROM service_instance
WHERE platform_id = :authenticatedPlatformId
  AND external_instance_id = :instanceId;
~~~

If the contract requires tenant scope in the key, include the tenant ID verified by the resolver:

~~~sql
SELECT *
FROM service_instance
WHERE platform_id = :authenticatedPlatformId
  AND tenant_id = :resolvedTenantId
  AND external_instance_id = :instanceId;
~~~

Do not take `resolvedTenantId` directly from the body. This value must come from a trusted mapping tied to the platform principal and request scope.

In Spring Data, you can express scope explicitly in repository methods:

~~~java
public interface ServiceInstanceRepository
        extends JpaRepository<ServiceInstanceEntity, UUID> {

    Optional<ServiceInstanceEntity>
    findByPlatformIdAndExternalInstanceId(
        UUID platformId,
        String externalInstanceId
    );

    Optional<ServiceInstanceEntity>
    findByPlatformIdAndTenantIdAndExternalInstanceId(
        UUID platformId,
        UUID tenantId,
        String externalInstanceId
    );
}
~~~

Choose one method matching the system's unique key rules. Do not create an unscoped `findByInstanceId` method and rely on every caller remembering to check the tenant. The repository API should make scoped queries the default.

## 11. Key constraints and indexes in the database

Constraints must be enforced in the database, not only in Java:

- Primary keys for every internal entity.
- Unique constraints for external IDs within the defined scope.
- Foreign keys from plan to service.
- Foreign keys from instance to service and plan.
- Foreign keys from binding to instance.
- Unique keys for operation/idempotency identity.
- Check constraints or enum mappings for lifecycle states.
- Indexes supporting lookups by platform, tenant, instance, and binding.

Example indexes:

~~~sql
CREATE INDEX ix_instance_tenant_state
    ON service_instance (tenant_id, lifecycle_state);

CREATE INDEX ix_instance_platform_tenant
    ON service_instance (platform_id, tenant_id);

CREATE INDEX ix_binding_instance_state
    ON service_binding (internal_instance_id, binding_state);

CREATE INDEX ix_operation_resource_state
    ON broker_operation (internal_instance_id, operation_state);
~~~

Do not create indexes on every column by intuition. Base them on actual queries: lookup by external ID, listing instances by tenant, finding running operations, and finding bindings of an instance. Indexes also need to account for column order in composite indexes and the selectivity of each field.

A unique constraint is the final line of defense when two concurrent requests attempt to create the same instance or binding. Checking with SELECT before INSERT is not enough to prevent race conditions.

## 12. Tenant isolation at the application and database layers

Tenant isolation must be enforced across requests, repositories, caches, queues, and backend adapters.

### At the application layer

- Authenticate the platform before reading context.
- Normalize scope into platform ID, tenant ID, and platform scope ID.
- Pass scope into service/domain commands.
- Repository lookups must be scoped.
- Verify ownership before update, bind, unbind, and deprovision.
- Do not allow callers to pass an internal tenant ID or backend resource ID to override ownership.

### At the database layer

You can use row-level security (RLS) if the database supports it. PostgreSQL example:

~~~sql
ALTER TABLE service_instance ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_instance_isolation
ON service_instance
USING (
    tenant_id = current_setting('app.tenant_id')::uuid
);
~~~

This is a conceptual example. The application must safely set the tenant context within the transaction, reset it before returning the connection to the pool, and audit all background/administrative access paths. RLS does not replace authorization at the application layer; it is an additional layer of defense.

### Cache and message queue

Cache keys must also include scope:

~~~text
service-instance:{platform_id}:{tenant_id}:{instance_id}
~~~

Do not use just the instance ID as the cache key. For message queues, payloads should contain internal resource IDs, verified platform/tenant IDs, operation ID, and schema version. Workers need to read the record in the state store before executing; do not trust stale payloads or tenant data supplied by unauthenticated message producers.

## 13. Context and scope in Cloud Foundry and Kubernetes

### Cloud Foundry

A Cloud Foundry integration may send an organization GUID and space GUID. The broker should map them within the authenticated foundation scope:

~~~text
platform_id = cf-foundation-prod
external_scope = organization_guid + space_guid
tenant_id = tenant-commerce
~~~

Organization and space names are display metadata; GUIDs are more stable identifiers. However, GUIDs must be tied to a foundation/platform registration because a broker can connect to multiple foundations.

### Kubernetes

With Kubernetes, a namespace name is not enough to identify a scope across multiple clusters. You should use cluster registration plus namespace UID or a resolved namespace name:

~~~text
platform_id = k8s-controller-prod
cluster_id = cluster-asia-1
namespace_uid = 7a0f...
tenant_id = tenant-commerce
~~~

A namespace can be deleted and recreated with the same name. A new namespace UID represents a different object. If the broker only stores the namespace name, a new namespace could accidentally inherit access to old resources of the deleted namespace. Scope remapping and ownership transfer must be defined explicitly.

A Kubernetes adapter can translate cluster/namespace/workload identifiers into a standard internal model. The broker should not force every platform to send the same JSON schema; it should preserve original identifiers alongside the platform registration and normalize scope in the adapter layer.

## 14. Key relationships and data lifecycle

General model:

~~~mermaid
erDiagram
    PLATFORM ||--o{ PLATFORM_SCOPE : owns
    TENANT ||--o{ PLATFORM_SCOPE : maps_to
    SERVICE ||--o{ PLAN : contains
    PLATFORM ||--o{ INSTANCE : namespaces
    TENANT ||--o{ INSTANCE : owns
    PLAN ||--o{ INSTANCE : selected_for
    INSTANCE ||--o{ BINDING : has
    INSTANCE ||--o{ OPERATION : tracks
    BINDING ||--o{ OPERATION : tracks
    INSTANCE ||--o{ BACKEND_RESOURCE : maps_to

    PLATFORM {
      uuid platform_id PK
      string platform_type
    }
    TENANT {
      uuid tenant_id PK
    }
    PLATFORM_SCOPE {
      uuid mapping_id PK
      uuid platform_id FK
      uuid tenant_id FK
      string external_scope_key
    }
    SERVICE {
      string service_id PK
    }
    PLAN {
      string plan_id PK
      string service_id FK
    }
    INSTANCE {
      uuid internal_instance_id PK
      uuid platform_id FK
      uuid tenant_id FK
      string external_instance_id
      string service_id FK
      string plan_id FK
    }
    BINDING {
      uuid internal_binding_id PK
      uuid internal_instance_id FK
      string external_binding_id
      string consumer_id
    }
    OPERATION {
      string operation_id PK
      uuid internal_instance_id FK
      uuid internal_binding_id FK
      string operation_type
    }
    BACKEND_RESOURCE {
      uuid backend_mapping_id PK
      uuid internal_instance_id FK
      string provider
      string backend_resource_id
    }
~~~

The diagram illustrates conceptual relationships. An instance can map to multiple backend resources if the broker manages multiple components such as a database, volume, and backup policy. Therefore, if the reality is a one-to-many relationship, use a separate backend resource table rather than a single `backend_resource_id` column on the instance.

A binding always belongs to an instance. An operation can belong to an instance or a binding depending on the action type. If the schema allows both foreign keys, enforce constraints so an operation targets exactly one resource type or has a clear aggregate reference.

## 15. Storing scoped backend resource IDs

Backend resource IDs may not be unique across all providers or accounts. For example, a database ID might only be unique within a single project, region, or provider account.

Store the backend identity along with its scope:

| Field | Example |
|---|---|
| provider | aws-rds |
| account/project | cloud-account-42 |
| region/cluster | ap-southeast-1 |
| resource type | postgres-instance |
| backend resource ID | db-abc123 |
| internal instance ID | Broker-generated UUID |

If one instance creates multiple resources, the mapping table can have a unique key on `provider/account/region/resource ID`. When calling the backend API, the adapter must use the stored account and region—never take them from an unauthenticated DELETE or UPDATE request.

Do not delete the backend mapping immediately upon sending a delete request. Keep the deprovisioning state and resource reference until the backend confirms or reconciliation determines the outcome clearly. Deleting the mapping too early causes the broker to lose the ability to retry and reconcile resources.

## 16. Lifecycle state, tombstones, and ID reuse

Deleting an instance from the table as soon as deprovision begins can lose information needed to handle duplicate requests or still-running workers. Keep state and history:

| State | Meaning |
|---|---|
| PROVISIONING | Request received, creating resources |
| ACTIVE | Resource is ready |
| UPDATING | Changing configuration/plan |
| DEPROVISIONING | Releasing resources |
| DEPROVISIONED | Backend confirmed release |
| FAILED | Operation failed, requires retry policy or intervention |

After deprovision, the broker can retain a tombstone containing external ID, platform scope, generation, fingerprint, and deletion timestamp for a policy-defined duration. Tombstones help detect old retries and prevent an old request from being interpreted as a new provision.

If the contract allows ID reuse, the broker must create a new generation after the previous lifecycle has completed and old resources have been reconciled. The idempotency key of the new generation must differ from the old generation's key. Do not reuse an ID or delete a tombstone while an old operation might still run.

## 17. Migration when changing keys

When a broker changes how scope is determined—such as from a global unique instance ID to a composite key by platform—a planned migration is required.

A reference sequence:

1. Determine the actual uniqueness scope from existing data and platform contracts.
2. Identify duplicate IDs or records missing platform/tenant mappings.
3. Add new columns as nullable along with supporting indexes.
4. Backfill platform ID, tenant ID, and scope from trusted mapping sources.
5. Review unresolvable cases; route them to a manual queue rather than guessing a tenant.
6. Create the new unique constraint once the data is clean.
7. Switch repository lookups to the new key.
8. Monitor errors and reconcile requests during the transition period.
9. Only drop old columns/indexes after no consumers depend on them.

Do not infer tenant from namespace or organization names if collisions are possible. Do not assign all unmapped records to a default tenant. A flawed migration can leak data across customers.

Schema versions are also useful for asynchronous operations. Old workers may process messages created before migration; messages should carry a schema version, or workers must be able to read the old version until the backlog is drained.

## 18. Organization in Spring Cloud Service Broker

You can organize classes responsible for resolving keys and scopes separately:

~~~text
broker/
  identity/
    AuthenticatedPlatform
    PlatformRegistration
  tenant/
    TenantResolver
    PlatformScopeMapping
    TenantRepository
  catalog/
    ServiceDefinitionRepository
    ServicePlanRepository
  instance/
    ServiceInstanceEntity
    ServiceInstanceRepository
    InstanceIdentity
  binding/
    ServiceBindingEntity
    ServiceBindingRepository
  operation/
    BrokerOperationEntity
    OperationRepository
  backend/
    BackendResourceMapping
    BackendResourceRepository
  persistence/
    TenantAwareRepositorySupport
~~~

A value object can represent the resolved instance identity:

~~~java
public record InstanceIdentity(
    UUID platformId,
    UUID tenantId,
    String externalInstanceId
) {}
~~~

The business service receives the verified identity instead of reading fields from the request directly:

~~~java
public Mono<ServiceInstanceEntity> loadOwnedInstance(
        InstanceIdentity identity) {

    return instanceRepository
        .findByPlatformIdAndTenantIdAndExternalInstanceId(
            identity.platformId(),
            identity.tenantId(),
            identity.externalInstanceId()
        )
        .switchIfEmpty(Mono.error(
            new ServiceInstanceNotFoundException()
        ));
}
~~~

This is a design example. If the broker's unique key only consists of platform ID and instance ID, the repository method should reflect that exact key. Tenant ID is still verified against the stored record before taking action. Do not create a generic repository method that only accepts an external ID.

### Separation of responsibilities

- Platform authentication identifies the caller.
- Platform context resolver resolves the external scope.
- Tenant resolver maps the scope to the internal tenant.
- Identity value object encapsulates the lookup key.
- Repository performs scoped lookups and relies on unique constraints.
- Domain service checks ownership and lifecycle.
- Backend adapter uses the stored backend mapping.
- Operation worker reads the state store and verifies scope before continuing.

This separation prevents each handler—provision, update, bind, unbind, and deprovision—from interpreting platform IDs differently.

## 19. Testing keys and tenant isolation

The test suite should prove that identical ID strings never lead to cross-tenant or cross-platform access.

| Test case | Data | Expected outcome |
|---|---|---|
| Same instance ID on two platforms | platform A and B both send orders-db | Two independent records if contract allows |
| Same namespace on two clusters | namespace orders on cluster A/B | Scopes distinguished by cluster identity |
| Unmapped scope | Platform sends unregistered namespace/space | Rejected, does not auto-create tenant |
| Spoofed platform caller | Context says platform B but principal belongs to A | Uses principal A; invalid scope rejected |
| Tenant mismatch | Instance belongs to tenant A, request resolves tenant B | Does not return data or alter ownership |
| Plan does not belong to service | Invalid `service_id`/`plan_id` pair | Rejects provision |
| Duplicate binding ID on different instance | Same binding ID on two instances | Handled per defined uniqueness scope |
| Request retry | Same platform, tenant, resource, and fingerprint | Replays stored operation/result |
| Conflicting request | Same ID but different plan/parameters | Conflict, preserves existing record |
| Concurrent requests | Two requests with same external key | Unique constraint permits only one record |
| Cache isolation | Two tenants with same instance ID | Cache keys differ by scope |
| Queue redelivery | Worker receives operation again | Re-reads ownership and state, affects no other resource |
| Recreated namespace | Same name but different UID | Does not automatically inherit old ownership |
| Deprovision tombstone | Retry DELETE after deletion | Does not recreate or delete the wrong resource |
| Migration missing mapping | Old record with undetermined tenant | Sent to manual handling, not default-assigned |

Use a real database or Testcontainers for testing unique constraints and concurrent transactions. Mock repositories cannot prove that composite keys work properly under two concurrent requests.

## 20. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using only `instance_id` as primary key in all cases | Duplicate IDs across platforms can collide | Use internal PK and scoped unique key |
| Reading platform from context body | Callers can spoof the platform | Obtain platform from authenticated principal |
| Using namespace name as tenant ID | Name collisions across clusters and tenants | Combine cluster identity, namespace UID, and mapping |
| Using organization name as key | Names can change or collide | Use stable external ID within platform scope |
| Using binding ID as global key without justification | Valid requests from other instances may collide | Define unique scope per contract |
| Querying instance first then checking tenant | Risk of IDOR and data leakage | Scope queries directly in the database |
| Checking uniqueness only in Java | Race conditions can create duplicate records | Enforce unique constraints in the database |
| Using backend resource ID as instance ID | Breaks OSB linkage when provider changes | Store a separate mapping |
| Cache key missing tenant/platform | Cache leak across customers | Include scope in cache key |
| Worker trusting queue payload | Stale or wrong-scope message may affect wrong target | Read state store and verify ownership |
| Deleting record when deprovision starts | Loses reconciliation and retry data | Keep tombstone/lifecycle history |
| Migration assigning default tenant | Mixes data across customers | Resolve from trusted sources or handle manually |

## 21. Principles to remember

A service broker's data keys must reflect the true scope of each identifier. Platform identity comes from authentication; tenant ID is resolved from a trusted mapping; service and plan IDs belong to the catalog; instance and binding IDs belong to the OSB lifecycle; operation IDs are managed by the broker; backend resource IDs belong to infrastructure.

When building with Spring Cloud Service Broker, apply these principles:

- Separate external IDs from internal primary keys.
- Define and document the uniqueness scope of each ID per the platform contract.
- Use platform registrations and tenant mappings to normalize context.
- Tie plans to services, bindings to instances, and operations to the exact resource.
- Include platform/tenant scope in repository lookups, unique constraints, cache keys, and messages.
- Verify ownership on every lifecycle operation, not just during provision.
- Use database constraints to prevent duplicates under concurrent load.
- Retain backend resource mappings, lifecycle history, and tombstones long enough for retries/reconciliation.
- Key migrations must rely on trusted source data and include steps for unresolved records.
- Never treat external IDs or caller-supplied context as proof of access permission.

When every ID has a clear scope and every query is constrained by verified platform and tenant, the broker can serve multiple platforms in the same system while keeping data, access permissions, and resource lifecycles isolated.
