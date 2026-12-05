# Provisioning Databases, Caches, or Messaging Services via a Broker

## 1. The Broker's Role When Provisioning Infrastructure Services

A service broker provides a unified interface for platforms to request creating, updating, binding, and revoking services. Users choose a service and plan from the catalog; the platform sends requests via the Open Service Broker API (OSB API); the broker translates those requests into concrete operations on infrastructure systems.

With the `SPRING_CLOUD_SERVICE_BROKER` module, a single broker can offer multiple types of services such as relational databases, caches, and messaging systems. Each service type has a different lifecycle and provisioning approach:

- A database may require creating a database/schema, user, role, permissions, backup policy, and connection endpoint.
- A cache may require creating a logical database, key namespace, ACL user, quota, and Redis or cache provider endpoint.
- Messaging may require creating a virtual host, exchange, queue, topic, subscription, credentials, ACLs, and quotas.

The OSB API standardizes the contract between the platform and the broker. It does not prescribe which technology the broker must use to create a database, Redis instance, or Kafka topic. The broker is responsible for mapping the service/plan to the right provider, validating parameters, managing state, and ensuring resources are created in the proper scope.

```mermaid
flowchart LR
    Platform[Application Platform]
    API[OSB API]
    Broker[Spring Cloud Service Broker]
    Plan[Service / Plan resolver]
    Strategy[Provisioning strategy]
    DB[(Database provider)]
    Cache[(Cache provider)]
    MQ[(Messaging provider)]
    Platform --> API --> Broker --> Plan --> Strategy
    Strategy --> DB
    Strategy --> Cache
    Strategy --> MQ
```

The broker typically acts as a control plane: receiving requests, orchestrating providers, persisting mappings between service instances and real resources, issuing credentials through bindings, and reclaiming resources on deprovision. Applications consume the service via endpoints and credentials provided by the broker; applications do not need to know the administrative API details of each provider.

## 2. Mapping Service, Plan, and Resource Types

A service definition describes a service product. The service's plans define resource tiers or features. The broker uses `service_id` and `plan_id` to select the corresponding internal configuration.

Example catalog offerings:

| Service | Plan | Resource or Characteristics |
|---|---|---|
| `postgresql` | `starter` | Logical database in a shared PostgreSQL cluster with bounded storage and connections. |
| `postgresql` | `isolated` | Dedicated managed PostgreSQL instance with backups and HA configuration. |
| `redis-cache` | `basic` | Logical allocation on a shared Redis cluster with dedicated ACLs and quotas. |
| `redis-cache` | `dedicated` | Dedicated Redis deployment or managed cache instance. |
| `rabbitmq` | `standard` | Virtual host, user, and queues/exchanges on a shared RabbitMQ cluster. |
| `kafka` | `event-stream` | Topic, ACLs, partitions, and quotas on a managed Kafka cluster. |

The service and plan names above are examples. The broker must keep IDs stable because existing instances will continue referencing those IDs during updates, retrievals, and deprovisioning.

The OSB API does not require standard fields named `provider`, `resourceMode`, or `databaseEngine` in a plan. These choices usually reside in the broker's internal configuration. Catalog metadata can be used to display service characteristics, but custom metadata should not be treated as the authoritative source for provisioning entitlements.

Example internal configuration:

```yaml
servicePlans:
  postgresql:
    starter:
      resourceMode: SHARED
      provider: postgres-primary
      maxStorageMb: 10240
      maxConnections: 20
    isolated:
      resourceMode: DEDICATED
      provider: managed-postgres
      backupPolicy: daily
      highAvailability: true

  redis-cache:
    basic:
      resourceMode: SHARED
      provider: redis-general
      maxMemoryMb: 512
      maxConnections: 100

  rabbitmq:
    standard:
      resourceMode: SHARED
      provider: rabbitmq-primary
      maxQueues: 30
```

This is broker application configuration, not a mandatory catalog JSON structure. Do not allow platform requests to choose providers or upgrade resource modes outside the plan. The broker must look up trusted configuration using validated `service_id` and `plan_id` values.

## 3. Provisioning Requests from the Platform

The platform requests creating a service instance using:

```http
PUT /v2/service_instances/{instance_id}?accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Authorization: Basic <broker-credentials>
X-Broker-API-Version: 2.17
Content-Type: application/json
Accept: application/json

{
  "service_id": "postgresql",
  "plan_id": "starter",
  "organization_guid": "org-01",
  "space_guid": "space-01",
  "parameters": {
    "database_name": "orders",
    "backup_enabled": true
  },
  "context": {
    "platform": "cloud-foundry",
    "organization_name": "commerce",
    "space_name": "production"
  }
}
```

Key fields:

- `instance_id` in the path is the identifier assigned by the platform and used throughout the instance lifecycle.
- `service_id` and `plan_id` identify the product and service tier.
- `organization_guid`, `space_guid`, and `context` supply consumer or platform context when present.
- `parameters` contains additional broker-permitted configuration, such as database name or retention.
- `accepts_incomplete=true` indicates the platform accepts asynchronous processing.

The broker must validate all parameters server-side. JSON Schema in the catalog helps the platform render forms and validate inputs early, but it does not replace server-side broker validation. Do not directly accept arbitrary fields such as `providerUrl`, `adminPassword`, `clusterAdmin`, or `resourceMode` if they would let callers bypass plan boundaries or administrative permissions.

## 4. General Provisioning Workflow

A provisioning workflow can be broken down into independent steps:

1. Authenticate the broker client, OSB API version, and request identity.
2. Look up the service definition and plan from the catalog registry.
3. Validate parameters, context, consumer, and quota.
4. Check `instance_id` to handle idempotency.
5. Create instance and operation records in the broker database.
6. Select a provisioning strategy based on service, plan, and internal configuration.
7. Call the provider adapter to create the allocation or dedicated resource.
8. Save the provider resource ID, allocation, status, and operational info.
9. Create or reference secure credentials for subsequent bindings.
10. Transition the instance to `ACTIVE` once the resource is ready and return the OSB response.

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker API
    participant S as Provisioning service
    participant DB as Broker database
    participant A as Provider adapter
    participant I as Infrastructure provider
    P->>B: PUT service_instances/{id}
    B->>S: CreateServiceInstanceRequest
    S->>S: Validate service, plan, parameters
    S->>DB: Check instance and persist operation
    S->>A: Provision according to plan
    A->>I: Create database/cache/messaging allocation
    I-->>A: Provider resource reference
    A-->>S: Allocation result
    S->>DB: Persist allocation and ACTIVE state
    S-->>B: Provision response
    B-->>P: 201 Created or 202 Accepted
```

The diagram illustrates the general path. If the provider requires multiple steps or a long duration, the broker returns `202 Accepted` after durably saving the operation and lets a worker complete the work. Do not return `201 Created` before the service meets the readiness conditions committed by the broker.

## 5. Provisioning Databases

Database provisioning creates a database service instance with its own endpoint, configuration, and access policy. The broker can use a shared database cluster or create a dedicated managed database instance depending on the plan.

### 5.1. Shared Database

In the shared model, multiple service instances share a cluster or database server, yet each instance needs its own partition and permissions. For example, with PostgreSQL, the broker can:

- Create a dedicated database per instance, or a dedicated schema if the product model allows.
- Create a separate role/user per binding, never sharing a superuser.
- Grant least-privilege permissions on the corresponding database/schema.
- Set connection, storage, or workload limits per plan.
- Apply backup, encryption, and auditing according to shared cluster policies.

```sql
CREATE DATABASE orders_inst_1001;
CREATE ROLE bind_inst_1001 LOGIN PASSWORD '<generated-secret>';
GRANT CONNECT ON DATABASE orders_inst_1001 TO bind_inst_1001;
```

This is a simplified example. In production, the broker needs to connect using protected provider credentials, generate secrets securely, configure properly scoped schema/object privileges, and handle issuing credentials via bindings. Never put real passwords in source code or logs.

Shared clusters save cost and increase utilization density, but require quotas and isolation. Having a separate database does not automatically guarantee isolation if a user has privileges on other databases or if the broker shares an administrative credential across applications.

### 5.2. Dedicated Database

With a dedicated plan, the broker can call a cloud provider API to create a dedicated managed database instance or server. Typical steps include:

1. Check regional quotas, instance types, and provider account limits.
2. Create the database resource with a tag linking back to `instance_id`.
3. Configure networking, subnets, firewalls, TLS, and encryption.
4. Configure backups, retention, monitoring, and HA if required by the plan.
5. Wait for the provider to transition to `AVAILABLE` or the corresponding ready state.
6. Store the resource ID, endpoint, and non-sensitive connection info.

Dedicated databases offer stronger isolation and tunability, though provisioning usually takes longer and costs more. The broker must handle operations asynchronously if creation time exceeds HTTP request timeouts.

### 5.3. Information Returned via Binding

Provisioning creates the service instance and underlying resource. Application access details are typically issued during the service binding step. A binding can return hostname, port, database name, username, password, CA certificate, or connection URI.

Avoid returning passwords or API keys in provisioning responses unless required by the service contract. Credentials should be created per binding so each consumer can be revoked independently.

## 6. Provisioning Caches

Cache provisioning can create Redis, Valkey, or an equivalent caching service. The broker must distinguish compute/cache server resources from the logical namespace used by each service instance.

### 6.1. Shared Cache

With a shared Redis cluster, each instance can be granted:

- Its own ACL user and password/token.
- A clearly defined key namespace or prefix.
- Command, connection, memory, or throughput limits if supported by the provider.
- A TLS endpoint and network policy.
- Metadata to trace the allocation back to the instance.

A Redis logical database index or key prefix does not automatically create a strong security boundary. When sharing a cluster across multiple tenants, the broker needs ACLs and restricted access privileges at the level supported by the provider. Never let a client of one instance read or write keys of another instance simply because they connect to the same Redis endpoint.

### 6.2. Dedicated Cache

Higher-tier plans can provision a dedicated managed Redis instance or cluster. The broker creates the resource, configures subnets/security groups, TLS, backups if supported, memory size, replicas, and failover. Once the provider is ready, the broker stores the endpoint and resource ID; consumer credentials are still issued at binding time.

### 6.3. Quotas and Eviction Policies

Cache is a finite resource and usually has an eviction policy. The broker needs to publish or document plan limits such as memory, connections, throughput, and eviction policies. Do not let one tenant consume all memory in a shared cluster.

If a plan allows customizing the eviction policy, the broker must validate values against an allowlist and ensure the provider can apply them. Do not accept arbitrary free-form configuration values from requests.

## 7. Provisioning Messaging Services

Messaging provisioning depends on the broker technology. RabbitMQ typically organizes resources around virtual hosts, exchanges, queues, users, and permissions. Kafka typically organizes around topics, partitions, ACLs, quotas, and consumer groups.

### 7.1. RabbitMQ

With a shared RabbitMQ cluster, an instance can receive a dedicated virtual host, dedicated user, permissions scoped to that virtual host, and policy-based quotas. The broker can pre-create default exchanges/queues or let applications create them within granted permissions.

Conceptual operation example:

```text
Create virtual host: /tenant-inst-1001
Create user: app_inst_1001
Set permissions:
  configure = ^app.*
  write     = ^app.*
  read      = ^app.*
```

The permission regexes above only illustrate how resource names can be constrained; adapt them to actual naming conventions and policies. Do not grant cluster-wide administrative privileges to consumers.

With a dedicated messaging plan, the broker can create a dedicated RabbitMQ deployment or managed cluster, configuring nodes, storage, TLS, monitoring, and backups. This is a heavy operation and generally suits asynchronous provisioning.

### 7.2. Apache Kafka

Kafka provisioning typically creates topics or grants permissions on an existing cluster rather than spinning up a new cluster for every service instance. The broker can:

- Create topics scoped by instance ID or tenant namespace.
- Set partition counts and replication factors per plan.
- Configure retention and cleanup policies.
- Create a dedicated principal or credential for each binding.
- Assign least-privilege ACLs for topics and consumer groups.
- Set producer/consumer quotas if supported by the cluster.

A Kafka binding can return bootstrap servers, topic name, security protocol, username/password, or certificate references. Never grant read/write access to all topics if an application only needs a specific set of topics.

### 7.3. Shared Messaging vs. Dedicated Messaging

| Criterion | Shared cluster | Dedicated cluster |
|---|---|---|
| Provisioning | Creates vhost/topic/user/ACL or namespace. | Creates a dedicated cluster or deployment. |
| Duration | Usually faster. | Usually slower. |
| Isolation | Relies on ACLs, quotas, and namespaces. | Can provide stronger compute/network isolation. |
| Cost | Optimal with many tenants. | Higher due to dedicated resources. |
| Blast radius | Shared cluster issues can affect multiple instances. | Can bound the impact scope. |

Whether shared or dedicated, the broker must still manage separate credentials per binding and revoke them upon unbind.

## 8. Provider Adapter Architecture in Spring

Avoid having OSB services call multiple cloud SDKs directly. Separate the OSB contract from provider details using application services and adapters.

A possible structure:

```text
broker
  catalog
  serviceinstance
    ServiceInstanceService implementation
  application
    ProvisioningService
    PlanResolver
    ResourceProvisioningStrategy
  domain
    ServiceKind
    ResourceMode
    ProvisioningCommand
    ResourceAllocation
  infrastructure
    postgres
      PostgresProvisioningAdapter
    redis
      RedisProvisioningAdapter
    rabbitmq
      RabbitMqProvisioningAdapter
    kafka
      KafkaProvisioningAdapter
  persistence
    ServiceInstanceRepository
    OperationRepository
```

Example internal abstraction:

```java
public interface ResourceProvisioningStrategy {
    ServiceKind serviceKind();

    ResourceMode resourceMode();

    Mono<ResourceAllocation> provision(ProvisioningCommand command);

    Mono<Void> deprovision(ResourceAllocation allocation);
}
```

`ServiceKind`, `ResourceMode`, `ProvisioningCommand`, and `ResourceAllocation` are application-defined models. Concrete adapters can use JDBC or provider SDKs, while the application service does not need to know API specifics of PostgreSQL, Redis, RabbitMQ, or Kafka.

Example strategy selection:

```java
public Mono<ResourceAllocation> provision(ProvisioningCommand command) {
    ResourceProvisioningStrategy strategy = strategies.stream()
            .filter(candidate -> candidate.serviceKind() == command.serviceKind())
            .filter(candidate -> candidate.resourceMode() == command.resourceMode())
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException(
                    "No provisioning strategy for requested plan"));

    return strategy.provision(command);
}
```

This is illustrative application-layer code, not a Spring Cloud API. Each strategy can be registered as a Spring bean and injected as a list via constructor. When no matching strategy exists, the broker must reject the request cleanly instead of falling back to an unsafe default provider.

## 9. Connecting to ServiceInstanceService

Spring Cloud Open Service Broker provides `ServiceInstanceService` for applications to handle the service instance lifecycle. The framework maps HTTP OSB requests to request models and invokes the corresponding bean.

Illustrative provisioning implementation snippet:

```java
import org.springframework.cloud.servicebroker.model.instance.CreateServiceInstanceRequest;
import org.springframework.cloud.servicebroker.model.instance.CreateServiceInstanceResponse;
import reactor.core.publisher.Mono;

@Override
public Mono<CreateServiceInstanceResponse> createServiceInstance(
        CreateServiceInstanceRequest request) {

    ProvisioningCommand command = ProvisioningCommand.from(request);

    return provisioningService.provision(command)
            .map(result -> CreateServiceInstanceResponse.builder()
                    .dashboardUrl(result.dashboardUrl())
                    .build());
}
```

This is a method body inside a bean implementing `ServiceInstanceService`; `ProvisioningService`, `ProvisioningCommand`, and `result` are application-defined types. The actual bean must implement the other lifecycle methods supported by the broker. A complete implementation must handle idempotency, business errors, and asynchronous responses.

For operations that must run in the background, the broker persists the operation first and then returns a response with `async(true)` and an operation ID according to the library version's API. Do not launch an in-memory-only task during the request and return `202`, because the task would be lost if the process restarts.

## 10. Handling Asynchronous Execution and Operation States

Creating a managed database, cache cluster, or messaging deployment can take several minutes. The OSB API supports asynchronous provisioning via the `accepts_incomplete=true` query parameter.

- If the operation completes synchronously, the broker returns `201 Created`.
- If the operation is accepted and runs in the background, the broker returns `202 Accepted` with an optional `operation`.
- If the operation must be asynchronous and the client does not accept it, the broker returns `422 Unprocessable Entity` with the `AsyncRequired` error.

Example asynchronous response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-inst-1001"
}
```

Platform polling:

```http
GET /v2/service_instances/inst-1001/last_operation?service_id=postgresql&plan_id=isolated&operation=provision-inst-1001 HTTP/1.1
```

The last operation response uses `state` with values `in progress`, `succeeded`, or `failed`. The broker can track more granular internal states such as `WAITING_FOR_PROVIDER`, `CREATING_DATABASE`, `CONFIGURING_ACL`, or `VERIFYING_ENDPOINT`, but must map them back to OSB API values.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROVISIONING
    PROVISIONING --> CONFIGURING
    CONFIGURING --> VERIFYING
    VERIFYING --> ACTIVE: Ready
    PROVISIONING --> FAILED: Provider error
    CONFIGURING --> CLEANUP_REQUIRED: Partial failure
    CLEANUP_REQUIRED --> FAILED: Compensation complete
```

Operations must be stored durably so polling still works if a worker restarts or requests are handled by another replica. A database operation store, message queue, and transactional outbox can be used to ensure work is not lost between persisting state and publishing events.

## 11. Idempotency and Preventing Duplicate Provisioning

The platform may retry a `PUT` when a response is lost or times out. The provider might also have created the resource without the broker receiving the response. Without idempotency, a single instance could get two databases or two cache resources.

Principles:

- Use `instance_id` as the primary business identifier for provisioning.
- Place a unique constraint on instance ID within the platform scope.
- If a repeated request has the same service, plan, and meaningful parameters, return the current result or operation.
- If the same instance ID has conflicting service/plan or parameters, return `409 Conflict` according to the contract.
- Persist the operation and provider idempotency key before calling the provider.
- If the provider does not support idempotency keys, attach a tag with the instance ID and look up the resource before recreating.
- Never generate a new random resource name on every retry.
- For shared resources, capacity reservation must be atomic to avoid over-allocating quota under concurrent requests.

Example resource names derived stably from the instance ID and a safe suffix:

```text
database: broker_inst_1001
redis-acl-user: bind_inst_1001_a
rabbit-vhost: /broker-inst-1001
kafka-topic-prefix: broker.inst.1001
```

Actual names must comply with the provider's character limits, length bounds, and naming rules. Never pass unvalidated strings from clients directly into resource names or administrative commands.

## 12. Transactions, Sagas, and Compensation

Provisioning a service often involves multiple systems that do not participate in a single database transaction. For example, database creation succeeds while backup configuration fails; RabbitMQ vhost creation succeeds while user creation fails. The broker cannot use a single SQL transaction to roll back all providers.

Model provisioning as a stateful saga:

```mermaid
flowchart TD
    Start[Start provisioning]
    Reserve[Reserve quota]
    Create[Create provider resource]
    Configure[Configure network, policy and ACL]
    Verify[Verify readiness]
    Active[Mark instance ACTIVE]
    Compensate[Compensating cleanup]
    Failed[Mark FAILED / cleanup required]
    Start --> Reserve --> Create --> Configure --> Verify --> Active
    Reserve -->|Failure| Failed
    Create -->|Failure| Compensate
    Configure -->|Failure| Compensate
    Verify -->|Failure| Compensate
    Compensate --> Failed
```

Compensation examples:

| Completed Step | Compensating Action on Provisioning Failure |
|---|---|
| Reserve quota | Release reservation. |
| Create database | Drop database if ownership is verified and no data needs to be kept. |
| Create database user | Revoke credentials and drop user. |
| Create Redis ACL user | Disable/delete ACL user. |
| Create RabbitMQ vhost | Delete vhost if no other resources use it. |
| Create Kafka topic | Delete topic only when policy and ownership allow; otherwise move to cleanup workflow. |

Compensation must also be idempotent. If immediate cleanup fails, record `CLEANUP_REQUIRED`, save the resource ID, and enqueue it for retry/reconciliation. Do not delete the operation record just because provisioning failed.

## 13. Credential Management and Service Bindings

Provisioning creates the service instance resource; binding grants usage access to a specific consumer. These two lifecycles should remain separate.

For example, a database instance can be bound by multiple applications. Each binding receives its own username/password with the required permissions. When one application unbinds, the broker revokes that application's credentials while keeping the database and other applications' credentials intact.

For caches, bindings can issue ACL users and key permissions. For RabbitMQ, bindings can issue username/password along with the virtual host and permissions. For Kafka, bindings can issue principals, certificates, or SASL credentials and ACLs for topics/consumer groups.

Credentials must be:

- Generated with a cryptographically secure random generator.
- Stored in a secret manager or encrypted vault.
- Returned via the binding response per contract.
- Excluded from logs, metric labels, and operation descriptions.
- Revoked upon unbind and rotated according to policy.
- Scoped with permissions per instance, binding, and plan.

Never return provider admin credentials to applications. The broker uses admin credentials inside adapters; consumers only receive dedicated credentials with minimal access scope.

## 14. Deprovisioning and Cleanup by Provider Type

When the platform deletes a service instance, the broker must reclaim the exact resources created:

- Database: delete database/schema, roles, backups, or snapshots per retention policy and release quota.
- Cache: delete ACL user, namespace, or allocation; only delete a dedicated cache resource when it belongs to the instance.
- RabbitMQ: revoke user, delete permissions and vhost/queues belonging to the instance.
- Kafka: revoke principals/ACLs and handle topics according to data and retention policies.

Never delete a shared cluster when only one instance is deprovisioned. For Kafka, deleting a topic can permanently lose data; retention and deletion policies must be clearly defined. For databases, distinguish deleting the instance from retaining snapshots per backup requirements.

Deprovision can be asynchronous. The broker persists the operation, returns `202 Accepted` if the client accepts it, and reports progress via last operation. If the provider resource was already deleted out-of-band, the adapter must verify ownership and treat the deletion step as complete once the provider confirms the resource no longer exists; continue cleaning up credentials, ACLs, and auxiliary resources.

## 15. Security and Tenant Isolation

Because the broker holds administrative privileges over infrastructure resources, it is a high-privilege component. A bug in mapping or authorization can expose data across tenants.

Key measures:

- Authenticate the platform via configured broker authentication and enforce HTTPS.
- Verify `instance_id`, service ID, plan ID, and platform context on the server.
- Only allow plans to select pre-configured providers/resource modes.
- Use least-privilege provider credentials separated by environment or account where appropriate.
- Enforce ACLs, RBAC, network policies, and quotas per instance/binding.
- Encrypt data in transit and at rest; manage secrets via a secret manager.
- Never log passwords, tokens, private keys, or full request parameters when sensitive data may be present.
- Attach ownership tags for resource reconciliation, without placing secrets or personal data in tags.
- Write audit logs for create, update, bind, unbind, and delete.

Do not rely solely on `organization_name`, `space_name`, or client-supplied tenant names for authorization. Prefer stable IDs from authenticated contexts and verify against the platform's trust boundary.

## 16. Observability and Operations

The broker needs metrics and logs so operators can tell which step is slowing down provisioning and which provider is experiencing issues.

Useful metrics:

- Instance count by service, plan, provider, and status.
- Provisioning success/failure rates.
- Provisioning latency p50/p95/p99 by plan and provider.
- Count of `IN_PROGRESS` operations exceeding thresholds.
- Retry and compensation counts.
- Remaining capacity/quota in shared pools.
- Count of provider resources without a broker record or allocation.
- Pending cleanups and detected resource drift count.

Logs should include `instance_id`, `operation_id`, service ID, plan ID, and controlled provider resource IDs. Use trace IDs or request identities to correlate steps across API, worker, and provider adapter. Do not use instance IDs or tenant IDs as unbounded-cardinality metric labels if the monitoring system cannot handle them.

Periodic reconciliation can compare broker records against provider resources to detect orphaned resources, allocations missing mappings, unrevoked credentials, or stuck quotas. This job needs concurrency limits, respect for API rate limits, and locking to prevent two workers from processing the same allocation simultaneously.

## 17. Testing Provisioning Through the Broker

Testing should cover every provider type and the entire lifecycle:

| Test Group | Coverage |
|---|---|
| Catalog/plan mapping | Service ID and plan ID select the right provider strategy. |
| Parameter validation | Database name, memory, retention, topic, and quota stay within bounds. |
| Database | Database/schema/user are created; permissions are properly scoped; endpoint is ready. |
| Cache | ACL user, key namespace, memory, and connection quota match plan. |
| Messaging | Vhost/topic, ACL, partitions, queues, and retention are configured correctly. |
| Shared isolation | Instance A cannot read/write Instance B's resources. |
| Dedicated lifecycle | Provider resources are created and reclaimed by exact ID. |
| Idempotency | Retries with the same instance ID do not create duplicate resources. |
| Async | `202` includes operation; last operation transitions states properly and finishes on time. |
| Partial failure | Compensation cleans up completed steps or records pending cleanup. |
| Binding | Separate credentials are issued and revoked independently. |
| Deprovision | Does not delete shared clusters or data outside instance scope. |
| Security | Secrets do not appear in out-of-scope responses or logs. |
| Reconciliation | Detects orphaned resources and stuck operations. |

Include unit tests for plan resolvers and strategy selectors, adapter tests against simulated providers, integration tests for the OSB service interface, and contract tests for HTTP endpoints. Tests against real providers should use sandbox environments, limited quotas, and non-sensitive data.

## 18. Pre-Production Broker Checklist

1. Catalog accurately describes services, plans, `bindable`, and implemented capabilities.
2. Service/plan IDs are stable and map to controlled internal configuration.
3. All parameters are validated server-side; callers cannot arbitrarily choose admin privileges or providers.
4. Dedicated provider adapters exist for databases, caches, and messaging.
5. Shared resources enforce ACLs, quotas, atomic reservations, and clear ownership.
6. Dedicated resources have tags, resource IDs, networking, encryption, and backup policies.
7. Provisioning persists instance/operation before calling the provider.
8. Asynchronous handling adheres to `accepts_incomplete`, `202`, `operation`, and last operation.
9. Idempotency and compensation handle retries, timeouts, and partial failures.
10. Credentials are only issued via bindings and stored in a secret manager.
11. Unbind and deprovision only reclaim resources matching ownership.
12. Metrics, audits, alerts, and reconciliation exist for resource drift.
13. Both shared/dedicated, database/cache/messaging, and provider failure scenarios are tested.

## 19. Principles to Remember

- The OSB API standardizes platform-broker communication; the broker is responsible for turning services/plans into real infrastructure resources.
- Databases, caches, and messaging have different allocation models and should not share a single generic provisioning command lacking dedicated policies.
- Service plans are the input for the broker to select shared/dedicated mode, provider, and quota from trusted configuration.
- Spring Cloud `ServiceInstanceService` handles the instance lifecycle; application services and provider adapters execute infrastructure logic.
- Resources must be authorization-checked, tenant-isolated, and mapped to `instance_id`.
- Long-running tasks require durable operations, `202 Accepted`, last operation, and recoverable workers.
- Idempotency, sagas, compensation, and reconciliation help the broker handle timeouts, retries, and partial failures.
- Consumer credentials belong to the binding lifecycle; provider admin credentials must never be returned to applications.
- Deprovisioning must delete the exact allocation, preserve shared infrastructure, and obey data policies.

By cleanly separating the OSB contract, plan configuration, provisioning strategies, and provider adapters, a Spring Cloud Service Broker can provision databases, caches, and messaging through a single interface while retaining full control over resources, security, and lifecycle.
