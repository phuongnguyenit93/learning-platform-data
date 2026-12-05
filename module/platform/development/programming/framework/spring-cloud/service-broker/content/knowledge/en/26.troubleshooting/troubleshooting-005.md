# Operation Stuck In Progress Too Long or Not Found

When the platform sends an asynchronous provision, update, deprovision, bind, or unbind request, a service broker can return an accepted response before the provider finishes the work. The platform then polls the `last_operation` endpoint to learn whether the operation is still running, has succeeded, or has failed. If the broker keeps returning `in progress`, the platform may keep polling until its allowed timeout expires. If the endpoint returns 404 or the broker reports the operation cannot be found, the platform may mistakenly conclude that the resource does not exist or the operation was never created.

In the **SPRING_CLOUD_SERVICE_BROKER** module, this category of incidents requires end-to-end investigation: the OSB request, operation record, outbox/queue, worker, provider, and the state stored by the platform. A stuck operation does not necessarily mean the provider is taking a long time; the worker may have died, the lease may have expired, the event may not have been published, or the provider finished while the broker failed to update the database. Likewise, "operation not found" can stem from a wrong instance ID, wrong operation token, prematurely deleted data, reading the wrong database, or the broker failing to persist state before returning `202 Accepted`.

This lesson covers how to read the Open Service Broker API (OSB API) polling contract, identify the exact endpoint and identifiers, distinguish 404 from `410 Gone`, investigate long-running operations, handle lost records, and recover safely. Examples use Spring Cloud Open Service Broker, Reactor, and a durable state store.

## 1. Understanding the Asynchronous Operation Flow

An asynchronous operation typically follows these steps:

1. The platform sends a request to the broker.
2. The broker authenticates the request, checks idempotency, and records the operation.
3. The broker returns `202 Accepted` if the request includes `accepts_incomplete=true` and work is not yet complete.
4. The platform periodically polls the `last_operation` endpoint.
5. The broker reads the stored operation state and returns `in progress`, `succeeded`, or `failed`.
6. The worker continues calling the provider, updates progress, and writes the final outcome.
7. The platform stops polling upon receiving `succeeded` or `failed`.

Diagram:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Spring Broker
    participant DB as Operation Store
    participant W as Worker
    participant V as Provider

    P->>B: Provision / Update / Deprovision
    B->>DB: Persist instance + operation + outbox
    DB-->>B: Commit
    B-->>P: 202 Accepted + operation token
    P->>B: GET last_operation
    B->>DB: Read operation state
    DB-->>B: IN_PROGRESS
    B-->>P: 200 state=in progress
    W->>DB: Claim operation
    W->>V: Execute provider action
    V-->>W: Running / result
    W->>DB: Update progress or terminal state
    P->>B: GET last_operation
    B->>DB: Read latest state
    DB-->>B: SUCCEEDED
    B-->>P: 200 state=succeeded
~~~

The key insight is that the platform and broker maintain two separate views:

- The platform stores the service instance/binding and the operation token returned by the broker.
- The broker stores the operation state, provider reference, and actual outcome.

Both sides must correlate the same operation via instance ID, binding ID, and operation token. If the broker holds state only in Pod memory or on the request thread, the next poll may hit a different replica and fail to find the data.

## 2. Identifying the Exact Endpoint Being Polled

The OSB API defines separate endpoints for service instances and service bindings.

| Operation Type | `last_operation` Endpoint |
|---|---|
| Provision instance | `GET /v2/service_instances/{instance_id}/last_operation` |
| Update instance | `GET /v2/service_instances/{instance_id}/last_operation` |
| Deprovision instance | `GET /v2/service_instances/{instance_id}/last_operation` |
| Create binding | `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation` |
| Delete binding | `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation` |

Do not use the instance endpoint to query binding status. For bindings, both the instance ID and binding ID must be accurate.

Example instance `last_operation` request:

~~~http
GET /v2/service_instances/inst-8d31/last_operation?service_id=svc-postgres&plan_id=plan-standard&operation=provision-8d31
X-Broker-API-Version: 2.17
X-Broker-API-Request-Identity: req-5c12
Authorization: Basic ...
~~~

Example binding `last_operation` request:

~~~http
GET /v2/service_instances/inst-8d31/service_bindings/bind-2a17/last_operation?service_id=svc-postgres&plan_id=plan-standard&operation=bind-2a17
X-Broker-API-Version: 2.17
~~~

The IDs in these examples are illustrative data. During investigation, retrieve the real URL from sanitized access logs or broker/platform traces. Never copy `Authorization` headers or credentials into tickets.

## 3. Request Fields to Cross-Check

A `last_operation` request may carry the following query parameters:

| Field | Meaning | What to Check |
|---|---|---|
| `instance_id` | Service instance ID in the path | Matches the ID recorded by the broker during provisioning |
| `binding_id` | Binding ID in the binding endpoint path | Matches the exact binding of that instance |
| `service_id` | Service offering ID | Matches the catalog/instance record |
| `plan_id` | Service plan ID | For plan-changing updates, the platform sends the pre-update plan ID |
| `operation` | Token returned by the broker in the async response | Stored and percent-encoded/decoded consistently |
| `X-Broker-API-Version` | OSB API version | Supported by the broker |
| `X-Broker-API-Request-Identity` | Request identity if supported by the platform | Used to correlate logs and traces |

A common bug is generating a new operation token on every provision retry. OSB requires that if an async response contains an `operation` field, the platform must send that exact value back when polling. The token must remain stable for the same operation.

For plan-changing updates, OSB specifies that `plan_id` in the `last_operation` request is the plan ID prior to the update. If the broker only queries by the new plan, the lookup can fail even though the operation record exists.

### Percent-Encoding of `operation`

If the operation token contains special characters, the platform sends it as a percent-encoded query parameter. The broker must use the value decoded once by the HTTP framework. Do not decode it a second time or compare the encoded string against the string stored in the database.

Prefer operation tokens consisting only of unreserved characters such as letters, digits, hyphens, and underscores. This reduces errors across proxies, routers, and query parsers.

## 4. The `last_operation` Response Contract

When a `last_operation` query is valid, the broker returns HTTP `200 OK` with JSON containing `state`. OSB defines three values:

| State | Meaning | Platform |
|---|---|---|
| `in progress` | Operation has not finished | Keep polling |
| `succeeded` | Operation completed successfully | Stop polling |
| `failed` | Operation failed | Stop polling |

Example:

~~~json
{
  "state": "in progress",
  "description": "Creating database and configuring access permissions."
}
~~~

Successful completion example:

~~~json
{
  "state": "succeeded",
  "description": "Service instance is ready."
}
~~~

Failure example:

~~~json
{
  "state": "failed",
  "description": "Provider could not complete the operation."
}
~~~

Do not invent states such as `pending`, `running`, `completed`, or `error` in OSB responses unless mapped by the framework to the three valid values. More granular states can exist internally, but responses must use the exact protocol enum.

For failed updates or deprovisions, the response may also need:

- `instance_usable`: indicates whether the instance is still usable.
- `update_repeatable`: only for update failures, indicates whether the same update can be repeated.

Do not send these two fields for other operation errors. Their values must reflect the real state of the resource rather than relying solely on an exception class.

## 5. Distinguishing 200, 400, 404, and 410 Gone

One reason platforms poll indefinitely or mistakenly delete metadata is that the broker returns the wrong HTTP status.

| HTTP Status | OSB `last_operation` Semantics | Handling |
|---|---|---|
| `200 OK` | Successfully read and returned operation state | Body must contain a valid `state` |
| `400 Bad Request` | Malformed request or missing required data | Check URL, query parameters, and API request |
| `404 Not Found` | Queried service instance or service binding does not exist | Check resource IDs and records |
| `410 Gone` | Appropriate only for asynchronous delete when broker confirms the resource is gone | Platform treats deletion as succeeded and forgets the resource |
| `5xx` or other status | Error or contract-violating response | Platform may keep polling up to its limit |

### Do Not Return 404 Merely Because the Operation Token Was Not Found

A 404 on the instance `last_operation` endpoint means the queried service instance does not exist. On the binding `last_operation` endpoint, 404 means the queried binding does not exist.

OSB does not define 404 as "the operation ID is missing from the operation table." If the instance still exists but looking up the operation token fails, investigate correlation and the state store. Do not mechanically convert internal lookup failures into 404.

### `410 Gone` Is Only for Asynchronous Delete

`410 Gone` is appropriate when the broker has confirmed the resource was deprovisioned or the binding was deleted and the platform continues polling the delete result. The platform must treat 410 as success and delete the corresponding resource metadata.

Do not return 410 for an in-flight provision or update. Do not return 410 for a deprovision simply because the broker lost the operation record or the provider timed out. If the resource may still exist, the broker must preserve state to continue reconciling.

### Keeping a Tombstone for Delete

When deprovision succeeds, the broker may need to delete the main instance record to finish cleanup. However, if it deletes the operation record before the platform's final poll, `last_operation` may return 404.

The solution is to keep a tombstone or terminal record long enough. The tombstone holds the instance ID, operation ID, operation type, terminal state, and completion timestamp. Once the provider resource is definitely deleted, the broker can return `succeeded` or `410` per design and contract. After the retention period, data is purged per policy.

## 6. Why Does an Operation Stay `in progress` Too Long?

There are many distinct causes. Do not begin by increasing polling frequency or resending the provision request.

| Cause Group | Symptom | Where to Check |
|---|---|---|
| Provider genuinely slow | Provider operation is still running and progressing | Provider API/console |
| Worker not running | Operation state is `IN_PROGRESS` while heartbeat does not advance | Deployment, scheduler, queue consumer |
| Event not published | Outbox still has unpublished entries | Outbox publisher and transaction |
| Message dead-lettered | Queue has failed or retry-exhausted messages | Queue/DLQ |
| Worker lost lease | Lease expired without another worker reclaiming | Lease table, locks, and recovery scheduler |
| Indeterminate provider timeout | Broker does not know if side effects happened | Provider request ID and reconciliation |
| Result not persisted | Provider succeeded but operation row stays `in progress` | Database transactions and worker logs |
| Stale read | Primary DB is terminal but API still sees `in progress` | Read replicas, caches, and transaction isolation |
| Wrong correlation | Platform polls a different token than the operation record | 202 response and operation query |
| Operation locked | Another worker holds the lock or operation mutations conflict | Lock/lease and concurrency policy |
| Dependency unavailable | Database, secret manager, or provider failing | Connection pools, timeouts, and health |

Distinguish **a slow operation making progress** from **an operation making no progress**. The two cases require different responses.

## 7. Starting the Investigation with a Timeline

Assemble a single timeline for the operation:

1. Timestamp when the platform sent the provision/update/delete/bind/unbind request.
2. Timestamp when the broker received the request and created the operation record.
3. Timestamp when the broker committed the operation and outbox.
4. Timestamp when the broker returned `202 Accepted`.
5. Timestamp when the worker claimed the operation.
6. Timestamp when the provider was called and provider request/operation ID received.
7. Heartbeats or progress updates.
8. Timestamp when the provider reported terminal state.
9. Timestamp when the broker wrote the terminal state.
10. Each platform `last_operation` poll and corresponding response.

Use these IDs to correlate:

- Service instance ID.
- Binding ID, if applicable.
- Broker operation ID.
- Operation token returned to the platform.
- Provider operation/request ID.
- Correlation ID.
- `X-Broker-API-Request-Identity` if sent by the platform.

Synchronize clocks across broker, database, worker, and provider with NTP. If timestamps drift significantly, logs can mislead operators into thinking a worker ran before the request arrived or the provider finished after the platform timed out.

Do not record credentials or sensitive request bodies in the timeline. Use only opaque references and permitted metadata.

## 8. Workflow for Diagnosing an `in progress` Operation

Follow these steps in order to avoid mutating state before understanding the root cause.

### Step 1: Confirm the Initial Request Was Truly Asynchronous

Inspect the response of the operation that initiated polling:

- Was it HTTP `202 Accepted`?
- Did the request include `accepts_incomplete=true`?
- Did the response include an operation token?
- Was the token stored by both the platform and the broker?
- Do the instance ID/binding ID match?

Per OSB, if the broker cannot complete synchronously and the request lacks `accepts_incomplete=true`, the broker must return `422 Unprocessable Entity` with error `AsyncRequired`. Do not return 202 for a request that does not allow async.

### Step 2: Call `last_operation` Directly with Exact Details

In an authorized environment, use an HTTP client or `curl` to test the exact endpoint, query, and API version. Do not put passwords directly in shell history; use secret injection or a client with a credential store.

Example:

~~~bash
curl -i \
  -u "$BROKER_USER:$BROKER_PASSWORD" \
  -H "X-Broker-API-Version: 2.17" \
  "https://broker.example.com/v2/service_instances/inst-8d31/last_operation?service_id=svc-postgres&plan_id=plan-standard&operation=provision-8d31"
~~~

In production, avoid enabling shell tracing or printing variables containing secrets. The command above illustrates how to call it; endpoint, API version, and authentication must match your real platform.

Record:
- HTTP status.
- `state` in JSON.
- `description`.
- `Retry-After` if present.
- Request identity/correlation reference.
- Response time.

If the direct call returns `succeeded` while the platform still reports `in progress`, check caching, whether the platform polls a different instance ID, or whether the platform is using an older operation token.

### Step 3: Inspect the Operation Record

Look up the operation by instance ID and operation token. Check:

- Does the record exist?
- Is the `operation_type` right?
- What is the current state?
- Are `started_at` and `updated_at` reasonable?
- When was the most recent heartbeat?
- Is `attempt_count` incrementing?
- Are `lease_owner` and `lease_until` valid?
- Has `provider_operation_id` been recorded?
- Has the terminal result been committed?

If state is `IN_PROGRESS` yet `updated_at` is older than the lease/heartbeat threshold, flag the operation for recovery. Do not flip it to `SUCCEEDED` just because a timeout elapsed.

### Step 4: Inspect the Outbox and Queue

If the broker uses a transactional outbox:

- Does an event exist for the operation?
- Has the event been published?
- Does the publisher have serialization or authentication errors?
- Is the message in the right queue?
- Was it dead-lettered?
- Does the consumer group have active workers?
- Is the message being continuously redelivered?

If the event is unpublished, recover the publisher via its retry mechanism. If the message is dead-lettered, read the error category and replay only after fixing the root cause. Do not delete messages or operation records just to clean up dashboards.

### Step 5: Inspect the Worker

Confirm whether a worker picked up the operation and is making progress:

- Are worker replicas healthy?
- Is the scheduler disabled by a profile or configuration?
- Is the lease held by a dead process?
- Did the worker throw an exception before calling the provider?
- Is there connection pool exhaustion?
- Is a thread or reactive pipeline blocked?
- Is the worker retrying infinitely without updating `attempt`/`next_attempt_at`?

With multiple worker replicas, check whether the claim mechanism is atomic. Two workers must not execute the same side effect concurrently because of mismanaged leases or locks.

### Step 6: Inspect the Provider

Query the provider using the external operation ID or idempotency key:

- Has the provider not received the request?
- Is the provider still running?
- Did the provider succeed while the response was lost?
- Did the provider fail?
- Does the resource already exist while the broker failed to save the ID?
- Is the provider rate-limiting or waiting on quota?
- Was the provider operation manually canceled?

If the provider reports a terminal result that the broker has not recorded, recover from the verified outcome. If the provider cannot determine the outcome, keep state as `UNKNOWN`/`RECONCILIATION_REQUIRED` and continue reconciling.

### Step 7: Reconcile with the Platform

Finally compare broker responses with platform state:
- Is the platform polling the right instance/binding?
- Does the `operation` query match the initial response?
- Did a retry request create a new operation?
- Did the platform stop polling because its maximum polling duration expired?
- Is a proxy/cache serving a stale response?
- Are multiple platform consumers sharing the same broker and the same resource ID?

Do not conclude the broker is broken solely from an "operation in progress" line in the platform UI. Inspect actual `last_operation` requests and responses.

## 9. Diagnosing "Operation Not Found"

"Operation not found" usually happens at one of these layers:

1. The platform cannot find the service instance/binding.
2. The broker cannot find the instance/binding in its database.
3. The broker has the instance but cannot find the corresponding operation.
4. The worker cannot find the queue message.
5. The provider cannot find the external operation.
6. A replica reads the wrong database or uncommitted data.

Classify before acting:

| Symptom | Likely Cause | Where to Check |
|---|---|---|
| HTTP 404 from instance `last_operation` | Instance missing in broker or wrong ID | Instance store, tenant scope, path |
| HTTP 404 from binding `last_operation` | Binding does not exist | Binding store, instance ID, and binding ID |
| Instance exists but operation token lookup is empty | Token mismatch, deleted record, or mis-saved | 202 response, `operation` query, and retention |
| Operation record exists but queue message is missing | Outbox publish failed or message already acked | Outbox, queue, worker audit |
| Queue message exists but provider operation is missing | Worker has not called provider or request rejected before side effect | Worker logs and provider request logs |
| Provider resource exists but broker lacks instance | Side effect happened before state commit or skewed data restore | Provider tags/references and reconciliation |
| Only one replica reports not found | Divergent datasource/schema or cache config | Pod environment, DB endpoint, cache |
| 404 appears only after deprovision | Operation record deleted too early | Tombstone and retention |

### Checking Instance ID and Binding ID

The IDs in the path are the values the platform sent in the provision/bind request. The broker must store those identifiers verbatim and apply consistent normalization across all endpoints.

Do not:
- Lowercase IDs unless OSB/platform specifies it.
- Arbitrarily trim or transform IDs.
- Use the service instance name in place of its ID.
- Look up a binding by binding ID alone while ignoring instance ID and tenant/platform scope.
- URL-decode paths multiple times.

If a broker serves multiple platforms, namespacing by platform or tenant may be necessary. The same ID cannot be assumed unique across integrations if the broker scopes identifiers itself. Lookups must apply the exact scope saved when creating the instance.

### Checking the Operation Token

When the broker returns `operation` in an async response, that token must be persisted durably and reused for retries of the same operation. Do not generate a new random token each time the platform resends `PUT`/`DELETE`.

If the query contains `operation`:
- Compare after the framework parses the URL.
- Do not compare against the percent-encoded string.
- Verify the token belongs to the right instance and operation type.
- Prevent an operation token from another instance from accessing the record.
- Do not treat the token as a secret or authorization mechanism.

If the instance exists but the token mismatches, that is an operation correlation bug to investigate. Do not return 404 merely because the token query missed.

## 10. Instance Provisioning While Another Endpoint Returns 404

OSB defines a `GET` service instance endpoint when the catalog declares `instances_retrievable=true`. The fetch instance endpoint may return 404 when the instance does not yet exist or provisioning is still in progress. This differs from the `last_operation` endpoint.

Distinguish:

| Endpoint | Meaning of 404 |
|---|---|
| `GET /v2/service_instances/{id}` | Instance does not exist or provision is still in progress |
| `GET /v2/service_instances/{id}/last_operation` | Polled instance does not exist |
| `GET /v2/service_instances/{id}/service_bindings/{binding_id}/last_operation` | Polled binding does not exist |

If the UI or logs only say "404," retrieve the full sanitized request path before drawing conclusions. A 404 from fetch instance during provisioning can be contract-compliant behavior; a 404 from `last_operation` can prevent the platform from receiving needed status.

## 11. State Store and Commit Ordering

A primary cause of "operation not found" is the broker returning 202 before data is committed.

Wrong order:

1. Receive request.
2. Return 202.
3. Create operation record asynchronously.
4. Database insert fails or Pod restarts.
5. Platform polls and cannot find the operation.

Right order:

1. Authenticate request and check idempotency.
2. Create instance/binding record in the appropriate state.
3. Create operation record with a stable token.
4. Write outbox event in the same transaction.
5. Commit transaction.
6. Return `202 Accepted` with the operation token.
7. Publisher/worker executes the work.

Illustrative operation table schema:

~~~sql
CREATE TABLE broker_operation (
    operation_id          VARCHAR(255) PRIMARY KEY,
    operation_token       VARCHAR(255) NOT NULL,
    instance_id           VARCHAR(255) NOT NULL,
    binding_id            VARCHAR(255),
    operation_type        VARCHAR(32) NOT NULL,
    state                 VARCHAR(32) NOT NULL,
    progress_percent      INTEGER,
    provider_operation_id VARCHAR(512),
    attempt_count         INTEGER NOT NULL DEFAULT 0,
    lease_owner           VARCHAR(255),
    lease_until           TIMESTAMP,
    started_at            TIMESTAMP NOT NULL,
    updated_at            TIMESTAMP NOT NULL,
    completed_at          TIMESTAMP,
    error_code            VARCHAR(128)
);
~~~

This is an illustrative schema. Add appropriate indexes, foreign keys, unique constraints, and tenant/platform scoping. A unique constraint can be placed on `operation_token` across the broker, or on `(instance_id, operation_token)` if the design spans multiple platforms.

### Outbox Must Be Committed with the Operation

If the operation row commits while the event fails to publish, no worker runs and the platform sees `in progress` forever. A transactional outbox bridges the gap between database writes and message publishing:

~~~sql
CREATE TABLE broker_outbox (
    event_id       VARCHAR(255) PRIMARY KEY,
    operation_id   VARCHAR(255) NOT NULL,
    event_type     VARCHAR(128) NOT NULL,
    payload        TEXT NOT NULL,
    created_at     TIMESTAMP NOT NULL,
    published_at   TIMESTAMP
);
~~~

The publisher reads unpublished events, sends them to the queue, and marks them published. If the publisher crashes after sending but before marking, the event may be redelivered; workers must be idempotent.

## 12. Checking Worker Leases and Heartbeats

A worker can die after claiming an operation. Without a lease, the operation can remain stuck in `RUNNING` indefinitely because the system assumes a worker still owns it.

A lease should include:
- Worker ID.
- `lease_until`.
- `heartbeat_at`.
- `attempt_count`.
- Claim status.
- Fencing/version token if needed to stop an old worker from overwriting a new worker.

Recovery procedure:

1. Find operations in `RUNNING` state with expired leases.
2. Check whether the owner worker is still alive.
3. Query the provider to see whether side effects occurred.
4. If not executed, re-claim the operation and retry with the same idempotency key.
5. If the provider is still running, update the provider operation reference and continue polling.
6. If the provider succeeded, record the terminal result.
7. If the provider failed, classify the error and decide on retry/compensation.

Do not reclaim a lease purely based on elapsed time if the provider request may still be running and is non-idempotent. The old worker could resume after a network partition; a fencing token or compare-and-set prevents it from writing stale state after a new worker takes over.

## 13. Distinguishing Timeouts Across Layers

An operation can be affected by multiple timeouts:

| Timeout | Meaning | If Too Short |
|---|---|---|
| Platform request timeout | Wait time for provision/update/delete response | Platform retries while the broker is still processing |
| Reverse proxy timeout | Time the proxy keeps an HTTP request open | Response is cut off even though the broker may have replied |
| Provider connect timeout | Time to establish connection | Early connection failures |
| Provider read timeout | Wait time for provider response | Unknown outcome if provider already performed side effects |
| Worker step timeout | Limit for a single workflow step | Step may be retried before knowing the outcome |
| Operation deadline | Maximum time workflow is allowed to run | Operation must transition to terminal/repair policy |
| Platform polling duration | How long the platform keeps polling | Platform stops polling and treats operation as failed |

Do not raise all timeouts simultaneously. Identify which layer expires first and whether the provider produced side effects.

For long operations, use asynchronous OSB to return 202 early. The initial HTTP request should not block for the entire provider duration. The worker continues executing while the platform polls `last_operation` periodically.

## 14. Polling Interval and Maximum Polling Duration

OSB allows a `last_operation` response to include a `Retry-After` header to guide how long the platform waits before the next poll. This header helps reduce excessive polling when the provider is slow.

A service plan catalog can publish `maximum_polling_duration`, in seconds. The platform may use this value alongside its own limits. If the platform's or plan's maximum polling duration is reached, the platform SHOULD stop polling and the operation state is considered failed per spec.

The broker should:
- Choose durations suited to the provider's characteristics.
- Not allow operations to stay `in progress` past deadlines without a recovery decision.
- Send an appropriate `Retry-After` when needed.
- Update the progress `description` when meaningful progress occurs.
- Transition overdue operations to a timeout/reconciliation/manual-repair policy.
- Avoid ultra-short polling intervals that create extra load on the database.

Do not assume every platform uses the same polling interval or maximum duration. Cross-check catalog values, platform configuration, and actual logs.

## 15. Implementing `getLastOperation` in Spring Cloud Open Service Broker

If the broker supports asynchronous create, update, or delete of service instances, implement `getLastOperation` in `ServiceInstanceService`. If it supports asynchronous create/delete of bindings, implement `getLastOperation` in `ServiceInstanceBindingService`.

Spring Cloud Open Service Broker uses Reactor `Mono` for its reactive API. Example skeleton for a service instance:

~~~java
@Service
public class BrokerServiceInstanceService
        implements ServiceInstanceService {

    private final OperationStore operationStore;

    public BrokerServiceInstanceService(
            OperationStore operationStore) {
        this.operationStore = operationStore;
    }

    @Override
    public Mono<GetLastServiceOperationResponse> getLastOperation(
            GetLastServiceOperationRequest request) {

        String instanceId = request.getServiceInstanceId();
        String operationToken = request.getOperation();

        return operationStore.findForPolling(
                instanceId, operationToken)
            .map(operation -> {
                GetLastServiceOperationResponse
                    .GetLastServiceOperationResponseBuilder response =
                        GetLastServiceOperationResponse.builder()
                            .operationState(toOperationState(
                                operation.state()))
                            .description(
                                operation.safeDescription());

                if (operation.isUpdateFailure()) {
                    response.instanceUsable(
                        operation.instanceUsable());
                    response.updateRepeatable(
                        operation.updateRepeatable());
                }

                return response.build();
            })
            .switchIfEmpty(Mono.defer(() ->
                resolveMissingOperation(instanceId, operationToken)));
    }

    private Mono<GetLastServiceOperationResponse> resolveMissingOperation(
            String instanceId, String operationToken) {
        // Check the durable instance record and any delete tombstone first.
        // If the instance is absent, raise the framework's resource-not-found
        // exception. If it exists but the token is unknown, raise an internal
        // reconciliation error; do not translate that mismatch to HTTP 404.
        return Mono.error(new OperationLookupRequiresReconciliationException(
            instanceId, operationToken));
    }

    private OperationState toOperationState(
            BrokerOperationState state) {
        return switch (state) {
            case QUEUED, RUNNING, RECONCILIATION_REQUIRED ->
                OperationState.IN_PROGRESS;
            case SUCCEEDED -> OperationState.SUCCEEDED;
            case FAILED -> OperationState.FAILED;
        };
    }
}
~~~

This is an illustrative skeleton. `OperationStore` and `BrokerOperationState` are internal abstractions. In a real implementation, when an operation is not found, distinguish:
- Instance does not exist.
- Instance exists but operation token mismatches.
- Operation record has been archived.
- Instance is being deprovisioned and has a tombstone.
- State store is unavailable.

Do not use a single empty branch to return 404 for all cases.

For bindings, implement `getLastOperation(GetLastServiceBindingOperationRequest)` in `ServiceInstanceBindingService` and return `GetLastServiceBindingOperationResponse` with the three corresponding states. Lookups must use both instance ID and binding ID.

### Do Not Manually Subscribe Inside `getLastOperation`

The method only reads stored state and returns a `Mono`. Do not call `subscribe()` or launch a new provider workflow on each poll. The platform may call the endpoint many times; polling must be lightweight, idempotent, and free of side effects.

## 16. Internal States and Mapping to OSB

A broker can maintain more internal states than the three OSB states:

| Internal State | State Returned to Platform | Meaning |
|---|---|---|
| `ACCEPTED` | `in progress` | Request recorded |
| `QUEUED` | `in progress` | Waiting for a worker |
| `RUNNING` | `in progress` | Worker executing |
| `WAITING_PROVIDER` | `in progress` | Provider processing |
| `RETRY_WAIT` | `in progress` | Waiting for bounded retry |
| `RECONCILIATION_REQUIRED` | `in progress` | Need to determine side effects |
| `COMPENSATING` | `in progress` | Rolling back side effects after failure |
| `SUCCEEDED` | `succeeded` | Operation complete |
| `FAILED` | `failed` | Operation failed with confirmed outcome |
| `NEEDS_MANUAL_REPAIR` | `failed` | Operation cannot continue automatically; handed off to operations |

`NEEDS_MANUAL_REPAIR` is not an OSB state. If the broker returns `failed`, clearly describe that the operation did not succeed and include a support reference. Internal cleanup can continue via a separate tracked workflow without keeping platform polling `in progress` indefinitely.

Do not map `UNKNOWN` to `succeeded`. When the provider outcome is still undetermined, keep reconciling within the operation deadline.

## 17. Handling Async Retries and Idempotency

The platform may resend the initial request due to lost responses, timeouts, or HTTP-layer retries. The broker must recognize duplicate requests and return the same in-flight operation.

For provisioning:
- Use instance ID and request fingerprint to detect duplicate requests.
- Persist a stable operation token.
- If the instance has not finished provisioning, a resent `PUT` request must return `202 Accepted` with the same operation.
- Do not return `200 OK` merely because the instance record was created in the database while the provider is not yet ready.
- If the same instance ID has conflicting attributes, handle conflict per OSB.

For bindings:
- Use the `(instance_id, binding_id)` pair to identify the binding.
- Persist the operation token and binding state.
- If binding creation is asynchronous, the platform polls binding `last_operation`.
- Do not generate new credentials on each retry of the same binding request.

For updates/deprovisions:
- Serialize mutations on the same resource if the broker does not support concurrency.
- Return `ConcurrencyError` per OSB when requests conflict.
- Prevent stale workers from overwriting newer operation results.

A stable idempotency key can be built from operation ID and step key. Do not generate a new key on every retry.

## 18. Recovering When an Operation Record Is Truly Lost

If an instance exists while its operation record is lost, do not recreate the resource immediately. Reconcile instead:

1. Pause new mutation requests on the instance if its state is unclear.
2. Query the provider by external reference, instance tag, or idempotency key.
3. Inspect audit/outbox/event history and state store backups.
4. Determine whether the operation completed, is running, or never ran.
5. Restore the operation record from authoritative data if available.
6. If exact recovery is not possible, create a new recovery operation linked to the old one and write an audit entry.
7. Only proceed with retries or compensation after verifying ownership and side effects.

Do not fabricate an operation token just to make the platform stop polling without evidence of the outcome. If the operation cannot be determined within the deadline, transition to an explicit failure/recovery policy and alert operators.

### Recovering Accidentally Deleted Records

If the database supports point-in-time recovery or backups, extract the exact record needing recovery. Do not restore the entire production database just to recover one operation row if doing so would overwrite newer changes. Restore into a temporary environment, verify, and merge the record by key and version.

If audit logs or an event store exist, state can be reconstructed from committed events. Event replay must be idempotent and checkpointed so provider side effects are not re-executed.

## 19. Deprovision Missing Record and Orphan Resources

A special case occurs when service instance deletion begins, the broker deletes the instance record, and the platform continues polling `last_operation`. If the broker did not retain a tombstone, the endpoint may return 404 and the platform cannot tell whether deletion completed.

Handling:
- Delete the main instance record only after the provider resource is confirmed deleted.
- Keep the operation/tombstone to serve `last_operation`.
- If the resource is already gone and the operation is an asynchronous delete, you may return `410 Gone` per OSB.
- If the provider has not confirmed deletion, keep returning `in progress` or `failed` according to actual state.
- Reconcile orphan resources via external references and ownership metadata.

For failed asynchronous provisions, the platform may require orphan mitigation. The broker must retain enough provider resource details to locate and clean up partially created resources. Do not delete operation history immediately upon returning `failed`.

## 20. Caches and Read Replicas Serving Stale State

If an API Pod reads operations from a read replica or cache, it may see `IN_PROGRESS` even after the primary database saved `SUCCEEDED`.

Check:
- Does the `last_operation` query read from the primary or a read replica?
- Does the cache key include both instance ID and operation token?
- Is the cache TTL longer than the polling interval?
- Do worker updates invalidate the cache?
- Is transaction isolation holding an old snapshot?
- Is replica lag exceeding normal bounds?

`last_operation` usually needs the freshest state data. Avoid caching `in progress` responses for long. If caching is used, keep TTL short and test invalidation. For terminal states, rely on durable storage in the operation store rather than cache retention.

Do not use sticky sessions to mask replica read errors. The next request may land on another Pod; every replica must be able to read the same authoritative state.

## 21. Observing Operations for Early Detection

Useful metrics:

| Metric | Purpose |
|---|---|
| `broker_operation_in_progress` | Running operations by type |
| `broker_operation_age_seconds` | Age of active operations |
| `broker_operation_last_progress_age_seconds` | Time since the latest progress update |
| `broker_operation_not_found_total` | Lookups that failed to find resource/operation |
| `broker_operation_timeout_total` | Operations exceeding deadline |
| `broker_worker_lease_expired_total` | Expired leases |
| `broker_outbox_unpublished` | Unpublished outbox events |
| `broker_queue_lag_seconds` | Queue processing lag |
| `broker_provider_operation_age_seconds` | Age of provider operations |
| `broker_last_operation_latency` | Polling response latency |

Alerts should trigger on operation age and missing heartbeats, not just total `in progress` counts. A 15-minute provider operation may be normal for a large plan, whereas a 2-minute operation with no heartbeat warrants investigation.

Log every transition:
- Operation ID.
- Protected instance/binding ID.
- Opaque or hashed operation token if appropriate.
- Previous and new states.
- Worker ID.
- Safe provider operation ID.
- Attempt count.
- Duration and error category.

Do not log credentials, `Authorization` headers, request bodies, or secrets.

## 22. Common Troubleshooting Scenarios

### Scenario A: Operation `in progress`, Worker Not Active

Symptoms:
- Operation state `RUNNING`.
- Heartbeat does not advance.
- Queue has no message or message is dead-lettered.
- No provider operation ID.

Handling:
1. Check worker deployment/scheduler.
2. Check outbox publish status.
3. Check expired leases.
4. Re-claim the operation with a recovery worker.
5. Use the same idempotency key.
6. Record an audit entry for the recovery.

Do not edit state directly to `SUCCEEDED`.

### Scenario B: Provider Succeeded, Broker Still `in progress`

Symptoms:
- Provider resource exists.
- Provider operation reached terminal success.
- Database operation remains `RUNNING`.

Handling:
1. Verify the provider resource belongs to the right instance/operation.
2. Retrieve the external resource ID and provider operation result.
3. Run the recovery handler to persist the result to the state store.
4. Commit the terminal state.
5. Verify the `last_operation` endpoint returns `succeeded`.
6. Verify the platform stopped polling.

Do not call create again.

### Scenario C: Platform Polls a Different Operation Token Than the Broker

Symptoms:
- 202 response returned token A.
- `last_operation` query sends `operation=B`.
- Instance still exists.

Handling:
1. Check response serialization.
2. Check URL encoding/decoding.
3. Check whether a proxy rewrites query strings.
4. Check whether retries generate a new token.
5. Fix mapping so tokens remain stable.
6. Do not return 404 for an existing instance solely due to token mismatch.

### Scenario D: Deprovision Deleted Provider Resource, Platform Receives 404

Symptoms:
- Provider confirms the resource was deleted.
- Instance row was deleted.
- Operation row was also deleted.
- Platform still polls `last_operation`.

Handling:
1. Restore via tombstone if audit logs remain.
2. Confirm deletion completed.
3. Return terminal state or `410 Gone` per OSB semantics.
4. Configure retention so operations are not deleted prematurely.
5. Add tests for polling after deprovision.

### Scenario E: One Pod Returns `in progress`, Another Returns `not found`

Symptoms:
- Same request gives different results depending on Pod.
- Divergent datasource or cache configuration.

Handling:
1. Compare Pod environment variables/configuration.
2. Check database/schema/tenant routing.
3. Check caches and read replicas.
4. Ensure all replicas point to the same state store.
5. Confirm migrations ran against the right schema.
6. Do not use sticky sessions as a long-term fix.

## 23. Safe Recovery Procedure

When an operation is stuck or not found, follow this order:

1. Collect instance ID, binding ID, operation token, correlation ID, and provider reference.
2. Confirm endpoint, query parameters, and OSB API version.
3. Read the operation store from the authoritative data source.
4. Inspect outbox, queue, worker lease, and heartbeat.
5. Query the provider to determine side effects.
6. Choose retry, reconcile, compensation, or manual repair.
7. Record the state transition and audit log.
8. Call `last_operation` and verify the response follows the contract.
9. Verify the platform stops polling upon receiving the terminal state.
10. Retain terminal records/tombstones per retention policy.

Do not:
- Delete operation rows to silence alerts.
- Return `succeeded` just to make the platform stop polling.
- Return 410 when the provider resource may still exist.
- Return 404 solely because operation token lookup failed.
- Re-send create/delete when the provider outcome is undetermined.
- Modify the database via raw SQL without audit trails or outside the recovery procedure.

If manual intervention is necessary, record the actor, timestamp, provider evidence, and outcome. After manual repair, update broker state so workers do not keep processing an already-resolved operation.

## 24. Testing to Prevent Recurrence

Use integration tests with a provider stub and a real state store or Testcontainers to simulate:

| Scenario | Expected Outcome |
|---|---|
| Async provision, worker runs normally | 202, polls `in progress` then `succeeded` |
| Worker has not received event | Operation stays queued; publisher/worker recovers |
| Worker crashes after claiming | Lease expires and operation is re-claimed |
| Provider times out after side effect | State unknown; reconciles before retry |
| Provider succeeds, DB update fails | Recovery writes terminal state without duplicating resources |
| Operation token with special characters | Query decoded and matched accurately |
| Operation token mismatch, instance exists | Does not return semantically wrong 404 |
| Instance does not exist | Instance `last_operation` returns 404 |
| Binding does not exist | Binding `last_operation` returns 404 |
| Async delete confirmed resource gone | May return 410 per contract |
| Create/update polled past deadline | Deadline policy produces terminal/recovery state |
| Plan-changing update | Poll lookup uses pre-update plan ID |
| Two concurrent mutation requests | Concurrency serialized or returns `ConcurrencyError` |
| Multiple broker replicas | Any replica reads the same state |
| Terminal state polled again | Result continues to be served within retention |
| Cache holds stale state | Invalidation/TTL does not hide terminal state |
| Pod restarts mid-operation | Worker recovers from durable state |

Beyond automated tests, run an end-to-end scenario through a real platform or OSB-compliant test client. Confirm the platform stops polling after `succeeded`/`failed` and handles 410 properly for deletes.

## 25. Common Mistakes

**Returning 202 before committing the operation record.** The platform polls immediately while the broker has no data yet. Commit instance, operation, and outbox before responding.

**Generating a new operation token on every retry.** The platform polls the old token and the broker cannot find it. Keep tokens stable per operation.

**Keeping state in memory.** Polling requests hitting another Pod will not see the operation. Use a durable database/queue.

**Returning `in progress` even though the worker died.** No heartbeats or recovery exist. Use leases and a recovery scheduler.

**Treating 404 as "operation ID does not exist."** A `last_operation` 404 indicates the instance/binding does not exist. Separate resource lookup from operation correlation.

**Deleting records immediately after deprovision.** The platform polls and gets 404. Retain a tombstone or terminal operation record.

**Using 410 for timeouts.** 410 can cause the platform to forget a resource while the provider still holds it. Use 410 only when deletion is confirmed.

**Letting `last_operation` read a lagging replica.** The platform sees stale state. Read from a consistent source or control replica lag/caching.

**Not storing the pre-update plan ID.** Polling a plan-changing update may miss lookup context. Store both old plan and new plan on the operation record.

**Polling too aggressively.** Overloads the database and broker. Use appropriate `Retry-After` and polling durations.

**Retrying the provider before reconciling.** Can create duplicate resources or delete the wrong thing. Check the external operation first.

**Not retaining terminal state.** The platform may poll again after the broker purged the result. Apply retention and tombstones.

## 26. Implementation Principles in Spring Cloud Service Broker

With Spring Cloud Open Service Broker, implement `getLastOperation` in `ServiceInstanceService` if create/update/delete can be asynchronous; implement the corresponding method in `ServiceInstanceBindingService` if create/delete binding can be asynchronous. This method only reads persisted state and returns a `Mono` response; it must not re-launch provider operations.

Before returning 202, commit instance/binding state, the operation token, and the outbox event. Workers claim operations with leases, call the provider with stable idempotency keys, persist external references, and update heartbeats/progress. All API replicas must share the same state store and read up-to-date state.

When the platform polls, correlate the exact instance ID, binding ID, service ID, plan ID, and operation token. Return 200 with state `in progress`, `succeeded`, or `failed`. Use 404 only when the instance/binding genuinely does not exist; use `410 Gone` only for asynchronous deletes where the resource is confirmed gone. Keep terminal records/tombstones long enough for repeated platform polls.

When an operation exceeds expected duration, investigate workers, queues, leases, the provider, and the state store before retrying or modifying data. Distinguish an actively progressing operation from a workerless operation, and distinguish an operation token mismatch from resource-not-found. A recovery workflow combining reconciliation, idempotency, auditing, and explicit deadlines keeps the broker from duplicating resources, losing operations, or drifting from provider state.

## References

- [Open Service Broker API Specification – Polling Last Operation for Service Instances and Bindings](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#polling-last-operation-for-service-instances)
- [Open Service Broker API Specification – Polling Interval and Duration](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#polling-interval-and-duration)
- [Open Service Broker API Specification – Synchronous and Asynchronous Operations](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#synchronous-and-asynchronous-operations)
- [Spring Cloud Open Service Broker Reference 4.4.1 – Service Instances](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#service-instances)
- [Spring Cloud Open Service Broker API – ServiceInstanceService](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceService.html)
- [Spring Cloud Open Service Broker API – ServiceInstanceBindingService](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceBindingService.html)
