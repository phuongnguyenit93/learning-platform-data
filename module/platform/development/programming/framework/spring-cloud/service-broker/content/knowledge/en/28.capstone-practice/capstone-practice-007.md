# Simulating Mid-Flight Failures, Restarts, and Resource Reconciliation

A service broker typically executes a workflow across multiple systems: receiving an OSB request, writing the operation to a database, pushing a job onto a queue, calling a provider, saving a resource ID, issuing credentials, and updating state. No single database transaction spans the broker database, the message broker, and the cloud provider API simultaneously. Consequently, a process can stop after the provider created a resource but before the broker saved the result. When the worker restarts, the broker must know whether to resume, query the previous result, compensate, or trigger reconciliation.

This capstone hands-on exercise builds a reproducible scenario in **SPRING_CLOUD_SERVICE_BROKER**: provisioning a service instance, intentionally killing processes at mid-flight checkpoints, restarting workers, handling retries, and reconciling broker state against actual provider resources. The exact same approach applies to update, bind, unbind, and deprovision. The goal is to guarantee that every request yields a traceable outcome without creating duplicate resources, losing accepted operations, or accidentally deleting resources.

## 1. Target Outcomes of the Practice Exercise

Upon completion, the system must satisfy these conditions:

- Accepted OSB requests must have durable instance/operation records before the broker returns an asynchronous response.
- Jobs replayed after a crash must not create duplicate side effects if the provider supports idempotency; otherwise, the broker must be able to look up the created resource or transition to reconciliation.
- Stale workers must not write state after a lease has expired and another worker has taken over.
- Provider resource IDs, operation states, and instance lifecycle states are persisted consistently.
- last_operation reflects actual state and keeps the operation token stable across retries.
- Reconciliation detects missing resources, orphaned resources, duplicates, and state drift.
- Every repair or cleanup action validates platform, tenant, provider account, and ownership.
- Fault injection proves the system recovers across restarts, duplicate messages, and response timeouts.

Do not aim to auto-retry every failure. There are cases where the provider executed a side effect, but the broker does not know the outcome. In such cases, blind retries can create a second database or delete the wrong resource. Proper recovery sometimes means halting the operation in RECONCILIATION_REQUIRED until the provider state is verified.

## 2. Lab Scenario and Components

Suppose the broker provides a PostgreSQL service. The platform sends a provision request for instance orders-db-lab under the standard plan. The broker runs on Spring Boot and Spring Cloud Open Service Broker, using a relational database as the state store, a queue to distribute jobs, and a provider adapter to call the database creation API.

Component diagram:

~~~mermaid
flowchart LR
    P["Platform / OSB client"] --> API["Broker HTTP API"]
    API --> DB[("Broker state DB")]
    API --> OB["Transactional outbox"]
    OB --> Q[("Job queue")]
    Q --> W["Provision worker"]
    W --> PA["Provider adapter"]
    PA --> CP["Cloud provider"]
    CP --> R["Database resource"]
    W --> DB
    REC["Reconciliation job"] --> DB
    REC --> PA
    P -->|last_operation| API
~~~

Components:

| Component | Responsibility |
|---|---|
| OSB controller/handler | Deserializes requests, validates contract, and returns responses |
| Domain service | Validates permissions, idempotency, quotas, and lifecycle |
| Instance repository | Stores service instances and provider mappings |
| Operation repository | Stores operation states, tokens, and progress |
| Outbox | Records events to publish in the same transaction as state |
| Queue/worker | Executes operations asynchronously |
| Provider adapter | Calls create/inspect/delete APIs and normalizes errors |
| Reconciliation service | Compares desired state against actual provider state |
| Fault injector | Intentionally injects failures at deterministic checkpoints in the lab |
| Metrics/audit | Records attempts, failures, repairs, and cleanup actions |

Use a controllable fake provider or sandbox. Never use production accounts to simulate crashes or deprovisioning.

## 3. Minimal Data Model

Separate service instances from operations. An instance can undergo multiple operations during its lifetime; never use a single status column to represent both the resource and the in-flight job.

### Service Instance

~~~java
public record ServiceInstance(
    UUID id,
    String platformInstanceId,
    String externalInstanceId,
    UUID tenantId,
    String serviceId,
    String planId,
    String provider,
    String providerAccountRef,
    String providerResourceId,
    InstanceState state,
    long version,
    long ownershipEpoch
) {}
~~~

externalInstanceId is the ID sent by the platform in the OSB path. providerResourceId is the real ID at the provider. These two values have distinct meanings and must never substitute for one another.

### Operation

~~~java
public record BrokerOperation(
    UUID id,
    UUID instanceId,
    String operationToken,
    OperationType type,
    OperationState state,
    String idempotencyKey,
    String providerRequestKey,
    int attempt,
    Instant createdAt,
    Instant updatedAt,
    Instant leaseUntil,
    long fencingToken,
    String failureCode
) {}
~~~

Operations must keep a stable token so the platform polls the same action. attempt increments per worker execution; operationToken and providerRequestKey do not change simply because a message was redelivered.

### Outbox Event

~~~java
public record OutboxEvent(
    UUID id,
    String aggregateType,
    UUID aggregateId,
    String eventType,
    String payload,
    Instant createdAt,
    Instant publishedAt
) {}
~~~

In production, payloads should be minimal and contain no secrets. Events may be published multiple times; consumers must be idempotent.

### Key Unique Constraints

- Unique on (platform_instance_id, external_instance_id) for service instances within the chosen scope.
- Unique on (instance_id, operation_token) or operation ID.
- Unique on idempotency scope and request fingerprint.
- Unique on provider resource mapping when a provider resource cannot belong to multiple instances.
- Unique on outbox event ID.

Unique keys must reflect the broker's actual contract. Do not assume an external instance ID is globally unique if the platform only guarantees uniqueness within a single foundation or broker registration.

## 4. State Machines for Instances and Operations

Instance state describes the resource; operation state describes the progress of a single action.

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> ACTIVE
    PROVISIONING --> FAILED
    PROVISIONING --> RECONCILIATION_REQUIRED
    ACTIVE --> UPDATING
    UPDATING --> ACTIVE
    UPDATING --> RECONCILIATION_REQUIRED
    ACTIVE --> DEPROVISIONING
    DEPROVISIONING --> DEPROVISIONED
    DEPROVISIONING --> RECONCILIATION_REQUIRED
~~~

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> RETRY_WAIT
    RETRY_WAIT --> QUEUED
    IN_PROGRESS --> FAILED
    IN_PROGRESS --> RECONCILIATION_REQUIRED
    RECONCILIATION_REQUIRED --> IN_PROGRESS
    RECONCILIATION_REQUIRED --> FAILED
~~~

Examples:

| Instance State | Operation State | Meaning |
|---|---|---|
| PROVISIONING | QUEUED | Request recorded, waiting for worker |
| PROVISIONING | IN_PROGRESS | Provider call is in flight |
| ACTIVE | SUCCEEDED | Resource created and mapping persisted |
| PROVISIONING | RECONCILIATION_REQUIRED | Unknown whether provider created the resource |
| DEPROVISIONING | IN_PROGRESS | Reclaiming the resource |
| DEPROVISIONED | SUCCEEDED | Provider resource confirmed deleted |

Transitions must be guarded using compare-and-set or optimistic locking. Never let a worker write ACTIVE if the instance has already transitioned to another state due to a newer operation.

## 5. Properly Ordered Provision Flow

Asynchronous requests should be persisted inside a single database transaction before returning a response to the platform.

1. Authenticate the platform principal and resolve tenant scope.
2. Validate service ID, plan ID, parameters, quota, and entitlement; verify the request allows asynchronous processing (accepts_incomplete) if the operation needs background execution.
3. Compute the request fingerprint from normalized business fields.
4. Check for an existing idempotency key or instance identity.
5. Create the instance in PROVISIONING state.
6. Create the operation in ACCEPTED state with a stable token.
7. Create the ProvisionRequested outbox event.
8. Commit the transaction.
9. Return the asynchronous response per the OSB contract with the operation token when needed; do not wait for the provider to finish.
10. The outbox publisher runs independently and delivers committed events to the queue.

The transaction in steps 5–7 guarantees the instance, operation, and event are written together. If the database commit fails, the broker must never return a success response as though the job had been saved.

If an operation requires asynchronous processing while the platform disallows asynchronous completion, the broker must reject according to the supported OSB API version/contract. Never enqueue a background operation and return a synchronous success response before the provider finishes.

Pseudocode example:

~~~java
@Transactional
public ProvisionAccepted acceptProvision(
        AuthorizationContext context,
        ProvisionCommand command) {

    var fingerprint = fingerprint(command);

    var existing = idempotencyRepository
        .find(context.platformId(), command.instanceId());

    if (existing.isPresent()) {
        return verifySameRequest(existing.get(), fingerprint);
    }

    var instance = instanceRepository.insertProvisioning(
        context, command);

    var operation = operationRepository.insertAccepted(
        instance.id(), OperationType.PROVISION, fingerprint);

    outboxRepository.insert(
        OutboxEventFactory.provisionRequested(instance, operation));

    return new ProvisionAccepted(instance, operation);
}
~~~

This is a structural example. Never perform provider HTTP calls inside a database transaction; provider calls can be slow, time out, or cause deadlocks while the transaction holds a connection.

## 6. Idempotency Across Three Layers

A crash-recoverable system must distinguish three kinds of repetition:

| Layer | Repetition Occurs When | Control Mechanism |
|---|---|---|
| HTTP/request idempotency | Platform retries PUT after a lost response | Same instance scope and request fingerprint return the same result |
| Message/worker idempotency | Queue redelivers an event or worker restarts | Operation ID, state check, lease, and fencing |
| Provider side-effect idempotency | Provider create ran but broker missed the response | Provider idempotency key or lookup by external reference/tag |

### Request Fingerprint

The fingerprint includes only fields affecting the business outcome: service ID, plan ID, canonicalized parameters, platform/tenant scope, and relevant options. Do not hash raw JSON if key ordering or number formatting can vary without changing semantics.

If the same instance ID is sent again with the same fingerprint, return the existing operation/result. If the fingerprint differs, handle per the OSB contract and broker conflict policy. Never create a new operation for a conflicting request on the same instance.

### Provider Request Key

Generate a stable provider request key from the internal instance ID and operation ID, and persist it before calling the provider. If the provider supports idempotency headers/keys, reuse the exact same key across all retries.

If the provider does not support idempotency, define how to look up the resource by client token, tag, or deterministic external name. Do not assume a unique resource name alone guarantees idempotent creation; require a unique constraint or provider-side conditional create.

## 7. Transactional Outbox to Avoid Lost Jobs

A common failure:

1. Broker writes the operation to the database.
2. Process crashes before publishing the message.
3. Platform received HTTP 202, but no worker ever knows the job needs to run.

The transactional outbox closes this gap. The instance, operation, and outbox event are committed in the same transaction. The publisher reads unpublished events and sends them to the queue. If the process crashes after publishing but before marking published, the event may be sent again; workers must handle this idempotently.

The outbox publisher does not need to guarantee exactly-once delivery. The system needs at-least-once delivery paired with an idempotent consumer.

The event-claiming query can use row locks/leases so multiple publishers do not pick up the same event simultaneously. After publishing succeeds, update published_at. If a publisher dies, the lease expires and another process can pick up the event.

## 8. Worker Claiming Jobs with Leases and Fencing Tokens

Workers must claim operations with an atomic update. Leases allow another worker to take over when the old process dies; fencing tokens prevent the old worker from writing state after its lease expires.

Conceptual SQL example:

~~~sql
UPDATE broker_operation
SET state = 'IN_PROGRESS',
    lease_until = :lease_until,
    fencing_token = fencing_token + 1,
    attempt = attempt + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :operation_id
  AND (
      state IN ('QUEUED', 'RETRY_WAIT')
      OR (state = 'IN_PROGRESS' AND lease_until < CURRENT_TIMESTAMP)
  )
  AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP);
~~~

A worker proceeds only if the claim update succeeds and reads the new fencing token. Every subsequent result write must include the condition fencing_token = :claimed_token and check the instance version/owner.

If an old worker wakes up after a long pause, it holds a stale token, so its update must affect zero rows. It must stop and perform no further side effects. Database fencing alone cannot cancel an HTTP call already dispatched to a provider; thus provider idempotency and provider-side ownership checks remain essential.

### Heartbeat

A worker handling a long operation must renew its lease before expiration. Heartbeats may renew only if the token still matches. If renewal fails, the worker must stop processing or enter a safe state; never continue assuming it still owns the job.

## 9. Fault Injection Checkpoints to Simulate

Add a FaultInjector enabled only in the test/lab profile. It can throw an exception or stop the process at a checkpoint. Never expose a public endpoint capable of telling a production process to kill itself.

~~~java
public enum FailurePoint {
    BEFORE_ACCEPT_COMMIT,
    AFTER_ACCEPT_COMMIT,
    AFTER_WORKER_CLAIM,
    BEFORE_PROVIDER_REQUEST,
    AFTER_PROVIDER_CREATED,
    BEFORE_LOCAL_RESOURCE_SAVE,
    AFTER_LOCAL_RESOURCE_SAVE,
    BEFORE_OPERATION_TERMINAL,
    AFTER_TERMINAL_COMMIT
}

public interface FaultInjector {
    void hit(FailurePoint point);
}
~~~

A lab implementation can read a list of failure points from test configuration and trigger each only once. In integration tests, use a latch/barrier or test hook to halt the process at a checkpoint, then restart the worker container/process.

| Failure Point | State When Process Dies | Recovery to Prove |
|---|---|---|
| Before accept commit | No instance/operation/outbox | Platform retries request |
| After commit, before publish | Unpublished outbox exists | Publisher emits event |
| After worker claim | Operation IN_PROGRESS with lease | Lease expires, another worker claims |
| Before provider request | No side effect yet | Safe retry |
| After provider creates resource, before response | Provider has resource, broker outcome unknown | Lookup/idempotency before retry |
| After provider response, before local save | Provider has resource, mapping unsaved | Reconcile by provider request key/tag |
| After local resource save, before terminal commit | Mapping saved, operation non-terminal | Worker reads mapping and completes state |
| After terminal commit, before HTTP response/poll | Operation completed | Retry/poll returns same result |
| During deprovision after provider delete | Resource gone, local state still DEPROVISIONING | Inspect provider, confirm absence, finalize |

Not every failure point requires killing the OS process. You can use a test hook throwing exceptions to verify rollback/retry logic, complemented by process termination tests across persistence and network boundaries.

## 10. Running the Lab with a Fake Provider

The fake provider must persist resources externally so state does not vanish when the broker worker restarts. You can use a database or a persistent HTTP stub.

A fake resource:

~~~java
public record FakeProviderResource(
    String resourceId,
    String clientToken,
    String serviceId,
    String planId,
    String state
) {}
~~~

Fake endpoints can support:

- POST /resources: creates a resource, returning the same resource if the client token already exists.
- GET /resources/by-client-token/{token}: looks up a previous create result.
- GET /resources/{id}: reads status.
- DELETE /resources/{id}: deletes a resource; if already deleted, returns a consistent absence result.
- Fault modes: timeout before side effect, timeout after side effect, 429, 5xx, or malformed response.

The fake provider must clearly distinguish two scenarios:

1. Request times out before the provider creates the resource.
2. Provider creates the resource successfully, but the response is lost.

Both scenarios look like timeouts to the broker, yet retry handling differs. The second scenario is an unknown outcome and must perform a lookup before creating again.

## 11. Recovering When the Provider Created the Resource but the Broker Missed the ID

This is the most critical failure window.

Suppose a worker sends create with provider request key prov-req-abc. The provider creates database db-7788, but the response is lost or the process dies before writing provider_resource_id.

When the new worker takes over:

1. Read the operation and stored provider request key.
2. Call provider lookup by client token or corresponding tag.
3. If exactly one resource in scope is found, verify service/plan/region/owner.
4. Attach the resource ID to the instance in a transaction.
5. Transition the instance to ACTIVE and the operation to SUCCEEDED in the same transaction.
6. If not found, account for the provider consistency window and retry per policy.
7. If multiple resources are found, never pick or delete one arbitrarily; route to reconciliation and handle duplicates with auditing.

Pseudocode:

~~~java
public Mono<ProviderResource> ensureProvisioned(
        ProvisionOperation operation) {

    return provider.findByClientToken(operation.providerRequestKey())
        .switchIfEmpty(
            provider.create(
                operation.specification(),
                operation.providerRequestKey()
            )
        );
}
~~~

This example is safe only if findByClientToken and create have matching semantics. If the provider is eventually consistent, an immediate lookup after create might not see the resource yet. Use bounded retries/backoff for lookups and provider-side idempotency keys. If the provider lacks both lookup and idempotency, broker code alone cannot guarantee exactly-once; you need deterministic resource identities, external tags, or a reconciliation/manual approval process.

## 12. Completing the Mapping and Operation in One Transaction

Once the provider resource is identified, the broker must persist the mapping and operation state consistently.

~~~java
@Transactional
public void completeProvision(
        UUID instanceId,
        UUID operationId,
        long fencingToken,
        ProviderResource resource) {

    var instance = instanceRepository
        .lockById(instanceId)
        .orElseThrow();

    var operation = operationRepository
        .lockById(operationId)
        .orElseThrow();

    assertCurrentOwner(operation, fencingToken);
    assertProvisionOperation(operation, instance);

    instanceRepository.attachProviderResource(
        instanceId, resource.id(), InstanceState.ACTIVE);

    operationRepository.markSucceeded(operationId);
    outboxRepository.insert(
        OutboxEventFactory.provisionCompleted(instanceId, operationId));
}
~~~

In a real implementation, the transaction must verify update counts, version, and ownership epoch. If updating the instance succeeds while updating the operation fails, the transaction must roll back both. Never emit completion events before committing.

If the transaction commit response is lost at the client, the worker can re-read the operation. If the operation is already SUCCEEDED and the provider mapping exists, do not run provider create again.

## 13. Restarting Workers and Handling Abandoned Operations

When a worker restarts, the recovery scheduler must look for:

- IN_PROGRESS operations with expired leases.
- Unprocessed QUEUED operations.
- RETRY_WAIT operations ready to execute.
- Unpublished outbox events.
- Operations with a provider request key but no provider resource mapping.
- Operations in RECONCILIATION_REQUIRED needing re-verification.
- Instance states inconsistent with terminal operations.

Recovery procedure:

1. Read a suitably small batch of operations.
2. Claim with a new lease and fencing token.
3. Inspect operation state and instance version.
4. If a provider mapping already exists, inspect the resource before calling create.
5. If no mapping exists yet but a provider key exists, look up by key.
6. If the provider has no resource and the operation is still retryable, re-execute with the exact same provider key.
7. If the outcome is undetermined, transition to reconciliation.
8. Record conditional transitions and audit the attempt.
9. Proceed to the next batch with bounded concurrency.

Never reset all IN_PROGRESS operations to QUEUED on startup. Another worker might still be actively processing; only reclaim operations whose leases expired so the old token can no longer write.

## 14. Reconciliation: Comparing Desired State with Actual State

Reconciliation is the process of comparing the broker's desired state against actual provider resources and performing controlled repairs. It is not simply deleting every resource absent from the database.

Desired state comes from the instance/operation store. Actual state comes from provider APIs, tags/labels, account inventories, and resource metadata.

Every provider resource should carry sufficient metadata to trace it back:

- Broker identity.
- Opaque platform registration/scope reference.
- Internal instance ID or hash.
- Operation ID/client token.
- Service ID/plan ID if permitted by provider tagging policies.
- Environment/region.
- Ownership epoch or generation.
- Created/managed-by marker.

Never put credentials, raw tenant data, or personal information into provider tags.

### Classifying Reconciliation Findings

| Broker State | Provider Actual | Handling |
|---|---|---|
| Instance + resource ID exist, provider resource matches | Match | No change; update observed timestamp |
| Instance PROVISIONING, no mapping, provider resource found by request key | Resource created, mapping missing | Attach mapping and complete operation after verification |
| Instance ACTIVE, provider resource absent | Missing resource | Record drift; verify deletion/manual action before changing state |
| No instance, provider resource has broker tag | Orphan candidate | Quarantine, check audit/owner; do not auto-delete immediately |
| Instance points to resource belonging to another account/tenant | Ownership mismatch | Stop, raise security alert; do not attach |
| One instance maps to multiple provider resources | Duplicate | Pick canonical via idempotency/audit; quarantine extras |
| Terminal operation, yet resource remains in old state | State inconsistency | Recompute from provider and conditionally transition |
| Provider API unreachable | Actual state unknown | Keep current state, retry reconciliation; do not assume absence |

### Do Not Auto-Delete Orphaned Resources

A resource missing a local record might belong to an incomplete migration, another broker, or manual creation. Before cleanup, verify the broker marker, provider account, creation timestamp, owner, legal holds, dependencies, and retention. Use quarantine/tags to block new allocations if appropriate; destructive cleanup requires explicit approval or policy.

## 15. Step-by-Step Reconciliation Algorithm

A reconciliation run can be implemented as follows:

1. Select an authenticated platform/provider account/region scope.
2. Generate a reconciliation run ID and persist a checkpoint.
3. Fetch a batch of instances/operations in scope from the state store.
4. Fetch provider inventory using pagination and appropriate filters.
5. Normalize provider resources into a map keyed by client token/resource ID.
6. Compare mappings and ownership.
7. Classify match, missing, orphan, duplicate, mismatch, and unknown.
8. Generate repair actions for safe cases.
9. Route ambiguous cases to manual review.
10. Persist results, metrics, audit records, and checkpoint.
11. Repeat until the scope is exhausted; re-runs must be idempotent.

Pseudocode:

~~~java
public Mono<ReconciliationResult> reconcile(
        ReconciliationScope scope) {

    return instanceRepository.findBatch(scope)
        .collectList()
        .flatMap(instances ->
            providerInventory.list(scope.providerAccount(), scope.region())
                .collectList()
                .flatMap(resources ->
                    reconciliationPlanner.plan(instances, resources)
                )
        )
        .flatMap(reconciliationExecutor::applySafeRepairs);
}
~~~

This is a conceptual example. For large inventories, never load all resources into memory; use pagination, streaming, or batching by tag/time window. The planner should produce decisions first, and the executor should apply only actions classified as safe. Every action requires an idempotency key and an audit record.

## 16. Safe Repairs for Each Drift Type

### Missing Mapping When Resource Exists

If the provider resource carries the right client token and matching service/plan and account/region, the provider ID can be attached. The transaction must verify the instance is still PROVISIONING and the operation is still the active one. Never attach if the instance was already deprovisioned or the ownership epoch changed.

### Instance ACTIVE When Provider Resource Disappeared

Do not immediately mark the instance FAILED if the provider is eventually consistent or the inventory API is stale. Inspect directly by resource ID, perform bounded retries, and check audit/provider deletion events. If the resource was genuinely deleted outside the broker, record drift and handle per policy: notify the platform, mark failed/lost, or initiate a recovery workflow. Never silently provision a replacement resource under the same instance ID if data was lost.

### Orphaned Provider Resource

Verify markers and account first. You can apply a quarantine tag or open a cleanup ticket. If policy permits automated cleanup, require that resource age exceeds retention, zero dependencies exist, no legal hold applies, and clear evidence confirms broker ownership.

### Duplicate Provider Resources

Identify the canonical resource using client tokens, creation timestamps, operation audits, and metadata. If two resources exist due to a buggy retry, verify which one consumers are connected to. Never delete a resource based merely on a similar name. Quarantine the duplicate, inspect data and dependencies, and only then clean up.

## 17. Handling Deprovision When a Process Dies Mid-Flight

Deprovisioning has a similar failure window:

- Broker records DEPROVISIONING.
- Worker sends delete to the provider.
- Provider deletes the resource.
- Worker dies before recording DEPROVISIONED.

Upon restart, the broker sees local state is still DEPROVISIONING. The new worker inspects the provider resource:

- If the resource still exists and belongs to the right instance, continue deleting with a stable idempotency key.
- If the provider returns not-found and scope/identity are verified, treat the desired deprovision state as achieved and complete the operation.
- If the provider API is unreachable, keep the operation pending retry/reconciliation.
- If the resource ID belongs to another owner, stop and alert.

Not-found counts as success only after calling the right provider account/region and verifying resource identity. Querying the wrong account can return not-found even while the resource still exists in another account.

## 18. Applying This to Bind and Unbind

Binding creates credentials or access permissions for a consumer. The broker must persist binding intent and an operation before creating credentials, just like provisioning.

If a worker dies after the provider creates a user/database role but before saving the binding record, recovery must look up the credential/sub-resource by binding ID or client token. Never create a new user on every retry.

When unbinding:

1. Mark the binding UNBINDING.
2. Persist the operation and outbox entry.
3. Revoke the credential/role at the provider.
4. Verify the credential is no longer valid.
5. Mark the binding UNBOUND and the operation terminal.

If the provider revoked it before the broker saved state, retry revocation must be idempotent; provider responses such as not-found or credential-disabled can represent the desired state after verifying the right binding. Never delete binding metadata before persisting the audit record and revocation outcome.

## 19. Backoff, Retry Budgets, and Dead-Letter Queues

Retries must be bounded so the broker does not amplify outages.

Sample policy:

~~~java
Duration retryDelay(int attempt) {
    long baseSeconds = 2L;
    long maxSeconds = 300L;
    long exponential = Math.min(
        maxSeconds,
        baseSeconds * (1L << Math.min(attempt, 8))
    );
    return Duration.ofSeconds(withJitter(exponential));
}
~~~

This is pseudocode. In a real implementation, prevent overflow, choose appropriate jitter, and configure max attempts/total retry window. Retrying 429 should honor Retry-After if returned by the provider. Never infinitely retry validation or permanent authorization failures.

| Error | Action |
|---|---|
| Timeout before knowing provider outcome | Lookup/idempotency before retry |
| 429/rate limit | Backoff, honor Retry-After |
| 5xx/transient network | Bounded retry |
| 400/validation | FAILED, do not retry |
| 401/403 | Stop or pause provider scope, fix credentials/permissions |
| Quota exhausted | Wait for capacity or route per policy |
| Unknown outcome | RECONCILIATION_REQUIRED |
| Max attempts reached | DLQ/manual review per policy |

A DLQ is not where responsibility ends. It requires dashboards, an owner, retry/replay procedures, and retention. When replaying, preserve the operation ID and provider request key; never generate a new request key.

## 20. Last Operation and Platform Polling

If provisioning was accepted asynchronously, the platform will poll the last operation endpoint. Responses must reflect the current operation:

| Internal Operation | OSB-Facing State |
|---|---|
| ACCEPTED/QUEUED | In progress |
| IN_PROGRESS | In progress |
| RETRY_WAIT | In progress |
| RECONCILIATION_REQUIRED | In progress or a processing state supported by contract/version; never report succeeded |
| SUCCEEDED | Succeeded |
| FAILED | Failed |

Exact mappings must adhere to the OSB API version and framework response model. Never return arbitrary internal states when the contract only accepts a fixed set of values. Error descriptions should help platforms/operators diagnose issues without containing secrets or stack traces.

Operation tokens must remain stable across retries and restarts. If the platform resends a provision request due to a lost initial response, the broker must locate the already created instance/operation and return the exact same operation reference instead of creating a new operation.

## 21. Fault Injection in Spring Tests

Faults can be injected at checkpoints via an interface:

~~~java
@Component
@Profile("fault-lab")
public class ConfigurableFaultInjector implements FaultInjector {

    private final FaultPlan faultPlan;

    @Override
    public void hit(FailurePoint point) {
        if (faultPlan.consumeOnce(point)) {
            throw new SimulatedProcessFailure(point.name());
        }
    }
}
~~~

Conceptual test example:

~~~java
@Test
void shouldRecoverWhenProviderCreatedResourceButLocalSaveFailed() {
    faultPlan.failOnce(FailurePoint.AFTER_PROVIDER_CREATED);

    assertThatThrownBy(() -> runProvisionWorker(operationId))
        .isInstanceOf(SimulatedProcessFailure.class);

    restartWorker();

    runRecoveryWorker();

    assertThat(instanceRepository.find(instanceId).state())
        .isEqualTo(InstanceState.ACTIVE);

    assertThat(providerFake.resourcesFor(clientToken))
        .hasSize(1);
}
~~~

In practice, worker tests may be reactive/asynchronous and must wait on conditions with a timeout rather than calling synchronous methods as in this example. To simulate a true process crash, run the worker in a separate process/container, enable a fault hook that writes a marker, and terminate the process. Restart against the same database/queue/fake provider and run recovery.

Never use fixed Thread.sleep durations to wait for jobs. Use latches, Awaitility, or deadline-bounded polling; tests must fail explicitly when conditions are not met.

## 22. Tiered Capstone Exercises

### Exercise A — Crash Before Recording Request

1. Enable fault BEFORE_ACCEPT_COMMIT.
2. Send PUT provision.
3. Verify no instance, operation, or outbox event exists.
4. Resend the same request.
5. Verify only one instance/operation is created.

Outcome: uncommitted requests allow retries to start a clean execution.

### Exercise B — Crash After Commit, Before Publish

1. Enable fault AFTER_ACCEPT_COMMIT.
2. Send PUT and confirm the response returns only after commit succeeds.
3. Stop the publisher before emitting the event.
4. Restart the publisher.
5. Verify the outbox event is published and a worker picks up the job.

Outcome: accepted operations are never lost.

### Exercise C — Crash After Provider Side Effect

1. Enable fault AFTER_PROVIDER_CREATED.
2. Send provision.
3. Verify the fake provider has one resource while the broker has not persisted the provider ID.
4. Stop and restart the worker.
5. Run recovery lookup by provider request key.
6. Verify the broker attaches the right resource and creates no second resource.

Outcome: unknown outcomes are resolved via lookup/idempotency.

### Exercise D — Worker Lease Expires and Stale Worker Returns

1. Worker A claims operation and acquires fencing token N.
2. Pause A longer than the lease duration.
3. Worker B claims operation and acquires token N+1.
4. Resume A and attempt to write state.
5. Verify A's update is rejected.
6. Verify B completes the operation.

Outcome: no stale worker overwrites newer state.

### Exercise E — Deprovision Succeeds but Local State Not Yet Updated

1. Enable fault after provider delete.
2. Verify the provider resource disappeared while the instance remains DEPROVISIONING.
3. Restart the worker.
4. Inspect the right provider account/resource ID.
5. Verify not-found is handled as desired state achieved.
6. Verify the operation succeeds without deleting any wrong resource.

Outcome: safe deprovision retries.

### Exercise F — Orphaned and Duplicate Resources

1. Create a provider resource with a broker marker but no local instance.
2. Create an additional resource with a duplicate client token in the fake provider if supported.
3. Run reconciliation.
4. Verify both are classified with decisions/audits.
5. Verify the system does not auto-delete resources without sufficient evidence.
6. Execute cleanup only via an owner/approved action in the lab.

Outcome: reconciliation distinguishes automated repairs from cases needing review.

## 23. Fault Matrix and Expected Outcomes

| Fault Point | Broker DB | Provider | Expected Recovery |
|---|---|---|---|
| Before accept commit | No record | No resource | Platform retry |
| After accept commit | Instance/operation/outbox exist | No resource yet | Outbox republishes |
| After worker claim | Operation IN_PROGRESS, lease | No resource yet | Reclaim after lease expiry |
| Before provider request | Operation running | No resource yet | Retry same operation |
| Provider created, response lost | Mapping may be absent | Resource exists | Lookup by provider key, attach |
| After local resource save | Mapping exists | Resource exists | Read mapping, complete operation |
| Before terminal commit | Instance may be ACTIVE in uncommitted tx | Resource exists | Tx rolls back or reads committed state then completes |
| After terminal commit | Operation SUCCEEDED | Resource exists | Poll/retry returns same result |
| After provider delete | Instance DEPROVISIONING | No resource | Inspect, mark deprovisioned |
| Stale Worker A | State owned by B | Present/absent per stage | Fencing rejects A's write |

In tests, check record counts, provider resource counts, ownership epochs, operation tokens, provider request keys, and audit events. Do not check only the final HTTP status.

## 24. Observing and Auditing Recovery

Every worker claim/retry/reconcile must record:

- Internal operation ID and instance ID.
- Platform/tenant scope as protected internal IDs.
- Operation type and attempt number.
- Worker identity and fencing token.
- Opaque or appropriately hashed provider request key.
- Fault point/test run ID if running in the lab.
- Provider response category and latency.
- Before/after states.
- Repair action and reason code.
- Correlation ID and timestamp.

Never log tokens, passwords, connection URIs with secrets, raw request bodies, or provider credentials. For metrics, use low-cardinality labels such as operation type, provider, result, and reason class. Keep instance/operation IDs in logs or traces.

Useful metrics:

| Metric | Purpose |
|---|---|
| broker_operation_attempts_total | Count worker attempts |
| broker_operation_recovery_total | Count reclaimed operations |
| broker_operation_reconciliation_total | Count reconciliation outcomes |
| broker_provider_duplicate_resource_detected_total | Detect duplicates |
| broker_orphan_resource_detected_total | Detect orphan candidates |
| broker_stale_worker_write_rejected_total | Fencing rejections of stale writes |
| broker_outbox_oldest_unpublished_age_seconds | Monitor outbox backlog |
| broker_operation_oldest_in_progress_age_seconds | Detect stuck operations |

## 25. Acceptance Criteria

The capstone passes only when the following evidence can be reproduced and recorded in the test report:

- [ ] Provision requests create only one instance record within scope.
- [ ] Instance, operation, and outbox are committed in the same transaction.
- [ ] Crash after commit does not lose the job.
- [ ] Duplicate messages do not create duplicate provider resources.
- [ ] Crash after provider create recovers via lookup/idempotency.
- [ ] Provider resource mapping and terminal operation state commit consistently.
- [ ] Stale workers cannot write after the fencing token changes.
- [ ] last_operation returns accurate state with a stable token.
- [ ] Deprovision crashes after provider delete can finish after restart.
- [ ] Reconciliation detects missing, orphan, duplicate, and ownership mismatches.
- [ ] Ambiguous resources are not auto-deleted.
- [ ] Bind/unbind retries do not issue or revoke the wrong credentials.
- [ ] DLQ has an owner and a replay procedure.
- [ ] Logs/audits contain no secrets.
- [ ] Fault injection is enabled only in test/lab environments.
- [ ] Runbooks exist for restart, reconciliation, and cleanup.

## 26. Runbook When an Operation Gets Stuck After Restart

When the platform reports an incomplete operation:

1. Locate the instance by platform registration and external instance ID.
2. Fetch the current operation token and state from the database.
3. Inspect updated_at, attempt, lease expiry, and worker heartbeat.
4. Check outbox/queue/DLQ to locate where the job sits.
5. Search logs using the correlation ID and operation ID.
6. Check the provider resource by resource ID, client token, or broker tag.
7. Classify: provider request not sent, provider not created, created but unsaved, already completed, or unknown outcome.
8. Reclaim the operation only after lease expiration and once a new fencing token is issued.
9. Run retry with the same provider request key or appropriate reconciliation.
10. Verify instance state, provider resource, operation state, and platform polling.
11. Record an audit entry and close the incident once drift is zero.

Never manually reset state with raw SQL without understanding worker leases, operation tokens, and provider side effects. If data repair is necessary, use a repair command with dry-run, ownership checks, auditing, and idempotency.

## 27. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling provider before saving operation | Crash loses trace of request | Commit instance/operation/outbox first |
| Committing DB then publishing queue directly | Crash between steps loses job | Transactional outbox |
| Generating new provider key per retry | Duplicate resources | Persist and reuse provider request key |
| Treating timeout as provider failure | Retries create even if resource exists | Lookup/reconcile unknown outcomes |
| Resetting all IN_PROGRESS on restart | Two workers operate simultaneously | Lease expiry and fencing |
| Lease without fencing | Stale worker writes after lease expiry | Monotonic token and conditional write |
| Writing mapping and operation in two transactions | Inconsistent state | Commit in the same transaction |
| Deleting orphans immediately when DB record missing | Accidentally deletes migrating resource | Quarantine, verify owner, approval |
| Using external instance ID as provider ID | Cannot locate actual resource | Store platform ID and provider ID separately |
| Reconciliation loading full inventory into memory | OOM on large systems | Pagination and batching |
| Retrying permanent errors | Amplifies load and prolongs incident | Classify retryable/permanent |
| Replaying DLQ with a new operation | Breaks idempotency | Preserve operation ID and provider key |
| Testing only up to HTTP 202 | Does not prove provider completed | Assert state, mapping, and provider inventory |
| Fault hooks enabled in production | Risk of intentionally killing workers | Test/lab profile and access controls |

## 28. Practice Summary

Mid-flight failures are normal in distributed systems. Processes can die after committing, queues can redeliver, providers can execute side effects while responses are lost, and stale workers can wake up after lease expiration. A broker must be designed to recognize each scenario and recover from durable data.

When completing **SPRING_CLOUD_SERVICE_BROKER**, remember:

- Persist instance, operation, and outbox in a single transaction before confirming async requests.
- Keep operation tokens, request fingerprints, and provider idempotency keys stable across retries.
- Pair leases with fencing tokens to control workers across restarts.
- After timeouts with unknown outcomes, inspect/lookup the provider before repeating side effects.
- Persist provider resource mappings and terminal operation states consistently.
- Reconciliation must classify match, missing, orphan, duplicate, and unknown.
- Auto-repair only cases with clear ownership evidence; ambiguous resources need review.
- Deprovision, bind, and unbind must also be idempotent with recovery paths.
- Use controlled fault injection to prove every failure window.
- Test using a database/queue/fake provider with persistence across restarts.
- Maintain audits, metrics, and runbooks for real incident operations.

A reliable broker never relies on the assumption that a worker will run to completion. It persists enough state to resume after restarts, distinguishes whether side effects occurred, and modifies resources only with verified proof of ownership.
