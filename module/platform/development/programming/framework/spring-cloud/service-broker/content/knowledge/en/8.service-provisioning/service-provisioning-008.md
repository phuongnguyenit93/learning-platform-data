# Persisting Provisioning Results and Handling Duplicate Creation Requests for the Same Identifier

In the Open Service Broker API (OSB API), the platform sends a provision request by calling `PUT /v2/service_instances/{instance_id}`. The platform may resend the same request on timeouts, dropped connections, or missed responses even after the broker has started or finished the work. Therefore, the service broker must persist provisioning results durably enough to recognize duplicate requests, return the appropriate status, and avoid creating unintended extra resources.

With `SPRING_CLOUD_SERVICE_BROKER`, this is a core responsibility of the lifecycle management layer. The broker must store the relationship between the OSB identifier, selected service and plan, owning tenant, active operation, and actual backend resource. When a request arrives again with the same identifier, the broker must compare the normalized content against the existing record to decide whether to return the stored result, return the in-progress operation, or report a conflict.

## 1. Why Persist Provisioning Results?

Provisioning can create costly and time-consuming resources, such as databases, clusters, queues, or buckets. A request traverses multiple components: platform, network, gateway, broker, queue, and backend. Connectivity can drop at any point.

A common scenario:

1. The platform sends a request to create instance `orders-db-prod`.
2. The broker calls the backend, and the database is created successfully.
3. The broker saves the result or prepares to return the response.
4. The connection times out before the platform receives the response.
5. The platform resends the same request because it does not know whether the previous attempt succeeded.

If the broker does not persist state and has no mechanism to recognize duplicate requests, the second call might create another database. The result is duplicate resources, higher costs, split data, and the platform not knowing which database is the managed instance.

Persisting provisioning results helps the broker:

- Recognize an instance that has already been requested or already exists.
- Return the stored result without calling the backend again.
- Continue an in-progress operation after the HTTP request ends.
- Detect the same ID with conflicting request contents.
- Reconcile resources when the broker restarts or the backend times out.
- Support update, bind, unbind, and deprovision based on stored ownership.

## 2. Identifiers of a Provision Request

The OSB API uses `instance_id` in the path to identify the service instance. The request body typically contains `service_id`, `plan_id`, context, and parameters. The broker must store the values that affect the provisioning outcome.

Example request:

~~~http
PUT /v2/service_instances/orders-db-prod?accepts_incomplete=true
Content-Type: application/json
~~~

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-postgresql-production",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-commerce",
    "space_guid": "space-production"
  },
  "parameters": {
    "database_name": "orders",
    "storage_gb": 500,
    "backup_retention_days": 14
  }
}
~~~

An internal provision record should attach at least the following data:

| Group | Data | Purpose |
|---|---|---|
| Identification | `instance_id`, `platform_id`, internal ID | Locate the exact instance when the request is resent |
| Ownership | `tenant_id`, platform scope | Verify access permissions and isolate data |
| Service selection | `service_id`, `plan_id` | Know the selected service and plan |
| Request content | fingerprint of the normalized request | Distinguish equivalent retries from conflicting requests |
| State | lifecycle state, operation state | Know whether provisioning is running, succeeded, or failed |
| Backend | provider, region, resource ID | Reconcile and manage the actual resource |
| Historical configuration | plan/profile snapshot, filtered parameters | Manage the instance when the catalog or profile changes |
| Timestamps | created/updated/completed timestamps | Auditing, timeouts, and reconciliation |

`instance_id` is the identifier from the platform. `internal_id` is the broker's or database's own key. `backend_resource_id` is the resource identifier returned by the provider or operator. These three values serve different purposes and should not be used interchangeably.

If the broker serves multiple platforms, the internal key must have a clear scope. For example, if each platform can generate IDs independently, `(platform_id, instance_id)` can serve as the unique key. If the broker's contract requires IDs to be globally unique across the broker, enforce a global unique constraint on `instance_id`. The key requirement is that a request path maps uniquely to one instance within the authenticated caller's scope.

## 3. Data Model for Persisting Results

Instance, operation, and outbox data can be separated into distinct tables. This separation keeps the resource lifecycle from mixing with individual execution histories.

### Service instance

A service instance table might contain:

~~~sql
CREATE TABLE service_instance (
    internal_id UUID PRIMARY KEY,
    platform_id VARCHAR(120) NOT NULL,
    instance_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(120) NOT NULL,
    service_id VARCHAR(120) NOT NULL,
    plan_id VARCHAR(120) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    lifecycle_state VARCHAR(40) NOT NULL,
    backend_provider VARCHAR(120),
    backend_resource_id VARCHAR(255),
    plan_snapshot JSONB NOT NULL,
    normalized_parameters JSONB,
    last_operation_id VARCHAR(120),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    CONSTRAINT uq_instance_platform_id
        UNIQUE (platform_id, instance_id)
);
~~~

This is an illustrative PostgreSQL schema. The unique constraint should be adjusted to match the identifier scope agreed upon by the broker and platforms. `tenant_id` is stored to verify ownership; never infer the tenant solely from the `instance_id` string.

### Operation

Each long-running request or lifecycle change can have an operation record:

~~~sql
CREATE TABLE broker_operation (
    operation_id VARCHAR(120) PRIMARY KEY,
    platform_id VARCHAR(120) NOT NULL,
    instance_id VARCHAR(255) NOT NULL,
    operation_type VARCHAR(40) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    operation_state VARCHAR(40) NOT NULL,
    error_code VARCHAR(120),
    safe_error_description TEXT,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP
);
~~~

An instance can have multiple operations over time: provision, update, deprovision. Do not keep only a `provisioned=true` flag, because that flag cannot explain an in-progress operation, a failed update, or a deprovision that has started.

### Outbox

If the broker uses a queue for asynchronous processing, an outbox event can be saved in the same transaction as the instance and operation:

~~~sql
CREATE TABLE broker_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(255) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL
);
~~~

The outbox prevents the situation where the database records a `PENDING` operation, but the broker dies before publishing the message to the queue. A publisher can read unpublished events and send them safely.

## 4. Fingerprint of the Normalized Request

To know whether a repeated request is equivalent, the broker must compute a fingerprint from business-meaningful data. Do not hash the raw JSON body directly, because key order, whitespace, or equivalent representations may differ.

Example of two objects with identical content but different key order:

~~~json
{ "database_name": "orders", "storage_gb": 500 }
~~~

~~~json
{ "storage_gb": 500, "database_name": "orders" }
~~~

After parsing, validating, and normalizing, the broker builds a command with stable types. The fingerprint can be based on:

- Authenticated platform and tenant scope.
- `instance_id`.
- Operation type, here provision.
- `service_id` and `plan_id`.
- Verified context, including only fields affecting ownership or target.
- Normalized parameters.
- Profile version or target if they change the created resource.

A conceptual expression:

~~~text
normalized_command = validate_and_normalize(request)

request_fingerprint = SHA-256(
    canonical_json(
        platform_id,
        tenant_id,
        instance_id,
        "PROVISION",
        normalized_command
    )
)
~~~

In a real implementation, serialization must be deterministic: field ordering, number formatting, Unicode, and null/default representation must be consistent. Include in the fingerprint only fields that affect the outcome. Do not include request timestamps, trace IDs, or headers that change per retry.

If parameters contain secrets, do not store raw secrets in the fingerprint or logs. Strip secrets from stored data if they are not needed to recreate the resource, or use an HMAC with a securely managed key when equivalence comparison is needed without exposing values. Secrets should be stored separately in a secret manager if the backend actually requires them.

A fingerprint is not proof of authentication. The broker must still authenticate the platform, verify tenant ownership, and check instance permissions on every request.

## 5. Handling Rules When the Same Instance ID Is Resent

After authenticating the caller and normalizing the request, the broker looks up the instance by the defined identifier. There are four main cases:

| Record state | Fingerprint | Handling |
|---|---|---|
| No instance yet | None yet | Create a new instance record and operation |
| Instance exists, provision running | Matches | Return current operation info; do not enqueue a new creation job |
| Instance provisioned successfully | Matches | Return stored result per API contract; do not call backend again |
| ID already exists | Differs | Return conflict error; do not overwrite existing service, plan, or parameters |

### Duplicate Request While Provisioning Is Running

If the prior operation is in `PENDING` or `IN_PROGRESS` state, a duplicate request with the same content should receive the same operation ID or corresponding status. Do not create a new operation just because the platform resent the HTTP request.

This is especially important when the backend takes several minutes to create a database. Multiple retries must not turn into multiple independent jobs.

### Duplicate Request After Provisioning Succeeds

If the instance is already `ACTIVE` and the fingerprint matches the stored record, the broker returns the known result according to the response contract of the deployed OSB API version. The broker does not call backend provisioning again. If the previous response included an operation or dashboard URL that needs to be returned, return only data that remains valid and authorized for disclosure.

### Same ID with Different Content

If `instance_id` is already bound to PostgreSQL plan `production`, but a new request specifies Redis or plan `starter`, this is no longer an equivalent retry. The broker must report a conflict and keep the old record intact. It must not update the service/plan or create another resource under the same ID.

Differences in tenant, platform scope, or parameters must also be checked. The same ID from one platform with context mapping to a different tenant is an ownership conflict, not a reason to transfer the instance to a new tenant.

## 6. Safe Provisioning Flow with Transactions and Outbox

A single database transaction cannot wrap both state persistence and an external cloud provider API call. Therefore, the broker should split work into a durable recording step and a backend execution step.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Spring Cloud Broker
    participant DB as State Store
    participant Q as Outbox Publisher / Queue
    participant W as Provision Worker
    participant R as Backend

    P->>B: PUT service_instances/{instance_id}
    B->>B: Authenticate + validate + fingerprint
    B->>DB: Transaction: insert instance, operation, outbox
    DB-->>B: Commit
    B-->>P: 202 Accepted + operation
    Q->>DB: Read unpublished outbox
    Q->>W: Publish provision command
    W->>DB: Claim operation
    W->>R: Provision with stable idempotency key
    R-->>W: Backend resource ID
    W->>DB: Save resource ID, ACTIVE, operation SUCCEEDED
    P->>B: GET last_operation
    B->>DB: Read operation state
    DB-->>B: SUCCEEDED
    B-->>P: Provision completed
~~~

Steps:

1. Authenticate the platform, identify the tenant, and validate service/plan/parameters.
2. Normalize the command and compute the fingerprint.
3. Open a database transaction.
4. Create the instance record in its initial state, the operation record, and the outbox event.
5. Commit the transaction.
6. Publisher forwards the event to the queue; a worker picks it up and processes it.
7. The worker calls the backend with a stable idempotency key.
8. Save the backend resource ID and update the instance/operation within a transaction.
9. The platform polls operation status via the corresponding OSB endpoint if provisioning is asynchronous.

If the broker supports synchronous processing, still persist a durable record before calling the backend. After the backend finishes, the broker updates the result before returning a success response. When synchronous completion is impossible and the request disallows async operations, the broker must follow OSB API response rules rather than returning an invalid status.

## 7. Preventing Concurrent Requests from Creating Duplicates

Two identical requests can arrive almost simultaneously. If both execute:

1. SELECT instance — sees no record yet.
2. Call backend to create database.
3. INSERT instance.

then both can create two databases before one insert fails with a unique constraint violation.

The solution must rely on database-level synchronization, not merely an `if (instance == null)` check in code.

Common measures:

- Unique constraint on the instance key within the chosen scope.
- Insert-first or upsert with conflict handling.
- Transactions and row locks when operating on an existing record.
- Optimistic locking with a version column for state updates.
- Unique constraint on the idempotency key or operation identity.
- Atomic worker job claiming so one operation is not executed concurrently by multiple workers.

### Insert-First Pattern

A conceptual flow:

~~~text
BEGIN

INSERT instance(
    platform_id,
    instance_id,
    tenant_id,
    request_fingerprint,
    lifecycle_state
)
VALUES (..., 'PROVISIONING')
ON CONFLICT (platform_id, instance_id) DO NOTHING

SELECT instance
WHERE platform_id = ?
  AND instance_id = ?
FOR UPDATE

IF fingerprint matches AND operation is pending:
    return existing operation
ELSE IF fingerprint matches AND instance is active:
    return stored result
ELSE IF fingerprint differs:
    raise conflict

INSERT operation and outbox only for the newly accepted request

COMMIT
~~~

This pseudocode must be implemented so that only the request winning creation rights inserts the provision operation/outbox. The transaction must ensure the losing request reads the committed record and compares fingerprints. Depending on isolation level and specific database, handle transaction retries on serialization failures or deadlocks.

## 8. Idempotency at the Backend

Idempotency at the broker protects creation of the instance record and operation. However, when a worker calls the backend, the backend may also receive duplicate commands due to timeouts or worker restarts.

A difficult scenario:

1. Worker sends create database command.
2. Backend creates it successfully.
3. Backend response is lost.
4. Worker does not know whether the resource was created.
5. Worker retries.

If the backend supports idempotency tokens, the broker should use a stable key tied to the instance and provision attempt. For example:

~~~text
backend_idempotency_key =
    hash(platform_id, instance_id, provision_generation)
~~~

Retries of the same operation must use the same key. Do not generate a new UUID on each backend call, because the backend would treat every retry as a brand-new creation request.

If the backend does not support idempotency keys, the broker can:

- Attach a stable tag/label to the resource on creation, such as `broker-instance-key`.
- Search for the resource by tag before recreating.
- Store an external correlation ID if the backend permits.
- Reconcile resource status after a timeout.
- Limit retries and route indeterminate cases into a reconciliation state.

Without backend idempotency or equivalent lookup capability, it is impossible to strictly guarantee that a timed-out creation command never executed. The broker must model indeterminate states and reconcile before sending a create command again.

## 9. Handling Failure Points and Recovery

The following table describes points where the broker can fail:

| Failure point | Data recorded | Recovery approach |
|---|---|---|
| Before transaction commit | No instance/operation confirmed yet | Platform retries; broker handles as new request |
| After commit, before queue publish | Instance, operation, and outbox saved | Publisher re-reads unpublished outbox records |
| After publish, before worker claim | Outbox sent, operation still pending | Queue redelivery or dispatcher scans pending items |
| Backend created resource, response lost | Broker state lacks backend resource ID | Retry with backend idempotency key or look up resource by tag |
| Worker saved resource ID, crashed before queue ACK | State has result; message may redeliver | Worker reads completed operation and skips recreation |
| Broker saved result, HTTP response lost | Instance is already active | Request retry receives stored result |
| Backend partially created, then errored | Incompletely managed resources may exist | Reconcile, retry missing steps, or compensate |

A resilient system needs a reconciliation job. This job periodically finds operations stuck too long in `PENDING`/`IN_PROGRESS`, `PROVISIONING` instances making no progress, or unverified resources. It can query the backend by external tag, update state, or raise alerts for manual intervention.

Do not automatically delete a resource just because the broker cannot find a backend resource ID in its database. The resource may have been created before the result was saved. Reconcile using correlation IDs or tags before concluding the resource does not exist.

## 10. Instance State and Operation State

Instance and operation represent two distinct aspects:

- **Instance state** describes the resource's lifecycle.
- **Operation state** describes the progress of a specific request.

A reference instance state model:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> ACTIVE
    PROVISIONING --> FAILED
    FAILED --> PROVISIONING: Controlled retry
    ACTIVE --> UPDATING
    UPDATING --> ACTIVE
    UPDATING --> FAILED
    ACTIVE --> DEPROVISIONING
    DEPROVISIONING --> DEPROVISIONED
    DEPROVISIONING --> FAILED
~~~

Operation states can include `PENDING`, `IN_PROGRESS`, `SUCCEEDED`, and `FAILED`. Each retry can continue the same operation or start a new operation depending on defined semantics; this must be recorded explicitly.

Do not use a boolean field like `provisioned` to replace a state machine. For example, `provisioned=false` does not indicate whether the request never arrived, is running, failed, or was already deprovisioned.

### Storing Errors Safely

Failed operations should store a stable error code, error category, timestamp, execution step, and filtered description. Never store stack traces or credentials in OSB responses. Internal logs can reference a trace ID for detailed investigation under proper access control.

## 11. OSB Responses and Last Operation Queries

If provisioning completes synchronously, the broker returns a success response per the OSB API contract. If asynchronous processing is needed, the platform sends `accepts_incomplete=true`; the broker can accept the job and return a response containing an operation token for the platform to poll.

Illustrative asynchronous response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "op-2026-00821"
}
~~~

The platform can call the status endpoint:

~~~http
GET /v2/service_instances/orders-db-prod/last_operation?service_id=svc-postgresql&plan_id=plan-postgresql-production&operation=op-2026-00821
~~~

Illustrative response:

~~~json
{
  "state": "in progress",
  "description": "Creating database on backend"
}
~~~

When complete:

~~~json
{
  "state": "succeeded",
  "description": "Service instance is ready"
}
~~~

Response values and conditions for using `accepts_incomplete` must comply with the OSB API version published by the broker. The broker must store the operation token and state durably enough to be queried after a process restart or after the initial HTTP request has finished.

When receiving a duplicate provision request while an operation is running, the broker should return the existing operation per the contract rather than creating a new token for the same logical job. This lets the platform keep polling the right operation.

## 12. Handling Failures and Controlled Retries

Not every error can be retried:

| Error type | Example | Handling |
|---|---|---|
| Input error | Invalid plan ID, bad parameters | Do not retry; require request fix |
| Permission error | Tenant not permitted to use plan | Do not retry until permissions change |
| Transient error | Backend timeout, rate limit, network disruption | Retry with backoff and limit |
| Resource error | Quota or capacity exhausted | Can retry after capacity changes |
| Indeterminate error | Timeout after backend may have created resource | Reconcile before recreating |
| Configuration error | Storage class does not exist | Stop and require configuration fix |

A retry policy should use exponential backoff, jitter, a maximum attempt count, and an overall deadline. Each attempt must preserve the same idempotency key for the same logical request. Never turn a permanent error into an infinite retry loop.

If provisioning creates part of the resource and then fails, the broker must decide whether to finish completing it, run compensation, or hold it in a state requiring intervention. This decision depends on backend properties and data recoverability.

## 13. When Is Recreation Allowed After Deprovision?

An instance may go through provision and then deprovision. The broker must distinguish an old retried request from a new provision request after the prior resource was reclaimed.

Retain a tombstone or lifecycle history long enough to recognize previously used IDs. The ID reuse policy must be clearly defined per the platform contract:

- If IDs are not reusable, a new request with a deprovisioned ID must be rejected or handled per API rules.
- If the broker allows reuse, it must confirm the old deprovision operation completed, the old resource was verified/deleted, and start a new generation.
- Do not return the old provision result as if the resource were still active.
- Do not allow an old worker to keep creating resources after a new generation has started.

You can store a `provision_generation` or `lifecycle_epoch` that increments with each permitted lifecycle. The backend idempotency key includes the generation to distinguish a new allocation from a retry of an old generation.

## 14. Implementation in Spring Cloud Service Broker

Spring Cloud Service Broker provides abstractions for the service instance lifecycle and OSB API operation responses. The application can place persistence, idempotency, and backend orchestration in its own business layer.

A reference structure:

~~~text
broker/
  instance/
    ServiceInstanceController
    ServiceInstanceService
    ServiceInstanceRepository
    ProvisionRequestFingerprint
  operation/
    BrokerOperation
    OperationRepository
    OperationStatusService
  messaging/
    OutboxEvent
    OutboxPublisher
    ProvisionWorker
  backend/
    ResourceProvisioner
    BackendResourceLookup
  persistence/
    ServiceInstanceEntity
    OperationEntity
    OutboxEntity
~~~

The provision handler should focus on receiving the request and delegating to the business service:

~~~java
public ProvisionResult provision(
        ProvisionCommand command,
        AuthenticatedPlatform platform) {

    NormalizedProvisionRequest normalized =
        requestNormalizer.normalize(command, platform);

    return transactionTemplate.execute(status ->
        provisionCoordinator.acceptOrReplay(normalized)
    );
}
~~~

The coordinator handles new creation or replay:

~~~java
public ProvisionResult acceptOrReplay(
        NormalizedProvisionRequest request) {

    String fingerprint = fingerprintService.calculate(request);

    Optional<ServiceInstance> existing =
        instanceRepository.findByPlatformAndInstanceId(
            request.platformId(),
            request.instanceId()
        );

    if (existing.isPresent()) {
        ServiceInstance instance = existing.get();

        if (!instance.requestFingerprint().equals(fingerprint)) {
            throw new InstanceConflictException(
                "The instance ID is already associated with another request");
        }

        return resultMapper.fromExisting(instance);
    }

    return createPendingInstanceAndOutbox(request, fingerprint);
}
~~~

This is illustrative pseudocode. In a real implementation, querying first and then inserting can hit a race condition. Rely on unique constraints and handle unique/insert conflicts within the transaction to guarantee only one request wins creation rights. Do not call the backend inside a long database transaction; workers process after the request-recording transaction commits.

The worker must check operation state before calling the backend:

~~~java
public void processProvision(String operationId) {
    BrokerOperation operation = operationRepository
        .claimPending(operationId)
        .orElse(null);

    if (operation == null) {
        return;
    }

    ProvisionedResource resource = provisioner.provision(
        operation.resourceSpecification(),
        operation.backendIdempotencyKey()
    );

    transactionTemplate.executeWithoutResult(status -> {
        instanceRepository.markActive(
            operation.instanceId(),
            resource.provider(),
            resource.resourceId()
        );
        operationRepository.markSucceeded(operationId);
    });
}
~~~

Class and method names in the example are suggested designs, not fixed library APIs. `claimPending` must be atomic or use locks/leases to prevent multiple workers from processing the same operation simultaneously. If the worker stops after the backend creates the resource but before saving the result, the next run must use the same backend idempotency key or reconcile the resource before calling create again.

## 15. Securing Stored Provisioning Data

Provisioning records often contain tenant information, service configurations, and backend resources. Apply role-based access control:

- Platforms may query only instances and operations within their authenticated scope.
- Tenants must not use `instance_id` to read another tenant's data.
- Backend credentials are stored in a secret manager or encrypted store; never write them into JSON snapshots.
- Parameters are persisted via an allowlist, stripping secrets or unnecessary data.
- Error descriptions are sanitized before returning to the platform.
- Logs/audits never contain passwords, tokens, private keys, or connection strings with credentials.
- Administrative privileges and reconciliation actions must have an audit trail.

Do not return backend resource IDs or internal metadata in responses unless required by the OSB contract. Provision responses should contain only data the platform is authorized to receive.

## 16. Observability and Reconciliation

The broker must measure duplicate request handling and detect resources with drifted state.

Useful metrics:

- Count of new provisions, replayed requests, and conflicts.
- Count of instances stuck in `PROVISIONING` past deadline.
- Count of pending/in-progress operations and age of the oldest operation.
- Backend timeout rate and retry counts.
- Count of resources found during reconciliation that lack a backend ID in the state store.
- Count of instances whose backend state differs from broker state.
- Duration from receiving the request until the instance becomes active.

Audit records should capture platform ID, tenant ID, instance ID, operation ID, fingerprint or safe reference code, outcome, and timestamp. Do not put entire request parameters into metric labels, as they may contain sensitive data or explode cardinality.

A reconciliation job can:

1. Find overdue operations.
2. Read the associated instance and operation.
3. Look up the backend by resource ID or correlation tag.
4. Compare backend state against the state store.
5. Update the result if clear evidence exists.
6. Route indeterminate cases to a handling queue or alert.
7. Audit every state-repair action.

Reconciliation should not automatically delete resources based on a single failed query. Distinguish an unreachable backend from a resource that genuinely does not exist.

## 17. Testing Result Persistence and Duplicate Requests

The test suite should cover sequential retries, concurrent requests, and crash recovery.

| Case | Scenario | Expected outcome |
|---|---|---|
| First-time provision | Instance ID does not exist yet | Creates one instance record and one operation |
| Retry while running | Same ID and fingerprint, operation pending | Returns existing operation; does not create a new job |
| Retry after success | Same ID and fingerprint, instance active | Returns stored result; does not call backend |
| Same ID, different service | New request changes service ID | Conflict; keeps old record |
| Same ID, different plan | New request changes plan ID | Conflict; does not provision a second time |
| Same ID, different parameters | New request changes meaningful configuration | Conflict based on fingerprint |
| Different tenant | Same ID string, but caller lacks ownership | Does not leak or access another instance |
| Two concurrent requests | Same platform/ID/fingerprint | Only one creates new; the other replays |
| Two concurrent requests, different fingerprint | Same ID, different payload | One request wins; the other conflicts |
| Commit before publish | Broker dies after transaction | Outbox publisher redelivers event |
| Backend succeeds, response lost | Worker times out after create | Retry/reconcile does not create duplicate resource |
| Worker receives message twice | Queue redelivery | Backend creates no extra resource |
| Profile changes | New config deployed while old job waits | Worker uses saved snapshot |
| Deprovision in progress | Duplicate provision request arrives | Applies state policy; does not create parallel resource |
| Reuse after deprovision | ID reused per policy | New generation and new backend key |
| Permanent error | Invalid parameters | Does not retry backend |

Run integration tests against a real database or Testcontainers to verify unique constraints and transactions under concurrent load. Mocks alone cannot prove storage-layer race conditions are prevented. For the backend, use a stub adapter capable of creating a resource and then dropping the response to test recovery.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking instance with only a SELECT query | Two concurrent requests can both create resources | Unique constraint and insert-first |
| Calling backend before saving the request | Broker crash can lose track of created resources | Persist operation before executing |
| Creating a new operation on every retry | Multiple workers provision the same instance simultaneously | Fingerprint and replay existing operation |
| Storing only `provisioned=true` | Cannot tell pending, failed, or deprovisioning states | State machine and operation history |
| Using a new UUID per backend retry | Backend treats retries as new resources | Stable backend idempotency key |
| Treating timeout as backend not having run | Creates duplicate resources after retry | Reconcile using idempotency key/tag |
| Overwriting plan when same ID arrives with different content | Loses ownership and configuration history | Conflict when fingerprint differs |
| Storing secrets in parameters snapshot | Credentials leak via database/logs | Secret manager and redaction |
| Missing outbox | Pending operation, but job is lost | Transactional outbox |
| Not reconciling hung operations | Instances can remain stuck in provisioning forever | Reconciliation and alerts |
| Deleting tombstones too early | Old requests may be mistaken for new provisions | Retention and generation policy |

## 19. Key Principles to Remember

A provision request may be sent multiple times, yet one logical request must produce only one managed resource result. The broker achieves this by storing the request's identifier and fingerprint, persisting the operation durably before calling the backend, controlling concurrency with transactions/unique constraints, and using backend idempotency.

When building with Spring Cloud Service Broker, uphold these principles:

- Platform, tenant, and instance identifiers must be verified before lookup.
- Store service ID, plan ID, request fingerprint, ownership, lifecycle state, and backend resource ID.
- Normalize the request before computing its fingerprint.
- Same ID and same content replays the existing operation or stored result.
- Same ID with differing content or ownership reports a conflict.
- Use transactions with an outbox so asynchronous work is never lost.
- Use unique constraints and claiming mechanisms to prevent concurrent request/worker races.
- Use backend idempotency keys or reconciliation tags to handle indeterminate timeouts.
- Retain operation history, configuration snapshots, and tombstones per lifecycle policy.
- Never store or expose secrets in provisioning results.

When these rules are applied consistently, the platform can safely retry after timeouts, the broker can recover after restarts, and the backend will not create duplicate resources simply because a response was lost.
