# Implementing getLastOperation() for a Service Instance

In the Open Service Broker API (OSB API), a provision, update, or deprovision operation may take longer than a typical HTTP request timeout. When the broker cannot finish immediately, the platform can consent to asynchronous processing, receive a **202 Accepted** response, and continue querying the operation status via the **GET /v2/service_instances/{instance_id}/last_operation** endpoint.

In Spring Cloud Open Service Broker (SCOSB), the broker implements this lookup capability via the **getLastOperation()** method of **ServiceInstanceService**. The method reads the recorded operation status and returns a result using the framework's models. It does not re-execute provisioning or call the provider to start a new update.

This lesson belongs to the **SPRING_CLOUD_SERVICE_BROKER** module and focuses on the last_operation endpoint contract, durable operation persistence, mapping internal states to OSB API states, implementing getLastOperation() with Spring, handling polling, and dealing with errors, retries, restarts, or concurrent requests.

## 1. Why is getLastOperation() needed?

A database creation request might finish in a few seconds, or it might take several minutes to create servers, configure networking, initialize the database, and grant permissions. If the broker holds the HTTP connection open throughout that entire time, the request is prone to timing out at a load balancer, platform, or client.

The OSB API solves this problem with an asynchronous model:

1. The platform sends a provision, update, or deprovision request.
2. The broker validates the request, records the operation, and begins processing.
3. If it cannot finish synchronously, the broker returns **202 Accepted**. The response may contain an operation code to identify the job.
4. The platform calls the **last_operation** endpoint to query status.
5. The broker reads the stored operation state and returns **in progress**, **succeeded**, or **failed**.
6. The platform continues polling until the operation reaches a terminal state.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service broker
    participant DB as Operation store
    participant W as Background worker
    participant S as Service provider

    P->>B: PUT /v2/service_instances/{instance_id}
    B->>DB: Persist operation = IN_PROGRESS
    B-->>P: 202 Accepted + operation ID
    B->>W: Enqueue operation
    W->>S: Create database
    P->>B: GET .../last_operation?operation=op-123
    B->>DB: Read operation state
    DB-->>B: IN_PROGRESS
    B-->>P: 200 OK - in progress
    S-->>W: Provider operation completed
    W->>DB: Persist SUCCEEDED
    P->>B: GET .../last_operation?operation=op-123
    B->>DB: Read operation state
    DB-->>B: SUCCEEDED
    B-->>P: 200 OK - succeeded
~~~

The last_operation endpoint lets the platform know when it can proceed with dependent steps, such as binding an application once the database is ready. If the operation fails, the platform can display the error or ask an operator to intervene.

**getLastOperation() is a status-reading operation.** It must not re-create resources, re-enqueue jobs, or mutate operation state just because the platform polls multiple times.

## 2. The last_operation endpoint in the OSB API

The endpoint for a service instance:

~~~http
GET /v2/service_instances/{instance_id}/last_operation
~~~

The platform can also pass the **operation** query parameter:

~~~http
GET /v2/service_instances/instance-7f31/last_operation?operation=provision-op-123
~~~

| Part | Meaning |
|---|---|
| **instance_id** | ID of the service instance whose status is queried |
| **operation** | Operation code provided or used by the broker to identify the tracked task |
| **GET** | Reads state, produces no side effects |
| Response 200 OK | Returns operation status per the OSB API contract |

**operation** is an optional query parameter. When the platform sends an operation code, the broker must return the status of that specific operation. When no operation code is present, the broker returns the status of the latest eligible operation for the service instance according to the broker's rules and stored data.

The operation code should be treated as an opaque identifier. The platform does not need to understand what information it encodes. The broker may use a UUID, internal code, or another identifier as long as it is stable, unambiguous, and queryable throughout the operation's lifecycle.

Do not rely solely on **instance_id** to store status if an instance can undergo multiple operations over time. A dedicated operation identifier is required to distinguish which provision, update, or deprovision run is being tracked.

### Distinguishing the service instance endpoint from the service binding endpoint

The OSB API has a separate last_operation endpoint for service bindings:

~~~http
GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation
~~~

This endpoint tracks asynchronous binding or unbinding operations. This lesson focuses on **service instances**—that is, provision, update, and deprovision operations. Do not use the instance endpoint in place of the binding endpoint.

## 3. Standard operation states

The OSB API defines three status values that the broker returns in the last_operation response:

| State | Meaning | What the platform should do |
|---|---|---|
| **in progress** | The operation is still executing or has no final outcome yet | Continue polling |
| **succeeded** | The operation completed successfully | Allow the next lifecycle step |
| **failed** | The operation ended with an error | Stop normal polling and handle the error |

Example JSON response:

~~~json
{
  "state": "in progress",
  "description": "Creating PostgreSQL database"
}
~~~

When completed:

~~~json
{
  "state": "succeeded",
  "description": "Database is ready"
}
~~~

When failed:

~~~json
{
  "state": "failed",
  "description": "Provider could not allocate the requested storage"
}
~~~

The **state** field is the core signal the platform uses to decide whether to keep waiting. **description** can provide additional human-readable information about progress or outcomes; do not put stack traces, passwords, tokens, or internal provider details into this field.

The broker can use more internal states, such as **QUEUED**, **VALIDATING**, **PROVISIONING**, **WAITING_FOR_PROVIDER**, **PERSISTING**, **SUCCEEDED**, or **FAILED**. When returning an OSB API response, non-terminal internal states are mapped to **in progress**.

Example mapping table:

| Internal state | OSB API state |
|---|---|
| QUEUED | in progress |
| VALIDATING | in progress |
| PROVISIONING | in progress |
| WAITING_FOR_PROVIDER | in progress |
| UPDATING | in progress |
| DEPROVISIONING | in progress |
| SUCCEEDED | succeeded |
| FAILED | failed |

Do not return an arbitrary internal state like **PROVISIONING** in the **state** field when the OSB API contract only accepts the three standard values.

## 4. Operations must be persisted durably

Operation state should not be stored only in Java variables or in-memory collections. The broker can restart, run across multiple replicas, or be redeployed while the platform continues polling.

An operation record may contain:

| Field | Purpose |
|---|---|
| operation_id | Stable ID the platform can use when polling |
| instance_id | Service instance that owns the operation |
| operation_type | PROVISION, UPDATE, or DEPROVISION |
| state | Internal state of the operation |
| description | Public description containing no secrets |
| service_id | Associated offering |
| source_plan_id | Previous plan before update, if needed |
| target_plan_id | Target plan if the operation changes plans |
| provider_operation_id | Operation ID returned by the provider, if any |
| created_at | Timestamp when the operation was recorded |
| updated_at | Timestamp of the most recent status update |
| completed_at | Completion timestamp |
| version | Record version for optimistic concurrency control |

Example table schema:

~~~sql
CREATE TABLE service_instance_operation (
    operation_id VARCHAR(100) PRIMARY KEY,
    instance_id VARCHAR(100) NOT NULL,
    operation_type VARCHAR(30) NOT NULL,
    state VARCHAR(30) NOT NULL,
    description VARCHAR(500),
    service_id VARCHAR(100) NOT NULL,
    source_plan_id VARCHAR(100),
    target_plan_id VARCHAR(100),
    provider_operation_id VARCHAR(200),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_operation_instance_created
    ON service_instance_operation(instance_id, created_at);
~~~

The schema above is a minimal example. Real applications can add tenant ID, correlation ID, normalized error code, operation retention deadline, and retry metadata. If an operation must store parameters containing secrets for the worker to execute later, use a protected, encrypted store; never put secrets into descriptions or logs.

### Why is operation_id required?

A service instance can undergo multiple operations over its lifetime:

- provision-op-123: create database.
- update-op-456: expand storage.
- deprovision-op-789: delete database.

If only a single last_operation_state field is kept on the instance, a new operation can overwrite an old operation's result while the platform is still polling the old ID. A separate operation table lets the broker look up records accurately and retain necessary history.

You can also store current_operation_id on the service instance record to track the active operation. When the operation finishes, update this pointer inside a transaction or via optimistic locking so a newer operation is not accidentally overwritten.

## 5. Implementing getLastOperation() in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides the **ServiceInstanceService** interface for handling service instance lifecycles. In this interface, the **getLastOperation()** method receives the framework's request model and returns a publisher emitting the status response.

Structurally, the signature looks like:

~~~java
Mono<GetLastServiceOperationResponse> getLastOperation(
        GetLastServiceOperationRequest request);
~~~

Two key models to note:

- **GetLastServiceOperationRequest**: holds the service instance information and the operation code the platform wants to query.
- **GetLastServiceOperationResponse**: holds the operation state and description returned to the platform.

These models live in the instance package of Spring Cloud Open Service Broker. Exact package names, accessors, and builders should be verified against your SCOSB version.

### Example implementation

Suppose the broker already has a reactive repository to read operations:

~~~java
import org.springframework.stereotype.Service;

import org.springframework.cloud.servicebroker.model.instance.GetLastServiceOperationRequest;
import org.springframework.cloud.servicebroker.model.instance.GetLastServiceOperationResponse;
import org.springframework.cloud.servicebroker.model.instance.OperationState;
import reactor.core.publisher.Mono;

@Service
public class LastOperationLookup {

    private final OperationRepository operationRepository;

    public LastOperationLookup(
            OperationRepository operationRepository) {
        this.operationRepository = operationRepository;
    }

    public Mono<GetLastServiceOperationResponse> getLastOperation(
            GetLastServiceOperationRequest request) {

        String instanceId = request.getServiceInstanceId();
        String operationId = request.getOperation();

        Mono<OperationRecord> operation;

        if (operationId != null && !operationId.isBlank()) {
            operation = operationRepository
                    .findByInstanceIdAndOperationId(instanceId, operationId);
        } else {
            operation = operationRepository
                    .findLatestByInstanceId(instanceId);
        }

        return operation
                .switchIfEmpty(Mono.error(
                        new OperationNotFoundException(instanceId, operationId)))
                .map(record -> GetLastServiceOperationResponse.builder()
                        .operationState(toOsbState(record.state()))
                        .description(record.description())
                        .build());
    }

    private OperationState toOsbState(OperationStatus state) {
        return switch (state) {
            case QUEUED, VALIDATING, PROVISIONING,
                 UPDATING, DEPROVISIONING, WAITING_FOR_PROVIDER ->
                    OperationState.IN_PROGRESS;
            case SUCCEEDED -> OperationState.SUCCEEDED;
            case FAILED -> OperationState.FAILED;
        };
    }
}
~~~

This is an illustrative component for the status lookup logic. In a complete implementation, the **getLastOperation()** method on the **ServiceInstanceService** implementation class can delegate to this component; the remaining lifecycle methods of the interface must still be implemented per your SCOSB version. Exact enum types, constructors, accessors, and builder methods may differ across SCOSB versions; check your project dependency's Javadoc before copying code verbatim.

Key implementation points:

1. Extract **instanceId** from the framework request.
2. If **operationId** is present, look up the exact operation belonging to that instance.
3. If no operation ID is provided, retrieve the latest operation according to broker rules.
4. Map the internal state to one of the three OSB API states.
5. Return the response without calling the provider or creating a new operation.

The repository should return **Mono<OperationRecord>** to fit the reactive service. If using blocking JDBC/JPA, wrap reads in **Mono.fromCallable()** and schedule them on **Schedulers.boundedElastic()**; never run blocking queries directly on the WebFlux event loop.

## 6. Designing operation lookups scoped to the right instance

A serious bug is looking up an operation solely by operation ID without checking the instance ID. That can allow callers to query an operation belonging to another resource if they know or guess the operation code.

The repository should support scoped queries:

~~~java
public interface OperationRepository {

    Mono<OperationRecord> findByInstanceIdAndOperationId(
            String instanceId,
            String operationId);

    Mono<OperationRecord> findLatestByInstanceId(
            String instanceId);
}
~~~

When the platform sends both instance ID and operation, the query condition must match both. When no operation ID is provided, the repository can retrieve the instance's latest operation by timestamp or stored sequence version.

Define clearly what counts as the latest operation. For example, an instance just finished a successful update operation, yet a stale polling request asks about the provision operation. If the request carries the provision code, the broker must return the provision result; it must not return the update status simply because the update is newer.

Before returning a result, the broker must also verify that the caller/platform is authorized to access the instance using the deployment environment's authentication and authorization mechanisms. Hard-to-guess operation IDs do not replace authorization.

## 7. Persisting state and asynchronous worker processing

A common design saves the operation first and lets a worker perform the provider call:

~~~mermaid
flowchart TD
    A["Receive provision/update/delete request"] --> B["Validate and authorize"]
    B --> C["Create operation ID"]
    C --> D["Transaction: save operation + outbox event"]
    D --> E["Return 202 Accepted"]
    D --> F["Outbox publisher"]
    F --> G["Background worker"]
    G --> H["Call provider"]
    H --> I{"Provider result"}
    I -->|"Running"| J["Save IN_PROGRESS"]
    I -->|"Succeeded"| K["Save SUCCEEDED"]
    I -->|"Failed"| L["Save FAILED"]
    J --> G
    M["Platform polling"] --> N["getLastOperation()"]
    N --> O["Read operation store"]
    O --> P["Return state per OSB API"]
~~~

If the broker writes the operation to the database but enqueuing the message fails, the work can be lost. Conversely, if the message is sent but the transaction saving the operation rolls back, the worker may run an operation the broker cannot look up. The **transactional outbox** pattern mitigates this risk by writing both the operation and the outbox event in the same transaction; a separate publisher reads the outbox and dispatches the job to the queue.

The worker should update state in a sensible order:

1. Read the operation and verify it is still eligible to run.
2. Mark it as executing or keep it in IN_PROGRESS.
3. Call the provider with an idempotency key or provider operation ID if supported.
4. If the provider reports it is still processing, store the provider operation ID and continue tracking.
5. When the provider finishes, update the final state along with resource metadata.
6. On failure, classify the error and persist FAILED or a reconciliation-needed state per design.

**getLastOperation()** only reads data already recorded by the worker. Do not have the polling endpoint call the provider directly each time the platform asks, because polling volume can be high and put excessive load on the provider.

## 8. Operation lifecycles for provision, update, and deprovision

The same last_operation endpoint serves multiple operation types. The record needs an operation type so the broker knows which business workflow that status belongs to.

| Operation type | Starts when | Success criteria |
|---|---|---|
| PROVISION | Platform requests creating a service instance | Provider created the resource and broker saved the provider resource ID and required config |
| UPDATE | Platform requests changing configuration or plan | Provider confirmed the change and broker saved the new plan/configuration |
| DEPROVISION | Platform requests deleting a service instance | Resources are released or deletion is confirmed per provider contract |

An operation may only be marked **SUCCEEDED** once all required business steps have finished. For instance, if the provider created the database but the broker has not persisted the resource ID yet, the broker must not report success. Reporting success prematurely allows the platform to issue a bind while the broker cannot locate the resource.

Similarly, deprovision only succeeds after the broker confirms the resources have been released per policy. If the provider reports deletion is still running or dependent resources remain, the operation must remain IN_PROGRESS or follow the designed error-handling flow.

### Operation state diagram

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> IN_PROGRESS: Worker claims operation
    IN_PROGRESS --> IN_PROGRESS: Provider still processing
    IN_PROGRESS --> SUCCEEDED: Provider and broker state committed
    IN_PROGRESS --> FAILED: Terminal error
    IN_PROGRESS --> RECONCILIATION_REQUIRED: Outcome is uncertain
    RECONCILIATION_REQUIRED --> IN_PROGRESS: Reconcile and resume
    RECONCILIATION_REQUIRED --> SUCCEEDED: Provider confirms completion
    RECONCILIATION_REQUIRED --> FAILED: Confirmed unrecoverable failure
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

**RECONCILIATION_REQUIRED** is an illustrative internal state. When returning to the platform, the broker must map this state to **in progress** if no final outcome exists yet and recovery is still underway. Never return this internal value directly in an OSB response.

## 9. Handling polling while an operation is running

The platform may call last_operation many times while the worker is processing. Therefore, the implementation needs these properties:

- Fast queries reading only from the operation store or an appropriate cache.
- Do not hold long-lived locks on transactions updating resources.
- Do not call the provider or produce side effects on each poll.
- Return the same state when the operation has not changed.
- Once the operation enters a terminal state, subsequent polls return that operation's final outcome.
- When the request specifies an operation ID, always return that requested operation.

A polling cycle might unfold like this:

~~~text
t0: Platform sends provision
t1: Broker returns 202 Accepted, operation=op-123
t2: GET last_operation?operation=op-123 -> in progress
t3: GET last_operation?operation=op-123 -> in progress
t4: Provider finishes, worker saves SUCCEEDED
t5: GET last_operation?operation=op-123 -> succeeded
t6: Platform proceeds to bind application
~~~

Polling intervals are governed by the platform according to its policies. The broker must serve polls reliably and may apply sensible rate limiting at the gateway, but should not assume all platforms poll on the same cadence.

If polling spikes, status responses can be cached very briefly or served from a suitable read replica. However, caching must not cause the platform to keep seeing **in progress** for too long after the operation finishes. For terminal states, data consistency must be sufficient so subsequent requests observe the final outcome.

## 10. Handling missing operations or missing instances

Several cases must be distinguished:

- **instance_id** does not exist in the broker store.
- The instance exists, but the requested operation ID does not belong to that instance.
- The request omits operation ID and the instance has no operations yet.
- The operation has been cold-archived or expired past history retention.
- The caller is not authorized to access the instance.

Do not return a default **succeeded** state when an operation is not found. Doing so can mislead the platform into thinking provisioning or updating completed.

The broker must map missing and unauthorized cases to errors conforming to the OSB API, API version, and SCOSB exception mapping. Do not synthesize dummy operations or return fabricated descriptions. In particular, never reveal that an instance belongs to another tenant just because a caller supplied a valid ID.

The operation history retention policy should be clearly defined. You can retain the most recent operation longer than older records, or keep minimal metadata to answer late polling requests. Do not delete active operations. When purging terminal operations, account for how long the platform may still poll and investigation needs.

## 11. State synchronization and error handling

An operation can encounter failures at multiple points:

| Situation | How to handle |
|---|---|
| Worker has not received message | Keep QUEUED/IN_PROGRESS; publisher continues processing outbox |
| Provider is executing | Keep IN_PROGRESS; save provider operation ID |
| Provider times out | Do not immediately conclude failure; check provider state before retrying |
| Provider reports unrecoverable error | Save FAILED and a normalized description |
| Provider succeeded before broker saved result | Reconcile using provider resource/operation ID |
| Broker restarts | Read active operations from the database and resume workers |
| Two workers receive the same operation | Use claim/lease or optimistic locking so only one worker owns it at a time |
| Platform polls continuously | Return fast reads, apply appropriate rate limiting |
| Operation is already terminal | Keep the final state stable |

Do not transition an operation from FAILED back to IN_PROGRESS simply because the platform keeps polling. Business retries are a decision of the worker or operational process, not a side effect of GET last_operation.

### A timeout does not mean the provider did not execute

Suppose the broker sends a command to increase storage to the provider. The provider applies the change successfully, but the response is lost on the network. The broker sees a timeout and does not know the outcome for sure. If the worker resends the command and the provider lacks idempotency, the resource may be modified twice or incur unintended changes.

Safe handling procedure:

1. Save a provider operation ID or idempotency key when sending the request.
2. On timeout, query provider state using the saved identifier.
3. If the provider already completed, update the broker operation to SUCCEEDED.
4. If the provider is still running, continue monitoring.
5. Only consider retrying if the provider confirms it was not executed.
6. If indeterminate, retain an internal reconciliation-needed state and never report false success.

## 12. Idempotency and duplicate requests

The platform may resend provision/update/delete requests if it did not receive the initial response. The broker must ensure retries do not create unintended duplicate operations or resources.

Information to persist:

- instance ID.
- operation ID.
- operation type.
- service ID and plan ID.
- normalized request fingerprint.
- provider operation ID.
- state and outcome.

When receiving a retry, the broker checks existing operations. If the request has identical content and the operation is still running, the broker can return the existing response/operation per contract. If the operation already succeeded, the broker returns the corresponding result rather than re-executing side effects.

**getLastOperation() is not a retry endpoint.** The platform calls it solely to read progress. If an operation FAILED, creating a new operation or retrying must go through an appropriate business flow with state and permission checks.

## 13. Example tests for getLastOperation()

Test the service layer for running, succeeded, failed, missing, and wrong-instance lookup scenarios. The example below uses JUnit, Mockito, and Reactor StepVerifier:

~~~java
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import org.springframework.cloud.servicebroker.model.instance.GetLastServiceOperationRequest;
import org.springframework.cloud.servicebroker.model.instance.OperationState;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class BrokerServiceInstanceServiceTest {

    private final OperationRepository repository =
            Mockito.mock(OperationRepository.class);

    private final LastOperationLookup service =
            new LastOperationLookup(repository);

    @Test
    void returnsInProgressForRunningOperation() {
        var request = GetLastServiceOperationRequest.builder()
                .serviceInstanceId("instance-7f31")
                .operation("op-123")
                .build();

        when(repository.findByInstanceIdAndOperationId(
                "instance-7f31", "op-123"))
                .thenReturn(Mono.just(OperationRecord.inProgress(
                        "instance-7f31", "op-123")));

        StepVerifier.create(service.getLastOperation(request))
                .expectNextMatches(response ->
                        response.getOperationState()
                                == OperationState.IN_PROGRESS)
                .verifyComplete();
    }

    @Test
    void returnsSucceededForCompletedOperation() {
        var request = GetLastServiceOperationRequest.builder()
                .serviceInstanceId("instance-7f31")
                .operation("op-123")
                .build();

        when(repository.findByInstanceIdAndOperationId(
                "instance-7f31", "op-123"))
                .thenReturn(Mono.just(OperationRecord.succeeded(
                        "instance-7f31", "op-123")));

        StepVerifier.create(service.getLastOperation(request))
                .expectNextMatches(response ->
                        response.getOperationState()
                                == OperationState.SUCCEEDED)
                .verifyComplete();
    }
}
~~~

This is an illustrative example where **OperationRecord.inProgress()** and **OperationRecord.succeeded()** are factory methods of a hypothetical internal model. Request builders and response accessors must be checked against the SCOSB version used in your project.

The test suite should be expanded to verify:

| Case | Expected outcome |
|---|---|
| Operation is QUEUED | Response state is in progress |
| Operation is running | Response state is in progress |
| Operation succeeded | Response state is succeeded |
| Operation failed | Response state is failed |
| Operation ID provided | Repository queries the exact instance and operation |
| No operation ID provided | Repository fetches the latest operation per rule |
| Operation belongs to another instance | Does not return that operation's data |
| Instance does not exist | Returns error per OSB API mapping |
| Repeated polling | Causes no side effects or worker enqueues |
| Worker updates state concurrently with polling | Response reflects a consistent snapshot |
| Provider timeout | Operation is not marked FAILED when outcome is unknown |
| Broker restart | Running operation can still be polled |

In addition to unit tests, add HTTP integration tests for the last_operation endpoint. Send requests through the SCOSB controller to verify path, operation query parameter, HTTP status, JSON response, and exception mapping.

## 14. Securing and operating the polling endpoint

The last_operation endpoint may be called frequently and carries resource status information. The broker should apply:

- Authenticate the platform using the configured mechanism.
- Verify access permissions for the instance and operation.
- Query by the instance ID and operation ID pair.
- Never include provider credentials, secrets, or raw exceptions in description.
- Rate-limit polling to avoid overloading the operation store.
- Log correlation ID, operation ID, and lookup results per security policy.
- Monitor active operation count, operation age, overdue operations, and FAILED rate.
- Alert when operations stay IN_PROGRESS beyond expected thresholds.
- Retain operation history long enough for polling and investigation.

Metrics to track:

| Metric | Meaning |
|---|---|
| broker_operations_in_progress | Number of currently running operations |
| broker_operation_duration_seconds | Duration from start to completion |
| broker_operation_failures_total | Total number of failed operations |
| broker_last_operation_requests_total | Number of polling requests |
| broker_operation_stale_total | Number of operations exceeding expected processing time |

Metric names are suggestions for the broker's observability system, not mandatory names in the OSB API.

## 15. Practical implementation workflow

When adding getLastOperation() to a broker, you can proceed in this order:

1. Identify which workflows require asynchrony: provision, update, or deprovision.
2. Define stable operation IDs and operation types.
3. Design the operation store with status, timestamps, instance ID, and provider operation ID.
4. Create a repository supporting queries by instance and operation.
5. Build state mapping from internal states to the three OSB API values.
6. Implement **getLastOperation()** in **ServiceInstanceService**.
7. Ensure writing the operation and enqueuing the worker are consistent, preferring a transactional outbox.
8. Update the worker to persist status and final outcomes.
9. Test polling, errors, restarts, retries, and concurrent requests.
10. Verify HTTP integration with the target platform and monitor metrics in operation.

There is no need to call the provider on every poll. Status lookups must rely on the operation store updated by workers; provider calls belong to the worker or reconciliation process.

## Conclusion

**getLastOperation()** is the bridge between the broker's asynchronous processing and the platform's polling mechanism. The platform sends requests to create, update, or deprovision a service instance; the broker records the operation, handles the provider in the background, and exposes status via **GET /v2/service_instances/{instance_id}/last_operation**. In Spring Cloud Open Service Broker, implementing this method via **ServiceInstanceService**, reading the operation by instance ID and operation ID, and mapping internal states to **in progress**, **succeeded**, or **failed** enables reliable progress tracking when operations are durably persisted, idempotent, restart-resilient, and access-controlled—without holding HTTP connections open while the provider works.

## References

- [Open Service Broker API Specification](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md) — last_operation endpoint, operation query parameter, and operation states.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — ServiceInstanceService and request/response models.
- [Spring Cloud Open Service Broker — ServiceInstanceService API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/service/ServiceInstanceService.html) — contract for handling service instance lifecycle.
- [Spring Cloud Open Service Broker — GetLastServiceOperationResponse API](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/apidocs/org/springframework/cloud/servicebroker/model/instance/GetLastServiceOperationResponse.html) — operation status response.
