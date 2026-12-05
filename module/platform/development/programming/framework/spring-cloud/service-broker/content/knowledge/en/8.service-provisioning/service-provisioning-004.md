# Mapping instance_id to Provider Resources

When a platform requests provisioning of a service instance via the Open Service Broker API (OSB API), the platform sends an instance_id identifier in the URL. This identifier belongs to the service lifecycle managed by the platform. The infrastructure provider may create a resource with its own ID, such as a database ID, cloud resource ID, or Kubernetes object name. The service broker must persist the relationship between those two identifiers so it can continue managing the exact resource across update, binding, deprovision, and retry requests.

Therefore, instance_id should not be treated as the database or cloud resource ID itself. It is a platform-issued reference key used by the broker to look up the service instance management record. The broker must map this key to the service, plan, tenant, lifecycle state, and the actual provider resource identifier.

This lesson covers the mapping model, durable state persistence, handling duplicate provisions, mid-flight failures, and asynchronous operations, as well as how mapping is used across lifecycle operations. Examples focus on a Spring Cloud service broker managing PostgreSQL, though the same principles apply to Redis, RabbitMQ, object storage, or Kubernetes resources.

## 1. Two Identifiers with Different Roles

A provision request typically involves at least two key identifiers:

- instance_id: the service instance identifier sent by the platform to the broker.
- provider_resource_id: the resource identifier returned by the provider's API after creating the resource.

For example, the platform sends a request to create an instance with ID osb-instance-7f2a. The broker calls the provider's API to create a database. The provider returns resource ID db-98135. The broker persists the relationship between these two values.

~~~text
Platform
  instance_id = osb-instance-7f2a
          |
          v
Service broker
  service_instance_id = osb-instance-7f2a
  provider_resource_id = db-98135
          |
          v
Provider
  database ID = db-98135
~~~

When the platform sends a deprovision request for osb-instance-7f2a, the broker looks up the corresponding record, retrieves db-98135, and calls the API to delete the resource. The broker does not require the platform to know the provider's internal ID.

Separating these identifiers brings several benefits:

- The platform and broker maintain a stable OSB contract even if the provider changes its ID naming scheme.
- The broker can change providers or migrate resources to another system while preserving the platform-side instance identifier per compatibility policies.
- Provider-specific details remain encapsulated within the broker's integration layer.
- The broker can manage state and recover after application process restarts.
- Lifecycle operations can locate the exact resource without searching by display name or user parameters.

You should not assume provider_resource_id equals instance_id. Some APIs allow clients to supply a resource name, yet the provider may still return a separate ID. Even when the two values happen to match in one deployment, the data model should still clearly express both roles.

## 2. Mapping Flow During Provisioning

A typical provisioning flow consists of these steps:

1. The platform sends a request to the service_instances endpoint with instance_id.
2. The broker authenticates the platform and validates service_id, plan_id, and parameters.
3. The broker determines the tenant or scope from trusted context.
4. The broker creates a service instance record in the provisioning state.
5. The broker calls the provider API to create the resource.
6. The provider returns a resource ID and may also return an operation ID if handled asynchronously.
7. The broker persists the resource ID, provider state, and required management metadata.
8. Once the resource is ready, the broker transitions the instance to the active state.
9. The broker returns an OSB response matching the synchronous or asynchronous outcome.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant DB as Broker Database
    participant V as Provider API
    P->>B: Provision(instance_id, service_id, plan_id)
    B->>DB: Create PROVISIONING record
    B->>V: Create resource
    V-->>B: provider_resource_id
    B->>DB: Save provider_resource_id
    B->>V: Check resource status
    V-->>B: Ready
    B->>DB: Transition instance to ACTIVE
    B-->>P: Provision succeeded
~~~

In practice, the provider may take a long time to create the resource. In that case, the broker persists the provider operation ID and running state, then updates via a worker or the last_operation endpoint. Whether handled synchronously or asynchronously, the relationship between instance_id and the provider resource must be persisted durably.

## 3. Mapping Data Model

A service_instance table can store the core information for each instance. The exact design depends on the database and provider, but it should include the following groups of fields:

| Field | Purpose |
|---|---|
| service_instance_id | Platform-sent ID used as the primary lookup key |
| service_id | Service definition selected from the catalog |
| plan_id | Plan selected during provisioning |
| tenant_id | Tenant or scope owning the instance |
| platform_context | Context information needed to support the lifecycle |
| provider_name | Provider or adapter used |
| provider_account | Account, project, or subscription on the provider side |
| provider_region | Region or zone hosting the resource |
| provider_resource_id | Actual resource ID returned by the provider |
| provider_operation_id | Provider-side asynchronous operation ID, if any |
| state | Internal lifecycle state |
| request_fingerprint | Fingerprint of the initial provision request |
| created_at / updated_at | Creation and update timestamps |
| version | Version number for concurrent update control |

Example SQL schema:

~~~sql
CREATE TABLE service_instance (
    service_instance_id VARCHAR(255) PRIMARY KEY,
    service_id VARCHAR(255) NOT NULL,
    plan_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(255) NOT NULL,
    provider_name VARCHAR(100) NOT NULL,
    provider_account VARCHAR(255),
    provider_region VARCHAR(100),
    provider_resource_id VARCHAR(512),
    provider_operation_id VARCHAR(512),
    state VARCHAR(40) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

The service_instance_id primary key lets the broker look up instances by the ID the platform sends. If one broker serves multiple independent platforms that could generate colliding IDs, an appropriate namespace or identifier scope must be defined. For example, a composite key of platform_id + service_instance_id can be used if the deployment contract permits multiple identifier spaces.

Provider details must be sufficient to locate the exact resource. Storing only provider_resource_id may not be enough if the same provider has multiple accounts or regions. When calling the provider API, the broker may also need the corresponding account, project, subscription, region, or cluster.

Do not use database names, namespace names, or display names as unique keys if the provider allows renaming. Those names may be stored for observability, but management operations should rely on stable provider-assigned identifiers or a well-designed lookup key.

## 4. Storing Binding Information Separately from Service Instances

Service instances and service bindings have different lifecycles. One instance can have many bindings, each typically representing access privileges for a single consumer.

A separate service_binding table can be stored:

~~~sql
CREATE TABLE service_binding (
    binding_id VARCHAR(255) PRIMARY KEY,
    service_instance_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(255) NOT NULL,
    provider_binding_id VARCHAR(512),
    state VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_binding_instance
        FOREIGN KEY (service_instance_id)
        REFERENCES service_instance(service_instance_id)
);
~~~

When the platform requests a bind, the broker looks up the service instance by instance_id and creates the corresponding binding data. If the provider has a dedicated object for the binding, the broker also saves provider_binding_id. If binding only creates a database user or credential, the broker can store a reference to the secret in a secret store instead of storing plaintext credentials in the table.

When unbinding, the broker uses binding_id to find the exact binding and revoke access. Unbinding normally does not delete the service instance or underlying resource. Deprovision is the operation that tears down the instance, so never delete the service instance record when a single binding is revoked.

## 5. Entity Design in Spring Boot

With Spring Boot and Spring Data JPA, a service instance can be represented as an entity. The example below illustrates identifier, state, and optimistic locking fields:

~~~java
package com.example.broker.persistence;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "service_instance")
public class ServiceInstanceEntity {

    @Id
    @Column(name = "service_instance_id", nullable = false)
    private String serviceInstanceId;

    @Column(name = "service_id", nullable = false)
    private String serviceId;

    @Column(name = "plan_id", nullable = false)
    private String planId;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "provider_name", nullable = false)
    private String providerName;

    @Column(name = "provider_account")
    private String providerAccount;

    @Column(name = "provider_region")
    private String providerRegion;

    @Column(name = "provider_resource_id")
    private String providerResourceId;

    @Column(name = "provider_operation_id")
    private String providerOperationId;

    @Enumerated(EnumType.STRING)
    @Column(name = "state", nullable = false)
    private InstanceState state;

    @Column(name = "request_fingerprint", nullable = false)
    private String requestFingerprint;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    private long version;

    protected ServiceInstanceEntity() {
    }

    public String getServiceInstanceId() {
        return serviceInstanceId;
    }

    public String getProviderResourceId() {
        return providerResourceId;
    }

    public void setProviderResourceId(String providerResourceId) {
        this.providerResourceId = providerResourceId;
    }

    public InstanceState getState() {
        return state;
    }

    public void setState(InstanceState state) {
        this.state = state;
    }

    public String getProviderOperationId() {
        return providerOperationId;
    }

    public void setProviderOperationId(String providerOperationId) {
        this.providerOperationId = providerOperationId;
    }
}
~~~

Internal states can be represented by an enum:

~~~java
public enum InstanceState {
    PROVISIONING,
    ACTIVE,
    UPDATE_IN_PROGRESS,
    DEPROVISIONING,
    FAILED,
    UNKNOWN
}
~~~

These states are an illustrative internal model. The broker can add states such as PROVISIONING_UNKNOWN or DELETE_PENDING if finer-grained recovery distinction is needed.

The repository provides lookup by ID:

~~~java
public interface ServiceInstanceRepository
        extends JpaRepository<ServiceInstanceEntity, String> {

    Optional<ServiceInstanceEntity> findByServiceInstanceId(
            String serviceInstanceId);

    List<ServiceInstanceEntity> findByTenantIdAndState(
            String tenantId, InstanceState state);
}
~~~

In a real implementation, add constructors, factory methods, or mappers to construct entities consistently. Do not let multiple business classes directly mutate identifier and state fields without going through the broker's state transition rules.

## 6. Extracting instance_id from the OSB Request and Looking Up the Record

Across lifecycle operations, the platform places instance_id in the URL. Spring Cloud Open Service Broker receives the request and passes the information to the service handler per the framework's abstraction. The handler must use that ID to locate the internal record.

A management service can expose a lookup method:

~~~java
@Service
public class ServiceInstanceRegistry {

    private final ServiceInstanceRepository repository;

    public ServiceInstanceRegistry(ServiceInstanceRepository repository) {
        this.repository = repository;
    }

    public ServiceInstanceEntity require(String instanceId) {
        return repository.findByServiceInstanceId(instanceId)
                .orElseThrow(() -> new InstanceNotFoundException(instanceId));
    }
}
~~~

InstanceNotFoundException is an application business exception. The OSB error translation layer must map it to a response compliant with the endpoint contract and framework version.

During lookup, the broker must verify whether the request's tenant or context matches the tenant that owns the record. Merely knowing instance_id is not enough to permit a caller to operate on an instance. If an authenticated request belongs to a different tenant, the broker must reject it per authorization policy.

Do not look up an instance by taking tenant_id from an arbitrary parameter and ignoring the authenticated identity. Platform context must be checked against integration configuration and the platform client's identity.

## 7. Creating the Mapping Record Before Calling the Provider

A helpful design pattern is creating the internal record in the PROVISIONING state before calling the provider API. This gives the broker a durable trail of the request even if the process terminates mid-flight.

Processing flow:

1. Check whether instance_id already exists.
2. If not, create a PROVISIONING record with service ID, plan ID, tenant, and request fingerprint.
3. Commit the record before calling the provider.
4. Call the provider to create the resource.
5. Save provider_resource_id and the operation ID if any.
6. Monitor until the resource is ready.
7. Transition the state to ACTIVE.

Do not hold a database transaction open for the entire duration of a cloud API call that may take several minutes. Long transactions easily hold locks, exhaust connection pools, and cause contention. Instead, use short transactions to write state before and after each external step.

This can be illustrated with an orchestration service:

~~~java
public ProvisionResult provision(ProvisionCommand command) {
    ServiceInstanceEntity instance =
            instanceWriter.createProvisioningRecord(command);

    ProviderCreateResult result =
            providerClient.createResource(
                    command.providerRequest(),
                    command.idempotencyKey());

    instanceWriter.attachProviderResource(
            instance.getServiceInstanceId(),
            result.resourceId(),
            result.operationId());

    if (result.completed()) {
        instanceWriter.markActive(instance.getServiceInstanceId());
        return ProvisionResult.completed();
    }

    return ProvisionResult.inProgress(result.operationId());
}
~~~

The instanceWriter methods should execute short transactions and check the current state. For example, allow attaching a provider resource only while the instance is still in PROVISIONING or a predefined recovery state.

This snippet illustrates orchestration structure, not a complete ProvisionService implementation for all Spring Cloud Open Service Broker versions. Map the result to the response type required by the framework version in use.

## 8. Idempotency When the Platform Resends Provision

The platform may retry on timeouts or dropped connections. For example, the broker received the request, the provider created the database, but the response was lost in transit. The platform does not know whether the resource was created and resends the request with the same instance_id.

The broker must detect the duplicate request so it does not create another resource. You can use instance_id as the primary lookup key combined with the request fingerprint:

- If no record exists, start provisioning.
- If a record exists with the same service ID, plan ID, and equivalent request content, continue or return a result based on current state.
- If a record exists but the new request has a different service or plan, reject with a conflict per the OSB contract.
- If the instance is currently provisioning, do not start a second provider operation.
- If the instance is already ACTIVE, return a result matching idempotency semantics and current state.

The request fingerprint can be computed from meaningful request fields such as service ID, plan ID, normalized tenant context, and canonicalized parameters. Do not include raw secrets in the fingerprint. If the request contains credentials or sensitive data, handle them separately by stripping them or using an appropriate keyed hash.

The provider should also receive a stable idempotency key if its API supports one. You can use instance_id combined with the operation type and a logical change sequence number. For the initial provision, a stable key helps the provider return the same result when the broker retries the resource creation call.

If the provider does not support idempotency keys, the broker can use deterministic resource names or tags carrying a correlation ID to search for an already-created resource before issuing a new create command. This approach depends on the provider's query capabilities and uniqueness guarantees.

## 9. Handling the Failure Window Between Provider and Broker Database

A tricky scenario occurs when the provider has successfully created the resource, but the broker has not yet saved provider_resource_id.

For example:

1. The broker creates the PROVISIONING record.
2. The broker sends the create database command.
3. The provider creates database db-98135.
4. The provider returns a response.
5. The broker process crashes before updating its internal database.

After restart, the record is still in PROVISIONING and lacks provider_resource_id. If the broker creates the resource again without checking, a second database may be created.

To reduce this risk, combine these mechanisms:

- Provider idempotency key: send the same key on retries of the same operation.
- Deterministic name: name the resource based on a stable identifier checked against provider rules and limits.
- Provider tags/labels: attach service_instance_id or a correlation ID to resource metadata.
- Lookup before create: before recreating, search for a resource with the matching tag or name.
- Reconciliation: scan provisioning records and compare them against actual resources.
- Operation journal: record each step and provider operation code so execution can resume.

Do not use instance_id directly as the resource name if it may contain invalid characters, exceed length limits, or expose internal identifiers. You can derive a shortened or encoded name, provided you store the relationship between that name and instance_id.

## 10. Storing Asynchronous Operation State

Some providers return an operation ID instead of finishing resource creation immediately. For example, a database creation API returns task-456 with status ACCEPTED. The broker needs to store provider_operation_id alongside service_instance_id.

A separate operation record can have the following structure:

~~~sql
CREATE TABLE provider_operation (
    operation_id VARCHAR(255) PRIMARY KEY,
    service_instance_id VARCHAR(255) NOT NULL,
    operation_type VARCHAR(40) NOT NULL,
    provider_operation_id VARCHAR(512),
    state VARCHAR(40) NOT NULL,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    last_error_code VARCHAR(100),
    FOREIGN KEY (service_instance_id)
        REFERENCES service_instance(service_instance_id)
);
~~~

When the platform calls last_operation, the broker looks up the internal operation state using service_instance_id and the operation identifier returned by the broker per the OSB contract. If the provider is still processing, the broker reports in progress; when the provider finishes, the broker updates both the instance and operation records.

Do not rely on an open HTTP request to hold state. The broker may run multiple replicas, restart, or receive a last_operation request on a different replica. State must be stored in shared storage with appropriate read consistency.

Also distinguish the broker's operation ID from the provider's operation ID. The platform tracks operations per the OSB contract; the broker uses the provider operation ID to call the provider's API. The two IDs may differ and must be mapped if the framework or business logic requires it.

## 11. Using Mapping During Updates

When the platform requests a service instance update, the broker looks up instance_id to retrieve:

- The current provider_resource_id.
- The current service ID and plan ID.
- The tenant owning the instance.
- The provider account and region.
- The instance state and any in-progress operation.

The broker then verifies the target service ID and plan in the request, checks updateability, and calls the provider using provider_resource_id.

For example, the platform requests upgrading PostgreSQL from the small plan to production. The broker does not create a new database under a different instance_id. It finds the database attached to that instance_id and asks the provider to adjust compute or storage per policy. If the provider requires creating a new resource for migration, the broker must store an additional mapping or replacement relationship and switch the primary mapping only after migration succeeds.

Do not update plan_id in the internal record before the provider finishes applying the change if the operation can fail. You can store target_plan_id separately in the operation to represent the in-flight target. Once complete, the broker commits the new plan alongside the actual provider state.

## 12. Using Mapping During Binding and Deprovisioning

### 12.1. Binding

When the platform sends a bind request with instance_id and binding_id, the broker looks up the service instance, verifies the tenant, ACTIVE state, and bindability. The broker then uses provider_resource_id to create access credentials or a binding object at the provider.

Example with PostgreSQL:

- instance_id maps to database ID db-98135.
- binding_id identifies a specific consumer.
- The broker creates a dedicated database user for that binding.
- The broker saves the provider binding ID or secret reference.
- The broker returns credentials in the binding response per the OSB contract.

Do not create a single shared credential across all bindings if individual applications need independent access revocation. Secrets must be protected and never logged.

### 12.2. Deprovisioning

When the platform requests deprovisioning, the broker looks up instance_id and retrieves provider_resource_id. The broker verifies the required service/plan/context and calls the provider to delete the resource.

If the provider returns a deleting status, the broker keeps the record in DEPROVISIONING and tracks the operation. Only after confirming the resource has been reclaimed does the broker mark the instance deprovisioned or move the record to an archived state per policy.

Keeping a tombstone or history record can be useful for handling retries and investigations. Deleting the record immediately after the provider deletes the resource can cause the broker to lose the trail needed to recognize repeated DELETE requests or detect orphaned resources. Retention policies should balance idempotency, auditing, and data protection requirements.

## 13. Tenant Context and Ownership Isolation

A broker may serve multiple organizations, spaces, projects, or tenants. In that case, mapping is not only instance_id to provider_resource_id; it must also record who owns the instance.

Tenant info may come from the context sent by the platform with the request, but the broker must validate it within the scope of the authenticated platform identity. Never treat arbitrary fields in the request body as proof of ownership.

When accessing an instance, check all of the following together:

- instance_id exists.
- The caller's tenant or context is permitted to access the instance.
- Service ID and plan ID match the operation.
- Current state permits the operation.
- Provider account/region come from the trusted stored record, not arbitrary input.

If the broker uses a shared cloud account to create resources for multiple tenants, provider_resource_id must be stored alongside the provider account and tenant mapping. If each tenant has its own provider account, store a reference to the appropriate credential or secret manager entry. Never store plaintext access keys in the service instance record.

## 14. Recovery and Mapping Reconciliation

Over time, broker state and provider state can drift. For instance, an operator manually deletes a database in the cloud, or the broker loses connectivity right after the provider finishes an operation.

Reconciliation is the process of comparing internal records against actual resources to detect and resolve discrepancies.

Cases to detect:

| Broker state | Provider state | Suggested handling |
|---|---|---|
| PROVISIONING, no resource ID yet | Resource exists with matching tag | Reattach resource ID and continue checking |
| ACTIVE, has resource ID | Provider cannot find resource | Mark UNKNOWN or needs attention; investigate out-of-band deletion |
| ACTIVE | Resource exists, but config differs from plan | Alert on drift and decide whether to reconcile or require operator action |
| DEPROVISIONING | Provider already deleted resource | Complete deprovisioning and release state |
| No broker record | Provider has resource with broker tag | Identify orphan resource and handle per policy |
| PROVISIONING past timeout | Provider operation still running | Continue polling or move to recovery queue |

Do not automatically delete every resource lacking a broker record the moment it is found. The resource may belong to another system or be part of a migration workflow. Rely on tags, provider account, timestamps, audit logs, and ownership rules to identify orphan resources.

Reconciliation should be idempotent and safe to run repeatedly, log its actions, and alert when automatic remediation is not possible. With large instance counts, paginate by provider, region, or tenant and apply rate limits to avoid overloading provider APIs.

## 15. Securing Mapping Data

Mapping contains internal identifiers and information that can facilitate resource access. Protect this data:

- Restrict read/write permissions on service_instance and service_binding tables.
- Do not return provider_resource_id if the platform does not need to know it.
- Do not store plaintext credentials in mapping tables.
- Store secret references or secret identifiers in a secret manager.
- Encrypt sensitive data at rest and in transit.
- Audit create, mapping update, delete, and reconciliation operations.
- Do not log requests containing secrets or sensitive provider responses.
- Check tenant ownership before any operation based on instance_id.

An unguessable ID is not an authorization mechanism. Even when instance_id is a random UUID, the broker must still authenticate the caller and check the tenant before allowing an operation.

## 16. Common Pitfalls When Mapping Instances

| Symptom | Possible cause | Remediation |
|---|---|---|
| Deprovision cannot find resource | Only stored instance_id, not provider_resource_id or provider account | Store complete routing info to the provider |
| Provision retry creates two databases | No idempotency key or lookup before create | Use provider tokens, deterministic tags, and reconciliation |
| Update modifies wrong resource | Looked up by display name or untrusted parameter | Look up by instance_id and stored mapping |
| Another tenant's request accesses instance | No tenant ownership check | Cross-check context against authenticated identity |
| Broker restart loses state | Stored mapping in memory only | Use a durable database |
| Multiple replicas overwrite state | No concurrency control | Use optimistic locking or transactions |
| Provider created resource, but broker DB lacks ID | Crash between two systems | Use idempotency, tags, and reconciliation |
| Unbind accidentally deletes service instance | Combined binding and instance data | Manage the two lifecycles in two separate records |
| Deleting record right after deprovision breaks retries | No tombstone or history retained | Retain deprovisioned state per policy retention period |
| Provider ID alone cannot route request | Missing account, project, or region | Store provider scope alongside resource ID |

## 17. Steps to Implement Mapping in a Spring Cloud Broker

When building instance_id mapping functionality, you can follow this sequence:

1. Identify which platforms call the broker and the uniqueness scope of instance_id.
2. Design the service instance, binding, and provider operation entities.
3. Choose a durable database and create required keys, indexes, and constraints.
4. Store service ID, plan ID, tenant context, and provider scope.
5. Build a repository to look up by instance_id.
6. Build a provider adapter that returns resource ID and operation ID.
7. Create the PROVISIONING record before calling the provider.
8. Implement idempotency and duplicate request handling.
9. Update the mapping after the provider returns a result.
10. Use the mapping in update, binding, unbind, and deprovision.
11. Add reconciliation to recover from the failure window between broker and provider.
12. Test multiple replicas, timeouts, retries, tenant mismatches, and failed provider calls.

Separate layers by responsibility:

- OSB handler receives requests and converts protocol data into business commands.
- Instance service manages state and mapping.
- Repository persists data durably.
- Provider adapter calls provider APIs.
- Operation coordinator tracks long-running operations.
- Reconciliation worker compares broker and provider states.

This separation allows changing providers without changing the platform's instance identification logic.

## 18. Mapping Verification Checklist

- [ ] Platform-sent instance_id is stored durably.
- [ ] provider_resource_id is stored separately and not confused with instance_id.
- [ ] Mapping includes provider account, project, or region when needed.
- [ ] Service ID and plan ID are stored for lifecycle processing.
- [ ] Tenant ownership is determined and verified on every operation.
- [ ] PROVISIONING record is saved before calling the provider.
- [ ] Duplicate requests do not create duplicate resources.
- [ ] A recovery path exists when the provider created the resource before the broker saved its ID.
- [ ] Provider operation ID is stored for asynchronous operations.
- [ ] Update, binding, and deprovision all look up the mapping correctly.
- [ ] Bindings are stored separately from service instances.
- [ ] Deprovision retries do not delete or release state multiple times.
- [ ] State is protected when multiple replicas update concurrently.
- [ ] Reconciliation and orphan resource detection are in place.
- [ ] Secrets are not stored in plaintext in mapping tables or logs.
- [ ] Changes to identifiers and states are audited.

Mapping instance_id to provider resources is the foundation for a broker to reliably manage the service instance lifecycle. The platform keeps its identifier; the broker stores the relationship to provider resource ID, scope, and state; the provider adapter executes operations on actual resources. When mapping is durably stored with tenant checks, idempotency, and reconciliation, the broker can handle retries, restarts, and provider changes while continuing to manage the exact instance created by the platform.
