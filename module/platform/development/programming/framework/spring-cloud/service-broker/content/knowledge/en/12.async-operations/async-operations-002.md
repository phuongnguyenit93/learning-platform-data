# accepts_incomplete and When to Return AsyncRequired

## Context

A service broker following the Open Service Broker API (OSB API) may need considerable time to provision, update, or deprovision resources. For example, creating a database cluster can take several minutes; upgrading a plan may require resizing nodes; deprovisioning an instance may have to delete volumes, network policies, and many dependent resources. If the broker holds the HTTP connection open until all work completes, the request can exceed the timeout of the Platform, proxy, or load balancer.

The OSB API defines an asynchronous operation mechanism so the broker can accept a request, return an early response, and continue processing in a background worker. However, the Platform must explicitly indicate whether it accepts this processing model. The **accepts_incomplete=true** query parameter is that signal.

If an operation requires asynchronous processing but the Platform does not send accepts_incomplete=true, the broker must reject the request with HTTP **422 Unprocessable Entity** and error code **AsyncRequired**. This rule protects the contract between both sides: the Platform is not caught off guard when a request that appeared finished keeps running in the background.

In the SPRING_CLOUD_SERVICE_BROKER module, this is an important part of service instance lifecycle management, operation state, retries, idempotency, and integration with providers such as Cloud Foundry or Kubernetes.

## 1. Meaning of accepts_incomplete

accepts_incomplete is a query parameter on an OSB API request indicating that the Platform accepts the broker returning before the lifecycle operation completes. A value of true allows the broker to use an asynchronous operation if needed.

Example:

~~~http
PUT /v2/service_instances/db-instance-42?accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
Content-Type: application/json

{
  "service_id": "postgres-service",
  "plan_id": "ha-plan",
  "organization_guid": "org-123",
  "space_guid": "space-456"
}
~~~

The Platform is telling the broker that it can receive an asynchronous response and track progress afterward. The broker still retains the right to complete synchronously if the actual operation is fast enough.

### It is consent, not a command

Three rules must be distinguished:

1. **Without accepts_incomplete=true:** the Platform has not consented to an asynchronous operation for that request.
2. **With accepts_incomplete=true:** the Platform allows the broker to return an asynchronous response if the operation requires background processing.
3. **Having accepts_incomplete=true does not force the broker to run in the background:** if the broker can finish immediately, it may still return a synchronous success response.

Therefore, this query parameter is not an option requiring the broker to always spawn a worker, not an idempotency key, and not an indicator that the request has already succeeded. It only expresses the ability to accept an incomplete operation at the moment the initial response is returned.

An omitted or false value is treated as the Platform not consenting to asynchronous processing. The broker must not assume the Platform always supports asynchronous operations merely because a prior request sent true.

## 2. Which operations use accepts_incomplete?

In the OSB API, the standard asynchronous operation mechanism focuses on service instance lifecycle operations:

| Operation | HTTP endpoint | Asynchronous capability |
|---|---|---|
| Provision | PUT /v2/service_instances/{instance_id} | Yes |
| Update | PATCH /v2/service_instances/{instance_id} | Yes |
| Deprovision | DELETE /v2/service_instances/{instance_id} | Yes |
| Read operation status | GET /v2/service_instances/{instance_id}/last_operation | Used for polling, not an async-initiating operation |
| Read catalog | GET /v2/catalog | Read request, does not use accepts_incomplete |
| Create binding / delete binding | Corresponding service_bindings endpoints | Standard async instance operation mechanism does not apply by default |

For bindings or Platform-specific extensions, verify the exact contract version being integrated. Do not mechanically add accepts_incomplete to every endpoint. Both broker and Platform must agree on which endpoints support asynchronous operations.

Provision example:

~~~http
PUT /v2/service_instances/db-instance-42?accepts_incomplete=true
~~~

Update example:

~~~http
PATCH /v2/service_instances/db-instance-42?accepts_incomplete=true
~~~

Deprovision example:

~~~http
DELETE /v2/service_instances/db-instance-42?accepts_incomplete=true
~~~

If a request arrives at an endpoint that does not support this query parameter, the broker should not expand its semantics on its own. Keep the exact OSB API contract the broker advertises.

## 3. Deciding between synchronous and asynchronous

The broker should decide based on the actual nature of the operation, not solely on whether the query parameter is present.

| Condition | Appropriate behavior |
|---|---|
| Operation can finish within the current request | Process synchronously and return a success response |
| Operation needs background processing, Platform sends accepts_incomplete=true | Create operation, return 202 Accepted, and continue processing |
| Operation needs background processing, Platform does not send true | Return 422 Unprocessable Entity with error AsyncRequired |
| Request has invalid data or is unauthorized | Return the appropriate error such as 400, 401, 403, or corresponding OSB API error |

Importantly, the broker must not return 202 when the Platform has not consented. Nor should it return 422 AsyncRequired if the operation can finish synchronously and the broker chooses to complete it immediately.

### Decision diagram

~~~mermaid
flowchart TD
    A[Receive instance lifecycle request] --> B[Validate request and API version]
    B --> C[Check state, plan, and provider capability]
    C --> D{Can complete synchronously?}
    D -->|Yes| E[Execute and verify operation]
    E --> F[Return success response]
    D -->|No| G{accepts_incomplete=true?}
    G -->|No| H[Return 422 AsyncRequired]
    G -->|Yes| I[Record operation and outbox]
    I --> J[Return 202 Accepted]
    J --> K[Worker continues processing]
    K --> L[Platform polls last_operation]
~~~

### Do not trigger side effects before returning AsyncRequired

If the broker knows immediately that the operation requires background processing while the Platform has not consented, the broker should return AsyncRequired before creating resources, recording an active operation, or sending an irreversible command to the provider.

For example, do not create a database cluster and only then discover the request lacks accepts_incomplete=true and return 422. Otherwise, the Platform might resend the request differently while the first cluster still exists, causing duplicate resources and inconsistent state.

If processing duration can only be determined after calling the provider, the broker needs a preflight stage or cancellable operation. A rejected request must never silently keep running in the background. Preparatory steps with side effects must have clear cleanup/compensation mechanisms.

## 4. When 422 AsyncRequired must be returned

The broker returns this error when both conditions hold:

- The operation cannot or should not finish within the current HTTP request given time limits and provider capabilities.
- The Platform did not declare accepts_incomplete=true.

The HTTP status is 422 Unprocessable Entity. The error code in the JSON body is AsyncRequired. The description should explain that the operation requires asynchronous processing and the Platform should resend the request with accepts_incomplete=true if it supports it.

Example:

~~~http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": "AsyncRequired",
  "description": "Provisioning this service requires asynchronous processing. Retry with accepts_incomplete=true if the Platform supports incomplete operations."
}
~~~

AsyncRequired is a protocol error code, not an operation state name. Nor does it mean the provider has started provisioning. A request rejected at this step has not been accepted for background execution.

### Distinguishing from other errors

| Situation | Typical HTTP status | Error code/meaning |
|---|---|---|
| Request missing required fields or malformed | 400 Bad Request | Invalid request payload |
| Caller unauthenticated | 401 Unauthorized | Missing or invalid credentials |
| Caller lacks permission | 403 Forbidden | Action not allowed |
| Instance ID already exists with conflicting configuration | 409 Conflict | Conflicting current state |
| Operation requires async but Platform has not consented | 422 Unprocessable Entity | AsyncRequired |
| Provider encounters unexpected failure | 5xx or appropriate error | Execution failure, not AsyncRequired |

Do not use 202 Accepted instead of 422 when the Platform has not consented to an asynchronous operation. Do not use 500 to signal a protocol condition that the Platform can fix by resending the request with the right query parameter.

## 5. How does the Platform handle AsyncRequired?

Upon receiving 422 with error AsyncRequired, the Platform knows the broker requires asynchronous processing to complete the operation. If the Platform supports incomplete operations, it can resend the request with accepts_incomplete=true.

Retry flow:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant W as Worker

    P->>B: PUT /service_instances/id (no accepts_incomplete)
    B->>B: Determine provision requires background processing
    B-->>P: 422 AsyncRequired
    Note over P: Platform checks its async support capability
    P->>B: PUT /service_instances/id?accepts_incomplete=true
    B->>B: Validate and record operation
    B-->>P: 202 Accepted + operation
    B->>W: Dispatch provision job
    W->>B: Update status
    P->>B: GET /last_operation
    B-->>P: in progress or succeeded/failed
~~~

The Platform should not automatically append accepts_incomplete=true in every situation without checking its own capabilities. The query parameter expresses the Platform's consent; the broker must not override that decision.

If the Platform does not support async or cannot track operations, it cannot complete an operation requiring background processing via this flow. In that case, the selected plan, parameters, or operational policy must change so the operation can complete synchronously, or the Platform must be upgraded to support incomplete operations.

## 6. 202 response and operation

When the request includes accepts_incomplete=true and the broker decides to process in the background, the broker persists the job durably and returns 202 Accepted. The response may include an operation key to distinguish the execution and support polling.

Example:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operation": "provision-7f31a9"
}
~~~

The operation key is an opaque identifier managed by the broker. It should not contain sensitive information or expose internal structure. If the broker needs to distinguish multiple operations on the same instance, the key must be unique within the lookup scope and persisted durably.

### Polling last_operation

After the 202 response, the Platform calls the last_operation endpoint to fetch status:

~~~http
GET /v2/service_instances/db-instance-42/last_operation?operation=provision-7f31a9 HTTP/1.1
X-Broker-API-Version: 2.17
Authorization: Basic <broker-credentials>
~~~

Example response while processing:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "state": "in progress",
  "description": "Creating the database cluster"
}
~~~

Example response on completion:

~~~json
{
  "state": "succeeded",
  "description": "Database cluster is ready"
}
~~~

Or on failure:

~~~json
{
  "state": "failed",
  "description": "The provider could not allocate the requested storage"
}
~~~

The broker must return status based on the stored operation, not on an in-memory variable of a single replica. The Platform may send polling requests to any broker replica; therefore, state must be shared via a database or durable store.

If the broker returns an operation key in the initial response, it must support looking up the corresponding operation per the contract. If it omits the key, the broker must ensure the last_operation lookup rule is unambiguous for that instance. When multiple operations or retries occur, an operation key helps avoid confusing the previous run's result with the current one.

## 7. Designing state and storing operations

An asynchronous operation needs clear status, creation timestamp, operation type, and a link to the instance.

Example data model:

~~~text
ServiceOperation
  operationId
  platformId
  instanceId
  operationType
  requestFingerprint
  state
  phase
  description
  createdAt
  updatedAt
  completedAt
  retryCount
  providerRequestId
  errorCode

ServiceInstance
  platformId
  instanceId
  serviceId
  planId
  lifecycleState
  currentOperationId
  providerResourceId
~~~

A minimal state machine:

| State | Meaning |
|---|---|
| ACCEPTED | Broker accepted the request and recorded the operation |
| IN_PROGRESS | Worker is executing |
| SUCCEEDED | Operation completed and was verified |
| FAILED | Operation failed and cannot continue automatically |
| COMPENSATING | Broker is running compensation/cleanup steps after a failure |

Internal state names can differ from the values returned by the OSB API. The broker must map internal states to the state field in last_operation per the contract, such as in progress, succeeded, or failed.

### Transactional outbox

For background processing, the broker should write the operation record and the outbox event in the same database transaction:

1. Validate the instance and request acceptance conditions.
2. Create the operation in ACCEPTED state.
3. Update the instance to PROVISIONING, UPDATING, or DEPROVISIONING.
4. Write an outbox event containing the operation ID.
5. Commit the transaction.
6. The publisher forwards the event to the queue.
7. The worker receives the event and executes the provider operation.

This design prevents the case where the database records the operation but the queue command is lost. The publisher may send duplicates; the worker must be idempotent so processing an event multiple times does not create duplicate side effects.

## 8. Idempotency when the Platform resends a request

A request may be resent because the Platform timed out or missed the 202 response. The broker must determine whether the new request is a retry of an existing operation or a different request.

The fingerprint can be based on:

- Platform ID and instance ID.
- Operation type: provision, update, or deprovision.
- Service ID, plan ID, and normalized parameters.
- Meaningful previous values or source version.
- Request attributes that affect the outcome.

Handling rules:

- If the fingerprint matches and the operation is running, return the existing operation details.
- If the fingerprint matches and the operation already succeeded, return an idempotent result per the contract.
- If the same instance receives a request with a different intent while an operation is running, return an appropriate conflict or operation-in-progress error.
- If the previous request was rejected with AsyncRequired, there is no running operation; a retry with accepts_incomplete=true can create a new operation.
- If the provider already performed side effects before the broker saved the result, reconcile provider state before calling again.

Do not use accepts_incomplete as an idempotency key. The query parameter only indicates that the Platform accepts background processing; it does not identify a unique request.

## 9. Integration in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides request models and response models for service instance operations. The application can read the accepts-incomplete flag from the corresponding request object, decide whether to complete synchronously or create an asynchronous operation, and return the response model for the framework to map to HTTP.

Accessor names and response types may vary across dependency versions. Use the API of the installed version; the examples below illustrate the processing logic.

~~~java
CreateServiceInstanceResponse createServiceInstance(
        CreateServiceInstanceRequest request) {

    var command = provisionCommandFactory.from(request);
    var decision = provisioningPolicy.evaluate(command);

    if (decision.requiresAsync() && !request.isAcceptsIncomplete()) {
        throw new AsyncRequiredException(
                "Provisioning requires accepts_incomplete=true");
    }

    if (!decision.requiresAsync()) {
        var result = provisioningService.provisionSynchronously(command);
        return CreateServiceInstanceResponse.builder()
                .dashboardUrl(result.dashboardUrl())
                .build();
    }

    var operation = operationService.acceptProvision(command);
    return CreateServiceInstanceResponse.builder()
            .async(true)
            .operation(operation.id())
            .build();
}
~~~

This is illustrative modeling code and does not claim AsyncRequiredException is the built-in class name in every version. If the framework provides a dedicated exception for AsyncRequired, use that exception so the framework maps HTTP 422 and the error code properly. Otherwise, configure an exception handler following the OSB API contract.

### Applying to update and deprovision

The same principle applies to update and deprovision:

~~~java
if (updateRequiresAsync(command) && !request.isAcceptsIncomplete()) {
    throw asyncRequired();
}

if (updateRequiresAsync(command)) {
    var operation = updateService.accept(command);
    return UpdateServiceInstanceResponse.builder()
            .async(true)
            .operation(operation.id())
            .build();
}

return updateServiceInstanceSynchronously(command);
~~~

~~~java
if (deprovisionRequiresAsync(command) && !request.isAcceptsIncomplete()) {
    throw asyncRequired();
}

if (deprovisionRequiresAsync(command)) {
    var operation = deprovisionService.accept(command);
    return DeleteServiceInstanceResponse.builder()
            .async(true)
            .operation(operation.id())
            .build();
}

return deprovisionSynchronously(command);
~~~

Response builder and method names should be verified against your exact version of Spring Cloud Open Service Broker. The architectural point remains unchanged: verify consent before creating an operation, persist state durably, and only then return an async response.

### Separating policy from the provider adapter

ProvisioningPolicy or UpdatePolicy decides whether a request can complete synchronously or requires background processing. The provider adapter supplies capability information and executes commands, but it should not bypass the Platform's consent on its own.

Example:

| Layer | Responsibility |
|---|---|
| OSB service implementation | Read request and accepts_incomplete |
| Operation policy | Determine whether the operation requires async |
| Application service | Create operations and orchestrate lifecycle |
| Repository/outbox | Persist operations and work durably |
| Worker | Execute background tasks |
| Provider adapter | Call Cloud API or Kubernetes API |
| Last operation service | Return status for Platform polling |

## 10. Error handling and operational limits

The broker must distinguish errors occurring before accepting an operation from errors occurring while the operation is running.

| Timing | Example | How to respond |
|---|---|---|
| Before accepting request | Missing header, invalid JSON, unauthorized | Corresponding HTTP 4xx |
| Before starting async | Async required but Platform has not consented | 422 AsyncRequired |
| After returning 202 | Provider timeout or quota changed | Update operation to failed or retry per policy |
| During cleanup/compensation | Deleting secondary resource fails | Keep state requiring reconciliation and alert operators |

Once 202 has been returned, the initial response cannot be replaced with a new HTTP error. The broker must record the error on the operation and let the Platform receive the result via last_operation. The description should be helpful without containing stack traces, credentials, SQL, or sensitive infrastructure details.

Workers need appropriate timeouts, bounded retries, backoff, circuit breakers, and dead-letter handling. Do not retry configuration or permission errors indefinitely. When retrying, verify that the operation is still valid and the instance has not been superseded by another operation.

## 11. Testing accepts_incomplete and AsyncRequired

Key tests must verify both the HTTP response and whether the broker caused any side effects.

| Case | Expected outcome |
|---|---|
| accepts_incomplete omitted, operation can complete synchronously | Return synchronous success response |
| accepts_incomplete omitted, operation requires async | 422 with error AsyncRequired |
| accepts_incomplete=true, operation can complete synchronously | May return synchronous success response |
| accepts_incomplete=true, operation needs async | 202 and operation reference |
| accepts_incomplete=false, operation needs async | 422 AsyncRequired |
| Malformed query parameter | Request rejected as invalid request |
| Retry after AsyncRequired with true | Creates one valid operation, no side effects from rejected attempt |
| Retry same request after 202 | Does not create duplicate operation or resources |
| Operation polling | Correctly returns in progress/succeeded/failed |
| Worker fails after 202 | Persists failed status and sanitized description |
| Broker restart | Worker can resume from saved operation/checkpoint |
| Two concurrent requests | Does not create two conflicting operations for the same instance |

### Verifying zero side effects when returning AsyncRequired

This is an especially important test:

1. Send a provision request without accepts_incomplete=true.
2. Mock the policy/provider to indicate the operation requires async.
3. Verify the response is 422 and the error is AsyncRequired.
4. Verify the operation repository has no accepted operation.
5. Verify the outbox has no provision event.
6. Verify the provider adapter has not created any resource.

This test prevents a common bug: the broker returns AsyncRequired while a worker still runs because an event was already emitted.

## 12. Common implementation mistakes

### Treating accepts_incomplete=true as mandatory async

The query parameter permits an asynchronous operation; it does not require the broker to always use a worker. If the operation finishes fast, a synchronous response is still valid.

### Starting provisioning before returning AsyncRequired

This creates side effects even though the request was rejected. Evaluate execution capability before creating an operation or calling the provider.

### Returning 202 when the query parameter is absent

The Platform may not poll and will not know work is still running. When async is required but not consented to, return 422 AsyncRequired.

### Storing operations only in memory

The broker may have multiple replicas or restart. Operations must be persisted durably so last_operation behaves consistently.

### Using AsyncRequired for all slow-processing errors

Only use this error when the operation genuinely requires an asynchronous operation and the Platform has not consented. Provider errors, exhausted quotas, or bad requests must be classified by their actual root cause.

### Confusing reactive with OSB asynchronous operations

Mono or CompletableFuture can prevent an HTTP request from blocking a thread, but if the response is only returned after the task completes, it is still synchronous processing under the OSB contract. An async operation requires the initial response to conclude while work continues and can be polled.

## 13. Implementation checklist

- [ ] Identify instance lifecycle endpoints that support asynchronous operations.
- [ ] Read accepts_incomplete from the request model of the exact framework version.
- [ ] Treat missing or false as the Platform not consenting to async.
- [ ] Complete synchronously when possible and return a normal success response.
- [ ] If async is required without consent, return 422 with error AsyncRequired.
- [ ] Do not create resources, operations, or queue events before returning AsyncRequired.
- [ ] If the Platform consents to async, persist the operation and outbox before returning 202.
- [ ] Provide consistent operation references and last_operation endpoint.
- [ ] Persist operation state durably to support polling across multiple replicas.
- [ ] Ensure retries and worker deliveries are idempotent.
- [ ] Normalize post-202 failures into failed operation state.
- [ ] Include tests confirming AsyncRequired produces no side effects.
- [ ] Do not confuse reactive execution with OSB asynchronous operations.

## Conclusion

accepts_incomplete=true is how the Platform informs the broker that it accepts a service instance lifecycle operation continuing after the initial HTTP response. The broker should process synchronously when possible; when background execution is required and the Platform has not consented, the broker must return 422 Unprocessable Entity with error AsyncRequired and leave no side effects. When the Platform resends the request with accepts_incomplete=true, the broker can create a persistent operation, return 202 Accepted, and expose status via last_operation. Respecting this consent boundary helps the service broker avoid unexpected background work while keeping retries, idempotency, and state consistent across the Platform, Spring Cloud, and the provider.
