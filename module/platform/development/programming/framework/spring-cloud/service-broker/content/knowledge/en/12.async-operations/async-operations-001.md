# Why Long-Running Infrastructure Tasks Need an Asynchronous Protocol

A service broker often has to control external systems to create, modify, or deprovision resources. A database may take several minutes to initialize; a volume may have to wait for a storage controller; a Kubernetes cluster may need to pull images, schedule pods, and check readiness; a resize or data migration operation can take even longer. If the broker holds an HTTP request open until all work completes, the request can exceed the timeout of the platform, proxy, or load balancer. The platform then does not know whether the resource was created and may resend the request.

The Open Service Broker API (OSB API) defines an asynchronous mechanism for lifecycle operations that can take a long time. The platform indicates in advance that it accepts asynchronous processing with `accepts_incomplete=true`. The broker records the operation, returns `202 Accepted` along with operation information when needed, performs the work in a worker, and provides a `last_operation` endpoint for the platform to query status. This mechanism allows the HTTP request to finish early while infrastructure work continues under control.

With `SPRING_CLOUD_SERVICE_BROKER`, asynchrony is part of the contract between the platform and the broker. It requires persistent state, an operation ID, retry handling, idempotency, and recovery capability after process termination. Simply offloading work to a background thread and returning `202` is not enough.

## 1. Why do infrastructure operations not complete quickly?

A broker operation is usually a sequence of multiple steps, where each step may depend on a different system:

- **Database provisioning:** creating an instance, attaching storage, configuring networking, starting the database engine, creating users, and waiting for health checks.
- **Volume provisioning:** calling the storage API, waiting for the controller to create the volume, attaching the volume to a node, and confirming the device is ready.
- **Service cluster creation:** creating control resources, waiting for the scheduler to allocate nodes, pulling images, starting workloads, and waiting for readiness.
- **Configuration changes:** increasing capacity, creating replicas, migrating data, or applying configuration that may require a restart.
- **Resource deprovisioning:** deleting workloads, detaching volumes, releasing IPs, deleting databases, and confirming the resources no longer exist.

Completion time depends on system load, provider queues, quotas, deployment regions, and network state. A broker cannot assume an operation will always finish in a few seconds just because a test in a development environment was fast.

An illustrative database provisioning flow:

```mermaid
flowchart TD
    A[Platform sends provision request] --> B[Broker authenticates and validates plan]
    B --> C[Reserve quota and save instance]
    C --> D[Send resource creation request to provider]
    D --> E[Provider creates storage and database]
    E --> F[Wait for endpoint and health check]
    F --> G[Create accounts and configure permissions]
    G --> H[Save endpoint, credentials, and ready state]
```

If the broker waits for this entire chain within a single HTTP request, response time is governed by the slowest step and any client retry can duplicate the work.

## 2. Limitations of the synchronous HTTP model

In the synchronous model, the platform sends a request and waits for the broker to return the final result over the same HTTP connection. This approach works when the operation is fast, has predictable execution time, and the provider can confirm the result immediately.

For long-running tasks, there are several risks:

1. **Multi-layer timeouts:** the HTTP client, API gateway, reverse proxy, load balancer, or platform may close the connection before the provider finishes.
2. **Indeterminate outcome:** the broker may have already sent the resource creation command, but the connection drops before the response reaches the platform.
3. **Retries causing duplicate side effects:** the platform does not know whether the previous call succeeded and resends the request; if the broker is not idempotent, two databases or two volumes may be created.
4. **Occupied processing resources:** long requests hold connections, request contexts, and processing resources while waiting on I/O.
5. **Difficult crash recovery:** if the broker process stops mid-flight, the HTTP connection is lost and job state may have no reliable place of persistence.

Increasing timeouts can help some operations finish, but it does not solve unbounded execution time, process crashes, or platform request retries. Therefore, synchronous execution should be reserved for operations that can finish quickly and have deterministic results within a reasonable time limit.

| Criterion | Synchronous | Asynchronous per OSB API |
|---|---|---|
| HTTP request | Remains open until final result | Ends after the broker accepts the operation |
| Initial result | Final success or failure | `202 Accepted` when work is processed in the background |
| Progress tracking | No operation polling needed once completed | Platform calls `last_operation` |
| Best suited for | Short, predictable operations | Long-running resource creation, updates, or deprovisioning |
| Operational requirements | Handle request and error in one pass | Persistent operation storage, worker, retry, and reconciliation |

## 3. Asynchrony is a protocol contract, not just background execution

The OSB API specifies how the platform and broker negotiate asynchronous processing. For provision, update, and deprovision operations, the platform can send the `accepts_incomplete=true` query parameter to indicate that it accepts an operation completing after the initial HTTP response.

Example instance creation request:

```http
PUT /v2/service_instances/db-100?service_id=postgres-service&plan_id=standard&accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Content-Type: application/json
X-Broker-API-Version: 2.17
```

Example instance update request:

```http
PUT /v2/service_instances/db-100?service_id=postgres-service&plan_id=production&accepts_incomplete=true HTTP/1.1
Host: broker.example.com
Content-Type: application/json
X-Broker-API-Version: 2.17
```

`accepts_incomplete` is a query parameter of the request. It is not a header and not a field in the JSON body. This value represents the platform's ability to accept an asynchronous operation for that call.

The broker should only return an asynchronous response when both sides agree: the request allows async and the broker actually supports the corresponding operation flow. If an operation must run asynchronously but the request does not accept async, the OSB API specifies that the broker returns `422 Unprocessable Entity` with error code `AsyncRequired`. If the platform requests async but the broker does not support it, the broker returns `422 Unprocessable Entity` with code `AsyncNotSupported` per the API contract.

Bind and unbind operations are normally handled according to the synchronous contract of the OSB API; do not assume every broker endpoint can use `accepts_incomplete`. Verify the exact rules for each operation in the implemented API version.

## 4. What does `202 Accepted` mean?

HTTP `202 Accepted` indicates that the broker has accepted the request for processing, but the work is not necessarily finished yet. It does not mean the database is ready, the volume is attached, or the new configuration is in effect.

When returning `202`, the broker must ensure:

- The request has passed all input and policy validations that can be performed before acceptance.
- The instance and operation are persisted in durable storage.
- The operation has an identifier so the platform can query it when needed.
- The work is handed off to a recoverable execution mechanism, such as a queue or transactional outbox.
- The worker has enough data to proceed without depending on the completed HTTP request.

Example asynchronous response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "operation": "provision-2026-000184"
}
```

The `operation` field is the operation identifier managed by the broker. It is an opaque value to the platform: the platform stores it and sends it back when polling without needing to understand its internal structure. The OSB API allows omitting this field in appropriate cases, but when the broker may have multiple operations that need to be distinguished on the same instance, returning an operation ID is necessary to query the exact job.

The broker must not return `202` and only then try to save the operation. If the queue is unavailable or the database cannot record the operation, the broker cannot guarantee it has accepted the work and must return an appropriate error.

## 5. The `last_operation` endpoint and the polling mechanism

After a `202` response, the platform needs to know whether the operation is still running, succeeded, or failed. The OSB API provides the `last_operation` endpoint to query the status of an operation on a service instance.

Example:

```http
GET /v2/service_instances/db-100/last_operation?service_id=postgres-service&plan_id=standard&operation=provision-2026-000184 HTTP/1.1
Host: broker.example.com
X-Broker-API-Version: 2.17
```

The broker returns the operation status:

```json
{
  "state": "in progress",
  "description": "Creating database and waiting for health check"
}
```

When completed successfully:

```json
{
  "state": "succeeded",
  "description": "Database is ready"
}
```

When failed:

```json
{
  "state": "failed",
  "description": "Provider rejected provisioning because region quota is exhausted"
}
```

The standard states commonly used are `in progress`, `succeeded`, and `failed`. `description` provides additional information to help the platform or operators understand progress; it should not contain tokens, passwords, sensitive internal endpoints, or stack traces.

The platform actively polls the endpoint on its own schedule. The broker should return status quickly from stored data and must not re-trigger the task on each GET request. Polling only reads status; it is not a signal asking the worker to run again.

## 6. Why are operation IDs and persistent state needed?

An operation ID links the initial response with subsequent queries. It helps distinguish two consecutive updates on the same instance and supports handling cases where the platform resends a request.

An operation record can store the following information:

| Field | Purpose |
|---|---|
| `operationId` | Unique identifier of the operation |
| `instanceId` | Service instance being modified |
| `operationType` | `PROVISION`, `UPDATE`, or `DEPROVISION` |
| `status` | Current processing state |
| `requestFingerprint` | Detects duplicate or conflicting requests |
| `targetConfiguration` | Normalized target configuration snapshot |
| `providerOperationId` | Provider-side task identifier, if any |
| `attemptCount` | Number of worker processing attempts |
| `createdAt`, `updatedAt` | Creation and update timestamps |
| `lastErrorCode`, `lastErrorSummary` | Sanitized error details for diagnostics |

If state only lives in the memory of a single JVM, the broker will lose that information when a pod restarts or a node is replaced. The platform still holds the operation ID and keeps polling, yet the broker cannot answer. Therefore, operation state must be persisted durably in a database or suitable data store.

## 7. Asynchronous operation lifecycle

An operation can transition through states as follows:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED: request is valid and recorded
    ACCEPTED --> QUEUED: job is durably published
    QUEUED --> IN_PROGRESS: worker picks up job
    IN_PROGRESS --> SUCCEEDED: provider confirms completion
    IN_PROGRESS --> RETRY_WAIT: transient error
    RETRY_WAIT --> QUEUED: retry time reached
    IN_PROGRESS --> FAILED: terminal error
    IN_PROGRESS --> RECONCILING: provider outcome unknown
    RECONCILING --> SUCCEEDED: resource found in target state
    RECONCILING --> QUEUED: safe to continue
    RECONCILING --> FAILED: unrecoverable
```

This is an illustrative internal state machine. When returning `last_operation`, the broker maps internal states to the values defined by the OSB API. For example, `ACCEPTED`, `QUEUED`, `IN_PROGRESS`, `RETRY_WAIT`, and `RECONCILING` can be exposed as `in progress`; terminal states are `succeeded` or `failed`.

Do not transition an operation to `succeeded` merely because the worker sent a request to the provider. Confirmation that the resource has reached the desired state is required. If the provider returns its own task ID and operates with eventual consistency, the broker must store that ID and poll progress until the final result is confirmed.

## 8. Asynchronous processing architecture in a Spring service broker

A common architecture divides into an HTTP/OSB layer, application service, operation store, outbox/queue, worker, and provider adapter:

```mermaid
flowchart LR
    P[OSB Platform] -->|Request accepts_incomplete=true| H[Spring Cloud Open Service Broker]
    H --> A[Application Service]
    A --> DB[(Instance and Operation DB)]
    A --> O[(Transactional Outbox)]
    O --> Q[Message Queue]
    Q --> W[Worker]
    W --> X[Provider Adapter]
    X --> R[Infrastructure Resource]
    W --> DB
    P -->|GET last_operation| H
    H --> DB
```

Responsibilities of each part:

- **Spring Cloud Open Service Broker:** receives OSB API requests, routes requests to `ServiceInstanceService`, and serializes responses according to the protocol.
- **Application service:** validates instances/plans, normalizes parameters, checks quotas, and decides synchronous vs. asynchronous execution.
- **Operation store:** stores operation ID, status, request snapshot, and recovery metadata.
- **Outbox/queue:** guarantees work is delivered to the worker after state has been recorded.
- **Worker:** executes or tracks provider tasks, performs bounded retries, and updates operation state.
- **Provider adapter:** communicates with Cloud APIs, Kubernetes API, database services, or storage systems.

These components can live in a single Spring Boot application initially. What matters is designing clear boundaries of responsibility and data so workers can scale out or queues can be separated as load grows.

## 9. Why can't we just use `Mono` or `@Async` and return a response?

Spring Cloud Open Service Broker can use reactive APIs—for instance, handlers returning `Mono<Response>`. Reactor helps handle asynchronous I/O at the programming level and avoids blocking threads in certain flows. However, that alone does not create an asynchronous operation under the OSB API.

If a `Mono` only completes after the provider finishes creating the database, the HTTP request still waits for that operation's result. The connection can time out just like in the synchronous model. Similarly, `@Async` only offloads work to an executor; if the broker does not persist operation state and does not have a polling endpoint, the platform has no way to know whether the work succeeded or failed.

| Concept | What does it solve? | Does it replace OSB async? |
|---|---|---|
| Reactor `Mono`/`Flux` | Reactive data stream and I/O handling | No |
| `@Async` or executor | Running a method on another thread | No |
| Message queue | Handing off work across processes | Insufficient without operation state and polling |
| Async OSB API | Contract for accepting operations, returning `202`, and polling `last_operation` | Yes, this is the protocol mechanism to implement |

Reactor, executors, or queues can be used inside the broker, but they must be combined with persistent operation records and the OSB API polling protocol.

## 10. Transactional outbox prevents lost work

A common mistake is writing the operation to the database and then sending a message to the queue in two independent operations:

1. The database commits the operation successfully.
2. The process stops before sending the message.

In that case, the operation remains in `ACCEPTED` with no worker aware to process it. Conversely, if a message is sent but the transaction saving the operation rolls back, a worker may receive a job with no matching record.

The transactional outbox solves this gap by writing both the operation and the outbox event in the same database transaction. A publisher reads unsent outbox entries, dispatches messages to the queue, and then marks them as sent. If the publisher stops after sending but before marking, the message may be redelivered; the worker must still be idempotent.

Recording flow:

```java
@Transactional
public AcceptedOperation accept(UpdateCommand command) {
    Operation operation = operationRepository.save(
            Operation.accepted(command.operationId(), command.instanceId()));

    outboxRepository.save(OutboxEvent.forOperation(operation.getId()));

    return AcceptedOperation.from(operation);
}
```

This is illustrative code at the application layer. The transaction must encompass both records in the same database. The publisher and worker are separate components that handle possible duplicate delivery and update state by operation ID.

## 11. Retries, idempotency, and indeterminate outcomes

A provider call may time out after the provider has already applied the change but before the broker receives the response. The broker cannot conclude that the command failed solely from a timeout. Resending a resource creation command when the provider does not support idempotency can create duplicate resources.

Principles to apply:

- Generate stable operation IDs and store a request fingerprint.
- Use the provider's idempotency key if the API supports it.
- If there is no idempotency key, read provider state before resending a command with an unknown outcome.
- Retry transient errors with bounded attempts, backoff, and jitter.
- Do not retry business errors indefinitely, such as exhausted quota or unsupported plans.
- Store the attempt count and last error so operators can diagnose issues.
- Ensure multiple workers do not execute the same operation concurrently.

Example error classification:

| Error | Handling strategy |
|---|---|
| Timeout or transient connection error | Reconcile provider state, then perform bounded retry |
| HTTP 429 from provider | Respect retry headers, backoff, and rate limits |
| Provider 5xx | Controlled retry after assessing whether the command may have executed |
| Quota or policy rejected | Mark failed; do not auto-retry unless conditions change |
| Invalid parameters | Reject request before accepting the operation |
| Indeterminate outcome | Transition to `RECONCILING`, query provider before deciding |

## 12. Polling must be efficient and bounded

The platform may poll `last_operation` many times while an operation is running. This endpoint should read from the operation store or an updated read model, without calling the provider or executing heavy work on every poll.

The broker needs to:

- Return fast, consistent results for the same operation ID.
- Only return a terminal state after the outcome is confirmed.
- Ensure the operation ID belongs to the right instance and service.
- Prevent disclosing another tenant's operation if an ID is known or guessed.
- Retain state long enough for the platform to retrieve the final result after interruptions.
- Have a retention/cleanup policy for old operations without deleting them prematurely.

The platform determines the polling cadence. The broker should provide a lightweight endpoint that supports concurrent load and applies reasonable rate limiting so polling does not impact workers. If the platform or infrastructure supports backoff mechanisms, the broker should respect protocol- and platform-supported directives.

## 13. Platform and user experience

Asynchrony changes how users perceive operations. Instead of waiting on a spinning screen until a timeout occurs, the platform can display creating, updating, or deprovisioning states, and then update once polling receives a terminal status.

An experience flow:

1. The user selects a plan and submits a database creation request.
2. The platform sends a request with `accepts_incomplete=true`.
3. The broker returns `202 Accepted` and an operation ID.
4. The platform reports that the request has been accepted and displays `in progress`.
5. The platform polls `last_operation` on schedule.
6. Upon receiving `succeeded`, the platform shows the instance as ready; upon receiving `failed`, it displays an actionable message.

`202 Accepted` should be interpreted as "accepted for processing," not "service is ready." If the platform displays success immediately upon receiving `202`, users might try connecting to an endpoint that does not exist yet.

## 14. Cloud Foundry and Kubernetes integration

Cloud Foundry and OSB API-compatible platforms can send `accepts_incomplete=true` when executing operations that support async. The broker should adhere to the protocol contract rather than depending on internal platform details.

With Kubernetes, a service broker can be deployed inside the cluster and call the Kubernetes API to create custom resources, StatefulSets, Services, PVCs, or other resources. Creating a Kubernetes object may return quickly, but the controller takes time to reconcile and the workload takes time to become ready. The broker can treat resource/controller status as part of the operation and only mark `succeeded` when policy-defined readiness conditions are met.

With Cloud Foundry, the broker can call external management services or control planes to provision resources. Whether the provider is Kubernetes, a cloud database, or an internal system, the broker still needs consistent operation IDs and a `last_operation` endpoint per the OSB API.

Operation state should not live only inside a broker pod. Kubernetes can replace pods during rollouts or rescheduling; a new worker must be able to resume operations from the database/queue. Likewise, scaling to multiple replicas requires locking or a job-claiming mechanism to prevent duplicate processing.

## 15. Security in asynchronous flows

The initial HTTP request may have been authenticated, but the worker runs later in a different process. Therefore, data stored for the worker must have clear provenance and access control.

- Store tenant, instance, and actor from authenticated sources; never derive identity from untrusted parameters.
- Only workers/service accounts with necessary permissions may read operations and call providers.
- Encrypt or protect credentials/provider tokens in storage; avoid putting secrets into message bodies when unnecessary.
- Verify instance ownership when the platform queries `last_operation`.
- Do not let a guessable operation ID serve as the sole authorization mechanism.
- Emit audit events for acceptance, retries, state transitions, and administrative actions.
- Mask sensitive data in logs and operation `description`.

The queue and operation database are also security surfaces. Apply authorization, transport encryption, retention management, and per-tenant access control if multiple brokers or organizations share infrastructure.

## 16. Testing and observing operations

Asynchronous testing must verify the full lifecycle, not just the `202` response.

| Test category | What to verify |
|---|---|
| Async negotiation | `accepts_incomplete` is read properly; `AsyncRequired` and `AsyncNotSupported` conform to contract |
| Acceptance | Operation and job are durably persisted before the `202` response |
| Polling | `last_operation` accurately returns `in progress`, `succeeded`, `failed` |
| Restart | Worker/pod stops mid-flight yet the operation can resume |
| Retry | Duplicate message delivery does not cause duplicate side effects |
| Provider timeout | Broker reconciles before resending a command with an unknown outcome |
| Concurrency | Two workers do not process the same operation or instance in violation of policy |
| Terminal failure | Failure is persisted and returned to the platform, never stuck forever in `in progress` |
| Security | Another tenant cannot read operations or sensitive data |

Useful operational metrics:

- Operation count by type and status.
- Duration from `ACCEPTED` to terminal state.
- Number of operations stuck in `IN_PROGRESS` beyond a time threshold.
- Retry counts, timeouts, and provider errors by error code.
- Outbox publisher and queue consumer lag.
- Number of operations requiring reconciliation or stuck.
- Success/failure rate by plan and provider.

Logs should include `operationId`, `instanceId`, `providerOperationId`, and correlation ID to trace across the HTTP request, worker, and provider. Do not log tokens or credentials. Alerts should be configured for overdue operations, queue backlogs, and spikes in provider errors.

## 17. Sequence for implementing async in a service broker

When building async operations in Spring Cloud Open Service Broker, you can follow this sequence:

1. Identify which operations can be long-running and which must complete synchronously per the OSB API.
2. Clearly advertise async capability and inspect the `accepts_incomplete` query parameter.
3. Design operation IDs, the state machine, and a durable operation storage schema.
4. Build an application service to validate requests, persist desired state, and create operations.
5. Use a transactional outbox or durable delivery mechanism to dispatch jobs.
6. Build workers and provider adapters with timeouts, idempotency, retries, and reconciliation.
7. Implement `last_operation` to read operation status per the OSB API contract.
8. Ensure operations and jobs can resume after restarts, rollouts, or replica scaling.
9. Test timeouts, duplicate delivery, provider outages, conflicts, and terminal failures.
10. Set up metrics, logs, alerts, and retention for completed operations.

The asynchronous protocol lets the platform receive an early response and track infrastructure work via operation state. Its value lies in the entire recoverable lifecycle: the broker confirms acceptance, the worker executes under control, state is persisted durably, and the platform can query the final result without keeping an HTTP connection open throughout resource provisioning.
