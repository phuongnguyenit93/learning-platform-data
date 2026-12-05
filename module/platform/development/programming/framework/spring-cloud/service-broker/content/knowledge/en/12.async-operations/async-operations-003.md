# HTTP 202 Response, the operation Field, and Task Identification

In the **SPRING_CLOUD_SERVICE_BROKER** module, a service broker performs lifecycle operations according to the Open Service Broker API (OSB API): provisioning service instances, updating configurations or plans, and deprovisioning resources. These operations can take a long time because the broker has to call provider APIs, wait for databases to initialize, configure networking, run migrations, or verify that resources are ready. When an operation cannot finish within a single HTTP request, the broker can use the OSB API's asynchronous mechanism.

This mechanism has three components that must be understood together:

- **HTTP 202 Accepted** indicates that the broker has accepted the request for further processing; it does not mean the operation has completed.
- **The operation field** in the response provides an identifier for the platform to reference the ongoing execution.
- **The last_operation endpoint** allows the platform to query the status of that operation until it reaches a terminal state.

The operation identifier is the bridge between the initial request and subsequent polling calls. If the broker returns 202 without persisting state durably, cannot identify which operation is running, or cannot recover after a restart, the platform will not know whether the resource was created. Therefore, the response, operation record, worker, and query endpoint designs must be consistent.

## 1. Why is an asynchronous response needed?

A provision request can trigger multiple steps:

1. Validate the service offering, plan, context, and tenant permissions.
2. Reserve quota or capacity.
3. Call the provider to create a database or service cluster.
4. Wait for the provider to finish initialization.
5. Create users, databases, firewall rules, or endpoints.
6. Persist resource metadata and update instance state.
7. Verify that the resource is ready for use.

If the entire workflow runs within a single HTTP request, the connection may be held open for a long time, time out at a gateway or platform, and the client may resend the request even though processing on the broker side is still continuing. This is especially risky when the provider has already created the resource before the broker receives the response.

The OSB API allows the broker to accept the request and continue processing in the background. The platform receives an early response and then queries status via last operation. The broker may use a queue, worker, scheduler, or internal orchestration mechanism; the platform only needs to observe the HTTP contract specified by the OSB API.

A typical example is creating a PostgreSQL instance on a cloud provider. The broker receives the request, saves the operation, enqueues a job, and returns 202. The worker calls the provider. While waiting, the platform polls last operation. Once the database is ready and metadata is fully persisted, the broker returns the succeeded state.

## 2. Distinguishing 202 Accepted from a completed result

HTTP 202 means the server has accepted the request for processing, though processing may not yet be complete. In the OSB API, this response is used when the broker executes an asynchronous operation permitted by the platform.

| Response | Meaning | Platform's next action |
|---|---|---|
| Synchronous success response | Operation completed per the endpoint contract | Continue workflow, such as providing bindings or updating state |
| **202 Accepted** | Broker received the operation and is processing it | Poll the last operation endpoint |
| Error response | Request was not accepted or could not be processed | Handle error by status code and error body; do not assume a successful operation |

Do not return 202 just because a request was written to the database or pushed to a queue if the broker has not guaranteed it can track and continue the work. Before sending the response, the broker needs a persistent operation record and a mechanism ensuring a worker will receive the job.

Nor should 202 be treated as proof that the provider created the resource. At the time 202 is returned, the operation may only be in accepted or queued state. The platform must wait for a terminal state from last operation.

## 3. Platform permits asynchrony via accepts_incomplete

In OSB operations that support asynchronous completion, the platform sends the **accepts_incomplete=true** query parameter to tell the broker it accepts an asynchronous workflow.

Provision example:

~~~http
PUT /v2/service_instances/instance-7f3a?accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

Update example:

~~~http
PATCH /v2/service_instances/instance-7f3a?accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

Deprovision example:

~~~http
DELETE /v2/service_instances/instance-7f3a?accepts_incomplete=true
X-Broker-API-Version: 2.17
~~~

The broker must treat this as part of the request contract. If an operation requires asynchronous processing but the platform did not send the acceptance signal, the broker must return an appropriate error per the OSB API instead of silently returning 202. The error is typically represented by code **AsyncRequired** with HTTP 422 Unprocessable Entity per protocol rules.

Conversely, when the platform sends **accepts_incomplete=true**, the broker may still complete synchronously if the operation finishes quickly. This parameter allows the broker to use async when needed; it does not force every request to return 202.

Lifecycle operations typically handled through this mechanism include provision, update, and deprovision. Do not apply the same mechanism automatically to binding or unbinding if the OSB API version and endpoint contract do not allow it.

## 4. The 202 response and the operation field

An asynchronous response can look like:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "op-7f3a-provision-001"
}
~~~

The **operation** value is an identifier generated by the broker for the platform to reference the running operation. It is not the HTTP action name, not the service instance ID, and not necessarily the queue message ID.

In the OSB API, the operation field can be used to distinguish a specific operation when the platform queries last operation. The broker must follow the rules of the API version it supports; if the response does not provide operation, the platform may query last operation without an operation value. Omitting this field is only appropriate when the broker can uniquely identify the operation to return according to protocol rules and its sequential execution design.

Several principles when generating an operation token:

- The identifier must remain stable throughout the operation's lifecycle.
- The platform must be able to send that exact value back in the operation query parameter.
- The token should not contain passwords, credentials, access tokens, or sensitive data.
- Do not embed internal provider details that the platform does not need to know.
- Do not reuse one token for two different operations.
- The token must be tied to the right service instance and operation type.
- The broker must store the mapping between the external operation token and the internal operation record.

You can use a UUID or a random opaque code. If using sequential internal IDs, consider the risk of leaking information about resource counts or ordering. An operation token is not an authentication mechanism; endpoints must still be protected and callers must still be authorized.

## 5. Operation vs. instance ID, job ID, and correlation ID

A system can have multiple kinds of identifiers. Mixing them up easily leads to wrong queries or leaking implementation details.

| Identifier | Represents | Scope and lifecycle |
|---|---|---|
| **service instance ID** | Service resource as identified by the platform | Exists for the service instance's lifecycle |
| **binding ID** | A binding relationship between an instance and a consumer | Exists for the binding's lifecycle |
| **operation** | A single tracked provision, update, or deprovision run | Exists for that execution's lifecycle |
| **internal job ID** | Work item in a queue or worker framework | Depends on the background processing system |
| **provider resource ID** | Actual resource at the provider | Exists for the provider resource's lifecycle |
| **correlation ID** | Group of logs/traces for a request or processing chain | Used for observability and diagnostics |

The service instance ID answers "which resource is being managed?". The operation answers "which change to that resource is being tracked?". The internal job ID serves the worker; the correlation ID links logs and traces. These values can be linked in the database without needing to share the same string.

For example, an instance may be provisioned once, updated many times, and deprovisioned once. Each asynchronous execution has its own operation token, while the service instance ID stays unchanged. If the broker uses the instance ID as the operation token, two consecutive updates cannot be cleanly distinguished when the platform polls.

## 6. How does the platform use the operation field?

After receiving a 202 response, the platform extracts the operation value and passes it in the query parameter of the last operation endpoint.

~~~http
GET /v2/service_instances/instance-7f3a/last_operation?operation=op-7f3a-provision-001
X-Broker-API-Version: 2.17
~~~

If the broker did not provide an operation token in the response, the platform may call the endpoint without the operation query parameter per OSB API rules. In that case, the broker must have an unambiguous way to determine the current operation, usually by allowing only one active operation per instance at a time.

The last operation endpoint returns the current status of the operation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "state": "in progress",
  "description": "Database is being initialized."
}
~~~

Common OSB API states:

| State | Meaning | What the platform should do |
|---|---|---|
| **in progress** | Operation is still running or awaiting the next step | Continue polling per platform policy |
| **succeeded** | Operation completed successfully | Continue workflow |
| **failed** | Operation ended with an error | Surface or handle the error; do not proceed as successful |

The description field can provide safe-level progress or error information. It should not return stack traces, SQL, management endpoints, credentials, or raw provider responses. The platform needs to know whether the operation is running, succeeded, or failed; it does not need to know the broker's full queue structure or internal APIs.

## 7. End-to-end flow from request to terminal state

The diagram below illustrates asynchronous provisioning:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Spring Cloud Broker
    participant DB as Operation Store
    participant Q as Queue / Outbox
    participant W as Worker
    participant R as Resource Provider

    P->>B: PUT service_instances?accepts_incomplete=true
    B->>B: Authenticate, validate, and authorize
    B->>DB: Create operation record
    B->>Q: Write ProvisionRequested
    B-->>P: 202 Accepted + operation token
    P->>B: GET last_operation?operation=token
    B->>DB: Read operation state
    DB-->>B: in progress
    B-->>P: 200 OK, state=in progress
    Q->>W: Deliver provision job
    W->>R: Create database
    R-->>W: Resource ready
    W->>DB: Save provider ID and succeeded
    P->>B: GET last_operation?operation=token
    B->>DB: Read operation state
    DB-->>B: succeeded
    B-->>P: 200 OK, state=succeeded
~~~

Key points:

1. The broker authenticates and validates the request before creating an operation.
2. The operation record must be durably persisted before returning 202.
3. Saving the operation and dispatching the job must avoid a message-loss gap.
4. The worker performs side effects at the provider.
5. The provider result and operation state must be saved before reporting succeeded.
6. Last operation reads saved state rather than guessing from whether a worker is still running.
7. The platform may call last operation many times; read calls must not mutate operation state.

## 8. What should an operation record store?

The broker must persist enough data to answer last operation after a process restart, worker host change, or queue message redelivery.

An illustrative record model:

| Field | Purpose |
|---|---|
| **operation_token** | Opaque value returned in the operation field |
| **instance_id** | Associated service instance |
| **operation_type** | Provision, update, or deprovision |
| **state** | Current internal state |
| **description** | Sanitized progress information |
| **request_fingerprint** | Detects retry requests or conflicting payloads |
| **provider_resource_id** | Resource ID at the provider if available |
| **attempt_count** | Number of worker execution attempts |
| **next_retry_at** | Next retry timestamp if applicable |
| **correlation_id** | Links logs and traces |
| **created_at**, **updated_at** | Timestamps |
| **completed_at** | Timestamp of terminal state |
| **failure_code** | Normalized internal error code |

Not all of these fields need to be returned to the platform. This is internal data for broker recovery and operation observability. The last operation response should only contain fields defined by the OSB API, such as state and description.

The operation token should have a unique constraint in the database. You can also add a constraint on the instance ID and operation token pair to query in the proper scope. When the last operation endpoint receives a token, the broker must verify that the token belongs to the instance in the URL and that the caller is authorized to query that instance.

## 9. Avoiding lost operations between the database and queue

A common mistake is having the broker perform two separate actions:

1. Write the operation to the database.
2. Send a message to the queue.

If the database commit succeeds but sending to the queue fails, the operation gets stuck in accepted state. If sending to the queue happens first and the database rolls back, a worker may run a job that the broker has no record to track.

A transactional outbox closes this gap. The broker writes the operation and an outbox event in the same database transaction. A publisher reads the outbox and sends messages to the queue; after successful delivery, the event is marked as published.

~~~mermaid
flowchart TD
    A["Receive async request"] --> B["Database transaction"]
    B --> C["Insert operation"]
    B --> D["Insert outbox event"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Message queue"]
    G --> H["Worker"]
    H --> I["Provider adapter"]
    I --> J["Update operation"]
    J --> K["Last operation returns state"]
~~~

The outbox publisher may resend an event if it does not receive an acknowledgment. Therefore, the worker must be idempotent or use a claim/lease mechanism to prevent duplicate side effects. Queue redelivery is a normal occurrence in distributed systems.

If an outbox is not used, the broker needs an equivalent mechanism capable of recovery and reconciliation. Issuing a raw queue send after a transaction with no recovery will leave orphaned operations when the system fails.

## 10. State machine and mapping to OSB

Internal states can be more granular than the states visible to the platform.

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> WAITING_PROVIDER
    WAITING_PROVIDER --> RUNNING
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> RUNNING
    RUNNING --> COMPENSATING
    COMPENSATING --> FAILED
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

Mapping table:

| Internal state | OSB state |
|---|---|
| ACCEPTED | in progress |
| QUEUED | in progress |
| RUNNING | in progress |
| WAITING_PROVIDER | in progress |
| RETRY_WAIT | in progress |
| COMPENSATING | in progress |
| SUCCEEDED | succeeded |
| FAILED | failed |

Do not return a terminal state too early. For instance, if the worker sent the database creation command but the provider is still initializing, the operation is still in progress. When the provider returns success but the broker has not yet saved the endpoint or required metadata, the operation should not yet be succeeded either.

Terminal states should be immutable. An operation that is already succeeded must not transition back to in progress because of a late retry. If remediation is needed after success, create a new operation or a separate compensating workflow and record the relationship between them.

## 11. Operation token, retries, and idempotency

The platform may resend the original request upon timeout. The broker must recognize whether that request is a retry of the same operation or a new update request.

One strategy is to combine the service instance ID, operation type, and a fingerprint of meaningful content. The fingerprint can be computed from the service ID, plan ID, normalized parameters, and relevant context. Do not put raw secrets into fingerprint logs; if inputs contain sensitive data, use a secure hash and enforce access control.

When receiving a repeated request:

- If it has the same instance, same operation type, and same content while the operation is still running, return the existing result/operation according to idempotency rules.
- If the operation already completed, return the result matching the current state; do not create new resources.
- If the same instance receives a request with different content while the previous operation is still running, handle the conflict or serialize according to policy.
- If the provider already completed the work before the broker saved the result, query the provider by idempotency key or stable resource name before calling create again.

An operation token does not automatically make a request idempotent. The token only identifies an accepted operation. Idempotency must be enforced across the request handler, operation store, worker, and provider adapter.

## 12. Multiple operations on the same service instance

An instance may receive multiple requests over its lifecycle: provision, update, a second update, and deprovision. The broker must decide whether to allow multiple concurrent operations.

### 12.1. Single active operation

A simple design permits only one active lifecycle operation per instance. A new request arriving while the previous operation has not finished can be rejected with a conflict or queued according to policy.

The advantage is that the last operation endpoint can identify the current operation without needing a separate token in every response. The trade-off is that the broker must manage per-instance locks and must never allow two workers to process the same instance simultaneously.

### 12.2. Multiple operations with distinct identifiers

If the broker allows multiple operations to coexist or needs to distinguish finished operations from new ones, the operation field lets the platform query the exact task. Each token must map uniquely to one record and must never be reused.

When the platform sends an old token, the broker must return the status of that operation, not the status of the latest operation just because the instance ID matches. If the token does not belong to the instance in the URL or does not exist, the broker returns an appropriate error per the contract and security policy.

### 12.3. Serializing dependent changes

Even if the broker issues separate tokens, that does not mean the provider can run every operation in parallel. For instance, a plan migration and a deprovision should not run simultaneously on the same database. The broker can maintain a per-instance operation queue, check dependencies, and only start the next operation once the prior operation reaches a terminal state.

## 13. Asynchronous deprovision and record lifecycle

Deprovision is easy to mishandle because a broker might try to delete metadata immediately upon receiving DELETE. If the instance record is deleted right away, the last operation endpoint may have no data left to report status to the platform.

A safe design:

1. Mark the instance as DEPROVISIONING.
2. Create an operation record and save an outbox event.
3. Return 202 with an operation token when the platform accepts async.
4. The worker releases resources at the provider.
5. Record the provider result and update the operation to succeeded or failed.
6. Retain a tombstone or minimal metadata long enough to answer last operation for the required window.
7. Only purge metadata according to the retention policy after the workflow finishes and the platform no longer needs to query it.

If the provider deletes the resource successfully before the broker commits, reconciliation must be able to detect that the resource is already gone. If the provider rejects deletion because dependent resources remain, the operation must transition to failed with a sanitized description; do not report succeeded merely because the DELETE request was accepted.

## 14. Securing the last operation endpoint

Last operation can leak information about resources, provider names, or internal errors. The endpoint must be protected just like other lifecycle endpoints.

- Authenticate the platform client on every polling request.
- Authorize query access for the service instance in the path.
- Verify that the operation token belongs to the correct instance.
- Do not use the operation token as a bearer credential.
- Do not return raw provider responses or stack traces.
- Constrain the size and format of query parameters.
- Avoid writing tokens or sensitive data to logs unnecessarily.
- Use TLS and audit/correlation IDs to trace requests.

An operation token should be an opaque identifier. Even if the token is hard to guess, the broker must still perform authentication and authorization. Relying solely on token length to protect status allows anyone who obtains the token to query information beyond their privileges.

## 15. Mapping into Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides abstractions to handle OSB requests in a Spring application. At the service layer, the broker receives create/update/delete service instance requests, decides whether to complete synchronously or asynchronously, and returns responses using the library's models.

A design can be split into:

| Component | Responsibility |
|---|---|
| OSB service handler | Receives requests and returns corresponding responses |
| Lifecycle coordinator | Checks state, policy, and creates operations |
| Operation repository | Persists operation token, state, and metadata |
| Outbox publisher | Publishes events after transaction commit |
| Worker | Executes long-running work |
| Provider adapter | Calls provider APIs |
| Last operation service | Looks up operation and maps state to OSB response |

Illustrative pseudocode for an async response:

~~~java
public CreateServiceInstanceResponse provision(
        CreateServiceInstanceRequest request) {

    Operation operation = lifecycleCoordinator.acceptProvision(request);

    return CreateServiceInstanceResponse.builder()
        .async(true)
        .operation(operation.publicToken())
        .build();
}
~~~

This is conceptual pseudocode for the response; exact builder method names and return types must be checked against your version of Spring Cloud Open Service Broker. The key point is that the response clearly expresses an asynchronous operation and a durably persisted token.

The last operation handler can take the conceptual form:

~~~java
public GetLastServiceOperationResponse lastOperation(
        LastOperationRequest request) {

    Operation operation = operationRepository.requireForInstance(
        request.getServiceInstanceId(),
        request.getOperation()
    );

    return GetLastServiceOperationResponse.builder()
        .state(mapToOsbState(operation.state()))
        .description(safeDescription(operation))
        .build();
}
~~~

If your library version uses different request/response names or getters, use the matching models. Do not define a parallel custom HTTP endpoint when the library already provides an extension point for last operation.

### 15.1. Saving operation and outbox in a transaction

An application service can save the operation alongside an outbox event:

~~~java
@Transactional
public Operation acceptProvision(ProvisionCommand command) {
    Operation operation = operationRepository
        .findByRequestFingerprint(command.fingerprint())
        .orElseGet(() -> operationRepository.createAccepted(command));

    outboxRepository.appendIfAbsent(
        operation.getId(),
        new ProvisionRequested(operation.getId(), command.instanceId())
    );

    return operation;
}
~~~

The transaction guarantees the operation and event are recorded together. The worker does not execute directly inside the request transaction; it reads the event, calls the provider, and updates the result in a separate transaction. The repository needs a unique constraint or guard against duplicate creation when two retry requests arrive concurrently.

### 15.2. Worker updating the operation

The worker can execute in the following sequence:

1. Claim the job using a lease or appropriate locking mechanism.
2. Read the operation and check its current state.
3. Call the provider adapter with a stable idempotency key.
4. Save the provider resource ID and result.
5. Update the operation to succeeded or a retry/failed state.
6. Acknowledge the message after the state has been committed.

Do not hold a database transaction open for the entire duration of waiting on the provider. Timeouts, retries, and network errors must be classified. If the provider supports querying status by request ID, use it to recover after the broker loses a response.

## 16. Polling and performance

The platform decides the polling schedule according to its integration and operational rules. The broker should keep the last operation endpoint lightweight, reading only the required status data from the operation store.

Key principles:

- Index by instance ID and operation token.
- Avoid calling the provider on every poll; provider status should be synchronized into the store by the worker.
- Produce no side effects in GET last operation.
- Return the same state when nothing has changed.
- Keep responses small and avoid unnecessary multi-table joins.
- Emit metrics on in-progress operation counts, operation age, and failure rate.
- Alert when an operation exceeds expected duration or receives no worker updates.
- Apply a retention policy to clean up old operations once queries are no longer needed.

Do not assume every platform uses the same polling interval. The broker must tolerate repeated GET requests and avoid turning the status endpoint into a heavy load amplifier against the provider.

## 17. Testing the 202 and operation contract

Tests must verify both the initial response and subsequent queries.

| Test category | Cases to verify |
|---|---|
| Async handshake | With accepts_incomplete=true, broker can return 202 |
| AsyncRequired | Operation needs async but platform does not consent, returns error per OSB |
| Response body | Operation token is returned accurately and stably |
| Token mapping | Token maps to the right instance and operation |
| Polling | Last operation returns in progress, succeeded, and failed at the right times |
| Old token | Polling an old token returns the old operation, not confused with a newer one |
| Wrong token | Token not belonging to the instance is rejected |
| Retry request | Repeated request does not create duplicate operation or resource |
| Worker redelivery | Redelivered message does not cause duplicate side effects |
| Crash recovery | Restarting broker/worker still resumes the operation |
| Outbox | No event lost between database commit and queue send |
| Deprovision | Instance metadata remains sufficient to poll during deletion |
| Security | Cannot query another tenant's operation |
| Polling load | GET last operation does not call the provider on every poll |

A typical integration test scenario:

1. Send provision with accepts_incomplete=true.
2. Verify HTTP 202 and read the operation token.
3. Call last operation with that token; initially receive in progress.
4. Let the worker finish processing the job.
5. Call last operation again; receive succeeded.
6. Resend the provision request with the same instance ID and same payload.
7. Verify the broker does not create a second database and returns the result per idempotency rules.
8. Restart the worker mid-way through another operation and verify the operation can still recover.

## 18. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating 202 as completion | Platform continues workflow before resource is ready | Only terminal states confirm completion |
| Returning 202 before saving operation | Platform cannot poll or broker loses state on restart | Persist operation before responding |
| Using instance ID as operation token | Cannot distinguish multiple updates | Generate a separate token per operation |
| Using queue message ID as public token | Leaks internal details and couples to queue | Map opaque token to internal job |
| Creating operation without durable job dispatch | Operation gets stuck in accepted | Transactional outbox or equivalent mechanism |
| Missing idempotency in worker | Redelivered message creates duplicate resources | Provider idempotency and reconciliation |
| Polling calls provider directly | Increases load, latency, and dependency failures | Poll state store updated by worker |
| Deleting instance record immediately on deprovision | Last operation has no data left to return | Keep tombstone/operation metadata |
| Allowing concurrent migrations on an instance | Conflicts and corrupted state | Serialize operations per instance |
| Using operation token instead of auth | Token leakage enables unauthorized queries | Authenticate and authorize every request |

## 19. Implementation checklist

Before releasing asynchronous operations, confirm:

- [ ] Endpoints support async per the OSB API version.
- [ ] Platform sends accepts_incomplete=true when consenting to asynchronous processing.
- [ ] Broker returns 202 only after the operation is durably recorded and resumable.
- [ ] Response operation token is opaque, stable, and contains no secrets.
- [ ] Token maps uniquely to the instance and operation record.
- [ ] Last operation accepts and processes the operation query per specification.
- [ ] Without an operation token, the broker can still uniquely identify the operation per policy.
- [ ] Internal states map accurately to in progress, succeeded, or failed.
- [ ] Terminal states cannot be altered by retries or late workers.
- [ ] Database operation and outbox event are written consistently.
- [ ] Worker implements retries, timeouts, lease/claim, and duplicate message handling.
- [ ] Provider side effects have idempotency or lookup/reconciliation mechanisms.
- [ ] Deprovision retains enough metadata for the platform to poll until terminal state.
- [ ] Last operation produces no side effects and does not call the provider on every poll.
- [ ] Polling endpoint is authenticated, authorized, and does not expose sensitive data.
- [ ] Metrics, alerts, and tests exist for stuck operations, failures, retries, and recovery.

When HTTP 202, the operation field, and the last operation endpoint are designed as a unified contract, the platform can track a long-running task without holding the initial request open. The broker retains control over state and recovery through the operation store, outbox, worker, and provider adapter. This is the foundation for Spring Cloud Service Broker to perform reliable provisioning, updates, and deprovisioning in distributed environments.
