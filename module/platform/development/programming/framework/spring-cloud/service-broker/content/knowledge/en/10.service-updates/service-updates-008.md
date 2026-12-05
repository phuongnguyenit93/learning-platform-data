# Update Failures: Continued Usability and Retries

Updates allow a platform to ask a service broker to change the configuration or plan of an existing service instance. For instance, an application needs more PostgreSQL storage, a plan upgrade for additional connections, or a backup policy change. However, an update operation can fail midway due to a provider timeout, exhausted capacity, authentication errors, version conflicts, or an incomplete transition step.

When an update fails, the broker must answer two critical questions: **is the current instance still usable, and can the request be retried safely?** You cannot assume an error response means the resource automatically reverted to its original state. An operation might have altered part of the configuration at the provider before failing. Therefore, the broker must track instance state separately from operation state, evaluate impact on the service, persist desired state, and choose appropriate retries, rollbacks, compensation, or reconciliation.

In the `SPRING_CLOUD_SERVICE_BROKER` module, these principles apply to the update handler under the Open Service Broker API (OSB API) implemented with Spring Cloud Open Service Broker. The goal is keeping broker behavior consistent when platforms retry, when operations run asynchronously, and when backing services complete only part of the work.

## Learning Objectives

After this lesson, you will be able to:

- Explain the instance update flow and the data the broker must check before modifying resources.
- Distinguish service instance state from update operation state.
- Evaluate whether an instance can keep serving after a failed update or must transition to a degraded state.
- Design updates capable of rollback or compensation when the provider applies partial changes.
- Classify retryable errors, errors requiring operator intervention, and indeterminate outcomes caused by timeouts.
- Implement bounded retries with backoff and idempotency.
- Use operation tracking and reconciliation to recover actual state.

## 1. Instance Updates and Where Failures Can Occur

Per the OSB API, the platform requests an instance update with `PATCH /v2/service_instances/{instance_id}`. The request body may include `service_id`, `plan_id`, `parameters`, `context`, and `previous_values` per the API contract. `previous_values` tells the broker certain pre-change values; the broker still needs to cross-check against its own stored state.

For example, an application is running on the `small` plan and wants to move to `standard`:

```http
PATCH /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
Content-Type: application/json
Authorization: Basic <credentials>

{
  "service_id": "postgres-service",
  "plan_id": "standard-plan",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-42",
    "space_guid": "space-prod"
  },
  "parameters": {
    "storage_gb": 200,
    "backup_enabled": true
  },
  "previous_values": {
    "service_id": "postgres-service",
    "plan_id": "small-plan"
  }
}
```

This is an illustrative request; exact fields must match the OSB API and platform versions supported by the broker. The broker must verify that the instance exists, the new plan belongs to the service, updates are supported, the caller is authorized, and parameters are valid before altering resources.

### 1.1. Failure Stages

| Stage | Example failure | Risk |
|---|---|---|
| Receiving and validating request | Plan does not exist, wrong parameter type, caller unauthorized | No side effects yet; current instance is usually unaffected. |
| Checking update preconditions | Provider does not support direct upgrade, insufficient capacity | Can reject before modifying resources. |
| Preparing the change | Failed to create snapshot, failed to allocate extra quota | Must release reservation if capacity was held. |
| Calling the provider | Timeout, lost connection, or provider returns error | Outcome may be indeterminate; provider may have partially applied changes. |
| Data/configuration transition | Migration error, incomplete schema change | Application may be impacted even though the instance is still running. |
| Committing broker state | Provider succeeded but broker database fails to persist result | Broker and provider states become inconsistent. |
| Completing operation | Worker stops or loses lease | Operation may get stuck or re-execute. |

The key distinction is whether the failure happened before or after side effects. If validation fails before calling the provider, the broker can keep the instance unchanged straightforwardly. If the provider already received the command, the broker must verify actual state before deciding to retry or reporting that the instance remains safe to use.

## 2. Distinguishing Instance State from Operation State

An instance may still serve applications even when the latest update operation failed. Conversely, an operation may have ended with `failed` while the instance was partially altered and is no longer safe to keep using. Therefore, never use a single status field to represent both concepts.

### 2.1. Operation State per OSB API

For asynchronous operations, the broker returns `202 Accepted` and may include `operation`. The platform polls `last_operation` to read status. Standard protocol states are:

| State | Meaning |
|---|---|
| `in progress` | Broker is still processing the update or verifying the outcome. |
| `succeeded` | Update completed per broker guarantees. |
| `failed` | Operation ended without completing successfully. |

`failed` describes the operation outcome. It does not assert that the instance stopped, rolled back, or became unusable. The platform may surface the update error, while the broker needs its own internal state to know whether the resource is safe.

### 2.2. Internal Instance State

An internal model may include:

| State | Operational meaning |
|---|---|
| `ACTIVE` | Instance is at a confirmed configuration and can serve traffic. |
| `UPDATING` | An operation is modifying the instance; usability depends on update strategy. |
| `ACTIVE_WITH_UPDATE_FAILED` | Update failed, but the old configuration has been verified still working. |
| `DEGRADED` | Part of the resource or configuration changed; service may run without full guarantees. |
| `RECONCILIATION_REQUIRED` | Broker has not confirmed provider state or needs reconciliation before further operations. |
| `UNAVAILABLE` | Instance cannot safely serve or has lost reachability. |

These are illustrative internal states, not `state` values returned directly in `last_operation`. The broker maps operation states to the OSB API while maintaining instance state in its datastore to decide whether to allow binds, subsequent updates, deprovisioning, or recovery actions.

### 2.3. Reference State Flow

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> UPDATING: Receive update request
    UPDATING --> ACTIVE: Update succeeded
    UPDATING --> ACTIVE_WITH_UPDATE_FAILED: Rollback succeeded
    UPDATING --> DEGRADED: Only partially changed
    UPDATING --> RECONCILIATION_REQUIRED: Provider outcome unclear
    ACTIVE_WITH_UPDATE_FAILED --> UPDATING: Retry after verification
    DEGRADED --> ACTIVE: Compensation/recovery succeeded
    DEGRADED --> UNAVAILABLE: Cannot recover safely
    RECONCILIATION_REQUIRED --> ACTIVE: Reconciliation confirms old configuration
    RECONCILIATION_REQUIRED --> DEGRADED: Partial change detected
    RECONCILIATION_REQUIRED --> ACTIVE_WITH_UPDATE_FAILED: Restored and verified old configuration
```

You do not have to use these exact state names. What must be preserved is that the broker never marks an instance `ACTIVE` simply because an operation ended; there must be evidence that the actual configuration satisfies usability criteria.

## 3. Can the Instance Keep Serving After a Failed Update?

Continued usability depends on the change type, how the provider executes it, and how far the operation progressed. The broker must evaluate based on actual state, not solely on exceptions or HTTP status codes.

### 3.1. Failure Before Any Side Effect

For example, the new plan does not exist, parameters exceed limits, or the caller lacks authorization. The provider was never called, so current configuration is untouched. The broker can keep the instance `ACTIVE`, return a synchronous error, and let the user fix and resubmit the request.

### 3.2. Failure While Preparing Changes

For example, the broker reserved new quota but failed to take a snapshot. If the resource was not altered, the broker must release the reservation and confirm the instance remains on its old configuration. Once checks finish, the instance can stay in `ACTIVE`.

### 3.3. Failure Midway Through Provider Update

For example, the provider expanded volume storage, but changing the database configuration failed. The instance might still be reachable, yet the actual resource diverges from what the broker stored. The broker must query the provider and identify completed steps. If safe compensation is possible, the broker compensates and verifies the old configuration. If recovery is impossible, the instance must be marked `DEGRADED` or `RECONCILIATION_REQUIRED`.

### 3.4. Failure After Provider Success

For example, the provider switched plans, but the broker crashed before writing the new `plan_id` to its database. If the platform retries and the broker relies on the old record, it could attempt the transition again. The broker must query the provider or operation ledger to confirm the actual plan, then synchronize its internal record. Never resend a mutation command simply because the broker's state-persistence transaction failed.

### 3.5. When Must Usage Be Suspended?

The broker should restrict further actions if resource state is indeterminate, if a schema/data migration sits in an incompatible state, if credentials or endpoints changed out of sync, or if the provider reports the instance is no longer ready. Read/status queries can still be allowed for diagnostics, while further updates or complicating operations should be blocked until reconciliation finishes.

## 4. Designing Updates to Minimize Downtime and Preserve Old Configuration

Continued usability should be engineered into the update workflow rather than handled only after failures occur.

### 4.1. Validate First, Mutate Later

Before calling the provider, the broker must check service/plan, update capability, parameters, extra quota, tenant permissions, maintenance windows, and instance state. Detectable early errors should be returned before side effects.

The broker must also persist a snapshot of the current configuration, or at least enough information to determine pre-update state: plan, normalized parameters, provider resource ID, configuration version, and latest operation. `previous_values` in the request helps clarify transition intent, but never replaces the broker's trusted state record.

### 4.2. Prefer Backward-Compatible Changes

When changing configuration, prefer an expand-and-contract sequence:

1. Add the new structure or capacity while the current application version remains compatible.
2. Switch applications or workloads to use the new parts.
3. Verify stable operation.
4. Only then remove old structures once no consumers depend on them.

For example, a database migration can add a new column, dual-write to both old and new structures during transition, and drop the old column in a separate update. This reduces the risk of a failed migration leaving older applications unable to read data.

### 4.3. Blue-Green or Parallel Replacement

For major changes, the broker can provision a new resource alongside the old one, synchronize data, run health checks, and switch endpoints or routes. If checks fail before traffic cutover, applications keep using the old resource. If traffic switching fails, the broker can revert routes to the old endpoint if safe.

This strategy raises temporary costs and does not fit all backing services. Evaluate replication feasibility, consistency, sync duration, and concurrent writes. Never claim zero-downtime updates when the provider or data model does not support them.

### 4.4. Maintenance Windows and Downtime Notices

Some updates require restarts, failovers, or resource locks. Catalog/plan metadata and broker docs should state these constraints. The broker must coordinate maintenance windows if supported by platform and API, provide clear operation status, and report `succeeded` only after health checks confirm the instance is back up.

## 5. Rollback and Compensation on Partially Successful Updates

Rollback usually means returning the system to its prior state. For external resources, not every action is reversible. Compensation is a new action aimed at reducing or offsetting the effect of a completed step—such as deleting a new resource, shifting traffic back to the old resource, or restoring saved configuration.

### 5.1. Planning Update Steps

Suppose upgrading a service involves these steps:

| Step | Action | Possible compensation |
|---|---|---|
| 1 | Reserve new quota | Release reservation. |
| 2 | Expand storage volume | Keep added capacity if shrinking is unsafe; record actual configuration. |
| 3 | Update database settings | Restore prior settings if supported by provider. |
| 4 | Update endpoints/credentials | Revert to old endpoint or keep both during transition. |
| 5 | Persist new plan in broker | Commit only after provider and health checks pass. |

Not every compensation is an exact inverse operation. Shrinking storage after data has been written may be impossible. In such cases, the broker can retain the extra capacity, mark the instance degraded, and require a dedicated remediation process.

### 5.2. Persisting Every Step Durably

Each update step should have a durably persisted state, such as `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, or `COMPENSATED`. Record timestamps, provider request IDs, relevant results, and sanitized errors. If a worker restarts, it can determine which steps finished and which need resumption.

Do not store secrets or raw sensitive provider responses in the operation ledger. Store resource IDs and the minimal metadata needed to re-query status.

### 5.3. Never Roll Back Blindly

If a timeout leaves the broker unsure which step the provider executed, sending a rollback command immediately can corrupt an operation still in progress. First query the operation or resource at the provider using stable request IDs/resource IDs. Compensate only after state is confirmed with sufficient certainty.

## 6. Classifying Errors and Deciding Retries

Not all errors should be retried. A proper retry decision must consider root cause, timing, whether side effects occurred, and provider idempotency capabilities.

| Error category | Examples | Appropriate action |
|---|---|---|
| Request or policy error | Invalid parameters, plan does not support update, insufficient quota | Do not auto-retry; require fixing request or policy. |
| Authentication/authorization error | Expired provider credentials, caller unauthorized | Stop continuous retries; fix credentials or permissions before rerunning. |
| Deterministically transient error | HTTP 429, temporary provider overload, recoverable network error | Retry with backoff, jitter, and caps; honor `Retry-After` if present. |
| Timeout / indeterminate outcome | Provider request timed out after sending | Query status first; never blindly resend non-idempotent commands. |
| Concurrency conflict | Another update is running on the same instance | Serialize or reject so client retries after the active operation ends. |
| Irreversible failure | Data migration partially applied | Stop auto-retry, evaluate compensation, and escalate for operator intervention if needed. |
| Programming or configuration bug | Bad mapping, missing configured credentials | Log, alert, and fix root cause; automatic retries cannot solve it. |

### 6.1. Retries with Backoff and Jitter

When an error is confirmed transient and the operation is safely retryable, use exponential backoff with jitter. For example, wait intervals increasing 1 second, 2 seconds, 4 seconds, 8 seconds, with random jitter and an attempt limit. Exact figures must align with timeouts, SLAs, and provider rate limits.

Jitter prevents multiple workers from retrying simultaneously once the provider recovers. Set a maximum total retry window, attempt limit, and a dead-letter or manual-intervention state once the retry budget is exhausted.

### 6.2. Honoring Retry-After and Rate Limits

If the provider returns `429 Too Many Requests` or `503 Service Unavailable` with `Retry-After`, the client should respect that interval. The broker can also return `Retry-After` in OSB polling responses so the platform does not poll too aggressively. These are two separate communication directions: one from provider to broker, the other from broker to platform.

### 6.3. Retry the Same Operation or Create a New One?

An update request resent by the platform could be a retry of the same intent or a new request. The broker must distinguish them using `instance_id`, active operations, normalized plan/parameters, and current state. If the identical request is already being processed, return a response consistent with the existing operation. If the old operation failed and provider state has not yet been reconciled, do not start a new operation until state is clear.

When a user changes parameters after a failure, that is a new update intent. The broker should create a new operation after re-verifying actual configuration and ensuring no prior operation is still running.

## 7. Idempotency and Preventing Duplicate Updates

Updates often carry hard-to-reverse side effects. Retries must therefore recognize identical intent and avoid applying changes multiple times unexpectedly.

### 7.1. Locking by Instance and Configuration Version

The broker should store the instance's configuration version or revision. When starting an update, validate the request against the current revision. If another update already bumped the revision, an older request must not silently overwrite newer data.

You can use optimistic locking (`version`), transactions, and unique constraints on active per-instance operations. Each instance should have only one conflicting update operation running at a time unless the system is explicitly designed for independent changes.

### 7.2. Request Fingerprinting

The broker can compute a fingerprint from instance ID, service ID, plan ID, normalized parameters, and pre-update revision. Fingerprints detect equivalent duplicate requests. Never put raw secrets into logged fingerprints; for sensitive data, use proper hashing/HMAC mechanisms and control storage locations.

### 7.3. Idempotency in the Provider Adapter

If the provider supports idempotency keys or operation IDs, the broker should pass a stable key tied to the operation. If the provider lacks support, the adapter must query the resource before repeating commands and design steps whose outcomes can be checked after timeouts.

For example, "set storage to 200 GB" is usually much easier to make idempotent than "add 20 GB of storage." Declarative target-value commands keep retries from compounding repeatedly. When a provider only supports relative increments, the broker must persist each step's result and verify actual values before calling again.

## 8. Reconciliation: Reconciling State After Errors

Reconciliation is the process of comparing the broker's desired state against the provider's actual state and bringing them into consistency. This step is critical after timeouts, worker crashes, or partial provider updates.

### 8.1. What to Reconcile

- Provider resource ID and operational status.
- Actual plan/configuration, storage size, endpoints, and related capabilities.
- Provider-side operation ID or request ID.
- Pre-update revision/configuration and desired configuration.
- Binding/credential state if the update affects access privileges.
- Quota reservations and auxiliary created resources.

### 8.2. Reconciliation Outcomes

| Reconciliation finding | Action |
|---|---|
| Provider is still on old configuration | Keep instance usable; mark update failed and allow retry after checking conditions. |
| Provider reached new configuration and health checks pass | Sync broker database, mark instance active and operation succeeded if matching original intent. |
| Provider is in a resumable intermediate state | Resume missing steps with an idempotent operation. |
| Provider is in a compensatable intermediate state | Run compensation and re-verify. |
| Indeterminate or resource unsafe | Mark reconciliation required/degraded, alert operations, and restrict conflicting actions. |

Reconciliation can run immediately after an error or via periodic workers. Do not rely on a single check because provider state may still be changing while an operation is active. Require timeouts, leases, or mechanisms confirming an operation stopped before deciding on recovery.

## 9. Integrating the Update Flow in Spring Cloud

Spring Cloud Open Service Broker supplies models and extension points for update requests, typically tied to `UpdateServiceInstanceRequest` and its corresponding response. Accessor names and response construction depend on the library version. Business logic should be structured into observable and testable steps.

An illustrative structure:

```java
public Mono<UpdateResult> update(UpdateCommand command) {
    return repository.load(command.instanceId())
            .switchIfEmpty(Mono.error(new InstanceNotFoundException()))
            .flatMap(current -> validator.validate(command, current)
                    .then(operationService.startOrFind(command, current)))
            .flatMap(operation -> updateCoordinator.execute(operation));
}
```

This is an illustrative skeleton, not a mandatory API signature. Component responsibilities:

- `repository`: reads stored instance, revision, and configuration.
- `validator`: verifies service/plan, parameters, authorization, and update conditions.
- `operationService`: creates durable operations or finds equivalent active ones.
- `updateCoordinator`: invokes the provider, manages steps, compensation, and updates results.
- `providerAdapter`: maps business commands to specific provider APIs.

### 9.1. Persist State Before Returning 202

If an update must run in the background and the request permits async, the broker must persist the operation and initial state before returning `202 Accepted`. Only then does the worker execute update steps. The `last_operation` endpoint reads durable storage and returns `in progress` until finished.

If the worker encounters an error, it persists the `failed` operation status along with reconciliation results. Instance state can return to `ACTIVE` if the old configuration is verified, or move to `DEGRADED`/`RECONCILIATION_REQUIRED` if usability cannot be guaranteed.

### 9.2. Do Not Use `block()` to Wait on Providers

In reactive handlers, avoid calling `block()` on the request path. Use `Mono`/`Flux` to compose I/O steps with proper timeouts. If integrating a blocking provider library, isolate it on a dedicated scheduler with bounded concurrency. Reactive programming coordinates I/O; it does not automatically provide distributed transactions, rollbacks, or idempotency.

### 9.3. Never Lose Operations Across Broker Restarts

Never store operations solely in JVM memory. Use a database or durable store; workers need leases/claims so multiple replicas do not execute the same operation simultaneously. When a process restarts, workers can resume valid operations or mark them for reconciliation if provider outcomes remain unclear.

## 10. Example: Upgrading a PostgreSQL Plan When the Provider Times Out

An instance runs on the `small` plan with 100 GB of storage. The user requests the `standard` plan and 200 GB. The broker validates the request, reserves quota, and creates operation `update-901`. The provider receives the storage expansion command, but the response times out.

The broker does not immediately resend a command to add another 100 GB. Instead, it:

1. Keeps the operation in `in progress` during verification.
2. Uses the provider operation ID or resource ID to query actual state.
3. If the provider already expanded to 200 GB and health checks pass, updates plan/configuration in the broker and finishes the operation as `succeeded`.
4. If the provider is still at 100 GB and confirms the previous operation ended, retries the declarative command setting target storage to 200 GB per policy.
5. If the provider is in an intermediate state, marks `RECONCILIATION_REQUIRED`, continues monitoring, or applies appropriate compensation.
6. If it cannot verify whether the instance is still serving, does not claim the instance remains `ACTIVE`; triggers alerts and restricts new updates until resolved.

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant Broker
    participant Store as Operation store
    participant Provider

    Platform->>Broker: PATCH instance (accepts_incomplete=true)
    Broker->>Store: Save snapshot, revision, and operation
    Store-->>Broker: Saved
    Broker-->>Platform: 202 Accepted + operation ID
    Broker->>Provider: Set target storage = 200 GB
    Provider--xBroker: Timeout / unclear response
    Broker->>Store: Mark verification needed
    Broker->>Provider: Query resource/operation
    Provider-->>Broker: Actual state
    alt Provider reached new configuration
        Broker->>Store: Commit new revision
        Broker-->>Platform: last_operation = succeeded
    else Provider still on old configuration
        Broker->>Provider: Safe retry if previous operation stopped
        Broker->>Store: Update result
        Broker-->>Platform: last_operation = succeeded or failed
    else Unknown or partially modified
        Broker->>Store: Record degraded/reconciliation_required
        Broker-->>Platform: last_operation = failed once finished
    end
```

The diagram shows that an operation may finish as `failed` while the instance continues serving on its old configuration, provided the broker verified it. If the outcome is unclear, the broker must continue reconciliation before asserting usability.

## 11. Observability, Alerting, and Returned Messages

When updates fail, logs and metrics should help operators identify root causes without exposing secrets.

Record:

- Instance ID, operation ID, service ID, and plan ID.
- Pre-update revision and desired revision.
- Current step, retry count, and provider wait duration.
- Normalized error code, provider status, and reconciliation outcome.
- Duration the instance spent in `UPDATING`, `DEGRADED`, or `RECONCILIATION_REQUIRED`.

Never log passwords, tokens, private keys, full parameters if they could contain secrets, or raw provider responses. Use correlation IDs to link logs across broker, worker, and provider adapter.

Useful metrics include update success/failure rates, active operation count, p50/p95 update duration, retry count, degraded instance count, and age of operations needing reconciliation. Alerts should fire when operations exceed timeouts, retries exhaust their budget, or instances stay degraded too long.

Messages returned via `last_operation.description` should be concise and safe, such as "Unable to complete upgrade; existing instance verified operational" or "Update failed; provider state verification required before proceeding." Use the first message only when the broker has evidence the old configuration truly works.

## 12. Testing Update Failure Scenarios

Do not test only the happy path. Simulate failures at every boundary to verify that instances and operations always remain in explainable states.

| Test scenario | Expected outcome |
|---|---|
| Invalid parameters | Rejected before provider call; instance retains old configuration. |
| Insufficient quota | No permanent reservation held; provider untouched. |
| Provider returns 429/503 | Retried with backoff and limits; no concurrent updates spawned. |
| Provider times out after receiving command | Query status before resending. |
| Provider applies partial changes then fails | Compensate or mark degraded/reconciliation required. |
| Broker restarts after provider succeeds but before commit | Recover operation, query provider, and sync state; do not blindly reapply. |
| Two concurrent update requests arrive for same instance | One operation orchestrated; the other serialized or rejected with conflict. |
| Platform retries identical request | Return equivalent result/operation; do not double side effects. |
| Rollback succeeds | Verify old configuration and health before marking instance usable. |
| Rollback fails | Instance is not marked active; alerts and reconciliation triggered. |

Test both OSB API status codes/responses and actual instance state in the datastore and mock provider. For asynchronous handling, verify `last_operation` returns accurate terminal states and stops changing once the operation concludes.

## 13. Checklist for Deciding Continued Usability and Retries

Before permitting a new update or retry, the broker must answer:

- [ ] Has the old operation terminated, or could it still be running at the provider?
- [ ] Is the provider on the old configuration, new configuration, or an intermediate state?
- [ ] Does the instance pass health checks and still meet serving requirements?
- [ ] Are credentials, endpoints, bindings, and quotas still consistent?
- [ ] Can rollback or compensation be performed safely?
- [ ] Does the retry request share the same intent, revision, and idempotency?
- [ ] Is the retry within budget, backoff, and rate limits?
- [ ] Have operation and instance states been persisted durably?
- [ ] If state is indeterminate, has the instance been flagged for reconciliation and alerted?
- [ ] Has the platform received an error description matching the certainty of instance usability?

## Conclusion

An update failure does not mean an instance definitely stopped working, nor does it guarantee the old configuration automatically recovered. The broker must distinguish operation outcomes from instance state, verify the provider after errors, and allow continued usage only with evidence that the resource still meets operational conditions. Retries must be bounded and idempotent; rollback/compensation must rely on recorded steps; reconciliation handles timeouts and partial changes. Combining these mechanisms in Spring Cloud Service Broker gives the platform reliable update behavior while sparing applications from unexpected outages.
