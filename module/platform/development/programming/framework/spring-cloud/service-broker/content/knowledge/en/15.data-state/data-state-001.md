# Storage Model for Instance, Binding, Operation, and External Resource

A service broker needs to store the relationships between the service instances managed by the platform, the bindings issued to consumers, the operations currently running or already completed, and the actual resources created by the provider. If you only store a single status on the service instance or keep the provider resource ID only in memory, the broker will struggle to recover after a restart, handle duplicate requests, track multiple bindings, and reconcile state when the provider returns results asynchronously.

In the **SPRING_CLOUD_SERVICE_BROKER** module, the data model forms the foundation for Open Service Broker API (OSB API) operations: catalog, provision, update, bind, unbind, deprovision, and polling `last_operation`. Spring Cloud Open Service Broker (SCOSB) provides the request/response model and service abstraction; the broker application still needs to design a persistence store to maintain lifecycle state and map platform IDs to provider resources.

This lesson builds a storage model consisting of four main data groups: **service instance**, **service binding**, **operation**, and **external resource**. In addition, the lesson covers the outbox for asynchronous processing, key relationships, transactions, idempotency, secret protection, tenant isolation, indexes, and recovery strategies.

## 1. Why separate the data groups?

The four concepts have different lifecycles and scopes:

| Object | Represents | Example |
|---|---|---|
| Service instance | The service the platform asks the broker to provision | A PostgreSQL database with ID instance-100 |
| Service binding | Access permission of a consumer to an instance | Dedicated credentials for the orders-api application |
| Operation | A single execution of a lifecycle business action | A running provision, update, or deprovision |
| External resource | The actual resource in the provider system | Database ID, cluster, queue, user, or volume |

A service instance can have multiple bindings. For example, an orders database is bound to an API application, a worker, and a reporting tool. Each binding can have a different user, credentials, and permissions.

A service instance can also go through multiple operations over time: provision, several updates, and finally deprovision. Therefore, an operation should not simply be a single status column on the instance. The broker needs to store history or at least store each operation with its own ID so the platform can poll the right action.

An instance can also map to multiple provider resources. For example, a database offering may create a database, a network policy, a backup schedule, and a secret. Therefore, an instance does not always correspond to a single provider resource ID.

## 2. Overview of table relationships

General relational model:

~~~mermaid
erDiagram
    SERVICE_INSTANCE ||--o{ SERVICE_BINDING : owns
    SERVICE_INSTANCE ||--o{ OPERATION : tracks
    SERVICE_INSTANCE ||--o{ EXTERNAL_RESOURCE : maps
    OPERATION ||--o{ OUTBOX_EVENT : publishes

    SERVICE_INSTANCE {
        string instance_id PK
        string tenant_id
        string service_id
        string plan_id
        string state
        int version
    }
    SERVICE_BINDING {
        string binding_id PK
        string instance_id FK
        string consumer_id
        string state
        string credentials_secret_ref
    }
    OPERATION {
        string operation_id PK
        string instance_id FK
        string operation_type
        string state
        string provider_operation_id
    }
    EXTERNAL_RESOURCE {
        string resource_id PK
        string instance_id FK
        string provider_id
        string external_resource_id
        string state
    }
    OUTBOX_EVENT {
        string event_id PK
        string operation_id FK
        string event_type
        string publish_state
    }
~~~

Key cardinalities:

- A service instance can have zero or many service bindings.
- A service instance can have many operations throughout its lifecycle.
- A service instance can be associated with one or many external resources.
- An operation can emit one or many outbox events.
- A binding typically references a secret or a secret version containing that binding's credentials.

The diagram only shows logical relationships. In real deployments, the secret manager is usually a system external to the database; the binding table only stores the secret path and version, not the secret content.

## 3. The service_instance table

The **service_instance** table stores the authoritative state of a service instance in the broker. This is where the broker looks up data when receiving an update, bind, unbind, or deprovision request.

Suggested fields:

| Field | Meaning |
|---|---|
| instance_id | ID assigned by the platform, primary key within the broker scope |
| tenant_id | Organization, project, or tenant owning the instance |
| service_id | Service offering ID in the catalog |
| plan_id | Current plan of the instance |
| plan_version | Version of the plan definition used during provision or update |
| state | Internal lifecycle state of the instance |
| parameters | Validated configuration, containing no plaintext secrets |
| context | Filtered and normalized platform context |
| provider_id | Provider or adapter used |
| version | Version for optimistic locking |
| created_at, updated_at | Creation and update timestamps |
| deleted_at | Termination timestamp if tombstones need to be kept |

PostgreSQL example:

~~~sql
CREATE TABLE service_instance (
    instance_id VARCHAR(128) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    service_id VARCHAR(128) NOT NULL,
    plan_id VARCHAR(128) NOT NULL,
    plan_version VARCHAR(64),
    state VARCHAR(32) NOT NULL,
    parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    context JSONB NOT NULL DEFAULT '{}'::jsonb,
    provider_id VARCHAR(128) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ,
    CONSTRAINT chk_instance_state CHECK (
        state IN (
            'PROVISIONING',
            'READY',
            'UPDATING',
            'DEPROVISIONING',
            'DEPROVISIONED',
            'FAILED'
        )
    )
);

CREATE INDEX idx_instance_tenant_state
    ON service_instance(tenant_id, state);

CREATE INDEX idx_instance_service_plan
    ON service_instance(service_id, plan_id);
~~~

JSONB is a PostgreSQL-specific data type. For other databases, you can use JSON, CLOB, or child tables depending on query capabilities and migration requirements.

### Why store plan_version?

The catalog can change over time. The small plan today might have a 100 GB quota, but after a catalog release, the plan configuration may change. If an older instance only stores `plan_id`, the broker may not know the exact policy or configuration that was applied when the instance was created.

You can store a minimal snapshot of the plan or an immutable `plan_version`. On update, the broker records the new plan version after the provider confirms the change. The snapshot helps explain history, handle fetch, and deprovision accurately according to the allocated resources.

### How to store parameters?

Store only validated and normalized parameters. Avoid storing the raw HTTP request because the request may contain disallowed fields, extraneous data, or secrets. If a sensitive parameter must be reused during worker processing, store it in a secret manager and only store a reference in JSON.

Do not arbitrarily use JSON as a catch-all container for all data. Fields that frequently need filtering, joining, or unique constraints—such as tenant, service ID, plan ID, and state—should have dedicated columns.

## 4. The service_binding table

The **service_binding** table represents a consumer granted permission to use a service instance. A binding has its own ID sent by the platform and must be tied to the right instance.

Suggested fields:

| Field | Meaning |
|---|---|
| binding_id | Binding ID assigned by the platform |
| instance_id | Service instance that owns the binding |
| tenant_id | Tenant owning the consumer and binding |
| consumer_id | Application or consumer granted access |
| state | Binding state |
| credentials_secret_ref | Secret reference containing credentials |
| credential_version | Current credentials version |
| provider_principal_id | User/role created on the provider if any |
| metadata | Non-sensitive binding metadata |
| created_at, updated_at, revoked_at | Lifecycle timestamps |

Schema example:

~~~sql
CREATE TABLE service_binding (
    binding_id VARCHAR(128) PRIMARY KEY,
    instance_id VARCHAR(128) NOT NULL
        REFERENCES service_instance(instance_id),
    tenant_id VARCHAR(128) NOT NULL,
    consumer_id VARCHAR(256) NOT NULL,
    state VARCHAR(32) NOT NULL,
    credentials_secret_ref VARCHAR(512),
    credential_version BIGINT NOT NULL DEFAULT 1,
    provider_principal_id VARCHAR(256),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at TIMESTAMPTZ,
    CONSTRAINT chk_binding_state CHECK (
        state IN ('CREATING', 'ACTIVE', 'REVOKING', 'REVOKED', 'FAILED')
    )
);

CREATE INDEX idx_binding_instance_state
    ON service_binding(instance_id, state);

CREATE INDEX idx_binding_tenant_consumer
    ON service_binding(tenant_id, consumer_id);
~~~

In a multi-tenant system, every binding query must constrain the tenant based on the authenticated caller. Do not simply look up by binding ID and return the result. Safe queries typically combine **instance_id**, **binding_id**, and tenant scope.

If the database uses a composite key, you can choose primary key `(instance_id, binding_id)` instead of a global binding ID. Either way, the broker must ensure a binding cannot be mistakenly attached to another instance.

### Why does each binding need separate credentials?

If multiple applications share the provider's administrative credentials, the broker cannot revoke a single application's access independently. When a consumer stops using the service, the broker needs to unbind only that binding's user or role without affecting the remaining consumers.

Therefore, a binding usually has its own credentials or principal, with least privilege. The binding record stores the reference to the credentials, while the credential content resides in the secret manager.

## 5. The operation table

The **operation** table records each lifecycle request that the broker needs to track. This is the data source for implementing the **last_operation** endpoint for provision, update, and deprovision.

Suggested fields:

| Field | Meaning |
|---|---|
| operation_id | Unique ID of the operation |
| instance_id | Related instance |
| operation_type | PROVISION, UPDATE, or DEPROVISION |
| state | Internal state of the operation |
| source_plan_id | Plan before update if any |
| target_plan_id | Target plan if any |
| request_fingerprint | Normalized request fingerprint to detect retries |
| idempotency_key | Idempotency key if used by the broker |
| provider_operation_id | Operation code returned by the provider |
| attempt_count | Number of worker execution attempts |
| last_error_code | Normalized error code |
| description | Description containing no secrets |
| started_at, completed_at | Start and completion timestamps |
| version | Version to control concurrent updates |

Schema example:

~~~sql
CREATE TABLE service_instance_operation (
    operation_id VARCHAR(128) PRIMARY KEY,
    instance_id VARCHAR(128) NOT NULL
        REFERENCES service_instance(instance_id),
    operation_type VARCHAR(32) NOT NULL,
    state VARCHAR(40) NOT NULL,
    source_plan_id VARCHAR(128),
    target_plan_id VARCHAR(128),
    request_fingerprint VARCHAR(128),
    idempotency_key VARCHAR(256),
    provider_operation_id VARCHAR(256),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error_code VARCHAR(128),
    description VARCHAR(500),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT chk_operation_type CHECK (
        operation_type IN ('PROVISION', 'UPDATE', 'DEPROVISION')
    ),
    CONSTRAINT chk_operation_state CHECK (
        state IN (
            'QUEUED',
            'IN_PROGRESS',
            'SUCCEEDED',
            'FAILED',
            'RECONCILIATION_REQUIRED'
        )
    )
);

CREATE INDEX idx_operation_instance_created
    ON service_instance_operation(instance_id, created_at DESC);

CREATE INDEX idx_operation_state_updated
    ON service_instance_operation(state, updated_at);
~~~

### Why shouldn't operation just be a column on the instance?

An instance may have provisioned successfully, updated successfully multiple times, and then deprovisioned. If you only store `last_operation_state` on `service_instance`, the information of the previous action gets overwritten. When the platform sends the `operation` query parameter to ask for the result of an older request, the broker cannot answer accurately.

A separate operation table allows:

- Looking up the exact operation by `instance_id` and `operation_id`.
- Returning the result when the platform retries a request or polls late.
- Recovering work after a broker restart.
- Reconciling with the provider operation ID.
- Storing history and supporting incident investigation.
- Distinguishing the failure of a single operation from the overall state of the instance.

You can also store `current_operation_id` on `service_instance` to identify the action that currently holds the lock to update the instance. When the operation finishes, update the pointer and version in the same transaction.

## 6. The external_resource table

A service instance in the broker is the logical identifier known to the platform. The provider may create one or more resources with completely different IDs. The broker needs to store the mapping between the two worlds.

Example:

- The platform sends `instance_id=instance-100`.
- The broker calls the cloud database provider's API.
- The provider returns `database_id=db-9a8f`.
- The broker stores the mapping from `instance-100` to `db-9a8f`.

Do not use the provider resource ID instead of the instance ID. The platform only knows the ID it issued; the broker must maintain the mapping to handle subsequent requests.

An `external_resource` table may include:

| Field | Meaning |
|---|---|
| resource_id | Internal ID of the mapping |
| instance_id | Service instance owning the resource |
| provider_id | Provider adapter or vendor |
| provider_account_id | Account/project on the provider |
| external_resource_id | Actual ID returned by the provider |
| resource_type | DATABASE, USER, QUEUE, BUCKET, VOLUME... |
| state | Observed state of the resource |
| attributes | Non-sensitive metadata |
| last_observed_at | Most recent timestamp reconciled with the provider |

Example schema:

~~~sql
CREATE TABLE external_resource (
    resource_id VARCHAR(128) PRIMARY KEY,
    instance_id VARCHAR(128) NOT NULL
        REFERENCES service_instance(instance_id),
    provider_id VARCHAR(128) NOT NULL,
    provider_account_id VARCHAR(256) NOT NULL,
    external_resource_id VARCHAR(512) NOT NULL,
    resource_type VARCHAR(64) NOT NULL,
    state VARCHAR(32) NOT NULL,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_observed_at TIMESTAMPTZ,
    CONSTRAINT uq_provider_resource UNIQUE (
        provider_id,
        provider_account_id,
        external_resource_id
    )
);

CREATE INDEX idx_external_resource_instance
    ON external_resource(instance_id, resource_type);
~~~

The unique constraint prevents the same provider resource from being mistakenly mapped to two instances within the same provider account. If the provider allows the same external ID across different accounts, `provider_account_id` is an essential part of the unique key.

Do not store access tokens or provider administrative secrets in this table. If the provider client needs credentials, reference a separate secret managed by the secret store.

## 7. Outbox for synchronizing transactions and background workers

When a request requires asynchronous processing, the broker often must both write the operation to the database and send a job to a queue. If the database write succeeds but publishing the message fails, the operation can get stuck. If the message is sent first but the database transaction rolls back, the worker might execute a job without a valid operation record.

The **transactional outbox** pattern closes this gap by writing both the operation and the event in the same transaction:

~~~sql
CREATE TABLE broker_outbox (
    event_id VARCHAR(128) PRIMARY KEY,
    operation_id VARCHAR(128) NOT NULL
        REFERENCES service_instance_operation(operation_id),
    event_type VARCHAR(128) NOT NULL,
    payload JSONB NOT NULL,
    publish_state VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_pending
    ON broker_outbox(publish_state, next_attempt_at);
~~~

Processing flow:

1. Open a database transaction.
2. Create or update the operation.
3. Update the instance to the corresponding state, e.g., PROVISIONING.
4. Write an outbox event containing the operation ID and job type.
5. Commit the transaction.
6. The publisher reads PENDING events and sends messages to the queue.
7. After the message broker acknowledges, the publisher marks the event as published.
8. The worker receives the message, claims the operation, and executes the provider call.

The outbox publisher may resend an event if it does not receive an acknowledgment. Therefore, the worker must still be idempotent; the outbox prevents losing events, though it does not guarantee that a message appears only once.

Do not put credentials or raw parameters containing secrets into the outbox payload. The message should carry IDs and sufficient reference information for the worker to load the required data from a secure store.

## 8. State models must be separated per object

You should not use a single shared status field for instance, binding, operation, and provider resource. Each object has its own lifecycle.

### Service instance states

| Internal state | Meaning |
|---|---|
| PROVISIONING | Creating resources |
| READY | Instance is ready to serve |
| UPDATING | Changing configuration or plan |
| DEPROVISIONING | Releasing resources |
| DEPROVISIONED | Release completed |
| FAILED | Lifecycle action ended with an error requiring handling |

### Binding states

| Internal state | Meaning |
|---|---|
| CREATING | Creating access permissions |
| ACTIVE | Binding is active |
| REVOKING | Revoking access permissions |
| REVOKED | Revoked |
| FAILED | Creating or revoking binding encountered an error |

### Operation states

| Internal state | Meaning |
|---|---|
| QUEUED | Recorded, waiting for worker |
| IN_PROGRESS | Worker or provider is processing |
| SUCCEEDED | Operation completed |
| FAILED | Operation failed |
| RECONCILIATION_REQUIRED | Outcome is uncertain, reconciliation required |

### External resource states

| Internal state | Meaning |
|---|---|
| PENDING | Creation requested but provider has not confirmed |
| ACTIVE | Provider confirmed the resource is active |
| UPDATING | Modifying the resource |
| DELETING | Deleting |
| DELETED | Deleted |
| UNKNOWN | Broker has not determined the actual state |

When returning `last_operation` to the platform, the broker maps internal operation states to the allowed OSB API values such as **in progress**, **succeeded**, and **failed**. Do not return raw internal states like `QUEUED` or `RECONCILIATION_REQUIRED` in the response's `state` field.

## 9. Relationship between instance state and operation state

An operation reflects the progress of a single request; the instance reflects the overall lifecycle state. The two states are related but not identical.

Example during provisioning:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> READY: Provision operation succeeded
    PROVISIONING --> FAILED: Terminal provision failure
    READY --> UPDATING: Update operation accepted
    UPDATING --> READY: Update operation succeeded
    UPDATING --> FAILED: Update cannot be recovered
    READY --> DEPROVISIONING: Delete accepted
    DEPROVISIONING --> DEPROVISIONED: Deprovision succeeded
    DEPROVISIONING --> FAILED: Deprovision failed
~~~

When an operation transitions to SUCCEEDED, the worker typically updates the instance and operation states in the same transaction after the provider has confirmed the outcome. For example:

- Provision succeeded: operation = SUCCEEDED, instance = READY, external resource = ACTIVE.
- Update succeeded: operation = SUCCEEDED, instance = READY, plan/configuration = new values.
- Deprovision succeeded: operation = SUCCEEDED, instance = DEPROVISIONED, external resource = DELETED.

If the provider succeeded but the transaction saving broker state failed, you must not return a false success. The operation needs to be recovered or moved to RECONCILIATION_REQUIRED to reconcile with the provider.

## 10. Keys, relationships, and data integrity rules

Database constraints help the broker prevent invalid states even when multiple replicas process concurrently.

Some key rules:

- `service_binding.instance_id` must reference a valid service instance.
- `operation.instance_id` must reference the instance that owns the operation.
- `external_resource.instance_id` must reference the stored logical instance.
- `binding_id` must not be reused for another binding within the chosen key scope.
- External resources must be unique per provider, provider account, and external resource ID.
- Operation ID must be unique and immutable throughout the operation lifecycle.
- State fields must belong to the defined set of values.
- Do not delete an instance while unfinished bindings or operations remain if lifecycle policy forbids it.

### Soft deletion and tombstones

When deprovision succeeds, you can keep the instance record in the DEPROVISIONED state instead of physically deleting it immediately. A tombstone record helps:

- Detect late-arriving retry requests.
- Return appropriate errors when the platform calls an already-deleted instance again.
- Prevent accidental reuse of an instance ID.
- Preserve relationships with operations and audit history.
- Support reconciliation when the provider still has unreleased resources.

Retention periods for tombstones and operation history should follow a retention policy. Never delete an ACTIVE binding or a running operation just to clean up data.

## 11. Controlling concurrent updates with version

Two requests may read an instance at version 5 at the same time and both attempt to update it. Without concurrency control, the second request can overwrite the first request's result.

You can use optimistic locking:

~~~sql
UPDATE service_instance
SET state = 'UPDATING',
    version = version + 1,
    updated_at = now()
WHERE instance_id = :instance_id
  AND version = :expected_version
  AND state = 'READY';
~~~

If the number of updated rows is 0, the instance may have already changed or is no longer in the READY state. The broker needs to re-read the state and return an appropriate conflict error instead of proceeding with the provider call.

In JPA, you can use `@Version`:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class ServiceInstanceEntity {

    @Id
    private String instanceId;

    private String tenantId;
    private String serviceId;
    private String planId;
    private String state;

    @Version
    private long version;
}
~~~

This is a minimal entity example. If using Spring Data R2DBC, the versioning mechanism and update statements must be implemented according to the corresponding repository; do not assume JPA annotations automatically work with R2DBC.

For operations, workers need a claim or lease mechanism so two workers do not execute the same side effect simultaneously. You can use a conditional update from QUEUED to IN_PROGRESS, lease owner, lease expiry, and fencing token. When a lease expires, a new worker must verify the provider state before continuing.

## 12. Idempotency and request fingerprinting

The platform may resend provision or update after a timeout. The broker needs to determine whether that request is a retry of an existing operation or a new request.

You can store:

- Idempotency key if provided by the client/platform or generated by the broker per contract.
- Request fingerprint computed from service ID, plan ID, operation type, and normalized parameters.
- Instance ID and operation ID.
- Provider operation ID.
- Operation state and recorded outcome.

A suggested constraint:

~~~sql
CREATE UNIQUE INDEX uq_operation_instance_idempotency
    ON service_instance_operation(instance_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;
~~~

This is a partial index using PostgreSQL syntax. Other databases may require an equivalent representation.

When receiving a duplicate request:

1. Look up the operation by instance and idempotency key.
2. Compare the fingerprint with the stored request.
3. If the fingerprint matches and the operation is still running, return the existing operation.
4. If the fingerprint matches and the operation has finished, return the appropriate result per the OSB API.
5. If the key matches but the fingerprint differs, reject with a conflict instead of silently reusing the operation.

Do not store a fingerprint of raw JSON byte-for-byte if the same object can be serialized with different key orders. Normalize the data before computing the fingerprint. Do not include plaintext secrets in an observable or loggable fingerprint; if you need to check whether requests have the same secret, use a secure comparison appropriate for your threat model.

## 13. Protecting secrets and sensitive data

The broker processes many different types of data. You should not apply the same storage policy to public metadata, configuration, and secrets.

| Data type | Example | Storage approach |
|---|---|---|
| Metadata | service ID, plan ID, description, state | Standard database |
| Non-sensitive configuration | storage size, region, backup flag | Columns or validated JSON |
| Provider identifier info | provider resource ID, account ID | Database with restricted access |
| Binding credentials | username, password, token | Secret manager/KMS or dedicated encrypted store |
| Provider credentials | API key, client secret, private key | Secret manager, never stored in entities/logs |
| Audit | actor, operation ID, result, timestamp | Audit store with retention and access control |

Principles to apply:

- Never store plaintext passwords or access tokens in JSON parameters, metadata, or outbox payloads.
- Store only the secret reference and version in the binding record.
- Encrypt sensitive data in transit and at rest.
- Restrict which service identities can read each secret.
- Audit secret reads and rotations without writing the secret content into audit logs.
- Mask sensitive fields in exceptions and tracing.
- Delete or revoke secrets when a binding is unbound according to policy.
- Never return provider credentials in GET binding or other OSB API responses.

If the broker needs to support `bindings_retrievable`, you must design a way to securely retrieve the current credentials. Storing only a one-way hash cannot recover the password to return to the platform.

## 14. Tenant isolation and data access control

A broker may serve multiple organizations or tenants. Therefore, looking up by a single ID alone is not sufficient to guarantee access control.

For example, a request to find a binding must enforce:

~~~sql
SELECT b.*
FROM service_binding b
JOIN service_instance i
  ON i.instance_id = b.instance_id
WHERE b.instance_id = :instance_id
  AND b.binding_id = :binding_id
  AND b.tenant_id = :authenticated_tenant_id
  AND i.tenant_id = :authenticated_tenant_id;
~~~

`authenticated_tenant_id` must come from the authenticated identity or trusted context provided by the platform/gateway and verified by the broker. Do not use an arbitrary tenant ID from the request body as the basis for authorization.

Apply the same principle to operation and external resource queries. Every administrative API must verify that the caller has permissions on the corresponding instance, binding, and tenant. Hard-to-guess UUIDs do not replace authorization.

## 15. Data mapping in Java/Spring

You can represent domain records using Java records or entities depending on the persistence technology. Example abbreviated domain model:

~~~java
import java.time.Instant;
import java.util.Map;

public record ServiceInstanceRecord(
        String instanceId,
        String tenantId,
        String serviceId,
        String planId,
        String planVersion,
        InstanceState state,
        Map<String, Object> parameters,
        String providerId,
        long version,
        Instant createdAt,
        Instant updatedAt
) {
}

public record OperationRecord(
        String operationId,
        String instanceId,
        OperationType operationType,
        OperationState state,
        String providerOperationId,
        String requestFingerprint,
        int attemptCount,
        Instant createdAt,
        Instant updatedAt,
        Instant completedAt
) {
}

public record ExternalResourceRecord(
        String resourceId,
        String instanceId,
        String providerId,
        String providerAccountId,
        String externalResourceId,
        String resourceType,
        ResourceState state
) {
}
~~~

Internal enums:

~~~java
public enum InstanceState {
    PROVISIONING,
    READY,
    UPDATING,
    DEPROVISIONING,
    DEPROVISIONED,
    FAILED
}

public enum OperationType {
    PROVISION,
    UPDATE,
    DEPROVISION
}

public enum OperationState {
    QUEUED,
    IN_PROGRESS,
    SUCCEEDED,
    FAILED,
    RECONCILIATION_REQUIRED
}

public enum ResourceState {
    PENDING,
    ACTIVE,
    UPDATING,
    DELETING,
    DELETED,
    UNKNOWN
}
~~~

These records are illustrative models, not OSB API models. Separating the domain model from SCOSB's request/response models keeps the broker independent of HTTP structure when persisting data. A mapper converts validated requests into commands/domain objects and translates business results into framework responses.

For binding data, use a dedicated record containing `credentialsSecretRef` instead of putting a credentials map into an object that gets serialized or logged.

## 16. Transactions when provisioning an instance

Provisioning is the clearest example where multiple tables must be updated in coordination.

Suggested processing flow:

1. Authenticate the caller and validate service ID, plan ID, and parameters.
2. Create `service_instance` in the PROVISIONING state.
3. Create a PROVISION operation in the QUEUED or IN_PROGRESS state.
4. Write an outbox event in the same transaction.
5. Commit the transaction and return 202 if processing asynchronously.
6. The worker calls the provider to create resources.
7. Save the `external_resource` mapping when the provider returns the resource ID.
8. Once both provider and broker states are committed, update the operation to SUCCEEDED and the instance to READY.
9. On terminal failure, save the operation as FAILED and the instance as FAILED or an appropriate recovery state.

Do not hold a database transaction open across the network call to the provider. Provider calls can take many seconds or minutes and cannot participate in the broker database's ACID transaction. Use a short transaction to record intent, process outside the transaction, and update the result in a new transaction.

If the provider creates the resource successfully but saving `external_resource` fails, the operation cannot yet report success. The broker needs to retry the save step or reconcile using the known provider operation ID/resource ID.

## 17. Transactions when binding and unbinding

Binding typically creates a principal or credential on the provider, then saves the binding and secret reference. A safe sequence can be:

1. Validate the consumer and bind permissions.
2. Create the binding record in CREATING.
3. Call the provider to create a dedicated user/role for the binding.
4. Store the credentials in the secret manager.
5. Write the secret reference, provider principal ID, and metadata to the binding record.
6. Transition the binding to ACTIVE.
7. Return the binding response to the platform.

If saving the secret succeeds but the database commit fails, the secret can become orphaned. Cleanup or reconciliation based on the binding ID is needed. If the provider creates the principal successfully but the broker fails to save the mapping, there must also be a way to find and revoke that resource.

Unbinding runs in reverse:

1. Mark the binding REVOKING and record an operation if asynchronous.
2. Revoke the principal/credential on the provider.
3. Verify that access has been revoked.
4. Delete or mark the secret expired.
5. Mark the binding REVOKED and the operation SUCCEEDED.

Do not delete the binding record before knowing that revocation has completed; otherwise, the broker may lose the information needed to retry or reconcile.

## 18. Reconciliation between broker and provider

The broker database and the provider do not share a transaction. Therefore, inconsistent states can occur:

- The broker records PROVISIONING, but the provider has already created the resource.
- The provider has deleted the resource, but the broker still records ACTIVE.
- The binding record exists, but the principal was manually deleted on the provider.
- The broker has an external resource mapping, but the resource no longer exists.

A periodic reconciliation process can:

1. Find overdue operations or operations in a state requiring reconciliation.
2. Use the provider operation ID or external resource ID to query the provider state.
3. Compare with the instance, binding, and `external_resource` in the broker.
4. Update states when clear evidence exists.
5. Retry operations that can be safely retried.
6. Route cases that cannot self-recover into a manual operations queue.

Reconciliation must not arbitrarily recreate or delete resources just because the two systems have differing states. Before taking side effects, determine the authoritative data source and remediation rules. Every change should have an audit record and correlation ID.

## 19. Indexes and query optimization

OSB endpoints typically look up by ID:

- GET instance, update, deprovision: instance ID.
- Bind/unbind/get binding: instance ID and binding ID.
- Last operation: instance ID and operation ID.
- Worker: operation state, next attempt, and updated timestamp.
- Reconciliation: resource state and most recent observed timestamp.

Therefore, index according to actual query paths:

| Table | Suggested index | Query served |
|---|---|---|
| service_instance | PRIMARY KEY(instance_id) | Find instance |
| service_instance | (tenant_id, state) | List instances by tenant/state |
| service_binding | (instance_id, binding_id) or binding ID PK | Find binding belonging to instance |
| service_binding | (tenant_id, consumer_id) | Look up binding by consumer |
| service_instance_operation | (instance_id, created_at DESC) | Get most recent operation |
| service_instance_operation | (state, updated_at) | Worker/reconciliation finding operations to process |
| external_resource | UNIQUE(provider_id, provider_account_id, external_resource_id) | Ensure provider mapping does not duplicate |
| broker_outbox | (publish_state, next_attempt_at) | Publisher fetching events to send |

Do not create indexes on every column. Indexes increase write cost and storage usage. Use query plans and actual metrics to determine necessary indexes.

## 20. Retention, audit, and schema migration

Lifecycle data needs a clear retention policy:

- Deprovisioned instances can retain tombstones to detect retries and prevent ID reuse.
- Terminal operations can be retained for a defined period to support polling and investigation.
- Published outbox events can be cleaned up after the reconciliation window expires.
- Revoked bindings should keep minimal metadata, while secrets must be deleted or disabled per policy.
- Deleted external resource mappings can be kept as audit history.

Do not delete running operations or bindings in REVOKING just to purge data. Have a dedicated cleanup job with batch size, auditing, and resumability.

When changing the database schema, use versioned migrations such as Flyway or Liquibase. For systems running multiple replicas, prefer the expand-and-contract strategy:

1. Add new columns/tables compatible with the old code.
2. Deploy code capable of reading both old and new schemas.
3. Backfill data in batches.
4. Switch read/write flows to the new schema.
5. Verify data and metrics.
6. Only then drop old columns if no consumers remain.

Never directly alter the production database structure without controlled migrations.

## 21. Testing the data model

You should test constraints, repository queries, and transaction flows, not just mappers.

| Test group | Scenario | Expected outcome |
|---|---|---|
| Instance | Create two instances with the same ID | Second record is rejected |
| Binding | Binding references a non-existent instance | Foreign key rejects it |
| Binding | Same binding ID but different instance per chosen key | Does not cause mis-mapping |
| Operation | Look up operation with wrong instance | Does not return another instance's operation |
| Operation | Retry request with same idempotency key | Does not create a duplicate operation |
| External resource | Two instances map to the same provider resource | Unique constraint rejects it |
| State | Write a state outside the allowed set | Check constraint rejects it |
| Concurrency | Two requests update the same version | Only one update succeeds |
| Outbox | DB transaction rolls back | No half-written operation/event remains |
| Worker | Message delivered twice | Provider side effect is protected by idempotency |
| Secret | Serialize binding record | No plaintext secret appears |
| Tenant | Tenant A caller queries tenant B instance | Rejected |
| Reconciliation | Provider created resource but broker hasn't saved it | Mapping can be recovered without creating duplicates |

Integration tests should run against the same database type as production or Testcontainers to verify JSON types, partial indexes, foreign keys, transactions, and locking. Mock repositories cannot prove that database constraints actually work.

## 22. Data model design workflow for a new offering

When adding a new offering to the broker, identify upfront the resources the provider will create and how they link to the OSB lifecycle:

1. Identify what logical resource the service instance represents.
2. List the consumers that can bind and the type of principal/credentials to create.
3. Identify operations that may run asynchronously.
4. List provider resources to be created, updated, and deleted.
5. Choose stable IDs for instance, binding, operation, and resource mapping.
6. Define valid states and state transitions for each object.
7. Determine what data is stored in the database, JSON, secret manager, or provider.
8. Design foreign keys, unique constraints, indexes, and tenant scope.
9. Define transaction boundaries, outbox, idempotency, and reconciliation.
10. Set retention, audit, and migration policies.
11. Write repository tests, integration tests, and failure recovery tests.

Starting from the actual lifecycle and queries helps the model avoid two extremes: one giant table holding every kind of data, or too many tiny tables forcing every operation into complex joins.

## Conclusion

A service broker's storage model must accurately reflect the boundaries between **logical instance**, **consumer binding**, **lifecycle operation**, and **actual provider resource**. The service instance holds state and validated configuration; the binding holds the consumer relationship along with the secret reference; the operation tracks progress and results of each request; the external resource maintains the mapping to provider-issued IDs. Short transactions, foreign keys, unique constraints, optimistic locking, outbox, idempotency, and reconciliation keep these data groups consistent even when the broker runs multiple replicas or the provider processes asynchronously. In Spring Cloud Service Broker, decoupling the domain model from SCOSB request/response models and protecting secrets by design make provision, update, bind, unbind, and deprovision operations recoverable, testable, and reliably operable.

## References

- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — service instance, service binding, operation, and broker lifecycle.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — service abstraction, request/response, and Spring integration.
- [Spring Data Relational Documentation](https://docs.spring.io/spring-data/relational/reference/) — repositories and persistence for relational models.
- [PostgreSQL Documentation — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) — primary key, foreign key, unique, and check constraints.
- [PostgreSQL Documentation — Indexes](https://www.postgresql.org/docs/current/indexes.html) — query-driven index design.
- [Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html) — synchronizing data transactions and event publishing.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret storage, access, and rotation.
