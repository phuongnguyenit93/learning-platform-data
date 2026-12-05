# Repeated Deprovisioning, Non-Existent Instances, and Appropriate Responses

Deprovisioning is the operation that asks the service broker to reclaim a provisioned service instance. In practice, a request may be sent multiple times: the platform times out even though the broker already deleted the resource, a worker finishes cleanup but crashes before persisting state, or an operator re-runs the operation after failing to receive a result. The broker must handle these repeated calls without raising false errors, accidentally deleting unrelated resources, or misleading the platform about instance state.

In the SPRING_CLOUD_SERVICE_BROKER module, deprovision must be designed to be idempotent. Resending the same reclamation request still brings the system to the same final state of the instance being deprovisioned. When an instance no longer exists, the broker needs to recognize this as an achieved state and return a response compliant with the Open Service Broker API (OSB API) contract. When the operation is not yet complete, the broker must persist the operation, continue cleanup safely, and report progress asynchronously if supported.

## 1. The OSB deprovision contract

The platform invokes the deprovision operation using HTTP DELETE on the service instance:

    DELETE /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}
    X-Broker-API-Version: 2.17
    Authorization: Basic ...

The identifiers serve distinct roles:

| Value | Meaning | How the broker uses it |
|---|---|---|
| instance_id | Instance identifier in the broker | Looks up the record and resources to reclaim |
| service_id | Service definition the instance belongs to | Cross-checks against stored data |
| plan_id | Plan under which the instance was created | Verifies consistency and applies matching cleanup |
| accepts_incomplete | Indicates whether the platform accepts async operations | Decides whether an accepted operation can be returned while cleanup is unfinished |

The broker must authenticate the caller and validate identifiers before deleting. Never use `service_id` or `plan_id` from the query string as the sole source for choosing backend resources. The stored instance record is the authoritative source for tenant, resource reference, current plan, and associated bindings.

Common deprovision responses:

| HTTP response | Meaning | Platform behavior |
|---|---|---|
| 200 OK | Deprovisioning completed synchronously | Can treat the instance as deprovisioned |
| 202 Accepted | Broker accepted the operation and is processing asynchronously | Platform polls last operation by operation key |
| 410 Gone | Instance has been deprovisioned or no longer exists per OSB deprovision semantics | Platform treats the instance as gone and stops resending deprovision requests |

Other error responses must be mapped according to the OSB version and framework supported by the broker. Do not return 200 while cleanup is still running; do not return 202 if the broker does not persist the operation durably enough to resume after a process restart. For vanished instances, 410 Gone is a useful protocol signal allowing the platform to close out the instance lifecycle instead of continually retrying a non-existent resource.

## 2. Idempotency of the deprovision operation

An operation is idempotent when executing it once or multiple times leaves the system in the same final state. For deprovision, the desired final state is:

- Resources belonging to the instance have been reclaimed or confirmed absent.
- Bindings and credentials requiring revocation have been processed per policy.
- The broker no longer treats the instance as active.
- Reservations/quotas are effectively released exactly once.
- Duplicate requests do not introduce additional errors or dangerous side effects.

Idempotency does not mean every call must return the exact same HTTP code. The first call may return 202 while cleanup runs; a subsequent call may return 202 with the active operation; after completion, a duplicate request may receive 410 Gone. What must remain consistent is the final state and the semantic meaning received by the platform.

Example:

| Call | Broker/backend state | Appropriate behavior |
|---|---|---|
| First DELETE | Instance active, cleanup finishes quickly | Clean up and return 200 |
| First DELETE | Instance active, cleanup takes time | Persist operation and return 202 if request allows async |
| Duplicate DELETE while operation runs | Deprovision operation already exists for instance | Do not create a second delete operation; return running operation state per contract |
| DELETE after cleanup completes | Instance confirmed gone | Return 410 Gone per deprovision semantics |
| DELETE after timeout while backend already deleted resource | State store has not yet updated | Reconcile backend, complete state, and return appropriate outcome |

If a duplicate request is treated as a brand-new operation without checking current state, the broker could issue multiple delete commands, release quota multiple times, or accidentally delete a recreated resource with the same name.

## 3. Distinguishing non-existent instances from transient lookup failures

Not every case where a repository returns no record carries the same meaning. The broker must distinguish:

| Scenario | Meaning | Handling direction |
|---|---|---|
| Instance already deprovisioned with tombstone | Broker knows the instance was reclaimed | Return 410 Gone |
| Instance never existed within broker scope | No valid record or trace | Apply OSB not-found semantics, typically ending deprovision as gone if verified |
| Record temporarily unreadable | Database timeout, connection error, or replica lag | Do not conclude the instance is gone; return appropriate dependency error so platform retries |
| Record exists but backend resource does not | Resource was deleted outside the broker or earlier cleanup succeeded | Reconcile, mark deprovisioned, and return appropriate deprovision result |
| Backend unreachable | Unclear whether resource remains or is gone | Keep operation/state for retry or report transient error |
| ID belongs to another tenant/caller | Caller lacks permission on the instance | Reject per authorization policy, do not leak another tenant's data |

The key rule is never to turn an infrastructure failure into "instance does not exist". For instance, a repository timeout does not prove the record was deleted; a Kubernetes API returning 503 does not prove the pod or volume vanished. Only return a deprovisioned status when the broker has sufficient evidence from the state store or backend.

If the broker stores a tombstone, the tombstone should retain at minimum the instance ID, service ID, necessary tenant scope, last operation ID, completion timestamp, and cleanup outcome. It does not need to keep secrets or full parameters. A tombstone helps distinguish a deleted instance from a completely unknown ID and supports answering duplicate requests.

## 4. State machine for deprovision

A clear state machine helps handle duplicate requests and recover from failures:

    ACTIVE
      -> DEPROVISION_REQUESTED
      -> DEPROVISIONING
      -> DEPROVISIONED

Error branches can be represented as:

    DEPROVISIONING
      -> DEPROVISION_RETRYABLE
      -> DEPROVISIONING

    DEPROVISIONING
      -> DEPROVISION_FAILED
      -> RECONCILING
      -> DEPROVISIONING or DEPROVISIONED

State meanings:

| State | Meaning |
|---|---|
| ACTIVE | Instance is active and can accept a deprovision request |
| DEPROVISION_REQUESTED | Broker recorded the request, cleanup not yet started |
| DEPROVISIONING | Worker or synchronous process is reclaiming resources |
| DEPROVISION_RETRYABLE | Encountered a transient error, can continue |
| DEPROVISION_FAILED | Cannot complete automatically; needs triage or intervention |
| RECONCILING | Reconciling broker state with backend after error or timeout |
| DEPROVISIONED | Confirmed resources have been reclaimed or no longer exist |

You do not have to use these exact state names. What matters is distinguishing "currently deleting", "retryable error", "needs reconciliation", and "confirmed deleted". With only a single boolean `deleted` flag, the broker struggles to know whether a duplicate call should resume cleanup, return an existing operation, or terminate with 410.

## 5. Persisting the operation before executing cleanup

For asynchronous cleanup, the broker must durably record the operation before returning 202. The operation record should contain:

| Field | Purpose |
|---|---|
| operationId | Unique identifier for the accepted deprovision attempt |
| instanceId | Instance to reclaim |
| operationType | DEPROVISION |
| status | PENDING, IN_PROGRESS, SUCCEEDED, or FAILED |
| attempt | Number of worker attempts so far |
| idempotencyKey | Key identifying duplicate requests if applicable |
| startedAt/completedAt | Start and completion timestamps |
| lastErrorCode | Normalized error code, storing no secrets |
| version | Record version for concurrency control |

Upon receiving the first DELETE, the application service should use a transaction to:

1. Lock or check the version of the instance.
2. Confirm no other lifecycle operation is currently running.
3. Create the deprovision operation.
4. Transition the instance to DEPROVISION_REQUESTED or DEPROVISIONING.
5. Write an outbox event for a worker to pick up.
6. Commit the transaction.

The worker reads the outbox, claims the operation, and performs cleanup. If the broker crashes after commit but before sending the message, the outbox remains for the worker to process after restart. If the broker returns 202 before persisting the operation, the platform may poll an operation key that the broker cannot find.

## 6. Handling duplicate requests while an operation is running

When another DELETE arrives while the instance is already in DEPROVISION_REQUESTED or DEPROVISIONING, the broker must find the active operation instead of creating a new one.

A handling rule:

1. Look up the instance by ID and determine tenant/caller.
2. If the instance has an active deprovision operation, return the corresponding accepted/operation result per framework capabilities and OSB contract.
3. Do not issue extra parallel cleanup commands for the same resource reference.
4. If the operation already completed and the instance has a tombstone, return 410 Gone.
5. If the operation suffered a transient failure, resume the same operation or create a retry linked to the previous operation per policy.

Pseudocode example:

    public Mono<DeprovisionDecision> requestDeprovision(
            String instanceId,
            CallerContext caller) {

        return repository.findById(instanceId)
                .flatMap(instance -> accessPolicy.verify(caller, instance)
                        .then(Mono.defer(() -> {
                            if (instance.status() == DEPROVISIONED) {
                                return Mono.just(DeprovisionDecision.gone());
                            }
                            if (instance.status() == DEPROVISIONING) {
                                return operationRepository
                                        .findActiveDeprovision(instanceId)
                                        .map(DeprovisionDecision::inProgress);
                            }
                            return startDeprovision(instance);
                        })))
                .switchIfEmpty(repository.findTombstone(instanceId)
                        .map(ignored -> DeprovisionDecision.gone())
                        .defaultIfEmpty(DeprovisionDecision.notFound()));
    }

This is pseudocode describing business decisions, not a complete implementation. Handle repository errors separately so `switchIfEmpty` is not triggered mistakenly on database access errors. In a multi-replica environment, reading state and creating an operation must be protected by transactions, unique constraints, or optimistic locking; in-memory checks cannot prevent two concurrent requests.

## 7. Ordered and re-runnable resource cleanup

A service instance can own multiple resources:

- Databases or database clusters.
- Volumes and snapshots.
- Secrets, users, roles, and credentials.
- Network policies, firewall rules, or endpoints.
- Backup schedules and monitoring registrations.
- Bindings or application access permissions.

Cleanup should be split into steps with stable identifiers. Example:

| Step | Task | Completion condition |
|---|---|---|
| 1 | Prevent instance from receiving new operations | Instance marked as deprovisioning |
| 2 | Revoke bindings/credentials per policy | Bindings no longer hold access permissions |
| 3 | Delete workload or database resource | Backend confirms resource is gone |
| 4 | Delete dependent volumes/snapshots/networks if owned by instance | Dependent resources handled |
| 5 | Delete or revoke secrets | No valid credentials remain |
| 6 | Release quota/reservation | Usage updated exactly once |
| 7 | Write tombstone and complete operation | State store records DEPROVISIONED |

Actual ordering depends on the service type. Some resources require keeping snapshots before deletion; some credentials must be revoked early to block access during cleanup. The broker must define order according to the dependency graph and data retention policy.

Every step must be safe to re-run. If deleting a secret succeeded the first time but the worker timed out before saving the checkpoint, the next attempt must treat "secret already absent" as an achieved result. Do not treat a resource-not-found response from the backend as a fatal error when the step's goal is ensuring the resource does not exist and the broker verified the right resource reference.

Do not delete resources solely by a client-supplied name. Use resource IDs or broker-created ownership metadata such as instance ID, broker ID, and operation ID. This avoids accidentally deleting shared resources or another instance's resource with a similar name.

## 8. Handling partial failures and reconciliation

Deprovisioning is rarely a single delete command. A database may be deleted while a volume remains; secrets may be revoked while network rules remain; the backend may time out even though the operation succeeded.

The broker should save checkpoints per resource group or cleanup step:

    {
      "instanceId": "instance-123",
      "operationId": "deprovision-op-456",
      "steps": {
        "revokeBindings": "SUCCEEDED",
        "deleteDatabase": "SUCCEEDED",
        "deleteVolume": "RETRYABLE",
        "deleteSecrets": "PENDING"
      }
    }

This is illustrative data. A real state store should use typed structures and version control. When a worker reruns, it resumes only incomplete steps or reconciles steps with uncertain outcomes.

Reconciliation must distinguish:

- Backend confirms resource exists: continue deleting.
- Backend confirms resource does not exist: mark cleanup step succeeded.
- Backend unreachable: keep retryable state, do not conclude deleted.
- Backend returns permission error: stop automatic retries if credentials or policies require fixing.
- Backend returns conflict error: re-read state and determine whether to continue or intervene.

Do not mark the instance DEPROVISIONED merely because the broker database deleted the primary record. Completion state must rely on the cleanup policy and evidence that all resources within reclamation scope have been handled.

## 9. Idempotency in the infrastructure adapter

The application service can guarantee one active operation per instance, yet the adapter must also tolerate retries. Key techniques:

- Use stable resource IDs when calling delete; avoid generating new resource names per attempt.
- Before deleting, look up the resource via broker ownership metadata.
- Treat a "not found" response as success once the target resource is verified and the goal is ensuring its absence.
- Send an idempotency key or operation ID to the backend if the API supports it.
- Save checkpoints after every side-effecting step.
- Do not retry authorization, validation, or unrecoverable resource conflict errors indefinitely.
- Use backoff and jitter for transient errors such as rate limits or service unavailable.

Hypothetical adapter example:

    public Mono<CleanupResult> deleteDatabase(
            String resourceId,
            String instanceId,
            String operationId) {

        return databaseClient.delete(resourceId, operationId)
                .thenReturn(CleanupResult.deleted())
                .onErrorResume(DatabaseNotFoundException.class,
                        error -> verifyOwnershipTombstone(resourceId, instanceId)
                                .thenReturn(CleanupResult.alreadyAbsent()));
    }

The adapter may treat not found as success only after verifying that the resource ID belongs to the instance being processed. If the resource ID is wrong or ownership cannot be verified, never swallow the error since it risks mis-deletion or masking mapping bugs.

## 10. Synchronous and asynchronous responses

If cleanup completes within the request and the broker has updated state, it can return 200 OK. If cleanup takes time and the platform sends `accepts_incomplete=true`, the broker can persist the operation and return 202 Accepted with an operation key per the OSB contract.

If the platform does not accept asynchronous operations, the broker must not return 202. When unable to complete synchronously, return the appropriate error per OSB/framework rules for operations requiring async when the request disallows it; never fabricate a fake success response.

An async flow:

    Platform -> Broker: DELETE service instance
    Broker -> State store: Persist DEPROVISIONING + operation
    Broker -> Platform: 202 Accepted + operation key
    Worker -> Infrastructure: Reclaim resources one by one
    Infrastructure -> Worker: Per-step results
    Worker -> State store: Update checkpoint and operation
    Platform -> Broker: GET last_operation
    Broker -> Platform: IN_PROGRESS or SUCCEEDED
    Worker -> State store: Persist DEPROVISIONED + tombstone

When the operation succeeds, the last operation endpoint returns the completed state per OSB. Subsequent duplicate DELETE requests can receive 410 Gone. Do not return 202 for an operation that lacks a worker/reconciler responsible for continuing it.

## 11. Releasing quota and updating state exactly once

Deprovision typically releases quotas or reservations held by the instance. If duplicate requests cause the broker to subtract usage multiple times, tenant quotas become inaccurate. Tie quota release to the operation or an atomic state transition.

One way to implement this:

1. When the instance moves to DEPROVISIONING, mark the quota allocation as pending release.
2. Only after cleanup satisfies completion criteria, transition the allocation to RELEASED.
3. Use a unique key per instance/allocation so the release step can re-run without subtracting usage a second time.
4. Update instance, operation, allocation, and tombstone in an appropriate transaction.
5. If the quota service is separate, use outbox/inbox or idempotency keys to synchronize eventual consistency.

Do not release quota immediately when starting DELETE if the backend might fail and the instance still holds resources. If the product needs to hold quota during cleanup, state must clearly show the reservation is being released. Only after confirming resources are gone does the broker finalize usage to released.

## 12. Retaining tombstones and retention policy

A tombstone is a minimal trace indicating an instance has been reclaimed. It supports handling duplicate requests, investigating incidents, and avoiding unnecessary recreation of operations.

A tombstone can contain:

- Instance ID and service ID.
- Tenant scope or protected reference key.
- Last operation ID.
- Deprovision completion timestamp.
- Cleanup outcome and state version.

Never store passwords, tokens, private keys, or full parameters in a tombstone. Tombstone retention duration should balance recognizing duplicate requests, audit requirements, and data retention policies. When a tombstone expires, the broker still needs safe handling if a stale DELETE arrives; never derive backend resource IDs solely from an arbitrary instance ID.

If instance IDs can be reused, a generation or internal resource identity is required so an old tombstone does not affect a new instance. In practice, it is usually simpler if instance IDs are treated as unique and never reused across the system's lifetime.

## 13. Integration with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides an extension point for deprovisioning in the instance lifecycle service, typically `ServiceInstanceService`. The handler receives the framework's request model, translates it into a command, and returns a result matching the response type required by the library version.

The application service should be responsible for:

- Authenticating the caller and checking permissions on the instance.
- Cross-checking service ID, plan ID, and tenant against stored records.
- Detecting already-deprovisioned instances or running operations.
- Creating or locating idempotent operations.
- Coordinating cleanup and reconciliation.
- Updating state, quota allocations, and tombstones.
- Selecting the business outcome so the OSB adapter maps it to 200, 202, or 410 per contract.

Do not put all cleanup logic in the controller or directly inside the handler method. Doing so makes sharing logic across retries, workers, and operational tasks difficult. Nor should infrastructure adapters craft OSB HTTP responses directly; adapters should only return standardized technical results.

## 14. Testing repeated deprovision and responses

Tests must cover both protocol responses and backend states:

| Test case | Expected result |
|---|---|
| DELETE active instance, cleanup completes synchronously | Returns 200 and state moves to DEPROVISIONED |
| DELETE active instance, cleanup needs async and request allows | Returns 202, operation persisted durably |
| Repeated DELETE while operation is running | Does not create parallel cleanup operation |
| DELETE after instance already deprovisioned | Returns 410 Gone per OSB semantics |
| Backend deleted resource but worker timed out | Retry/reconcile confirms resource absent and proceeds |
| Repository timeout | Does not conclude instance was deleted |
| Backend API unavailable | Operation kept for retry or returns appropriate transient error |
| One cleanup step succeeds, next fails | Checkpoint keeps outcome; retry avoids dangerous side-effect repetition |
| Quota release sent twice | Usage effectively released only once |
| Two concurrent DELETEs | Only one active deprovision operation for the instance |
| Instance ID belongs to another tenant | Does not leak info and does not delete resources |
| Tombstone already exists | Duplicate request recognized without issuing new backend delete |

Use integration tests with a real repository or test database to verify unique constraints, optimistic locking, and transactions. Adapter tests should simulate successful deletes, not found, timeouts after backend deletion, and permission errors. Contract tests verify HTTP responses and operation key bodies match the OSB version.

## 15. Common mistakes

- Returning 404 or 500 for every duplicate DELETE even after the instance has been reclaimed.
- Returning 200 immediately upon recording the request while cleanup is still unfinished.
- Returning 202 without durably persisting the operation.
- Creating a new operation for every duplicate request.
- Treating a database timeout or backend unavailability as proof the instance does not exist.
- Deleting broker records before retaining enough info to reclaim backend resources.
- Treating every not-found error from an adapter as success without verifying ownership.
- Releasing quota multiple times or prematurely.
- Failing to keep tombstones, making deleted instances indistinguishable from never-seen IDs.
- Allowing two workers to delete the same resource without locks or checkpoints.

## Conclusion

Repeated deprovisioning is normal in distributed systems because requests and responses can be lost, time out, or be retried. A service broker must make deprovision idempotent from the application service down to every infrastructure adapter: recognize running operations, verify actual resources, treat an absent resource as an achieved state once ownership is verified, and release quota exactly once. In OSB, 200 indicates completed synchronous cleanup, 202 indicates a persisted and accepted asynchronous operation, and 410 Gone informs the platform that the instance is gone and reclamation can conclude. State machines, checkpoints, tombstones, and reconciliation help the broker maintain consistent state even when multiple DELETE requests arrive simultaneously or workers fail mid-way.
