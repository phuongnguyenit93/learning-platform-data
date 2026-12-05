# Storing Parameters, Provider Identifiers, and Reusable Response Data

A service broker cannot simply receive a request, call the provider's API, and forget the result. The broker needs to store sufficient data to manage service instances and bindings across multiple calls, recover after a process stops, handle resent requests, and respond consistently when the platform queries status. Critical data includes normalized parameters, provider resource identifiers, operation identifiers, lifecycle state, and certain response data needed for reuse.

In `SPRING_CLOUD_SERVICE_BROKER`, you must distinguish incoming data sent by the platform, effective configuration applied by the broker, internal broker identifiers, external resource identifiers, and response data returned per the Open Service Broker API (OSB API). Mixing all these data types into an unstructured JSON object makes retries difficult, compromises accurate resource revocation, and risks exposing credentials.

## 1. Why must a broker store data across requests?

The OSB API is the exchange protocol between the platform and the broker; it does not retain the entire business state on the broker's behalf. After a provision request finishes, the platform may send `last_operation`, update, bind, or deprovision at another time. The new request may arrive at a different replica or after the broker pod has restarted.

For example, the broker receives a request to create a PostgreSQL instance. The provider returns resource ID `db-7c91` and endpoint `pg-01.provider.internal`. If the broker merely returns a response to the platform without saving the provider ID, a subsequent deprovision will not know which database to delete. If the broker does not save the applied configuration, a subsequent update may not know the previous storage size, deployment region, or current backup setting. Without storing the operation ID and state, the broker cannot answer accurately when the platform polls.

Key reasons to store state:

- **Lifecycle management:** link OSB `instance_id` and `binding_id` to actual resources at the provider.
- **Safe retries:** recognize duplicate requests and avoid creating multiple resources or credentials.
- **Recovery:** resume operations after a process, pod, or node stops.
- **Consistent responses:** reuse appropriate response data for duplicate requests and subsequent queries.
- **Reconciliation:** detect resources still present at the provider when the broker lacks a record, or records claiming existence when the resource has been deleted.
- **Auditing and support:** explain who requested the action, which configuration was applied, and what the provider returned.

## 2. Distinguishing data groups

You should not label all stored data simply as "request" or "response". Each group has a different lifecycle and protection requirement.

| Data group | Example | Purpose |
|---|---|---|
| OSB identifiers | `service_instance_id`, `binding_id`, `service_id`, `plan_id` | Link operations to platform-managed resources |
| Platform context | platform, organization, space, namespace | Determine scope and tenant from a trusted source |
| Input parameters | storage, region, backup, role | Record request trace and validate input |
| Effective configuration | applied storage, actual region, backup state | Desired/confirmed state for updates and operations |
| Provider identifiers | resource ID, principal ID, operation ID | Target the right resource or task in external systems |
| Operation state | operation ID, state, attempts, error | Track asynchronous provision/update/deprovision |
| Response data | dashboard URL, endpoint, binding credentials | Return consistent responses or support contract retries |
| Secret references | vault key, secret version, credential reference | Retrieve secrets without storing plaintext in business tables |

A value may appear across multiple groups, which does not mean those groups are interchangeable. For instance, `plan_id` is an OSB plan identifier; `provider_sku` might be a configuration code at the vendor. These two codes need an explicit mapping instead of sharing a single `plan` column.

## 3. OSB identifiers and provider identifiers

The platform chooses `service_instance_id` and `binding_id` to identify objects in the broker. The provider has its own identification system, such as database UUID, cloud resource ARN, Kubernetes object UID, database username, or provider operation ID.

The broker should maintain a mapping between the two identifier domains:

```mermaid
flowchart LR
    P[OSB Platform] -->|service_instance_id = inst-42| B[Service Broker]
    B --> M[(Durable Mapping)]
    M -->|provider_resource_id = db-7c91| X[Provider API]
    B -->|binding_id = bind-9a| BM[(Binding Mapping)]
    BM -->|provider_principal_id = user-81| X
```

Do not use the provider resource ID as the OSB instance ID. Provider IDs may contain internal details, change during migrations, or lack uniqueness across accounts/regions. The OSB ID should remain stable within the broker scope and independent of a specific provider implementation's lifecycle.

An instance mapping typically needs to store:

- OSB `instance_id`.
- `service_id` and `plan_id` used by the instance.
- Authenticated tenant or owner.
- Provider/account/region where the resource was created.
- Provider resource type and provider resource ID.
- Broker state and most recently observed provider state.
- Creation, update, and deletion timestamps.

If a service instance consists of multiple provider resources—such as a database, subnet, firewall rule, and backup policy—do not force them all into a single `provider_resource_id`. Use a child table or mapping collection to store each resource along with its role, dependencies, and state.

## 4. Storing input parameters and normalized configuration

Parameters in a request are data forwarded by the platform from a user or workflow. The broker must validate the schema, enforce policies, and normalize them before use. Distinguish between:

- **Raw request parameters:** received data, stored only when genuinely needed for auditing or compatibility; secrets and unnecessary data must be filtered out.
- **Normalized configuration:** data after applying defaults, normalizing units, checking bounds, and resolving omitted values.
- **Effective configuration:** configuration the provider has confirmed is active, which may differ from desired configuration during an asynchronous update.

For example, a request has `storage_gb=200` and omits `backup_enabled`. The broker can apply the plan default of `false`, then store the normalized configuration:

```json
{
  "configuration_version": 2,
  "storage_gb": 200,
  "backup_enabled": false,
  "region": "ap-southeast-1"
}
```

Do not store only the raw request JSON and re-apply current defaults on every read. When defaults change in a newer broker version, old requests could be interpreted differently. Storing the normalized configuration with a contract version preserves the original intent.

For updates, store `desired_configuration` and `effective_configuration` separately if the operation can take time. For example, desired storage is already 200 GB while the provider is still resizing from 100 GB. Update effective configuration only when the provider confirms the target configuration has been reached.

## 5. Storing resource and operation identifiers at the provider

Providers often return several different identifiers:

| Provider value | How it is used |
|---|---|
| Resource ID | Read, update, or delete the resource |
| Principal/user ID | Revoke credentials or binding access |
| Operation/job ID | Poll progress of an async task handled by the provider |
| Account/project/subscription ID | Identify the provider account scope |
| Region/zone/cluster ID | Route requests to the right region or cluster |
| Resource version/ETag | Detect concurrent changes and perform conditional updates |

Do not conflate the provider operation ID with the broker's operation ID. The broker operation ID is used by the platform to query `last_operation`; the provider operation ID is only meaningful when the broker calls the provider API. One broker operation may link to multiple provider operations if multiple resources must be created.

Store the provider ID immediately after the provider creates the resource and the response is confirmed. If the broker crashes between resource creation at the provider and persisting the ID, the broker needs a mechanism to find the resource again. You can pass a broker-generated idempotency key or tag into the provider's metadata, such as `broker-instance-id=inst-42`, and search by tag during recovery. This approach depends on provider capabilities and requires uniqueness controls.

## 6. Which response results need to be reused?

Some responses contain stable data that must be stored to return the exact same result when a request is resent or when the platform needs previously issued information.

### Provision response

A provision response may include `dashboard_url` and operation info for async processing. `dashboard_url` is data the platform may save to display to users. If the broker returns the same provision outcome for a duplicate request, it must use the recorded data rather than generating a different URL or creating a new resource.

### Binding response

A binding response typically contains `credentials` and may include specialized fields such as `syslog_drain_url`, `route_service_url`, `volume_mounts`, or `endpoints` depending on service type. Credentials are sensitive data; if they must be reused to satisfy retries per the contract, store them in a secret store or strongly encrypted storage, restrict readers, and manage secret versions.

### Operation result

For async operations, the broker needs to store the final state, filtered description, and data necessary to answer `last_operation`. There is no need to store raw HTTP response bytes or request headers; store a business model sufficient to reconstruct the response per the API version.

### Response snapshot and response source of truth

A response snapshot is the data returned for a specific action. It can be useful for retries, auditing, or recovery. However, not every field needs long-term caching. Distinguish immutable fields, mutable fields, and sensitive fields.

| Response field type | Example | Storage strategy |
|---|---|---|
| Stable identifiers | broker instance ID, provider resource reference | Store in mapping table |
| Display information | dashboard URL | Store if needed for replay or later lookup |
| Current endpoint | host, port | Store confirmed state and update when endpoint changes |
| Credentials | username/password/token | Secret store or controlled ciphertext; never log |
| Operation result | state, description, provider job reference | Store in operation record |
| Ephemeral HTTP headers | trace header, date, connection | Do not store as business response |

Do not reuse an old response if the resource state has changed in a way that invalidates that data. For example, if the database endpoint moved regions, the response must be updated via the change operation workflow; old response snapshots are kept only for auditing or history.

## 7. Designing basic data tables

An illustrative relational model can be divided into the following tables:

```mermaid
erDiagram
    SERVICE_INSTANCE ||--o{ PROVIDER_RESOURCE : maps
    SERVICE_INSTANCE ||--o{ SERVICE_BINDING : owns
    SERVICE_INSTANCE ||--o{ BROKER_OPERATION : tracks
    SERVICE_BINDING ||--o{ RESPONSE_SECRET : references
    SERVICE_INSTANCE ||--o{ CONFIGURATION_SNAPSHOT : stores

    SERVICE_INSTANCE {
        string instance_id PK
        string service_id
        string plan_id
        string tenant_id
        string status
        int version
    }
    PROVIDER_RESOURCE {
        string resource_id PK
        string instance_id FK
        string provider
        string provider_resource_id
        string resource_type
        string status
    }
    SERVICE_BINDING {
        string binding_id PK
        string instance_id FK
        string provider_principal_id
        string secret_ref
        string status
    }
    BROKER_OPERATION {
        string operation_id PK
        string instance_id FK
        string operation_type
        string provider_operation_id
        string status
        string request_fingerprint
    }
    CONFIGURATION_SNAPSHOT {
        string snapshot_id PK
        string instance_id FK
        int schema_version
        string configuration_json
    }
    RESPONSE_SECRET {
        string secret_ref PK
        string binding_id FK
        string secret_version
    }
```

This is a reference model, not a mandatory schema. You can use JSON/JSONB for flexible configuration and relational tables for identifiers, states, unique constraints, and foreign keys. Frequently queried fields or fields used for integrity—such as `instance_id`, `binding_id`, `tenant_id`, and `status`—should have explicit columns rather than living solely inside JSON.

### Important data constraints

- `instance_id` must be unique within the broker scope.
- `binding_id` must be unique per protocol scope and linked to the right `instance_id`.
- Provider resource mappings must have uniqueness matching provider/account/region/resource ID.
- An instance must not have multiple conflicting active operations if policy forbids it.
- A binding's provider principal needs a unique mapping to unbind the exact right permission.
- Configurations and response snapshots need a version or timestamp to determine how to interpret them.

Database constraints are a critical safeguard when multiple replicas process requests concurrently. Checking in Java before inserting is not enough to prevent race conditions.

## 8. Example Java model for instance data

Normalized data can be represented with records in the domain layer:

```java
public record ProviderResourceReference(
        String providerName,
        String accountId,
        String region,
        String resourceType,
        String resourceId,
        String providerVersion) {
}

public record StoredServiceInstance(
        String instanceId,
        String serviceId,
        String planId,
        String tenantId,
        int configurationVersion,
        DatabaseConfiguration effectiveConfiguration,
        ProviderResourceReference providerResource,
        String status,
        long version) {
}
```

The record above illustrates only the single-provider-resource case. If an instance consists of multiple resources, replace `providerResource` with a collection or a dedicated repository. In the persistence layer, you can use JPA entities or Spring Data JDBC/R2DBC depending on architecture; the domain model does not need to depend directly on persistence annotations.

Do not persist Spring Cloud Open Service Broker's request object directly as a domain entity. Convert it into internal commands and data types so changes in library versions or protocol models do not force changes across the entire storage schema.

## 9. Storing responses and secrets safely

Responses can contain sensitive information, especially binding credentials. Decide how to store them based on actual reuse requirements:

1. **Prefer a secret manager:** store username/secret in a vault or secret service; the broker database holds only `secret_ref` and version.
2. **If storing in the database:** encrypt at the application layer using envelope encryption, with keys managed outside the database and decryption restricted by service account.
3. **Separate sensitive data:** endpoints and non-sensitive metadata can reside in the instance table; passwords/tokens are stored separately.
4. **Limit duration and read access:** only the component responsible for reconstructing responses may read secrets; audit every access.
5. **Never log or trace secrets:** mask `password`, `token`, `private_key`, `client_secret`, and similar fields.
6. **Manage rotation:** when credentials are rotated, update the secret version and response snapshot through a consistent process.

Hashing cannot replace encryption when the broker must return the exact generated credential. Hashing is suitable for comparing or verifying certain values, but cannot recover the password to construct a retry response. If you do not want to store retrievable secrets, the provider design must support safe credential regeneration or contract retries must be handled in another predefined way.

## 10. Idempotency and response reuse

When the platform resends a provision or bind request, the broker needs to determine whether it is the same request or a new one. You can compute a request fingerprint from OSB identifiers, operation type, and normalized configuration.

Example:

```text
fingerprint = SHA-256(
    operation_type
    + service_instance_id
    + service_id
    + plan_id
    + canonical_parameters
)
```

This is an illustrative approach; inputs must be canonicalized before hashing so they are unaffected by JSON key ordering or equivalent representations. Do not log plaintext secrets when generating fingerprints; you can use HMAC with a separately managed key if fingerprints could be used to guess low-entropy inputs.

Duplicate request handling workflow:

1. Authenticate and parse the request.
2. Normalize parameters according to the right schema/configuration version.
3. Compute the fingerprint.
4. Look up existing operations or bindings within the idempotency scope.
5. If the fingerprint matches and the action already has an outcome, reuse the stored result/response per the OSB API contract.
6. If the ID matches but the fingerprint differs, detect a conflict instead of overwriting or creating additional resources.
7. If the operation is in progress, return the corresponding status/operation instead of launching a second worker.

Reusing a response does not mean blindly resending stale JSON. The broker must verify that the response still matches the current state, tenant, and binding ID of the request. Never return credentials from another binding due to a misused fingerprint or provider principal.

## 11. Transactions, outbox, and the gap between database and provider

A broker often has to update its database and call the provider over the network. These two actions do not participate in the same ACID transaction. Cases can arise where the provider created the resource but the broker has not saved the provider ID, or the broker saved the operation but the worker message was never sent.

A common structure:

- Inside a database transaction, save the instance in the `PROVISIONING` state, target configuration, operation ID, and outbox event.
- Commit the transaction.
- The publisher reads the outbox and sends the job to a queue.
- The worker calls the provider with an idempotency key or broker resource tag.
- When the provider returns a resource ID, the worker saves the mapping and provider operation ID.
- When the provider confirms readiness, the worker updates the instance to `AVAILABLE`, stores the needed response snapshot, and marks the operation succeeded.

Transactional outbox ensures the operation and job publishing intent are saved in the same transaction. The publisher may send duplicates on crash, so the worker must remain idempotent. If the provider creates the resource successfully but the worker crashes before recording the mapping, the worker can query by idempotency key/tag to locate the resource instead of creating a new one.

## 12. Storing desired state and observed state

For long-running tasks, a single `status` column is sometimes insufficient. The broker may need to distinguish:

- **Desired state:** the configuration or state requested by the caller.
- **Observed state:** the state the provider is currently reporting.
- **Broker operation state:** progress of the orchestration workflow.

Example update increasing storage from 100 GB to 200 GB:

| Point in time | Desired storage | Observed storage | Operation |
|---|---:|---:|---|
| Before update | 100 GB | 100 GB | None |
| Accepted | 200 GB | 100 GB | `IN_PROGRESS` |
| Provider resizing | 200 GB | 150 GB or `RESIZING` | `IN_PROGRESS` |
| Completed | 200 GB | 200 GB | `SUCCEEDED` |

Do not return `succeeded` just because the desired state has been saved. The broker must reconcile provider state or receive final confirmation. If the provider does not expose exact observed values, store the state and completion evidence verifiable by the adapter.

## 13. Versioning and data migration

Parameters, configurations, and response models can change over time. The broker should store a version to know which contract the data was created under.

Example:

```json
{
  "schema_version": 3,
  "plan_id": "postgres-standard",
  "configuration": {
    "storage_gb": 200,
    "backup_enabled": true,
    "region": "ap-southeast-1"
  }
}
```

When upgrading the broker version, do not assume all stored instances already have the new schema. You can use batch migration or lazy migration on read. Migrations need to:

- Preserve original data or audit logs during significant transformations.
- Maintain clear mappings between old and new fields.
- Never silently alter units or defaults.
- Be safely retryable if the migration process stops halfway.
- Never delete provider IDs or secret references still needed for deprovision/unbind.
- Verify migrated data before marking the new version complete.

For response snapshots, store `response_schema_version` or response type so new code can deserialize and convert properly. You do not need to version every simple column, but long-lived flexible JSON documents need a version or migration contract.

## 14. Retention, data deletion, and tombstones

When an instance or binding is deprovisioned/unbound, the broker may still need to retain some data for a period to handle duplicate requests, auditing, and reconciliation. Do not delete every record as soon as the provider returns success.

Data can be categorized as:

- **Active data:** active instances, bindings, and provider mappings.
- **Operation history:** history of provision/update/deprovision and outcomes.
- **Tombstone:** deleted identifier along with timestamp and outcome, used to recognize retries or prevent unintended recreation.
- **Secret material:** revoked credentials; delete or disable per policy, keeping audit references if needed.
- **Audit data:** actor, timestamp, action, and outcome, per retention policy.

Retention must match security, contractual, and legal requirements of the system. Tombstones should not contain secrets. After the retention period, purge sensitive payloads first, then remove mappings and history through a controlled process.

## 15. Example data persistence flow during provision

Suppose the platform requests creating instance `inst-42` under plan `postgres-standard`.

1. The broker authenticates the request, checks tenant and plan.
2. The broker normalizes parameters into configuration version 2.
3. The broker creates operation ID `op-901`, computes the request fingerprint, and writes instance `PROVISIONING`.
4. In the same transaction, the broker writes an outbox event to dispatch the job.
5. The worker picks up the job and calls the provider with an idempotency key linked to `op-901`.
6. The provider returns resource ID `db-7c91` and provider operation ID `task-882`.
7. The broker saves mapping `inst-42` → `db-7c91`, saves `task-882`, and tracks provider status.
8. Once the database is ready, the broker saves the confirmed endpoint, required response snapshot, and transitions the instance to `AVAILABLE`.
9. The broker marks the operation `SUCCEEDED`; `last_operation` reads the result from the operation store.

An illustrative instance record:

```json
{
  "instance_id": "inst-42",
  "service_id": "postgres-service",
  "plan_id": "postgres-standard",
  "tenant_id": "tenant-7",
  "status": "AVAILABLE",
  "configuration_version": 2,
  "configuration": {
    "storage_gb": 200,
    "backup_enabled": true,
    "region": "ap-southeast-1"
  },
  "provider": {
    "name": "example-cloud",
    "account_id": "account-3",
    "resource_type": "managed-database",
    "resource_id": "db-7c91"
  },
  "response": {
    "dashboard_url": "https://console.example.net/databases/db-7c91"
  }
}
```

This JSON merely illustrates normalized data; real systems should separate relational fields and secrets from the document when queries, constraints, or dedicated protection are needed. Never store passwords in this response JSON.

## 16. Spring use case example for saving mappings and results

An application service can coordinate recording the operation and saving provider results via repositories:

```java
@Service
public class ProvisionInstanceUseCase {

    private final InstanceRepository instances;
    private final OperationRepository operations;
    private final OutboxRepository outbox;

    public ProvisionInstanceUseCase(
            InstanceRepository instances,
            OperationRepository operations,
            OutboxRepository outbox) {
        this.instances = instances;
        this.operations = operations;
        this.outbox = outbox;
    }

    @Transactional
    public AcceptedProvision accept(ProvisionCommand command) {
        var existing = operations.findByFingerprint(command.fingerprint());
        if (existing.isPresent()) {
            return AcceptedProvision.from(existing.get());
        }

        var instance = instances.save(
                ServiceInstance.provisioning(command));
        var operation = operations.save(
                BrokerOperation.accepted(command.operationId(), instance.getId(),
                        command.fingerprint(), command.configuration()));
        outbox.save(OutboxEvent.forOperation(operation.getId()));

        return AcceptedProvision.from(operation);
    }
}
```

The example describes only the acceptance transaction. The worker and provider adapter will save the provider ID and outcome later in separate transactions. Repositories need unique constraints on the fingerprint/idempotency scope; simply checking `findByFingerprint` cannot prevent two concurrent requests without constraints or locking.

Do not hold a database transaction open across a long-running provider call. Record desired state and the job in a short transaction, execute I/O outside the transaction, then store observed state and response once results arrive.

## 17. Data controls when storing and reusing

Several principles keep broker data accurate and leak-free:

- **Store only what is necessary:** do not store full request headers, bearer tokens, or context not serving the lifecycle.
- **Normalize before storing:** use consistent units, timezones, enums, and defaults.
- **Isolate secrets:** keep secret references and ciphertext separate from public metadata.
- **Enforce tenant scope:** every query for instances, bindings, operations, and responses must filter by authenticated ownership.
- **Constrain identifiers:** use foreign keys/unique constraints for OSB-to-provider mappings.
- **Keep change history:** record actor, operation, configuration version, and timestamp.
- **Never reuse responses out of context:** responses must match the exact instance, binding, tenant, and operation.
- **Reconcile periodically:** compare internal mappings against the provider to detect orphaned resources or lingering credentials after unbind.
- **Delete safely:** revoke secrets and purge data per retention policies, keeping only the minimal tombstone needed.

## 18. Testing data persistence and reuse

Tests should cover both normal data flows and crash/retry scenarios:

| Scenario | Outcome to verify |
|---|---|
| Provision succeeds | OSB instance ID maps to the right provider resource ID |
| Provider returns multiple resources | All child resources saved with accurate roles and relationships |
| Worker crashes after provider creates resource | Resource can be located via idempotency key/tag without creating duplicates |
| Duplicate request with same fingerprint | Reuses matching operation/result without calling provider again outside policy |
| Same ID with different parameters | Conflict detected; configuration is not overwritten |
| Update in progress | Desired and effective configurations remain distinct |
| Binding retry | Returns credentials/response for the right binding per secret storage policy |
| Unbind | Provider principal revoked; secret reference invalidated |
| Broker restart | Another replica reads operations and mappings from durable storage |
| Schema migration | Existing instances can still be updated/deprovisioned |
| Different tenant queries ID | Cannot read provider ID, configuration, or response |
| Retention cleanup | Secrets deleted per policy; tombstones remain long enough for retries |

Beyond unit tests for mappers and use cases, write integration tests with a real database or Testcontainers, a simulated provider, and a simulated queue. Tests must check unique constraints, transaction rollbacks, outbox redelivery, worker restarts, and secret access policies.

## 19. Common design mistakes

**Storing only OSB ID without provider ID:** the broker has no idea which resource to update or delete. Store provider mappings with account, region, and resource type.

**Using provider ID as instance ID:** exposes provider details and tightly couples public identifiers to external implementations. Maintain separate broker IDs.

**Storing only raw parameters:** new defaults or schemas can alter how old requests are interpreted. Store normalized configuration and version.

**Updating effective state before the provider finishes:** the broker reports new configuration while the resource remains in the old state. Separate desired and observed state.

**Storing plaintext passwords in response JSON:** increases secret exposure risk via database backups, queries, or logs. Use a secret manager or application-layer encryption.

**Not storing provider operation ID:** the broker cannot resume polling the external task after a restart. Store the provider job reference alongside the broker operation.

**Regenerating responses on every retry:** may generate new credentials or different URLs mismatched with the created resource. Reuse context-verified snapshots after checking state.

**Assuming database transactions cover the provider:** network calls do not roll back with the database. Use sagas/outbox, idempotency, and reconciliation.

**Deleting data immediately on deprovision:** loses traces needed for retries and auditing. Use time-bounded tombstones/retention.

## 20. Implementation sequence for a service broker

When designing storage for a broker, follow this sequence:

1. List OSB identifiers, context, parameters, effective configuration, provider IDs, operation state, and response fields to store.
2. Classify public data, tenant data, sensitive data, and secrets.
3. Design instance, binding, provider resource, operation, configuration snapshot, and secret reference tables.
4. Add unique constraints, foreign keys, optimistic versions, and indexes serving lifecycle queries.
5. Normalize parameters by schema version and persist desired/effective configurations appropriately.
6. Save provider resource IDs and provider operation IDs as early as possible; prepare idempotency keys/tags to bridge crash gaps.
7. Store required response snapshots by action type, encrypting or referencing secrets when credentials are present.
8. Use transactions/outbox to record operations and dispatch jobs durably.
9. Build retry, reconciliation, migration, and retention/tombstone mechanisms.
10. Test duplicate requests, restarts, provider timeouts, tenant isolation, secret access, and deprovisioning legacy data.

When a broker stores normalized parameters, provider mappings, and reusable responses in a clear model, it can continue managing resources across multiple requests and multiple restarts. This forms the foundation for consistent, recoverable, and safe provision, update, bind, unbind, and deprovision operations in multi-replica environments.
