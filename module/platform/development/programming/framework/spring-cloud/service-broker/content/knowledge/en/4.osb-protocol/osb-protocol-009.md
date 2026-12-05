# Synchronous Responses, Asynchronous Responses, and Protocol Errors

A service broker communicates with a platform via the Open Service Broker API (OSB API). This contract specifies not only URLs and HTTP methods, but also how the broker must respond when an operation finishes immediately, when it needs more time, and when errors occur. The platform relies on the status code, response body, and headers to decide whether to proceed, poll, or stop and report an error to the user.

In the `SPRING_CLOUD_SERVICE_BROKER` module, handlers built with Spring Cloud Open Service Broker must comply with the OSB API response contract. Returning accurate HTTP responses enables Cloud Foundry or another compatible platform to understand the outcomes of provision, update, deprovision, bind, and unbind. It also serves as the basis for the broker to manage operations, handle retries safely, and provide actionable error details without leaking sensitive data.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish synchronous and asynchronous responses at the OSB API level.
- Choose the proper meaning of success status codes such as `200`, `201`, `202`, and `204` by operation type.
- Explain how `accepts_incomplete`, `operation`, and the `last_operation` endpoint coordinate to track a long-running operation.
- Recognize the `in progress`, `succeeded`, and `failed` states, as well as the role of `Retry-After`.
- Design error responses in OSB API format and map business errors to appropriate HTTP responses.
- Handle retries, repeated requests, and failures occurring after the broker has accepted an operation.
- Distinguish OSB protocol-level asynchrony from Reactor reactive pipelines.

## 1. Responses Are Part of the OSB API Contract

A request is considered properly handled only when the broker performs the requested behavior and returns a contract-compliant response. For example, a `PUT` provision may create an instance immediately or accept a background operation. These two cases produce different HTTP outcomes so the platform knows what to do next.

An HTTP response has three parts to read together:

| Component | Role |
|---|---|
| Status code | Indicates whether the request succeeded, was accepted for processing, or failed. |
| Headers | Carry metadata such as content type and when to poll next. |
| Body | Contains business data such as catalog, credentials, operation ID, or error details. |

The OSB API uses the `X-Broker-API-Version` header so both sides agree on the protocol version. For responses with a JSON body, the broker must return `Content-Type: application/json`. A response with the right status code but a malformed body can still prevent the platform from continuing its workflow.

Do not use a single success status code for every situation. `201 Created` indicates a resource was just created; `202 Accepted` indicates the broker accepted the work but has not yet finished; `204 No Content` indicates success without a body. Exact semantics also depend on the endpoint.

## 2. Synchronous Responses

An operation is synchronous at the protocol level when the broker completes the necessary work before returning the final response. The platform receives the result and can move to the next step without calling a polling endpoint.

For example, the broker may read the catalog from in-memory configuration and immediately return the service list, or create a binding rapidly when the backing service responds within acceptable latency.

### 2.1. Reading the Catalog

Request:

```http
GET /v2/catalog HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.17
Accept: application/json
Authorization: Basic <credentials>
```

On success, the broker returns `200 OK` and a JSON object containing the `services` list and plans advertised by the broker. Minimal example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "services": [
    {
      "id": "postgres-service",
      "name": "postgresql",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "plans": [
        {
          "id": "small-plan",
          "name": "small",
          "description": "Development database"
        }
      ]
    }
  ]
}
```

The catalog is not the response of a long-running operation. The platform may cache or refresh the catalog according to its own schedule. The broker should keep service and plan IDs stable because the platform sends those IDs back in lifecycle requests.

### 2.2. Provision Completing Synchronously

The platform requests service instance creation using `PUT`:

```http
PUT /v2/service_instances/instance-123 HTTP/1.1
X-Broker-API-Version: 2.17
Content-Type: application/json
Authorization: Basic <credentials>

{
  "service_id": "postgres-service",
  "plan_id": "small-plan",
  "organization_guid": "org-42",
  "space_guid": "space-dev",
  "parameters": {
    "database_name": "orders"
  }
}
```

If the broker finishes creating the instance immediately, the standard success response is `201 Created`. Per the provision contract, the response body may be empty; the platform infers from the status code that the instance was provisioned successfully. The broker does not return application credentials in the provision response, as credentials are normally issued at the bind step.

If the same `instance_id` is resent after the instance was already created with the same configuration, the broker returns `200 OK` to indicate the repeated request is satisfied; the broker does not create another resource. If that identifier currently represents an incompatible configuration, the broker returns `409 Conflict` instead of silently overwriting. If the first operation is still running, the broker must respond consistently with the existing operation rather than starting a second provision.

### 2.3. Update Completing Synchronously

The platform uses `PATCH /v2/service_instances/{instance_id}` to request a plan change or parameter updates supported by the service. When the change finishes immediately, the broker returns `200 OK`. The response body does not need to contain the entire instance; the platform learns the update succeeded from the status code.

The broker must verify that the instance exists, service/plan are valid, the new plan is updatable, and the current state permits the change. If the update operation is unsupported or violates policy, the broker returns a contract error response instead of pretending the update succeeded.

### 2.4. Deprovision Completing Synchronously

The platform requests instance deletion via `DELETE /v2/service_instances/{instance_id}` with query parameters identifying the service and plan per the contract. Once resources are reclaimed successfully, the broker returns `200 OK`. Certain state errors, such as the instance no longer existing, are represented by the deprovision endpoint's designated status code, typically `410 Gone`.

Deprovisioning can involve multiple steps: revoking access, deleting databases, releasing addresses, and updating the state store. Return success only after the broker reaches the completion condition committed to the platform. If long-running work remains incomplete, the broker must use asynchronous processing when permitted by the platform.

### 2.5. Bind and Unbind

Bind establishes an access relationship between a consumer and a service instance. When binding creation succeeds, the broker returns `201 Created` along with a JSON response that may contain a `credentials` object and connection details supported by the service.

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "credentials": {
    "uri": "postgresql://db.example.internal:5432/orders",
    "username": "orders_app_123",
    "password": "<secret>",
    "sslmode": "require"
  }
}
```

If the binding already exists with identical request details, the broker returns `200 OK` with the existing binding result, including required credentials per the contract; do not create extra users or secrets. If the same `binding_id` is used with incompatible data, the broker returns `409 Conflict`. Credentials must be protected throughout generation, storage, and return.

Unbind revokes access permissions granted to a binding. When completed synchronously, the broker returns `200 OK`; if the binding does not exist, the response must reflect that state per the unbind contract, typically `410 Gone`. Unbinding does not automatically mean deprovisioning the instance: an instance can continue existing after one binding is revoked.

Binding/unbinding operations are handled as synchronous requests in standard OSB API flows; the `last_operation` endpoint is intended for instance lifecycle operations such as provision, update, and deprovision, rather than serving as a generic polling mechanism for every HTTP request.

## 3. Asynchronous Responses

Creating a large database, scaling a cluster, or deleting a resource can take substantial time. If the broker holds the HTTP connection open until everything finishes, the request risks timing out. The platform would not know how far the operation progressed and might resend the request, increasing the risk of duplicate resources.

The OSB API provides an asynchronous mechanism for instance operations that may take time. The platform signals it accepts asynchronous processing via the `accepts_incomplete=true` query parameter. The broker should only return an async-accepted response when the request allows it and the broker can genuinely track the operation to a terminal state.

### 3.1. Negotiating Asynchronous Capability

Example provision request permitting asynchronous processing:

```http
PUT /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.17
Content-Type: application/json
Authorization: Basic <credentials>

{
  "service_id": "postgres-service",
  "plan_id": "large-plan",
  "organization_guid": "org-42",
  "space_guid": "space-prod"
}
```

If the broker can finish immediately, it may still return a synchronous response. If background execution is needed, the broker accepts the request, persists the operation, and returns `202 Accepted`. If the operation must run asynchronously while the request does not permit it, the broker must reject per the contract, typically with `422 Unprocessable Entity`, instead of holding the request open indefinitely or reporting fake success.

`accepts_incomplete` is a protocol-level negotiation mechanism. It does not automatically create workers, queues, or a state store; the broker application must supply those components.

### 3.2. `202 Accepted` Response and Operation ID

Example response when the broker has accepted the job:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Retry-After: 5

{
  "operation": "provision-2026-000123"
}
```

`202 Accepted` means the broker has accepted the request; it does not mean the database is ready. `operation` is a broker-generated identifier distinguishing the running job. The platform retains this identifier and sends it back in subsequent polling requests. The `Retry-After` header suggests how long to wait before the next poll; the broker should provide a reasonable value to prevent the platform from polling too aggressively.

The `operation` field may be omitted under OSB API rules. When the broker does not return an operation ID, it must ensure only one operation is active for a given service instance at a time so the `last_operation` endpoint can uniquely identify which job to report. In practice, returning a stable operation ID makes managing multiple updates and reconciliation much clearer.

### 3.3. Platform Polling `last_operation`

After receiving `202 Accepted`, the platform calls the `last_operation` endpoint to check status. The request may carry `service_id`, `plan_id`, and `operation` in the query string:

```http
GET /v2/service_instances/instance-123/last_operation?service_id=postgres-service&plan_id=large-plan&operation=provision-2026-000123 HTTP/1.1
X-Broker-API-Version: 2.17
Authorization: Basic <credentials>
```

While the operation is still running, the broker returns `200 OK` with state `in progress`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 5

{
  "state": "in progress",
  "description": "Creating database and configuring access permissions"
}
```

When completed successfully:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "state": "succeeded",
  "description": "Database is ready"
}
```

When the operation fails:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "state": "failed",
  "description": "Unable to provision resource with the requested configuration"
}
```

The three state values the platform must understand are:

| `state` | Meaning | Next Platform Behavior |
|---|---|---|
| `in progress` | The broker is still executing the operation. | Wait per `Retry-After` or polling policy, then ask again. |
| `succeeded` | The operation completed successfully. | Stop polling and continue the service lifecycle. |
| `failed` | The operation ended unsuccessfully. | Stop polling and handle the failure per terminal state. |

`description` is an optional descriptive field, helpful for operations and status display. Never put passwords, tokens, sensitive internal URLs, or stack traces in this field. Once an operation reaches a terminal state, the broker must keep the result stable enough that repeated polling calls do not alter the historical meaning of the operation.

### 3.4. Operation Type and State Lifecycle

The `last_operation` endpoint is used to track the corresponding instance operation. On the broker side, persist the type of operation being executed, such as `create`, `update`, or `delete`. The platform sends `service_id`, `plan_id`, and the `operation` value previously returned by the broker; the broker uses the instance ID along with these values to look up the right operation. `operation` is an opaque broker-defined token, not a fixed enum inferred by the platform.

An internal state model might look like this:

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> InProgress
    InProgress --> Succeeded
    InProgress --> Failed
    Failed --> Reconciling: Remediation workflow exists
    Reconciling --> Succeeded
    Reconciling --> Failed
    Succeeded --> [*]
    Failed --> [*]
```

`Queued`, `InProgress`, and `Reconciling` are illustrative internal states. When returning over the OSB API, the broker maps them to `in progress` until the operation reaches a terminal `succeeded` or `failed` state. Never return an arbitrary internal state such as `waiting_for_provider` in the protocol `state` field.

The broker should durably persist operations alongside instance ID, operation type, operation ID, start timestamp, last updated timestamp, and outcome. If the broker runs multiple replicas, every replica must be able to read the same state. Never rely on an in-memory variable in a single process to answer polls.

## 4. Protocol Error Contract

Not every request can be executed. A broker may receive malformed requests, missing credentials, unknown services/plans, state conflicts, or provider connectivity failures. The OSB API requires brokers to express errors using appropriate HTTP statuses and structured error responses.

### 4.1. Error Response Structure

An OSB API error response typically contains a JSON object with an `error` field and optionally a `description`:

```http
HTTP/1.1 422 Unprocessable Entity
Content-Type: application/json

{
  "error": "AsyncRequired",
  "description": "Operation requires asynchronous processing but the request did not allow accepts_incomplete"
}
```

- `error` is a string error code enabling clients or operations systems to classify the condition.
- `description` is a human-readable explanation that can help operators diagnose the cause.
- The status code remains the primary signal distinguishing error categories at the HTTP level; do not require clients to parse description text to decide whether to retry.

The `AsyncRequired` name in the example is an illustrative broker-defined code, not a single universal mandatory OSB API value. Custom error codes should be stable, documented, and free of sensitive data.

### 4.2. Error Status Code Groups

| Status | Common Meaning | Example in the Broker |
|---|---|---|
| `400 Bad Request` | Request is syntactically or structurally invalid. | Unparseable JSON, missing required field, or malformed query parameter. |
| `401 Unauthorized` | Authentication failed. | Missing or invalid Basic Authentication credentials. |
| `403 Forbidden` | Client is not permitted to perform the operation. | Authenticated identity lacks permission on the resource scope. |
| `404 Not Found` | Endpoint or entity not found within API context. | Service/plan or instance not found per endpoint rules. |
| `409 Conflict` | Request conflicts with existing resource or state. | Instance ID already bound to a different configuration or conflicting operation. |
| `410 Gone` | Resource no longer exists during certain reclamation operations. | Instance during deprovision or binding during unbind is already gone. |
| `422 Unprocessable Entity` | Request is readable but cannot be processed under business/contract rules. | Async is required but disallowed by platform, or parameter unsupported. |
| `5xx` | Error on broker or dependency side. | Unexpected failure, provider unavailable, or state persistence failure. |

This table guides error reading. The exact status codes allowed per endpoint must follow the OSB API version being implemented. For example, `410 Gone` has specific meaning in deprovision/unbind; do not use it as a substitute for every "not found" case. Likewise, `409 Conflict` should be reserved for state or identifier conflicts, not for reporting arbitrary business validation errors.

### 4.3. Mapping Internal Errors to Protocol Errors

Brokers typically have many internal exception types, yet Java exceptions should not automatically dictate API responses. Implement an intentional error-mapping layer:

| Internal Error | Potentially Appropriate Protocol Response | Notes |
|---|---|---|
| Invalid JSON | `400 Bad Request` | No need to call provider. |
| Unauthenticated client | `401 Unauthorized` | Do not disclose valid/invalid credential details in description. |
| Insufficient permissions | `403 Forbidden` | Record audit log per policy. |
| Non-existent ID | `404` or endpoint-specific status | Must follow the endpoint and OSB API rules. |
| Existing ID with conflicting config | `409 Conflict` | Do not overwrite existing resource. |
| Async required but disallowed | `422 Unprocessable Entity` | Do not run background work outside the contract. |
| Provider timeout or unavailable | `5xx` or operation state `failed` | Depends on when the failure occurs and whether the operation was already accepted. |
| Unexpected programming bug | `500 Internal Server Error` | Log controlled internal details; response contains no stack trace. |

If an error occurs before the broker accepts the operation, the broker returns the corresponding HTTP error response. If the broker already returned `202 Accepted` and the error occurs during background execution, the platform must receive `failed` from `last_operation`. You cannot replace a previously sent `202` HTTP response with a new HTTP status over the old connection.

### 4.4. Preventing Exposure of Internal Information

A good error response tells callers what needs fixing without exposing exploitable details. Never return stack traces, SQL statements containing data, passwords, access tokens, internal addresses, or raw exception messages to the platform.

The broker can write richer details to server-side logs, but must strip secrets and sensitive data. Attach a correlation ID or operation ID to logs so operators can locate the matching request. `description` should be concise, stable, and actionable, such as "plan does not support updates" or "provider temporarily unavailable."

## 5. Retries, Idempotency, and Mid-Flight Failures

In distributed systems, a platform may lose connectivity after sending a request but before receiving the response. When that happens, the platform does not know whether the broker executed the operation. A reliable broker must design responses and state so repeated requests do not corrupt resource lifecycles.

### 5.1. Do Not Equate Timeouts with Failure

Suppose the broker accepts a provision request, the provider creates the database, and then the provider's response times out. The broker cannot yet conclude the database does not exist. Immediately issuing a fresh creation command risks creating a second database or hitting a duplicate-name error.

A safer workflow:

1. Use `instance_id` as the stable identifier for the provision request.
2. Record the operation and state before calling the provider.
3. Pass an idempotency key or stable resource name to the provider if the provider's API supports it.
4. If the outcome is ambiguous, look up the resource by its stored identifier before recreating it.
5. Update the operation once the terminal state is confirmed.

### 5.2. Repeated Requests and Conflicts

| Scenario | Expected Handling |
|---|---|
| Repeated provision with same `instance_id`, same config, and succeeded operation | Return idempotent result per endpoint; do not create a second resource. |
| Repeated provision with same ID while operation is in progress | Return status/response consistent with the existing operation; do not launch a duplicate. |
| Provision with same ID but incompatible service/plan/parameters | Report conflict per the contract. |
| Repeated bind with same `binding_id` and identical request | Return existing binding result per idempotency rules; do not create unintended new users. |
| Resent unbind or deprovision | Check persisted state and return response matching endpoint rules. |

Idempotency must be protected by a shared state store, unique constraints, or appropriate synchronization mechanisms. Checking only an in-memory variable is insufficient when the broker runs multiple replicas.

### 5.3. Accepted Operation That Fails

After returning `202 Accepted`, the broker remains responsible for updating operation status. If the provider rejects database creation, the broker transitions the operation to `failed` and stores the internal cause. When the platform polls, the broker returns `200 OK` with `state: failed` and an appropriate description.

If the provider partially created resources before failing, the broker needs a compensation or reconciliation strategy. For example, if a database was created but user creation failed, the broker can retry user creation or delete the partial database if policy permits. The final outcome must accurately reflect actual resource state; never return `succeeded` simply because one step in a chain succeeded.

### 5.4. Controlled Polling

The platform should not hammer `last_operation` at an excessive frequency. The broker can return `Retry-After` to suggest a polling interval. For long-running operations, enforce rate limits, track elapsed duration, and establish policies for stuck operations. The broker must ensure all replicas return consistent state for the same operation ID.

## 6. OSB API Asynchrony vs. Reactor Reactivity

These two concepts are related yet live at different layers:

| Concept | Question Answered | Example |
|---|---|---|
| Reactive with Reactor | How does the application structure waiting and composing I/O calls inside the process? | Handler returns `Mono<ProvisionResponse>` and chains provider calls via `flatMap`. |
| OSB API async operation | Over what HTTP contract does the platform learn whether a request finished or is still running? | Broker returns `202 Accepted`, an operation ID, and supports `last_operation`. |

A handler can use Reactor and still finish synchronously at the OSB API level: the pipeline finishes before the handler returns `201 Created`. Conversely, a broker can accept a background operation and return `202 Accepted`; the internal worker can use Reactor or another queue/thread mechanism to execute. `Mono` does not automatically turn a response into `202`, nor does `202` force the broker to use `Flux`.

When implementing with Spring Cloud Open Service Broker, keep clear separation between the library's handler return types, how the framework serializes outcomes into HTTP responses, and the operation state storage/query mechanism. Use the extension points of your chosen library version and verify actual HTTP responses via integration tests.

## 7. End-to-End Example: Asynchronous Database Provisioning

Suppose the platform requests creation of a large PostgreSQL instance. The broker cannot finish within a normal HTTP request window, so async processing is required.

```mermaid
sequenceDiagram
    autonumber
    participant Platform as Platform
    participant Broker as Service broker
    participant Store as Operation store
    participant Worker as Background worker
    participant Provider as PostgreSQL provider

    Platform->>Broker: PUT instance?accepts_incomplete=true
    Broker->>Store: Save instance + operation (queued)
    Store-->>Broker: Saved
    Broker-->>Platform: 202 Accepted + operation ID
    Broker->>Worker: Dispatch job
    Worker->>Store: Mark in progress
    Worker->>Provider: Create database
    Provider-->>Worker: Result
    Worker->>Store: Save succeeded or failed
    Platform->>Broker: GET last_operation?operation=...
    Broker->>Store: Read operation state
    Store-->>Broker: Current state
    Broker-->>Platform: 200 + state
```

The processing order must guarantee the operation is durably persisted before the broker returns `202`. If the broker returns `202` before saving the operation, the platform will poll a non-existent operation ID. The worker must update state after calling the provider and record outcomes such that the platform can poll from any replica.

If the platform resends the request due to a lost response, the broker looks up `instance_id` and the active operation. If the operation already exists, the broker replies consistently instead of creating a new job. If the same ID arrives with differing request data, the broker responds with conflict.

## 8. Response Contract Verification Checklist

Before completing an OSB API handler, verify:

- [ ] Status codes accurately reflect completion, acceptance, or failure.
- [ ] Response bodies match the endpoint schema; no out-of-contract internal data is added.
- [ ] JSON responses carry an appropriate `Content-Type`.
- [ ] Async requests are accepted only when the platform permits them via `accepts_incomplete=true`.
- [ ] `202 Accepted` includes proper operation tracking; the operation ID is stable if returned.
- [ ] `last_operation` returns accurate `in progress`, `succeeded`, or `failed` states.
- [ ] `Retry-After` is used sensibly to pace polling.
- [ ] Error responses include stable error codes and safe descriptions.
- [ ] Failures after returning `202` are surfaced through operation state.
- [ ] Retries with the same identifiers never create duplicate instances or bindings.
- [ ] Bind/unbind endpoints adhere to the synchronous contract and separate binding lifecycle.
- [ ] No secrets, stack traces, or sensitive internal data appear in responses or logs.

## 9. Practice Exercises

### Exercise 1: Choosing the Appropriate Response

A provision request takes roughly two minutes. The platform sends `accepts_incomplete=true`. The broker has persisted the operation in the state store and dispatched a worker. Identify which status code, response body, and header tell the platform that polling is required.

### Exercise 2: Distinguishing HTTP Errors from Operation Errors

The broker returns `202 Accepted` for a provision request. Afterward, the provider refuses to create the database because quota is exhausted. Describe the response the platform receives on the next poll. Why cannot the broker change the already-sent `202` HTTP response into `422`?

### Exercise 3: Handling Repeated Requests

The platform sends two provision requests with the same `instance_id`. On the first attempt, the provider created the database, but the broker lost the response due to a timeout. Propose how the broker inspects existing resources, avoids creating a second database, and updates the operation.

### Exercise 4: Designing an Error Object

An authenticated client lacks permission to delete an instance belonging to another tenant. Select the appropriate status code group, write a short JSON error response, and list what data must not be placed in `description`.

## Conclusion

The OSB API response contract tells the platform whether an operation completed, is still processing, or failed. Synchronous operations return endpoint-appropriate success statuses; long-running operations are negotiated via `accepts_incomplete=true`, accepted with `202 Accepted`, and tracked via `last_operation`. When errors occur, the broker must map HTTP statuses and error objects accurately; if failures happen after an operation has been accepted, the terminal `failed` state is how the platform receives the outcome. Combining the response contract with a durable operation store, controlled polling, and idempotency enables a Spring Cloud broker to run reliably despite timeouts, retries, and backing-service failures.
