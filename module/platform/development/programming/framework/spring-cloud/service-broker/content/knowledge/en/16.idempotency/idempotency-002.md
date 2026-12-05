# Same Identifier and Same Parameters vs. Same Identifier with Different Parameters

## Objectives and Context

In a service broker, a platform may resend a request due to timeouts, dropped connections, or missing responses. Workers may also receive the same message multiple times because queues use at-least-once message delivery. If the broker creates a new resource every time it receives a request, a single retry can produce duplicate databases, users, volumes, or bindings.

Idempotency enables the broker to handle repeated calls safely. However, comparing identifiers alone is not enough. The same instance ID can be resent with the exact same parameter set, or with a different parameter set. These two cases carry different meanings:

- **Same identifier, same parameters:** usually a resent request. The broker should recognize the existing execution, return the existing result or current operation, and not repeat the side effect.
- **Same identifier, different parameters:** the request is attempting to reuse an identifier for different content. The broker must detect the conflict and handle it according to the operation's contract, rather than silently treating it as a valid retry.

This lesson belongs to the Idempotency chapter of the Spring Cloud Service Broker module. It covers how to determine request identity, normalize and fingerprint parameters, store processing results, handle concurrent requests, and coordinate idempotency across the API, database, queue, and backend.

After this lesson, you will be able to:

- Distinguish valid retries from conflicting requests.
- Build request identity and fingerprints for provision, update, bind, and deprovision.
- Canonicalize JSON for stable parameter comparison.
- Persist idempotency records and operations in the database.
- Use unique constraints and atomic claims to handle concurrent requests.
- Ensure backend side effects are not duplicated when workers retry.
- Return consistent responses when requests are identical or different.

## 1. Two Cases with the Same Identifier

Suppose the platform sends a request to create a service instance with:

~~~http
PUT /v2/service_instances/instance-100?accepts_incomplete=true
X-Broker-API-Version: <supported-version>
Content-Type: application/json
~~~

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "organization_guid": "org-10",
  "space_guid": "space-20",
  "parameters": {
    "storage_gb": 100,
    "region": "ap-southeast-1",
    "backup_enabled": true
  }
}
~~~

Moments later, because the first response was lost, the platform resends the request with the same instance ID and the same content.

**Same identity + same parameters**

The broker recognizes that this is the same request in business terms. If the operation is in progress, the broker returns the current status/operation per the OSB API contract. If the instance is already READY, the broker does not create a second database.

Another case: the platform resends the same instance ID but changes `storage_gb` to 300:

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "organization_guid": "org-10",
  "space_guid": "space-20",
  "parameters": {
    "storage_gb": 300,
    "region": "ap-southeast-1",
    "backup_enabled": true
  }
}
~~~

**Same identity + different parameters**

This is no longer an identical copy of the previous request. If the broker returns success as if the request were processed, the platform may believe the storage changed while the backend still holds 100 GB. If the broker creates a new resource, the instance ID ends up pointing to two resources. The broker must detect the differing fingerprint and apply its conflict policy or require the client to use the appropriate update operation.

## 2. What Comprises a Request's Identity?

Identity is the set of values used to identify the business object a request acts upon. It is not necessarily the same as the HTTP request ID.

For an OSB API provision, important fields usually include:

| Component | Role |
|---|---|
| platform_id | Distinguishes the platform/registration calling the broker if the broker serves multiple platforms |
| instance_id | Service instance identifier |
| service_id | Identifies the service definition |
| plan_id | Identifies the requested plan |
| tenant context | Ownership scope such as organization, space, or tenant |
| operation type | Provision, update, bind, or deprovision |

A broker may use the `(platform_id, instance_id)` pair as the instance key if instance IDs are scoped per platform. If the broker guarantees globally unique instance IDs, `instance_id` can serve as the primary key. This decision must be consistent across database schemas, API lookups, auditing, and backend resource naming.

### 2.1. Identity and Parameters Are Two Separate Layers

Identity states which object the request is about. Parameters describe the configuration the caller wants to apply to that object.

For example:

- `(platform-A, instance-100)` is the instance identity.
- `service_id=service-postgresql` and `plan_id=plan-standard` identify the service type and plan.
- `parameters.storage_gb=100` along with the other fields describe the provision configuration.

The broker needs to store both the identity and the normalized request content. If only `instance_id` is stored, the broker cannot distinguish a retry request from a request reusing the ID for a different configuration.

### 2.2. Do Not Confuse Request ID with Idempotency Identity

HTTP request IDs or trace IDs typically change between retries. They are useful for logging and tracing, but they do not necessarily identify the same business request.

If the platform sends the same provision request twice, each call may have a different request ID. The broker still needs to recognize that both requests act on the same instance with the same content.

If the client supplies a dedicated idempotency key per an integration contract, the broker can store that key. However, the OSB API does not require every client to send a common idempotency key header for all operations. Therefore, the broker must still rely on OSB identity and persisted data to handle repeated requests.

## 3. Parameter Fingerprinting

A request fingerprint is a digest computed from business-meaningful data. The broker uses the fingerprint to compare a new request against an already-accepted request.

A fingerprint for provision may be based on:

- Authenticated platform and tenant scope.
- `instance_id`.
- `service_id` and `plan_id`.
- Parameters after validation and normalization.
- Context fields that actually affect resource creation.
- Schema version or normalization rules if historical decisions need to be reproduced.

Values that change per call without affecting business semantics—such as trace IDs, request receipt timestamps, or proxy IP addresses—should not be included in the fingerprint. Protocol control parameters like `accepts_incomplete` typically govern HTTP response behavior rather than resource configuration; store them separately instead of treating them as an instance configuration change.

### 3.1. Why Canonicalize JSON?

The following two JSON payloads have the same meaning even though their key order differs:

~~~json
{
  "storage_gb": 100,
  "backup_enabled": true,
  "region": "ap-southeast-1"
}
~~~

~~~json
{
  "region": "ap-southeast-1",
  "backup_enabled": true,
  "storage_gb": 100
}
~~~

Hashing the raw JSON string directly can produce different hashes simply because of property ordering. Therefore, the broker should transform the data into a canonical form before computing the fingerprint.

A canonicalization pipeline:

1. Parse JSON into a data structure.
2. Validate data types against the service/plan/operation schema.
3. Apply defaults according to published policy.
4. Normalize numeric and string representations according to explicit rules.
5. Sort object keys in a deterministic order.
6. Preserve array order when order is meaningful; only sort an array when the business schema defines it as an unordered set.
7. Represent `null`, missing fields, and defaults according to an agreed rule.
8. Serialize into canonical JSON.
9. Compute a hash or HMAC over the canonical representation.

For example, if `backup_enabled` defaults to `true`, a request omitting this field may be equivalent to a request explicitly sending `backup_enabled=true`, but only when broker policy defines that default for the exact plan and schema version. Never automatically assume every missing field equals `null` or a default.

### 3.2. Missing Fields, Null, and Default Values

The following three requests can carry different meanings:

~~~json
{
  "storage_gb": 100
}
~~~

~~~json
{
  "storage_gb": 100,
  "backup_enabled": null
}
~~~

~~~json
{
  "storage_gb": 100,
  "backup_enabled": true
}
~~~

- Missing field: the broker may apply a default if the schema specifies one.
- `null` field: valid only if the schema permits `null`; otherwise, it must be rejected.
- Field with value `true`: the caller explicitly specified a choice.

Canonicalization must take place after the broker resolves how missing fields and `null` are handled. Otherwise, the fingerprint may misclassify two requests with different meanings.

### 3.3. Hashing and Protecting Sensitive Data

SHA-256 can be computed over canonical JSON to compare payloads. However, if parameters contain passwords or low-entropy secrets, storing an unkeyed hash can still enable offline guessing.

Principles:

- Do not store canonical JSON containing secrets in plaintext unless necessary.
- Do not write full parameters to logs.
- Use HMAC with a securely managed secret to produce fingerprints resistant to guessing from sensitive data.
- Maintain HMAC secrets and key versions with lifecycle management.
- If the request must be persisted for worker execution, encrypt sensitive data or store secrets in a secret manager and keep only references.
- Compare fingerprints in a way that does not expose original values.

Fingerprinting is only used to detect matching vs. differing content. It does not replace authentication, authorization, or instance ownership checks.

## 4. Rules for Handling Same Identity and Same Parameters

When the broker finds an existing instance or operation, it needs to read the stored state and fingerprint.

| Current State | New Request Has Same Fingerprint | Appropriate Behavior |
|---|---|---|
| PROVISIONING | Yes | Do not create a new workflow; return the running operation per contract |
| READY | Yes | Return the current result; do not create the backend resource again |
| RETRY_WAIT | Yes | Keep the current operation and continue scheduled retries |
| COMPENSATING | Yes | Do not recreate the resource; continue compensation processing |
| FAILED | Yes | Return the stored result or apply a controlled retry/recovery policy |
| DEPROVISIONING | Yes | Do not start a parallel provision; return conflict/status per policy |

Having the same fingerprint does not always mean returning HTTP 200. The response also depends on the operation and operation state. For example, if provisioning is running asynchronously, the broker can return the current operation token and appropriate status per the OSB API. If provisioning has completed, the broker returns the response corresponding to the existing instance per the API contract.

What the broker must guarantee is that no new side effect is created simply because the same request was resent.

### 4.1. Storing Responses or Operation Tokens

To return consistent results, the broker can store:

- Operation ID.
- Operation type.
- Request fingerprint.
- Operation state.
- Permitted response metadata.
- Acceptance and completion timestamps.
- API/schema version used during processing.

If a request repeats while the operation is running, the broker returns the same operation ID. Do not generate a new token for the same business operation.

There is no need to store the entire raw HTTP response if the response can be reconstructed from the operation record. Avoid storing Authorization headers, secrets, or unnecessary sensitive information.

## 5. Rules for Handling Same Identity but Different Parameters

This is the case most likely to cause data divergence. The broker already has an instance with a specific identity, yet the new request sends different content.

| Stored Data | New Request | Outcome |
|---|---|---|
| instance-100, plan-standard, storage 100 GB | Same ID, same plan and storage 100 GB | Equivalent retry |
| instance-100, plan-standard, storage 100 GB | Same ID, storage 300 GB | Payload conflict |
| instance-100, plan-standard | Same ID, plan-premium | Plan mismatch or request conflict per contract |
| instance-100, service-postgresql | Same ID, service-redis | Service identity mismatch |

Safe policy:

1. Do not overwrite the stored configuration with parameters from the repeated provision request.
2. Do not create a second resource with the same instance identity.
3. Do not return success as if the new payload were applied.
4. Return a conflict error appropriate to the OSB API contract or broker policy.
5. Direct the caller to use an update operation if they want to change the configuration and the service supports updates.
6. Record an audit entry with identity, old/new fingerprints, and handling result, without logging secrets.

The OSB API has its own rules regarding instance identity and the service/plan sent in a request. Parameter fingerprinting is an internal supplementary mechanism for the broker to distinguish exact retries from ID reuse with different configurations. One should not claim that a specific hash is a mandatory requirement of the OSB API.

### 5.1. When Are Different Parameters a Valid Update?

Provision and update represent two distinct business intents:

- Provision creates a new instance.
- Update modifies an existing instance according to published update capabilities and schemas.

If an instance is already READY and the caller wants to increase storage from 100 to 300 GB, the broker should require a valid update operation. An update needs its own schema, corresponding capability checks, checks on `previous_values` if present, quota verification, and an independent update operation record.

Do not use a repeated provision request with a different payload to implicitly perform an update. Doing so blurs the boundary between creation and modification, complicating auditing and retries.

## 6. Storing Idempotency Records in the Database

The broker should store enough information to identify an accepted request and its corresponding result. A reference table:

~~~sql
CREATE TABLE idempotency_record (
    record_id VARCHAR(128) PRIMARY KEY,
    platform_id VARCHAR(128) NOT NULL,
    resource_type VARCHAR(32) NOT NULL,
    resource_id VARCHAR(128) NOT NULL,
    operation_type VARCHAR(32) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    operation_id VARCHAR(128),
    response_state VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_resource_operation
        UNIQUE (
            platform_id,
            resource_type,
            resource_id,
            operation_type
        )
);
~~~

The schema above is an illustrative model. Some brokers need to retain multiple historical operations for the same instance; in that case, the unique key can apply to active operations or specific idempotency keys, while history is stored in a separate table. Do not place a unique constraint across all history in a way that prevents an instance from having multiple valid updates.

### 6.1. Persisting Fingerprint Together with Operation in One Transaction

When accepting a request:

1. Authenticate the platform and tenant.
2. Validate service, plan, and parameters.
3. Normalize parameters and compute the fingerprint.
4. Create or look up the idempotency record by resource identity and operation type.
5. If no record exists, create the instance/operation and outbox event in the same transaction.
6. If a record already exists, compare the fingerprint and state.
7. Commit before returning the response.

Pseudocode example:

~~~java
@Transactional
public AcceptedOperation acceptProvision(ProvisionCommand command) {
    CanonicalRequest canonical = canonicalizer.normalize(command);
    String fingerprint = fingerprintService.calculate(canonical);

    Optional<IdempotencyRecord> existing =
            idempotencyRepository.findProvision(
                    command.platformId(),
                    command.instanceId()
            );

    if (existing.isPresent()) {
        return resolveExisting(existing.get(), fingerprint);
    }

    ServiceInstance instance =
            instanceRepository.save(
                    ServiceInstance.provisioning(canonical)
            );

    BrokerOperation operation =
            operationRepository.save(
                    BrokerOperation.pendingProvision(instance.id())
            );

    idempotencyRepository.save(
            IdempotencyRecord.accepted(
                    command.platformId(),
                    command.instanceId(),
                    fingerprint,
                    operation.id()
            )
    );

    outboxRepository.save(
            OutboxEvent.provisionRequested(operation.id())
    );

    return new AcceptedOperation(operation.id());
}
~~~

This is pseudocode to illustrate the business flow. In a real implementation, `SELECT` followed by `INSERT` still has a race condition. A unique constraint must protect initial creation; if the insert hits a duplicate error, the losing transaction must roll back and re-read the record created by the winning transaction.

### 6.2. Unique Constraints and Handling Race Conditions

Two identical requests can arrive together before an idempotency record exists. Both read no record. Without a unique constraint, both could create an operation.

The database must guarantee only one record per resource identity/operation key. When a transaction receives a unique violation:

- Roll back the current transaction.
- Read the record created by the winning transaction.
- Compare the fingerprint.
- If the fingerprint matches, return the existing operation/result.
- If the fingerprint differs, return a conflict.
- Do not call the backend from the losing transaction.

Do not rely on Java `synchronized` to resolve race conditions because multiple pods or worker processes do not share a monitor.

## 7. Differentiating Idempotency by OSB Operation

Not all operations use the same identity key or the same fingerprint rules.

| Operation | Primary Identity | Payload to Compare | Retry Behavior |
|---|---|---|---|
| Provision | platform + instance_id | service_id, plan_id, normalized parameters, relevant tenant context | Return existing operation/instance if matching; conflict if content contradicts |
| Update | instance_id + operation identity/version | target plan, update parameters, relevant previous values | Recognize the same update; do not overwrite a newer update |
| Bind | instance_id + binding_id | service/plan and binding parameters | Do not create a second principal |
| Unbind | instance_id + binding_id | service_id, plan_id, and binding identity | Revoke safely once; repeated requests do not affect other bindings |
| Deprovision | instance_id | service_id, plan_id, and owner scope | Do not delete resources repeatedly or delete the wrong tenant |

### 7.1. Provision

Provision uses the instance ID to identify a service instance. The broker needs to retain the `service_id` and `plan_id` used, along with the normalized configuration. A request with the same instance ID but a mismatched service or plan must be detected before the backend is touched.

If parameters differ, do not treat it as an identical retry. If the instance already exists, use the supported update path to change the configuration.

### 7.2. Update

Update is a valid operation that can change parameters. Therefore, a rule like "one instance only ever has one fingerprint forever" cannot be applied. The broker must distinguish individual update operations.

It can use:

- A dedicated `operation_id`.
- Expected instance version or revision.
- The request fingerprint of the update payload.
- An idempotency key if supplied by the client.
- Stored operation state and result.

Same update key and same fingerprint returns the current operation. Same key with different fingerprint yields a conflict. A new update with a new key/revision is accepted only when the state machine permits it.

### 7.3. Bind and Unbind

A binding has its own identity, usually `binding_id` scoped to the instance. Two bind requests with the same binding ID and same content must not create two backend principals. If the same binding ID has a different consumer or parameters, the broker must reject it or apply explicitly designed binding modification rules.

Unbind must revoke permissions for the exact binding. Repeated requests must not delete principals belonging to another binding or deprovision the entire instance.

### 7.4. Deprovision

Repeated deprovision can occur when the platform does not receive the DELETE response. The broker must recognize an instance already in DEPROVISIONING or DELETED, return an appropriate status, and avoid starting two competing cleanup workflows.

If a previous cleanup failed, a repeated request can resume the same operation or trigger a controlled retry. Do not delete records needed to verify ownership and backend references before cleanup is truly complete.

## 8. Backend Idempotency: The Broker Database Alone Is Not Enough

Even when the database has only one operation record, a worker can call the backend successfully and crash before persisting the result. When the worker runs again, it does not know whether the side effect already happened.

For example:

1. Worker sends a request to create a database.
2. Backend creates the database successfully.
3. Response is lost or worker restarts.
4. Operation remains in RUNNING/UNKNOWN in the database.
5. Worker receives the message again.

If the backend supports idempotency keys, send the same key on retry. Otherwise, use stable resource names, owner tags, and lookup APIs to determine whether the resource has already been created.

A step key can be constructed from:

~~~text
provision:{platform_id}:{instance_id}:{step_key}
~~~

Do not generate a new random UUID on every retry. The key must remain stable for the same business step.

### 8.1. Creating Resources with Stable Names

For example, a backend resource name can be derived from the normalized instance ID and a resource-type suffix:

~~~text
broker-pg-instance-100
broker-pg-instance-100-backup
broker-pg-instance-100-network
~~~

Names should avoid exposing sensitive data, obey backend character limits, and not be claimable by other callers. During lookup, the broker must verify owner and tenant metadata, not merely compare names.

### 8.2. Handling UNKNOWN Outcomes

If the backend times out, the broker must not assume the command failed. Transition the step to UNKNOWN, look up by idempotency key or resource tag, and then:

- If the resource exists and the owner matches, save the external ID and continue.
- If the resource does not exist yet, retry creation using the same key.
- If the resource exists but the owner does not match, halt and alert.
- If verification is impossible, keep the operation in a state requiring reconciliation.

Idempotency is a collaboration between the broker and the backend. A unique constraint in the broker database cannot by itself prevent duplicate side effects in an external system.

## 9. Combining Idempotency with Operations and Transactional Outbox

When accepting an asynchronous request, the broker must write the request fingerprint, operation, and outbox event in the same transaction.

~~~mermaid
flowchart TD
    A[Receive OSB Request] --> B[Validate + Canonicalize]
    B --> C[Calculate Fingerprint]
    C --> D{Identity already exists?}
    D -->|No| E[Insert Instance + Idempotency Record]
    E --> F[Insert Operation + Outbox]
    F --> G[Commit]
    G --> H[Publish Message]
    H --> I[Worker calls Backend with stable key]
    D -->|Yes| J{Fingerprint matches?}
    J -->|Yes| K[Return current operation/result]
    J -->|No| L[Conflict]
~~~

The outbox publisher can emit a message multiple times. Consumers must use `operation_id` or `event_id` for idempotent processing. Workers should not fully trust queue payloads; load the persisted operation and request from the database.

### 9.1. ACK and Retry

A consumer only ACKs a message after:

- The operation has completed and state has been persisted; or
- The retry has been durably written to the database with `next_attempt_at`; or
- The final failure has been recorded and the message has been handled per dead-letter policy.

If a worker ACKs before persisting state, a process crash can lose work. If a worker fails to ACK despite persisting successfully, the message may be redelivered; idempotency must make redelivery safe.

## 10. Configuration Updates and Fingerprint Versioning

Parameter schemas and defaults can change over time. If the broker recomputes the fingerprint of an old request using a new schema, the same payload could produce a different result.

To maintain long-term comparability, also persist:

- `schema_version` or catalog revision.
- `canonicalization_version`.
- `fingerprint_algorithm`.
- `fingerprint_key_version` if using HMAC.
- Normalized parameters reference or necessary snapshot.
- `service_id` and `plan_id` at the time of acceptance.

When a repeated request arrives, the broker should apply the rules used for the original operation or compare against the stored normalized snapshot. Do not silently apply new defaults to an old request and conclude the payload differs.

If the canonicalization method changes, introduce a new version and a strategy for reading old fingerprints. Do not rotate an HMAC key in a way that loses the ability to verify active records; store the key version and preserve verification capability for the retention lifetime of those records.

## 11. Security When Comparing Requests

Parameters may contain secrets, internal endpoints, or tenant details. Idempotency must not introduce new data leak vectors.

Principles:

- Do not log full canonical JSON.
- Do not return fingerprints or secret hashes to clients unnecessarily.
- Use HMAC when a fingerprint could reveal input data.
- Encrypt sensitive parameter snapshots at rest.
- Keep secrets in a secret manager and store references.
- Authenticate and authorize before looking up or returning an existing operation.
- Do not allow one tenant to probe another tenant's fingerprints or operations.
- Do not use fingerprints as proof of ownership.
- Limit request size, object depth, and array length before canonicalizing.

A request with the same fingerprint as an old request but originating from a different platform must still not receive the old instance's result. Identity must include the proper platform/tenant scope and ownership must still be verified independently.

## 12. Testing Same Identity/Same Parameters and Same Identity/Different Parameters

The test suite must cover both main branches and concurrency scenarios.

| Scenario | Expected Outcome | Backend Side Effect |
|---|---|---|
| Initial provision | Creates operation and instance | One creation |
| Retry same ID, same parameters | Returns existing operation/result | No extra creation |
| Same ID, JSON key order changed | Fingerprint remains identical after canonicalization | No extra creation |
| Same ID, omitting defaulted field vs. sending default explicitly | Identical if normalization policy defines equivalence | No extra creation |
| Same ID, changing `storage_gb` | Conflict or update required | No extra creation |
| Same ID, changing `plan_id` | Identity/plan mismatch | No extra creation |
| Same ID, changing tenant/platform | Rejected by ownership check | Resource not accessed |
| Two identical requests concurrently | One operation created; the other receives that result | One side effect |
| Two concurrent requests with different parameters | One wins; the other conflicts | No second resource created |
| Worker receives duplicate message | Already-completed step skipped | Side effect not repeated |
| Backend timeout after resource creation | Look up resource before retrying | No duplicate creation |
| New update after provision | Uses separate update operation | Changed only per update |
| Repeated request after instance READY | Returns current status | Not recreated |

### 12.1. Unit Tests for Fingerprinting

Example:

~~~java
@Test
void canonicalFingerprintIgnoresObjectKeyOrder() {
    Map<String, Object> first = Map.of(
            "storage_gb", 100,
            "region", "ap-southeast-1"
    );

    Map<String, Object> second = new LinkedHashMap<>();
    second.put("region", "ap-southeast-1");
    second.put("storage_gb", 100);

    assertThat(fingerprintService.calculate(first))
            .isEqualTo(fingerprintService.calculate(second));
}
~~~

~~~java
@Test
void differentParametersProduceDifferentFingerprint() {
    Map<String, Object> first = Map.of("storage_gb", 100);
    Map<String, Object> second = Map.of("storage_gb", 300);

    assertThat(fingerprintService.calculate(first))
            .isNotEqualTo(fingerprintService.calculate(second));
}
~~~

These are illustrative tests. Real tests must cover nested objects, arrays, decimal numbers, missing/default values, `null`, Unicode, and secret handling.

### 12.2. Testing Same Identity with Payload Conflict

~~~java
@Test
void rejectsSameInstanceWithDifferentProvisionParameters() {
    provisionService.accept(command(
            "instance-100",
            Map.of("storage_gb", 100)
    ));

    assertThatThrownBy(() ->
            provisionService.accept(command(
                    "instance-100",
                    Map.of("storage_gb", 300)
            )))
            .isInstanceOf(IdempotencyConflictException.class);

    verify(backendProvisioner, times(1)).create(any());
}
~~~

The test must verify that the second request does not call the backend and does not overwrite the stored instance configuration. Exceptions and response mapping are internal details that must be mapped according to the OSB API version.

### 12.3. Concurrency Testing Against a Real Database

Run two requests in two independent transactions at the same time:

- Same identity, same fingerprint.
- Same identity, different fingerprints.
- Same binding ID, different consumers.
- Two updates with the same expected version.

After the test finishes, verify that the unique constraint allowed only one identity record, only valid operations exist, there are no orphaned outbox events, and the fake backend received only the expected number of side effects.

Use a real database or Testcontainers to test unique constraints and transaction isolation. Mock repositories cannot prove that race conditions are prevented by the database.

## 13. Observability and Operations

Useful metrics:

| Metric | Meaning |
|---|---|
| idempotency_replay_total | Number of requests recognized as identical retries |
| idempotency_conflict_total | Number of requests with same identity but different fingerprint |
| idempotency_record_lookup_total | Number of record lookups |
| duplicate_key_conflict_total | Number of times a database unique constraint prevented duplicate inserts |
| backend_duplicate_prevented_total | Number of times backend lookup/idempotency prevented duplicate creation |
| operation_replay_total | Number of times the current operation was returned |
| idempotency_record_age_seconds | Age of retained records |

Logs and traces should include platform ID, resource ID, operation ID, operation type, fingerprint version, and the decision (`REPLAY`, `CONFLICT`, or `NEW`). Do not log raw parameters, secrets, or canonical JSON.

When investigating a conflict, determine:

- Which identity was used?
- Do the old and new fingerprints share the same canonicalization version?
- Is the difference in service, plan, tenant, or parameters?
- What state is the previous request currently in?
- Has the backend side effect already occurred?
- Is another operation or worker currently processing the same resource?

## 14. Common Design Mistakes

- **Comparing only `instance_id`:** fails to detect the same ID with a different service, plan, or parameters.
- **Hashing raw JSON:** different key orders produce different fingerprints despite identical meaning.
- **Ignoring defaults:** requests omitting a field and requests explicitly sending the default get misclassified.
- **Treating `null` the same as missing:** alters the meaning of the data.
- **Using fingerprints as authorization:** another tenant could access an operation they do not own.
- **Missing unique constraints:** two concurrent requests create two idempotency records.
- **Returning success on payload conflict:** the platform believes the new configuration was applied even though the backend did not change.
- **Using provision to implicitly update:** blurs lifecycle boundaries and complicates retries.
- **Idempotency only in the database:** the backend can still create duplicate resources after a timeout.
- **Creating a new operation token on every retry:** the platform ends up tracking multiple operations for a single request.
- **Not versioning canonicalization:** changing defaults/schemas causes old requests to be classified differently.
- **Logging full parameters:** can leak credentials or sensitive data.

## 15. Idempotency Implementation Process

When adding idempotency to a broker operation, follow these steps:

1. Identify the resource identity and platform/tenant scope.
2. Identify the fields that change business meaning.
3. Select the schema and default rules for the exact operation.
4. Validate and then canonicalize parameters.
5. Compute a versioned fingerprint; use HMAC if sensitive data requires protection.
6. Create unique constraints for the identity/idempotency record.
7. Within a transaction, write the instance, operation, fingerprint, and outbox event.
8. If the record already exists, compare the fingerprint and state.
9. If the fingerprint matches, return the existing result/operation; if it differs, return a conflict or direct to a supported update operation.
10. Use a backend idempotency key or resource lookup for side effects.
11. Handle duplicate messages and worker restarts using operation/step state.
12. Write tests for matching payloads, differing payloads, concurrent requests, and backend timeouts.
13. Monitor replays, conflicts, and duplicate prevention.

## Conclusion

Idempotency must clearly distinguish two cases: same identifier with same parameters is a retry that can return the existing result; same identifier with different parameters is a conflict in request intent and must not be silently treated as a successful retry. Fingerprints must be computed from validated and canonicalized data so they do not depend on JSON key order, while still preserving the distinction between missing fields, `null`, and defaults.

In Spring Cloud Service Broker, combine platform/tenant-scoped identity, request fingerprints, unique constraints, operation records, transactional outbox, and backend idempotency keys. When a repeated request arrives, the broker verifies ownership and compares the fingerprint and operation state before deciding between replay and conflict. This approach prevents duplicate resource creation, avoids unintended configuration overwrites, and keeps behavior consistent when the platform retries or workers process messages multiple times.
