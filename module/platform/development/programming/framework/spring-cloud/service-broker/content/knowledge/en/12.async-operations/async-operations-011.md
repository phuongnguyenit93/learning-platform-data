# Storing Final Results, Retention Windows, and Handling Invalid Operations

When a provision, update, or deprovision operation needs to run longer than an HTTP timeout, a service broker can accept the request and execute it in the background. The platform receives an acceptance response and periodically calls the last operation endpoint to learn whether the operation is still running, succeeded, or failed. For polling to work reliably, the broker must retain the final result long enough after the worker completes.

A common design mistake is deleting the operation immediately upon marking it succeeded or failed. The worker may have finished, yet the platform is still waiting for its next poll. If the record has disappeared, the broker cannot distinguish a completed operation from an operation ID that never existed. Conversely, keeping every operation forever causes the state store to grow unboundedly and exposes unnecessary operational data.

In the SPRING_CLOUD_SERVICE_BROKER module, the operation processing lifecycle, terminal result retention window, and policy for invalid operations must be defined separately. The retention window must be long enough for the platform to retrieve the final outcome; cleanup must never affect running operations or instances that still require management.

## 1. Why final results must be stored

For asynchronous operations, the initial response does not contain the final result. The broker typically returns an accepted status along with an operation key for the platform to query later:

~~~http
PUT /v2/service_instances/instance-123?accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgres-service",
  "plan_id": "standard-plan",
  "parameters": {
    "storageGb": 200
  }
}
~~~

Example acceptance response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "op-8f31a6",
  "dashboard_url": "https://broker.example.test/operations/op-8f31a6"
}
~~~

The operation field is the key the platform uses to reference the running operation if the broker returns it. When polling, the platform calls the last operation endpoint with instance ID, service ID, plan ID, and operation key per the OSB contract:

~~~http
GET /v2/service_instances/instance-123/last_operation?service_id=postgres-service&plan_id=standard-plan&operation=op-8f31a6
X-Broker-API-Version: 2.17
~~~

The final result may be:

~~~json
{
  "state": "succeeded",
  "description": "Database expanded to 200 GB"
}
~~~

Or:

~~~json
{
  "state": "failed",
  "description": "Could not expand storage with the requested configuration"
}
~~~

The OSB status values commonly used for last operation are in progress, succeeded, and failed. The broker's internal states may be more detailed, but responses must map to the values supported by the advertised OSB version.

If the broker deletes the record right after the worker writes SUCCEEDED, the next poll cannot receive the success state. Thus, terminal results are part of the asynchronous contract, not just worker debug data.

## 2. Distinguishing operation lifecycle from result retention period

An operation has two distinct time spans:

- **Processing lifetime:** from when the broker accepts the request until the operation reaches a terminal state.
- **Result retention period:** the duration the broker continues keeping the result after the operation has succeeded or failed.

For example, provisioning takes 4 minutes and the broker keeps the final result for an additional 24 hours. The operation exists for over 24 hours total from its start, but retention only starts once the operation completes.

Do not apply a single fixed TTL from created_at to both running and completed operations. If an operation runs longer than the TTL, the record could be deleted while the worker is still creating resources. Instead, set expires_at only after the operation transitions to a terminal state.

| Timestamp | Meaning |
|---|---|
| created_at | When the broker accepted the operation |
| started_at | When the worker began processing |
| updated_at | Last time state or checkpoint changed |
| completed_at | When the operation reached a terminal state |
| expires_at | When the result becomes eligible for cleanup per retention policy |

expires_at is not a deadline for the worker to finish. If an operation is still PENDING or IN_PROGRESS, never delete it just because elapsed time since created_at is long. Operations running too long must be caught by separate timeout/deadline and recovery policies.

## 3. Operation data model

An operation record should store enough data to support polling, retries, auditing, and cleanup:

~~~java
public record OperationRecord(
        String operationId,
        String instanceId,
        String serviceId,
        String planId,
        String operationType,
        String status,
        String requestFingerprint,
        String resultCode,
        String resultDescription,
        Instant createdAt,
        Instant startedAt,
        Instant completedAt,
        Instant expiresAt,
        long version) {
}
~~~

This is an illustrative internal model defined by the application, not an OSB DTO. You can add attempt, leaseUntil, workerId, correlationId, previousPlanId, targetPlanId, or checkpoint references as needed. Avoid storing passwords, tokens, or full request parameters in the operation if unnecessary.

Identifier fields must be constrained:

- operationId is the stable key the platform can resend while polling.
- instanceId links the operation to the service instance.
- serviceId and planId help verify request context per contract.
- operationType distinguishes provision, update, and deprovision.
- requestFingerprint detects retry requests sharing a key but differing in payload.
- status drives the internal state machine.
- resultCode and resultDescription store normalized terminal results, never raw exceptions or stack traces.
- completedAt and expiresAt support retention and cleanup.

The operation key should be unpredictable and contain no secrets. Do not use an operation key as a bearer credential in place of endpoint authentication; callers must still be authenticated per broker mechanisms.

## 4. State machine and terminal results

An internal state machine might include:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_PROGRESS
    IN_PROGRESS --> IN_PROGRESS: checkpoint / retry
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> FAILED
    PENDING --> CANCELLED
    SUCCEEDED --> RETAINED
    FAILED --> RETAINED
    CANCELLED --> RETAINED
    RETAINED --> EXPIRED
    EXPIRED --> PURGED
~~~

RETAINED, EXPIRED, and PURGED can be internal data-management states; they do not need to be returned directly over OSB. When answering last operation, the broker maps:

| Internal state | OSB state |
|---|---|
| PENDING | in progress |
| IN_PROGRESS | in progress |
| SUCCEEDED | succeeded |
| FAILED | failed |
| CANCELLED | Per actual outcome and broker's OSB rules; usually failed if the operation did not achieve its goal |
| EXPIRED/PURGED | Terminal result no longer retained; handle as an expired/invalid operation per policy and contract |

Once an operation transitions to terminal, its outcome must become immutable. Never change a SUCCEEDED operation to FAILED just because secondary cleanup or auditing failed afterward. If compensation is needed, create a new workflow/operation and link it to the original operation.

## 5. Persisting final results atomically

A worker may complete a backend change yet fail before writing the result to the state store. For example, the database expanded successfully, but the broker lost connection to its management database right before updating the operation. When the worker retries, the broker must verify backend state and avoid applying an unintended second modification.

When confirming operation completion, update within a single transaction:

1. Write the confirmed instance state, e.g. ACTIVE with the new plan/configuration.
2. Mark the operation SUCCEEDED or FAILED.
3. Write completed_at, result_code, and a safe description.
4. Compute expires_at = completed_at + retention_period.
5. Write an audit/outbox event if required.

If instance state and operation state reside in the same database, a transaction guarantees consistency. If they reside across separate systems, use an outbox/inbox or an idempotent reconciliation process. Never leave the instance showing the new plan while the operation stays IN_PROGRESS indefinitely if the backend already finished.

Pseudocode example:

~~~java
@Transactional
public void completeSuccessfully(
        String operationId,
        InstanceSnapshot snapshot,
        Instant completedAt,
        Duration retention) {

    OperationRecord operation =
            operationRepository.findByIdForUpdate(operationId)
                    .orElseThrow(OperationNotFoundException::new);

    if (operation.isTerminal()) {
        return; // completion retry does not overwrite terminal result
    }

    instanceRepository.save(snapshot);
    operationRepository.markSucceeded(
            operationId,
            completedAt,
            completedAt.plus(retention),
            "COMPLETED",
            "Operation completed");
}
~~~

This is pseudocode; repository methods and InstanceSnapshot belong to the application. Check version/lease so a stale worker cannot write results after a newer worker. If the backend already changed while the state-recording transaction failed, the next run must reconcile with the backend before deciding the terminal result.

## 6. Choosing the result retention window

The retention period should reflect how long the platform may continue polling, retrying HTTP calls, and recovering from outages. No single number fits every broker. Choose a policy based on operation type, platform behavior, and audit requirements.

Example configuration table:

| Data type | Illustrative retention | Reason |
|---|---:|---|
| Running operation | No terminal TTL applied | Must be retained until completion or recovery handling |
| Terminal provision result | 24–72 hours | Gives platform time to poll and retry after interruptions |
| Terminal update result | 24–72 hours | May need re-polling after timeouts or restarts |
| Terminal deprovision result | 24–72 hours or longer policy | Platform may need to confirm deprovisioning |
| Instance tombstone | Per lifecycle and duplicate-request policy | Helps identify already-deleted instances |
| Minimal audit event | Per separate audit policy | Preserves trail without holding full operational payloads |

The durations above are illustrative configuration examples, not mandatory OSB values. The broker must set retention longer than the maximum polling/retry window the platform might execute, plus a safety margin for network outages, maintenance windows, and control-plane recovery.

Retention should be configured centrally and may vary by operation type. When updating policy, decide from which creation timestamp the new policy applies. Never silently shorten expires_at for existing terminal operations if doing so could prematurely delete results the platform is still waiting on.

## 7. Operation retention vs. worker leases and operation timeouts

These three mechanisms solve three different problems:

| Mechanism | Purpose | When applied |
|---|---|---|
| Operation timeout/deadline | Caps business processing duration | Operation runs longer than SLA or configured deadline |
| Worker lease | Identifies which worker holds execution rights for an operation | Worker claims work and must renew execution rights |
| Terminal result retention | Preserves results after operation completion | Operation is SUCCEEDED/FAILED/CANCELLED |

If a worker dies, its lease can expire so another worker takes over the operation. That does not make the operation expired and does not delete final results. Conversely, a succeeded operation can remain retained for many hours even though no worker is processing it anymore.

Never use terminal-result expires_at to govern leases. Nor treat lease expiry as proof that the backend did not execute the task. A new worker must read checkpoints and reconcile before reissuing commands with side effects.

## 8. Handling invalid operation keys

An operation key can become invalid for several reasons:

| Case | Meaning | Handling |
|---|---|---|
| Operation ID never existed | Request has a wrong key or does not belong to the broker | Do not guess another operation; return error per contract |
| Operation exceeded retention and was purged | Final result is no longer stored | Handle as expired/invalid operation per published response mapping |
| Operation belongs to another instance | ID used out of context or sent mistakenly by caller | Reject; never disclose another operation's data |
| Service/plan ID mismatch | Polling request does not match stored operation | Handle per OSB validation; never return another operation's result |
| Old operation key after instance has newer operation | Poll references a prior task | Return old operation's result if still within retention; do not silently switch to new operation |
| Running operation with expired worker lease | Another worker may need to resume | Retain operation, run recovery/reconcile; do not treat as terminal |
| Instance already deprovisioned | Resource lifecycle ended | Map per OSB last operation and instance semantics |

In particular, never blindly fetch the instance's latest operation and return it for every last operation request regardless of the sent operation key. If the platform is polling operation A while the broker returns operation B's result, the platform may draw wrong conclusions about provision/update/deprovision.

If the operation key is omitted from the request, the broker must apply the exact last operation rule of its supported OSB/framework version, such as identifying the relevant operation by instance and service/plan context. If an operation key is provided, verify it belongs to the right instance and operation type.

## 9. Distinguishing unknown, expired, failed, and in progress

These states are not interchangeable:

- **Unknown:** the broker has no record or tombstone proving the operation ever existed.
- **Expired:** the broker knows the operation existed, but its terminal result exceeded retention.
- **Failed:** the operation ran and ended with a failure outcome; this is a valid terminal result that must be retained during the retention window.
- **In progress:** the operation is still running or awaiting a worker/recovery.

Never return failed just because a record was not found; that turns a lookup failure into a business outcome. Never return in progress indefinitely for a purged operation; the platform will poll forever. Never return succeeded merely because the instance currently appears to exist; tie the result to the specific operation.

To distinguish unknown from expired, the broker can retain a minimal operation tombstone longer than the result payload:

~~~java
public record OperationTombstone(
        String operationId,
        String instanceId,
        String operationType,
        Instant completedAt,
        Instant resultPurgedAt) {
}
~~~

A tombstone does not need full response descriptions or parameters. It simply tells the broker the operation existed and its result was cleaned up. Once both the record and tombstone expire, old requests become unknown given remaining information.

## 10. Response mapping for last operation

The last operation endpoint must return accurate OSB states without exposing internal errors:

| Internal outcome | Appropriate response content |
|---|---|
| PENDING/IN_PROGRESS | state: in progress; brief progress description if helpful |
| SUCCEEDED | state: succeeded; confirmed completion description |
| FAILED | state: failed; normalized error description clear enough to show the operation did not succeed |
| Operation unknown/expired | Return error per OSB/framework version response codes and semantics; never fake a terminal state |
| Caller unauthorized to query | Reject per authorization policy; never disclose another tenant's operation |
| State store temporarily failing | Return appropriate dependency error; never guess whether the operation succeeded or failed |

Never include stack traces, SQL, secret names, tokens, or raw exception messages in description. Store an internal resultCode for support lookups, while responses use sanitized messages.

HTTP status codes for nonexistent operations, expired operations, or missing instances must map according to the exact OSB version and contract implemented by the broker. Do not blindly treat every case as 404 or 410; the two codes carry different semantics and can make the platform handle lifecycles differently. Contract tests must pin down the broker's exact behavior.

## 11. Integration with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides extension points for applications to implement last operation lookups in the service instance flow. Depending on the version, the handler receives a request model containing instance/service/plan identifiers and operation key, and returns the framework's operation status model.

Keep layering clear:

1. **OSB handler:** reads the request model and converts it to a LastOperationQuery.
2. **Application service:** verifies caller, instance, operation key, and state.
3. **Operation repository:** reads terminal or running records.
4. **Retention policy:** determines whether the record is within the published window or expired.
5. **Response mapper:** maps internal state to in progress, succeeded, or failed.

Pseudocode example:

~~~java
public Mono<LastOperationResult> getLastOperation(
        LastOperationQuery query) {

    return accessPolicy.verify(query.caller(), query.instanceId())
            .then(operationRepository.findForPolling(
                    query.instanceId(),
                    query.operationId(),
                    query.serviceId(),
                    query.planId()))
            .switchIfEmpty(Mono.error(new OperationNotFoundException()))
            .flatMap(operation -> {
                if (operation.isResultExpired(clock.instant())) {
                    return Mono.error(new OperationExpiredException());
                }
                return Mono.just(responseMapper.toOsbResult(operation));
            });
}
~~~

This is illustrative pseudocode; LastOperationQuery, LastOperationResult, and the repository belong to the application. Actual method signatures must follow your installed Spring Cloud Open Service Broker version. Never construct raw HTTP responses inside repositories or infrastructure adapters.

If the repository uses blocking queries, never execute them directly on a reactive application's event loop. Use reactive data access or an appropriate scheduler. State store reads should stay fast; the polling endpoint must never re-run the provisioning workflow just to determine an outcome.

## 12. Cleanup job for expired operations

A cleanup job can run periodically to locate terminal operations past expires_at. The job must be safe across multiple replicas and retryable:

1. Select a batch of operations in terminal state where expires_at <= now.
2. Skip records currently holding a lease or not in a terminal state.
3. Create a minimal tombstone if policy requires distinguishing expired from unknown.
4. Delete unnecessary payload/result fields or move them to an appropriate archive store.
5. Update purge status and purge timestamp.
6. Emit metrics for purged record count, errors, and processing duration.

Never load the entire operation table into memory. Index status and expires_at, process in batches, and bound record counts per pass. If multiple cleanup workers run concurrently, use row locking/skip locked, claim tokens, or optimistic versioning to prevent duplicate-delete errors.

Minimal query example:

~~~sql
DELETE FROM broker_operation
WHERE status IN ('SUCCEEDED', 'FAILED', 'CANCELLED')
  AND expires_at <= :now;
~~~

This is only a minimal query example. Real systems need tombstone creation, instance relationship checks, auditing, and concurrency handling before hard deletion. Never run this statement against PENDING or IN_PROGRESS operations.

## 13. Retaining final results while minimizing sensitive data

Terminal results should be sufficient for polling and operations support, without keeping entire requests/responses. A minimal record can include:

- Operation ID, instance ID, and operation type.
- Final state, result code, and normalized description.
- Creation, completion, and expiration timestamps.
- Service/plan IDs needed to validate context.
- Correlation ID or audit reference when investigation is needed.

Do not store in terminal results:

- Passwords, access tokens, private keys, or binding credentials.
- Entire parameter payloads unless required for auditing.
- Raw stack traces or exception text that may leak sensitive data.
- Other tenants' information or backend details unnecessary for the caller.

Read access to operation records must be restricted. The last operation endpoint must authenticate callers and verify instance scope; hard-to-guess operation IDs do not replace authorization. Logs and metrics should use normalized operation/correlation codes rather than printing raw responses containing customer data.

## 14. Testing retention and invalid operations

Tests must verify the state machine, polling, and cleanup:

| Test case | Expected outcome |
|---|---|
| IN_PROGRESS operation exceeds configured retention duration | Not cleaned up merely due to record age |
| Worker completes successfully | Saves terminal result and computes expires_at from completed_at |
| Platform polls after operation succeeds | Still receives succeeded within the retention window |
| Operation fails | Retains failed with safe description within the retention window |
| Unknown operation key | Does not return another operation's result |
| Expired operation key | Returns error per defined contract; never fakes in progress or succeeded |
| Operation key belongs to another instance | Rejects and discloses no data |
| Instance has a newer operation | Polling old key still references old operation if within retention |
| Worker lease expires | Operation is recovered, not marked expired |
| Two cleanup workers run concurrently | Only one worker purges each record; active operations untouched |
| State store temporarily unavailable | Does not guess final outcome |
| Terminal result had secret in exception | Secret never appears in description, logs, or audit summaries |

Use a controllable clock in unit tests to verify completed_at, expires_at, and boundary timestamps. Integration tests should verify transactions between instance state and operation state, batched cleanup jobs, tombstones, and polling requests right before/after retention expires.

## 15. Common mistakes

- Deleting the operation as soon as the worker records success or failure.
- Computing retention from operation creation time, causing long-running operations to be deleted before completion.
- Using one TTL for operation processing, worker leases, and terminal results.
- Returning the latest operation instead of the operation key the platform is polling.
- Treating unknown operations as failed or succeeded.
- Returning in progress forever once a terminal result has been purged.
- Deleting terminal results without a policy or tombstone to handle stale requests.
- Storing raw exceptions, credentials, or full request parameters in result records.
- Cleanup jobs deleting active records or operations under a worker lease.
- Failing to validate caller/tenant when querying last operation.

## Conclusion

The final result of an asynchronous operation must be retained long enough for the platform to poll and receive succeeded or failed after the worker finishes. Retention starts at completed_at and applies only to terminal results; running operations are governed separately by deadlines, leases, and recovery. When an operation key is unknown, expired, stale, or mismatched to an instance, the broker must distinguish the exact cause and map errors per the OSB contract—never returning another operation's outcome. Combining atomic terminal-result persistence, configurable retention policies, minimal tombstones, and idempotent cleanup jobs enables a Spring Cloud service broker to sustain reliable polling while keeping state-store growth and sensitive data under control.
