# Recovering Deprovisioning Capability When Providers Are Temporarily Unresponsive

When the platform requests deprovisioning a service instance, the service broker must delete or release the provisioned resources in the backing system. However, provider APIs may become temporarily unreachable, return overload errors, or time out during processing. If the broker treats the first failed call as terminal, resources may be left behind and the platform cannot tell whether reclamation completed.

With Spring Cloud Service Broker, deprovision must be designed as a recoverable workflow: durably persist deletion intent, classify errors, retry with control, keep instance state accurate, and reconcile with the provider. The Open Service Broker API (OSB API) supports asynchronous processing via `accepts_incomplete` and `last_operation`, enabling the broker to continue reclaiming resources in the background during provider incidents.

## 1. Deprovision and temporary provider unresponsiveness

The OSB API uses the Deprovision Service Instance endpoint with the `DELETE` method:

```http
DELETE /v2/service_instances/db-prod-17?service_id=postgresql-service-v1&plan_id=postgresql-standard-v1&accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
```

The request needs no body. Query parameters `service_id` and `plan_id` identify the service and plan attached to the instance. `accepts_incomplete=true` allows the broker to return an asynchronously running deprovision operation.

Temporary provider unresponsiveness can take several forms:

- Provider API times out or the connection resets.
- DNS, network, proxy, or control plane is temporarily unreachable.
- Provider returns `429 Too Many Requests` due to rate limiting.
- Provider returns `502`, `503`, or `504` when a dependent subsystem has an outage.
- Provider accepts the delete command and returns its own operation ID to track asynchronous deletion.
- Broker sends the command successfully but loses the connection before receiving the response, leaving the actual outcome unknown.

The hardest issue is that a timeout does not prove the delete operation failed. The provider may have received and executed the command while the broker missed the response. Therefore, the broker must check resource state or resend the delete command idempotently before deciding the final outcome.

## 2. Principles of deprovision recovery

A recoverable reclamation workflow should preserve these principles:

1. **Persist intent before responding:** save deprovision state and the operation to a durable data store.
2. **Do not mark deleted prematurely:** transition the instance to deprovisioned only after the provider confirms the resource was deleted or reconciliation confirms it no longer exists.
3. **Classify errors:** transient errors are retried; permanent or configuration errors require separate handling.
4. **Safe retries:** delete commands must be idempotent or protected by idempotency keys and resource state checks.
5. **Never lose track of operations:** persist the operation, retry schedule, provider resource ID, and per-attempt outcomes.
6. **Preserve handling paths for legacy instances:** deprovision must still work even if the plan was retired or no longer appears in the catalog.
7. **Reconcile when outcomes are unclear:** check state at the provider rather than inferring solely from the previous call's HTTP response.

Once the broker accepts responsibility for reclamation, do not immediately delete the service instance record or details needed to call the provider. You can block new bindings and other mutating operations using `DEPROVISIONING` state, while retaining resource references, credential references, and operational data until cleanup finishes.

## 3. Classifying provider errors

Do not retry every error the same way. The broker must classify provider responses and exceptions before scheduling the next attempt.

| Scenario | Suggested classification | Handling approach |
|---|---|---|
| Connect timeout, read timeout, connection reset | Transient or indeterminate outcome | Check resource state; then perform idempotent retry |
| HTTP `429` | Transient, rate limited | Honor `Retry-After`, reduce call rate |
| HTTP `502`, `503`, `504` | Transient | Retry with backoff and jitter; use a circuit breaker during prolonged provider outages |
| HTTP `500` | Usually transient, though provider error code needs inspection | Retry with limits and record response |
| HTTP `401`, `403` | Authentication or permission error | Inspect credentials, permissions, and secret rotation flow; avoid continuous retries with bad credentials |
| HTTP `400`, invalid request | Usually not self-healing via retry | Mark error needing intervention and store sanitized details |
| HTTP `404` for resource | Resource may have already been deleted | Treat as success only after verifying the right account, tenant, and resource identity per provider contract |
| HTTP `409` or provider reports deletion in progress | Another operation may be running | Query operation/resource status then continue polling or retrying |
| Provider returns operation ID | Accepted, deletion not necessarily complete | Persist provider operation ID and poll status until finished |

This classification is an integration policy; each provider defines its own error codes and semantics. For example, a `404` caused by a wrong endpoint or wrong tenant does not prove the resource disappeared. The broker must verify the correct account and resource identifier before treating `not found` as a successful deletion.

### 3.1. Distinguishing `AsyncRequired` from transient provider errors

These two situations are not the same:

- `422 Unprocessable Entity` with error code `AsyncRequired` is the OSB response when the broker requires asynchronous processing yet the platform does not accept incomplete operations.
- `503 Service Unavailable` is an example of a retryable HTTP response when the broker cannot complete the request due to a temporarily unavailable dependency and has not accepted an asynchronous operation.

If the broker determines background processing is required and the platform did not send `accepts_incomplete=true`, the broker can return `422 AsyncRequired` per the OSB API contract. If the broker attempted synchronous processing while the provider suffered a transient failure and no operation was accepted, the broker can return an appropriate 5xx error, such as `503`, so the platform retries later. Never return `202 Accepted` if the broker has not durably persisted the deletion intent and lacks a mechanism guaranteeing work will continue.

## 4. Handling synchronous and asynchronous modes during provider outages

### 4.1. When the platform does not accept async

If the request lacks `accepts_incomplete=true`, the broker must not return `202` for an ongoing deprovision. The broker can make a small, time-bounded number of safe calls to complete synchronously. If the provider remains unresponsive, the broker returns an appropriate transient error so the platform can retry.

Do not hold HTTP requests open for extended periods waiting for a provider to recover. Set an overall request timeout lower than gateway and HTTP client timeouts. When the broker knows an operation can only complete via background processing, return `422 AsyncRequired` so the platform retries with `accepts_incomplete=true`.

### 4.2. When the platform accepts async

If the request includes `accepts_incomplete=true`, the broker can record the operation, mark the instance as deprovisioning, and enqueue the work. The broker returns `202 Accepted` after the transaction persisting the operation and outbox commits.

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Retry-After: 10

{
  "operation": "deprovision-2026-000317"
}
```

The worker continues calling the provider. While the provider has an outage, the operation remains in an internal retry-pending state. Platform polls to `last_operation` receive `in progress` as long as the broker is still automatically recovering.

Overall flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant DB as Operation Store
    participant Q as Queue
    participant W as Worker
    participant V as Provider

    P->>B: DELETE instance + accepts_incomplete=true
    B->>DB: Save deletion intent and operation
    B->>DB: Mark DEPROVISIONING + outbox
    B-->>P: 202 Accepted + operation
    Q->>W: Deliver deprovision job
    W->>V: DELETE resource
    V--xW: 503 / timeout
    W->>DB: Save retry_at and transient error
    P->>B: GET last_operation
    B->>DB: Read operation
    B-->>P: state=in progress
    Note over W,V: Provider recovers later
    W->>V: Retry DELETE same resource
    V-->>W: Deleted / no longer exists
    W->>DB: Record SUCCEEDED and tombstone
    P->>B: GET last_operation
    B-->>P: state=succeeded
```

## 5. Durably persisting deletion intent and operations

Before returning `202`, the broker must persist enough information for a worker to continue even if the application restarts or the queue has transient failures.

A deprovision operation may store these fields:

| Field | Purpose |
|---|---|
| `operation_id` | Operation ID used by the platform when polling |
| `platform_instance_id` | Platform scope owning the instance |
| `service_instance_id` | Service instance ID from the platform |
| `service_id`, `plan_id` | Identifiers of the provisioned service and plan |
| `provider_resource_id` | Resource ID in the provider system |
| `provider_account_ref` | Reference to provider account/tenant |
| `operation_type` | `DEPROVISION` |
| `state` | Internal state of the operation |
| `attempt_count` | Number of provider calls made |
| `next_retry_at` | Timestamp when retry is allowed |
| `provider_operation_id` | Delete operation ID returned by provider, if any |
| `last_error_code` | Normalized error code |
| `last_error_at` | Timestamp of most recent error |
| `created_at`, `updated_at` | Timestamps for auditing and recovery |

Never store plaintext access tokens or secrets inside the operation. Store only references to a secret manager or credential store. Workers retrieve current credentials via the account reference at execution time.

### 5.1. Transactional Outbox

A common mistake is committing the operation in the database and then sending a queue message as a separate step. If the application stops between the two steps, the operation can get stuck with no worker picking it up.

A Transactional Outbox can be used:

1. In the same transaction, write the deletion intent, operation, `DEPROVISIONING` state, and outbox event.
2. Commit the transaction.
3. Publisher reads unpublished outbox entries and sends messages to the queue.
4. Mark the outbox event published after broker queue confirmation.
5. Worker receives the message, claims the operation, and executes deprovisioning.

The publisher may send duplicate messages; the queue may redeliver. Therefore, the worker must be idempotent and check operation state before calling the provider.

### 5.2. Keeping a tombstone after deprovisioning

After the provider confirms the resource was deleted, the broker can mark the instance `DEPROVISIONED` and retain a minimal tombstone for the required period. Tombstones help identify duplicate DELETE requests, cross-check audits, and prevent confusing an old ID with a new resource.

Do not delete all records immediately when the provider returns success. Keep identifiers, completion timestamp, final operation, and reconciliation results per retention policy. Sensitive data must be deleted or destroyed according to the system's secret and data management procedures.

## 6. Controlled retries

Retries help the broker recover from transient failures, yet retrying too aggressively can further overload the provider and prolong incidents. Use exponential backoff with jitter, while honoring `Retry-After` if returned by the provider.

Illustrative retry schedule:

| Attempt | Base delay | Effective delay |
|---:|---:|---|
| 1 | 5 seconds | With jitter |
| 2 | 10 seconds | With jitter |
| 3 | 20 seconds | With jitter |
| 4 | 40 seconds | With jitter |
| 5 | 80 seconds | With jitter, capped at maximum limit |

These numbers are examples only. The broker needs to configure `initial delay`, `multiplier`, `max delay`, `max attempts`, and total operation deadline based on provider SLA, resource criticality, and platform policies.

Retry principles:

- Do not retry validation errors or invalid requests in an infinite loop.
- Honor the provider's `Retry-After`, while still applying a broker-configured maximum cap.
- Use jitter to prevent multiple workers from hitting the provider simultaneously.
- Use a circuit breaker during widespread provider outages; when open, schedule later retries instead of hammering the API.
- Use a rate limiter to cap total request throughput to the provider.
- Enforce a deadline or retry budget per operation.
- Do not delete an operation when retries are exhausted; move it to an intervention-needed or manual reconciliation state.
- Record each attempt so you know whether the provider received the request and at which step errors occurred.

When the provider recovers, workers can drain the backlog under concurrency limits. Avoid releasing all queued jobs simultaneously, which can trigger a new traffic spike.

## 7. Idempotency and indeterminate outcomes

DELETE can generally be designed with idempotent semantics: resending the same delete command causes no additional side effects beyond ensuring the resource no longer exists. However, not every provider implements this identically. The broker must inspect API contracts and add reconciliation logic.

An internal idempotency key can be derived from platform scope, service instance, and operation type, or use a stable operation ID across all retries of the same deletion intent. If the provider supports idempotency keys, send the same key on every attempt of that operation. Never generate a new idempotency key on each retry.

### 7.1. Timeout after the provider received the command

Suppose the broker sends `DELETE` to the provider. The provider deletes the resource, but the response is lost in transit. The broker hits a timeout and does not know the outcome. If the delete command can be safely resent, the provider might return success or not found. If the provider API does not guarantee idempotency, the broker should query the resource by external ID before resending.

Handling workflow:

1. Record timeout errors as `OUTCOME_UNKNOWN`; do not mark the resource present or deleted.
2. Query resource status using the stored account and external resource ID.
3. If the resource no longer exists and the provider confirms the right scope, complete the operation.
4. If the resource still exists, resend DELETE using the original idempotency key if supported.
5. If status remains indeterminate, keep the operation waiting for retry or reconciliation.

### 7.2. Provider returns resource not found

If the provider returns `404 Not Found`, the broker may treat deprovision as succeeded only when certain the resource vanished in the exact provider account, region, and tenant. A wrong account or wrong endpoint error can also return `404`. Once non-existence is verified, marking the operation `SUCCEEDED` aligns with the reclamation goal.

Similarly, if the provider returns `409 Conflict` because another deletion operation is already underway, the broker should inspect the provider operation/status rather than immediately failing. If the provider returns an operation ID, store that ID and continue polling the provider until completion is confirmed.

## 8. Deprovision states and recovery after retries

The broker should have explicit internal states representing the reclamation lifecycle. Example:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> DEPROVISIONING: valid DELETE received
    DEPROVISIONING --> WAITING_PROVIDER: provider timeout / 5xx / 429
    WAITING_PROVIDER --> DEPROVISIONING: retry time reached
    DEPROVISIONING --> PROVIDER_PENDING: provider returns operation ID
    PROVIDER_PENDING --> DEPROVISIONING: provider operation still running
    DEPROVISIONING --> DEPROVISIONED: resource is gone
    DEPROVISIONING --> NEEDS_ATTENTION: permanent error / retry budget exhausted
    NEEDS_ATTENTION --> DEPROVISIONING: config fixed or manual intervention
    DEPROVISIONED --> [*]
```

These are internal broker states. OSB `last_operation` only returns `in progress`, `succeeded`, or `failed`:

| Internal state | OSB `last_operation` | Meaning |
|---|---|---|
| `DEPROVISIONING` | `in progress` | Worker is calling the provider |
| `WAITING_PROVIDER` | `in progress` | Waiting for retry schedule |
| `PROVIDER_PENDING` | `in progress` | Provider is processing its own delete command |
| `DEPROVISIONED` | `succeeded` | Resource confirmed no longer present |
| `NEEDS_ATTENTION` | `failed` | Cannot self-recover; requires intervention or reconciliation |

If an operation transitions to `failed`, the broker must still retain the deletion intent and necessary data so operators can continue processing. A new DELETE request may be accepted per the broker's retry policy, resuming the unfinished operation or creating a new operation linked to prior history. Never return success merely because the service instance record was hidden from the catalog.

## 9. Reconciliation and manual intervention

Automated retries cannot resolve every incident. Providers may rotate credentials, accidentally delete an account, lose resource mappings, or leave a resource stuck in an unclear state. The broker needs a reconciliation process to detect and resolve stuck operations.

A reconciliation workflow can:

1. Find operations in `WAITING_PROVIDER`, `NEEDS_ATTENTION`, or `PROVIDER_PENDING` that have exceeded time thresholds.
2. Check provider health, credentials, account, region, and delete permissions.
3. Look up the resource by external resource ID and verify the exact tenant.
4. If the resource was already deleted, complete the operation and record reconciliation evidence.
5. If the resource still exists, retry DELETE or ask an operator to fix the configuration/permission cause.
6. If the provider cannot determine resource state, keep the tombstone and intervention-needed state; do not assume the resource disappeared.
7. Audit the actor, timestamp, action, and outcome.

Operational dashboards should support filtering by provider, platform instance, service instance, operation ID, operation age, retry count, and latest error code. Manual actions must be access-restricted and audited. Never expose secrets on screens or in logs; display only credential references and status.

## 10. Implementing in Spring Cloud Service Broker

In a Spring application, separate OSB controllers from provider invocation and retry mechanics. The adapter receives the deprovision request, checks `accepts_incomplete`, and invokes the coordinator. The coordinator creates the deletion intent and operation. Workers handle provider APIs; `OperationService` persists state and supplies data to `last_operation`.

An abstraction for provider results can be modeled as:

```java
public sealed interface ProviderDeleteResult {
    record Deleted() implements ProviderDeleteResult {}
    record Accepted(String providerOperationId) implements ProviderDeleteResult {}
    record RetryableFailure(String code, Duration retryAfter)
            implements ProviderDeleteResult {}
    record PermanentFailure(String code, String safeDescription)
            implements ProviderDeleteResult {}
}
```

The coordinator accepts the operation only when the platform permits async:

```java
@Service
public class DeprovisionCoordinator {

    private final DeletionIntentRepository intents;
    private final OperationRepository operations;
    private final OutboxRepository outbox;

    public DeprovisionCoordinator(
            DeletionIntentRepository intents,
            OperationRepository operations,
            OutboxRepository outbox) {
        this.intents = intents;
        this.operations = operations;
        this.outbox = outbox;
    }

    @Transactional
    public String acceptAsync(DeprovisionCommand command) {
        DeletionIntent intent = intents.findOrCreate(command);
        Operation operation = operations.findActiveOrCreate(intent);
        intents.markDeprovisioning(intent.getId());
        outbox.addDeprovisionRequested(operation.getId());
        return operation.getId();
    }
}
```

This is a domain code example, not a mandatory Spring Cloud Open Service Broker controller signature. The adapter must map the operation ID into a `202` response using the model of the active framework version. The transaction must commit the deletion intent, operation, instance state, and outbox before sending the response.

### 10.1. Provider retry worker

Workers should not hold database transactions open during network calls. The worker claims the operation in a short transaction, calls the provider outside any transaction, and persists the result in another transaction.

```java
@Component
public class DeprovisionWorker {

    private final OperationService operations;
    private final ProviderClient providerClient;

    public DeprovisionWorker(
            OperationService operations,
            ProviderClient providerClient) {
        this.operations = operations;
        this.providerClient = providerClient;
    }

    public void handle(String operationId) {
        DeprovisionOperation operation = operations.claim(operationId);
        if (operation == null) {
            return; // already completed or another worker holds the lease
        }

        try {
            ProviderDeleteResult result = providerClient.delete(
                    operation.providerResourceId(),
                    operation.idempotencyKey());

            switch (result) {
                case ProviderDeleteResult.Deleted ignored ->
                        operations.markSucceeded(operationId);
                case ProviderDeleteResult.Accepted accepted ->
                        operations.trackProviderOperation(
                                operationId, accepted.providerOperationId());
                case ProviderDeleteResult.RetryableFailure failure ->
                        operations.scheduleRetry(
                                operationId, failure.code(), failure.retryAfter());
                case ProviderDeleteResult.PermanentFailure failure ->
                        operations.markNeedsAttention(
                                operationId, failure.code(), failure.safeDescription());
            }
        } catch (ProviderOutcomeUnknownException ex) {
            operations.scheduleReconciliation(operationId, ex.getCode());
        }
    }
}
```

This snippet illustrates the handling branches; adapt pattern-matching syntax to the Java version used by your project. `operations.markSucceeded` must be called only after the provider confirms deletion or reliable reconciliation verifies the resource no longer exists. Workers must handle lease expiration, duplicate messages, and crashes between provider calls and database writes.

### 10.2. Mapping `last_operation`

The service handling `last_operation` maps internal state to OSB:

```java
LastOperationResponse toOsbResponse(DeprovisionOperation operation) {
    return switch (operation.state()) {
        case DEPROVISIONING, WAITING_PROVIDER, PROVIDER_PENDING ->
                new LastOperationResponse("in progress", operation.safeMessage());
        case DEPROVISIONED ->
                new LastOperationResponse("succeeded", "Resources have been reclaimed");
        case NEEDS_ATTENTION ->
                new LastOperationResponse("failed", operation.safeMessage());
    };
}
```

This is an illustrative mapping. Responses must never contain stack traces, tokens, internal addresses, or credentials. The broker must verify the operation belongs to the exact platform and service instance being queried.

## 11. Security and cleanup ordering

Deprovision is usually a destructive resource operation. When a provider is temporarily unresponsive, the broker needs to retain enough permissions and details to complete reclamation later. Do not delete provider-controlling credentials before deletion completes, unless the provider has a separate revocation mechanism independent of those credentials.

A reference cleanup order:

1. Mark the instance `DEPROVISIONING` and block new bindings or updates.
2. Revoke application access permissions per security policy, if independent of the resource delete API.
3. Call the provider to delete the database, volume, workload, or primary resource.
4. Confirm the resource no longer exists and clean up dependent resources such as DNS, IPs, firewall rules, or snapshots per service contract.
5. Revoke instance credentials, update the tombstone, and complete the operation.

Exact ordering depends on the provider. If the delete API requires the instance or primary resource credentials, do not revoke that information too early. Backups and snapshots may carry separate retention policies; deprovision does not implicitly mean deleting every backup when the service contract specifies a retention period.

Information to protect:

- Provider credentials and secret manager references.
- External resource IDs if they can reveal topology or tenant details.
- Instance parameters and connection details.
- Provider error responses that may contain endpoints, accounts, or internal details.

Logs should include operation ID, provider name, masked resource reference, attempt count, error category, and timestamp. Never log Authorization headers or secrets. Only authorized operators may run manual retries or force reconciliation.

## 12. Testing deprovision recovery

Integration tests should simulate both outages and indeterminate outcomes:

1. Provider returns `503`; operation stays in retry-pending state and `last_operation` returns `in progress`.
2. Provider returns `429` with `Retry-After`; worker does not retry earlier than policy allows.
3. Provider times out after deleting resource; subsequent reconciliation confirms resource absence and completes the operation.
4. Provider returns `404` for the exact deleted resource; broker verifies account/tenant and treats reclamation as achieved.
5. Provider returns `404` due to wrong tenant or endpoint; broker does not mark success without verifying the resource.
6. Provider returns an operation ID; broker persists ID and polls provider until deletion completes.
7. Broker restarts after committing deletion intent but before publishing to queue; outbox publisher still dispatches the job.
8. Queue delivers the same message multiple times; worker avoids duplicate side effects and does not issue deletes causing state errors.
9. Worker stops after provider deletes resource but before writing `SUCCEEDED`; new worker reconciles and completes safely.
10. Retry budget exhausted; operation transitions to `NEEDS_ATTENTION`/`failed`, while tombstone and deletion intent remain preserved.
11. Provider recovers; worker drains backlog under rate limits and finishes pending operations.
12. Platform does not send `accepts_incomplete=true`; broker does not return `202` for incomplete work.
13. Duplicate DELETE requests do not create conflicting operations or erase reclamation history.
14. Unauthorized callers cannot query or trigger deprovisioning for another platform instance.
15. Secrets never appear in logs, message queues, `last_operation`, or error responses.

## 13. Common mistakes and remedies

| Mistake | Consequence | Remedy |
|---|---|---|
| Assuming timeout means provider definitely did not delete | Uncontrolled retries or incorrect state marking | Use `OUTCOME_UNKNOWN`, reconcile resource, and retry idempotently |
| Returning `202` before saving operation | Platform polls while broker has no job | Commit deletion intent, operation, and outbox before responding |
| Deleting instance record immediately on DELETE | Loss of provider resource ID and retry details | Keep `DEPROVISIONING` state and tombstone until complete |
| Retrying every error continuously | Further overloads provider, loops bad credentials | Classify errors, apply backoff, jitter, circuit breaker, and retry budget |
| Treating every `404` as already deleted | May leave resources behind in wrong tenant/account | Verify provider account, region, and external ID |
| Generating a new operation ID per retry | Hard to correlate the same deletion intent | Keep operation/idempotency key stable across retries |
| Marking `succeeded` when provider merely accepted command | Platform assumes resource is already gone | Track provider operation until completion |
| Deleting provider control credentials too early | Cannot continue cleanup | Retain credential reference until reclamation completes |
| Dropping job when retries exhaust | Resources may be abandoned permanently | Transition to `NEEDS_ATTENTION`, keep record and reconcile |

## 14. Conclusion

When a provider is temporarily unresponsive, the broker must maintain deprovision as a durable intent until resources are genuinely reclaimed. If the platform accepts async, persist the operation and outbox before returning `202`, retry transient errors with backoff/jitter, track provider operations, and report `in progress` via `last_operation`. If async cannot be accepted, process synchronously within strict bounds and return a retryable error or `422 AsyncRequired` as appropriate. Use idempotency, tombstones, reconciliation, and credential controls so workers can safely resume after timeouts, restarts, or provider outages. With Spring Cloud Service Broker, this organization keeps DELETE operations recoverable and prevents abandoned resources during provider incidents.
