# Compensating Operations When a Provisioning Chain Partially Succeeds

A service broker provision request may have to execute multiple steps across different systems: reserving quota, creating networks, creating a database, configuring users, storing credentials, and verifying connectivity. These steps do not reside within a single database transaction. Consequently, one step can succeed while the next step fails or returns an unknown outcome.

In the **SPRING_CLOUD_SERVICE_BROKER** module, the broker needs a mechanism to handle cases where a provisioning chain completes only partially. If the database was created but granting permissions failed, the broker must decide whether to continue fixing and retrying or to tear down the database and already-created resources. The commonly used mechanism is a **compensating transaction** in a Saga workflow: each step with a side effect is recorded, and when the workflow cannot continue, the broker executes corresponding compensating actions to bring the system back to a safe state.

Compensation is not an ACID rollback across multiple providers. It is an independent business workflow that can itself fail, requiring retries, idempotency, durable state persistence, and reconciliation. This lesson explains how to design that workflow for a service broker built with Spring Cloud, from step modeling to orchestration code, recovery, and testing.

## 1. Why Can a Provision Chain Partially Succeed?

A service instance is often assembled from multiple interdependent resources and actions. For example, to provide a PostgreSQL instance, a broker may need to:

1. Validate the plan and usage permissions.
2. Reserve tenant quota.
3. Create a network endpoint or firewall rule.
4. Create a database instance on the provider.
5. Create a database and role for the application.
6. Generate credentials and store them in a secret manager.
7. Configure backup policy and monitoring.
8. Verify connectivity.
9. Record the instance as ready and return a response to the platform.

Each step may call a separate API with different completion times and failure modes. The database provider may create the instance successfully, while the secret manager is temporarily unavailable. A network rule may have been created, while the database creation API returns a quota error. A request may time out after the provider executed the side effect but before the broker received the response.

If the broker only records a generic `FAILED` state, it will not know which resources already exist and what needs handling. If it simply retries the entire chain from the beginning, the broker may create duplicate networks, databases, or credentials.

### Example of a Partially Provisioned State

| Step | Side Effect | Outcome |
|---|---|---|
| Reserve quota | Reserve 100 GB quota | Succeeded |
| Create network rule | Create firewall rule | Succeeded |
| Create database | Create database instance | Succeeded |
| Create application role | Create database role | Failed due to transient provider error |
| Store credentials | Persist secret | Not executed |
| Health check | Verify connectivity | Not executed |

At this point, the broker cannot yet report provision success. However, the first three resources or reservations already exist. The broker must decide whether to retry creating the role or compensate the side effects that have already occurred.

If the error is transient and retrying is safe, continuing with forward recovery may be better than deleting everything. If a terminal failure makes the plan unprovisionable, the broker must compensate in reverse dependency order: delete the database, delete the network rule, and release the quota after confirming each step.

## 2. Distinguishing Database Rollback from Compensating Transactions

An ACID rollback reverts changes within a single database transaction to the state before commit. The database manages atomicity, consistency, isolation, and durability within that transaction's boundary.

Service broker provisioning typically spans multiple independent systems. The broker's database transaction cannot automatically roll back a database already created on a cloud provider, a firewall rule already applied, or a secret written to a key management system.

A **compensating transaction** is a business action designed to undo or mitigate the impact of a completed step. Examples:

| Forward Action | Compensating Action |
|---|---|
| Reserve quota | Release quota reservation |
| Create firewall rule | Delete firewall rule |
| Create database instance | Delete database instance |
| Create database role | Revoke/drop role |
| Create secret | Revoke or destroy secret |
| Register DNS record | Remove DNS record if created by the operation |
| Create backup snapshot | Delete snapshot if policy allows |
| Attach volume | Detach volume and delete volume if owned by the operation |

Compensation does not always restore the exact initial state. For instance, a notification already sent cannot be recalled from the recipient's inbox. Time-based quota consumption or provider charges already incurred may not be refundable. A data migration may not be safely reversible.

Therefore, clearly specify which steps can be compensated, which require forward-retry, which require manual intervention, and which cannot be undone.

### Compensation Is Its Own Business Operation

A delete command can fail or time out. The provider may require time to delete a resource. Some resources must be processed in order. Therefore, compensation must have:

- A dedicated identifier for each compensating action.
- State and attempt count.
- A stable idempotency key.
- Target resource information and ownership proof.
- A retry policy and processing deadline.
- An audit trail and alerts when it cannot complete.

Never equate calling a delete API with successful compensation. Mark it complete only when the provider confirms the final state or the broker has sufficiently reliable evidence per the provider contract.

## 3. Saga for Multi-Step Provisioning Workflows

A Saga splits a distributed process into multiple local steps. Each step performs a side effect and may have a corresponding compensating action. If a step fails, the Saga decides whether to retry, switch to a recovery branch, or run compensation in dependency order.

A simple provision Saga:

~~~mermaid
flowchart TD
    Start["Provision request"] --> Reserve["Reserve quota"]
    Reserve --> Network["Create network rule"]
    Network --> Database["Create database"]
    Database --> Role["Create application role"]
    Role --> Secret["Store credentials"]
    Secret --> Health["Health check"]
    Health --> Success["Mark instance SUCCEEDED"]
    Role -. "Permanent failure" .-> Compensate["Start compensation"]
    Secret -. "Permanent failure" .-> Compensate
    Health -. "Permanent failure" .-> Compensate
    Compensate --> RevokeRole["Revoke role if created"]
    RevokeRole --> DeleteDB["Delete database"]
    DeleteDB --> DeleteNetwork["Delete network rule"]
    DeleteNetwork --> ReleaseQuota["Release quota"]
    ReleaseQuota --> Failed["Mark provision FAILED"]
~~~

In practice, the Saga must persist progress after every step. If the broker restarts, a worker must know which steps completed and which step is in progress. You cannot keep the list of results solely in memory.

There are two common ways to organize a Saga:

**Orchestration**: a coordinator stores workflow state and decides the next step. This suits a service broker well because the broker must coordinate quotas, provider resources, secrets, and operations.

**Choreography**: components emit and consume events to trigger the next step. This is useful when independent services coordinate via events, but compensation flows become more complex without a central place tracking the entire operation.

For a service broker managing instance lifecycles, orchestration usually improves observability and reconciliation. A message queue can still be used to execute individual steps while keeping the Saga coordinator as the source of state.

## 4. Designing the Step List and Compensating Actions

Before writing code, describe each step with its side effect, output data, and compensating action.

| Step | Forward Action | Result to Persist | Compensation |
|---|---|---|---|
| QUOTA | Reserve quota | reservation ID, amount | Release reservation |
| NETWORK | Create network rule | provider rule ID | Delete rule |
| DATABASE | Create database | provider resource ID | Delete database |
| ROLE | Create application role | provider binding/user ID | Revoke role |
| SECRET | Store credentials | secret reference | Destroy/revoke secret |
| BACKUP_POLICY | Apply backup policy | policy reference | Restore prior policy or detach |
| HEALTH_CHECK | Verify connectivity | check result | Usually no compensation needed |

Not every step has compensation. A health check is read-only and produces no side effects. Some configurations may be retained if shared by multiple instances or pre-existing before the operation.

### What Should Each Step Persist?

A Saga step record can include:

| Attribute | Meaning |
|---|---|
| `operationId` | Provision operation owning the step |
| `stepKey` | Stable identifier of the step |
| `stepType` | Action type |
| `sequence` | Order in the workflow |
| `state` | `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `UNKNOWN`, `COMPENSATING`, `COMPENSATED` |
| `idempotencyKey` | Stable key sent to the provider |
| `externalResourceId` | Resource ID on the provider |
| `ownershipReference` | External reference proving the resource belongs to the operation |
| `attemptCount` | Number of attempts |
| `startedAt`, `completedAt` | Execution timestamps |
| `errorCode` | Sanitized error code |
| `compensationState` | Separate compensation state |

Persist result data as soon as the side effect is confirmed successful. If the broker stops after the provider creates the resource but before writing `externalResourceId`, the broker must have a way to locate the resource again via idempotency key or external reference.

### Do Not Compensate Resources Not Owned by the Operation

A provider resource may have existed before the request or be shared across multiple instances. The broker may only delete resources owned by the operation.

Attach stable metadata to the resource if supported by the provider, such as `broker_instance_id`, `broker_operation_id`, and `step_key`. Before deleting, the adapter verifies the ownership reference and current state. Never delete a network rule or database solely because its name resembles a name derived from the instance ID.

## 5. Classifying Errors Before Deciding on Compensation

Not every error requires immediate compensation. The broker must distinguish transient errors, permanent errors, and unknown outcomes.

| Error Category | Examples | Handling |
|---|---|---|
| Validation error | Invalid plan, parameters fail schema | Do not start side effects; reject request |
| Transient error | HTTP 429, provider 503, transient network | Retry current step with backoff |
| Permanent error | Region does not support resource type, policy rejected | Stop forward flow and compensate completed steps |
| Conflict | Resource ID already used by another request | Reconcile ownership; do not delete unowned resources |
| Timeout, unknown outcome | Provider may have created resource but response was lost | Query provider before retrying or compensating |
| Internal error | Database failed to write result, secret store unavailable | Recover state; do not assume side effect did not occur |

### Timeout Does Not Equal Failure

Suppose the broker calls the provider to create a database. The provider succeeds, but the response is lost due to a network timeout. The broker does not know whether the database exists.

If the broker marks the step `FAILED` and calls create again, it may create a second database. If the broker runs compensation without knowing the resource ID, it may miss the resource or delete the wrong one.

The proper state at that moment is `UNKNOWN` or `RECONCILIATION_REQUIRED`. The broker looks up by external reference or idempotency key:

- If the resource already exists and belongs to the operation, mark the step `SUCCEEDED` and proceed.
- If the provider confirms the resource has not been created, retry the forward action using the same idempotency key.
- If it cannot be determined, keep the operation in a reconciliation-required state and alert operations.

Never route an unknown outcome into the compensation branch until you know which side effects actually occurred.

## 6. Dependency-Ordered Compensation

Compensation usually runs in reverse order of forward steps, but it must follow actual dependencies rather than mechanically reversing step numbers.

For example, a database role depends on the database instance; the database instance depends on the network rule; the network rule is backed by the quota reservation. Thus, a sound teardown order is:

1. Revoke the created role or access permissions.
2. Delete the secret attached to the role after permissions are revoked and the secret is no longer needed for reconciliation.
3. Delete the database instance.
4. Delete the network rule if owned exclusively by this operation.
5. Release the quota reservation.

If you delete the database before revoking the role, the provider may leave behind orphaned users or unnecessary credentials. If you release quota before the resource is confirmed deleted, the broker might allocate that quota to another instance while the old resource still consumes capacity.

### Dependency Graph

~~~mermaid
flowchart BT
    Quota["Quota reservation"]
    Network["Network rule"]
    Database["Database instance"]
    Role["Application role"]
    Secret["Credential secret"]
    Quota --> Network
    Network --> Database
    Database --> Role
    Role --> Secret
~~~

The diagram depicts dependencies pointing from foundational resources to dependent resources. When compensating, start from the dependent nodes (secret/role), then move toward the foundational resources (database, network, quota).

If steps are independent, compensation can run in parallel. For instance, two independent secrets belonging to the same operation can be revoked concurrently. Do this only when there are no dependencies and provider rate limits allow. For dependent resources, preserve ordering to avoid leaving orphans or losing needed information.

### Compensation Is Not Necessarily a Literal Reverse

Some forward actions require semantically different compensating actions:

- Creating a backup may be retained per retention policy instead of deleted immediately.
- Sending a notification cannot be recalled; a corrective notification may be needed.
- Writing an audit event must not be deleted; it should reflect both the forward action and the compensation.
- Increasing quota usage may need to record incurred cost even after releasing the reservation.
- Running a data migration may require restoring from a snapshot or applying a forward-fix rather than a reverse migration.

Document the compensation policy explicitly for every step. Never automatically derive compensation simply by changing a `create` API call to `delete`.

## 7. State Machine for Provisioning and Compensation

The operation must represent forward progress and compensation separately. An internal state machine may look like:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> PROVISIONING
    PROVISIONING --> SUCCEEDED
    PROVISIONING --> RETRY_WAIT
    RETRY_WAIT --> PROVISIONING
    PROVISIONING --> COMPENSATING
    COMPENSATING --> COMPENSATION_RETRY
    COMPENSATION_RETRY --> COMPENSATING
    COMPENSATING --> COMPENSATED
    COMPENSATING --> COMPENSATION_BLOCKED
    COMPENSATION_BLOCKED --> COMPENSATING
    COMPENSATED --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

Meaning of states:

- **ACCEPTED**: request has been validated and recorded.
- **PROVISIONING**: provisioning steps are running.
- **RETRY_WAIT**: a step encountered a transient failure and is waiting to retry.
- **COMPENSATING**: broker is tearing down already-created side effects.
- **COMPENSATION_RETRY**: a compensating action needs retrying.
- **COMPENSATION_BLOCKED**: external condition or operator intervention is required.
- **COMPENSATED**: mandatory compensating actions have completed.
- **FAILED**: provision failed; outcome and cleanup have been recorded per policy.

The state names above are an internal model, not standard OSB API enum values.

Persist `provisionOutcome` and `cleanupOutcome` (or equivalent states) separately. Provision failing does not mean cleanup is finished. An operation can have a `FAILED` outcome while still having pending cleanup tasks. The broker must not delete the operation record simply because it returned an error to the platform.

## 8. Mapping Compensation to the Open Service Broker API

With the OSB API, provision can be handled synchronously or asynchronously depending on broker capabilities and the client's `accepts_incomplete` query parameter.

If the client accepts async execution, the broker can return an async response with an operation ID, and the platform then polls `last_operation`. While provisioning or compensation is running, the broker must reflect the operation as in progress per the contract. When provision cannot complete and compensation has finished or transitioned to controlled error handling, `last_operation` can report `failed` with a safe description.

If the client does not accept async and the broker cannot finish synchronously, the broker must return an error per the OSB API contract, such as `AsyncRequired` when applicable. Do not return provision success simply because work was placed onto a queue.

An important point: compensation is an internal workflow for cleaning up provision side effects. It is not a separate OSB operation that the platform must invoke. The broker remains responsible for managing the provision operation and returning a consistent final state.

### Do Not Report Failed Too Early While Cleanup Is Still Orchestrated

If the broker reports provision `failed` while still automatically tearing down resources, the platform may consider the request ended and stop polling. Depending on the implementation, the broker can keep the operation `in progress` during bounded automatic compensation.

If cleanup exceeds its deadline or requires operator action, the broker needs to:
- Record `provisionOutcome` as `failed`.
- Persist a separate cleanup task in `blocked`/`needs-attention` state.
- Return the operation result per contract with an appropriate error description.
- Emit an alert and continue internal reconciliation/cleanup.
- Retain sufficient metadata to prevent creating duplicates or forgetting resources.

Do not keep `last_operation` in `in progress` indefinitely. Define a deadline, retry budget, and escalation path to an error-handling queue.

## 9. Durable Workflow: Persisting State Before and After Side Effects

The broker can stop at any point: before calling the provider, after the provider succeeds, before saving the result, or during compensation. Therefore, the workflow must have durable state.

An operation table may store:

~~~sql
CREATE TABLE broker_operation (
    operation_id       VARCHAR(255) PRIMARY KEY,
    instance_id        VARCHAR(255) NOT NULL,
    operation_type     VARCHAR(32) NOT NULL,
    state              VARCHAR(32) NOT NULL,
    current_step       VARCHAR(128),
    provision_outcome  VARCHAR(32),
    cleanup_outcome    VARCHAR(32),
    started_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL
);
~~~

Step table:

~~~sql
CREATE TABLE broker_operation_step (
    operation_id          VARCHAR(255) NOT NULL,
    step_key              VARCHAR(128) NOT NULL,
    sequence_no           INTEGER NOT NULL,
    step_type             VARCHAR(64) NOT NULL,
    state                 VARCHAR(32) NOT NULL,
    idempotency_key       VARCHAR(255) NOT NULL,
    external_resource_id  VARCHAR(512),
    ownership_reference   VARCHAR(512),
    attempt_count         INTEGER NOT NULL DEFAULT 0,
    error_code            VARCHAR(128),
    started_at            TIMESTAMP,
    completed_at          TIMESTAMP,
    PRIMARY KEY (operation_id, step_key)
);
~~~

Compensation table:

~~~sql
CREATE TABLE broker_compensation (
    operation_id          VARCHAR(255) NOT NULL,
    step_key              VARCHAR(128) NOT NULL,
    compensation_key      VARCHAR(255) NOT NULL,
    state                 VARCHAR(32) NOT NULL,
    attempt_count         INTEGER NOT NULL DEFAULT 0,
    next_attempt_at       TIMESTAMP,
    last_error_code       VARCHAR(128),
    completed_at           TIMESTAMP,
    PRIMARY KEY (operation_id, step_key)
);
~~~

This is an illustrative schema. Adjust data types, indexes, foreign keys, and constraints to match your database. If using a separate outbox table, events should be written in the same transaction as the corresponding operation or step transition.

### Recording Before and After Every Step

A step with side effects should follow this sequence:

1. In a short transaction, mark the step `RUNNING` and persist the idempotency key.
2. Commit the transaction.
3. Call the provider outside any database transaction.
4. Determine the outcome via the response or reconciliation.
5. In a new transaction, save the external resource ID and mark `SUCCEEDED`.
6. Only then allow the next dependent step to run.

If the process halts between steps 3 and 5, a recovery worker sees the step stuck in `RUNNING`. It must not blindly re-invoke the call. First, look up the provider by idempotency key or ownership reference.

## 10. Idempotency for Both Forward Actions and Compensation

Idempotency is not needed only for provision requests. Compensating actions can also be retried multiple times due to worker restarts, message redeliveries, or provider timeouts.

For example, the broker calls delete database and times out. The worker does not know whether the database was deleted. Next time, it must be able to resend the same delete command without causing dangerous side effects or spurious errors.

A compensation key can be stably derived from the operation ID and step key:

~~~text
compensation_key = operation_id + ":" + step_key + ":compensate"
~~~

Do not generate a new key on every retry. The provider adapter should send this key if the provider supports idempotency.

Handling rules:

| Compensation State | When Worker Retries |
|---|---|
| Not yet created | Reserve compensation record and start |
| `RUNNING` | Check lease; do not execute the same action concurrently |
| `SUCCEEDED` | Skip; do not repeat side effect |
| `FAILED_TRANSIENT` | Retry with backoff and the same key |
| `UNKNOWN` | Query provider before resending |
| `BLOCKED` | Wait for defined condition or intervention |
| `PERMANENT_FAILURE` | Escalate to alert/manual repair per policy |

### Compensation Must Verify Ownership

Before deleting a resource, the adapter verifies that the external resource ID and ownership reference belong to the right operation or instance. If the resource does not exist, the delete action can be considered completed under idempotent semantics. If the resource exists but belongs to a different operation, halt and report a conflict; never delete it.

For quota reservations, releasing must reference the exact reservation ID. Do not decrement total quota with an unkeyed subtraction, because retries could release the same quota twice.

For secrets, revoking/destroying must verify the secret reference and binding/instance ownership. Do not delete secrets solely by potentially colliding names.

## 11. Retries, Backoff, and Processing Limits

Retries handle transient errors, but infinite retries increase provider load and leave operations never-ending.

A retry policy typically defines:

- Maximum attempt count.
- Exponential backoff.
- Jitter to prevent multiple workers retrying simultaneously.
- Classification of retryable vs. non-retryable errors.
- Per-call timeout.
- Total operation deadline.
- Circuit breaker or rate limit when the provider is degraded.
- Dead-letter or manual repair queue when retry budgets are exhausted.

Example increasing wait intervals:

~~~text
attempt 1: 1 second
attempt 2: 2 seconds
attempt 3: 4 seconds
attempt 4: 8 seconds
...
~~~

This is an example; real systems need jitter and a maximum cap.

Forward retries and compensation retries can have different policies. Provisioning may wait longer for provider capacity; resource-deletion compensation may need higher priority to avoid accruing ongoing costs. However, never endlessly retry a permanent error such as revoked permissions or an invalid resource ID.

If compensation does not finish within the retry budget, transition to `NEEDS_MANUAL_REPAIR` or `COMPENSATION_BLOCKED`. Emit an alert containing the operation ID, step key, resource reference, and sanitized error code. Never include credentials or sensitive data in alerts.

## 12. Transactional Outbox and Recovery Workers

If the broker uses a message queue to run provisioning or compensation, ensure operation state and events are written consistently.

Transactional outbox writes events in the same transaction as database mutations:

~~~sql
CREATE TABLE broker_outbox (
    event_id       VARCHAR(255) PRIMARY KEY,
    operation_id   VARCHAR(255) NOT NULL,
    step_key       VARCHAR(128),
    event_type     VARCHAR(128) NOT NULL,
    payload        TEXT NOT NULL,
    created_at     TIMESTAMP NOT NULL,
    published_at   TIMESTAMP
);
~~~

Examples:
- `PROVISION_STEP_REQUESTED`
- `COMPENSATION_REQUESTED`
- `COMPENSATION_RETRY_SCHEDULED`
- `OPERATION_RECONCILIATION_REQUESTED`

The publisher may send an event multiple times if acknowledgments are lost. Workers must be idempotent by event ID, operation ID, and step key.

A worker handling compensation:

1. Reads the event and claims the compensation record with a lease.
2. Verifies that the forward step succeeded or the resource was confirmed to exist.
3. Checks dependencies: whether dependent steps have already been torn down first.
4. Calls the provider adapter with a stable compensation key.
5. Queries status if the result times out.
6. Updates the compensation record and step state.
7. Emits an event for the next compensation if dependencies permit.
8. When all mandatory compensations finish, updates the cleanup outcome.

Do not let workers depend on in-memory state of the node that received the original request. All data needed to continue must be stored in the database or a durable workflow store.

## 13. Saga Orchestration Example in Spring

The interfaces below are internal application abstractions, not classes provided out of the box by Spring Cloud Open Service Broker.

A step model:

~~~java
public record ProvisionStep(
    String key,
    int sequence,
    String action,
    String compensationAction
) {}

public record StepResult(
    String externalResourceId,
    String ownershipReference
) {}
~~~

The provider adapter can define forward and compensating actions:

~~~java
public interface ProvisioningResourceAdapter {

    Mono<StepResult> execute(
        ProvisionCommand command,
        String idempotencyKey);

    Mono<Void> compensate(
        StepResult result,
        String compensationKey);

    Mono<Optional<StepResult>> findByOwnershipReference(
        String ownershipReference);
}
~~~

An illustrative coordinator:

~~~java
@Service
public class ProvisioningSagaCoordinator {

    private final OperationStore operations;
    private final StepStore steps;
    private final ProvisioningResourceAdapter adapter;
    private final CompensationScheduler compensationScheduler;

    public ProvisioningSagaCoordinator(
            OperationStore operations,
            StepStore steps,
            ProvisioningResourceAdapter adapter,
            CompensationScheduler compensationScheduler) {
        this.operations = operations;
        this.steps = steps;
        this.adapter = adapter;
        this.compensationScheduler = compensationScheduler;
    }

    public Mono<ProvisionResult> start(
            ProvisionCommand command) {

        return operations.reserve(command)
            .flatMap(operation ->
                executeNext(operation, command)
                    .onErrorResume(error ->
                        beginCompensation(operation, error)
                            .then(Mono.error(error))
                    )
            );
    }

    private Mono<ProvisionResult> executeNext(
            BrokerOperation operation,
            ProvisionCommand command) {
        // Load the next durable step, execute with a stable key,
        // persist the provider result, then continue.
        return Mono.error(new UnsupportedOperationException(
            "Illustrative workflow skeleton"));
    }

    private Mono<Void> beginCompensation(
            BrokerOperation operation,
            Throwable cause) {
        return operations.markCompensating(
                operation.operationId(),
                safeFailureCode(cause))
            .then(compensationScheduler.enqueue(
                operation.operationId()));
    }
}
~~~

This skeleton illustrates the boundaries. In a real implementation, `executeNext` must load the incomplete step from the durable store, claim it with a lease, call the adapter, save the result, and proceed in dependency order. Do not implement a Saga as an in-memory chain of `Mono`s and expect that chain to survive restarts.

### OSB Handlers Only Orchestrate the Contract

`ServiceInstanceService` receives `CreateServiceInstanceRequest`, validates the request, and delegates to the coordinator. If the operation finishes synchronously, the handler returns a successful `CreateServiceInstanceResponse`. If the client accepts async, the broker can return an operation ID so the platform polls `last_operation` while the Saga runs.

Do not call `subscribe()` arbitrarily inside reactive handlers. Return the `Mono` for the framework to manage. For async workflows, durably persist the operation and outbox event, then let workers continue.

## 14. When Should You Retry Forward Instead of Compensating?

A transient error does not necessarily demand tearing down every already-created resource.

For example, the database has been created, but the secret manager is undergoing maintenance for a few minutes. If the provider resource remains safe and quota is validly held, the broker can keep the instance in `PROVISIONING` and retry storing the secret. This avoids unnecessarily deleting and recreating the database.

Decisions can follow a matrix:

| Condition | Handling |
|---|---|
| Transient error, step can be retried idempotently | Retry forward step |
| Provider returns an in-progress operation | Continue polling or await callback |
| Provider outcome is undetermined | Reconcile before deciding |
| Permanent error, resource can be torn down | Begin compensation |
| Permanent error, irreversible side effect | Forward recovery or manual repair |
| Policy/permission changed making operation disallowed | Stop forward flow, evaluate safe compensation |
| Compensation risks greater data loss | Route to manual review per policy |

Some failures call for **forward recovery**: fixing configuration or retrying missing steps to bring the workflow to completion. For instance, the provider created the database, but role creation failed due to a temporarily misconfigured policy. If the policy can be fixed safely, continuing with role creation may be better than deleting the database and starting over.

Base the decision on the service contract, cost, already-created data, and compensatability. Do not default every error to a rollback.

## 15. Failed Compensation and Manual Repair

Compensation can fail because the provider is unavailable, delete permissions were revoked, a resource is locked, or the provider API changed. The broker must have a process for this situation.

A manual repair record should include:

- Operation ID and instance ID.
- Forward steps that succeeded.
- Compensating action that is failing.
- External resource ID and ownership reference.
- Retry count, last attempt timestamp, and sanitized error.
- Latest reconciliation evidence.
- Recommended action and required permissions.
- Assigned owner or team.
- Resolution status and audit trail.

Never put passwords, access tokens, or user data into tickets. Provide enough identifiers for operators to look them up in authorized systems.

When manual repair finishes, update the compensation state and cleanup outcome in the broker. Do not fix only the provider directly while neglecting the operation record; otherwise, reconciliation workers may keep deleting or retrying erroneously.

### Orphan Resources

An orphan resource is a provider resource that still exists without a corresponding broker state, or after an operation ended without tearing down the resource.

They can be detected via:
- Tags or external references carrying broker instance/operation IDs.
- Listing provider resources per project/account.
- Cross-checking provider resource IDs in the broker database.
- Operations with `UNKNOWN` steps or incomplete compensations.
- Resources exceeding expected lifetime without an `ACTIVE` instance.

Do not automatically delete every resource missing from the broker database. The resource might belong to another system, or broker metadata might have been restored from an older backup. Verify ownership and policy before deleting.

## 16. Observability, Auditing, and Alerting

A multi-step Saga needs end-to-end observability. Each log or trace should attach identifiers:

- Broker instance ID.
- Operation ID.
- Step key.
- Compensation key.
- Provider request/operation ID.
- Correlation ID.
- Attempt number.
- State transition.

Useful metrics:

| Metric | Meaning |
|---|---|
| `provision_step_duration` | Execution duration of each step |
| `provision_partial_failure_total` | Operations failing after partial side effects |
| `compensation_pending` | Number of pending compensations |
| `compensation_failure_total` | Number of compensation failures |
| `compensation_age_seconds` | Age of incomplete compensations |
| `orphan_resource_count` | Number of resources needing reconciliation |
| `operation_unknown_total` | Operations with undetermined provider outcomes |
| `manual_repair_open` | Cases requiring operator action |

Do not place high-cardinality instance IDs, binding IDs, or tenant IDs in metric labels if the metrics backend does not handle them well. Detailed identifiers belong in controlled logs or traces.

Auditing must record both forward actions and compensations. Do not delete provisioning events merely because compensation ran; history must show that the resource was created and how it was subsequently torn down.

## 17. Testing Partially Successful Provision Chains

Tests must simulate failures at every point after one or more side effects have succeeded.

| Scenario | Outcome to Verify |
|---|---|
| First step fails before side effect | No unnecessary compensation runs |
| Database created successfully, role fails permanently | Created resources revoked/deleted in order |
| Secret store times out | Secret reconciled before retry or compensation |
| Provider create times out but resource already exists | Resource found via ownership reference; no duplicate created |
| Delete compensation times out | Kept `UNKNOWN` and reconciled before re-invoking |
| Worker restarts while `COMPENSATING` | Resumes from durable compensation record |
| Outbox event delivered twice | Compensating side effect not executed twice |
| Quota release retried | Reservation released only once |
| Resource not owned by operation | Not deleted; routed to conflict/manual review |
| Two independent compensations | May run in parallel if dependencies allow |
| Dependent compensations | Executed in exact dependency order |
| One compensation fails permanently | Marked blocked, alerted, and recovery data preserved |
| Forward retry succeeds | Compensation does not run |
| Operation exceeds deadline | Cleanup moved to trackable repair workflow |

Use a provider test double capable of injecting failures at each step, timing out before/after side effects, and returning unknown outcomes. For integration tests, verify database state, remaining provider resource counts, quota reservations, the secret store, and operation history.

Do not check only that the instance ends in `FAILED` state. Verify that every side effect was handled properly or explicitly recorded as outstanding cleanup.

## 18. Common Mistakes

**Treating compensation as an ACID rollback.** Provider APIs live outside database transactions. Compensating actions are separate workflows that can fail and require retries.

**Retrying the entire chain from the start.** Already-succeeded steps may create duplicate resources. Persist per-step state and resume from incomplete steps.

**Compensating immediately after a timeout.** The provider may have executed the side effect. Mark `UNKNOWN` and reconcile before deleting or re-creating.

**Deleting by guessed names.** You could delete resources not owned by the operation. Persist external resource IDs and ownership references.

**Running compensation in arbitrary order.** Deleting foundational resources before revoking dependent resources can leave orphans. Follow the dependency graph.

**Failing to make compensation idempotent.** Worker retries can release quota twice or accidentally delete newer resources. Use stable compensation keys and persist per-step outcomes.

**Marking `FAILED` and deleting the operation record.** Cleanup may not be finished yet. Retain operations, compensation records, and tombstones per retention policy.

**Keeping workflows in memory.** Restarts lose the next steps. Durably persist step state and outbox events.

**Reporting success as soon as work is queued.** Provisioning succeeds only when all conditions complete per contract; async responses must follow the OSB API accurately.

**Having no manual repair path.** Some provider errors cannot self-heal. Alerts, operator permissions, and audit trails are needed instead of infinite retries.

## 19. Implementation Principles in Spring Cloud Service Broker

With Spring Cloud Open Service Broker, let `ServiceInstanceService` accept OSB requests and delegate multi-step orchestration to a Saga coordinator. Every provisioning step must have a predefined stable step key, idempotency key, provider result schema, and compensating action. Persist operation, step, and compensation records in a durable data store; use short transactions and an outbox to hand work to workers.

When a step fails, classify the error first: retry forward if transient, reconcile if the outcome is unknown, or start compensation when unable to continue. Compensation executes in reverse dependency order, verifies ownership, and uses stable keys for safe retries. If compensation does not complete within the retry budget, transition to manual repair while retaining the cleanup task and necessary evidence.

The broker reports provision success only after the provisioning chain reaches ready state per contract. If provision fails, the operation must accurately reflect the outcome and cleanup must remain tracked until completed or handed off in a controlled manner. This design helps the service broker avoid orphaned resources, prevent duplicates, and recover when a provider or broker fails mid-way through a multi-step provisioning workflow.
