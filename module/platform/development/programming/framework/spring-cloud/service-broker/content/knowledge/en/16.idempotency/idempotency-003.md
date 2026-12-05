# Using Request Traces and Stored Results to Avoid Creating Duplicate Resources

In the Open Service Broker API (OSB API), a platform may resend a request when a connection drops, a request times out, or it fails to receive a response from the service broker. The first request may have already succeeded in creating a database, volume, user, or binding on the provider, even though the platform does not know the outcome. If the broker executes the side effect again without recognizing the prior call, the system can create duplicate resources, issue different credentials, or bill twice.

**Idempotency** is the ability to handle a repeated request without producing unintended additional side effects. To achieve this, the broker must combine OSB resource identifiers, request traces, a fingerprint of the request payload, operation records, and stored results. When the platform retries, the broker determines whether the request is a retransmission of an existing operation or a new request with different content.

In a distributed system, it cannot be assumed that a request arrives only once or that the provider executes only once. The practical goal is **effectively-once** behavior by detecting retries, persisting state durably, controlling concurrency, and using the provider's idempotency mechanisms whenever possible.

## 1. Why Does a Broker Need Idempotency?

Consider the PostgreSQL provision flow:

1. The platform sends `PUT /v2/service_instances/pg-orders-01`.
2. The broker calls the provider to create the database.
3. The provider creates the database successfully and returns resource ID `db-93a1`.
4. The broker loses the connection before the platform receives the response.
5. Not knowing whether the database was created, the platform resends the same request.

If the broker calls the provider to create the database again without checking prior state, two databases can end up existing for the same service instance. One database is orphaned, while the platform only knows about one instance ID.

Other operations carry similar risks:

- **Provision:** creating duplicate databases, buckets, clusters, or accounts.
- **Update:** increasing storage or changing configuration multiple times unintentionally.
- **Bind:** creating multiple database users, tokens, log drain endpoints, or volume attachments for the same binding ID.
- **Unbind/deprovision:** repeated delete commands causing errors or deleting a newly recreated resource by mistake.
- **Asynchronous operation:** the platform polling or retrying a request while the previous worker is still running.

Idempotency is not just checking whether an ID already exists. The broker must also determine whether the request payload is equivalent to the previous one, whether the old operation has completed, and how far the provider has progressed with the side effect.

## 2. Identifiers to Distinguish

A single ID should not be used for all purposes. An OSB broker typically needs to distinguish at least four types of identifiers:

| Identifier | Source | Purpose |
|---|---|---|
| `service_instance_id` | Sent by the platform in the path | Identifies the service instance throughout its lifecycle |
| `binding_id` | Sent by the platform in the path | Identifies a binding belonging to a service instance |
| Request identity / trace ID | Header or gateway infrastructure | Traces a specific HTTP transmission across components |
| Idempotency scope/key | Built by the broker from resource and operation, or a dedicated key if defined by the integration protocol | Recognizes retries belonging to the same logical operation |

`service_instance_id` and `binding_id` are business IDs issued by the platform. They are usually the primary means for the broker to identify the resource to create or update. Request identity only helps trace a single HTTP request; the platform may generate a new request identity on retry. Therefore, do not use a trace ID as the sole idempotency key.

The OSB API does not define a mandatory global HTTP header named `Idempotency-Key` for every operation. The broker should not assume the platform always sends such a header. The baseline deduplication mechanism must rely on OSB resource IDs and operation semantics. If a specific platform or gateway has a custom contract supplying an idempotency key, the broker can support it additionally while keeping the key scope clear.

A reference idempotency scope:

```text
platform_instance_id
+ operation_type
+ service_instance_id
+ binding_id (if it is a binding operation)
```

For example:

```text
cf-east | PROVISION | pg-orders-01
cf-east | BIND      | pg-orders-01 | bind-orders-api
cf-east | DEPROVISION | pg-orders-01
```

If the broker serves only one platform, `platform_instance_id` can be a fixed configuration value. If the broker serves multiple platforms or tenants, that scope must be included in the unique key to avoid ID collisions across environments.

## 3. Request Fingerprint: Identifying Request Content

The resource ID tells you which target object the request addresses. The **request fingerprint** tells you whether the business content of that request is equivalent to the previously processed one.

A fingerprint is typically generated by normalizing meaningful fields and hashing with SHA-256 or HMAC-SHA-256. For provision, these fields may include:

- Operation type (`PROVISION`).
- Platform scope and service instance ID.
- Service definition ID and plan ID.
- Parameters after normalization.
- Context or consumer attributes that affect resource creation.
- Schema or policy version if semantics need to be distinguished across deployments.

For binding, the fingerprint needs to include the service instance ID, binding ID, consumer identity, binding type, and binding parameters. Do not include tracing-only fields such as request timestamp or trace ID in the fingerprint, as they change across retries even when the business payload is identical.

### 3.1. Canonicalizing JSON Before Hashing

Two JSON objects can share the same meaning while having different key ordering:

```json
{
  "storage_gb": 100,
  "region": "ap-southeast-1"
}
```

```json
{
  "region": "ap-southeast-1",
  "storage_gb": 100
}
```

If you hash the raw JSON string directly, two bodies can produce two different hashes. Therefore, the broker should canonicalize JSON before computing the fingerprint:

1. Parse the body into a JSON structure.
2. Sort object keys according to a deterministic rule.
3. Normalize representations of numbers, booleans, strings, and `null` under a uniform rule.
4. Preserve array order when element order is meaningful.
5. Do not arbitrarily omit fields or change defaults if doing so alters request semantics.
6. Serialize back into a canonical representation and compute the hash.

Do not hash only `parameters` if the service ID, plan ID, or consumer identity also affects the side effect. Conversely, do not include all headers or unrelated data in the fingerprint because they can vary across retries.

### 3.2. Protecting Sensitive Data in Fingerprints

Parameters can contain passwords, tokens, or sensitive data. Do not store the raw request body in the idempotency table merely for retry comparison. Several options exist:

- Store a SHA-256 fingerprint of the canonical payload if the payload contains no low-entropy secrets and policy permits.
- Use HMAC-SHA-256 with a securely managed secret key to reduce the risk of reverse-guessing sensitive values.
- Store an encrypted canonical payload only when full response replay or request investigation is genuinely required.
- Redact secrets in logs and audits; store only reference codes or fingerprints.

Fingerprinting is not a substitute for encryption. Hashing a weak password can still be brute-forced via a dictionary attack; HMAC with a protected key is better suited when fingerprints include secret data.

### 3.3. Example Fingerprint Generation

The code snippet below illustrates the idea; `CanonicalJsonWriter` is an application-provided component for producing a stable JSON representation:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;

public final class RequestFingerprint {

    private final CanonicalJsonWriter canonicalJsonWriter;

    public RequestFingerprint(CanonicalJsonWriter canonicalJsonWriter) {
        this.canonicalJsonWriter = canonicalJsonWriter;
    }

    public String sha256(Map<String, Object> semanticRequest) {
        try {
            String canonical = canonicalJsonWriter.write(semanticRequest);
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }
}
```

In production, use a tested canonical JSON library or a normalization implementation with thorough tests. Do not use `Map.toString()` or unstable serialization as a canonical representation.

## 4. Workflow for Handling Initial Requests and Retries

An idempotency coordinator can execute the following workflow:

1. Construct the idempotency scope from platform, operation, and resource IDs.
2. Canonicalize business fields and compute the fingerprint.
3. Atomically reserve the scope via a unique constraint or transaction.
4. If the scope does not yet exist, persist the operation in `RECEIVED`/`IN_PROGRESS` state before calling the provider.
5. Invoke the use case/provider with a stable idempotency key or correlation tag if the provider supports it.
6. Persist the provider resource ID, operation ID, replayable response, and final state.
7. When a retry request arrives, read the record and compare the fingerprint to decide whether to replay, continue polling, or return a conflict error.

```mermaid
flowchart TD
    REQ[OSB request]
    SCOPE[Build idempotency scope]
    HASH[Canonicalize and fingerprint]
    LOOKUP[Atomic lookup / reserve]
    EXISTS{Scope exists?}
    SAME{Fingerprint matches?}
    REPLAY[Replay saved result]
    RUNNING[Return same async operation]
    CONFLICT[409 Conflict]
    NEW[Persist IN_PROGRESS]
    PROVIDER[Call provider with stable key]
    SAVE[Persist resource ID and response]
    RESP[Return OSB response]

    REQ --> SCOPE --> HASH --> LOOKUP --> EXISTS
    EXISTS -->|No| NEW --> PROVIDER --> SAVE --> RESP
    EXISTS -->|Yes| SAME
    SAME -->|No| CONFLICT
    SAME -->|Yes, completed| REPLAY
    SAME -->|Yes, running| RUNNING
```

When the same scope and fingerprint appear again:

- **Operation completed:** return the stored result per endpoint semantics; do not call the provider to create another resource.
- **Operation in progress:** return the same operation ID if the operation is async, or an appropriate concurrency error if the protocol requires waiting.
- **Operation definitely failed before side effect:** return the stored error or allow a retry according to defined policy.
- **Provider outcome uncertain:** inspect the provider by correlation ID before deciding to re-invoke the side effect.
- **Different fingerprint:** reject the request because the same resource/operation identity has different content.

## 5. Storing Operations and Processed Results

The broker needs durable storage to recognize requests across process restarts. Do not use an in-memory `Map` or local cache as the sole idempotency source if the broker runs multiple replicas.

A reference operation table:

| Column | Meaning |
|---|---|
| `id` | Internal key of the operation |
| `platform_instance_id` | Platform/tenant scope |
| `operation_type` | `PROVISION`, `UPDATE`, `DEPROVISION`, `BIND`, `UNBIND` |
| `service_instance_id` | OSB service instance ID |
| `binding_id` | Binding ID if the operation involves a binding |
| `request_fingerprint` | Hash of the canonicalized payload |
| `state` | `RECEIVED`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, `UNKNOWN` |
| `provider_resource_id` | Provider-side resource ID if known |
| `provider_operation_id` | Provider-side job ID if any |
| `osb_operation_id` | Operation ID returned to the platform for polling |
| `response_status` | HTTP status already returned or to replay |
| `response_body` | Normalized response with secrets stripped if needed |
| `created_at`, `updated_at` | Creation and update timestamps |
| `expires_at` | Timestamp when the record can be purged under the retention policy |

Unique constraints should be designed around the resource and operation scope. For example:

```sql
CREATE UNIQUE INDEX uq_broker_operation_scope
ON broker_operation (
    platform_instance_id,
    operation_type,
    service_instance_id,
    COALESCE(binding_id, '')
)
WHERE state IN ('RECEIVED', 'IN_PROGRESS');
```

This is a PostgreSQL example for allowing only one active operation in the same scope; `COALESCE` ensures instance-level operations (which lack a `binding_id`) still collide properly on the unique index because PostgreSQL treats multiple `NULL` values as distinct by default. This index does not replace a deduplication ledger for completed results. The broker must retain a lookupable idempotency/tombstone record keyed by scope and fingerprint long enough for retries after the operation finishes to still receive the previous result. Operation history can reside in a separate table with a sequence/version to store multiple valid updates on the same instance.

### 5.1. Storing Responses for Replay

For synchronous requests, store the generated HTTP status and response body so retries can receive an equivalent result. For asynchronous requests, store the operation ID and state; retries while the operation is running must receive the same operation ID instead of creating a new job.

Do not store or replay responses containing secrets in a way that exposes credentials that are no longer valid. For bindings, you can store a secret reference and reconstruct the response via a secret store, or store an encrypted response with appropriate access controls and retention. If credentials are returned only once and cannot be recovered, the broker must design a retry flow that avoids accidentally creating new credentials for the same binding.

## 6. Idempotency per OSB Operation

OSB endpoints have distinct semantics. The broker must apply the right ID and rules for each operation.

| Operation | Primary Identifier | Behavior on Repeated Request |
|---|---|---|
| Provision | `service_instance_id` | Same ID and equivalent content must recognize the existing instance; do not provision a second resource |
| Update | `service_instance_id` + operation/version | Serialize updates; do not apply the same change twice unintentionally |
| Deprovision | `service_instance_id` | If the instance no longer exists, return the appropriate OSB deletion result (`410 Gone`) |
| Bind | `service_instance_id` + `binding_id` | Same binding does not create a second user/token/attachment |
| Unbind | `service_instance_id` + `binding_id` | If the binding is already gone, return `410 Gone` per binding delete semantics |

### 6.1. Provision

Provision uses `PUT /v2/service_instances/{instance_id}`. The platform-issued ID is stable across the instance lifecycle. The broker should persist the instance record and operation before creating the provider resource. When a request with the same ID arrives again:

- If the instance was already created with the same service, plan, and parameters, return an equivalent result to the prior creation per the OSB contract.
- If the instance ID already exists but the request has a conflicting service/plan/parameters, return `409 Conflict`.
- If the previous operation is still running, do not create a second provision operation; return the running status/operation per the async contract.
- If the provider may have created the resource but the broker has not saved the resource ID, search by idempotency key or correlation tag before calling create again.

### 6.2. Update

Update uses `PATCH /v2/service_instances/{instance_id}`. Because an instance can receive multiple valid updates over time, you cannot simply use the instance ID as a permanent idempotency key for all updates. For updates, the scope needs an operation sequence, expected resource version, or dedicated idempotency token if supplied by the platform integration; the fingerprint and `previous_values` help recognize retries of the most recent update. Once the previous operation finishes, a new update must be allowed to create a new operation.

The broker needs to store the operation ID, fingerprint, before/after versions, and state of each update. Allow only one update operation modifying the same instance at a time, or use optimistic concurrency to reject conflicting updates. When retrying the same update, compare the fingerprint and operation version to return the old result; a new update with different parameters must be processed as a new operation once the prior state has reached completion.

### 6.3. Deprovision

Deprovision uses `DELETE /v2/service_instances/{instance_id}`. DELETE is idempotent with respect to the desired end state: the instance no longer exists. If the provider already deleted the resource but the response was lost, the next DELETE must recognize the deleted state and return `410 Gone`, without attempting to create or delete another resource with the same name.

If deletion is running asynchronously, preserve the operation ID and return `202 Accepted` for corresponding repeated requests. Only mark as completed when the provider confirms the resource is gone or policy verifies the target state has been reached.

### 6.4. Bind

Bind uses `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}`. The binding ID distinguishes each consumer relationship. The broker should store a fingerprint containing the instance ID, binding ID, consumer identity, and binding parameters.

If the same binding ID is sent with equivalent content, return the existing binding per OSB semantics and do not create new credentials, users, or volumes. If the same binding ID has a different consumer or parameters, reject the conflict. If the bind operation runs asynchronously, keep the same operation ID and return binding details only after the operation completes via the published fetch mechanism.

### 6.5. Unbind

Unbind uses `DELETE` on the binding path. If the binding was previously deleted, return `410 Gone`. If the provider already revoked the user/token but the broker has not updated its repository, a retry must inspect or invoke an idempotent revoke to complete the state without causing additional side effects.

## 7. Concurrency Handling: Two Identical Requests Arriving Simultaneously

A common mistake is implementing logic like:

```text
if (operation does not exist) {
    insert operation;
    call provider;
}
```

Two requests can both read that no record exists before either request inserts. Both then call the provider, creating two resources. Checking existence in code is insufficient; reserving the idempotency scope must be atomic.

Common approaches:

- Unique constraint on the idempotency scope, handling duplicate-key errors by re-reading the winning record.
- Short transaction to reserve the operation and persist the fingerprint before calling the provider.
- Optimistic locking or leases to guard state transitions.
- Time-bounded distributed locks when operations must be serialized by resource ID.
- Provider idempotency keys to protect side effects outside the broker database.

Race example:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Broker DB
    participant P as Provider

    A->>DB: INSERT idempotency scope
    B->>DB: INSERT same scope
    DB-->>A: Insert succeeded
    DB-->>B: Unique constraint conflict
    A->>P: Create resource with stable key
    B->>DB: Read A's operation
    DB-->>B: IN_PROGRESS + same operation ID
    P-->>A: Resource ID
    A->>DB: Save SUCCEEDED + response
```

Request B does not call the provider. It waits or returns an appropriate response based on operation A.

## 8. Database Transactions and Provider Calls: Outbox, Saga, and UNKNOWN State

A single SQL transaction cannot span both the broker database and the provider API. If the broker commits the DB and the provider fails, or if the provider succeeds and the broker rolls back, the two sides can diverge.

One implementation approach is the transactional outbox:

1. In a DB transaction, create an `IN_PROGRESS` operation and write an outbox event.
2. Commit the transaction.
3. A worker reads the outbox and calls the provider using a stable idempotency key.
4. The worker saves the provider resource ID and operation result.
5. Mark the outbox event as processed.

```mermaid
flowchart LR
    REQ[OSB request]
    TX[DB transaction]
    OP[(Operation record)]
    OUT[(Outbox event)]
    WORKER[Outbox worker]
    PROVIDER[Provider API]
    RESULT[(Saved result)]

    REQ --> TX
    TX --> OP
    TX --> OUT
    OUT --> WORKER
    WORKER --> PROVIDER
    PROVIDER --> WORKER
    WORKER --> RESULT
```

The outbox ensures recording the intent and enqueuing the work are committed together. A worker can still deliver an event multiple times if it crashes after the provider processes it but before marking the outbox complete. Therefore, the provider call still requires an idempotency key or a mechanism to look up resources by correlation ID.

If the provider does not support idempotency keys, the broker should attach metadata/correlation IDs to the resource upon creation if the API allows, and inspect before retrying. If it cannot be determined whether the provider executed, save the operation in `UNKNOWN` state and do not immediately call create again automatically.

A saga can be used when an operation spans multiple steps, such as creating a database, creating a network rule, and then creating a secret. If a later step fails, the broker performs compensation in reverse order. Compensation must also be idempotent and have its own operation record to resume after restarts.

## 9. Integrating Idempotency with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides the request models and service interfaces for OSB, while the idempotency repository, fingerprinting, operation store, and provider adapters are the application's responsibility.

| Service interface | Methods typically needing idempotency protection |
|---|---|
| `ServiceInstanceService` | `createServiceInstance()`, `updateServiceInstance()`, `deleteServiceInstance()` |
| `ServiceInstanceBindingService` | `createServiceInstanceBinding()`, `deleteServiceInstanceBinding()` |
| Last operation methods | Read stored operation; do not trigger new side effects |

Do not write separate deduplication logic in every controller. Create a shared coordinator/use case to reserve operations, check fingerprints, and persist results.

### 9.1. Application-Defined Idempotency Models

```java
public record IdempotencyScope(
        String platformInstanceId,
        String operationType,
        String serviceInstanceId,
        String bindingId) {
}

public record OperationSnapshot(
        String operationId,
        String fingerprint,
        OperationStatus status,
        String providerResourceId,
        String responseJson) {
}

public enum OperationStatus {
    RECEIVED,
    IN_PROGRESS,
    SUCCEEDED,
    FAILED,
    UNKNOWN
}
```

The records and enum above are illustrative application-built models, not default classes from Spring Cloud Open Service Broker.

### 9.2. Coordinator Handling Retries

```java
public Mono<IdempotencyDecision> reserveOrReplay(
        IdempotencyScope scope,
        String fingerprint) {

    return operationRepository.insertIfAbsent(scope, fingerprint)
            .map(operation -> IdempotencyDecision.newOperation(operation))
            .onErrorResume(DuplicateScopeException.class,
                    error -> operationRepository.findByScope(scope)
                            .flatMap(existing -> {
                                if (!existing.fingerprint().equals(fingerprint)) {
                                    return Mono.error(
                                            new IdempotencyConflictException(scope));
                                }

                                return switch (existing.status()) {
                                    case SUCCEEDED -> Mono.just(
                                            IdempotencyDecision.replay(existing));
                                    case IN_PROGRESS, RECEIVED -> Mono.just(
                                            IdempotencyDecision.inProgress(existing));
                                    case FAILED -> Mono.just(
                                            IdempotencyDecision.failed(existing));
                                    case UNKNOWN -> Mono.just(
                                            IdempotencyDecision.inspectProvider(existing));
                                };
                            }));
}
```

`operationRepository`, `IdempotencyDecision`, `DuplicateScopeException`, and `IdempotencyConflictException` are application abstractions. This pseudocode illustrates the decision branches; production code must ensure insert-if-absent has a database unique constraint and that duplicate conflicts are handled only after the insert transaction has ended.

### 9.3. Usage in `createServiceInstance()`

```java
@Override
public Mono<CreateServiceInstanceResponse> createServiceInstance(
        CreateServiceInstanceRequest request) {

    IdempotencyScope scope = new IdempotencyScope(
            request.getPlatformInstanceId(),
            "PROVISION",
            request.getServiceInstanceId(),
            null);

    String fingerprint = fingerprintService.forProvision(request);

    return idempotencyCoordinator.reserveOrReplay(scope, fingerprint)
            .flatMap(decision -> switch (decision.type()) {
                case NEW -> provisionUseCase.execute(request, decision.operation());
                case REPLAY -> responseStore.readCreateResponse(decision.operation());
                case IN_PROGRESS -> Mono.just(
                        CreateServiceInstanceResponse.builder()
                                .async(true)
                                .operation(decision.operation().operationId())
                                .build());
                case FAILED -> responseStore.readFailure(decision.operation());
                case INSPECT_PROVIDER -> provisionUseCase.reconcileUnknown(
                        request, decision.operation());
            });
}
```

`fingerprintService`, `idempotencyCoordinator`, `provisionUseCase`, and `responseStore` are custom components. Response replay must match the persisted state and the OSB contract. If the initial operation was synchronous but the response was lost, the broker can return the stored success result; if the operation is running asynchronously, it must return the previously issued operation ID.

### 9.4. Do Not Call `block()` in a Reactive Pipeline

Spring Cloud Open Service Broker methods return `Mono`. Do not use `.block()` to wait on the database or provider on the event loop. Reactive repositories and provider clients should return `Mono`/`Flux`; if calling a blocking library is unavoidable, isolate it on an appropriate scheduler and bound concurrency.

## 10. Storing Results and Retention Periods for Idempotency Records

Deleting operation records too early can cause late retries to be treated as new requests and create duplicate resources. Keeping every response and payload forever bloats the database and may retain sensitive data unnecessarily.

The retention policy should be based on:

- How long the platform can retry requests.
- How long provider operations can run or return late results.
- How long the platform can poll `last_operation`.
- Audit retention windows and investigation requirements.
- Rules prohibiting reuse of instance IDs/binding IDs during the resource lifecycle.

Some key principles:

1. Keep operations in `RECEIVED`, `IN_PROGRESS`, or `UNKNOWN` until resolved or moved to manual review.
2. Keep terminal operations long enough for retries to receive the old result.
3. Sensitive response bodies may be purged earlier while retaining a tombstone containing scope, fingerprint, state, and a compact result.
4. Do not reuse an old idempotency scope for a new resource merely because the record expired.
5. Store operation history separately from the current resource table so subsequent valid updates are not blocked.

For deletes, tombstones are especially important. If the broker completely deletes the instance record immediately after deprovisioning, a subsequent DELETE retry must still recognize that the resource was deleted and return `410 Gone` per specification semantics.

## 11. Error Handling and Classifying Provider Outcomes

A request can fail at various stages. The broker must distinguish failures that definitely produced no side effect from failures with an uncertain outcome.

| Outcome | Example | Idempotency Handling |
|---|---|---|
| Validation failure before provider call | Missing plan ID, parameters fail schema | Log/record failure if needed; do not call provider |
| Explicit provider rejection | Unsupported plan, quota rejected | Store terminal failure and return appropriate OSB error |
| Provider timeout | Request may already have executed | Mark `UNKNOWN`, inspect by idempotency key/correlation ID |
| Broker crash after provider success | Resource already exists but broker did not save result | Reconcile provider and update existing operation |
| Provider 429 or 5xx | Transient error or uncertain side effect | Retry with backoff; use the same provider idempotency key |
| Duplicate request with same fingerprint | Platform retry | Replay stored response or existing operation ID |
| Duplicate scope with different fingerprint | Same resource ID but different content | Return conflict, do not call provider |

Not every 5xx error should be treated as proof that the provider has not created the resource. An HTTP 500 can be sent after the provider has committed a side effect but before the response finishes. Whenever the outcome is uncertain, inspect before retrying creation.

## 12. Idempotency and Asynchronous Operations

When a request includes `accepts_incomplete=true`, the broker can return `202 Accepted` with an operation ID. The operation ID must be persisted before returning the response so platform polling can find it even if the broker restarts.

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Broker
    participant DB as Operation store
    participant W as Worker
    participant R as Provider

    P->>B: PUT provision (request A)
    B->>DB: Reserve scope, fingerprint, operation ID
    B-->>P: 202 Accepted + operation-91
    P->>B: Retry PUT (same payload)
    B->>DB: Lookup scope + fingerprint
    DB-->>B: IN_PROGRESS, operation-91
    B-->>P: 202 Accepted + operation-91
    W->>DB: Claim operation-91
    W->>R: Create using stable provider key
    R-->>W: provider resource ID
    W->>DB: Save result, state=SUCCEEDED
    P->>B: GET last_operation
    B->>DB: Read operation-91
    DB-->>B: SUCCEEDED
    B-->>P: Operation completed
```

Retrying with the same payload does not create a new operation. Polling `last_operation` only reads the operation record; it must never call the provider to provision or update again.

If the platform sends the same resource ID with a different payload while the previous operation is still running, the broker must reject with a conflict or concurrency error per the contract. Do not overwrite the fingerprint of an in-progress operation to "legitimize" the new request.

## 13. Security and Observability

The idempotency store holds potentially sensitive information: service IDs, tenant IDs, parameters, provider resource IDs, and responses. Ensure you:

- Restrict read/write permissions on the operation and response store tables.
- Encrypt sensitive data at rest and in transit.
- Do not log raw requests, passwords, tokens, or response credentials.
- Use HMAC for fingerprints when payloads contain secrets or easily guessable values.
- Keep trace IDs separate from idempotency scopes to observe multiple retries of the same operation.
- Record metrics for duplicate hits, fingerprint conflicts, `UNKNOWN` operations, provider replays, and retry exhaustion.
- Attach correlation IDs to provider resource tags/metadata if supported by the provider.
- Audit replays or manual retries without storing secrets.

Useful metrics:

| Metric | Meaning |
|---|---|
| `broker_idempotency_requests_total` | Total requests classified as new or retry |
| `broker_idempotency_replay_total` | Number of times a stored result was returned |
| `broker_idempotency_conflict_total` | Same scope but different fingerprint |
| `broker_idempotency_in_progress_total` | Number of retries hitting an in-progress operation |
| `broker_operation_unknown_total` | Number of operations with undetermined provider outcomes |
| `broker_provider_duplicate_prevented_total` | Number of times an existing resource was detected before calling create |

## 14. Testing Idempotency

Tests must verify side effects and persisted state, not just HTTP responses.

| Scenario | Expected Outcome |
|---|---|
| Initial provision | One operation and one provider resource |
| Provision retry with same ID and same fingerprint | Does not call create a second time; returns old result or old operation ID |
| Provision with same ID but different plan | `409 Conflict`, does not create a second resource |
| Two identical requests arriving concurrently | Unique constraint allows only one request to reserve; the other replays/sees in-progress |
| Provider create succeeds but response is lost | Retry inspects by correlation ID; does not create a duplicate |
| Broker restart after provider success | Worker/retry reads old operation and recovers provider resource ID |
| Retry while async operation is running | Same operation ID, does not enqueue a new job |
| Update retry with same fingerprint | Does not apply change twice |
| New update after previous operation completed | Creates new operation per version/sequence |
| Bind retry with same binding ID and parameters | Does not create a second user/token/volume |
| Bind with same ID but different consumer | Conflict, does not alter old binding |
| Delete retry after resource is already deleted | Returns `410 Gone` per OSB semantics |
| Provider returns timeout/5xx | `UNKNOWN` or controlled retry; inspect before re-creating |
| Fingerprint contains secret | No secret leaked in database logs or application logs |
| Two replicas processing concurrently | Shared database/lock prevents duplicate side effects |

A concurrency test should run multiple requests simultaneously with the same scope and verify that the mock provider receives only one create command. A crash-recovery test should simulate the provider having created the resource before the broker records the result, then restart/retry and verify the broker recovers the exact provider resource ID.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using trace ID as idempotency key | Retries with a new trace ID create new operations | Use resource ID + operation scope and fingerprint |
| Checking instance ID only in memory | Multiple replicas can create resources concurrently | Unique constraint/atomic reservation in shared store |
| Hashing raw JSON | Different key order produces different fingerprints | Canonicalize before hashing |
| Hashing only `parameters` | Misses plan, service, or consumer affecting side effects | Hash all semantic request fields |
| Storing raw credentials for comparison | Leaks secrets and widens sensitive data scope | Hash/HMAC and secret references |
| Replaying when scope matches but payload differs | Platform receives result of an unrelated request | Return conflict, do not call provider |
| Retrying create immediately after timeout | Provider may have already created the resource | Mark UNKNOWN and inspect by correlation ID |
| Not persisting operation before provider call | Broker crash prevents retries from finding prior progress | Durably reserve operation before side effect |
| Purging operation records too early | Late retries create duplicate resources | Appropriate retention and tombstones |
| Treating all updates using instance ID as one operation | Blocks subsequent valid updates | Use operation sequence/version and fingerprint |
| Polling `last_operation` re-triggers provider job | Side effects run repeatedly | Polling only reads operation store |
| Not making unbind/deprovision idempotent | Retries fail or cleanup stays incomplete | DELETE reaches target state and stores tombstone |

## 16. Implementation Checklist

- [ ] Distinguish resource IDs, request trace IDs, and idempotency scopes.
- [ ] Use `service_instance_id` and `binding_id` as stable OSB identifiers.
- [ ] Include all semantic fields of each operation in the fingerprint.
- [ ] Canonicalize JSON before hashing.
- [ ] Do not store raw secrets in fingerprints, logs, or response stores.
- [ ] Reserve scopes atomically using unique constraints or equivalent mechanisms.
- [ ] Persist operation and fingerprint before calling the provider.
- [ ] Same scope and fingerprint returns the previous result or existing operation ID.
- [ ] Same scope with different fingerprint is rejected.
- [ ] Provider calls use an idempotency key/correlation tag if supported.
- [ ] Provider timeouts/5xx are handled as uncertain outcomes where appropriate.
- [ ] Have outbox/worker recovery or a mechanism to resume operations after restart.
- [ ] Serialize updates by resource/version.
- [ ] Delete retries recognize tombstones and return proper OSB semantics.
- [ ] Retain operation records long enough to support retries and polling.
- [ ] Test concurrent requests, provider timeouts, crash recovery, and multi-replica execution.

## 17. References

- [Open Service Broker API v2.17 Specification](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md)
- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [Spring Cloud Open Service Broker — ServiceInstanceService API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceService.html)
- [Spring Cloud Open Service Broker — ServiceInstanceBindingService API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceBindingService.html)
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [RFC 9110 — HTTP Semantics: Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110#section-9.2.2)

The operation tables, fingerprint coordinator, canonical JSON writer, provider idempotency keys, and outbox in this article are application-built reference designs; they are not mandatory headers or APIs defined by OSB. The broker must uphold the semantics of each OSB endpoint and test against the actual platform.
