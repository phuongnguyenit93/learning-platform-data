# Idempotency When the Platform Retries Requests

The platform calls the service broker over HTTP to provision, update, bind, unbind, and deprovision resources. In a distributed network, the platform can time out or lose connection after the broker has already received the request. The platform does not know whether the operation was performed, so it may resend the same request. If the broker executes a new side effect every time it receives a request, a single instance could end up creating multiple databases, a binding could issue multiple credentials, or a delete operation could affect the wrong resource.

**Idempotency** is the ability to process a repeated request without causing unintended changes to the business outcome. With `SPRING_CLOUD_SERVICE_BROKER`, the broker must combine the identifiers provided by the OSB API, persistent state storage, unique constraints in the database, idempotency keys when calling the provider, and post-timeout reconciliation mechanisms. The goal is for one logical operation to produce only one business outcome, even when requests or messages are delivered multiple times.

## 1. Why Does the Platform Resend Requests?

Suppose the platform sends a request to provision PostgreSQL. The broker receives the request and the provider creates the database successfully, but the HTTP response is lost on the way back. The platform only sees a timeout and cannot tell whether the database was created. The platform resends the PUT with the same `instance_id`.

If the broker lacks idempotency, the second call could create a second database. The first database becomes an orphaned resource and may continue incurring costs.

Common reasons for retries include:

- Client timeout while the broker or provider is still processing.
- Connection closed after the server has executed the side effect but before the response reaches the client.
- A load balancer, gateway, or platform retrying the request according to network policy.
- A worker receiving the same message again after a consumer restart or failing to ack in time.
- An operator re-running an operation because they did not see the previous result.
- The platform recovering state after an outage and resending requests to synchronize with the broker.

A timeout does not prove that an operation failed. The broker needs to distinguish between **request not yet processed**, **in progress**, **succeeded**, **definitely failed**, and **external outcome unknown**.

## 2. Idempotency in OSB API Operations

The OSB API uses stable identifiers in the path for the platform to reference a resource's lifecycle. These identifiers are the foundation for the broker to recognize repeated requests:

| Operation | Endpoint | Key Business Identifier |
|---|---|---|
| Provision | `PUT /v2/service_instances/{instance_id}` | `instance_id` |
| Update | `PATCH /v2/service_instances/{instance_id}` | `instance_id` combined with operation and change payload |
| Bind | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | `binding_id` and `instance_id` |
| Unbind | `DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | `binding_id` |
| Deprovision | `DELETE /v2/service_instances/{instance_id}` | `instance_id` |

Example provision request:

```http
PUT /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.14
Content-Type: application/json

{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-small-plan",
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "storage_gb": 20,
    "region": "ap-southeast-1"
  }
}
```

If the platform resends the same request with `instance_id=instance-123`, the broker needs to look up the existing record and determine whether the request has the same meaning as the first one. Do not create a new instance simply because the new HTTP request has a different request ID or connection ID.

PUT/DELETE operations in the OSB API have semantics suited to retrying by resource identifier, but the broker must still implement persistence and concurrency handling properly. Do not assume that an idempotent HTTP method means the underlying provider API is automatically idempotent.

## 3. Distinguishing Types of Identifiers

A broker system may use multiple types of IDs. They serve different purposes:

| Identifier | Created By | Purpose |
|---|---|---|
| `instance_id` | Platform | Identifies a service instance throughout the entire OSB lifecycle. |
| `binding_id` | Platform | Identifies a specific binding. |
| `operation_id` | Broker | Tracks a single execution of provision/update/deprovision or an async task. |
| `request_id` / correlation ID | Gateway or broker | Traces a single HTTP exchange; may differ across retries. |
| Provider idempotency key | Broker | Instructs the provider to recognize the same logical side effect. |
| External resource ID | Provider | Identifies the actual database, queue, credential, or resource. |

Do not use a correlation ID as an idempotency key if each retry generates a new correlation ID. `instance_id` and `binding_id` are generally stable across retries, whereas a request ID only represents a single request transmission.

The broker should store the relationships between identifiers. For example, a provision operation has its own `operation_id`, is tied to an `instance_id`, and uses a stable provider idempotency key. When the provider returns an external resource ID, the broker stores that ID in the instance record for update and deprovision operations to use.

## 4. Distinguishing Same-Request Retries from Conflicting Requests

Not every request using the same `instance_id` is a valid duplicate. The broker needs to compare business-meaningful attributes.

| Request Received | Handling |
|---|---|
| Same instance ID, equivalent service/plan and parameters, operation already succeeded | Return the recorded result according to the response contract; do not create a new resource. |
| Same instance ID, operation still running | Return the existing status/operation per OSB API semantics; do not start a second worker. |
| Same instance ID but different service or plan | Treat as a conflict or invalid request; do not overwrite the existing instance. |
| Same instance ID but different parameters | Compare according to business rules; a request with different content must not silently be treated as a retry. |
| Instance already deprovisioned | Apply OSB API semantics and tombstones; do not recreate the resource due to a repeated request. |

The broker must clearly define which parts of a request are considered meaningful for the operation. For instance, key ordering in a JSON object does not change the meaning; however, `plan_id`, region, capacity, or consumer type can alter the resource.

## 5. Request Fingerprint

The broker can generate a fingerprint from normalized business fields to compare repeated requests. A fingerprint should not be computed directly from raw JSON because the same request can be serialized with different key ordering or formatting differences that do not alter semantics.

The workflow typically includes:

1. Validate the request against the service and plan schema.
2. Normalize meaningful fields, such as service ID, plan ID, tenant context, and non-sensitive parameters.
3. Normalize numeric types, default values, strings, URLs, and nested structures according to published rules.
4. Serialize the canonical representation stably.
5. Compute the fingerprint using a hash or HMAC according to security policy.
6. Store the fingerprint alongside the instance/operation to compare retries.

Java example illustrating a fingerprint containing only non-sensitive data:

```java
public record ProvisionFingerprintInput(
        String serviceId,
        String planId,
        String organizationId,
        String spaceId,
        int storageGb,
        String region
) {}
```

After canonicalizing the object above, the application can compute SHA-256 over the canonical string. If the request contains a password, token, or private key, do not include the raw value in a long-lived stored fingerprint. In cases where requests with different secrets must be distinguished, use HMAC with a private key managed in a secret manager; do not use a plain hash of low-entropy passwords/tokens because they are vulnerable to dictionary attacks.

A fingerprint is only one part of the idempotency mechanism. It does not replace unique constraints, operation state, provider idempotency, or access control checks.

## 6. Storing Idempotency State in the Database

The broker must persist request/operation state durably. A simple model:

| Table | Key Fields | Role |
|---|---|---|
| `service_instance` | `instance_id`, `service_id`, `plan_id`, `state`, `fingerprint`, `external_resource_id` | Identifies the instance and its accepted configuration. |
| `service_binding` | `binding_id`, `instance_id`, `consumer_id`, `state`, `fingerprint`, `secret_reference` | Identifies the binding and credential reference. |
| `operation` | `operation_id`, `resource_id`, `type`, `state`, `provider_key`, `attempt_count` | Tracks a single logical operation. |
| `idempotency_record` | `scope`, `key`, `fingerprint`, `operation_id`, `response_status`, `response_ref` | Identifies and recovers already-processed requests. |

Unique keys should reflect the business scope. For example:

```sql
CREATE UNIQUE INDEX uq_service_instance_id
    ON service_instance(instance_id);

CREATE UNIQUE INDEX uq_service_binding_id
    ON service_binding(binding_id);

CREATE UNIQUE INDEX uq_idempotency_scope_key
    ON idempotency_record(scope, idempotency_key);
```

Do not rely solely on checking with `SELECT` before `INSERT`. Two concurrent requests can both read that the record does not yet exist and both attempt to insert. A unique constraint is the final line of defense; the application must catch duplicate-key errors and re-read the record created by the competing request.

For an in-progress operation, the idempotency record can reference the operation ID instead of storing the entire response. For completed operations, store enough information to reconstruct the response per the contract, but do not store plaintext credentials merely to replay an HTTP response.

## 7. Recording Operations and Side Effects in a Durable Workflow

For async operations, the broker must commit its intent before returning `202 Accepted`. The local transaction should write the instance/binding state, operation, and outbox event together.

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant Broker
    participant DB as Broker DB
    participant Outbox
    participant Worker
    participant Provider

    Platform->>Broker: PUT service instance (instance_id)
    Broker->>DB: BEGIN
    Broker->>DB: Insert instance + operation + outbox
    Broker->>DB: COMMIT
    Broker-->>Platform: 202 + operation_id
    Outbox->>Worker: Deliver operation (may repeat)
    Worker->>DB: Claim operation by ID
    Worker->>Provider: Create with stable idempotency key
    Provider-->>Worker: Existing/new resource result
    Worker->>DB: Save external ID + success state
    Platform->>Broker: GET last_operation
    Broker->>DB: Read operation state
    DB-->>Broker: succeeded
    Broker-->>Platform: state=succeeded
```

Transactional Outbox typically delivers messages at-least-once. A worker may receive the same event multiple times; therefore, the worker must claim the operation, check state/version, and use an idempotency key when calling the provider. Do not assume the queue itself guarantees exactly-once side effects.

## 8. Provider-Side Idempotency

Internal idempotency is not enough if the provider can create duplicate side effects. The broker should pass a stable key to the provider:

```http
POST /v1/databases HTTP/1.1
Host: provider.example.internal
Idempotency-Key: broker-provision-instance-123-op-456
Content-Type: application/json

{
  "engine": "postgresql",
  "size": "small",
  "labels": {
    "managed-by": "service-broker",
    "broker-instance-id": "instance-123"
  }
}
```

The provider can return the same resource result when receiving an already-used key. However, the broker must read the provider documentation to understand:

- How long the key is retained and whether the uniqueness scope is per account, project, or endpoint.
- Whether the same key with a different request body will be rejected or return the old result.
- Whether the provider supports lookup by key or external correlation ID.
- Whether the key applies to create, update, and delete alike, or whether each endpoint has distinct semantics.
- If the first response times out, how to retrieve the result.

Do not assume the `Idempotency-Key` header takes effect if the provider does not support it. If the provider lacks this capability, use a unique external name/label, ownership tag, operation metadata, or query API to look up the resource before retrying.

## 9. Handling Timeouts When It Is Unknown Whether the Provider Executed

This is a situation requiring reconciliation, not always an immediate retry.

For example, the provider creates a database successfully, but the response is lost. The broker still has the operation stored as `IN_PROGRESS` or `UNKNOWN`. The next worker needs to:

1. Query the provider by idempotency key, external request ID, or ownership tag.
2. If the resource already exists and has the matching owner/plan, save the external resource ID and continue the workflow.
3. If the provider confirms the resource has not been created, retry creation with the same idempotency key.
4. If the outcome cannot be determined, keep the state as `RECONCILIATION_REQUIRED` and wait for reconciliation or intervention.

Do not create a second resource simply because the previous call timed out. Likewise, do not mark it as succeeded without evidence that the resource exists and belongs to the right instance.

For DELETE, if the provider returns not found, the broker should only consider the deletion step satisfied after verifying the external ID and ownership. For UPDATE, it is necessary to read back the actual configuration or operation status to know whether the provider has applied the change.

## 10. Idempotency for Each OSB Operation

### Provision

`instance_id` is the primary key to identify a service instance. When a repeated request arrives:

- If the instance is already `AVAILABLE` and the fingerprint is equivalent, return the result conforming to the OSB API without creating a new resource.
- If the instance is `PROVISIONING`, return the existing operation information when request semantics allow.
- If the same ID is used with a conflicting service/plan or configuration, return a conflict error per the contract.
- If the previous attempt is in an unknown state, reconcile with the provider before creating a new resource.

### Update

An update may be resent after a timeout. The broker needs to persist the operation ID, target configuration/fingerprint, and version. If the provider has already applied the target configuration, a retry must not increase storage again or add extra replicas. If a new request arrives with a different configuration while a previous update has not finished, serialize or reject it according to the concurrency policy.

### Bind

`binding_id` is the identifying key. The same binding ID and same consumer must return the already-created binding or continue the running operation. The same binding ID with a different consumer/instance is a conflict. If the provider has already created a user but the DB has not saved the result, look up the user by binding ID or idempotency key before creating a new user.

### Unbind

Repeated unbind must revoke only the credentials of that binding. If the credentials have already been revoked, a retry can be considered as having reached the target state after verification. Do not delete the database or credentials of another binding.

### Deprovision

Repeated deprovision must continue cleaning up the same instance. If the provider has already deleted the resource, the broker verifies by external ID and records the final state; do not recreate the resource or accidentally delete another resource.

## 11. Handling Concurrent Requests

Two requests can arrive almost simultaneously on two broker replicas. A `findById()` followed by `save()` pattern is insufficient to prevent duplicates without constraints/locks.

Commonly used mechanisms:

- Unique constraints on instance ID, binding ID, and idempotency scope/key.
- Local transactions to claim an operation or create an idempotency record.
- Optimistic locking with a `version` column.
- Short pessimistic locks during database state transitions, never holding the lock while calling the provider.
- Lease/claim for workers so that an operation is owned by only one worker at a time.
- Provider idempotency keys to protect side effects even if workers execute concurrently.

Example of a conditional state update:

```sql
UPDATE operation
SET state = 'RUNNING',
    version = version + 1,
    claimed_by = :worker_id,
    lease_until = :lease_until
WHERE operation_id = :operation_id
  AND state IN ('PENDING', 'RETRY')
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP);
```

A worker only proceeds if the update claims exactly one row. When a lease expires, another worker can take over; side effects must still be idempotent because the previous worker may not have fully stopped when the lease expired.

## 12. Storing Responses and Credentials Safely

Some operations return credentials in the binding response. If the broker creates credentials but the response is lost, the platform may retry. The broker needs a strategy to return the result without storing plaintext passwords in the idempotency table.

Options include:

- Store encrypted secrets using envelope encryption and decrypt only when needed to return a response to a valid request.
- Store the secret in a secret manager and store a reference scoped by binding ID.
- Use a provider with an API to safely retrieve credentials or issue new credentials following a defined rotation workflow.
- If secrets cannot be retrieved and storage is disallowed, redesign the flow to have a supported recovery path; do not return a fake response or create duplicate credentials on every retry.

The response cache should only contain status, operation ID, and a reference to the protected response. Do not store Authorization headers, raw request bodies, passwords, tokens, or private keys in the idempotency record.

If using fingerprints, do not log dictionary-attackable fingerprints of secrets. For low-entropy secrets, a plain hash is insufficient protection; use HMAC with a private key or exclude secrets from the fingerprint and apply appropriate conflict rules.

## 13. Service Layer Example in Spring

The following example illustrates the idea of claiming an instance using a unique constraint and a local transaction. Repository methods and exceptions are application-defined components:

```java
@Service
public class ProvisionRequestService {
    private final ServiceInstanceRepository instances;
    private final OperationRepository operations;
    private final OutboxRepository outbox;

    @Transactional
    public ProvisionAcceptance accept(ProvisionCommand command) {
        var existing = instances.findById(command.instanceId());

        if (existing.isPresent()) {
            ServiceInstance instance = existing.get();
            if (!instance.matches(command.fingerprint())) {
                throw new ProvisionConflictException();
            }
            return ProvisionAcceptance.existing(
                    instance.id(), instance.operationId(), instance.state());
        }

        ServiceInstance instance = instances.insertProvisioning(command);
        Operation operation = operations.insertProvisionOperation(command);
        outbox.insert(OutboxEvent.provisionRequested(operation.id()));

        return ProvisionAcceptance.accepted(instance.id(), operation.id());
    }
}
```

In practice, two concurrent requests may both read that the instance does not exist yet. A unique constraint on `instance_id` remains mandatory. When an insert encounters a duplicate-key error, the current transaction may need to roll back; the orchestration layer catches the error at the transaction boundary, then re-reads the record created by the other request and compares the fingerprint. Do not catch a duplicate-key error and continue using a transaction already marked rollback-only.

The provider call happens in the worker after commit:

```java
public void processProvision(ProvisionJob job) {
    ProviderResult result = providerClient.create(
            job.providerRequest(),
            job.providerIdempotencyKey()
    );
    provisionResultRecorder.record(job.operationId(), result);
}
```

The result recorder opens a short local transaction, checks the operation/version, and saves the external resource ID. If the provider call times out, the worker looks up by provider key or ownership tag before retrying.

## 14. Idempotency Record Retention

Idempotency records do not necessarily need to be kept forever, but deleting them too early can cause late retries to create duplicate side effects. Retention periods should account for:

- How long the platform can retry a request.
- How long an async operation can run or be reconciled.
- The instance/binding lifecycle and the possibility of repeated requests after a platform restart.
- How long the provider retains idempotency keys.
- Organizational audit, billing, and retention policies.

For service instances and bindings, resource records or tombstones generally need to live longer than a typical HTTP cache. Do not delete the idempotency state of a deprovisioned instance if the platform or a worker might still resend requests referencing that instance. Old operation details can be purged per retention rules, but keep enough of a tombstone/unique identity to prevent old IDs from being unintentionally reused.

## 15. Observability and Operations

To investigate retries, logs and metrics should record:

- Operation ID, instance ID, or binding ID.
- Operation type and current state.
- Provider idempotency key in masked form or a safe reference code.
- Request receipt count, worker retry count, and processing duration.
- Lookup/reconciliation outcomes and standardized provider error codes.
- Necessary version/state transitions and worker claim metadata.

Do not log raw request bodies, credentials, secrets, Authorization headers, or provider responses containing sensitive information. Do not use instance ID or binding ID as metric labels if cardinality is high; cardinality can explode. Use counters by operation type/state/error category and logs with correlation IDs for detailed lookups.

Useful alerts include:

- An operation remaining in `UNKNOWN` or `RECONCILIATION_REQUIRED` for too long.
- An abnormal spike in duplicate request rates.
- Provider idempotency conflicts or resource lookup failures.
- Outbox backlog or frequent worker lease expirations.
- One instance having multiple external resources with the same ownership tag.
- Deprovision completed on the provider but the broker has not updated its state.

## 16. Testing Idempotency

Tests must prove that repeated requests do not create duplicate side effects, even under concurrency and timeouts:

1. Send two identical provision requests with the same instance ID; only one resource is created.
2. Send the same instance ID with a different plan or fingerprint; the broker returns a conflict and does not call the provider a second time.
3. Send two concurrent requests to two replicas; the unique constraint allows only one valid operation.
4. Provider creates the resource but the response times out; a retry finds the existing resource by idempotency key/ownership tag.
5. Outbox emits the same event twice; the worker creates only one logical side effect.
6. Worker restarts after provider success but before DB commit; reconciliation records that the external resource already exists.
7. Repeated bind with the same binding ID does not create multiple credentials.
8. A binding ID attached to a different consumer is rejected.
9. Repeated unbind/deprovision does not accidentally delete other resources and records the correct final state.
10. Repeated update does not apply storage increases or create replicas multiple times.
11. Response replay does not expose secrets or return already-revoked credentials.
12. Idempotency record retention expiration does not allow old instance IDs to be reused against policy.

A fake provider should allow simulating timing scenarios: timeout before side effect, timeout after side effect, success followed by lost response, duplicate idempotency key, and resource lookup unavailable. Simply asserting that the controller returns the same status code is insufficient; verify the number of times the provider executes the side effect and the final state in the database.

## 17. Implementation Checklist

- Use `instance_id` and `binding_id` as stable lifecycle identifiers.
- Distinguish operation ID, correlation ID, and provider idempotency key.
- Normalize requests and compare fingerprints based on meaningful business fields.
- Do not put raw secrets into fingerprints, logs, or idempotency records.
- Use unique constraints and handle duplicate-key errors safely on concurrent requests.
- Write the operation and outbox event in the same local transaction.
- Embrace at-least-once message delivery and deduplicate in the worker.
- Send a stable provider idempotency key if the provider supports it.
- After a timeout with an unknown outcome, look up/reconcile before creating a new side effect.
- Persist the external resource ID and state transitions durably.
- Handle conflicts when the same ID has different request content.
- Protect response replay, especially for binding credentials.
- Keep tombstones/idempotency records long enough for retries and the resource lifecycle.
- Have tests for concurrency, timeout after side effect, worker restart, and duplicate events.

Idempotency does not come from a single header or a single `if (exists)` statement. It is a property of the entire workflow: accurately identifying the logical operation, persisting state before side effects, preventing concurrent races, calling the provider with stable keys, reconciling on timeouts, and returning consistent results to the platform. When these layers work together, the service broker can withstand natural network and worker retries without creating duplicate resources, issuing excess credentials, or corrupting the OSB API lifecycle.
