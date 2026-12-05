# HTTP 422 for AsyncRequired and Unprocessable Cases

The Open Service Broker API (OSB API) uses HTTP 422 Unprocessable Entity to represent requests that are structurally valid but cannot be processed by the broker under the conditions or capabilities defined by the protocol. The most important case is **AsyncRequired**: the broker can only complete an operation via asynchronous processing, while the platform has not permitted that mode of execution.

For a service broker built with Spring Cloud Open Service Broker, choosing the right HTTP status and OSB error code helps the platform know whether to fix the request, wait for an operation, retry, or handle a dependency outage. Do not lump every business error into 422. Malformed JSON, an operation in progress, an unauthorized caller, and an unavailable backend each have different causes and recovery paths.

## 1. Meaning of HTTP 422 in OSB

HTTP 422 indicates that the server understands the request content and the syntax may be valid, but it cannot fulfill the request under current conditions or contract constraints. OSB adds an error code in the body so the client can identify the specific reason.

The error response typically has the structure:

~~~json
{
  "error": "AsyncRequired",
  "description": "This operation requires asynchronous processing. Please resend with accepts_incomplete=true."
}
~~~

The **error** field is a machine-processable error code; **description** is short text helping operators or clients understand the situation. The description content must not contain stack traces, SQL, tokens, credentials, or internal infrastructure details.

Do not assume every "business-invalid" error must return 422. Use the status and error code matching the exact case defined by OSB and the protocol version supported by the broker.

## 2. What Is AsyncRequired?

Some service instance operations can finish within the duration of an HTTP request; others take longer because they must create databases, provision volumes, configure networking, migrate data, or invoke multiple cloud APIs. OSB allows the platform to declare in advance whether it accepts asynchronous processing via the **accepts_incomplete** query parameter.

Example of a provision request that does not accept async:

~~~http
PUT /v2/service_instances/instance-123?accepts_incomplete=false
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "service_id": "postgres-service",
  "plan_id": "ha-plan",
  "parameters": {
    "storageGb": 1000,
    "replicas": 3
  }
}
~~~

If the broker knows this operation requires a worker or long-running process and cannot complete synchronously, it must reject the request with 422 and the **AsyncRequired** code. The platform can resend the request with **accepts_incomplete=true** if it supports async.

**accepts_incomplete** does not mean the platform forces the broker to run asynchronously. It simply grants the broker permission to return an accepted response when needed. If the operation can still finish synchronously, the broker may execute it and return a synchronous result.

## 3. Distinguishing 422 AsyncRequired from 202 Accepted

These two statuses represent two different points in time:

| Response | Meaning | Has the operation been accepted by the broker? |
|---|---|---:|
| 422 AsyncRequired | Broker requires async but the request disallows it | No |
| 202 Accepted | Broker accepted the async operation and will continue processing | Yes |
| 200 OK | Operation completed synchronously | Yes, and already completed |

When returning 422, the broker has not assumed responsibility for running an async operation for that request. Do not return an operation key in a 422 body as if the work were accepted. The platform must resend the request in a manner that permits async.

When returning 202, the broker must durably persist the operation, record the appropriate instance state, and ensure the worker/reconciler can resume after a process restart. The response typically includes an operation key for the platform to poll the last operation endpoint.

A proper flow:

    Request accepts_incomplete=false
        -> Broker determines async is required
        -> 422 AsyncRequired
        -> Platform resends accepts_incomplete=true
        -> Broker saves operation + outbox
        -> 202 Accepted + operation key
        -> Worker performs the work
        -> Platform polls last_operation
        -> succeeded or failed

Do not return 202 merely because a backend is slow if the broker has not persisted the operation and has no mechanism to resume it. Do not return 422 after already creating resources or dispatching a worker without compensation capability; the sync/async decision must be made before accepting irreversible side effects.

## 4. Operations That May Require AsyncRequired

OSB uses **accepts_incomplete** for service instance lifecycle operations that can run asynchronously, typically including:

- Provision service instance.
- Update service instance.
- Deprovision service instance.

Examples:

| Operation | Work that may take time | When to return AsyncRequired |
|---|---|---|
| Provision | Creating database, cluster, volume, replicas, and endpoints | Request does not accept async, but broker cannot provision synchronously |
| Update | Resizing storage, changing plans, migrating data, or changing topology | Update needs a worker, but request does not accept async |
| Deprovision | Final backup, revoking multiple resources, deleting volumes and networks | Cleanup needs async, but request does not accept async |

Binding and unbinding have their own contracts. Do not extend **accepts_incomplete** to bind/unbind merely because the implementation uses Reactor or workers. Support async for binding only if the OSB version, capability flags, and Spring Cloud Open Service Broker version explicitly define that behavior.

## 5. Deciding Sync vs. Async Before Creating Side Effects

The broker should have a policy determining whether a request can finish synchronously:

1. Authenticate caller and parse request.
2. Read service/plan and check capabilities.
3. Validate parameters, entitlement, and current state.
4. Estimate or determine execution mode based on operation type, plan, resource size, and backend capability.
5. If async is required but **accepts_incomplete** is not true, return **AsyncRequired**.
6. If async is accepted, write the operation and outbox in a transaction, then return 202.
7. If processing synchronously, execute the operation and return the final response once the outcome is confirmed.

Do not create a resource only to discover afterward that the request does not accept async. If a reservation is needed to evaluate or protect quota, that reservation must be safely rollable-back/releasable before returning 422.

Pseudocode example:

~~~java
public Mono<CreateServiceInstanceResponse> provision(
        ProvisionRequest request) {

    return validator.validate(request)
            .then(executionPolicy.requiresAsync(request))
            .flatMap(asyncRequired -> {
                if (asyncRequired && !request.acceptsIncomplete()) {
                    return Mono.error(new AsyncRequiredException(
                            "Provisioning requires asynchronous processing"));
                }

                if (asyncRequired) {
                    return operationService.accept(request)
                            .map(responseMapper::toAcceptedResponse);
                }

                return provisionService.executeSynchronously(request)
                        .map(responseMapper::toCompletedResponse);
            });
}
~~~

This is illustrative pseudocode; **AsyncRequiredException**, request, and response mapper may have different names in your application. Ensure **executionPolicy** creates no side effects of its own and **operationService.accept** durably saves the operation before the accepted response is sent.

## 6. Handling Missing or False accepts_incomplete

If the query parameter is omitted, the broker must follow OSB semantics: the platform has not permitted async operations. Do not default a missing value to true.

| Request value | Meaning | If broker requires async |
|---|---|---|
| `accepts_incomplete` omitted | Async not accepted | Return 422 AsyncRequired |
| `accepts_incomplete=false` | Async not accepted | Return 422 AsyncRequired |
| `accepts_incomplete=true` | Async accepted | May return 202 if async is needed |

If the request permits async but the broker finishes quickly, returning a synchronous success response remains valid. The client permitting async does not force the broker to create an operation.

Do not parse arbitrary values like `yes`, `1`, or `TRUE` in custom ways if the framework already defines the query parameter parser. Let the framework handle the contract and pass only the parsed boolean into the application service.

## 7. Other 422 Cases Under the OSB Contract

Beyond **AsyncRequired**, OSB can use 422 for certain semantic conditions identified by specific error codes. Examples depend on the operation and API version:

| Error code | Typical scenario | Meaning |
|---|---|---|
| `RequiresApp` | Service/binding requires app information, but the request lacks the necessary context | Platform must send app context per contract |
| `RequiresRoute` | Route service binding requires a route, but the request lacks route information | Request does not satisfy conditions for creating a route binding |
| `ServiceInstanceSharingNotSupported` | Platform requests sharing an instance, but the broker/service does not support it | Requested instance usage mode cannot be fulfilled |
| `MaintenanceInfoConflict` | Maintenance info in the request conflicts with the version/policy accepted by the broker | Platform must synchronize maintenance info |

Use these error codes only under the right conditions and when supported by the OSB version. Do not invent similar-looking error code names to represent internal failures. For concurrency errors, duplicate resources, or in-progress operations, check the specific status/error mappings of OSB and the framework; many cases belong to HTTP 409 Conflict rather than 422.

## 8. Distinguishing 422 from Other HTTP Statuses

Accurate error mapping helps the platform choose the right action:

| HTTP status | When to use | Typical client action |
|---|---|---|
| 400 Bad Request | Malformed JSON, syntactically missing required field, or unparseable request | Fix request before resending |
| 401 Unauthorized | Missing or invalid authentication credentials | Re-authenticate |
| 403 Forbidden | Caller authenticated but lacks permission | Do not retry unless permissions change |
| 404 Not Found | Service/instance/binding does not exist in the operation context | Check identifiers and state |
| 409 Conflict | Resource already exists, conflicting operation, or incompatible change per contract | Re-read state or wait for current operation |
| 410 Gone | Instance/binding already reclaimed per OSB semantics | Stop referencing the gone resource |
| 422 Unprocessable Entity | Request understood but cannot be processed under protocol conditions, e.g., AsyncRequired | Adjust request condition or resend with appropriate capability |
| 429 Too Many Requests | Rate limit active | Retry per policy/backoff if applicable |
| 500 Internal Server Error | Unexpected internal error | Report error; controlled retry depending on operation |
| 502/503/504 | Backend gateway, dependency unavailable, or timeout | Retry with backoff if operation is safe |

Do not return 422 for a database timeout, unavailable Kubernetes API, secret manager outage, or network failure. Those are dependency/infrastructure errors and must be mapped to the appropriate 5xx group. Do not return 422 for syntactically invalid JSON; that is a 400 error.

## 9. Validation Errors vs. Unprocessable Conditions

A request can be valid JSON yet business-invalid. However, you must identify which category the error belongs to:

- Wrong parameter type, out-of-schema value, or missing required field: usually an invalid request/parameters error per OSB/framework mapping.
- No permission to use the service or plan: authorization error.
- Instance has an incompatible operation running: conflict per defined semantics.
- Request requires async but caller disallows it: **AsyncRequired**.
- Backend temporarily unable to process: dependency/server error.
- Request asks for a capability the broker does not support: use the error/status defined by OSB for that capability; do not automatically turn it into AsyncRequired.

Do not use 422 as a catch-all for every business exception. Specific error codes help platform automation distinguish cases fixable by modifying the request from cases requiring waiting or contacting operations.

## 10. Error Responses Must Be Stable and Safe

An OSB error response uses an error code and description:

~~~json
{
  "error": "AsyncRequired",
  "description": "The broker requires asynchronous processing for this operation. Please resend the request with accepts_incomplete=true."
}
~~~

Principles:

- **error** uses stable codes per the OSB contract.
- **description** is concise and never varies based on stack traces or Java class names.
- Do not return an operation ID if the request was not accepted.
- Do not return passwords, tokens, private keys, internal endpoints, or other tenants' data.
- Do not echo raw parameters sent by the client.
- Record a correlation ID in internal logs for support lookups.

If the framework maps exceptions to OSB error bodies automatically, use the matching extension point/exception for your framework version. Avoid creating custom `ResponseEntity` objects inside service implementations that diverge from Spring Cloud Open Service Broker's standard contract.

## 11. Integrating AsyncRequired in Spring Cloud Open Service Broker

The application service should decide the execution mode; the OSB handler only forwards the request and returns the result. A layered model:

| Component | Responsibility |
|---|---|
| OSB handler | Receive request, extract parsed `accepts_incomplete`, and dispatch command |
| Execution policy | Determine whether the operation requires async |
| Validator | Validate parameters, plan, entitlement, and state |
| Operation service | Persist operation, instance transition, and outbox |
| Worker | Execute long-running provision/update/deprovision |
| Error mapper | Map `AsyncRequired` and domain errors to OSB responses |

Handler example:

~~~java
@Override
public Mono<CreateServiceInstanceResponse> createServiceInstance(
        CreateServiceInstanceRequest request) {

    ProvisionCommand command = requestMapper.toCommand(request);

    return provisionApplicationService.execute(
            command,
            request.isAcceptsIncomplete());
}
~~~

This is pseudocode. Getter names and method signatures depend on the Spring Cloud Open Service Broker version. The framework may represent `AsyncRequired` with a dedicated exception; if not, the application can use a domain exception and configure error mapping via a supported extension point. Do not guess class or method names without checking the dependency version.

Application logic example:

~~~java
public Mono<CreateServiceInstanceResponse> execute(
        ProvisionCommand command,
        boolean acceptsIncomplete) {

    return validationService.validate(command)
            .then(executionPolicy.requiresAsync(command))
            .flatMap(required -> {
                if (required && !acceptsIncomplete) {
                    return Mono.error(new AsyncRequiredException());
                }
                if (required) {
                    return operationService.accept(command)
                            .map(responseMapper::accepted);
                }
                return synchronousProvisioner.provision(command)
                        .map(responseMapper::completed);
            });
}
~~~

Validation and execution policy should run before creating irreversible side effects. If quota must be reserved up front, the reservation must be safely rollable-back when returning `AsyncRequired`.

## 12. Operation State When an Async Request Is Accepted

When **accepts_incomplete=true** and the broker chooses async processing, persist state before returning 202:

1. Generate operation ID.
2. Create operation record in `PENDING` state.
3. Transition instance to `PROVISIONING`, `UPDATING`, or `DEPROVISIONING`.
4. Write outbox event within the same transaction.
5. Commit transaction.
6. Return 202 with the operation key.
7. Worker receives event, claims operation, and executes backend workflow.
8. Record terminal result so the last operation endpoint returns `succeeded` or `failed`.

If persisting the operation fails, do not return 202. If the outbox publisher has not yet sent the message, the outbox record must remain stored for retry. If the worker times out after the backend may have performed side effects, reconcile before retrying.

## 13. When Async Is Disallowed After the Broker Prepared Work

Good design determines `AsyncRequired` before dispatching a worker. However, some systems must create a reservation or prepare metadata before knowing for sure whether the operation can complete synchronously.

If a reservation was created before accepting the operation:

- Release the reservation or roll back the transaction before returning 422.
- Do not leave the instance in `PROVISIONING`/`UPDATING` state without an owning operation.
- Do not leave committed outbox events causing a worker to run after a 422 response was sent.
- Do not delete resources another request may have legitimately created; compensate only what belongs to the current request.

If the backend already received the command and may have created resources, you cannot simply return 422 and move on. The broker must reconcile/compensate and may need to log an internal incident. Hence, the execution mode and side-effect boundary must be designed explicitly.

## 14. Repeated Requests After 422 and Idempotency

422 AsyncRequired means the request was not accepted for async execution. When the platform resends with `accepts_incomplete=true`, the broker can create a new operation for that accepted attempt.

However, request retries must still be handled safely:

- If the 422 request created no side effects, the resent request can go through validation and execution policy from the start.
- If a temporary reservation existed, verify the reservation was rolled back before reprocessing.
- If an equivalent request was already accepted from another request, check active operations and idempotency records to avoid creating duplicate operations/resources.
- If the same idempotency key arrives with a different payload, reject as a conflict rather than replaying an incompatible result.

Do not use 422 to mask a previously accepted operation. If an operation is already running, return the response matching the current operation state per the contract—typically conflict or existing operation details depending on the endpoint and framework.

## 15. Testing AsyncRequired and 422 Errors

Tests must verify status, error code, and absence of unintended side effects:

| Test case | Expected outcome |
|---|---|
| Provision needs async, `accepts_incomplete` omitted | 422, error `AsyncRequired`, no active operation created |
| Provision needs async, `accepts_incomplete=false` | 422 `AsyncRequired` |
| Provision needs async, `accepts_incomplete=true` | 202 and operation durably persisted |
| Provision finishes sync, `accepts_incomplete=false` | Synchronous success response |
| Provision finishes sync, `accepts_incomplete=true` | May still return synchronous success |
| Update needs async but caller disallows it | 422, plan/current state unchanged |
| Deprovision needs async but caller disallows it | 422, async cleanup not started |
| Request missing app context for app-requiring service | `RequiresApp` error code per supported contract |
| Route binding missing route context | `RequiresRoute` error code per supported contract |
| Unsupported instance sharing request | Corresponding sharing error code per contract |
| Syntactically invalid JSON | 400, not 422 |
| Operation running and new request conflicts | Appropriate conflict mapping, not faked as `AsyncRequired` |
| Backend unavailable | Appropriate 5xx, not 422 |
| Retry after 422 | No orphaned reservation or operation left from rejected attempt |

Contract tests should verify the exact JSON body:

~~~json
{
  "error": "AsyncRequired",
  "description": "..."
}
~~~

Integration tests must verify that when 422 is returned, there is no active operation, no dispatched outbox event, and the instance state is not stuck in an intermediate state. When 202 is returned, the operation must be immediately readable via the last operation endpoint.

## 16. Observability and Operations

Monitor:

- Count of 422 responses by error code and operation type.
- Percentage of requests rejected due to `AsyncRequired`.
- Count of requests resent with `accepts_incomplete=true` after 422.
- Count of operations accepted with 202 and completion latency.
- Count of orphaned operations, unreleased reservations, and pending outbox events.
- Rate of 400, 409, 422, and 5xx errors by endpoint.
- Count of requests hitting conflicts due to another running operation.

Logs should include correlation ID, instance ID, operation type, service ID/plan ID, and normalized error code. Do not log credentials or full parameters. Metric labels should use bounded value sets; do not use instance ID or tenant ID as unbounded-cardinality labels.

If the `AsyncRequired` rate is abnormally high, the platform may frequently be sending requests without async acceptance while the service plan requires long-running work. This signals a need to inspect platform integration settings, service documentation, and backend processing times.

## 17. Common Mistakes

- Returning 202 even though the request lacks `accepts_incomplete=true`.
- Returning 422 while still dispatching a worker and letting the operation run in the background.
- Treating `accepts_incomplete=true` as mandatory to run asynchronously.
- Treating a missing query parameter value as true.
- Using 422 for malformed JSON, authorization failures, or backend timeouts.
- Using `AsyncRequired` for every unprocessable error.
- Returning an operation key in a 422 response as though the request were accepted.
- Creating reservations/resources before deciding execution mode without rollback support.
- Returning 202 before the operation and outbox are durably persisted.
- Mapping all exceptions to the same error code.
- Using custom 422 codes outside the OSB contract or unknown to the platform.
- Including stack traces, credentials, or internal details in `description`.

## Conclusion

HTTP 422 `AsyncRequired` signals that the broker needs asynchronous processing, but the platform has not enabled it via `accepts_incomplete`. A rejected request is not an accepted async operation; the platform must resend with `true` if supported. Once async is accepted, the broker must persist the operation and outbox before returning 202. Other 422 errors should only be used when the corresponding error code and condition are defined by OSB; syntax errors, authorization, conflicts, and dependency outages must retain their distinct statuses. Separating execution policy, application service, and error mapper in Spring Cloud Open Service Broker enables consistent broker responses, prevents orphaned operations, and allows the platform to recover automatically and safely.
