# Controlling Two Competing Requests on the Same Instance or Binding

A service broker often receives multiple requests almost simultaneously. The platform may resend a request after a timeout while the first request is still running; two users may update the same service instance at the same time; an application may bind while the platform is deprovisioning the instance; or two workers may resume the same operation after an old lease expires. If each request simply reads state and acts independently, the broker can create duplicate resources, overwrite a newer configuration with stale data, issue credentials for an instance being deleted, or release quota multiple times.

In the `SPRING_CLOUD_SERVICE_BROKER` module, two problems that are frequently conflated must be distinguished:

- **Duplicate requests:** the same business intent sent again, usually due to timeouts or retries. The broker needs idempotency so it does not execute the side effect a second time.
- **Competing requests:** two different intents acting on the same instance or binding concurrently. The broker needs serialization, locking, or optimistic concurrency to determine order and prevent invalid states.

An idempotency key does not solve every race condition on its own. Two requests with different keys can still modify the same instance at the same time. Conversely, database locking alone cannot recognize a retry request after the first response was lost. A reliable design must combine request identification, data constraints, atomic state transitions, and recovery mechanisms for asynchronous work.

## 1. Invariants to Protect

Before selecting a locking mechanism, identify the conditions that must always hold throughout the service instance and binding lifecycle.

| Invariant | Meaning |
|---|---|
| Each instance has at most one active lifecycle-changing operation | Do not run competing provision, update, or deprovision operations on the same instance when they are incompatible |
| An instance undergoing deprovision accepts no new bindings | Do not issue credentials to consumers while the underlying resource is being torn down |
| Deprovision starts only when no blocking bindings remain | Do not delete an instance while bindings are still `CREATING`, `BOUND`, or `UNBINDING` |
| One binding ID represents only one binding within an instance's scope | Do not create two distinct principals/secrets for the same binding identifier |
| A binding cannot be bound and unbound concurrently | Do not return credentials while access is being revoked |
| Current plan changes only after backend confirmation | Do not advertise the target configuration when the actual resource has not transitioned successfully |
| Quota allocation is reserved/released effectively once | Repeated requests must not exceed quota or decrement usage multiple times |
| An old worker cannot overwrite a newer worker's result | An expired lease must not allow the stale worker to continue updating state |

These invariants must be enforced in a shared source of consistency, typically a database or a state coordinator service. Checking within the memory of a single JVM is insufficient when the broker runs multiple replicas.

## 2. Classifying Competing Scenarios

Not every pair of requests requires the same policy:

| Request A | Request B | Risk | Typical Policy |
|---|---|---|---|
| Provision instance X | Provision instance X again with same request key | Creating the resource twice | Idempotency record and request fingerprint |
| Update instance X | Update instance X with different payload | Overwriting configuration or plan | Serialize by instance or reject while an operation is active |
| Bind instance X / binding Y | Bind binding Y again | Creating duplicate principals and secrets | Unique constraint and idempotent replay |
| Bind instance X | Deprovision instance X | Credentials issued during resource deletion | Instance lock and atomic state transition |
| Unbind binding Y | Unbind binding Y again | Repeated revocation or spurious errors | Idempotent unbind based on binding state |
| Bind binding Y | Unbind binding Y | Binding may be created and revoked out of order | Binding lock and conditional state transition |
| Deprovision instance X | Deprovision instance X again | Multiple workers deleting the same resource | Single active operation and tombstone |
| Worker A | Worker B reprocessing the same operation | Stale worker writes late result | Lease, fencing token, and version check |

The first step is identifying the aggregate that needs synchronization. For bind/deprovision, the aggregate is usually the service instance because both operations affect instance state. For credential rotation or unbind, an additional lock at the binding level is needed. Do not lock the entire broker or an entire tenant when only a single instance needs protection.

## 3. Idempotency Keys and Request Fingerprints

An idempotency key identifies a request intent across multiple transmissions. If the client or platform retries the same request, the broker can return the recorded result instead of re-executing side effects.

An idempotency record may contain:

| Field | Purpose |
|---|---|
| `scope` | Unique scope, e.g., tenant + broker + operation type |
| `idempotency_key` | Key sent by caller or generated by broker per integration contract |
| `request_fingerprint` | Normalized hash of business-meaningful payload |
| `resource_id` | Affected instance or binding |
| `operation_id` | Operation created for the request |
| `status` | `RECEIVED`, `IN_PROGRESS`, `COMPLETED`, or `FAILED` |
| `response_reference` | Reference to a replayable result |
| `created_at`, `expires_at` | Retention lifetime of the request trace |

Fingerprints detect a dangerous case: the same idempotency key with a different payload. For example, the first time key `req-123` requested the Basic plan, and the next time that key requested High Availability. This must not be treated as an equivalent retry. The broker must reject the conflict per the defined error mapping and log it with a correlation ID.

Fingerprints should be computed over a canonical representation of business-meaningful fields, not by hashing raw JSON bytes where key order or whitespace can vary. Clearly define which fields enter the fingerprint—such as operation type, instance ID, binding ID, service ID, plan ID, and normalized parameters. Do not log raw secrets or store fingerprints that could expose sensitive values; use HMAC or an appropriately keyed hash if the fingerprint includes sensitive data.

Not every OSB platform sends a standard idempotency key header for every operation. If the protocol does not supply a key, the broker can rely on resource IDs, operation types, current state, and unique constraints to recognize repeated requests. Do not assume a custom header is supported by every platform; if adding a header, document the separate integration contract.

## 4. Difference Between Duplicate Requests and Conflicting Requests

Two requests should only be treated as the same request when they share the same idempotency identifier within the same scope and have equivalent fingerprints.

| Case | Example | Behavior |
|---|---|---|
| Same key, same fingerprint | Retry updating Standard plan to HA | Return the already-created operation/result; do not call backend again |
| Same key, different fingerprint | Same key but different target plan | Reject with idempotency conflict |
| Different key, same resource and same intent | Two independent deprovisions of the same instance | Detect the active deprovision operation and share the business outcome |
| Different key, two incompatible intents | Plan update and deprovision on the same instance | Serialize or reject the second request based on state |
| Different resource | Bind two different binding IDs on the same instance | May run in parallel if backend and policy allow, while still checking instance state |

Do not use fingerprints as a replacement for authorization. A request identical to a previous one must still be authenticated and checked to verify the caller has permission to view the replayed result. Nor is an idempotency record a bearer token.

## 5. Locking by Instance and Binding

A direct way to serialize operations is locking by aggregate:

- Lock the instance when changing lifecycle state or deciding whether to allow bind/deprovision.
- Lock the binding when changing that binding's state or credentials.
- Use an operation lock when a worker updates checkpoints or terminal results.

Lock ordering conventions must be consistent. One example:

1. Lock the instance.
2. Lock the binding by binding ID if the operation involves a binding.
3. Lock the operation or quota allocation in a prescribed order.

If two threads lock the same resources in opposite orders, the database may detect a deadlock. A global ordering reduces this risk.

Do not hold row locks while calling external database APIs, the Kubernetes API, a secret manager, or cloud providers. Transactions should stay short: check state, write reservation/operation, transition state, and commit. Remote work runs after commit via workers/outbox.

## 6. Pessimistic Locking with Database Transactions

Pessimistic locking locks the instance record while the transaction checks and updates state. Example with JPA:

~~~java
public interface ServiceInstanceRepository
        extends JpaRepository<ServiceInstanceEntity, String> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from ServiceInstanceEntity i where i.id = :id")
    Optional<ServiceInstanceEntity> findByIdForUpdate(
            @Param("id") String id);
}
~~~

An application service can reserve a binding as follows:

~~~java
@Transactional
public BindingReservation reserveBinding(
        String instanceId,
        String bindingId,
        String tenantId) {

    ServiceInstanceEntity instance =
            instanceRepository.findByIdForUpdate(instanceId)
                    .orElseThrow(InstanceNotFoundException::new);

    accessPolicy.verifyTenant(tenantId, instance);

    if (instance.getStatus() != InstanceStatus.ACTIVE) {
        throw new InstanceNotBindableException();
    }

    return bindingRepository.insertCreating(
            instanceId, bindingId, tenantId);
}
~~~

Deprovision uses the same instance lock:

~~~java
@Transactional
public DeprovisionReservation reserveDeprovision(String instanceId) {
    ServiceInstanceEntity instance =
            instanceRepository.findByIdForUpdate(instanceId)
                    .orElseThrow(InstanceNotFoundException::new);

    if (instance.getStatus() == InstanceStatus.DEPROVISIONING) {
        return operationRepository.findActiveDeprovision(instanceId)
                .map(DeprovisionReservation::existing)
                .orElseThrow(OperationStateException::new);
    }

    if (instance.getStatus() != InstanceStatus.ACTIVE) {
        throw new InvalidInstanceStateException();
    }

    if (bindingRepository.existsBlockingDeprovision(instanceId)) {
        throw new BindingsExistException();
    }

    instance.setStatus(InstanceStatus.DEPROVISIONING);
    DeprovisionOperation operation =
            operationRepository.create(instanceId);
    outboxRepository.append(operation.toEvent());

    return DeprovisionReservation.created(operation);
}
~~~

The entities, enums, and repository methods in the example are application models. Two transactions locking the same instance will be serialized. If bind commits first, deprovision sees the `CREATING`/`BOUND` binding and rejects. If deprovision commits first, bind sees the `DEPROVISIONING` state and is rejected.

Pessimistic locks work well when contention is frequent and transactions are brief. In exchange, requests may have to wait for locks; timeouts, lock-wait monitoring, and avoiding long-running transactions are essential. Exact lock behavior also depends on the database, isolation level, and query structure.

## 7. Optimistic Locking and Compare-and-Set

Optimistic locking fits when contention is lower and holding locks during reads is undesirable. The record carries a version column:

~~~java
@Entity
public class ServiceInstanceEntity {

    @Id
    private String id;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private InstanceStatus status;

    private String currentPlanId;
}
~~~

When two transactions both read version 7, only one transaction can write the new version. The other transaction encounters an optimistic locking conflict and must re-read state before deciding what to do.

With SQL compare-and-set, updates can be conditional:

~~~sql
UPDATE service_instance
SET status = 'DEPROVISIONING',
    version = version + 1
WHERE id = :instance_id
  AND status = 'ACTIVE'
  AND version = :expected_version;
~~~

If the updated row count is 1, the transaction won the state transition. If 0, the state or version changed; do not proceed with cleanup as if the update succeeded. Re-read the instance and handle the request according to the new state.

Optimistic locking does not automatically protect a dependent condition living in the binding table. If deprovision checks for no bindings and then updates the instance without locking the shared aggregate or using an equivalent serialization mechanism, a bind transaction can still insert a binding between the two steps. You can use a parent-row lock, appropriate constraints/triggers, sufficiently strong transaction isolation, or a command coordinator to protect multi-table invariants.

## 8. Unique Constraints as the Final Line of Defense

Checking in code before inserting can be bypassed when two requests execute concurrently. Database constraints enforce uniqueness even across multiple replicas.

Example constraints:

~~~sql
ALTER TABLE service_binding
ADD CONSTRAINT uq_binding_instance_id
UNIQUE (instance_id, binding_id);

CREATE UNIQUE INDEX uq_active_instance_lifecycle_operation
ON broker_operation (instance_id)
WHERE status IN ('PENDING', 'IN_PROGRESS')
  AND operation_type IN ('PROVISION', 'UPDATE', 'DEPROVISION');
~~~

This is an example using partial index syntax; support depends on the database engine. On other RDBMSs, you can use generated columns, a separate active-operation table, or an equivalent constraint. Precisely define which operations must not run in parallel; it is not always necessary to forbid every operation type if independent operations are allowed concurrently.

When a constraint is violated, the application service must identify the conflict type:

- Binding with the same instance/ID already exists: read the existing record, verify consumer and fingerprint, then replay or report a conflict.
- Active operation already exists: locate the running operation and return the appropriate result.
- Other data conflicts: do not turn every unique error into a successful retry.

Unique constraints do not replace authorization checks or business validation. They protect structural invariants, while the application service determines the semantic meaning of a conflict.

## 9. Handling Bind Competing with Deprovision

Bind and deprovision both affect the instance and must synchronize on the instance lock.

| Winning Transaction | Outcome |
|---|---|
| Bind creates binding reservation first | Deprovision sees a non-terminal binding and rejects per OSB semantics, typically `422` |
| Deprovision transitions instance to `DEPROVISIONING` first | Bind must not create a new reservation or credentials |
| Both read `ACTIVE` without locking/constraints | A binding can be created after cleanup has started; this race is unacceptable |

Bind flow:

1. Lock the instance.
2. Check `ACTIVE` state, tenant, service capability, and bind permissions.
3. Insert binding in `CREATING` state with unique key.
4. Write operation/outbox if background processing is needed.
5. Commit transaction.
6. Create principal/secret on the backend.
7. Update binding to `BOUND` and persist credential reference.

Deprovision flow:

1. Lock the same instance.
2. Check there are no blocking bindings, including `CREATING` and `UNBINDING`.
3. Transition instance to `DEPROVISIONING`.
4. Create operation and outbox within the transaction.
5. Commit before invoking backend cleanup.

If bind created a `CREATING` reservation before the worker finished creating the user, deprovision must still treat that reservation as an existing binding. If bind fails, compensating cleanup must confirm no principal/secret remains before transitioning the binding to a non-blocking terminal state.

## 10. Handling Two Update Requests on the Same Instance

Two different update requests can both read the current plan as Basic. Request A transitions Basic to Standard; request B transitions Basic to High Availability. If both send backend commands, the outcome can depend on completion order and the broker may record the wrong final plan.

Two common strategies exist:

- **Serialize:** only one update may be active on an instance; the second request waits or is rejected with a conflict.
- **Optimistic compare:** the request carries the expected current version/plan; accepted only if state has not changed. Later requests must re-read and recompute the transition.

With OSB, do not assume the platform always sends an instance version. The broker can use an internal version in its state store to control concurrency. If a second update arrives while the first update is `IN_PROGRESS`, it is usually best to reject with a state conflict error or ask the caller to retry later, rather than arbitrarily queuing two plan changes.

When an update succeeds, update `currentPlanId` and current parameters in the same transaction that writes the terminal operation. During the update, store `targetPlanId` separately. Never let worker A overwrite worker B's result if lease or operation ownership has changed.

## 11. Duplicate Bind vs. Two Different Bindings

Two bind requests with the same `binding_id` must be treated as the same logical binding if the instance, consumer, and configuration are compatible. The broker can return the same binding response as permitted by how secrets are stored. If the binding ID belongs to a different consumer or instance, reject with a conflict.

Two bind requests with two different binding IDs on the same instance can be allowed concurrently if:

- The instance is still `ACTIVE`.
- The plan permits binding.
- The tenant still has quota or binding-count headroom.
- The backend supports creating multiple principals concurrently.
- No update/deprovision operation is changing access conditions.

Even when parallelism is allowed, control quotas and binding counts with atomic reservations or constraints. Do not rely on counting bindings before inserting if two transactions can cross the threshold together.

Example enforcing a maximum limit of 20 bindings:

~~~sql
UPDATE service_instance
SET binding_count = binding_count + 1,
    version = version + 1
WHERE id = :instance_id
  AND status = 'ACTIVE'
  AND binding_count < 20;
~~~

If the update affects zero rows, the instance is no longer `ACTIVE` or has hit the limit. Inserting the binding must occur in the same transaction; if the insert fails, roll back the counter. If using a denormalized counter, periodically reconcile against binding records to detect drift.

## 12. Unbind Competing with Bind or Deprovision

Unbind and bind on the same binding ID need to lock the binding record. If unbind transitions the state to `UNBINDING` first, a repeated bind request must not reissue credentials while old permissions are being revoked. If a bind reservation is `CREATING`, unbind must follow the policy for incomplete bindings and ensure any partially created principal is cleaned up.

Deprovision must treat `UNBINDING` as a blocking binding. Only when the backend confirms the principal/token has been revoked does the binding transition to `UNBOUND` and stop blocking deprovision.

A transition rule table:

| Current State | Request | Next State / Response |
|---|---|---|
| No binding | Bind | Create `CREATING` reservation |
| `CREATING` | Bind with same fingerprint | Return in-progress operation or continue same workflow |
| `BOUND` | Bind with same fingerprint | Replay binding response per policy |
| `BOUND` | Unbind | Transition to `UNBINDING` and revoke |
| `UNBINDING` | Repeated unbind | Track the same operation; do not revoke in parallel |
| `UNBOUND` | Repeated unbind | Return revoked result per defined semantics |
| `UNBINDING` | Bind | Reject until unbind finishes |

## 13. Transactional Outbox and Worker Coordination

A database transaction cannot encompass an external cloud API. If the broker commits state but fails to send the message, the worker never knows it needs to run; if it sends the message before commit and the transaction rolls back, the worker may process a non-existent operation.

The transactional outbox closes this gap:

1. Within the same transaction, write the state transition, operation record, and outbox event.
2. Commit.
3. The publisher reads the outbox and delivers the event at least once.
4. The consumer writes an inbox/dedup record keyed by event ID or operation ID.
5. The worker executes idempotent steps and persists checkpoints.

The outbox event should carry the operation ID, aggregate ID, event type, and version. Consumers must skip already-processed events or detect stale versions. Because message brokers typically deliver at-least-once, workers need idempotency at both the operation and adapter levels.

## 14. Leases, Fencing Tokens, and Stale Workers

Leases allow another worker to take over an operation when the current worker dies or stops renewing. However, lease expiration does not immediately halt the old process. Worker A can be paused, its lease expires, worker B claims the operation and starts processing; then A wakes up. If A still writes state, two workers control one operation simultaneously.

Fencing tokens solve this problem. Each time an operation is claimed, the coordinator issues a monotonically increasing token. Every state update must include the current token; stale tokens are rejected.

~~~text
Worker A claims operation -> fencing token 41
Worker A is paused, lease expires
Worker B claims operation -> fencing token 42
Worker B updates checkpoint with token 42 -> accepted
Worker A resumes, writes with token 41 -> rejected
~~~

Tokens must be checked at the authoritative state store. Keeping the token only in worker memory has no effect. If the backend supports versions/etags or idempotency keys, pass the operation ID/fencing token to the backend to prevent stale commands from overwriting newer resources. If the backend does not support fencing, the new worker must reconcile actual state before proceeding.

## 15. Retries, Conflicts, and Backoff

Not every concurrency error should be retried immediately:

| Error | Behavior |
|---|---|
| Duplicate request with same key/fingerprint | Replay existing operation or result |
| Same key, different fingerprint | Reject conflict; do not auto-retry |
| Optimistic locking conflict | Re-read state; re-evaluate business conditions |
| Active operation unique constraint | Locate existing operation and apply policy |
| Lock timeout | May retry boundedly with backoff and jitter |
| Instance is `UPDATING`/`DEPROVISIONING` | Reject or ask to retry later; do not spin-retry |
| Backend timeout after side effect | Reconcile before re-sending command |
| Authorization/validation failure | Do not auto-retry unless input or permissions change |

Backoff should be bounded with jitter so multiple retries do not spike at the same instant. Classify errors into transient vs. permanent. Never hold database locks during backoff; transactions finish before waiting for a retry.

## 16. Integrating with Spring and the Reactive Model

With Spring, you can use `@Transactional` and JPA pessimistic/optimistic locking if the state store is a relational database. With R2DBC, use a reactive transaction manager and check the locking/versioning capabilities of the database driver; never call blocking repositories on a reactive event loop.

Key implementation principles:

- The application service coordinates state transitions and transaction boundaries.
- Repositories provide atomic updates, locks, or version checks.
- OSB handlers translate request models into commands and map business errors.
- Outbox publishers and workers run outside HTTP requests.
- Infrastructure adapters use operation IDs and resource ownership metadata to perform idempotent calls.
- Response mappers do not decide concurrency; they merely reflect application service outcomes.

Do not use `synchronized` or `ReentrantLock` as the sole mechanism for a multi-replica broker. Those locks are effective only within a single process and vanish on restart. You may use them to reduce local contention, but shared database constraints/transactions or a shared coordinator must still protect invariants.

## 17. Testing Two Competing Requests

Sequential tests cannot prove concurrency safety. You need to execute truly concurrent requests using barriers/latches or a test harness that controls synchronization points.

| Test Case | Invariant to Verify |
|---|---|
| Two provision requests with same idempotency key | Only one logical resource and one operation created |
| Same key but different payload | One request succeeds; the other gets an explicit conflict |
| Two different updates on the same instance | No two incompatible lifecycle operations active together |
| Bind and deprovision on the same instance | No `BOUND`/`CREATING` binding once instance is `DEPROVISIONING` |
| Two binds with same binding ID | Only one binding record and one principal |
| Two different binding IDs on the same instance | Does not exceed quota or max bindings |
| Bind and unbind on the same binding | No credentials returned once revocation wins |
| Two unbinds on the same binding | Principal revoked idempotently; state transitions to terminal once |
| Worker A lease expires, worker B takes over | Worker A cannot write state with stale fencing token |
| Duplicate outbox event delivery | Worker does not repeat unsafe side effects |
| Lock timeout | Transaction rolls back cleanly without corrupt intermediate state |
| Backend timeout after resource creation | Retry reconciles existing resource instead of creating a duplicate |

Tests should verify both the response and database/backend state. For example, two bind requests could both receive HTTP 200 while still creating two database users; checking only HTTP status misses the bug. Use integration tests against a database with real transactions/locking to validate unique constraints and isolation levels.

## 18. Concurrency Observability and Operations

Useful metrics:

- Number of deduplicated requests and idempotency conflicts.
- Number of optimistic lock conflicts, unique constraint conflicts, and lock timeouts.
- Lock wait time per instance/binding.
- Number of active lifecycle operations per instance.
- Number of bindings stuck in `CREATING`, `UNBINDING`, or retryable states for too long.
- Number of worker lease expirations and stale fencing token rejections.
- Number of pending outbox events, oldest event age, and delivery attempts.
- Number of backend retries/reconciliations after timeouts.

Logs should include correlation ID, operation ID, instance ID, binding ID, and version/fencing token when investigating issues. Never log credentials or raw parameters. Alert when an instance has an abnormal count of active operations, a binding is stuck in an intermediate state, or the outbox backs up for too long.

## 19. Common Mistakes

- Using an idempotency key without locking or controlling resource state.
- Using row locks without recognizing retry requests after a timeout.
- Using in-JVM locks for a multi-replica deployment.
- Checking for no bindings and then transitioning the instance to `DEPROVISIONING` in two separate transactions.
- Holding a database transaction open while calling a cloud API.
- Treating every unique constraint violation as a valid duplicate request.
- Immediately retrying every optimistic lock conflict without re-reading state.
- Using leases without fencing/versioning to block stale workers.
- Assuming a message queue delivers only once and skipping deduplication.
- Checking only HTTP responses without inspecting actual resources and the state store.

## Conclusion

Controlling two competing requests requires protecting the state of service instances and bindings in a shared, consistent source of truth. Idempotency keys paired with request fingerprints handle retries; row locks or optimistic versioning serialize conflicting mutations; unique constraints protect identifiers and active operations; state transitions with an outbox let workers resume safely after failures. For asynchronous operations, leases must be paired with fencing tokens or version checks so stale workers cannot overwrite newer workers. When invariants are tested with parallel requests and real backend state, a Spring Cloud service broker can handle retries, multiple replicas, and competing bind/update/deprovision operations without creating duplicate resources or corrupting the service lifecycle.
