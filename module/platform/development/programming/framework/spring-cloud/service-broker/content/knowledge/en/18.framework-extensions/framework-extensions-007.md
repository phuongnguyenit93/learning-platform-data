# Event Flows for Provisioning, Updating, Deprovisioning, and Last Operation

A service broker typically coordinates multiple components to manage a service instance: Open Service Broker API (OSB API) HTTP endpoints, Spring's service layer, an internal database, workers, provider adapters, and external resource provisioning systems. If each component updates state independently without an explicit event flow, the broker easily ends up with a database reporting a provisioned instance when the provider never created the resource, workers processing duplicate tasks, or platform polling receiving inconsistent results.

An event flow describes how a request travels across components and how state changes are notified, persisted, and processed further. With Spring Cloud Open Service Broker, the framework accepts OSB requests and invokes the corresponding service interfaces. The application can extend this flow with its own domain events, Spring application events, a message broker, or a transactional outbox.

One distinction should be clear from the start: the domain events discussed in this lesson are internal events defined by the application. They are not mandatory endpoints or event names in the OSB API. The `last_operation` endpoint is a query for the platform to read persisted operation state; it does not re-trigger provision, update, or deprovision, nor is it a webhook receiving events from the broker.

## Learning Objectives

After this lesson, you will be able to:

- Describe the request flow from OSB endpoints through Spring service interfaces to providers.
- Design domain events for provision, update, and deprovision.
- Distinguish request events, outcome events, and operation state.
- Choose synchronous or asynchronous processing based on execution duration.
- Use transactions and a transactional outbox to avoid losing events after persisting state.
- Design idempotent listeners/workers with ordering control and retries.
- Build `last_operation` as a consistent read model for platform polling.
- Trace the entire flow using operation IDs, correlation IDs, and metrics.

## 1. Components Participating in an Event Flow

In a Spring Cloud Service Broker application, the processing flow typically involves these components:

| Component | Responsibility |
|---|---|
| OSB HTTP layer | Receives catalog, provision, update, deprovision, or last-operation requests; validates protocol rules and maps requests into models. |
| Spring service interfaces | Business extension points such as `ServiceInstanceService` and `LastOperationService`. |
| Application/domain service | Checks policies, tenant permissions, plans, parameters, and coordinates the instance lifecycle. |
| Repository | Persists instances, operations, revisions, and state history. |
| Domain event publisher | Produces internal events announcing a business request or state change. |
| Outbox/queue | Durably stores and delivers events to workers or other systems. |
| Worker/listener | Claims events, executes business steps, and handles retries/reconciliation. |
| Provider adapter | Calls database, cloud, Kubernetes, or resource provider APIs. |
| Operation query/read model | Serves status for the `last_operation` endpoint. |

The framework handles the OSB protocol layer and invokes the service interfaces implemented by the application. Domain events, outboxes, workers, and provider adapters belong to the application architecture built to meet reliability requirements. Do not assume Spring Cloud Open Service Broker automatically creates a durable event bus or retries arbitrary listeners.

### 1.1. Distinguishing Requests, Events, and Operations

- **Request** is the HTTP request sent by the platform per the OSB API, such as `PUT /v2/service_instances/{instance_id}`.
- **Event** is a notification of a business occurrence, such as `ServiceInstanceProvisionRequested` or `ServiceInstanceProvisioned`.
- **Operation** is a stateful execution instance with an identifier, especially critical when the work runs asynchronously.

A provision request might create operation `op-123`, record a `ServiceInstanceProvisionRequested` event, and have a worker handle the provider. Upon completion, the broker updates the operation to `SUCCEEDED` and emits `ServiceInstanceProvisioned`. The platform does not need to know internal event names; it tracks the operation through the OSB response and `last_operation`.

## 2. General Flow from OSB Request to Provider

A typical asynchronous flow can be represented as follows:

```mermaid
flowchart TD
    A[Platform sends OSB request] --> B[OSB HTTP layer and authentication]
    B --> C[Spring service interface]
    C --> D[Validate request and permissions]
    D --> E[Persist instance/operation and outbox in transaction]
    E --> F[Commit transaction]
    F --> G[Return 202 Accepted + operation ID]
    F --> H[Outbox dispatcher publishes event]
    H --> I[Worker claims event]
    I --> J[Provider adapter executes operation]
    J --> K[Update instance/operation]
    K --> L[Emit outcome event]
    L --> M[Audit/notification/metrics]
    N[Platform polls last_operation] --> O[Read operation read model]
    O --> P[Return in progress / succeeded / failed]
```

The critical ordering rule is that state and events must be durably persisted before the broker confirms acceptance of the operation. If the broker returns `202 Accepted` and the process crashes before persisting the operation or event, the platform may poll an unknown operation or the operation may never be picked up by a worker.

In a synchronous flow, the service can call the provider and await the result within the same request if the operation finishes quickly. In that case, the broker returns the final response instead of `202`. Domain events can still be emitted after commit for auditing or updating auxiliary systems.

## 3. Provision: From Instance Creation Request to Completion Event

Provisioning typically starts with a request:

```http
PUT /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgres-service",
  "plan_id": "standard-plan",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 100
  }
}
```

The OSB layer maps the request to a provision model and calls the application-provided service interface, usually `ServiceInstanceService`. The service layer validates service/plan, parameters, tenant, quota, and idempotency before deciding to create the resource.

### 3.1. Steps in the Provision Flow

1. Authenticate the platform and validate the request against the OSB API version.
2. Verify `instance_id`, `service_id`, `plan_id`, parameters, and tenant permissions.
3. Look up the instance to detect duplicate requests or conflicts.
4. Create an instance record in the internal `PROVISIONING` state.
5. Create an operation record in the `QUEUED` or `IN_PROGRESS` state.
6. Insert a `ServiceInstanceProvisionRequested` event into the outbox in the same transaction.
7. Commit the data; if the request allows async, return `202 Accepted` and the operation ID.
8. A worker picks up the event and calls the provider adapter.
9. When the provider finishes, save the provider resource ID, verified configuration, and `ACTIVE` instance state.
10. Update the operation to `SUCCEEDED`, then emit the `ServiceInstanceProvisioned` outcome event.

If the provider fails, the worker classifies the error. Transient failures can move the operation to `RETRY_WAIT`; ambiguous timeouts require `RECONCILING`; permanent failures can end in `FAILED` after cleaning up any partial resources. Never emit `ServiceInstanceProvisioned` before both provider state and internal records are verified.

### 3.2. Example Internal Event

A provision request event can contain fields like:

```json
{
  "event_id": "evt-9001",
  "event_type": "ServiceInstanceProvisionRequested",
  "schema_version": 1,
  "aggregate_type": "ServiceInstance",
  "aggregate_id": "instance-123",
  "operation_id": "op-provision-123",
  "correlation_id": "req-7c91",
  "occurred_at": "2026-11-27T10:30:00Z",
  "payload": {
    "service_id": "postgres-service",
    "plan_id": "standard-plan",
    "parameters_reference": "config://operations/op-provision-123"
  }
}
```

This is an illustrative internal event schema, not an OSB API JSON body. Events should carry only the data required for processing. If parameters contain passwords or secrets, pass only a secret reference or protected identifier; never place raw secrets into queues, event logs, or dead-letter records.

## 4. Update: Coordinating Changes and Keeping Revisions Consistent

Service instance updates typically arrive via `PATCH /v2/service_instances/{instance_id}`. The request may ask to change the plan or parameters. Before producing an event, the broker must verify that the instance is in a state that allows updates, that the new plan belongs to the same service, and that parameters are valid.

A reference update flow:

1. Read the instance and its current revision.
2. Validate permissions, plan, parameters, quota, and updatability.
3. Verify no conflicting operation is already running on the same instance.
4. Create an update operation recording the source revision and target configuration.
5. Write `ServiceInstanceUpdateRequested` into the outbox.
6. Worker claims the operation and calls the provider adapter.
7. Provider applies the change; worker verifies the outcome and health.
8. Commit the new configuration/revision and terminal operation state.
9. Emit `ServiceInstanceUpdated` or `ServiceInstanceUpdateFailed` according to the outcome.

### 4.1. Update Events Should Carry Intent, Not Just Arbitrary Payloads

The event should reference the validated target configuration and the revision from which the update started. Example:

```json
{
  "event_id": "evt-9002",
  "event_type": "ServiceInstanceUpdateRequested",
  "schema_version": 1,
  "aggregate_id": "instance-123",
  "operation_id": "op-update-124",
  "expected_revision": 4,
  "target_revision": 5,
  "payload": {
    "target_plan_id": "large-plan",
    "configuration_reference": "config://operations/op-update-124"
  }
}
```

The worker should verify `expected_revision` or the instance version before committing. If the instance was modified by another operation in the meantime, the worker must not overwrite the newer configuration with stale results. Use optimistic locking, sequence numbers, or per-`instance_id` serialization.

### 4.2. Failed Updates and Outcome Events

If the provider applied only a partial change, the broker needs reconciliation or compensation before deciding the instance state. The `ServiceInstanceUpdateFailed` event should reflect the verified outcome and a safe error code. Never emit an "instance remains active" notification without verifying that the current configuration is actually operational.

## 5. Deprovision: Resource Reclamation Events and Duplicate Handling

Deprovisioning typically arrives via:

```http
DELETE /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
```

The broker must verify the instance and caller permissions, then create a deprovision operation. The internal event might be `ServiceInstanceDeprovisionRequested`.

### 5.1. Deprovision Flow

1. Look up the instance and determine its current state.
2. Validate permissions and deprovision preconditions per broker policy.
3. Block or serialize conflicting update/bind operations.
4. Write the deprovision operation and event into the outbox.
5. Return a synchronous response or `202 Accepted` if processed in the background.
6. Worker calls the provider to delete the resource and dependent components.
7. Verify the resource has been deleted or no longer exists per provider semantics.
8. Mark the instance as `DEPROVISIONED`/tombstone and the operation as `SUCCEEDED`.
9. Emit `ServiceInstanceDeprovisioned` for auditing, quota release, and auxiliary processing.

### 5.2. Repeated Deprovision Must Be Idempotent

Queues may redeliver events or the platform may resend requests after a lost response. Workers must recognize an already-deprovisioned instance, avoid unnecessary side effects, and return a consistent result. If the provider returns `NotFound`, the broker treats it as success only when the deprovision contract permits an already-absent resource as the desired state.

Do not hard-delete the instance record immediately on request receipt. Keep a tombstone and operation history long enough to detect retries, prevent accidental ID reuse, and support auditing. Purging old data should follow a separate retention policy.

## 6. `last_operation`: Status Query, Not Event Handler

For asynchronous operations, the broker returns `202 Accepted` and may include an `operation` token in the response. The platform uses the `last_operation` endpoint to query the operation's outcome:

```http
GET /v2/service_instances/instance-123/last_operation?service_id=postgres-service&plan_id=standard-plan&operation=op-update-124 HTTP/1.1
X-Broker-API-Version: 2.17
```

In-progress response:

```json
{
  "state": "in progress",
  "description": "Updating database configuration"
}
```

Success response:

```json
{
  "state": "succeeded",
  "description": "Update completed"
}
```

Failure response:

```json
{
  "state": "failed",
  "description": "Provider could not apply the new configuration"
}
```

`last_operation` reads the operation store or corresponding read model and maps internal states to the three standard values: `in progress`, `succeeded`, and `failed`. Internal states such as `QUEUED`, `RUNNING`, `RETRY_WAIT`, and `RECONCILING` can all map to `in progress`.

### 6.1. Polling Flow

```mermaid
sequenceDiagram
    participant P as Platform
    participant API as OSB endpoint
    participant Q as Operation query service
    participant DB as Operation store
    participant W as Worker

    P->>API: GET last_operation
    API->>Q: getLastOperation(request)
    Q->>DB: Read operation by instance/operation ID
    DB-->>Q: state + description
    Q-->>API: OSB response
    API-->>P: in progress / succeeded / failed
    Note over W,DB: Worker updates operation independently of polling
```

Polling does not re-publish `ServiceInstanceProvisionRequested`, call the provider, or create a new operation. If the polling endpoint performed those actions, every status check from the platform could repeat side effects and break idempotency.

### 6.2. `last_operation` Is Not Push Event Delivery

The OSB API uses a model where the platform actively polls for status. Internal domain events can be sent to audit systems, notification services, or workers, but they do not automatically become OSB webhooks to the platform. If push notifications are needed, that is a separate integration agreed upon by both sides, not a replacement for the `last_operation` contract.

### 6.3. Operation ID and History

If the broker returns an operation ID, that ID must remain stable throughout the operation's lifecycle and be looked up alongside `instance_id`. When an instance has multiple operations over time, never mistakenly return the latest operation's status for a query asking about an older operation. If the API/platform omits an operation ID in a specific case, the broker must ensure its current-operation lookup matches the contract and prevent conflicting operations from running concurrently on the same instance.

## 7. Internal Events in Spring: `ApplicationEvent` and Listeners

Spring provides `ApplicationEventPublisher` so applications can publish events scoped to the application context. Listeners can subscribe using `@EventListener`. For work that should execute after a transaction commits, imperative applications can use `@TransactionalEventListener(phase = AFTER_COMMIT)`.

Example application-defined internal event:

```java
public record ServiceInstanceProvisionRequested(
        String eventId,
        String instanceId,
        String operationId,
        String correlationId
) {}
```

Publishing the event:

```java
publisher.publishEvent(new ServiceInstanceProvisionRequested(
        eventId,
        instanceId,
        operationId,
        correlationId
));
```

An imperative listener can subscribe after commit:

```java
@Component
public class ProvisionEventListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProvisionRequested(ServiceInstanceProvisionRequested event) {
        // Hand off work or invoke coordinator per application design.
    }
}
```

These event and listener types are application-defined, not mandatory event classes from Spring Cloud Open Service Broker. `@TransactionalEventListener` avoids running the listener when a transaction rolls back, but an in-process event is not a durable message queue. If the process stops after commit before the listener finishes, the application can lose pending work.

### 7.1. When to Use Spring Application Events?

They fit internal notifications within the same application, such as:

- Updating metrics or audits that are not critical to resource correctness.
- Refreshing a cache after state has committed.
- Triggering a lightweight auxiliary step that can be safely rerun or skipped.
- Decoupling business modules inside the same process without direct call coupling.

Do not rely on in-process listeners as the sole mechanism for critical provisioning or deprovisioning if work must survive restarts, deployments, or crashes.

### 7.2. Async Listeners and Failures

`@Async` can offload a listener to another executor, but thread pools, queue capacity, exception handling, and shutdown behavior must be configured. Adding `@Async` does not make an event durable. When an executor fills up or the process shuts down, events may not execute as expected.

For critical tasks, use an outbox and durable queue; Spring events can serve as secondary in-process notifications.

## 8. Transactional Outbox: Keeping Data and Events Consistent

A common bug is saving an instance/operation in the database and sending a queue message in two separate operations:

1. The database commit succeeds.
2. The broker crashes before publishing the event.

Then the operation exists, yet no worker ever receives the job. The opposite failure is equally dangerous: the message is published while the database transaction rolls back, leaving a worker processing an event for a nonexistent operation.

The transactional outbox solves this gap by writing both the business record and the event record inside the same database transaction. A dispatcher reads unpublished outbox records and publishes them to the queue after commit.

### 8.1. Outbox Flow

```mermaid
flowchart TD
    A[Service receives request] --> B[DB transaction]
    B --> C[Save instance/operation]
    C --> D[Insert outbox event]
    D --> E[Commit in same transaction]
    E --> F[Outbox dispatcher]
    F --> G[Publish queue message]
    G --> H[Mark outbox delivered]
    G --> I[Worker processes event]
    I --> J[Update operation/instance]
```

If the transaction rolls back, neither the operation nor the outbox event exists. If the dispatcher crashes after publishing but before marking the row delivered, the event may be published again; consumers must be idempotent.

### 8.2. Reference Outbox Table

| Column | Meaning |
|---|---|
| `event_id` | Unique ID allowing consumers to detect duplicate events. |
| `aggregate_type` | Aggregate type, e.g. `ServiceInstance`. |
| `aggregate_id` | Instance ID used for event partitioning/ordering. |
| `event_type` | Business event type. |
| `schema_version` | Payload schema version. |
| `payload` | Secret-sanitized event payload. |
| `created_at` | Timestamp when the event was recorded. |
| `published_at` | Timestamp when the dispatcher confirmed publication. |
| `attempt_count` | Number of dispatch attempts. |
| `next_attempt_at` | Next scheduled dispatch attempt timestamp. |

The dispatcher should claim records atomically, bound batch sizes, retry publishing with backoff, and move persistently failing events to a dead-letter state or manual handling queue. Do not delete events immediately upon publishing if the system needs auditing or replay; apply an appropriate retention policy.

### 8.3. Reactive Transaction Example

With reactive repositories, you can use `TransactionalOperator` to save the instance, operation, and outbox record inside the same reactive transaction:

```java
public Mono<ProvisionAccepted> acceptProvision(ProvisionCommand command) {
    return transactionalOperator.transactional(
            instanceRepository.save(command.toProvisioningInstance())
                    .then(operationRepository.save(command.toQueuedOperation()))
                    .then(outboxRepository.save(command.toProvisionRequestedEvent()))
                    .thenReturn(new ProvisionAccepted(command.operationId()))
    );
}
```

This is an illustrative skeleton; the repositories must participate in the same compatible transaction manager/connection. Only after the transaction commits successfully does the response handler return `202 Accepted`. A separate dispatcher reads the outbox and pushes events to the queue.

## 9. Listeners and Workers: At-Least-Once Delivery, Idempotent Processing

Most real-world message brokers and outbox dispatchers must account for events being delivered more than once. Never assume each event is delivered strictly once. The standard pattern is at-least-once delivery paired with an idempotent consumer.

A worker can process events in this sequence:

1. Read the message and validate schema/version.
2. Check whether `event_id` has already been processed.
3. Claim the operation by `operation_id` and `instance_id` using a transaction or lease.
4. Check current state and transition preconditions.
5. Call the provider with a stable idempotency key.
6. Persist the outcome and outcome event/outbox entry inside a transaction.
7. Acknowledge the message only after required data has committed.

For example, an inbox table can have a unique constraint on `consumer_name` and `event_id`. When a message arrives a second time, the worker recognizes the event has already been processed and avoids repeating side effects.

### 9.1. Do Not Claim End-to-End Exactly-Once

A database transaction alone cannot guarantee that an external side effect such as creating a cloud database executes exactly once. If the provider created the resource but the broker crashed before saving the outcome, the worker may have to retry. Provider idempotency keys, deterministic resource names, or reconciliation are needed to achieve effectively-once behavior within the business scope.

### 9.2. Ordering per Service Instance

Provision, update, and deprovision on the same instance typically have ordering dependencies. If `DeprovisionRequested` runs before an older `UpdateRequested`, the update worker could recreate or mutate a resource currently being deleted.

You can partition queues by `aggregate_id`, use sequence/revision numbers, or allow only one active operation per instance. Workers should reject events carrying an older sequence than the current state. Deprovisioning generally needs to block new operations and wait for conflicting in-flight operations to finish or cancel per policy.

## 10. Managing Operation State and Emitting Outcome Events

The operation store is the source of truth serving `last_operation`. Events are the medium announcing changes to workers or other systems. Both must be updated consistently.

An internal state model can include:

| Internal state | OSB `last_operation.state` |
|---|---|
| `QUEUED` | `in progress` |
| `RUNNING` | `in progress` |
| `RETRY_WAIT` | `in progress` |
| `RECONCILING` | `in progress` |
| `SUCCEEDED` | `succeeded` |
| `FAILED` | `failed` |

When a worker completes, its transaction should update the operation, instance, and outcome outbox event together. Example for successful provisioning:

```json
{
  "event_id": "evt-9003",
  "event_type": "ServiceInstanceProvisioned",
  "schema_version": 1,
  "aggregate_id": "instance-123",
  "operation_id": "op-provision-123",
  "result": {
    "instance_state": "ACTIVE",
    "provider_resource_id": "db-8841"
  }
}
```

Outcome events do not need to carry credentials. If a downstream consumer needs binding information, it should retrieve it through an authorized mechanism with appropriate secret references.

Never emit a success event before the operation state has committed. If an outcome event triggers downstream workflows, that event must represent durably committed state.

## 11. Designing `last_operation` in Spring

Spring Cloud Open Service Broker provides an extension point for last-operation queries, typically via `LastOperationService`. The handler receives the request model, looks up the operation, and returns the corresponding response model. Mapping should be centralized in one service so all operation types follow a consistent interpretation.

Conceptual example:

```java
public Mono<GetLastServiceOperationResponse> getLastOperation(
        GetLastServiceOperationRequest request) {

    return operationRepository.findForInstanceAndOperation(
                    request.getServiceInstanceId(),
                    request.getOperation())
            .switchIfEmpty(Mono.error(new OperationNotFoundException()))
            .map(operation -> GetLastServiceOperationResponse.builder()
                    .state(toOsbState(operation.state()))
                    .description(safeDescription(operation))
                    .build());
}
```

This example illustrates the overall structure; exact accessor and builder names may vary by Spring Cloud Open Service Broker version. Check the API docs for your project's dependency version during implementation. The architectural principle remains the same: the endpoint reads persisted operations and never calls the provider.

### 11.1. Mapping State and Description

Descriptions should be brief, stable, and leak no internal details. Examples:

- `QUEUED`: "Request accepted and queued for processing".
- `RUNNING`: "Provisioning resource".
- `RETRY_WAIT`: "Waiting for provider availability to continue".
- `RECONCILING`: "Verifying resource state".
- `SUCCEEDED`: "Operation completed".
- `FAILED`: "Unable to complete the requested operation".

Never return stack traces, internal admin URLs, SQL, access tokens, or secrets in `description`. Detailed error codes and sanitized exceptions can be recorded in internal logs/audits under access controls.

### 11.2. Polling Must Not Serve Stale Cache Indefinitely

If `last_operation` reads from a cache, use appropriate invalidation or TTLs so the platform observes the new state after a worker commits. For critical operations, prefer a data source with appropriate consistency. Do not cache `in progress` for too long after an operation has reached a terminal state.

If the broker returns `Retry-After`, base the value on expected processing time and system load. Polling too aggressively does not make workers finish any faster.

## 12. Synchronous and Asynchronous Flows in the Same Event Architecture

Not every operation needs a queue. The sync/async decision depends on processing time, provider capabilities, and the OSB API contract.

| Scenario | Handling | Response |
|---|---|---|
| Fast validation/recording completion | Service runs business/provider call and commits within request | Final success response. |
| Provider takes a long time and platform allows async | Persist operation + outbox, respond early, worker continues | `202 Accepted` and operation ID if applicable. |
| Broker requires async but platform omits `accepts_incomplete=true` | Do not start background work the platform cannot track per contract | `422 Unprocessable Entity` with `AsyncRequired` error. |
| Auxiliary events such as audit/cache | Emit after commit or dispatch from outbox | Does not alter the already-returned business response. |

For synchronous operations, if the provider call fails before returning a response, the broker must update internal state and handle partial resources. For asynchronous operations, operation state and outbox entries must be persisted before `202`. In both cases, outcome events are emitted only after state is confirmed.

## 13. Listener Failures, Retries, and Dead Letters

Listeners and workers can fail due to provider timeouts, schema mismatches, missing credentials, temporary database unavailability, or code bugs. Classify errors:

| Error category | Action |
|---|---|
| Transient | Bounded retry with exponential backoff, jitter, and honoring `Retry-After`. |
| Ambiguous provider outcome | Transition to `RECONCILING`; query provider before re-dispatching side effects. |
| Business/permanent failure | Mark operation `FAILED` after verifying resource state and required cleanup. |
| Unsupported event schema | Route to dead-letter, alert, and deploy compatible consumer; never drop silently. |
| Duplicate event | Detected via inbox/idempotency; do not repeat side effects. |

A dead-letter queue is not a place to discard errors. Record the failure reason, event ID, attempt count, timestamp, consumer version, and replay instructions. During replay, the worker must still inspect current instance/operation state because state may have changed since the original attempt.

## 14. Observability: Tracing One Lifecycle Across Multiple Components

A single operation can pass through an HTTP request, database, outbox dispatcher, queue, worker, and provider. If each component generates unconnected IDs, root-cause analysis becomes very difficult.

Maintain these fields consistently:

- `instance_id`: service instance identifier.
- `operation_id`: identifier for the provision/update/deprovision run.
- `event_id`: identifier for each specific event.
- `correlation_id`: links logs across a single request/workflow.
- `causation_id`: identifies the event or command that produced the current event.
- `aggregate_version`: mutation sequence of the instance.
- `provider_request_id`: ID returned by the provider if available.

Metrics should track operation counts by state, operation age, request-to-worker latency, outbox backlog, queue lag, listener retries, dead-letter counts, provider duration, and the rate of `last_operation` returning `in progress`. Alert on stuck operations, outbox items unpublished for too long, or missing outcome events.

Logs and event payloads must never contain credentials, passwords, tokens, or secrets. Use secret references and sanitized data; restrict log/audit access by tenant and operational role.

## 15. Common Design Mistakes

- **Publishing events before persisting the operation:** workers can receive an event without finding any state to process.
- **Committing the database and publishing directly without an outbox:** crashing in between loses the event.
- **Treating Spring application events as a durable queue:** in-process events are lost when the process terminates.
- **Non-idempotent listeners:** queue redelivery creates duplicate databases, users, or bindings.
- **Not serializing per instance:** update and deprovision can run concurrently and overwrite each other.
- **Emitting success events too early:** the provider has not finished or the database has not committed, yet downstream consumers already act.
- **Using `last_operation` to trigger work:** polling causes repeated side effects.
- **Returning internal states directly:** platform receives `QUEUED` or `RETRY_WAIT` instead of the three standard OSB states.
- **Not persisting operation IDs and history:** broker returns the wrong status when an instance has multiple operations.
- **Putting secrets into events:** queues, dead-letter queues, and audits become credential leak vectors.
- **Replaying dead letters without checking state:** stale events can mutate already-updated or deprovisioned instances.
- **Not propagating correlation IDs:** impossible to connect platform requests with provider calls and outcome events.

## 16. Event Flow Implementation Checklist

- [ ] The OSB HTTP layer invokes the right Spring Cloud Open Service Broker service interfaces.
- [ ] Domain events are clearly distinguished from OSB requests and operation records.
- [ ] Event names, schema versions, and aggregate IDs are explicitly defined.
- [ ] Provision/update/deprovision validate and authorize before side effects.
- [ ] Instance, operation, and outbox event are written inside the same transaction.
- [ ] `202 Accepted` is returned only after operation and event are durably persisted.
- [ ] Workers claim events atomically with leases and idempotency.
- [ ] Provider calls use idempotency keys or reconciliation when outcomes are ambiguous.
- [ ] Update/deprovision operations are serialized per instance or guarded by revision checks.
- [ ] Outcome events are emitted only after state is committed.
- [ ] `last_operation` only reads the operation store and maps to `in progress`, `succeeded`, `failed`.
- [ ] Polling never emits events or calls providers.
- [ ] Retries are bounded; persistent failures have a dead-letter queue and replay process.
- [ ] Event payloads, logs, and descriptions contain no secrets.
- [ ] Correlation IDs, metrics, tracing, and alerts for stuck operations/outboxes are in place.
- [ ] Crash between commit and publish, duplicate delivery, ordering, and provider timeouts are tested.

## 17. Self-Practice Exercises

### Exercise 1: Designing a Provision Event Flow

The platform sends a provision request with `accepts_incomplete=true`. Identify which records must be persisted before returning `202`, which event is created, and which states the worker must update once the provider finishes.

### Exercise 2: Crash Between Database and Queue

The broker commits the instance and operation successfully, but the process crashes before publishing the queue message. Explain how a transactional outbox resolves this scenario and why consumers must still be idempotent.

### Exercise 3: Update Racing with Deprovision

An older update event is delivered after a newer deprovision event. Propose how to use aggregate versions, queue partitioning, or operation locks to prevent the update from affecting an already-deprovisioned instance.

### Exercise 4: Last Operation

A worker is in `RETRY_WAIT`, and the platform calls `last_operation`. Determine which OSB response to return and explain why this endpoint must never re-publish the provision event.

### Exercise 5: Spring Listener or Outbox?

One event only refreshes a cache, while another event creates a database. Choose the processing mechanism for each event, explain your reasoning, and describe how to handle listener failures.

## Conclusion

Event flows help a service broker decouple accepting OSB requests from processing provider calls and auxiliary systems. Spring Cloud Open Service Broker provides the service interfaces for provision, update, deprovision, and last operation; the application adds domain events, listeners, workers, and outboxes according to reliability requirements. When instances, operations, and outbox records are persisted consistently, workers are idempotent, events are ordered per instance, and `last_operation` reads only committed state, the broker can handle the lifecycle reliably even when providers are slow, messages are redelivered, or processes restart.
