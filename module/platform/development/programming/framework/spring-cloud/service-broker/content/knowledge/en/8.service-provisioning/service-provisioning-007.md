# Choosing Synchronous Completion vs. Returning an Asynchronous Operation

When a platform requests creation of a service instance, the service broker can either finish provisioning within the HTTP request or accept the request and process it in the background. This choice directly affects response latency, how the platform tracks status, how the broker recovers from failures, and how retried requests are handled.

With Spring Cloud Service Broker, the synchronous vs. asynchronous decision must reflect the actual duration of the provisioning operation and the capabilities of the backing infrastructure. A fast operation with a clear time bound can complete synchronously. An operation that must wait for the Kubernetes scheduler, create a database, configure replication, allocate DNS, or call multiple control planes typically fits an asynchronous model. The Open Service Broker API (OSB API) defines the `accepts_incomplete` query parameter and the `last_operation` endpoint so both sides coordinate around this model.

## 1. Two Ways to Complete a Provision Request

### 1.1. Synchronous Provisioning

In the synchronous model, the broker performs all work before returning the final response. For example, the broker might create a small resource in a system with a fast-responding API, record the ready state, and return the result within a few seconds.

Basic flow:

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant I as Infrastructure
    P->>B: PUT service instance
    B->>I: Create resource
    I-->>B: Resource ready
    B->>B: Save SUCCEEDED state
    B-->>P: 201 Created
```

The advantage of this approach is simplicity: the platform receives the result immediately and does not need to poll. However, the HTTP request must stay open for the entire provisioning duration. If the work drags on, the connection may time out at a load balancer, gateway, HTTP client, or server. When the platform receives no response, it may resend the request while the broker does not know how far the previous call progressed.

### 1.2. Asynchronous Provisioning

In the asynchronous model, the broker validates the request, persists the provisioning intent along with a durable operation, enqueues the work, and returns an accepted response. A worker executes the provisioning afterward. The platform queries the `last_operation` endpoint to learn whether the work is still running, succeeded, or failed.

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant DB as Operation Store
    participant Q as Queue
    participant W as Worker
    participant I as Infrastructure

    P->>B: PUT instance?accepts_incomplete=true
    B->>DB: Save instance and operation
    B->>Q: Enqueue provision command
    B-->>P: 202 Accepted + operation
    Q->>W: Deliver job
    W->>DB: Read operation
    W->>I: Provision resource
    I-->>W: Resource ready
    W->>DB: Mark SUCCEEDED
    P->>B: GET last_operation
    B->>DB: Read operation state
    B-->>P: state=succeeded
```

The platform does not have to hold an HTTP connection open throughout provisioning. The broker can retry work, throttle worker concurrency, and track progress independently of the initial request lifecycle. In return, the broker must persist operation state, manage queues, support polling, and handle scenarios where a worker stops mid-flight.

## 2. `accepts_incomplete` Rules in the OSB API

The OSB API lets the platform express its ability to accept asynchronous operations via the `accepts_incomplete` query parameter on endpoints that support async, such as provision, update, deprovision, and binding/unbinding:

```http
PUT /v2/service_instances/db-prod-17?accepts_incomplete=true HTTP/1.1
```

Rules to remember:

- `accepts_incomplete` absent or set to `false` means the platform does not accept the broker returning an in-progress asynchronous operation for that request.
- When the platform sends `accepts_incomplete=true`, it permits the broker to accept an asynchronous operation. The broker may still complete synchronously if the actual work finishes quickly.
- If the broker cannot complete synchronously and the platform does not accept async, the broker must reject with `422 Unprocessable Entity` and error code `AsyncRequired` per the OSB API contract.
- If the broker accepts asynchronous execution, it returns `202 Accepted`. The response may contain an `operation` field for the platform to use when polling if the broker requires a distinct operation identifier.
- If completed synchronously, the broker returns the synchronous success status code corresponding to the operation, even if the request included `accepts_incomplete=true`.

`accepts_incomplete=true` is permission from the platform for a specific request, not a mandate that the broker must run in the background. The broker decides how to execute based on actual capability and operational policy.

Example where the platform does not accept async:

```http
PUT /v2/service_instances/db-prod-17 HTTP/1.1
Content-Type: application/json
X-Broker-API-Version: 2.17

{
  "service_id": "postgresql-service-v1",
  "plan_id": "postgresql-standard-v1"
}
```

If the broker knows creating the database takes several minutes and cannot finish within the request, it returns an error like:

```http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": "AsyncRequired",
  "description": "Provisioning requires asynchronous processing. Retry with accepts_incomplete=true."
}
```

The platform can resend the request with `accepts_incomplete=true` if it supports the async flow. The broker should not silently return `202` when the platform has not allowed asynchronous execution.

## 3. What Criteria Guide Choosing Synchronous vs. Asynchronous?

The decision should not rely on a single fixed time threshold for every service. Consider actual duration, variance, and controllability of dependent systems.

| Criterion | Favors synchronous | Favors asynchronous |
|---|---|---|
| Execution time | Short and consistent | Long or highly variable |
| Dependent systems | Single fast API with low timeout | Multiple APIs or independent control planes |
| Resources | Lightweight config creation, no scheduler wait | Creating databases, clusters, volumes, replicas, or DNS |
| Recoverability | Can safely retry within the request without side effects | Requires durable retries after the request has ended |
| Progress tracking | No intermediate state needed | Needs `last_operation` for platform polling |
| HTTP timeouts | Plenty of headroom across the proxy/client/server chain | Risks exceeding an intermediary component's timeout |

Synchronous example: creating a config record and issuing a pre-created credential in a system with a short response SLA. Asynchronous example: asking Kubernetes to create a StatefulSet, PersistentVolumeClaim, wait for Pods to become ready, configure the database, and run connectivity checks.

A broker can combine both. If the operation finishes quickly, return a synchronous result. If it exceeds an internal threshold or detects that it must wait on a dependency, the broker can transition to async when the platform allowed it. However, this state transition must be designed upfront so it neither spawns two parallel provisioning flows nor loses track of partially created resources.

## 4. HTTP Responses and `last_operation` Polling

### 4.1. Response on Synchronous Completion

For provisioning that completes successfully right away, the broker returns `201 Created`. The response may include fields per the OSB API contract, such as `dashboard_url` if the service supports a dashboard:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "dashboard_url": "https://console.example.com/databases/db-prod-17"
}
```

There is no need to create a running operation purely for polling if the work is already complete. The platform can proceed to use the service instance normally.

### 4.2. Response When Accepting Asynchronous Processing

When the broker accepts an in-progress provision operation, it returns `202 Accepted`. If the broker needs to distinguish the operation, the response includes `operation`:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Retry-After: 5

{
  "operation": "provision-2026-000891"
}
```

The `operation` value is a broker-managed string, not the service instance ID. The broker must store it and be able to use it to look up the corresponding operation. `Retry-After` can be used to suggest the interval before the next poll; the platform should respect this header if sent by the broker.

### 4.3. Platform Status Polling

The platform calls the `last_operation` endpoint:

```http
GET /v2/service_instances/db-prod-17/last_operation?service_id=postgresql-service-v1&plan_id=postgresql-standard-v1&operation=provision-2026-000891 HTTP/1.1
X-Broker-API-Version: 2.17
```

The broker returns `200 OK` with the operation status:

```json
{
  "state": "in progress",
  "description": "Waiting for database to become ready"
}
```

The `state` values understood by the platform include:

| State | Meaning | Next action |
|---|---|---|
| `in progress` | The operation is still executing | Continue polling at an appropriate interval |
| `succeeded` | The operation completed successfully | Stop polling and use the service instance |
| `failed` | The operation failed | Stop polling and handle the error per returned info |

Upon completion, the response may be:

```json
{
  "state": "succeeded",
  "description": "Database is ready and passed connectivity checks"
}
```

The broker should return `Retry-After` when it wants to pace polling. Avoid telling the platform to poll continuously at overly short intervals; that adds load to the broker and state database without making the work finish any faster.

## 5. Designing the Operation Store

An asynchronous operation must exist independently of the initial HTTP request. The broker must record the operation in durable storage before returning `202 Accepted`.

An operation record may contain:

| Field | Meaning |
|---|---|
| `operation_id` | Unique operation ID generated by the broker |
| `platform_instance_id` | Platform instance that sent the request |
| `service_instance_id` | Service instance being processed |
| `service_id`, `plan_id` | Requested service and plan |
| `type` | `PROVISION`, `UPDATE`, `DEPROVISION`, `BIND`, or `UNBIND` |
| `state` | Internal job state |
| `request_payload` | Business fields needed to continue processing, stripped of sensitive data |
| `result` | Reference to the result or created resource |
| `error_code`, `error_description` | Normalized error information |
| `attempt` | Number of worker attempts |
| `created_at`, `updated_at` | Timestamps |
| `lease_until` | Expiration time of the current worker's processing lease |

Internal states can be more detailed than OSB API states:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> RETRY_WAIT: transient dependency failure
    RETRY_WAIT --> QUEUED
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> COMPENSATING: rollback needed
    COMPENSATING --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
```

When converting to the OSB response, the broker maps internal states to `in progress`, `succeeded`, or `failed`. States like `QUEUED`, `RETRY_WAIT`, or `COMPENSATING` can all be exposed as `in progress` to the platform.

### 5.1. Safely Persisting Operations and Publishing to the Queue

A common bug is saving the operation in the database and then publishing a message to the queue in two independent steps. If the database commits successfully but publishing fails, the platform receives `202` while no worker ever processes it. If the message publishes before commit and the transaction rolls back, a worker may receive a nonexistent operation.

You can use a Transactional Outbox:

1. Within a single transaction, write the service instance, operation, and outbox event.
2. Commit the transaction.
3. A publisher reads unsent outbox records and publishes messages to the queue.
4. After publishing succeeds, mark the outbox event as sent.
5. A worker receives the message, reads the operation from the database, and executes the job.

This keeps the operation and the work event consistent. The publisher or queue may deliver duplicates, so workers must still process messages idempotently.

## 6. Implementing in Spring Cloud Service Broker

In a Spring application, separate the layer receiving OSB requests from the provisioning coordinator and the worker executing tasks. The framework controller or adapter handles decoding OSB requests/responses. The business service decides synchronous vs. asynchronous; `OperationService` persists state; the worker communicates with infrastructure.

An illustrative internal interface for the processing outcome:

```java
public sealed interface ProvisionOutcome {
    record Completed(String serviceInstanceId) implements ProvisionOutcome {}
    record Accepted(String operationId) implements ProvisionOutcome {}
}
```

Coordination can be modeled as follows:

```java
@Service
public class ProvisioningCoordinator {

    private final InfrastructureProvisioner provisioner;
    private final OperationRepository operations;
    private final OutboxRepository outbox;

    public ProvisioningCoordinator(
            InfrastructureProvisioner provisioner,
            OperationRepository operations,
            OutboxRepository outbox) {
        this.provisioner = provisioner;
        this.operations = operations;
        this.outbox = outbox;
    }

    public ProvisionOutcome provision(
            ProvisionCommand command,
            boolean acceptsIncomplete) {

        if (provisioner.canCompleteSynchronously(command)) {
            return new ProvisionOutcome.Completed(
                    provisioner.provision(command));
        }

        if (!acceptsIncomplete) {
            throw new AsyncRequiredException();
        }

        String operationId = UUID.randomUUID().toString();
        operations.insertAccepted(operationId, command);
        outbox.insertProvisionRequested(operationId);
        return new ProvisionOutcome.Accepted(operationId);
    }
}
```

This is an illustrative domain model, not a fixed API signature of Spring Cloud Open Service Broker. In a real application, use the request/response models and extension points of the exact library version to map `Completed` to a synchronous response, `Accepted` to `202` with operation, and `AsyncRequiredException` to the OSB `422 AsyncRequired` error.

### 6.1. Worker Processing Operations

The worker must claim ownership of the operation safely. You can use optimistic locking, leases, or timed distributed locks. After claiming the operation, the worker checks state and retry conditions before calling infrastructure.

```java
@Component
public class ProvisioningWorker {

    private final OperationService operationService;
    private final InfrastructureProvisioner provisioner;

    public ProvisioningWorker(
            OperationService operationService,
            InfrastructureProvisioner provisioner) {
        this.operationService = operationService;
        this.provisioner = provisioner;
    }

    public void handle(String operationId) {
        Operation operation = operationService.claim(operationId);
        if (operation == null) {
            return; // already completed or another worker holds the lease
        }

        try {
            ResourceResult result = provisioner.provision(operation.toCommand());
            operationService.markSucceeded(operationId, result);
        } catch (RetryableInfrastructureException ex) {
            operationService.scheduleRetry(operationId, ex);
        } catch (Exception ex) {
            operationService.markFailed(operationId, ex);
        }
    }
}
```

The example omits transaction, heartbeat, and lease renewal details. In practice, the worker must handle the case where the process stops after infrastructure created the resource but before the database records `SUCCEEDED`. There must be a way to look up the resource by idempotency key or external resource ID so a re-run does not create an extra resource.

### 6.2. Providing Status for `last_operation`

The service handling `last_operation` must validate the platform scope, find the right instance and operation, and map the internal state:

```java
LastOperationResponse toOsbResponse(Operation operation) {
    return switch (operation.getState()) {
        case ACCEPTED, QUEUED, RUNNING, RETRY_WAIT, COMPENSATING ->
                new LastOperationResponse("in progress", operation.getProgressMessage());
        case SUCCEEDED ->
                new LastOperationResponse("succeeded", operation.getResultMessage());
        case FAILED ->
                new LastOperationResponse("failed", operation.getErrorDescription());
    };
}
```

This snippet illustrates the mapping, not a mandatory framework model class. Never expose stack traces, SQL, tokens, or sensitive infrastructure details in the `description` returned to the platform. Technical details belong in internal logs linked by operation ID.

## 7. Idempotency, Timeouts, and Recovery

The platform may retry a request due to dropped connections, timeouts, or missed responses. The queue may also redeliver messages. Consequently, both the request handler and worker must be safe under repeated execution.

For provisioning, the broker should check the resource scope key, typically combining `platform_instance_id` and `service_instance_id`. If the instance was already provisioned with the same service, plan, and compatible parameters, the broker can return the stored state/result per OSB API rules. If the repeated request conflicts with the existing instance's data, the broker must handle it per the error contract and not create a second resource.

Several principles:

- Persist the operation and instance state before returning `202`.
- Use a unique constraint or business lock to prevent creating two competing provision operations for the same instance.
- Send an idempotency key or operation ID to infrastructure if the target API supports it.
- Save the external resource ID as soon as possible so a worker can resume or clean up after a crash.
- Distinguish transient errors such as timeouts, rate limits, and service unavailability from permanent errors such as an invalid plan or missing permissions.
- Retry with exponential backoff and jitter; enforce limits on attempt count and total duration.
- When a worker holding a lease stops, lease expiration allows another worker to take over after checking infrastructure status.
- Use compensation when part of the resource was created before a subsequent step failed; record the rollback outcome.

HTTP request timeout and operation timeout are two distinct concepts. The HTTP timeout limits only how long the platform waits for the initial response. The operation timeout limits how long the broker allows background work to run. The broker should set deadlines for each infrastructure step, overall operation duration, and cleanup policy when deadlines are exceeded.

## 8. Security and Operational Observability

A provision request may contain sensitive parameters. The broker must authenticate the caller, verify the service/plan, validate parameters, and confirm the platform instance before creating an operation. Persist only the data the worker needs; secrets should be encrypted or stored in a secret manager, never logged or placed in message payloads in plaintext.

The operation endpoint also needs ownership checks. Do not rely solely on `service_instance_id` or `operation` sent by the client; the broker must verify that the operation belongs to the exact platform instance and service instance being accessed. Even if random operation IDs are used, they are not credentials and do not replace authorization.

Useful observability fields include:

- `operation_id`, `operation_type`, `state`, and retry count.
- `platform_instance_id`, `service_instance_id`, `service_id`, `plan_id`.
- Accepted, started, and completed timestamps, and dependency wait duration.
- Normalized error code and external resource ID if non-sensitive.
- Request identity or trace context to correlate initial request logs with background workers.

Do not turn individual high-cardinality operation IDs or service instance IDs into metric labels if doing so blows up time-series cardinality. Use logs/traces for specific identifiers and aggregated metrics by operation type, state, platform type, or dependency.

## 9. Testing Synchronous and Asynchronous Flows

Tests must verify both the HTTP contract and infrastructure state:

1. Fast-completing provision returns a synchronous response and creates no running operation.
2. Slow provision with `accepts_incomplete=true` returns `202 Accepted` after operation and outbox records are durably saved.
3. Slow provision without `accepts_incomplete=true` returns `422 AsyncRequired` and leaves no orphaned resource or operation.
4. Platform polling `last_operation` receives `in progress`, `succeeded`, or `failed` matching actual status.
5. Broker returns an appropriate `Retry-After` if it wants to control polling cadence.
6. Worker receiving duplicate messages does not create duplicate resources.
7. Worker stops after infrastructure creates the resource but before recording the result; retry recognizes the existing resource and finishes safely.
8. Database commits successfully while queue is temporarily down; outbox publisher delivers the message afterward.
9. Two provision requests with the same `service_instance_id` arrive concurrently; only one flow creates the resource.
10. Polling request with the wrong platform scope cannot read another platform's operation status.
11. Permanent errors move the operation to `failed`; transient errors go through the retry policy and eventually succeed or fail by the deadline.
12. Sensitive parameters do not appear in logs, exception responses, or plaintext message queues.

## 10. Common Errors and Fixes

| Error | Consequence | Fix |
|---|---|---|
| Returning `202` before persisting the operation durably | Platform polls, but broker cannot find the job | Commit operation and outbox before responding |
| Running async when platform did not accept it | Violates OSB API contract | Return `422 AsyncRequired` when async is needed without acceptance |
| Keeping HTTP request open for long-running work | Gateway or client timeout | Switch to background operation when the platform allows it |
| Returning `202` with no worker picking up the job | Operation hangs forever in queued state | Use outbox, queue monitoring, and message retry handling |
| Storing state only in memory | State lost after restart | Use a durable operation store |
| Re-running worker creates multiple databases | Duplicate resources and extra cost | Idempotency, unique keys, and external resource lookup |
| Marking success before resource is ready | Platform uses an instance that is not yet operational | Commit `succeeded` only after readiness checks |
| No overall timeout | Operation runs indefinitely | Deadlines, retry budgets, and compensation |
| Exposing exceptions or parameters in `last_operation` | Internal information leakage | Return safe descriptions; keep details in protected logs |

## 11. Conclusion

Synchronous provisioning fits fast operations with predictable execution times. Asynchronous provisioning fits cases that must wait on infrastructure or multiple dependencies when the platform sent `accepts_incomplete=true`. With async, the broker returns `202 Accepted` after durably storing the operation, the platform tracks via `last_operation`, and workers process the queue with idempotency, retries, deadlines, and crash recovery. When integrating Spring Cloud Service Broker, separate the request adapter, operation store, and worker; map internal states to the three OSB states `in progress`, `succeeded`, and `failed`; and ensure every request is processed within the proper platform and service instance scope.
