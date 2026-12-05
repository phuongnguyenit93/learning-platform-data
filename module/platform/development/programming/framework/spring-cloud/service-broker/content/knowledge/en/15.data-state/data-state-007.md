# Optimistic Locking, Unique Constraints, and Concurrency Control

## Objective and context

A service broker receives many requests from the platform, workers, and operational processes. Requests can act concurrently on the same service instance or binding. For example, the platform sends two provision requests nearly simultaneously with the same instance ID; a worker is updating a plan while a user requests deprovision; two workers process the same message redelivered by a queue; or two unbind requests revoke the same credential simultaneously.

If the broker merely reads state and updates it without synchronization, both requests may believe they are the sole authorized actor. Consequences can include creating duplicate resources, overwriting new configuration with stale data, running two operations on one instance, or deleting resources while another workflow is using them.

In the Spring Cloud Service Broker module, state data is the foundation for safely executing the Open Service Broker API (OSB API) contract. This lesson focuses on three coordinating mechanisms:

- **Optimistic locking:** detects that a record has been modified since it was read.
- **Unique constraints:** lets the database prevent two transactions from creating duplicate identifiers.
- **Concurrency control:** ensures state transitions, operations, and side effects are coordinated under a consistent rule set.

After this lesson, you will be able to design version fields, unique indexes, conditional updates, conflict handling in Spring Data/JPA or SQL, coordination between workers and HTTP requests, and safe retries when contention occurs.

## 1. Concurrent update scenarios in a service broker

A broker has multiple writers:

- OSB API receiving provision, update, deprovision, bind, or unbind.
- Workers processing asynchronous operations.
- Outbox publisher dispatching events.
- Reconciliation aligning broker and backend state.
- Administrative tools requesting retries or manual intervention.

These components can run across multiple application instances. A `synchronized` variable in the JVM only protects threads inside the same process; it does not coordinate multiple pods, workers, or broker instances.

### 1.1. Two provision requests with the same instance ID

Suppose two PUT provision requests arrive together with `instance_id = instance-100`:

1. Request A queries and finds no instance.
2. Request B also queries and finds no instance.
3. A inserts the record and calls the backend to create the database.
4. B also inserts a record or calls the backend.
5. The broker may create two backend resources for the same instance ID.

Pre-checking with `SELECT` is not enough to prevent race conditions. Both transactions can simultaneously read "does not exist". The database needs a unique constraint so only one transaction can create that identifier record.

### 1.2. Worker overwriting newer state

Suppose a worker reads an instance at version 5, state `READY`. While the worker calls the backend, another request transitions the instance to `DEPROVISIONING` and saves version 6. If the old worker writes state `READY` without checking version, it can resurrect an instance being deleted.

This is a lost update: a newer update is overwritten by a process holding stale data.

### 1.3. Two incompatible operations running concurrently

An update request and a deprovision request may start on an instance together. Without conditional state transitions, both operations could be accepted and call the backend. The outcome then depends on external API completion order and is very difficult to recover from.

The broker needs to define which operations may run concurrently. For most lifecycle-modifying actions on the same instance, a simple and safe rule is allowing only one active lifecycle operation at a time.

~~~mermaid
flowchart TD
    A[Update Request] --> R[(Service Instance)]
    B[Deprovision Request] --> R
    R --> C{Conditional state transition}
    C -->|One request wins| D[Operation accepted]
    C -->|Other request| E[Conflict or return current operation]
    D --> W[Worker / Backend]
~~~

## 2. How does optimistic locking work?

Optimistic locking assumes conflicts are infrequent. Instead of locking a row for the entire processing duration, the broker stores a version number or timestamp version. When updating, the broker requires the version in the database to still equal the version it read.

Example record:

| instance_id | state | current_plan_id | version |
|---|---|---|---:|
| instance-100 | READY | plan-standard | 5 |

The worker reads version 5. Another request updates the record and increments version to 6. When the stale worker writes back with `version = 5`, the database updates zero rows. The worker knows the data has changed and must re-read to decide the next step.

### 2.1. Updating by version in SQL

A conditional `UPDATE` statement:

~~~sql
UPDATE service_instance
SET state = 'UPDATING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE instance_id = :instanceId
  AND version = :expectedVersion
  AND state = 'READY';
~~~

Result:

- One row updated: the request won the race and the state transition succeeded.
- Zero rows updated: the instance is no longer at the expected version or state; re-read and classify the conflict.

Do not treat 0 updated rows as a generic system error. It may be a valid business conflict: another operation modified the instance, the instance is no longer `READY`, or the record was deleted.

### 2.2. @Version in JPA

For Spring applications using JPA, you can declare a version field with the `@Version` annotation:

~~~java
@Entity
@Table(name = "service_instance")
public class ServiceInstanceEntity {

    @Id
    @Column(name = "instance_id", nullable = false)
    private String instanceId;

    @Column(name = "service_id", nullable = false)
    private String serviceId;

    @Column(name = "current_plan_id", nullable = false)
    private String currentPlanId;

    @Enumerated(EnumType.STRING)
    @Column(name = "state", nullable = false)
    private InstanceState state;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    // getters, setters, and domain methods
}
~~~

When the entity is updated, the JPA provider generates a conditional `UPDATE` matching the old version and increments it. If another transaction already updated the entity, the current transaction may receive `OptimisticLockException` or a Spring-translated equivalent such as `ObjectOptimisticLockingFailureException`.

A few notes:

- The version field must be managed by the persistence provider; do not manually increment version in domain code when using `@Version`.
- Do not fetch an old entity and merge it much later without handling conflicts.
- Never hold a transaction open while calling cloud APIs or database backends.
- Version must be re-read from the database after another transaction modifies the record.
- For bulk `UPDATE`s via JPQL or native SQL, manage version explicitly because bulk operations usually bypass entity dirty checking.

### 2.3. Optimistic locking in R2DBC or plain SQL

If the broker uses reactive persistence or R2DBC, JPA `@Version` may not be used. The principle remains the same: `UPDATE` conditioned on version and state, then check the affected row count.

Example:

~~~sql
UPDATE service_instance
SET state = :newState,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE instance_id = :instanceId
  AND version = :expectedVersion
  AND state = :expectedState;
~~~

The core lies not in the annotation, but in the atomicity of compare-and-update inside the database. Never perform a `SELECT` of the version followed by an unconditional `UPDATE` in two separate round trips.

## 3. Unique constraints as the final safeguard

A unique constraint guarantees that a set of values appears only once within its defined scope. It is enforced by the database even when multiple application instances write concurrently.

Example:

~~~sql
CREATE TABLE service_instance (
    instance_id VARCHAR(128) NOT NULL,
    platform_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    service_id VARCHAR(128) NOT NULL,
    current_plan_id VARCHAR(128) NOT NULL,
    state VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT pk_service_instance PRIMARY KEY (instance_id),
    CONSTRAINT uq_platform_instance UNIQUE (platform_id, instance_id)
);
~~~

In the example, primary key `instance_id` already guarantees global ID uniqueness. The unique constraint on `(platform_id, instance_id)` is redundant if `instance_id` is truly a global primary key; it is shown to illustrate two modeling choices. In real designs, pick one clear rule:

- If the broker manages a global ID namespace, `instance_id` can be the primary key.
- If the broker needs to isolate IDs per platform, use a composite primary key or `unique(platform_id, instance_id)`.

Do not create both constraints if they add no necessary protection.

### 3.1. Unique constraint for bindings

Binding ID is usually identified within the context of a service instance. You can use:

~~~sql
CREATE TABLE service_binding (
    instance_id VARCHAR(128) NOT NULL,
    binding_id VARCHAR(128) NOT NULL,
    platform_id VARCHAR(128) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    state VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT pk_service_binding
        PRIMARY KEY (instance_id, binding_id)
);
~~~

If the broker has multiple platforms or requires another identifier scope, adjust the key to match the actual namespace. Importantly, two concurrent bind requests with the same binding identity must not create two backend principals.

### 3.2. Unique constraint for idempotency keys

An operation may be received multiple times due to platform retries. The broker can store an idempotency key or request fingerprint:

~~~sql
CREATE TABLE idempotency_record (
    platform_id VARCHAR(128) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_fingerprint VARCHAR(128) NOT NULL,
    operation_id VARCHAR(128) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_platform_idempotency
        UNIQUE (platform_id, idempotency_key)
);
~~~

If the same key is sent with a different fingerprint, the broker must reject it because the client is reusing the key for a different request. If key and fingerprint match, the broker can return the already-recorded operation.

Not every OSB request carries a standard platform-supplied idempotency key header. The broker can use OSB resource identifiers, request fingerprints, and unique constraints to achieve idempotency. If adding a custom key, document how clients use it.

### 3.3. Why is SELECT before INSERT insufficient?

The following pattern is unsafe under concurrency:

~~~java
if (!repository.existsByInstanceId(instanceId)) {
    repository.save(newInstance);
}
~~~

Two requests can both receive `false`. A unique constraint in the database is the final barrier preventing duplicates. Application code needs to catch constraint violation errors and translate them into appropriate business outcomes.

Do not remove a unique constraint just because a concurrency test failed. Check transaction boundaries and how `DuplicateKeyException` or `DataIntegrityViolationException` is handled.

## 4. Controlling state transitions with compare-and-set

Optimistic locking on an entity protects records from lost updates. However, the broker also needs to enforce business rules: allowing transitions only from one specific state to another.

For example, allow starting an update only when the instance is `READY`:

~~~sql
UPDATE service_instance
SET state = 'UPDATING',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE instance_id = :instanceId
  AND state = 'READY'
  AND version = :expectedVersion;
~~~

This is the compare-and-set (CAS) pattern: update only if the current values still match the read conditions.

If the updated row count is 0, the broker must not call backend update. Re-read the state:

- If state is already `UPDATING` with a matching operation, return the current operation or conflict per contract.
- If state is `DEPROVISIONING`, reject the update.
- If state is `FAILED`, apply recovery policy or require intervention.
- If the instance no longer exists, return not found/gone per the OSB API version.

### 4.1. State transition table

A transition table helps prevent scattered logic:

| Current state | Requested operation | Next state | Result |
|---|---|---|---|
| READY | UPDATE | UPDATING | Accepted if CAS succeeds |
| READY | DEPROVISION | DEPROVISIONING | Accepted if CAS succeeds |
| READY | BIND | READY + new binding | Accepted if binding key does not exist yet |
| UPDATING | DEPROVISION | Per policy | Wait for update or cancel in a controlled way |
| DEPROVISIONING | UPDATE | Unchanged | Reject/conflict |
| DELETED | DEPROVISION | DELETED | Idempotent per policy |
| PROVISIONING | DEPROVISION | Per policy | Coordinate cancellation or wait for provision |

Not every transition changes instance state. Bind and unbind have their own states on `service_binding`. If bindings are managed independently, avoid updating the instance version for every binding change unless the domain model requires it. Doing so can create unnecessary contention between independent consumers.

### 4.2. Recording the operation alongside the state transition

When starting a lifecycle operation, changing state and creating the operation should happen in the same database transaction. You can add a unique constraint so only one operation is active on an instance for mutually exclusive operation groups.

Conceptual example:

~~~sql
CREATE TABLE broker_operation (
    operation_id VARCHAR(128) PRIMARY KEY,
    instance_id VARCHAR(128) NOT NULL,
    operation_type VARCHAR(32) NOT NULL,
    state VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP
);
~~~

A partial unique index on active operations can be used if the database supports it:

~~~sql
CREATE UNIQUE INDEX uq_active_instance_operation
ON broker_operation(instance_id)
WHERE state IN ('PENDING', 'RUNNING', 'RETRY_WAIT');
~~~

Partial index syntax depends on the database. For engines without partial indexes, use a separate `active_operation` table or an `active_instance_id` column managed via constraints. Never rely on `SELECT` active operation followed by `INSERT` without a concurrency constraint.

## 5. Transaction boundaries and backend calls

Optimistic locking and unique constraints protect broker data, but do not create a distributed transaction between the broker database and the resource backend.

Do not do the following:

1. Open a database transaction.
2. Read the entity and lock the row.
3. Call the cloud API for several minutes.
4. Update the entity.
5. Commit.

This holds connections and locks far too long, causing bottlenecks when the backend is slow. If the process dies after the cloud creates the resource but before commit, the transaction rolls back while the backend resource still exists.

A better model:

1. Short transaction: validate, CAS state transition, create operation and outbox event.
2. Commit transaction.
3. Worker receives event and calls backend.
4. Worker saves external resource reference and progress in a separate transaction.
5. Worker updates operation and instance using version/CAS.
6. On failure, retry or compensate per workflow.

~~~mermaid
sequenceDiagram
    participant API as OSB API
    participant DB as Broker DB
    participant Q as Outbox / Queue
    participant W as Worker
    participant BE as Backend

    API->>DB: CAS READY -> UPDATING
    API->>DB: Insert operation + outbox
    DB-->>API: Commit
    API-->>API: Return accepted response
    Q->>W: Operation event
    W->>DB: Claim operation with lease
    W->>BE: Apply resource change
    BE-->>W: Result
    W->>DB: Persist result with version check
~~~

If the worker loses write authority because the version changed, it must stop and re-read state. Never overwrite a newer transition.

## 6. Handling conflicts in Spring

### 6.1. OptimisticLockException

With JPA, a transaction may receive `OptimisticLockException` when the database version differs from the entity's held version. Spring can translate this exception into an appropriate `DataAccessException`.

How to handle:

- Roll back the current transaction.
- Re-read the entity in a new transaction.
- Determine the new state and current operation.
- If the request was already processed by another process, return the current result.
- If the request is still valid, recompute the command and attempt a new transition.
- If no longer valid, return a conflict or business error.

Never blindly retry the same `UPDATE` statement with the old version. It will keep failing.

### 6.2. Unique constraint violation

When two requests concurrently `INSERT` an instance or binding, one transaction may succeed while the other receives a unique constraint error.

Example handling in an application service:

~~~java
public ProvisionDecision acceptProvision(ProvisionCommand command) {
    try {
        return transactionTemplate.execute(status ->
                createInstanceAndOperation(command)
        );
    } catch (DuplicateKeyException conflict) {
        return resolveExistingProvision(command);
    }
}
~~~

This is pseudocode. Catch the exception outside the rolled-back transaction; do not keep querying inside a transaction marked rollback-only.

`resolveExistingProvision` must read the winning record:

- If service ID, plan ID, and request fingerprint match, return the current result or operation.
- If the instance ID matches but request content differs, return a conflict.
- If the record belongs to another platform/tenant, handle according to security policy without leaking data.

### 6.3. Don't turn every conflict into a retry

There are two types of conflicts:

- **Transient conflict:** another worker just updated the version; you can re-read and retry if business rules still permit.
- **Business conflict:** the instance is `DEPROVISIONING` or the request asks for an invalid plan; retrying will not improve things.

Retry only when a clear condition permits retrying. Otherwise, fail fast so the platform or user can adjust.

## 7. Concurrency control between requests and workers

A broker may receive a `DELETE` from the platform while a worker is provisioning. If the request handler and worker do not share the same state transition mechanism, they may call the backend simultaneously.

One approach:

- Every lifecycle change must claim an operation via transaction and CAS.
- Each instance has at most one active lifecycle operation from mutually exclusive groups.
- Workers must verify `operation_id` and version before applying each critical step.
- Backend adapters must receive a stable idempotency key.
- When deprovision is accepted, an older provision worker must detect the state change and stop or transition to compensation per policy.

Example worker check before executing the next step:

~~~java
if (!operationRepository.isCurrentOwner(
        operation.id(),
        operation.leaseToken(),
        operation.expectedInstanceVersion())) {
    throw new StaleOperationException(operation.id());
}
~~~

This is an illustrative check. It can be implemented using leases, fencing tokens, versions, or a combination. The check must be atomic with the claim or state update; an independent `SELECT` before calling the backend still leaves a race window.

### 7.1. Leases and fencing tokens

A lease grants a worker permission to process an operation for a bounded duration. A fencing token is a monotonically increasing number attached to each claim. The backend or persistence layer can reject operations from a worker holding an older token.

Example:

| Claim | Worker | Fencing token |
|---|---|---:|
| Attempt 1 | worker-A | 41 |
| Attempt 2 after lease expiration | worker-B | 42 |

If `worker-A` resumes after `worker-B` has claimed, updates with token 41 must be rejected. A lease alone is not sufficient because an older worker may still be running after being paused or disconnected.

## 8. Binding concurrency and idempotency

Bindings also need their own unique constraints and state transitions. Two bind requests with the same binding ID must not create two backend principals.

A constraint can be:

~~~sql
ALTER TABLE service_binding
ADD CONSTRAINT uq_instance_binding
UNIQUE (instance_id, binding_id);
~~~

If binding IDs are globally unique within the broker, `unique(binding_id)` can be used. Choose scope based on the identifier commitment between platform and broker.

When binding:

1. Verify the instance is `READY` and belongs to the tenant.
2. Insert the binding in state `BINDING` under the unique key.
3. Record an operation or event if binding requires an internal background workflow.
4. Create the backend principal with an idempotency key tied to the binding ID.
5. Save the secret reference and backend principal ID.
6. Transition the binding to `BOUND` via version/CAS.

When unbinding:

1. Transition `BOUND` to `REVOKING` via CAS.
2. Revoke the backend principal.
3. Mark `UNBOUND`.
4. Duplicate requests receive the current state and never revoke a different principal by mistake.

If two requests bind simultaneously and one wins the unique constraint, the losing request must inspect the existing binding and determine whether to return the existing binding or conflict. Never create new credentials before claiming the binding identity.

## 9. Unique constraints for the resource ledger and outbox

Auxiliary tables also need constraints to prevent duplicate events or resource references:

~~~sql
ALTER TABLE managed_resource
ADD CONSTRAINT uq_operation_step_resource
UNIQUE (operation_id, step_key);
~~~

~~~sql
ALTER TABLE outbox_event
ADD CONSTRAINT uq_outbox_event_id
UNIQUE (event_id);
~~~

If each operation step records only one resource of a given resource type, `unique(operation_id, step_key)` prevents two workers from saving two different results. If one step can create multiple resources, use a sequence or a separate resource key instead of an overly strict constraint.

Outbox events have a stable `event_id`. The publisher may resend an event if the process dies after publishing but before marking published. Consumers use `event_id` or `operation_id` to detect duplicate messages.

Unique constraints protect broker data; backend adapters still need idempotency keys or lookups to avoid creating duplicate resources in external systems.

## 10. Choosing optimistic or pessimistic locking?

Optimistic locking fits when conflicts are rare and transactions are short. Pessimistic locking fits when conflicts are frequent or a data region must be serialized within a short transaction.

| Criterion | Optimistic locking | Pessimistic locking |
|---|---|---|
| Mechanism | Compares version on update | Locks row or resource inside transaction |
| When suitable | Read-heavy, write-light, low contention | High write contention, serialization needed |
| Cost | May require retries on conflict | May wait on locks and hold connections |
| Risk | Incorrect retries can overwrite logic | Deadlocks, lock timeouts, contention |
| Scope | Version on the record | Lock managed by the database |
| Long backend calls | Does not hold transaction open | Must not hold lock during external API calls |

For service brokers, optimistic locking is usually a good default for instances and operations because long backend calls should stay outside database transactions. Pessimistic locks can be useful in short transactions when claiming operations or updating a tightly coupled group of rows.

Never use `SELECT FOR UPDATE` and then call a cloud API before committing. That holds locks for an uncontrolled duration.

## 11. Designing safe retries after conflicts

Retries must begin by re-reading the latest state and recomputing the decision. Never repeat external side effects solely because a database update hit a conflict.

A retry workflow:

1. Roll back the conflicted transaction.
2. Read the latest instance, operation, and resource ledger.
3. Verify whether the request is still valid.
4. Determine whether the previous backend step already ran.
5. If the backend side effect may have occurred, query by idempotency key or external reference.
6. Start a new transaction with the new expected version.
7. Attempt the state transition via CAS.
8. Dispatch new work only after the transaction commits.

For example, a worker calls the backend to create a database successfully, but updating the version fails because another request already deprovisioned the instance. The worker must not create the database again. It must read the current state, detect that the instance is being deleted, and move the newly created resource to compensation or cleanup per policy.

### 11.1. Limiting retry attempts

Continuous optimistic conflict retries can cause livelock when many requests contend. You should:

- Cap the number of retries.
- Use short backoff with jitter if conflicts can resolve on their own.
- Emit conflict metrics.
- Return conflict when the new state does not allow the request.
- Never retry validation errors, authorization errors, or unique conflicts caused by requests with differing content.

## 12. Testing concurrency

Concurrency tests must execute multiple real concurrent transactions or requests, rather than calling methods sequentially in a unit test.

| Scenario | Expected outcome |
|---|---|
| Two provisions with same instance ID and identical request | Only one instance/operation created; the other receives matching outcome |
| Two provisions with same ID but different plans | One request wins; the other receives conflict |
| Two binds with same binding ID | Only one binding/principal created |
| Two updates with same version | One update succeeds; the other detects optimistic conflict |
| Concurrent update and deprovision | Only one lifecycle transition wins; no two conflicting backend workflows |
| Stale worker updates after new worker | Fencing/version rejects stale worker |
| Outbox event redelivered | Consumer processes idempotently |
| Unbind sent twice | Principal revoked safely once |
| Unique constraint violated | Application translates DB error into proper business outcome |
| Transaction rolls back after insert | No orphaned operation or outbox event |

### 12.1. Testing optimistic locking

An integration test can use two independent transactions:

1. Transaction A reads instance version 3.
2. Transaction B reads the same instance version 3.
3. B updates state and commits; version becomes 4.
4. A tries to update with version 3.
5. A must receive an optimistic lock conflict.
6. The database retains B's change.

Do not share the same persistence context across both transactions because entity caching can prevent the test from reflecting true concurrency.

### 12.2. Testing unique constraints

Run two concurrent provision requests with the same instance ID. After both finish, verify:

- Only one `service_instance` record exists.
- Only valid operations exist per idempotency policy.
- Backend has no duplicate resources.
- Losing request maps to an idempotent result or conflict.
- No orphaned outbox events exist.

Use a real database or Testcontainers to test constraints and isolation levels. Mock repositories cannot prove that the database truly prevents duplicates.

## 13. Observability and operations

Metrics to track:

- Optimistic lock conflict count by entity and operation type.
- Unique constraint violation count by constraint.
- Number of requests rejected due to invalid state transitions.
- Number of active operations per instance.
- Number of worker lease expirations or fencing token rejections.
- Lock wait time and lock timeouts if using pessimistic locking.
- Retry success rate and retries exceeding limits.
- Count of duplicate or orphaned backend resources detected.

Logs should include `instance_id`, `binding_id`, `operation_id`, `expected_version`, `actual_version`, state transition, and correlation ID. Never log credentials or full sensitive parameters.

When investigating a conflict, answer:

- Which two actors updated the same record?
- Which transaction committed first?
- Which state transition won?
- Did the worker execute a backend side effect before the conflict?
- Does the resource ledger contain enough info for reconciliation or compensation?

Do not put instance ID or tenant ID as metric labels if cardinality is high. Use bounded labels such as `operation_type`, `entity_type`, `provider`, and `result`.

## 14. Common design mistakes

- **Checking existence only before INSERT:** race conditions still create duplicates without a unique constraint.
- **Missing version field:** a worker can overwrite newer state.
- **Manually incrementing @Version:** conflicts with JPA's version management.
- **Catching conflict and continuing inside a rollback-only transaction:** subsequent operations may fail or leave inconsistent state.
- **Retrying with stale data:** optimistic conflicts keep happening.
- **Retrying non-idempotent backend side effects:** creates duplicate databases, users, or volumes.
- **Using JVM `synchronized`:** does not protect across multiple pods or processes.
- **Holding row locks while calling cloud APIs:** bottlenecks the database and increases deadlock risk.
- **Missing unique keys for bindings or operations:** duplicate requests create duplicate principals or workflows.
- **Not controlling active operations:** update and deprovision can run simultaneously.
- **Using bulk updates bypassing version:** loses optimistic locking protection.
- **Treating every conflict as HTTP 500:** causes the platform to retry improperly and obscures business errors.

## 15. Concurrency control implementation workflow

When designing a new entity or workflow for a broker, do the following:

1. Define identifiers and uniqueness scopes for instances, bindings, operations, and events.
2. Add appropriate primary keys and unique constraints in the database.
3. Add a version field for entities updated by multiple actors.
4. Define valid state transitions and CAS conditions.
5. Persist state transitions, operations, and outbox entries in short transactions.
6. Never call the backend inside a transaction holding row locks.
7. Use idempotency keys for backend steps and message consumers.
8. Catch optimistic conflicts or unique violations at the application boundary.
9. Re-read the latest state before deciding to retry.
10. Cap retries and distinguish transient conflicts from business conflicts.
11. Use leases/fencing tokens if distributed workers exist.
12. Write concurrency tests against a real database.
13. Monitor conflicts, retries, duplicates, and stuck operations.

## Conclusion

Optimistic locking, unique constraints, and conditional state transitions complement each other in protecting service broker data. Unique constraints prevent duplicate creation when multiple requests check the same identifier simultaneously; optimistic locking detects updates based on stale data; compare-and-set ensures only valid transitions are accepted.

In Spring Cloud Service Broker, combine these mechanisms with short transactions, operation records, an outbox, idempotent backend adapters, and controlled retries. Every HTTP request, worker, and reconciliation process must follow the same update rules. When conflicts occur, the broker must re-read state, verify backend side effects, and decide whether to proceed, return a conflict, or compensate instead of overwriting newer data.
