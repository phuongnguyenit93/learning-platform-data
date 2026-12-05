# Distinguishing Application-Level Reactive Mono from OSB API Asynchrony

In Spring Cloud Open Service Broker, handlers commonly use Reactor Mono to represent processing results reactively. Mono lets an application perform non-blocking I/O and return a result that becomes available when the task completes. However, a handler returning Mono does not mean the platform received an asynchronous response under the Open Service Broker API (OSB API).

These are two distinct layers:

- **Application-level asynchrony:** Mono describes how a piece of code in a Spring application produces a result or completes without necessarily blocking the handling thread.
- **OSB protocol-level asynchrony:** The broker tells the platform that a lifecycle operation has not finished yet, provides an operation code, and lets the platform query status via the last_operation endpoint.

A Mono can complete after a few milliseconds or several minutes. If the broker only sends the HTTP response after the Mono emits its final result, the platform is still waiting on that request. To use the OSB API's asynchronous mechanism, the broker must return an acceptance response while work is still running, persist durable state, and give the platform a way to track progress.

This lesson explains Mono semantics, reactive mechanics in Spring, the OSB API asynchronous operation contract, how to combine both layers in a service broker, and common pitfalls when implementing long-running provision, update, and deprovision flows.

## 1. Two layers of asynchrony solving two different problems

Suppose the platform requests creating a PostgreSQL database. Creating the database may take 90 seconds. Meanwhile, the broker is built with Spring WebFlux and the handler has a signature returning Mono.

There are two ways to handle this:

**Approach A — Mono waits until the provider finishes creating the resource**

The handler calls the provider API using WebClient. The HTTP request to the provider does not block a thread, yet the Mono only emits the response once the database is ready. Throughout that entire duration, the initial OSB request still has no final response. This is application-level reactive I/O; it is not yet an OSB-level asynchronous operation.

**Approach B — Broker accepts the operation and processes in the background**

The handler records the request, saves the operation in a running state, dispatches the job to a queue or transactional outbox, and returns HTTP 202 Accepted. The platform receives an operation code and can call last_operation to check status. A worker executes database creation independently of the initial HTTP request.

Approach B uses both layers: Mono helps the handler save state and dispatch commands quickly in a reactive style; the OSB API defines how the platform tracks the long-running work.

~~~mermaid
flowchart TD
    A[Platform sends provision request] --> B[OSB HTTP handler]
    B --> C[Mono reactive pipeline]
    C --> D{Did provider complete immediately?}
    D -->|Yes| E[Return completed result]
    D -->|No, and client allows async| F[Save operation and enqueue job]
    F --> G[Return HTTP 202 Accepted]
    G --> H[Platform calls last_operation]
    F --> I[Background worker]
    I --> J[Provider API]
    J --> K[Update operation state]
    K --> H
~~~

Key takeaway: Mono describes how a piece of code produces a value; an OSB asynchronous operation describes a multi-step stateful workflow observed by the platform over the protocol.

## 2. What is Mono in Reactor?

Mono is a Publisher type in Project Reactor representing a stream that can emit at most one element and then complete. A Mono can:

- Emit one value and complete.
- Complete without emitting a value, often used for operations requiring no return payload.
- Emit an error.

Examples:

~~~java
Mono<String> completed = Mono.just("database-ready");

Mono<Void> noValue = Mono.empty();

Mono<String> failed =
        Mono.error(new IllegalStateException("provider unavailable"));
~~~

Mono is commonly used in Spring WebFlux and Spring Cloud Open Service Broker reactive APIs. Handlers may return a Mono wrapping a response, a Mono wrapping a domain model, or Mono<Void> when only completion needs to be signaled.

Mono is not a thread and does not create a new thread by default. It is a description of a signal-emitting pipeline. Which thread executes it depends on the data source, schedulers, and how the pipeline is subscribed to.

### 2.1. Mono is typically lazy

Many Reactor operators build a pipeline without executing work immediately. Work starts when a subscriber subscribes. In a WebFlux application, the web framework typically subscribes to the publisher to obtain the response and write data to HTTP.

Example:

~~~java
Mono<String> result = Mono.fromSupplier(() -> {
    System.out.println("Generating value");
    return "ready";
});
~~~

Declaring the result variable does not necessarily run the supplier yet. Once the pipeline is subscribed to, the supplier gets invoked.

This matters when designing handlers: return the publisher to the framework so the framework manages the request lifecycle. Do not manually call subscribe inside a handler to kick off work and return an empty response, because then the framework can no longer properly manage errors, cancellation, and completion signals for that work.

### 2.2. Mono can represent non-blocking I/O

With WebClient, a broker can call a provider API without holding a thread waiting for the response:

~~~java
Mono<ProviderResource> createDatabase(
        CreateDatabaseRequest request) {

    return webClient.post()
            .uri("/databases")
            .bodyValue(request)
            .retrieve()
            .bodyToMono(ProviderResource.class);
}
~~~

The Mono here completes when the provider returns a response and the body is decoded. If the provider returns an operation ID immediately upon accepting the job, the Mono can complete fast with that operation ID even though the database is still being created on the provider side.

If the provider only responds once the database is ready, the Mono completes later. Both cases can use reactive I/O; only the case where the broker returns an OSB 202 response before the database is ready represents protocol-level asynchronous operation handling.

## 3. Mono completing does not mean the OSB operation completed

A handler can return a Mono of an OSB response. When the Mono emits the response, the framework has the data to finish the HTTP request. That moment determines what response the platform receives.

For example, the following pipeline waits for the provider to finish creating the database:

~~~java
Mono<ProvisionResult> provision(ProvisionCommand command) {
    return providerClient.createAndWaitUntilReady(command)
            .map(resource -> ProvisionResult.completed(
                    resource.id()));
}
~~~

Even though providerClient uses WebClient and does not block a thread, the platform still has to wait for the Mono to emit ProvisionResult. If the task takes 90 seconds, the HTTP request may remain open for 90 seconds, subject to timeouts of the platform, gateway, and server.

Reactive programming improves thread utilization while waiting on I/O. It does not automatically turn the HTTP contract into an accept-then-poll model.

Another example:

~~~java
Mono<ProvisionAccepted> acceptProvision(ProvisionCommand command) {
    return operationService.createAndEnqueue(command)
            .map(operation -> new ProvisionAccepted(operation.id()));
}
~~~

If the endpoint adapter converts ProvisionAccepted into an OSB 202 response, the platform receives an operation code right after the broker saves state and enqueues the job. Database creation continues inside the worker. This is how Mono combines with OSB-level asynchronous operations.

## 4. The OSB API asynchronous operation mechanism

The OSB API allows brokers to process certain lifecycle operations asynchronously, especially:

- Provisioning a service instance.
- Updating a service instance.
- Deprovisioning a service instance.

The platform signals whether it accepts asynchronous operations via the accepts_incomplete=true query parameter on the corresponding request.

Provision example:

~~~http
PUT /v2/service_instances/instance-123?accepts_incomplete=true
Content-Type: application/json
X-Broker-API-Version: <supported-OSB-API-version>
~~~

If the broker cannot complete the operation within the current request and the platform permitted asynchronous operations, the broker can accept processing and return HTTP 202 Accepted per the OSB contract. The response may include operation so the platform can query progress.

Compact response example:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "operation": "provision-op-789"
}
~~~

The operation code is an identifier managed by the broker. The broker must maintain the relationship between the operation, the service instance, and the actual running work.

If the client does not permit asynchronous operations and the broker cannot finish synchronously, the broker must respond according to OSB API error rules—typically error AsyncRequired with HTTP 422. Never return 202 when the client has not consented to async processing, and never return synchronous completion when the resource is still being created.

### 4.1. The last_operation endpoint

After receiving 202, the platform queries the last_operation endpoint to determine operation status.

Example:

~~~http
GET /v2/service_instances/instance-123/last_operation?service_id=postgres-service-id&plan_id=postgres-plan-id&operation=provision-op-789
X-Broker-API-Version: <supported-OSB-API-version>
~~~

The broker returns status per the OSB contract. Common states include:

- in progress: the operation is still running.
- succeeded: the operation completed successfully.
- failed: the operation failed.

Example response while processing:

~~~json
{
  "state": "in progress",
  "description": "Creating database on provider"
}
~~~

Example response on completion:

~~~json
{
  "state": "succeeded",
  "description": "Database is ready"
}
~~~

The platform can keep polling per its policy until it receives a terminal state. The broker should return a concise description that is helpful for operations and contains no secrets or sensitive internal details.

### 4.2. Distinguishing broker operation ID from provider operation ID

The provider may also have its own operation ID. For example, the broker sends a database creation command and the provider returns task-456. The broker may return provision-op-789 as the OSB operation ID.

The two IDs play different roles:

| Identifier | Used by | Purpose |
|---|---|---|
| service_instance_id | Platform and broker | Identifies the service instance |
| OSB operation ID | Platform and broker | Tracks a lifecycle operation |
| provider operation ID | Broker and provider | Looks up the job at the provider |
| provider_resource_id | Broker and provider | Manages the actual resource |

The broker must store the mapping between these IDs. Do not return the provider operation ID directly to the platform if doing so exposes internal details or couples the platform contract to a specific provider.

## 5. Comparison table: Mono vs. OSB asynchronous operations

| Criterion | Mono / Reactor | OSB asynchronous operation |
|---|---|---|
| Scope | Inside the Spring application | Between the platform and broker |
| Purpose | Represents reactive results, supports non-blocking I/O | Allows requests to be accepted before work finishes |
| Mechanism | Publishers, operators, subscribers, schedulers | accepts_incomplete, HTTP 202, operation ID, last_operation |
| HTTP response timing | When the handler emits a response or completes | Can return 202 as soon as acceptance is persisted |
| Progress tracking | Via pipelines, logs, metrics, or internal state | Platform polls last_operation |
| State persistence | Mono does not persist state durably on its own | Broker must persist operations durably for re-querying |
| After process restart | In-memory running pipelines may be lost | Operation must be resumable or recoverable from state store |
| Creates background jobs automatically? | No | Not automatically; broker must implement workers or background processing |

Mono can be used to implement both synchronously responding handlers and async-accepting handlers. OSB async can be implemented with reactive or imperative code. The two concepts are orthogonal in design.

## 6. Architecture combining Mono with OSB asynchronous operations

A common architecture includes:

- OSB HTTP handler: receives requests and checks protocol conditions.
- Application service: validates instance, plan, tenant, and business rules.
- Operation repository: persists operation state.
- Transactional outbox or message queue: reliably hands work off to workers.
- Background worker: executes long-running work.
- Provider adapter: calls provider APIs.
- Last operation service: reads status to return to the platform.

~~~mermaid
flowchart LR
    P[Platform] --> H[OSB Handler]
    H --> A[Application Service]
    A --> R[(Operation Repository)]
    A --> O[(Transactional Outbox)]
    O --> Q[Queue]
    Q --> W[Background Worker]
    W --> V[Provider Adapter]
    V --> S[Backing Service]
    W --> R
    P --> L[Last Operation Handler]
    L --> R
~~~

Mono can appear in handlers, reactive repositories, outbox publishers, and provider adapters. However, the queue and durable state store are what guarantee work can continue after the HTTP request ends or the application restarts.

If an external queue is used, the broker must keep message dispatch and operation persistence consistent. A transactional outbox is one option: within the same database transaction, the broker saves both the operation and an outbox event. A separate publisher reads the outbox and dispatches messages. This avoids saving the operation successfully while queue publishing fails, or publishing to the queue successfully while the operation transaction rolls back.

## 7. Implementing a reactive handler for synchronous requests

Not every operation requires an asynchronous operation. If the broker can finish quickly within the platform's timeout window, the handler can return the result once the Mono completes.

Conceptual example:

~~~java
public Mono<ProvisionServiceInstanceResponse> provision(
        ProvisionServiceInstanceRequest request) {

    return providerClient.createDatabase(request)
            .flatMap(resource ->
                    instanceRepository.saveActive(
                            request.getServiceInstanceId(),
                            resource.id()))
            .map(saved -> ProvisionServiceInstanceResponse.builder()
                    .build());
}
~~~

The pipeline executes sequentially:

1. Call the provider API reactively.
2. Once the resource exists, save the mapping and ACTIVE state.
3. Build the response for the framework.
4. The framework writes the HTTP response to the platform when the Mono emits its value.

This example fits when the provider finishes fast enough or the provider API returns a business-synchronous result. If the operation actually takes a long time, the broker must account for timeouts, cancellation, and platform retry behavior.

A Mono can complete quickly even when using asynchronous I/O. What matters is when the handler emits the response and what that response means, not merely the Mono return type.

## 8. Implementing a handler that accepts OSB asynchronous operations

For long-running operations, the handler should focus on reliably accepting and persisting the request. Pseudocode example:

~~~java
public Mono<AsyncProvisionAccepted> acceptProvision(
        ProvisionCommand command) {

    return operationService.createPendingOperation(command)
            .flatMap(operation ->
                    outboxRepository.enqueueProvision(operation)
                            .thenReturn(operation))
            .map(operation ->
                    new AsyncProvisionAccepted(operation.id()));
}
~~~

This is an application-layer example, not a fixed handler signature across every framework version. The OSB adapter must convert the accepted result into HTTP 202 and a body conforming to the contract supported by your version of Spring Cloud Open Service Broker.

An operation should only be considered accepted when:

- The broker has authenticated the request.
- The service instance and plan have been validated.
- The operation record has been durably persisted.
- The job has been written to a transactional outbox or reliable enqueuing mechanism.
- The operation ID can be used to look up status.

Do not return 202 merely because you submitted a Runnable to an in-memory executor. If the process stops right after responding, the job can vanish and the platform will poll forever with no result.

## 9. Workers executing long-running jobs

After the initial OSB request finishes, the worker performs the resource creation work. The worker can use a reactive pipeline or imperative code depending on the queue technology and provider adapter.

A conceptual worker flow:

~~~java
Mono<Void> executeProvision(String operationId) {
    return operationRepository.markRunning(operationId)
            .then(operationRepository.load(operationId))
            .flatMap(operation ->
                    providerClient.createResource(operation.command())
                            .flatMap(providerResult ->
                                    operationRepository
                                            .saveProviderOperation(
                                                    operationId,
                                                    providerResult.operationId(),
                                                    providerResult.resourceId())))
            .then(operationRepository.markSucceeded(operationId))
            .onErrorResume(error ->
                    operationRepository.markFailed(
                            operationId,
                            sanitize(error)));
}
~~~

This is illustrative code and must be adapted to real transaction boundaries and provider states. If the provider returns an operation ID before the resource is ready, the worker must not mark SUCCEEDED immediately. It must continue polling the provider or wait for a callback until the resource meets the broker's readiness criteria.

If workers process multiple messages, ensure each message can be redelivered without creating duplicate side effects. Queues typically provide at-least-once delivery; therefore, workers must be idempotent and operation state must guard against duplicate processing.

## 10. Do not use Mono as a background scheduler

A common misconception is calling a provider via Mono, subscribing manually, and immediately returning HTTP 202:

~~~java
public Mono<Response> provision(Request request) {
    providerClient.createDatabase(request)
            .subscribe();

    return Mono.just(Response.accepted());
}
~~~

This approach causes multiple issues:

- Pipeline errors may never propagate to the HTTP request's error handling flow.
- There is no durable operation record for last_operation to query.
- Work can be lost on process restart.
- There is no controlled retry mechanism.
- There is no way to coordinate across multiple replicas or prevent duplicate execution.
- There is no reliable mapping between operation ID and provider resource.

Likewise, Mono.delay or an in-memory scheduler does not replace a durable queue for long-running tasks. Schedulers are useful for timers or local tasks with matching lifecycles, but should not be the sole source of truth for operations tracked by the platform.

Return the publisher so the framework manages the request. If work must continue after returning 202, persist the job to a queue or outbox and let an independently managed worker execute it.

## 11. Avoiding blocking the event loop in reactive pipelines

Reactive I/O only works effectively when components in the pipeline do not block processing threads. Code calling synchronous JDBC, a blocking SDK, or Thread.sleep inside a handler can stall the event loop.

What not to do:

~~~java
Mono<ProviderResource> createResource(Command command) {
    return Mono.fromCallable(() -> blockingProviderSdk.create(command));
}
~~~

Mono.fromCallable does not automatically turn a blocking call into non-blocking execution. The Callable runs on the subscribing thread by default unless shifted to an appropriate scheduler.

If a blocking SDK is unavoidable, isolate the call on boundedElastic:

~~~java
Mono<ProviderResource> createResource(Command command) {
    return Mono.fromCallable(
                    () -> blockingProviderSdk.create(command))
            .subscribeOn(Schedulers.boundedElastic());
}
~~~

This reduces the risk of blocking the event loop, though it still consumes a thread while waiting. Whenever possible, prefer reactive clients like WebClient. For CPU-bound work, choose an appropriate execution strategy instead of offloading everything to boundedElastic by default.

Also avoid calling block() inside a WebFlux handler to wait on another Mono. Doing so turns the reactive pipeline into synchronous waiting and can cause errors or deadlocks in certain contexts.

## 12. Handling errors and cancellation

In a reactive pipeline, errors propagate as onError signals. You can use onErrorMap, onErrorResume, or retryWhen to transform and recover from errors per policy.

Example:

~~~java
return providerClient.createResource(command)
        .onErrorMap(
                ProviderUnavailableException.class,
                error -> new BrokerDependencyException(
                        "Provider is temporarily unavailable",
                        error));
~~~

However, not every error means the provider failed to perform the action. If a request times out after the provider received the command, the state may be unknown. The broker must persist the operation and check the provider before reissuing a command that causes side effects.

Cancellation must also be understood properly. When the platform, gateway, or client closes the connection, the request Mono subscription may be cancelled. Cancelling the HTTP request does not necessarily mean cancelling resource creation at the provider. If the broker has durably accepted the operation and returned 202, the worker must continue per policy independently of the original subscription.

If the broker is processing synchronously and the client cancels the request, evaluate whether the provider call can be safely cancelled. Never assume cancelling a subscription rolls back resources already created in an external system.

## 13. Persistent operation state management

To support last_operation, the broker must persist state in a database or shared durable store. An operation table may include:

| Field | Purpose |
|---|---|
| operation_id | Public ID for the OSB operation |
| service_instance_id | Associated instance |
| operation_type | PROVISION, UPDATE, or DEPROVISION |
| state | Current processing state |
| description | Safe description to return to the platform |
| provider_operation_id | Provider's operation ID |
| attempt_count | Number of worker attempts |
| created_at | Request acceptance timestamp |
| started_at | Worker start timestamp |
| completed_at | Completion timestamp |
| last_error_code | Normalized error code |

Example SQL:

~~~sql
CREATE TABLE broker_operation (
    operation_id VARCHAR(255) PRIMARY KEY,
    service_instance_id VARCHAR(255) NOT NULL,
    operation_type VARCHAR(40) NOT NULL,
    state VARCHAR(40) NOT NULL,
    description VARCHAR(500),
    provider_operation_id VARCHAR(512),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    last_error_code VARCHAR(100)
);
~~~

Index by service_instance_id and created_at or by state so workers and last_operation can query efficiently. If an instance is allowed only one mutating operation at a time, add constraints or locking mechanisms to enforce it.

Do not store operations solely in a Map or static variable. That only exists in one process, breaks across multiple replicas, and loses state on restart.

## 14. Implementing last_operation with Mono

The last_operation endpoint typically reads operation status and returns a fast response. If the repository supports reactive access, the handler can return a Mono of the status:

~~~java
public Mono<OperationStatus> getLastOperation(
        String instanceId,
        String operationId) {

    return operationRepository
            .findByIdAndInstanceId(operationId, instanceId)
            .switchIfEmpty(Mono.error(
                    new OperationNotFoundException(operationId)))
            .map(operation -> new OperationStatus(
                    operation.state(),
                    operation.description()));
}
~~~

Mono here only represents reading state. It does not mean the running operation is a Mono kept alive since the initial provision request. Each time the platform calls last_operation, the broker performs a fresh lookup from the state store.

If the operation is still running, the response carries state in progress. Once the worker updates the database to succeeded or failed, the next poll returns the new state.

Do not hold a Mono in memory and attempt to share its result across every last_operation request. Operation state must be data that can be queried independently across multiple requests and broker instances.

## 15. Idempotency across both layers

Idempotency must be enforced for both OSB requests and worker jobs. The platform may retry a provision request if it missed the response; the queue may redeliver a message if the worker failed to acknowledge it.

A processing key can combine service_instance_id and operation type along with operation ID or request fingerprint. When receiving a repeated request:

- If the corresponding operation is running, return the same operation ID and continue tracking.
- If the operation already succeeded, return the result matching the stored state.
- If the request content is incompatible with the existing instance, return an error per contract.
- Never create a second operation simply because the platform resent the same request.

In the worker:

- Check whether the operation is in an eligible state to run.
- Persist RUNNING state atomically.
- Use a provider idempotency key if the API supports it.
- Before recreating a resource after a timeout, look up the provider operation or resource tags.
- Commit final state idempotently.

A Mono pipeline can be subscribed to multiple times if misused or improperly shared. Do not rely on a Mono running only once to guarantee idempotency. Constraints must live in the database, operation registry, and provider integration.

## 16. Concurrency and state transitions

An instance may receive update or deprovision requests close together. The broker must prevent conflicting mutating operations from running concurrently.

Example state transitions:

~~~text
REQUESTED
    |
    v
ACCEPTED
    |
    v
IN_PROGRESS
   / \
  v   v
SUCCEEDED  FAILED
~~~

These are illustrative internal operation states. The instance has its own states, such as PROVISIONING, ACTIVE, UPDATING, DEPROVISIONING, or FAILED.

Each transition needs clear preconditions. For example, allow starting an update only when the instance is ACTIVE and no other mutating operation is running. When the worker finishes, verify that the operation still owns the instance before writing the final state.

Use optimistic locking with a version column, row-level locks, or conditional updates. Checking state in Java and writing later in two separate statements creates race conditions when multiple replicas handle the same instance.

## 17. Timeouts and polling

The platform may poll last_operation at an interval of its own choosing. The broker must keep this endpoint lightweight enough to withstand repeated requests while avoiding unnecessary calls to the provider on every poll.

Key principles:

- Store progress state in the broker database.
- Workers update state on changes or periodically.
- Last operation prioritizes reading stored state.
- Only call the provider to refresh when needed and with rate limits.
- Never return succeeded before completion criteria are verified.
- Never leave operations in progress indefinitely; enforce timeouts, reconciliation, and alerts.
- Descriptions should reflect real status without leaking sensitive data.

The HTTP timeout of the initial provision request and the business timeout of the operation are two separate concepts. The request can complete in a few hundred milliseconds with 202, while the operation may take minutes. The broker must manage both request-handling timeouts and operation deadlines.

## 18. When to use synchronous Mono vs. OSB async?

Choose based on the characteristics of the operation:

| Scenario | Appropriate approach |
|---|---|
| Reading catalog from configuration or database | Mono returns result after reading |
| Fast parameter validation | Protocol-synchronous Mono |
| Provider resource creation finishes very quickly and reliably | Can wait for Mono to finish and return result |
| Calling provider via WebClient where provider responds after resource is ready | Reactive I/O; consider timeouts and client wait limits |
| Creating a database or cluster taking several minutes | OSB asynchronous operation if platform accepts |
| Engine update or long-running migration | OSB asynchronous operation if supported |
| Deprovision waiting on provider to delete resources | OSB asynchronous operation if supported |
| Work that must continue after broker restart | Persist operation durably and process with worker |
| Short task inside an internal pipeline | Mono is usually sufficient, no OSB operation needed |

Do not pick an asynchronous operation just because the handler has a Mono return type. Choose based on duration, timeouts, retryability, platform experience, and state-tracking needs.

## 19. Common mistakes from confusing the two layers of asynchrony

| Symptom | Cause | Resolution |
|---|---|---|
| Handler returns Mono yet platform still times out | Mono only emits response after provider finishes | Return 202 early if client accepts async and persist operation |
| Broker returns 202 but last_operation returns not found | Operation stored only in memory or uncommitted | Persist operation durably before responding |
| Provider call is non-blocking yet HTTP stays open long | Reactive I/O does not change response timing | Design protocol-level async |
| Work lost after broker restart | Using in-process scheduler or manual subscribe | Use durable queue/outbox and recoverable workers |
| Worker errors go unrecorded | Detached subscription from request without error tracking | Persist failed state and metrics/audits |
| One message creates multiple resources | Worker is not idempotent | Use operation state, unique keys, and provider idempotency |
| Event loop stalls | Calling JDBC or blocking SDK directly | Use reactive clients or isolate blocking calls |
| Platform polls forever | Worker never updates terminal state | Enforce deadlines, reconciliation, and stuck-operation alerts |
| Request cancellation kills background work | Coupling worker lifecycle to HTTP subscription | Decouple worker from request once operation is accepted |
| last_operation state inconsistent across replicas | State stored in memory or unsynchronized cache | Use shared state store and controlled updates |

## 20. End-to-end implementation workflow

When implementing an asynchronous provision operation in a Spring Cloud service broker, you can follow this sequence:

1. Confirm the OSB operation is allowed to run asynchronously and the platform supports accepts_incomplete.
2. Define synchronous completion criteria and appropriate time thresholds.
3. Design operation IDs and the internal state machine.
4. Persist operation and instance state in a durable database.
5. Use a transaction or outbox to record work to execute.
6. Return HTTP 202 per the OSB contract once the operation is accepted.
7. Worker receives the job and calls the provider adapter.
8. Save the provider operation ID and provider resource ID.
9. Poll or receive callbacks from the provider to update state.
10. Use last_operation to report status to the platform.
11. Upon completion, update instance state and operation state in an appropriate transaction.
12. Test retries, message redelivery, broker restarts, provider timeouts, and concurrent requests.

Test with your exact Spring Cloud Open Service Broker version and target platform. Interface names, response types, and how the framework models asynchronous operations can vary across releases. Do not copy handler signatures from another library version without verifying.

## 21. Review checklist

- [ ] Distinguished reactive Mono from OSB API asynchronous operations.
- [ ] Understood that Mono emits at most one item or completes empty.
- [ ] No manual subscribe calls inside handlers to trigger background work.
- [ ] No block() calls or direct blocking calls on the event loop.
- [ ] Confirmed the platform sends accepts_incomplete when async is needed.
- [ ] Broker returns 202 only after the operation is durably saved and reliably queued.
- [ ] Separate operation ID follows the OSB contract.
- [ ] Mapping to provider operation ID and resource ID is persisted.
- [ ] The last_operation endpoint reads state from durable storage.
- [ ] Workers can resume after restarts and handle message redelivery.
- [ ] Retries do not create duplicate resources or operations.
- [ ] State transitions and concurrency controls are enforced.
- [ ] HTTP request timeouts and cancellations do not lose accepted operations.
- [ ] Deadlines, reconciliation, and stuck-operation alerts are in place.
- [ ] Tested against the exact framework version and target platform.

Mono and OSB asynchronous operations complement each other at two different layers. Mono helps Spring process reactive pipelines, reduce thread holding during I/O waits, and represent handler outcomes. OSB asynchronous operations allow a broker to end the HTTP request early with an acceptance response and later track work via operation IDs and last_operation. A reliable service broker combines reactive pipelines with durable state, queues or outboxes, idempotent workers, and status-polling endpoints; returning a Mono alone is not enough to build an asynchronous workflow the platform can observe.
