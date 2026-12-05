# Idempotency for Provisioning, Binding, and Revocation

In the **SPRING_CLOUD_SERVICE_BROKER** module, the service broker receives requests from the platform to provision service instances, create bindings for applications, and revoke resources when they are no longer in use. In a distributed environment, the platform, gateway, broker, or provider can time out after a side effect has already occurred. Not knowing whether the request succeeded, the client resends it. If the broker executes the entire operation again, the system can create duplicate databases, create multiple accounts for the same binding, or accidentally delete resources that are still in use.

**Idempotency** is the ability to receive the same request multiple times such that the final state and business impact are equivalent to executing the request once. This is a critical requirement for Open Service Broker API (OSB API) lifecycle endpoints, especially provision, bind, unbind, and deprovision.

Idempotency does not mean the broker ignores every repeated request. The broker must distinguish retries of the same intent from new requests reusing the same identifier with different content. This lesson explains how to use instance IDs and binding IDs as resource identifiers, store request traces, protect provider-side side effects, handle asynchronous operations, and implement these mechanisms in Spring Cloud Service Broker.

## 1. Why Does a Service Broker Need Idempotency?

HTTP requests can be resent for many reasons:

- The platform does not receive a response before timing out.
- A load balancer closes the connection while the broker continues processing.
- The broker restarts after the provider has created the resource but before writing the result to the database.
- A worker receives a message again due to at-least-once queue delivery.
- The platform retries after a network error without knowing whether the previous request reached the broker.
- An operator or controller resends the same operation when the displayed state has not updated yet.

For example, the platform sends a PUT provision for a PostgreSQL instance. The provider creates the database successfully, but the broker loses connection before receiving the response. The platform resends the request. If the broker calls the provider to create the database again without checking state, two databases can end up existing for the same service instance, or an orphaned resource unmanaged by the broker may remain.

Similarly, during bind, the provider creates a user and password, but the response is lost. A retry must not create another new user or rotate the password, which would cause applications using the old credentials to lose connectivity.

Idempotency lets the broker turn retries into a consistent outcome. It reduces duplicate resources, avoids repeated side effects, and enables the system to recover from failures without assuming the network is always reliable.

## 2. Idempotency in the OSB API Contract

The OSB API uses platform-supplied resource identifiers in the URL:

| Operation | HTTP Method and Resource | Stable Identifier |
|---|---|---|
| Provision service instance | PUT /v2/service_instances/{instance_id} | instance_id |
| Deprovision service instance | DELETE /v2/service_instances/{instance_id} | instance_id |
| Create service binding | PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id} | instance_id + binding_id |
| Delete service binding | DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id} | instance_id + binding_id |
| Poll operation | GET /v2/service_instances/{instance_id}/last_operation | instance_id + operation if provided |

These IDs represent resources within the platform scope. The platform preserves the instance ID when retrying provision or deprovision and preserves the binding ID when retrying bind or unbind. The broker should use those identifiers as business keys.

You must distinguish between:

- **Resource ID:** the instance or binding identifier that persists across multiple requests.
- **Request fingerprint:** a digest of the meaningful content of a request, used to recognize the same intent or detect conflicts.
- **Operation token:** the identifier of an asynchronous execution for the platform to poll.
- **Provider resource ID:** the identifier of the actual database, user, key, or resource on the provider.
- **Correlation ID:** the identifier used to link logs and traces.

These values can be linked in the database, but they should not be used interchangeably. One instance can have multiple operations and multiple bindings; each binding may also create one or more provider-side objects depending on broker design.

The OSB API uses PUT and DELETE for lifecycle operations with idempotent-friendly semantics. However, merely using the right HTTP method does not automatically make the implementation idempotent. The broker must ensure the database transactions, provider adapters, workers, and secret store all obey this rule together.

## 3. Idempotent Provisioning by `instance_id`

When receiving a PUT provision, the broker needs to check the instance ID before creating a new resource.

A typical workflow:

1. Authenticate the platform client and validate the OSB API version.
2. Parse the request and validate service ID, plan ID, context, and parameters.
3. Look up the service instance by instance ID.
4. If it does not exist yet, create a reservation record in `PROVISIONING` state.
5. Record the request fingerprint and operation if asynchronous processing is needed.
6. Call the provider with a stable idempotency key or external resource name.
7. Persist the provider resource ID and confirmed state.
8. Return the response according to the operation state and OSB API contract.

If the instance already exists and the repeated request carries the same intent, the broker returns a result appropriate for the current state per the OSB API response contract. Do not create additional resources. If the instance ID was already used for another request with an incompatible service, plan, or configuration, the broker must detect a conflict rather than overwriting the old record.

Example request:

~~~http
PUT /v2/service_instances/instance-7f3a?accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "context": {
    "platform": "kubernetes",
    "namespace": "payments"
  },
  "parameters": {
    "storage_gb": 100,
    "backup_enabled": true
  }
}
~~~

The broker can persist the normalized provision intent:

~~~json
{
  "instance_id": "instance-7f3a",
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "request_fingerprint": "sha256:...",
  "lifecycle_state": "PROVISIONING"
}
~~~

The fingerprint in the example is an illustrative value only. Do not write raw secret data into fingerprints or logs.

### 3.1. Same ID, Same Content

If the retry request has the same instance ID and the same meaningful content, the broker must continue or return the result of the already-accepted provision. Depending on state:

- Instance is `PROVISIONING`: return appropriate async info and the tracked operation, if the workflow is asynchronous.
- Instance is `ACTIVE`: return a success response per OSB API semantics; do not create a second resource.
- Instance is `FAILED`: apply the defined retry or recovery policy; do not blindly create a new resource before reconciling with the provider.
- Instance is `DEPROVISIONING`: reject or serialize the new provision per policy; do not let two opposing lifecycle operations run simultaneously.

### 3.2. Same ID, Different Content

If the instance ID is the same but the request has a different plan ID or parameters from the stored intent, the broker must return an appropriate conflict. A request with different content must not be treated as a retry simply because the URL matches.

For example, an instance was created with the standard plan and 100 GB storage. A new request with the same instance ID asking for the enterprise plan is not a retry of the old provision; it is a service modification request and must go through the update endpoint under the corresponding policy.

## 4. Idempotent Binding Creation by `instance_id` and `binding_id`

A binding's business key is the pair of instance ID and binding ID. The same binding ID across two different service instances represents two distinct relationships, whereas the same pair of IDs must always reference one specific binding.

When receiving a PUT binding, the broker should:

1. Verify that the instance exists and is ready.
2. Verify that the service offering is bindable and the caller has permission to bind.
3. Look up the binding by the instance ID and binding ID pair.
4. If absent, create a `PENDING`/`CREATING` reservation protected by a unique constraint.
5. Determine the permission profile and credential mode.
6. Create the principal, key, or ACL on the provider using a stable name or idempotency key.
7. Save the principal ID and secret reference.
8. Transition the binding to `ACTIVE` and return credentials.
9. If the same request is retried, return the existing binding according to response rules and secret retrieval capabilities.

Example request:

~~~http
PUT /v2/service_instances/instance-7f3a/service_bindings/binding-billing
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "bind_resource": {
    "app_guid": "app-billing"
  },
  "parameters": {
    "role": "read_write"
  }
}
~~~

If the provider created user `billing_binding` but the broker lost connection before saving the binding record, a retry must locate that principal by external name or idempotency key. Creating a different user on each retry leaves orphaned principals and can issue multiple credentials for the same consumer.

### 4.1. Returning Credentials Consistently

A binding response may contain a username, password, hostname, port, database, or certificate. If the first response is lost, the platform may retry create binding and needs to receive credentials corresponding to the created binding.

Many providers do not allow reading back a password after creating a user. Therefore, the broker must store secrets safely in a secret manager or encrypted store, linked via a credential reference to the binding record. Do not log credentials or store plaintext passwords in the binding table.

If the broker cannot recover credentials, it must have a clearly defined recovery workflow, such as controlled credential rotation and updating the secret reference. Do not silently create a new principal while leaving the old credentials unrevoked.

## 5. Idempotent Unbinding by Binding ID

Unbind uses DELETE on the binding resource. Unbind retries must not create new side effects or affect other bindings.

A safe flow:

1. Authenticate the caller and check permissions on the instance/binding.
2. Look up the binding by instance ID and binding ID.
3. If the binding is already `REVOKED` or no longer exists, return a result conforming to OSB API semantics.
4. If `ACTIVE`, transition to `REVOKING` to prevent concurrent issuance or operations.
5. Revoke the principal, key, certificate, or ACL per credential mode.
6. Invalidate the secret reference or secret access permissions.
7. Save the `REVOKED` state and provider result.
8. Return a success response per the endpoint contract.

For example, if a binding has already been revoked but the platform retries DELETE due to a lost response, the broker must not call the provider to delete another principal or decrement a shared credential's reference count a second time.

### 5.1. Dedicated Accounts

For dedicated credentials, the broker can revoke the exact principal attached to the binding. Repeating the revoke operation must be safe: if the principal is already deleted, the adapter can confirm the absent state as the desired outcome, provided it verifies that the principal belongs to that binding.

### 5.2. Shared Credentials

For shared credentials, the broker must check remaining bindings referencing that principal. Unbind retries must not decrement the reference count multiple times. Store a single revoke state for the binding and perform reference-count updates within a conditional transaction.

Only revoke the shared principal when no active bindings remain and policy allows. Deleting one binding must not disrupt other consumers using the same credential.

## 6. Idempotent Deprovisioning by `instance_id`

Deprovision is the operation that tears down a service instance. The platform may send DELETE multiple times due to timeouts or controller retries.

The broker should retain a tombstone or minimal lifecycle record during processing so it can recognize repeated requests and return consistent results.

A flow:

1. Authenticate the platform and check permissions on the instance.
2. Look up the instance by ID.
3. If already `DEPROVISIONED`, handle the repeated request per the response contract; do not call the provider to delete again unnecessarily.
4. If not yet deleted, mark as `DEPROVISIONING` and create an operation if async.
5. Revoke or check remaining bindings according to broker and platform policy.
6. Call the provider to delete the exact associated resource.
7. Verify that the resource is absent or released.
8. Mark as `DEPROVISIONED`, persist the tombstone and operation result.
9. Clean up metadata after an appropriate retention period.

If the provider deleted the database but the broker crashed before updating state, a retry must look up by resource ID or external name to confirm the resource is gone. If the resource no longer exists, the broker can complete the deprovision state without attempting to create or delete another resource.

Do not immediately delete the entire instance record at the start of DELETE if the broker still needs data to recover the operation or answer `last_operation`. The tombstone needs to retain the identifier, sanitized provider reference, state, and deprovision timestamp according to the retention policy.

## 7. Request Fingerprinting and Content Comparison

The resource ID identifies the resource, but the broker also needs to determine whether two requests with the same ID share the same intent. A request fingerprint helps with that.

A fingerprint can be built from meaningful fields:

- Operation type: provision, bind, unbind, or deprovision.
- Instance ID and binding ID if present.
- Service ID and plan ID.
- Parameters after normalization.
- Context affecting ownership or routing.
- Certain version/previous values depending on request semantics.

Do not include fields that change across transmissions without altering intent, such as request timestamp, trace ID, or correlation headers. Including those values will cause retries of the same request to yield different fingerprints.

### 7.1. Canonicalization Before Hashing

JSON objects can have different key ordering while carrying the same data. Before hashing, the broker should normalize:

1. Parse JSON into a data structure.
2. Normalize key ordering according to a stable rule.
3. Normalize numbers and data types per the schema.
4. Apply defaults only when explicitly specified by the business contract.
5. Distinguish absent, `null`, and empty when they carry different meanings.
6. Strip fields not belonging to business intent.
7. Serialize into a canonical representation.
8. Compute the hash with an appropriate algorithm.

For example, the following two JSON payloads can carry the same meaning:

~~~json
{
  "storage_gb": 100,
  "backup_enabled": true
}
~~~

~~~json
{
  "backup_enabled": true,
  "storage_gb": 100
}
~~~

Merely hashing raw JSON strings can yield different hashes due to key ordering. Canonicalization enables recognizing identical logical content.

Do not automatically treat absent and `null` as equivalent. For update parameters, absent may mean keep unchanged, whereas `null` may be invalid or mean clear the configuration. The fingerprint must accurately reflect operation semantics.

### 7.2. Do Not Use Hashing as a Security Proof

A fingerprint is a comparison tool, not an authentication mechanism. The caller must still be authenticated and authorized. If a request contains secrets, avoid writing raw fingerprint inputs or secrets to logs. You can use HMAC or hash over data with sensitive values stripped/masked, depending on comparison requirements.

## 8. Guaranteeing Idempotency in the Database

Checking "if not exists then insert" using two separate statements is unsafe under concurrent requests:

~~~text
Request A: SELECT -> no instance
Request B: SELECT -> no instance
Request A: INSERT
Request B: INSERT
~~~

Both requests see no data and both create a reservation. Database constraints and transactions must be used to protect the invariant.

Commonly needed constraints:

| Table | Suggested Unique Key | Purpose |
|---|---|---|
| service_instance | instance_id | One instance ID has only one record |
| service_binding | instance_id + binding_id | One binding within an instance has only one record |
| operation | operation_token | Unique operation tokens |
| operation | instance_id + active-operation policy | Control concurrent operations per instance |
| provider_resource | provider + external_resource_key | Prevent linking the same provider resource multiple times |
| outbox | event_id or aggregate_id + sequence | Prevent duplicate event emission per invariant |

Illustrative SQL schema example:

~~~sql
CREATE TABLE service_instance (
    instance_id VARCHAR(128) PRIMARY KEY,
    service_id VARCHAR(128) NOT NULL,
    plan_id VARCHAR(128) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE service_binding (
    instance_id VARCHAR(128) NOT NULL,
    binding_id VARCHAR(128) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    principal_id VARCHAR(256),
    credential_ref VARCHAR(512),
    status VARCHAR(32) NOT NULL,
    PRIMARY KEY (instance_id, binding_id)
);
~~~

This is an abbreviated structural example. A production schema requires foreign keys, indexes, timestamps, an encryption strategy, and proper migrations.

When two requests race to insert the same key, one transaction wins. The other request re-reads the existing record and compares the fingerprint and state. If the intent matches, return the existing result; if it differs, return a conflict per policy.

Optimistic locking with a version column or conditional update statements prevents two workers from transitioning state from a stale version simultaneously. For long-running provider operations, time-bounded leases/locks allow another worker to take over if the previous worker dies.

## 9. Idempotency in the Provider Adapter

The broker database only controls internal state. Real side effects happen at the provider: creating databases, users, keys, queues, buckets, or deleting resources. Therefore, the adapter also needs idempotency.

Techniques you can use:

- Pass an idempotency key if the provider API supports it.
- Use a stable external resource name derived from the instance ID or binding ID.
- Attach tags/labels containing the broker instance ID and binding ID to the provider resource.
- Look up the resource by external key before creating it.
- After a timeout, query provider status before sending another creation command.
- On delete, confirm the resource is absent before considering the operation complete.
- Save the provider request ID to query provider-side operation status.

Example of stable resource names:

~~~text
broker-pg-instance-7f3a
broker-pg-instance-7f3a-binding-billing
~~~

Actual names must obey provider character limits, uniqueness constraints, and naming rules. Do not embed tenant secrets or sensitive data in resource names.

If the provider lacks an idempotency key, the broker can use an external name and reconciliation. However, you must handle the case where the provider created the resource successfully but the response was lost: the adapter locates the resource by name/label, verifies ownership, and continues saving the mapping. Never conclude from a timeout alone that the provider did nothing.

## 10. Transactional Outbox and Worker Retries

For asynchronous operations, the broker typically needs to write the operation to the database and send a message to a worker. These two actions can fail independently.

The transactional outbox closes this gap by writing the operation and the event in the same transaction:

~~~mermaid
flowchart TD
    A["Receive OSB request"] --> B["Database transaction"]
    B --> C["Reserve instance or binding"]
    B --> D["Insert operation"]
    B --> E["Insert outbox event"]
    C --> F["Commit"]
    D --> F
    E --> F
    F --> G["Outbox publisher"]
    G --> H["Queue"]
    H --> I["Worker"]
    I --> J["Idempotent provider adapter"]
    J --> K["Persist result and operation state"]
~~~

The publisher can emit an event multiple times if it does not receive an acknowledgment. The worker must check the operation state and execute side effects with an idempotency key. If the operation is already terminal, the worker must not re-run the old effect.

Do not hold a database transaction open for the duration of a provider call. The worker should:

1. Claim the operation with a lease or compare-and-set.
2. Check state and attempt number.
3. Call the provider outside any transaction.
4. Verify the provider result.
5. Open a new transaction to update the resource mapping, operation state, and next outbox event.
6. Ack the message after commit.

If the worker crashes after provider success but before database commit, the next worker must query the provider by external key or provider request ID to confirm the outcome before retrying.

## 11. Idempotency with Asynchronous Operations

A request may return HTTP 202 and an operation token. When the platform retries the initial request, the broker must decide whether to continue the existing operation or create a new operation.

Suggested rules:

| Current State | Retry Request with Same Content | Behavior |
|---|---|---|
| ACCEPTED / QUEUED | Same resource ID and fingerprint | Return the existing operation |
| RUNNING | Same resource ID and fingerprint | Do not spawn a second worker or provider call |
| SUCCEEDED | Same resource ID and fingerprint | Return the completed result per the OSB contract |
| FAILED | Same fingerprint | Perform retry/recovery per policy; do not blindly create a new resource |
| Another operation running | Request with different content | Conflict or serialize |
| Old operation terminal, valid new request | New intent on appropriate endpoint | Create a new operation with a new token |

The operation token identifies a single execution; it does not replace the instance ID or binding ID. An instance can have multiple operations over time, but only operations permitted by the state machine may proceed.

The `last_operation` endpoint is a read-only GET. Polling repeatedly must never increment attempt counts, enqueue new jobs, or call the provider. The response should be built from the operation store updated by the worker.

## 12. State Machines Prevent Repeated Side Effects

Every resource should have a clear state machine. Instance example:

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> ACTIVE
    PROVISIONING --> FAILED
    ACTIVE --> UPDATING
    UPDATING --> ACTIVE
    UPDATING --> FAILED
    ACTIVE --> DEPROVISIONING
    FAILED --> PROVISIONING: recovery per policy
    DEPROVISIONING --> DEPROVISIONED
    DEPROVISIONING --> FAILED
    DEPROVISIONED --> [*]
~~~

Bindings can use their own states:

~~~mermaid
stateDiagram-v2
    [*] --> CREATING
    CREATING --> ACTIVE
    CREATING --> FAILED
    ACTIVE --> REVOKING
    REVOKING --> REVOKED
    REVOKING --> FAILED
    REVOKED --> [*]
~~~

State transitions need guards:

- Create a binding only when the instance is `ACTIVE`.
- Do not deprovision concurrently with a running update unless policy permits.
- Do not transition the instance to `ACTIVE` before the provider confirms the operation succeeded.
- Do not transition a binding to `REVOKED` if the credentials still have access.
- Do not allow workers to retry an operation that is already terminal.
- During recovery, check provider state before repeating side effects.

The state machine is the business protection layer. Database constraints protect uniqueness; provider idempotency protects side effects; all three must work together.

## 13. Handling Conflicts and Errors on Repeated Requests

Not every repeated request is a valid retry. The broker needs to distinguish at least three situations:

1. **Same-intent retry:** same resource ID, operation, and meaningful content. Continue or return the existing result.
2. **Conflicting request:** same resource ID, but service, plan, or parameters are incompatible with the existing record. Return an appropriate conflict.
3. **Stale request:** caller sends outdated previous state or context while the instance has already been updated. Check version and policy before processing.

An error response should be clear enough for the platform or operator to see where the conflict lies without exposing sensitive data. Do not turn every duplicate into an HTTP 500. Specific status codes must follow the endpoint and OSB API version.

Example error body:

~~~json
{
  "description": "The supplied instance identifier is already associated with a different service plan."
}
~~~

For retryable requests, the broker needs to distinguish transient errors like provider timeouts from permanent errors like a non-existent plan or an unauthorized caller. Retrying permanent errors indefinitely generates load and leaves operations stuck.

## 14. Spring Cloud Service Broker: Organizing Idempotency Across Layers

Spring Cloud Open Service Broker provides abstractions for handling OSB requests. Idempotency should be implemented in the application/domain layer and repository/provider adapters, rather than relying solely on controllers.

A division of responsibilities:

| Component | Idempotency Responsibility |
|---|---|
| OSB request handler | Parse request, authenticate, route to the right use case |
| Request normalizer | Canonicalize parameters/context and generate fingerprint |
| Lifecycle coordinator | Check state, classify retries vs. conflicts |
| Instance repository | Unique instance ID, optimistic locking |
| Binding repository | Unique instance ID + binding ID |
| Operation repository | Persist operation token, state, and request fingerprint |
| Outbox publisher | Emit retryable events |
| Worker | Claim operations and avoid executing side effects for terminal states |
| Provider adapter | Idempotency keys, external names, and reconciliation |
| Secret store adapter | Store/retrieve credentials consistently for bindings |

Provision pseudocode:

~~~java
public ProvisionResult provision(ProvisionCommand command) {
    String fingerprint = fingerprintService.forProvision(command);

    InstanceReservation reservation =
        instanceRepository.reserveIfAbsent(
            command.instanceId(),
            command.serviceId(),
            command.planId(),
            fingerprint
        );

    if (reservation.isExisting()) {
        if (!reservation.fingerprint().equals(fingerprint)) {
            throw new InstanceRequestConflictException(command.instanceId());
        }

        return provisionResultForExisting(reservation);
    }

    Operation operation = operationService.createProvision(reservation);
    outboxService.appendProvisionRequested(operation, reservation);

    return ProvisionResult.accepted(operation.publicToken());
}
~~~

This pseudocode illustrates the idea; exact request/response types and extension points depend on the Spring Cloud Open Service Broker version. Reserving must be protected by a unique constraint and transaction, not just a `SELECT` before `INSERT`.

Binding pseudocode:

~~~java
public BindingResult bind(BindCommand command) {
    String fingerprint = fingerprintService.forBinding(command);

    BindingReservation reservation =
        bindingRepository.reserveIfAbsent(
            command.instanceId(),
            command.bindingId(),
            fingerprint
        );

    if (reservation.isExisting()) {
        if (!reservation.fingerprint().equals(fingerprint)) {
            throw new BindingRequestConflictException(command.bindingId());
        }

        return bindingResultForExisting(reservation);
    }

    ProvisionedCredential credential =
        credentialProvisioner.provisionIdempotently(command);

    return bindingCoordinator.activate(reservation, credential);
}
~~~

The provider adapter needs a stable idempotency key based on resource identity. If the broker creates credentials before persisting the binding, recovery must be able to look up or revoke the created principal. For shared credentials, reference counts must be updated atomically with binding state.

## 15. Failure Scenarios and Recovery Patterns

### 15.1. Provider Creates Database but Broker Times Out

- The broker already reserved the instance ID and saved the fingerprint.
- The provider creates the database successfully.
- The broker loses connection before receiving the response.
- The platform retries PUT with the same instance ID.
- The broker finds the existing reservation and does not create a second reservation.
- The adapter looks up the resource by external name or provider request ID.
- The broker confirms the resource exists, saves the provider resource ID, and continues the operation.

### 15.2. Binding Creates User but Response Is Lost

- The broker creates the principal attached to the binding ID.
- The secret is saved in the vault and the binding record is activated.
- The response is lost on the way back to the platform.
- The platform retries PUT with the same binding ID.
- The broker finds the `ACTIVE` binding with the matching fingerprint.
- The broker returns credentials from the stored secret reference; it does not create a new user.

### 15.3. Unbind Retry Decrements Shared Reference Count Twice

- Two bindings share one shared principal.
- Unbinding binding A transitions state from `ACTIVE` to `REVOKING`.
- The transaction decrements the reference count only when that transition commits for the first time.
- A DELETE retry sees the binding is already `REVOKED` and does not decrement again.
- The principal remains intact because binding B is still active.

### 15.4. Provider Deprovision Succeeds but Broker Crashes

- The broker marks the instance `DEPROVISIONING` and persists the operation.
- The provider deletes the database.
- The broker crashes before updating to `DEPROVISIONED`.
- A worker is reassigned the operation.
- The adapter verifies the external resource is absent.
- The broker records the operation as succeeded and keeps a tombstone per retention policy.

These scenarios demonstrate that idempotency must be designed across the entire chain, not just at the HTTP endpoint.

## 16. Testing Idempotency

Tests should run sequentially, concurrently, and with failure injection.

| Test Group | Case | Expected Outcome |
|---|---|---|
| Provision retry | PUT same instance ID and payload twice | One instance/provider resource |
| Provision conflict | Same instance ID but different plan | Conflict, no overwrite |
| Concurrent provision | Two concurrent requests with same ID | One reservation wins |
| Bind retry | PUT same instance ID + binding ID | One binding/principal |
| Bind conflict | Same binding ID but different parameters | Conflict |
| Concurrent bind | Two concurrent requests with same binding ID | Does not create two credentials |
| Unbind retry | DELETE same binding multiple times | Revoked once in business terms |
| Shared reference | Repeated unbind of same binding | Reference count decremented only once |
| Deprovision retry | DELETE instance after already deleted | No erroneous side effects |
| Provider timeout | Provider succeeds but response is lost | Reconciliation finds existing resource |
| Worker redelivery | Queue delivers message multiple times | One business outcome |
| Broker restart | Restart between provider side effect and DB commit | Operation recovers cleanly |
| Async polling | Repeated GET last_operation | Read-only state, no job emitted |
| Secret recovery | Bind retry after lost response | Returns same credentials or recovers per policy |
| Version conflict | Optimistic lock detects stale record | Does not overwrite newer state |

An important test is running multiple concurrent requests with the same resource ID and verifying the mock provider receives only one create command. A crash-recovery test should simulate the provider creating the resource before the broker records the result, then restart/retry and confirm the broker recovers the exact provider resource ID.

Failure injection can simulate timeouts after provider success, database write errors, worker restarts, and queue redelivery. Tests must verify the actual resource count on the provider, not just the record count in the broker database.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking existence with SELECT then INSERT | Two concurrent requests create duplicates | Unique constraints and transactions |
| Using instance ID as operation token | Cannot distinguish multiple operations | Separate resource ID and operation token |
| Same binding ID creating a new user on each retry | Orphaned principals, inconsistent credentials | Reservations and provider idempotency |
| Hashing raw JSON | Different key order yields different fingerprints | Canonicalize before hashing |
| Treating absent and `null` the same | Incorrect configuration updates | Define explicit semantics |
| Returning success before provider side effect finishes | Platform thinks resource is ready | Confirm only from verified state |
| Publishing to queue after commit without outbox | Orphaned operation if publish fails | Transactional outbox |
| Worker not checking terminal state | Side effect re-runs on redelivery | State guards and idempotency keys |
| Deleting binding record before revoking at provider | Credentials remain active while broker loses track | Controlled revocation and tombstones |
| Decrementing shared reference count on every DELETE | Principal deleted while other consumers still use it | Decrement only on the first state transition |
| Not reconciling with provider | Orphaned resources after crashes | Periodic reconciliation |

## 18. Implementation Checklist

Before releasing the broker, verify:

- [ ] Instance ID and binding ID are used as stable resource identities.
- [ ] Same resource ID and same request intent do not create duplicate side effects.
- [ ] Same resource ID with different payload is detected as a conflict.
- [ ] Request fingerprints are generated from canonicalized data.
- [ ] Absent, `null`, empty, and default have explicit semantics.
- [ ] Database has unique constraints for instances and bindings.
- [ ] Reservations and operations are written within appropriate transactions.
- [ ] Provider adapter uses idempotency keys, external names, or reconciliation.
- [ ] Binding retries can recover credentials safely.
- [ ] Unbind retries do not revoke the wrong principal or decrement reference counts multiple times.
- [ ] Deprovision retries handle already-absent resources.
- [ ] Async operations have tokens, durable state, and safe worker retries.
- [ ] Transactional outbox or an equivalent mechanism prevents lost jobs.
- [ ] Optimistic locking/leases prevent two workers from processing the same resource concurrently.
- [ ] Terminal states are not altered by late retries.
- [ ] Tombstones and retention allow recovery after deletion.
- [ ] Auditing and correlation IDs exist without logging secrets.
- [ ] Concurrency, integration, and failure-injection tests exist.

Idempotency is a cross-cutting property of the service broker lifecycle. Resource IDs identify the same resource; fingerprints distinguish retries from conflicting requests; database constraints protect uniqueness; provider adapters and workers prevent repeated side effects; and the operation store and outbox enable crash recovery. When provisioning, binding, unbinding, and deprovisioning all follow these principles, Spring Cloud Service Broker can handle retries and network errors while keeping state consistent across the platform, broker, and provider.
