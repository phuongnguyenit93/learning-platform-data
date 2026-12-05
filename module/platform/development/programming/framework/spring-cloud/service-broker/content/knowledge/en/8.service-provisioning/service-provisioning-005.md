# Provisioning Shared vs. Dedicated Resources

## 1. Two Ways to Organize Resources During Provisioning

Provisioning is the process where a service broker receives a request from the platform, allocates a service instance, and prepares resources for the consumer to use. For the same kind of service, the broker can deploy resources on shared infrastructure or allocate a dedicated resource per instance.

In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker provides the contracts and integration components for the Open Service Broker API (OSB API). The API defines how the platform requests instance creation; the broker decides which physical or logical resource that instance maps to, how tenants are isolated, and how resources are reclaimed on deprovision.

Two common models:

- **Shared resource:** multiple service instances share an underlying infrastructure or resource pool. The broker creates a separate logical partition for each instance, such as a database/schema, bucket prefix, queue, or sub-namespace.
- **Dedicated resource:** each service instance receives its own dedicated resource, such as a dedicated database server, cluster, storage volume, or standalone deployment.

The distinction to keep in mind is that shared does not mean all tenants share a single identity or directly access the same data. A platform may be shared while each instance still has its own database, schema, credentials, and limits. Similarly, dedicated describes the level of resource exclusivity; it does not automatically guarantee security if the broker misconfigures access permissions.

```mermaid
flowchart TB
    Broker[Service Broker]
    InstanceA[Instance A]
    InstanceB[Instance B]
    InstanceC[Instance C]
    Shared[Shared database cluster]
    DB_A[Database / schema A]
    DB_B[Database / schema B]
    Dedicated[Dedicated database C]
    Broker --> InstanceA
    Broker --> InstanceB
    Broker --> InstanceC
    InstanceA --> Shared
    InstanceB --> Shared
    Shared --> DB_A
    Shared --> DB_B
    InstanceC --> Dedicated
```

The diagram illustrates two selectable strategies: Instances A and B receive logical allocations on a shared pool, while Instance C receives a dedicated resource. Each instance is mapped according to the provisioning strategy defined for its plan.

## 2. Comparing Shared Resources and Dedicated Resources

| Criterion | Shared resource | Dedicated resource |
|---|---|---|
| Allocation method | Create a partition or allocation from an existing pool. | Create or dedicate a standalone resource for the instance. |
| Provisioning time | Usually fast if the pool is already ready. | Usually longer because the resource must be created, configured, and awaited. |
| Cost | Efficient resource utilization, lower cost per instance. | Higher cost due to dedicated capacity or compute. |
| Tenant density | Many instances share the underlying platform. | Each instance has its own resource scope. |
| Isolation | Depends on logical partitioning, permissions, and resource limits. | Stronger infrastructure-level isolation possible, though proper network and IAM config are still required. |
| Scalability | Must manage capacity and resource contention within the pool. | Scales by creating or resizing dedicated resources; can consume time and quota. |
| Failure blast radius | Pool outages can affect multiple instances. | Outages are generally more contained, depending on shared dependencies underneath. |
| Deprovision | Delete the instance's allocation; keep the pool while other tenants still use it. | Reclaim the dedicated resource and handle associated data, snapshots, and backups. |

Neither model is universally better. The broker should choose based on workload characteristics, isolation requirements, SLA, cost, provisioning time, recoverability, and infrastructure provider limits.

## 3. Selecting a Strategy by Service Plan

A service plan describes the service tier chosen by the consumer. The broker can map each plan to a different provisioning strategy. For example:

| Service plan | Strategy | Illustrative allocation method |
|---|---|---|
| `starter` | Shared | Create a separate database or schema inside a shared database cluster. |
| `standard` | Shared with higher quota | Use a higher-capacity pool with dedicated connection and storage limits. |
| `isolated` | Dedicated | Create a dedicated database server or instance for the consumer. |
| `high-availability` | Dedicated or dedicated resource group | Provision resources with replicas, backups, and failover policies. |

The OSB API does not mandate a standard field named `resource_mode` to distinguish shared from dedicated. This is an internal broker decision, usually stored in plan configuration, a registry, or private metadata. The broker can publish plan descriptions and characteristics through the catalog, but should not assume the platform will understand a custom field outside the contract.

Example internal configuration:

```yaml
plans:
  starter:
    resourceMode: SHARED
    pool: postgres-general
    maxConnections: 10
    storageLimitMb: 10240
  isolated:
    resourceMode: DEDICATED
    providerClass: postgres-large
    backupPolicy: daily
```

This is an illustrative configuration for the broker application, not a mandatory OSB catalog format. The provision request sends `service_id` and `plan_id`; the broker looks up trusted configuration by those two IDs to select the strategy. Never allow a client to send `resourceMode=DEDICATED` in `parameters` and self-upgrade resources beyond the plan they selected.

### 3.1. Decision Factors

Before choosing shared or dedicated, answer the following questions:

1. Does the data require physical isolation or specific compliance policies?
2. Is the workload stable and predictable in CPU, RAM, IOPS, connections, or throughput?
3. Does the infrastructure support safe logical partitioning and per-tenant quota enforcement?
4. Does the shared pool have enough capacity during peak hours and during a node failure?
5. What is the maximum provisioning duration acceptable to the platform?
6. Does the cost of dedicating resources align with the plan's pricing and quota?
7. On deprovision, under what retention policy should data be deleted, archived, exported, or retained?

The broker can use shared for entry plans and dedicated for premium plans. It can also use shared for the control plane while dedicating the data plane. Boundaries must be clearly defined: which components are shared, which are dedicated, and where isolation mechanisms apply.

## 4. Data Model for Managing Allocations

The broker must distinguish the OSB service instance from the actual infrastructure resource. An instance has a platform-provided identifier; the physical or logical resource has a provider-generated ID. Between them, a linking record is needed so the broker can update, deprovision, and reconcile.

An illustrative storage model:

```text
service_instance
  instance_id            -- ID from the OSB path
  service_id
  plan_id
  consumer_context       -- organization, space, app, or tenant
  state                  -- PROVISIONING, ACTIVE, DEPROVISIONING...
  resource_mode          -- SHARED or DEDICATED (internal)
  allocation_id
  created_at
  updated_at

resource_allocation
  allocation_id
  instance_id
  provider_type
  provider_resource_id   -- database/schema/volume/cluster ID at the provider
  pool_id                -- populated for shared allocations
  quota                  -- limits assigned to the instance
  state
  created_at
  released_at

resource_pool
  pool_id
  provider_resource_id
  capacity_total
  capacity_reserved
  state

broker_operation
  operation_id
  instance_id
  operation_type         -- PROVISION, UPDATE, DEPROVISION
  state                  -- IN_PROGRESS, SUCCEEDED, FAILED
  idempotency_key
  started_at
  completed_at
```

This is a conceptual schema, not an OSB API-mandated schema. In an actual database, include foreign keys, unique constraints, indexes, and an appropriate retention strategy. `instance_id` must be unique within the broker's scope; one instance must not unintentionally have two active allocations. For shared pools, capacity reservation must be protected by a transaction or equivalent synchronization mechanism so two concurrent requests do not over-allocate quota.

Do not store passwords or tokens in `consumer_context`, `quota`, or operation logs. Credentials must be stored in a secret manager or encrypted store; the broker database should store only references when possible.

## 5. General Provisioning Flow

When the platform sends `PUT /v2/service_instances/{instance_id}`, the broker must handle both the OSB contract and the internal resource strategy.

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker API
    participant S as Provisioning service
    participant DB as Broker database
    participant R as Resource strategy
    participant I as Infrastructure provider
    P->>B: PUT /v2/service_instances/{id}
    B->>S: CreateServiceInstanceRequest
    S->>S: Validate service, plan, parameters
    S->>DB: Check instance/idempotency
    S->>DB: Persist instance and operation
    alt Provisioning completes within request
        S->>R: Select SHARED or DEDICATED and allocate
        R->>I: Allocate or create resource
        I-->>R: Resource reference
        R-->>S: Allocation result
        S->>DB: Persist allocation and ACTIVE state
        S-->>B: Provision response
        B-->>P: 201 Created
    else Provisioning continues in background
        S-->>B: Accepted with operation ID
        B-->>P: 202 Accepted
        S->>R: Background worker selects strategy
        R->>I: Allocate or create resource
        I-->>R: Resource reference
        R-->>S: Allocation result
        S->>DB: Persist allocation and ACTIVE state
    end
```

A synchronous or asynchronous workflow should follow these logical steps:

1. **Validate the request:** check the broker client, OSB API version, path ID, and body.
2. **Check service/plan:** confirm `service_id` and `plan_id` exist, the plan is still offered, and the request contains all required parameters.
3. **Identify the consumer:** read organization, space, app, or context sent by the platform; validate data against tenant policy.
4. **Check idempotency:** look up any instance or operation already created for this `instance_id`.
5. **Record intent:** persist the instance in `PROVISIONING` state and the operation before performing external side effects.
6. **Select strategy:** based on trusted plan configuration, choose shared or dedicated.
7. **Allocate:** reserve capacity and create a logical allocation, or create a dedicated resource.
8. **Save binding link:** save the provider resource ID, allocation ID, quota, and state.
9. **Complete:** transition the instance to `ACTIVE`, mark the operation succeeded, and return a response per the OSB API.

If the resource is not ready immediately, the broker can use asynchronous processing when the request permits it. Do not return `201 Created` before the resource meets the readiness criteria promised by the service.

## 6. Provisioning Shared Resources

With shared resources, the broker manages an infrastructure pool and creates a separate logical allocation for each service instance. A pool can be a database cluster, Redis cluster, object storage account, Kubernetes cluster, or message broker cluster.

### 6.1. Creating Logical Partitions

For example, with a shared PostgreSQL cluster, each instance can receive its own database or schema. The broker creates a dedicated role and credentials for that allocation, then grants permissions solely on the corresponding database/schema. An instance must never use credentials with cluster-wide admin privileges.

```mermaid
flowchart TB
    Pool[Shared PostgreSQL cluster]
    A[Instance A]
    B[Instance B]
    C[Instance C]
    DBA[Database A + role A]
    DBB[Database B + role B]
    DBC[Database C + role C]
    Pool --> DBA
    Pool --> DBB
    Pool --> DBC
    A --> DBA
    B --> DBB
    C --> DBC
```

Other partitioning patterns also apply:

- Object storage: a separate bucket per instance or a prefix with access-restricting policies.
- Message broker: a dedicated virtual host, namespace, queue, or topic with dedicated ACLs.
- Redis: database indexes or key prefixes provide only logical separation; carefully evaluate provider security boundaries before using them for untrusted tenants.
- Kubernetes: a separate namespace per instance in a shared cluster, paired with `ResourceQuota`, `NetworkPolicy`, `ServiceAccount`, and RBAC.

Merely using prefixes or naming conventions does not create a security boundary by itself. The broker must configure ACLs, credentials, network policies, and quotas on the target system so a tenant cannot access another tenant's allocation.

### 6.2. Managing Capacity and Quotas

A shared pool has a total capacity limit. The broker must track used capacity, reserved capacity, and available capacity. When a new request arrives, checking and reserving must happen atomically or be coordinated with an appropriate lock.

For example, a pool has a limit of 1,000 connections. If two concurrent requests both read 100 connections remaining and both reserve 80, total reservations will exceed capacity. The right approach is a conditional update inside a transaction, optimistic locking/versioning, or an atomic reservation mechanism.

Quotas can be enforced at multiple levels:

- **Per instance:** connections, storage, queues, requests, or CPU the instance is allowed to consume.
- **Per tenant:** total resources an organization, space, or tenant may consume.
- **Per pool:** total resources the provider can safely supply.
- **Global:** operational limits protecting the entire broker and infrastructure.

The broker must check both per-instance quotas and total pool capacity. A plan may permit 20 connections per instance, but if the pool is nearly out of capacity, the broker must reject or queue the request per policy rather than over-allocating.

### 6.3. Deprovisioning a Shared Allocation

When deprovisioning an instance using a shared resource, the broker reclaims only that instance's allocation: deleting the associated database/schema, role, bucket, queue, namespace, or ACL; releasing the reservation; and updating the allocation to `RELEASED`.

The broker must not delete the shared pool or cluster when only one instance is deprovisioned. A pool is reclaimed only by a separate administrative workflow when no allocations or required dependencies remain. This is the most important difference between deleting a tenant allocation and deleting the shared platform.

## 7. Provisioning Dedicated Resources

With dedicated resources, each instance receives a resource reserved exclusively for it. For example, the broker creates a separate database server, a managed database instance, a separate volume, or a Kubernetes deployment with its own node pool as requested.

A dedicated flow typically includes:

1. Check quota and provider provisioning capability.
2. Create the resource with a name/tag traceable back to `instance_id`.
3. Configure networking, encryption, backups, monitoring, and IAM.
4. Wait for the provider to report the resource is ready.
5. Save the provider resource ID and required attributes.
6. Transition the instance to `ACTIVE` only when it can satisfy the service contract.

For example, a dedicated database plan might create a managed database instance via a provider API. The provider may return state `CREATING`; the broker must track until `AVAILABLE`, or mark the operation failed if the provider returns a terminal error. Do not issue credentials to the consumer before the database is ready to accept connections.

### 7.1. Tagging and Resource Lookup

Dedicated resources need metadata or tags traceable back to the broker instance, such as:

```text
managed-by = service-broker
broker-instance-id = inst-1001
service-id = managed-database
plan-id = isolated
environment = production
```

Tags help reconciliation detect orphan resources if the broker crashes between the provider finishing resource creation and the broker database persisting the result. Do not put credentials or personal information into tags because tags may be readable by multiple management systems.

### 7.2. Deprovisioning a Dedicated Resource

When deprovisioning, the broker looks up the provider resource ID from the stored allocation, verifies it belongs to the right instance, and asks the provider to delete it. Depending on policy, the broker may also need to handle snapshots, backups, encryption keys, DNS records, security groups, or network attachments.

Mark the instance deleted only after the resource is reclaimed or enters the defined terminal cleanup state. If the provider times out and the outcome is unknown, the broker must query resource status before sending the delete command again. Never assume a timeout means the provider did not execute the operation.

## 8. Organizing Strategies in a Spring Application

To support both models, separate provisioning orchestration from concrete allocation mechanics. A small abstraction can represent the strategy:

```java
public interface ResourceProvisioningStrategy {
    ResourceMode mode();

    Mono<ResourceAllocation> provision(
            ProvisioningContext context);

    Mono<Void> deprovision(
            ResourceAllocation allocation);
}
```

`SharedResourceStrategy` is responsible for reserving capacity, creating logical allocations, and releasing allocations. `DedicatedResourceStrategy` calls the provider to create/delete dedicated resources. `ResourceProvisioningService` reads plan configuration, selects the strategy, and manages instance state.

```java
public Mono<ResourceAllocation> provision(ProvisioningContext context) {
    ResourceMode mode = context.plan().resourceMode();

    ResourceProvisioningStrategy strategy = strategies.stream()
            .filter(candidate -> candidate.mode() == mode)
            .findFirst()
            .orElseThrow(() -> new IllegalStateException(
                    "No provisioning strategy for " + mode));

    return strategy.provision(context);
}
```

This is illustrative domain/application-layer code; the `ResourceMode`, `ProvisioningContext`, `ResourceAllocation` classes and bean registration must be defined in the application. It is not an interface signature mandated by the OSB API.

At the OSB integration layer, the `ServiceInstanceService` implementation receives the provision request, converts validated data into `ProvisioningContext`, and calls `ResourceProvisioningService`. The framework routes HTTP requests to the service bean. Do not place pool reservation, database creation, or Kubernetes API calls directly inside a controller.

## 9. State, Asynchronous Processing, and OSB Responses

Shared allocations can finish quickly when the pool is already available. Dedicated provisioning usually takes longer because the provider must create compute, storage, networking, or databases. However, either model may need asynchronous execution if the operation exceeds HTTP request timeouts.

The OSB API uses `accepts_incomplete=true` for the client to indicate whether it accepts asynchronous operations. If completed synchronously, the broker can return `201 Created`. If accepted for background processing, the broker returns `202 Accepted` along with `operation` info so the client can poll `last_operation`. If the operation must be asynchronous but the client does not accept it, the broker must return an appropriate error, typically `422 Unprocessable Entity` with error `AsyncRequired`.

An internal state machine might look like:

```mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> ACTIVE: Allocation ready
    PROVISIONING --> PROVISION_FAILED: Permanent failure
    PROVISIONING --> CLEANUP_REQUIRED: Partial resource created
    CLEANUP_REQUIRED --> PROVISION_FAILED: Compensation complete
    ACTIVE --> DEPROVISIONING: Delete requested
    DEPROVISIONING --> DEPROVISIONED: Resource released
    DEPROVISIONING --> DEPROVISION_FAILED: Provider failure
    DEPROVISION_FAILED --> DEPROVISIONING: Retry/reconciliation
```

Internal states can be more detailed than protocol values. The last operation endpoint must map back to `in progress`, `succeeded`, or `failed` per the OSB API. The broker should persist operations durably in a database or shared queue; never keep state solely in one replica's memory.

Example asynchronous response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-inst-1001"
}
```

The platform continues polling:

```http
GET /v2/service_instances/inst-1001/last_operation?service_id=managed-database&plan_id=isolated&operation=provision-inst-1001 HTTP/1.1
```

While waiting on the provider, the broker returns `state: "in progress"`. When the resource is ready, the broker returns `state: "succeeded"`. If the operation fails terminally, return `state: "failed"` with a sanitized description.

## 10. Idempotency, Retries, and Error Recovery

The platform may retry provisioning after a timeout or dropped connection, even when the provider already created the resource but the broker never received the response. Therefore, the broker must ensure a single `instance_id` does not produce multiple unintended allocations.

Principles to apply:

- Put a unique constraint on `instance_id` and check whether the request was already accepted before creating resources.
- If a duplicate request has the same service, plan, and meaningful parameters, return the result of the recorded operation.
- If the same `instance_id` arrives with a conflicting service/plan or parameters, return a conflict error.
- Generate a stable `operation_id` and persist it before calling the provider.
- Use the provider's idempotency token if available; otherwise, tag with `instance_id` and look up the resource before recreating.
- Use an atomic transaction or reservation when allocating shared pool capacity.
- For dedicated resources, persist creation intent and tag resources before calling the provider so reconciliation can find partially created resources.
- Retry only transient errors with backoff, attempt limits, and explicit timeouts.

### 10.1. Handling Partial Provisioning

A provision attempt may fail after creating part of the resource. For example, the broker creates the database successfully but fails when creating the user; or creates a dedicated instance but times out before receiving the provider ID.

The broker needs a compensation policy:

1. Identify the exact created resource using the provider ID, idempotency key, or tags.
2. Reclaim the created components if provisioning cannot be completed.
3. If immediate deletion fails, save `CLEANUP_REQUIRED` state and place it into a retry/reconciliation queue.
4. Never transition the instance to `ACTIVE` when credentials or partitions are not fully configured.
5. Record the sanitized error and operation ID for operator traceability.

For shared resources, compensation must delete only the specific allocation and refund the reservation without affecting other tenants' allocations. For dedicated resources, verify the provider resource ID belongs to the exact instance before deleting.

## 11. Security and Tenant Isolation

Shared resources increase tenant density on a single platform, making logical isolation mandatory. The broker must ensure each allocation has its own identifier, credentials, permissions, and quota. Common measures include:

- Creating separate databases/schemas/users or buckets/queues/namespaces per instance.
- Enforcing ACLs or RBAC on the target system; do not rely solely on resource names.
- Using network policies, firewalls, or security groups to restrict access paths.
- Limiting CPU, RAM, connections, storage, IOPS, and throughput per plan.
- Encrypting data in transit and at rest; managing encryption keys according to tenant policy.
- Storing credentials in a secret manager, returning only necessary credentials via bindings and revoking them on unbind.
- Disallowing `parameters` from selecting pools or upgrading resource mode beyond the plan's entitlements.
- Recording audit events for allocation creation, modification, and revocation; never writing secrets into logs.

Dedicated resources reduce blast radius across tenants, yet still require verifying provider permissions, networking, encryption, backups, and control-plane access. A dedicated database that shares master credentials or an overly permissive security group still carries cross-access risk.

## 12. Applying to Cloud Foundry and Kubernetes

### 12.1. Cloud Foundry

Cloud Foundry sends provisioning requests with service ID, plan ID, instance ID, and organization/space context. The broker can use context to enforce organization or space quotas, select a pool by deployment region, and associate allocations with the right tenant.

For example, the `starter` plan creates a separate database inside a region's shared PostgreSQL cluster; the `isolated` plan creates a dedicated managed database instance. Both are a single service instance under the OSB API. The difference lies in the broker's resource strategy and provider mapping.

The broker should not rely solely on organization or space names. Use stable GUIDs sent by the platform and validate context against the system's trust boundaries.

### 12.2. Kubernetes

In Kubernetes, shared may mean multiple service instances sharing one cluster while each instance gets its own namespace or resource allocation. Dedicated may mean a dedicated cluster, dedicated node pool, or dedicated set of workloads/storage depending on plan requirements.

For a shared cluster, the broker should create a separate namespace, dedicated `ServiceAccount`, least-privilege `Role`/`RoleBinding`, `ResourceQuota`, `LimitRange`, and `NetworkPolicy` as appropriate. Do not use a single `cluster-admin` service account for all tenants.

For a dedicated cluster, the broker calls the provider or cluster management API to create the cluster and configure node pools, networking, storage classes, encryption, and access policies. Because this operation can take a long time, asynchronous operations and `last_operation` are needed for the platform to track progress.

## 13. Testing and Operations

Testing must cover provisioning strategy, isolation, concurrency, and recovery:

| Test group | What to verify |
|---|---|
| Strategy selection | Shared plans select shared strategy; dedicated plans select dedicated strategy. |
| Shared isolation | Two instances cannot read or write each other's allocations. |
| Shared capacity | Concurrent requests do not over-reserve capacity or quota. |
| Dedicated lifecycle | Resource is created, awaited until ready, linked to the right instance, and deleted by exact ID. |
| Idempotency | Retrying the same `instance_id` does not create duplicate allocations or provider resources. |
| Partial failure | Partial creations are compensated or moved to the cleanup queue. |
| Async operation | `202` includes an operation ID; last operation transitions properly from in progress to terminal state. |
| Deprovision | Shared releases only the allocation; dedicated reclaims the dedicated resource. |
| Security | Credentials and permissions are scoped per tenant; secrets never appear in logs. |
| Reconciliation | Orphan resources, stuck reservations, and expired operations are detected. |

In production, monitor allocations per pool, remaining capacity, provisioning success rate, provisioning duration by plan, operations stuck `IN_PROGRESS` too long, provider errors, pending cleanups, and resources without linked instances. For shared pools, alert early as capacity or quota approaches thresholds. For dedicated resources, watch for provider resources created without completing broker registration.

## 14. Design Principles to Remember

1. Shared resources share underlying infrastructure, but each instance still needs its own allocation and access boundary.
2. Dedicated resources reserve dedicated infrastructure for the instance; the broker must persist the provider resource ID to manage its lifecycle.
3. The shared/dedicated strategy is usually determined by the service plan and trusted broker configuration.
4. The OSB API standardizes the provision request; resource topology is the broker's implementation responsibility.
5. Shared pools require atomic reservations, quotas, and safeguards against tenant resource contention.
6. Shared deprovision releases only the allocation; dedicated deprovision reclaims the dedicated resource per data policy.
7. Long-running tasks need durable operations, `202 Accepted`, and the `last_operation` endpoint.
8. Idempotency, compensation, and reconciliation allow the broker to recover from timeouts or indeterminate provider results.
9. Both shared and dedicated models require IAM, network policies, secret management, and auditing.

By cleanly separating service instances, resource allocations, and provider resources, a broker can support multiple service tiers under a single OSB API contract. Choosing shared or dedicated becomes a controllable, measurable, and operable provisioning policy per plan.
