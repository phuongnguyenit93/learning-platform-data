# Polling Cadence, Retry-After, and Platform Wait Limits

## Why do asynchronous operations need polling?

Some service broker operations finish quickly, but creating a database cluster, resizing storage, configuring networking, issuing credentials, or deleting volumes can take longer than an HTTP request should wait. The Open Service Broker API (OSB API) allows the broker to accept these operations asynchronously.

When the broker returns `202 Accepted`, it means the request has been accepted and the operation is still running. The platform must call the `last_operation` endpoint to check status until the broker returns a final result. The polling cadence must balance three factors: timely feedback for users, avoiding excessive requests, and completing within the wait limit accepted by the platform.

In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker handles the protocol integration; the broker application still needs to persist operations, track progress, choose sensible wait intervals, and return `Retry-After` when guiding the platform on when to poll next.

## Overall flow after `202 Accepted`

For the broker to return an asynchronous response, the initial request must include the `accepts_incomplete=true` query parameter. If an operation cannot complete synchronously and the request does not permit async, the broker must reject it with `422 Unprocessable Entity` and error code `AsyncRequired`.

After successful acceptance, the broker returns `202 Accepted`. The platform begins polling the corresponding endpoint:

| Initial operation | Polling endpoint |
|---|---|
| Provision, update, or deprovision service instance | `GET /v2/service_instances/{instance_id}/last_operation` |
| Bind or unbind service binding | `GET /v2/service_instances/{instance_id}/service_bindings/{binding_id}/last_operation` |

Basic cycle:

1. The platform sends a request with `accepts_incomplete=true`.
2. The broker authenticates the request, records the instance/binding, and creates an operation.
3. The broker persists the job or coordination state durably enough to resume after a restart.
4. The broker returns `202 Accepted`, optionally including `operation` in the JSON body.
5. The platform calls the `last_operation` endpoint to fetch status.
6. If the state is `in progress`, the platform waits and asks again.
7. If the state is `succeeded` or `failed`, the platform stops polling.

```mermaid
sequenceDiagram
    participant P as Platform
    participant B as Service Broker
    participant Q as Job worker
    participant H as Provider / infrastructure
    P->>B: PUT/PATCH/DELETE or bind/unbind\naccepts_incomplete=true
    B->>B: Save operation and initial state
    B-->>P: 202 Accepted + operation
    B->>Q: Enqueue durable job
    Q->>H: Execute operation
    P->>B: GET .../last_operation
    B-->>P: 200 + state=in progress\nRetry-After: 15
    Note over P: Wait at least the suggested interval
    P->>B: GET .../last_operation
    Q->>H: Continue tracking / complete
    H-->>Q: Final result
    Q->>B: Save succeeded or failed
    P->>B: GET .../last_operation
    B-->>P: 200 + state=succeeded
    Note over P: Stop polling
```

Do not start polling just because the initial request returned `200` or `201`. Polling is triggered by an asynchronous `202 Accepted` response per the OSB API contract.

## Polling endpoints and data

### Polling a service instance

For asynchronous provision, update, or deprovision, the platform calls:

```http
GET /v2/service_instances/inst-orders-001/last_operation?service_id=svc-postgresql&plan_id=plan-standard&operation=provision-op-001 HTTP/1.1
X-Broker-API-Version: 2.17
```

`instance_id` is the service instance ID. `service_id` and `plan_id` are optional query parameters, though platforms are recommended to include them in polling requests. If the broker returned `operation` in the `202` response, the platform must send that exact value back in the `operation` query parameter, percent-encoded when necessary.

When polling after a plan update, `plan_id` in the `last_operation` request is the ID of the plan prior to the update, per OSB API rules. The broker should use the operation ID and saved state record to identify the exact operation being queried.

### Polling a service binding

For asynchronous bind or unbind, the platform calls:

```http
GET /v2/service_instances/inst-orders-001/service_bindings/bind-orders-api/last_operation?service_id=svc-postgresql&plan_id=plan-standard&operation=bind-op-002 HTTP/1.1
X-Broker-API-Version: 2.17
```

The binding endpoint contains both `instance_id` and `binding_id`. If the broker returned an operation ID for bind/unbind, the platform must send that same value back in the query string. Once binding finishes successfully, the platform can proceed to fetch binding details via the retrieve endpoint if the broker advertises that capability.

## `last_operation` response and terminal states

A successfully handled polling request typically returns `200 OK`. The body must contain a `state` field with one of three values:

| `state` | Meaning | Platform behavior |
|---|---|---|
| `in progress` | Operation is still running. | Continue polling after an appropriate wait interval. |
| `succeeded` | Operation completed successfully. | Stop polling. |
| `failed` | Operation failed. | Stop polling and handle the error based on operation type. |

Example in-progress response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 15
```

```json
{
  "state": "in progress",
  "description": "Creating PostgreSQL cluster, network configuration step complete."
}
```

Example success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "state": "succeeded",
  "description": "Service instance is ready."
}
```

When `state` is `succeeded` or `failed`, the platform must stop polling. Do not keep sending requests merely because time remains in the wait budget.

For service instances, a failure response for update or deprovision may also include `instance_usable` to indicate whether the instance is still usable. An update failure response may also include `update_repeatable` to indicate whether the same update request can be repeated. These fields are not polling states and do not replace `state`; they supply handling information after a failed update/deprovision. For bindings, polling responses have their own status structure per the specification.

### Special HTTP statuses

| Status | Meaning during polling |
|---|---|
| `200 OK` | Broker processed the polling request and returned status in the body. |
| `400 Bad Request` | Polling request is malformed or missing required data. |
| `404 Not Found` | Queried instance or binding does not exist per the contract. |
| `410 Gone` | Valid only for asynchronous delete operations; the platform must treat this as success and forget the deleted resource. Never use `410` to report failed provision/update/bind. |

Other statuses are treated as errors or invalid responses. The platform should continue polling until it receives a valid response or hits its polling time limit. In particular, `410 Gone` carries special meaning for asynchronous deprovision/unbind and must not be confused with a timeout.

## `Retry-After` as a hint for when to ask again

`Retry-After` is an HTTP response header the broker can return in a `last_operation` response. This header tells the platform how long to wait before the next poll, avoiding premature requests and reducing load on both the broker and provider.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 20
```

```json
{
  "state": "in progress",
  "description": "Provider is initializing storage."
}
```

The value `20` in the example is a duration in seconds. The OSB API recommends using a duration rather than a timestamp in this header. `Retry-After` is an HTTP header, not a field inside the JSON body.

Some principles:

- The broker can return different `Retry-After` values depending on progress or system load.
- The platform should wait at least the suggested interval before calling again; do not poll more aggressively just to get results sooner.
- If the header is absent, the platform decides its polling interval according to its own policy.
- Once `state` is `succeeded` or `failed`, stop polling immediately; there is no need to wait another cycle.
- If `Retry-After` exceeds the remaining deadline window, the platform should not exceed the deadline just to make one more poll.

The broker should not return a tiny value when it knows the provider cannot finish within that window. For example, if the system only updates progress every 30 seconds, suggesting a 1-second poll creates unnecessary load without delivering results any faster.

## Polling cadence when `Retry-After` is absent

The OSB API does not impose a fixed polling interval across all platforms. Polling frequency and duration can differ by platform. Therefore, a broker should not assume every client will call back after 5, 10, or 30 seconds.

When `Retry-After` is absent, the platform can use a backoff policy. An illustrative policy:

| Poll attempt | Example wait interval |
|---|---:|
| After initial check | 5 seconds |
| Next | 10 seconds |
| Next | 20 seconds |
| Subsequent | Increase up to a cap, e.g. 60 seconds |

The numbers above illustrate a client policy, not an OSB API requirement. Jitter can be added so multiple platforms or multiple instances do not poll simultaneously in lockstep. If the broker sends `Retry-After`, the client should combine that hint with backoff and its deadline, ensuring it never calls earlier than the specified interval.

Avoid tight polling loops with no delay. Doing so puts high load on the `last_operation` endpoint, slows down other operations, and can overload the broker right when the provider is busy.

## Platform wait limits and `maximum_polling_duration`

The OSB API allows a service plan to declare a `maximum_polling_duration` field, which is the maximum duration (in seconds) that a platform is recommended to poll operations for that plan. This field lives in the Service Plan Object of the catalog.

Two limits may coexist:

- **Platform limit:** the maximum time the platform is willing to wait for an operation.
- **Service plan limit:** the maximum time the broker recommends the platform poll for that plan.

Polling frequency and duration can vary across platforms. If either the platform's limit or the service plan's `maximum_polling_duration` is reached, the platform should stop polling and the operation's state must be considered `failed` per the OSB API.

Example:

| Setting | Value |
|---|---:|
| Platform maximum polling duration | 120 seconds |
| Plan `maximum_polling_duration` | 300 seconds |
| Effective platform limit | 120 seconds |

In this example, the platform waits at most 120 seconds even though the plan permits a recommended duration of 300 seconds. The broker should design operations and `Retry-After` hints compatible with shorter wait windows a platform might enforce.

As another example, if the platform waits up to 600 seconds but the plan sets `maximum_polling_duration` to 180 seconds, the platform should stop polling when it hits the plan limit. The two limits must never be added together to 780 seconds.

### Distinguishing HTTP timeout from maximum polling duration

These are two different time bounds:

| Limit type | Scope | Example |
|---|---|---|
| HTTP request timeout | Wait time for a specific HTTP request to respond. | A `GET .../last_operation` request times out after 10 seconds. |
| Maximum polling duration | Total time window the platform keeps tracking an asynchronous operation. | The platform stops polling 180 seconds after starting tracking. |
| Provider/job timeout | Time the broker's worker waits on a downstream command or workflow. | A cloud API fails to respond within 45 seconds. |

A timed-out polling request does not mean the operation has failed. The platform can retry within the remaining polling window. Conversely, if the total polling duration expires, the platform must consider the operation failed per polling-limit rules, even if individual HTTP requests did not time out.

The broker should choose `maximum_polling_duration` based on the plan's realistic processing time, adding buffer for queues, retries, and the provider. If operations frequently exceed the limit, users will see failures even if the resource finishes creating later. In that case, optimize the workflow, adjust the plan, or align limits with the platform.

## Designing polling schedules on the broker side

The broker does not control the platform's polling scheduler, but it can help the platform poll efficiently by returning accurate states and sensible time hints.

An operation record should store details such as:

```text
operation_id
resource_type              # SERVICE_INSTANCE or SERVICE_BINDING
instance_id
binding_id
operation_type             # PROVISION, UPDATE, DEPROVISION, BIND, UNBIND
state                      # IN_PROGRESS, SUCCEEDED, FAILED
description
started_at
updated_at
completed_at
recommended_retry_after_seconds
platform_polling_deadline
provider_job_id
last_error_code
```

This is a suggested internal model. Not every field must be stored or exposed on the OSB API. In particular, `recommended_retry_after_seconds` maps to the HTTP `Retry-After` header; do not put it into the JSON body unless the application has an agreed-upon custom extension.

When handling `GET .../last_operation`, the broker should:

1. Authenticate the request and look up the right operation by resource ID and operation ID if present.
2. Read the persisted state; avoid making slow synchronous provider calls inside the polling request.
3. If the worker just updated progress, return the latest state.
4. If still running, return `state: in progress` and optionally add `Retry-After`.
5. Once succeeded or failed, return the terminal state and stop sending further polling delay hints.
6. Retain operation state long enough for the platform to re-query after the final response or network retries.

Do not delete the operation record immediately after returning `succeeded` or `failed` the first time. The OSB API recommends retaining state after returning the final result so the platform can re-query if needed.

## Tracking operations that exceed their deadline

A scenario can occur where the platform's polling time expires while the worker is still running. The broker must distinguish the state the platform concluded from the actual provider state.

For example, the platform stops polling after 180 seconds and treats provisioning as failed, but the provider finishes creating the cluster at 195 seconds. If the broker lacks a handling workflow, the new resource may exist while the platform never records a successful instance. This creates a risk of orphaned resources.

The broker should design:

- Internal deadlines aligned with the plan's `maximum_polling_duration` and agreed platform limits.
- Timeouts and cancellation for individual provider steps where possible.
- Reconciliation to inspect actual resources after an operation exceeds its deadline or loses connectivity.
- Controlled cleanup if provisioning finishes after the platform already considered the operation failed.
- Logging and metrics for operations exceeding deadlines, excessive retries, or late provider responses.

Never assume the platform will keep polling indefinitely. When an operation cannot finish within the advertised window, the broker needs a clear failure strategy and a plan to handle side effects at the provider.

## Applying with Spring Cloud Open Service Broker

In a Spring Cloud Open Service Broker application, long-running business logic should execute in a separate worker or coordinator. The `last_operation` handler only reads the saved operation state and translates it into the framework's response model.

One way to organize components:

- `OperationCoordinator`: creates operations, records start times and deadlines.
- `ProvisioningWorker` / `BindingWorker`: executes asynchronous work and updates state.
- `OperationRepository`: persists operations durably.
- `LastOperationService`: queries instance or binding status.
- `RetryPolicy`: computes the next suggested delay based on progress, provider load, and remaining budget.
- `ReconciliationService`: reconciles operations that exceed deadlines or have unknown outcomes.

Pseudocode for the polling endpoint:

```java
public Mono<LastOperationHttpResult> getLastOperation(
        String instanceId,
        String operationId) {

    return operationRepository.find(instanceId, operationId)
            .switchIfEmpty(Mono.error(new OperationNotFoundException()))
            .map(operation -> {
                if (operation.isTerminal()) {
                    return LastOperationHttpResult.terminal(
                            operation.state(), operation.description());
                }

                long retryAfter = retryPolicy.nextDelaySeconds(operation);
                return LastOperationHttpResult.inProgress(
                        operation.description(), retryAfter);
            });
}
```

This is domain-level pseudocode, not a fixed Spring Cloud Open Service Broker API signature. `LastOperationHttpResult` is an illustrative internal type; the HTTP adapter must translate `retryAfter` into the HTTP `Retry-After` response header using the capabilities of your framework version. If the library's response model supports a retry delay field, use that version's API; otherwise, implement it through the framework's supported response/header mechanism. Do not add `Retry-After` as an arbitrary JSON field.

Ensure polling responses are fast and independent of provider response times. Workers update operations separately; the polling endpoint reads the latest state snapshot. This separation prevents polling from occupying threads or connections while waiting on infrastructure tasks.

## Example calculation for the next polling time

Suppose an operation starts at `t0`, the platform has a 180-second deadline, and the broker returns `Retry-After: 20` on the first check:

| Time | Event | Action |
|---:|---|---|
| 0s | Platform receives `202 Accepted`. | Start polling window. |
| 5s | First poll, broker returns `in progress`, `Retry-After: 20`. | Wait at least 20 seconds per hint. |
| 25s | Second poll, broker returns `in progress`, `Retry-After: 30`. | Wait per new hint. |
| 55s | Third poll, broker returns `in progress`. | If no header is present, use platform policy. |
| 85s | Fourth poll, broker returns `succeeded`. | Stop polling immediately. |

If the last poll returns `in progress` at 175 seconds with `Retry-After: 20`, the 180-second deadline arrives before the next poll time. The platform should stop at the deadline and treat the operation as failed under polling limits; do not extend the window solely to honor a hint that overshoots the deadline.

The timestamps above are illustrative only. The platform decides the actual schedule, while the broker provides status and hints via `Retry-After`.

## Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Polling continuously with no delay | Increases broker and provider load. | Use `Retry-After` or platform-side backoff. |
| Returning `Retry-After` too short | Platform re-queries before new progress happens. | Estimate realistic processing time and update hints accordingly. |
| Placing `Retry-After` in JSON body | Client does not receive the HTTP header per contract. | Send it in the HTTP response header. |
| Treating every HTTP error as terminal | May stop tracking even though broker only had a transient error. | Follow OSB API polling and deadline rules. |
| Continuing to poll after `succeeded` or `failed` | Creates unnecessary requests and risks reading a newer operation. | Stop immediately upon receiving a terminal state. |
| Confusing request timeout with operation timeout | Marks failures too early. | Manage per-request timeouts separately from maximum polling duration. |
| Ignoring `maximum_polling_duration` | Platform and broker hold mismatched time expectations. | Advertise reasonable plan limits and monitor deadlines. |
| Deleting operation immediately on completion | Platform polling retries may get `404`. | Retain terminal records long enough per retention policy. |
| Worker finishes after platform times out | Creates orphaned resources or state drift. | Enforce internal deadlines, cancellation, and reconciliation. |
| Not sending back the operation ID | Broker cannot distinguish tasks when multiple operations exist. | Platform must send back the operation returned by the broker. |

## Polling verification checklist

1. Asynchronous requests are only initiated when `accepts_incomplete=true` is present.
2. `202` responses include an operation ID if the broker needs to distinguish multiple operations on the same resource.
3. The platform sends back the exact operation ID received in the query parameter.
4. Instance and binding endpoints are properly separated.
5. `state` only uses `in progress`, `succeeded`, or `failed`.
6. The platform keeps polling on `in progress` and stops at terminal states.
7. `Retry-After` is sent as an HTTP header and expresses an appropriate duration.
8. When `Retry-After` is absent, the platform still uses a sensible polling/backoff policy.
9. `maximum_polling_duration` is advertised per plan when needed and the platform also enforces its own limit.
10. When either polling limit is reached, the platform stops and treats the operation as failed.
11. `410 Gone` is only treated as success for asynchronous delete operations.
12. Terminal operations are retained long enough to handle polling retries.
13. Worker restarts, provider timeouts, and late outcomes are reconciled.
14. Polling endpoints respond fast without waiting for provider completion inside the HTTP request.

## References

- [Open Service Broker API Specification – Polling Last Operation for Service Instances](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#polling-last-operation-for-service-instances): response states, operation ID, and `Retry-After`.
- [Open Service Broker API Specification – Polling Last Operation for Service Bindings](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#polling-last-operation-for-service-bindings): polling for bind/unbind and handling `410 Gone`.
- [Open Service Broker API Specification – Polling Interval and Duration](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#polling-interval-and-duration): platform frequency/duration differences and `maximum_polling_duration`.
- [Announcing Open Service Broker API v2.15](https://www.openservicebrokerapi.org/blog/2019/06/21/announcing-open-service-broker-api-v2-15): introduces per-plan polling duration limits and next-poll timing hints.
